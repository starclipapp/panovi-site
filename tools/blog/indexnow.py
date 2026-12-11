"""新しいページ・直したページを IndexNow（Bing・Yandex など）に知らせる。GitHub Actions が公開のあとに呼ぶ。

    python3 tools/blog/indexnow.py <git の比較元> [<比較先 = HEAD>] [--dry-run] [--wait-live]

--wait-live: 送る前に、公開のサイトの sitemap.xml が比較先と同じになるまで待つ（最大15分）。

送るのは、サイトマップ（sitemap.xml）に載る URL のうち、比較元から見て「新しく載った」か「lastmod が変わった」ものだけ。
（preview/・archive・20/ などはサイトマップに無いので送らない。メニューが変わっただけのページも、lastmod が同じなら送らない）
鍵はサイトの直下の <鍵>.txt（中身も鍵）。Google は IndexNow を使わない（Search Console で頼む）。
返事の番号と中身はいつも出す。200・202 以外（送れなかったときも）は終わりの番号を 1 にする
（Actions の段が赤になる。blog.yml の段は continue-on-error なので、公開は止まらない）。
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SITE_HOST = "panovi.app"
KEY = "662ad7fa50aaab584062a302cd3acb40"
ROOT = Path(__file__).resolve().parent.parent.parent
ENDPOINT = "https://api.indexnow.org/indexnow"


NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def parse(text):
    """sitemap.xml の文字から {URL: lastmod}。XML がこわれていれば止まる。"""
    out = {}
    for u in ET.fromstring(text).findall("s:url", NS):
        loc, lm = u.find("s:loc", NS), u.find("s:lastmod", NS)
        out[loc.text.strip()] = lm.text.strip() if lm is not None and lm.text else ""
    return out


def sitemap(rev):
    """その版の sitemap.xml の {URL: lastmod}。版が無ければ止まる。版にサイトマップが無いときだけ空。"""
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"], cwd=ROOT,
                      capture_output=True).returncode != 0:
        raise SystemExit(f"git の版が無い: {rev}")
    r = subprocess.run(["git", "show", f"{rev}:sitemap.xml"], cwd=ROOT, capture_output=True, text=True)
    return parse(r.stdout) if r.returncode == 0 else {}


def wait_live(head, urls, minutes=15):
    """公開のサイト（GitHub Pages）の sitemap.xml で、送る URL の lastmod が送る版と同じになるまで待つ（まだ出ていないページを知らせない）。"""
    new = sitemap(head)
    want = {u: new[u] for u in urls}
    end = time.time() + minutes * 60
    while True:
        try:
            req = urllib.request.Request(f"https://{SITE_HOST}/sitemap.xml?v={int(time.time())}",
                                         headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=30) as r:
                live = parse(r.read().decode("utf-8"))
                if all(live.get(u) == lm for u, lm in want.items()):
                    print("公開のサイトに出たのを確かめた")
                    return True
        except Exception as e:
            print("公開のサイトを読めなかった:", e)
        if time.time() > end:
            print(f"{minutes}分待っても、公開のサイトのサイトマップが新しくならない（GitHub Pages が出ていない？）")
            return False
        time.sleep(30)


def changed(base, head):
    old, new = sitemap(base), sitemap(head)
    return sorted(u for u, lm in new.items()
                  if u.startswith(f"https://{SITE_HOST}/") and (u not in old or old[u] != lm))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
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
    if "--wait-live" in sys.argv and not wait_live(args[1] if len(args) > 1 else "HEAD", urls):
        return 1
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
