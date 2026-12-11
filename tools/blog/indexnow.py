"""新しいページ・直したページを IndexNow（Bing・Yandex など）に知らせる。GitHub Actions が公開のあとに呼ぶ。

    python3 tools/blog/indexnow.py <git の比較元> [<比較先 = HEAD>] [--dry-run]

送るのは、サイトマップ（sitemap.xml）に載る URL のうち、比較元から見て「新しく載った」か「lastmod が変わった」ものだけ。
（preview/・archive・20/ などはサイトマップに無いので送らない。メニューが変わっただけのページも、lastmod が同じなら送らない）
鍵はサイトの直下の <鍵>.txt（中身も鍵）。Google は IndexNow を使わない（Search Console で頼む）。
返事の番号と中身はいつも出す。200・202 以外（送れなかったときも）は終わりの番号を 1 にする
（Actions の段が赤になる。blog.yml の段は continue-on-error なので、公開は止まらない）。
"""
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SITE_HOST = "panovi.app"
KEY = "662ad7fa50aaab584062a302cd3acb40"
ROOT = Path(__file__).resolve().parent.parent.parent
ENDPOINT = "https://api.indexnow.org/indexnow"


def sitemap(rev):
    """その版の sitemap.xml の {URL: lastmod}。無ければ空。"""
    r = subprocess.run(["git", "show", f"{rev}:sitemap.xml"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return {}
    out = {}
    for block in re.findall(r"<url>(.*?)</url>", r.stdout, re.S):
        loc = re.search(r"<loc>([^<]+)</loc>", block)
        lm = re.search(r"<lastmod>([^<]+)</lastmod>", block)
        if loc:
            out[loc.group(1).strip()] = lm.group(1).strip() if lm else ""
    return out


def changed(base, head):
    old, new = sitemap(base), sitemap(head)
    return sorted(u for u, lm in new.items()
                  if u.startswith(f"https://{SITE_HOST}/") and (u not in old or old[u] != lm))


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    if not args or set(args[0]) <= {"0"}:
        print("比較元が無いので送らない")
        return 0
    urls = changed(args[0], args[1] if len(args) > 1 else "HEAD")
    if not urls:
        print("新しい・直した URL なし（サイトマップの lastmod が同じ）")
        return 0
    print(f"送る URL {len(urls)} 件:", *urls, sep="\n  ")
    if dry:
        print("（--dry-run なので送らない）")
        return 0
    body = json.dumps({"host": SITE_HOST, "key": KEY, "keyLocation": f"https://{SITE_HOST}/{KEY}.txt",
                       "urlList": urls[:10000]}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, text = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # つながらないなど
        print("IndexNow に送れなかった:", e)
        return 1
    print(f"IndexNow の返事: {status}", text[:500] if text else "（本文なし）")
    # 200 = 受けとった、202 = 受けとって鍵を確かめているところ。ほかは失敗（403 鍵・422 URL・429 送りすぎ など）
    return 0 if status in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main())
