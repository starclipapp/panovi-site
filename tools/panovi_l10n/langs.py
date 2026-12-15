"""panovi サイトの言語切替・hreflang を作る部品（ja / en / pt-BR / es）。

build.py（pt・es の生成）と、ja・en ページへの組み込みの両方がこれを使う。
言語を足すときは LANGS と PAGES に1行ずつ足す。
"""

SITE = "https://panovi.app"

# (hreflang / html lang, 自分の言語での名前, 短い記号)
LANGS = [
    ("ja", "日本語", "JA"),
    ("en", "English", "EN"),
    ("pt-BR", "Português", "PT"),
    ("es", "Español", "ES"),
]
X_DEFAULT = "en"

# ページの種類ごとの各言語のパス（サイトの根からの絶対パス）
PAGES = {
    "main": {"ja": "/", "en": "/en/", "pt-BR": "/pt/", "es": "/es/"},
    "privacy": {"ja": "/privacy/", "en": "/en/privacy/",
                "pt-BR": "/pt/privacy/", "es": "/es/privacy/"},
    "viewer": {"ja": "/viewer/", "en": "/viewer/en/",
               "pt-BR": "/viewer/pt/", "es": "/viewer/es/"},
    "guide": {"ja": "/viewer/guide.html", "en": "/viewer/en/guide.html",
              "pt-BR": "/viewer/pt/guide.html", "es": "/viewer/es/guide.html"},
}

LANG_WORD = {"ja": "言語", "en": "Language", "pt-BR": "Idioma", "es": "Idioma"}


def hreflang(kind, indent=""):
    p = PAGES[kind]
    lines = [f'{indent}<link rel="alternate" hreflang="{code}" href="{SITE}{p[code]}">'
             for code, _, _ in LANGS]
    lines.append(f'{indent}<link rel="alternate" hreflang="x-default" href="{SITE}{p[X_DEFAULT]}">')
    return "\n".join(lines)


def _a(kind, code, label, cur, extra=""):
    href = PAGES[kind][code]
    current = ' aria-current="page"' if code == cur else ""
    return f'<a href="{href}" lang="{code}" hreflang="{code}"{current}{extra}>{label}</a>'


GLOBE = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
         'aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9'
         'M12 3c-2.5 2.7-3.8 5.7-3.8 9s1.3 6.3 3.8 9"/></svg>')


def lang_menu(cur, hrefs):
    """上の帯の言語切替（プルダウン）。押すと4言語を自分の言葉で並べる。スマホでも出す。
    hrefs: 言語コード → そのページの各言語のURL。"""
    short = dict((c, s) for c, _, s in LANGS)[cur]
    links = "".join(f'<a href="{hrefs[c]}" lang="{c}" hreflang="{c}"{" aria-current=\"page\"" if c == cur else ""}>{name}</a>'
                    for c, name, _ in LANGS)
    return (f'<details class="nav-lang"><summary aria-label="{LANG_WORD[cur]}: {short}">{GLOBE}{short}</summary>'
            f'<div class="nav-lang-list">{links}</div></details>')


def nav(cur):
    """トップページの上の帯の言語切替。"""
    return lang_menu(cur, PAGES["main"])


# 言語切替の見た目と、外を押したら閉じる動き（トップ・ブログ共通）
LANG_MENU_CSS = (
    ".nav-lang{position:relative}"
    ".nav-lang summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:6px;font-size:12.5px;"
    "letter-spacing:.08em;color:var(--dim);padding:6px 11px;border-radius:999px;border:1px solid var(--rule);transition:.2s}"
    ".nav-lang summary::-webkit-details-marker{display:none}"
    ".nav-lang summary::after{content:\"\";width:5px;height:5px;border-right:1.5px solid currentColor;"
    "border-bottom:1.5px solid currentColor;transform:translateY(-2px) rotate(45deg);margin-left:2px}"
    ".nav-lang[open] summary,.nav-lang summary:hover{color:var(--paper);border-color:rgba(244,243,238,.34)}"
    ".nav-lang-list{position:absolute;right:0;top:calc(100% + 8px);min-width:160px;padding:6px;display:flex;"
    "flex-direction:column;background:#062b29;border:1px solid var(--rule);border-radius:12px;"
    "box-shadow:0 16px 44px rgba(0,0,0,.45);z-index:70}"
    ".nav-lang-list a{padding:8px 12px;border-radius:8px;font-size:14px;letter-spacing:.02em;color:var(--paper);"
    "text-decoration:none;white-space:nowrap}"
    ".nav-lang-list a:hover{background:rgba(244,243,238,.08)}"
    ".nav-lang-list a[aria-current]{color:var(--green);pointer-events:none}"
)
LANG_MENU_JS = ("<script>document.addEventListener('click',function(e){document.querySelectorAll('details.nav-lang[open],details.nav-menu[open]')"
                ".forEach(function(d){if(!d.contains(e.target)||e.target.closest('a'))d.removeAttribute('open');});});</script>")


def foot(cur, kind="main"):
    """フッタ（スマホでも見える）。各言語を自分の言葉で。"""
    links = "".join(_a(kind, c, name, cur) for c, name, _ in LANGS)
    return f'<span class="foot-lang" role="group" aria-label="{LANG_WORD[cur]}">{links}</span>'


def others(kind, cur, sep=" · "):
    """今の言語以外へのリンクを区切りで並べる（プライバシー・ガイド用）。"""
    return sep.join(_a(kind, c, name, cur) for c, name, _ in LANGS if c != cur)



# ───── 上の帯のメニュー（≡）。せまい幅（900px 以下）で、帯からはみ出した行き先を全部ここに入れる ─────
# トップ・ブログ（生成器）・viewer・使い方の全ページで同じ形。pt・es は build.py が en の形をこれで置きかえる
BLOG_PATH = {"ja": "/blog/", "en": "/en/blog/", "pt-BR": "/pt/blog/", "es": "/es/blog/"}
FAQ_PATH = {"ja": "/faq/", "en": "/en/faq/", "pt-BR": "/pt/faq/", "es": "/es/faq/"}
SEARCH_PATH = {"ja": "/search/", "en": "/en/search/", "pt-BR": "/pt/search/", "es": "/es/search/"}
SEARCH_WORD = {"ja": "サイト内を検索", "en": "Search", "pt-BR": "Buscar", "es": "Buscar"}  # メニューと、上の帯の虫めがねの名前
MENU_WORDS = {  # メニュー, panovi について, 使い方, 料金, ガイド, FAQ
    "ja": ("メニュー", "panovi について", "使い方", "料金", "ガイド", "FAQ"),
    "en": ("Menu", "About panovi", "How it works", "Pricing", "Guides", "FAQ"),
    "pt-BR": ("Menu", "Sobre o panovi", "Como funciona", "Preços", "Guias", "FAQ"),
    "es": ("Menú", "Acerca de panovi", "Cómo funciona", "Precios", "Guías", "FAQ"),
}
MENU_ICON = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
             'stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def viewer_link(cur, extra=""):
    """帯の panovi viewer へのボタン。せまい幅では「viewer」だけにする（.nv-pre を隠す）。4言語とも同じ字。"""
    return f'<a href="{PAGES["viewer"][cur]}" class="nav-viewer"{extra}><span class="nv-pre">panovi </span>viewer</a>'



# ───── YouTube・X（公式は1つずつ。英語・pt・es のページも同じ @panoviapp）─────
YOUTUBE_URL = "https://www.youtube.com/@panoviapp"
X_URL = "https://x.com/panoviapp"
YT_ICON = ('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2C0 8.1 0 12 0 12s0 3.9.5 5.8a3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1c.5-1.9.5-5.8.5-5.8s0-3.9-.5-5.8zM9.6 15.6V8.4l6.2 3.6-6.2 3.6z"/></svg>')
X_ICON = ('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M18.2 2.3h3.3l-7.2 8.3 8.5 11.2h-6.6l-5.2-6.8-6 6.8H1.7l7.7-8.8L1.3 2.3H8l4.7 6.2 5.5-6.2zm-1.1 17.5h1.8L7.1 4.1h-2l12 15.7z"/></svg>')
SNS_WORDS = {  # 長い字（トップの節で使う）
    "ja": ("YouTube で見る", "X でフォロー", "panovi で撮った映像は YouTube に。新しい機能のお知らせは X に。"),
    "en": ("Watch on YouTube", "Follow on X", "Watch panovi videos on YouTube, and follow us on X for news about new features."),
    "pt-BR": ("Assistir no YouTube", "Seguir no X", "Veja vídeos feitos com o panovi no YouTube e siga o X para saber das novidades."),
    "es": ("Ver en YouTube", "Seguir en X", "Mira videos hechos con panovi en YouTube y sigue X para conocer las novedades."),
}


def sns_buttons(cur="en", long=False):
    """YouTube・X のボタン2つ。外へは別のタブ。押された数は consent.js が sns_click で数える（data-sns）。
    long=False は字が「YouTube」「X」だけで、どの言語でも同じ形。"""
    yt, x = (SNS_WORDS[cur][0], SNS_WORDS[cur][1]) if long else ("YouTube", "X")
    return (f'<span class="sns"><a class="sns-btn" href="{YOUTUBE_URL}" target="_blank" rel="noopener" data-sns="youtube">{YT_ICON}{yt}</a>'
            f'<a class="sns-btn" href="{X_URL}" target="_blank" rel="noopener" data-sns="x">{X_ICON}{x}</a></span>')


SNS_CSS = (
    ".sns{display:inline-flex;flex-wrap:wrap;gap:8px}"
    ".sns a.sns-btn{display:inline-flex;align-items:center;gap:7px;min-height:40px;padding:0 14px;border-radius:999px;"
    "border:1px solid rgba(244,243,238,.22);color:#f4f3ee;font-size:13.5px;font-weight:600;line-height:1;text-decoration:none;white-space:nowrap}"
    ".sns a.sns-btn:hover{border-color:#00f994;background:rgba(0,249,148,.08)}"
    ".sns a.sns-btn svg{width:16px;height:16px;flex:none}"
    ".nav-menu-sns{margin-top:6px;padding:8px 6px 2px;border-top:1px solid rgba(244,243,238,.13)}"
    ".sns-cta{margin-top:28px;display:flex;flex-wrap:wrap;align-items:center;gap:12px 18px}"
    ".sns-cta p{margin:0;color:#9fb0ac;font-size:14.5px;max-width:30em}"
)


def site_menu(cur, hrefs, here=""):
    """≡ のメニュー。cur: 言語コード（ja / en / pt-BR / es）、hrefs: 言語コード → このページの各言語の URL、
    here: いまのページの URL（同じ行き先に aria-current を付ける）。"""
    w = MENU_WORDS[cur]
    home = PAGES["main"][cur]
    items = [(home, w[1]), (home + "#how", w[2]), (home + "#price", w[3]),
             (BLOG_PATH[cur], w[4]), (FAQ_PATH[cur], w[5]), (SEARCH_PATH[cur], SEARCH_WORD[cur]),
             (PAGES["viewer"][cur], "panovi viewer")]
    links = "".join(f'<a href="{h}"{" aria-current=\"page\"" if h == here else ""}>{t}</a>' for h, t in items)
    langs = "".join(f'<a href="{hrefs[c]}" lang="{c}" hreflang="{c}"{" aria-current=\"page\"" if c == cur else ""}>{name}</a>'
                    for c, name, _ in LANGS)
    return (f'<details class="nav-menu"><summary aria-label="{w[0]}">{MENU_ICON}</summary>'
            f'<div class="nav-menu-list">{links}'
            f'<div class="nav-menu-sns">{sns_buttons(cur)}</div>\n'
            # ↑ 行を分ける（URL の // と「日本語」を同じ行に置くと、pt・es を作るときにコメントとして消されるため）
            f'<div class="nav-menu-lang" role="group" aria-label="{LANG_WORD[cur]}">{langs}</div></div></details>')


# メニューの見た目（色は直に書く。トップ・ブログ・viewer で同じ）
MENU_CSS = (
    ".nav-menu{position:relative;display:none;flex:none}"
    ".nav-menu summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:center;"
    "width:44px;height:44px;border-radius:999px;border:1px solid rgba(244,243,238,.13);color:#f4f3ee}"
    ".nav-menu summary::-webkit-details-marker{display:none}"
    ".nav-menu[open] summary,.nav-menu summary:hover{border-color:rgba(244,243,238,.34);background:rgba(244,243,238,.08)}"
    ".nav-menu-list{position:absolute;right:0;top:calc(100% + 8px);width:min(270px,calc(100vw - 32px));padding:6px;"
    "display:flex;flex-direction:column;background:#062b29;border:1px solid rgba(244,243,238,.13);border-radius:12px;"
    "box-shadow:0 16px 44px rgba(0,0,0,.45);z-index:70}"
    ".nav-menu-list a{display:block;padding:11px 12px;border-radius:8px;font-size:15px;line-height:1.4;color:#f4f3ee;"
    "text-decoration:none;white-space:nowrap}"
    ".nav-menu-list a:hover{background:rgba(244,243,238,.08)}"
    ".nav-menu-list a[aria-current]{color:#00f994}"
    ".nav-menu-lang{display:flex;flex-wrap:wrap;gap:0 2px;margin-top:6px;padding-top:6px;border-top:1px solid rgba(244,243,238,.13)}"
    ".nav-menu-lang a{padding:9px 10px;font-size:13.5px}"
    "@media(max-width:900px){.nav-menu{display:block}}"
)



# ───── viewer・使い方のページの上の帯（ほかのページと同じ行き先。ビューアの画面をせばめないよう、上に貼りつけない）─────
APPSTORE_URL = {"ja": "https://apps.apple.com/jp/app/id6797261654"}
APPSTORE_ANY_URL = "https://apps.apple.com/app/id6797261654"


def site_nav(cur, kind):
    """kind: "viewer" か "guide"。見た目は /viewer/site-nav.css。"""
    w = MENU_WORDS[cur]
    here = PAGES[kind][cur]
    cur_attr = ' aria-current="page"' if kind == "viewer" else ""
    return (f'<header class="site-nav"><div class="site-nav-in">'
            f'<a class="site-brand" href="{PAGES["main"][cur]}"><img src="/img/icon.png" alt="" width="28" height="28"><b>panovi</b></a>'
            f'<nav class="site-nav-links"><div class="nav-read"><a href="{BLOG_PATH[cur]}">{w[4]}</a><a href="{FAQ_PATH[cur]}">{w[5]}</a>'
            f'{viewer_link(cur, cur_attr)}</div>'
            f'<a class="site-nav-app" href="{APPSTORE_URL.get(cur, APPSTORE_ANY_URL)}" data-appstore="nav">App Store</a>\n'
            # ↑ 行を分ける: pt・es を作るとき、日本語のある行の「//」から後ろはコメントとして消されるため（URL と「日本語」を同じ行に置かない）
            f'{site_menu(cur, PAGES[kind], here)}</nav></div></header>')


def viewer_menu(cur, indent="            "):
    """ビューアの上の欄。幅が狭いので、記号1つのボタン + 開くと4言語。"""
    short = dict((c, s) for c, _, s in LANGS)[cur]
    items = "\n".join(f"{indent}    " + _a("viewer", c, name, cur) for c, name, _ in LANGS)
    return (f'<details class="lang-menu">\n'
            f'{indent}  <summary class="guide-link" aria-label="{LANG_WORD[cur]}: {short}">{short}</summary>\n'
            f'{indent}  <div class="lang-menu-list">\n{items}\n{indent}  </div>\n'
            f'{indent}</details>')
