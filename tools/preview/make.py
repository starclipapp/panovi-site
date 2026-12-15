#!/usr/bin/env python3
"""公開前の確認ページを作る（パスワードつき、staticrypt）。

使いかた（リポジトリの一番上で）:
    sh tools/preview.sh <枝>            # その枝で足した・変えた記事を全部
    sh tools/preview.sh <枝> <slug>...   # 記事を指定
    sh tools/preview.sh <枝> index.html en/index.html whole-match   # ページ（.html）と記事をまぜて指定もできる
      （一番上のページ index.html・en/index.html などは preview/top-<ランダム>/ の下に置く）
    記事を変えていない枝（手で書いたページだけを変えた枝。archive_20261028_blur/ など）は、
    その枝で変えた .html を、そのまま確認ページにする（preview/<一番上のフォルダ>-<ランダム>/ の下に、同じ並びで）

何をするか:
  1. <枝> を一時の作業場（git worktree）に出し、予約・下書きも入れて丸ごと作る（build.py --preview）
  2. 記事のページから GA（/consent.js）を外し、上に「公開前の確認」の帯を足す
  3. main にまだ無い画像（その枝で足したもの）は、ページの中に埋めこむ（暗号の中に入るので、外からは見えない）。
     動画など大きいもの（2MB を超える）は埋めこまず、確認ページには出さない（名前を知らせる）
     公開に使うと決まった大きい動画は、PANOVI_PREVIEW_KEEP_LARGE=1 で、本物の道（/img/…）のまま残す。
     そのときは、その動画を確認ページの枝にも入れて push する（公開のリポジトリなので、だれでも見られる。決まったものだけ）
  4. staticrypt で暗号にし、noindex を足して、今の作業ツリーの preview/<slug>-<ランダム>/ に置く
     （同じ記事の preview/ がもうあれば、その場所を使い直す。URL が変わらない）

パスワードは、環境変数 PANOVI_PREVIEW_PASSWORD か、~/.config/panovi/preview-password（このリポジトリの外）から読む。
パスワードは、コミット・ファイル・ログのどこにも書かない。
置いたページは robots.txt の Disallow: /preview/ で検索から外し、どこからもリンクしない。
"""
import base64
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATICRYPT = "staticrypt@3.5.4"
# 「このブラウザで覚える」の塩（公開してよい値。同じ塩なら、一度入れたパスワードがほかの確認ページでも効く）
SALT_FILE = ROOT / "tools/preview/salt.txt"
PASS_FILE = Path.home() / ".config/panovi/preview-password"
LANG_PREFIX = {"ja": "", "en": "en/", "pt": "pt/", "es": "es/"}
INLINE_MAX = 2 * 1024 * 1024


def fail(msg):
    sys.exit(f"preview: {msg}")


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def password():
    pw = os.environ.get("PANOVI_PREVIEW_PASSWORD", "")
    if not pw and PASS_FILE.is_file():
        pw = PASS_FILE.read_text(encoding="utf-8").strip()
    # 公開リポジトリに置く暗号は、手元で総当たりされうるので長くする
    if len(pw) < 16:
        fail(f"パスワードがありません（PANOVI_PREVIEW_PASSWORD か {PASS_FILE}、16文字以上）")
    return pw


def salt():
    s = SALT_FILE.read_text().strip() if SALT_FILE.is_file() else ""
    if not re.fullmatch(r"[0-9a-f]{32}", s):
        s = secrets.token_hex(16)
        SALT_FILE.write_text(s + "\n")
    return s


def main():
    if len(sys.argv) < 2:
        fail("使いかた: sh tools/preview.sh <枝> [slug ...]")
    branch, args = sys.argv[1], sys.argv[2:]
    slugs = [a for a in args if not a.endswith(".html")]
    git("rev-parse", "--verify", branch)
    base = git("merge-base", "origin/main", branch).strip()
    changed = git("diff", "--name-only", "--diff-filter=AM", base, branch).split()
    if not args:
        slugs = sorted({p.split("/")[2] for p in changed
                        if p.startswith("content/blog/") and p.count("/") >= 3})
    # 記事でなく、手で書いたページ（.html）を変えた枝: {名前: [(下の道, 元のファイル)]}
    pages = {}
    for f in (a for a in args if a.endswith(".html")):
        head = f.split("/", 1)[0]
        if "/" in f and head not in LANG_PREFIX:
            pages.setdefault(head, []).append((f.split("/", 1)[1].removesuffix("index.html"), f))
        else:
            pages.setdefault("top", []).append((f.removesuffix("index.html"), f))
    if not args and not slugs:
        for f in changed:
            if f.endswith(".html") and "/" in f and f.split("/")[0] not in ("content", "preview", "tools", "blog") \
                    and f.split("/")[0] not in LANG_PREFIX:
                top, rest = f.split("/", 1)
                pages.setdefault(top, []).append((rest.removesuffix("index.html"), f))
    if not slugs and not pages:
        fail(f"{branch} で変えた記事・ページが見つかりません（slug を指定してください）")
    # その枝で足した・変えた画像・動画（main の公開中のものは、そのまま本物の URL で読める）
    new_assets = {"/" + p for p in changed
                  if re.match(r"(img|viewer)/.+\.(jpe?g|png|webp|gif|svg|mp4|mov|webm)$", p, re.I)}
    # その枝で変えた共通のスクリプト（/share.js など）は、ページの中に埋めこむ（main の古い版を読まないように）
    new_assets |= {"/" + p for p in changed if p.endswith(".js") and not p.startswith(("tools/", "preview/"))}
    pw = password()
    sl = salt()

    tmp = Path(tempfile.mkdtemp(prefix="panovi-preview-"))
    wt, out, enc = tmp / "wt", tmp / "site", tmp / "enc"
    try:
        git("worktree", "add", "--detach", str(wt), branch)
        subprocess.run([sys.executable, "tools/blog/build.py", "--preview", str(out)], cwd=wt, check=True,
                       stdout=subprocess.DEVNULL)
        made, skipped = [], set()
        for name, files in pages.items():
            dest = existing_dir(name) or ROOT / "preview" / f"{name}-{secrets.token_hex(5)}"
            for sub, f in files:
                html = (wt / f).read_text(encoding="utf-8")
                # 元のページの「./js/app.js」などの相対の道が、確認ページの場所でも元のフォルダを指すように
                base = "/" + f.rsplit("/", 1)[0] + "/" if "/" in f else "/"
                html = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + f'<base href="{base}">', html, count=1)
                # その枝で変えたスタイルシート（viewer/styles.css など）は、ページの中に入れる（main の古い版を読まないように）
                def inline_css(m, base=base):
                    h = m.group(1)
                    rel = (h if h.startswith("/") else base + h.removeprefix("./")).lstrip("/").split("?")[0]
                    if rel not in changed or not (wt / rel).is_file():
                        return m.group(0)
                    return "<style>" + (wt / rel).read_text(encoding="utf-8").replace("</style", "<\\/style") + "</style>"
                html = re.sub(r'<link rel="stylesheet" href="((?:\./)?[^":]+\.css)(?:\?[^"]*)?">', inline_css, html)
                html, sk = prepare(html, wt, new_assets, branch)
                skipped |= sk
                m = re.search(r'<html[^>]*\blang="([a-z]{2})', html)
                plain = tmp / "plain" / name / sub / "index.html"
                plain.parent.mkdir(parents=True, exist_ok=True)
                plain.write_text(html, encoding="utf-8")
                encrypt(plain, enc / name / sub, pw, sl, m.group(1) if m else "ja")
                target = dest / sub / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(add_noindex((enc / name / sub / "index.html").read_text(encoding="utf-8")),
                                  encoding="utf-8")
                made.append("/" + str(target.relative_to(ROOT)).removesuffix("index.html"))
        for slug in slugs:
            dest = existing_dir(slug) or ROOT / "preview" / f"{slug}-{secrets.token_hex(5)}"
            for lang, pre in LANG_PREFIX.items():
                src = out / pre / "blog" / slug / "index.html"
                if not src.is_file():
                    continue
                html = src.read_text(encoding="utf-8")
                html, sk = prepare(html, wt, new_assets, branch)
                skipped |= sk
                plain = tmp / "plain" / slug / pre / "index.html"
                plain.parent.mkdir(parents=True, exist_ok=True)
                plain.write_text(html, encoding="utf-8")
                encrypt(plain, enc / slug / pre, pw, sl, lang)
                target = dest / pre / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(add_noindex((enc / slug / pre / "index.html").read_text(encoding="utf-8")),
                                  encoding="utf-8")
                made.append("/" + str(target.relative_to(ROOT)).removesuffix("index.html"))
        for u in made:
            print(f"https://panovi.app{u}")
        for s in sorted(skipped):
            keep = os.environ.get("PANOVI_PREVIEW_KEEP_LARGE") == "1"
            print(f"（{'埋めこまず、本物の道のまま残した' if keep else '確認ページに入れなかった'}大きいファイル: {s}）", file=sys.stderr)
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


def existing_dir(slug):
    d = ROOT / "preview"
    if d.is_dir():
        for p in sorted(d.iterdir()):
            if re.fullmatch(re.escape(slug) + r"-[0-9a-f]{10}", p.name):
                return p
    return None


BANNER = ('<div style="position:sticky;top:0;z-index:999;background:#ffcc00;color:#000;font:600 13px/1.4 system-ui,sans-serif;'
          'padding:8px 14px;text-align:center">公開前の確認ページです（枝 {b}）。まだ公開していません。この URL は人に教えないでください</div>')


def prepare(html, wt, new_assets, branch):
    # GA を外す（consent.js が GA と、App Store・SNS の数えを読み込む）
    html = re.sub(r'<!-- Google tag \(gtag\.js\) -->\s*', "", html)
    html = re.sub(r'<script[^>]+src="/consent\.js[^"]*"[^>]*></script>\s*', "", html)
    # 手で書いた古いページ（archive など）の、じかに書いた GA
    html = re.sub(r'<script[^>]+src="https://www\.googletagmanager\.com/gtag/js[^"]*"[^>]*></script>\s*', "", html)
    html = re.sub(r"<script>(?:(?!</script>).)*gtag\('config'(?:(?!</script>).)*</script>\s*", "", html, flags=re.S)
    html = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + BANNER.format(b=branch), html, count=1)
    skipped = set()

    def inline(m):
        url = m.group(2)
        path = url.split("?")[0]
        if path not in new_assets:
            return m.group(0)
        f = wt / path.lstrip("/")
        if not f.is_file() or f.stat().st_size > INLINE_MAX:
            skipped.add(path)
            if f.is_file() and os.environ.get("PANOVI_PREVIEW_KEEP_LARGE") == "1":
                return m.group(0)
            return m.group(1) + "" + m.group(3)
        mime = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        return m.group(1) + f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode() + m.group(3)

    def inline_js(m):
        path = m.group(1)
        f = wt / path.lstrip("/")
        if path not in new_assets or not f.is_file():
            return m.group(0)
        return "<script>" + f.read_text(encoding="utf-8").replace("</script", "<\\/script") + "</script>"

    html = re.sub(r'<script[^>]*\ssrc="(/[^"?]+\.js)(?:\?[^"]*)?"[^>]*></script>', inline_js, html)

    # サイト内検索のページ：検索のもと（/search/index.json など）は確認ページからは読めないので、設定（PANOVI_SEARCH）の中に入れる
    def inline_index(m):
        f = wt / m.group(1).lstrip("/")
        if not f.is_file():
            return m.group(0)
        return '"data": ' + f.read_text(encoding="utf-8").replace("</", "<\\/")

    html = re.sub(r'"index": "(/(?:[a-z]{2}/)?search/index\.json)"', inline_index, html)
    html = re.sub(r'((?:src|poster|href|content)=")(/[^"]+)(")', inline, html)
    return html, skipped


WORDS = {
    "ja": ("公開前の確認", "パスワードを入れてください（panovi の公開前の確認ページ）", "パスワード", "ひらく",
           "パスワードがちがいます", "このブラウザで覚える"),
    "en": ("Preview before publishing", "Enter the password", "Password", "Open", "Wrong password", "Remember me"),
}


def encrypt(plain, outdir, pw, sl, lang):
    w = WORDS["ja" if lang == "ja" else "en"]
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = ["npx", "-y", STATICRYPT, str(plain), "-d", str(outdir), "--short", "--salt", sl, "--remember", "30",
           "--template-title", w[0], "--template-instructions", w[1], "--template-placeholder", w[2],
           "--template-button", w[3], "--template-error", w[4], "--template-remember", w[5],
           "--template-color-primary", "#00c878", "--template-color-secondary", "#04201f"]
    env = dict(os.environ, STATICRYPT_PASSWORD=pw)
    r = subprocess.run(cmd, cwd=plain.parent, env=env, capture_output=True, text=True)
    if r.returncode != 0 or not (outdir / "index.html").is_file():
        fail("staticrypt が失敗しました: " + (r.stderr or r.stdout)[-400:].replace(pw, "***"))


def add_noindex(html):
    if 'name="robots"' not in html:
        html = html.replace("<head>", '<head>\n        <meta name="robots" content="noindex, nofollow" />', 1)
    # パスワードの箱をスマホの幅に収める（staticrypt の型は幅 360px 固定）
    fit = ("<style>.staticrypt-page{width:auto;max-width:392px;padding:8% 16px 0}"
           ".staticrypt-form{padding:32px 24px}</style>")
    if fit not in html:
        html = html.replace("</head>", fit + "\n</head>", 1)
    return html


if __name__ == "__main__":
    main()
