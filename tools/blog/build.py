"""panovi の使い方ガイド（ブログ・4言語）を content/blog/ の原稿から作る。

    python3 tools/blog/build.py                 # 今日（日本時間）までの記事を公開する
    python3 tools/blog/build.py --today 2026-12-25   # その日になったつもりで作る
    python3 tools/blog/build.py --preview DIR   # 予約・下書きも含めて DIR に丸ごと作る（確認用）

★原稿が正。blog/ en/blog/ pt/blog/ es/blog/ と feed.xml は手で直さず、原稿を直して作り直す。
  ふだんは tools/build_site.sh から呼ぶ（多言語の生成 → ブログ → 検査の順）。

原稿の置き方（くわしくは content/blog/README.md）:
  content/blog/<slug>/meta.txt   date / category / image / order / draft
  content/blog/<slug>/ja.md en.md pt.md es.md   それぞれ title / description / image_alt と本文

予約公開: meta の date が今日（日本時間）より先の記事は作らない。
  毎朝 GitHub Actions がこれを動かすので、date を書いて push しておけばその日に出る。

作るもの:
  - 記事ページと一覧ページ（4言語）、RSS（4言語）
  - sitemap.xml の <!-- blog:start --> 〜 <!-- blog:end --> の間
  - トップページ（4言語）の <!-- blog:latest:start --> 〜 <!-- blog:latest:end --> の間（入門＋新しい2本）
  - トップページ（4言語）の <!-- seo:start --> 〜 <!-- seo:end --> の間（keywords と、画面の FAQ から作る FAQPage）
  - llms.txt（AI 向けの案内。アプリの要点と4言語の記事一覧）
"""
import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
SITE_ROOT = HERE.parent.parent
CONTENT = SITE_ROOT / "content" / "blog"
sys.path.insert(0, str(HERE.parent / "panovi_l10n"))
import langs as L  # noqa: E402

SITE = L.SITE
GENERATOR = "panovi-blog"
JP = re.compile(r"[぀-ヿ㐀-鿿＀-￯　-〿]")
APPSTORE_JP = "https://apps.apple.com/jp/app/id6797261654"
APPSTORE_ANY = "https://apps.apple.com/app/id6797261654"

# 日本語のフッタに置く、姉妹サイト「撮り方くらべ」へのリンク（自分たちのサイトだと分かる字。nofollow は付けない）
TORIKATA_FOOT = '\n  <a href="https://torikata.pages.dev/">撮り方くらべ（panovi の開発者が運営）</a>'

# 運営会社（会社ページ・フッタ・構造化データの唯一の情報源）
COMPANY_NAME = {"ja": "金子電器株式会社", "en": "Kaneko Denki Co., Ltd."}  # 英語の正式表記は無いので、この形に決めた（2026-11-13）
COMPANY_ADDR = {"ja": "広島県広島市安芸区中野4丁目15-5", "en": "4-15-5 Nakano, Aki-ku, Hiroshima-shi, Hiroshima, Japan"}
COMPANY_PAGE_DATE = "2026-12-03"  # 会社ページを直したらここも直す（サイトマップの lastmod）


def company_name(lang):
    return COMPANY_NAME["ja" if lang == "ja" else "en"]


YOUTUBE = "https://www.youtube.com/@panoviapp"  # panovi の公式チャンネル（2026-11-14 開設）


YT_WATCH = {"ja": "YouTube で見る", "en": "Watch on YouTube", "pt": "Ver no YouTube", "es": "Ver en YouTube"}


def yt_lite(vid, thumb, title, cap_html, lang):
    """YouTube の動画を、押したときだけ読みこむ形で出す（トップのページも同じ HTML を手で書いている）。
    押すまでは手元のサムネイル画像と再生の印だけ。押すと youtube-nocookie の iframe に入れかわる。"""
    js = ("var f=document.createElement('iframe');"
          f"f.src='https://www.youtube-nocookie.com/embed/{vid}?autoplay=1&amp;rel=0';"
          "f.title=this.getAttribute('aria-label');"
          "f.allow='accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture; fullscreen';"
          "f.allowFullscreen=true;"
          "f.style.cssText='display:block;width:100%;aspect-ratio:16/9;border:0;border-radius:12px;background:#000';"
          "this.replaceWith(f)")
    return (f'<figure class="yt" style="margin:1.4em 0 0">'
            f'<button type="button" aria-label="{esc(title)}" onclick="{js}" '
            f'style="position:relative;display:block;width:100%;aspect-ratio:16/9;padding:0;border:0;border-radius:12px;overflow:hidden;background:#000;cursor:pointer">'
            f'<img src="{esc(thumb)}" alt="" loading="lazy" style="display:block;width:100%;height:100%;object-fit:cover">'
            f'<svg viewBox="0 0 68 48" width="68" height="48" aria-hidden="true" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%)">'
            f'<path d="M66.5 7.7a8.5 8.5 0 0 0-6-6C55.2.3 34 .3 34 .3s-21.2 0-26.5 1.4a8.5 8.5 0 0 0-6 6C.1 13 .1 24 .1 24s0 11 1.4 16.3a8.5 8.5 0 0 0 6 6C12.8 47.7 34 47.7 34 47.7s21.2 0 26.5-1.4a8.5 8.5 0 0 0 6-6C67.9 35 67.9 24 67.9 24s0-11-1.4-16.3z" fill="#f00"/>'
            f'<path d="M45 24 27 14v20z" fill="#fff"/></svg></button>'
            f'<figcaption>{cap_html}{"（" if lang == "ja" else " ("}<a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">{esc(YT_WATCH[lang])}</a>{"）" if lang == "ja" else ")"}</figcaption></figure>')
# 記事に入れる YouTube の長い動画。{{youtube:…}} で使う動画は、ここに書く（VideoObject と章の Clip を作る）。
# 日付・長さ・章は YouTube の動画のページ（説明の「▼ 章」）と同じにする。章は (始まりの秒, 名前)
VIDEOS = {
    "UyeL0Yb3UUE": {
        "upload": "2026-12-07T06:01:08-08:00", "seconds": 166,
        "desc": "iPhone を三脚に置いておくだけで、少年サッカーの試合をピッチ全体まで高画質に録画し、見るときにわが子へ寄るまでの流れ。panovi（パノビ）の使い方。",
        "chapters": [(0, "置いておくだけで、ピッチ全体を高画質に録画"), (20, "用意する物：iPhone 2台（1台は借りてもOK）・三脚・2台を並べる金具"),
                     (38, "三脚を置く場所"), (54, "2台をつなぐ（QR コード）"), (72, "両ゴールが入っているかを見る"),
                     (84, "撮る：あとは試合を見て応援"), (98, "送る：2台のあいだで直接。携帯のギガは使わない"),
                     (114, "つなぐ：帰りの車の中で、ネットなしで"), (128, "見る：ダブルタップで、わが子へ寄る"), (144, "パソコンで見る")]},
    "w-2SeCx-Tz8": {
        "upload": "2026-12-10T01:00:14-08:00", "seconds": 146,
        "desc": "サッカーの試合を撮るときの、三脚を置く場所（ハーフウェーラインの延長）と高さ（なるべく高く）、左右の写る範囲を真ん中で少し重ねる合わせ方、撮ったあとダブルタップで寄って見る方法。panovi（パノビ）の使い方。",
        # 章は YouTube の決まり（1つ10秒以上）に合わせた8つ（W316、marketing f7edf72 の README と同じ）
        "chapters": [(0, "ゴール前から、ピッチ全体へ"), (13, "用意する物・三脚を置く場所・高さ（iPhone の1台は借りてもOK）"),
                     (31, "左右の向きの合わせ方"), (47, "つなぐ・両ゴールが入っているかを見る"), (61, "撮る：あとは三脚に触らない"),
                     (75, "送る・つなぐ"), (99, "安心して応援できる"), (121, "見る：ダブルタップで寄る")]},
}


def video_ld(videos):
    """本文に入れた YouTube の動画から、VideoObject（章は Clip）を作る。videos: [(動画のID, サムネイル, 題)]"""
    out = ""
    seen = {}
    for vid, thumb, title in videos:   # 同じ動画は1つだけ（題・画像がちがえば止める）
        if vid in seen:
            if seen[vid] != (thumb, title):
                fail(f"同じ動画 {vid} に、ちがう題・サムネイルを書いている")
            continue
        seen[vid] = (thumb, title)
        v = VIDEOS[vid]
        ch = v["chapters"]
        starts = [t for t, _ in ch]
        if starts[0] != 0 or starts != sorted(set(starts)) or starts[-1] >= v["seconds"]:
            fail(f"VIDEOS {vid}: 章の秒は 0 から始め、重ねず小さい順に、動画の長さより前に")
        clips = [{"@type": "Clip", "name": name, "startOffset": t,
                  "endOffset": ch[i + 1][0] if i + 1 < len(ch) else v["seconds"],
                  "url": f"https://www.youtube.com/watch?v={vid}&t={t}s"} for i, (t, name) in enumerate(ch)]
        m, sec = divmod(v["seconds"], 60)
        out += ld({"@context": "https://schema.org", "@type": "VideoObject", "name": title, "description": v["desc"],
                   "thumbnailUrl": [SITE + thumb], "uploadDate": v["upload"], "duration": f"PT{m}M{sec}S",
                   "embedUrl": f"https://www.youtube.com/embed/{vid}", "url": f"https://www.youtube.com/watch?v={vid}",
                   "inLanguage": "ja", "publisher": {"@type": "Organization", "name": "panovi", "url": YOUTUBE},
                   "hasPart": clips})
    return out


X_URL = "https://x.com/panoviapp"  # panovi の公式 X（2026-11-24 開設）


def company_org(lang):
    """構造化データの Organization（運営会社）。"""
    if lang == "ja":
        addr = {"@type": "PostalAddress", "addressCountry": "JP", "addressRegion": "広島県",
                "addressLocality": "広島市安芸区", "streetAddress": "中野4丁目15-5"}
    else:
        addr = {"@type": "PostalAddress", "addressCountry": "JP", "addressRegion": "Hiroshima",
                "addressLocality": "Aki-ku, Hiroshima-shi", "streetAddress": "4-15-5 Nakano"}
    return {"@type": "Organization", "name": company_name(lang), "address": addr,
            "brand": {"@type": "Brand", "name": "panovi"}, "url": SITE + LANGS[lang][1] + "company/",
            "sameAs": [YOUTUBE, X_URL]}


# 原稿のファイル名の言語 → (html lang / hreflang, サイトのパスの頭)
LANGS = {
    "ja": ("ja", "/"),
    "en": ("en", "/en/"),
    "pt": ("pt-BR", "/pt/"),
    "es": ("es", "/es/"),
}
VIEWER = {"ja": "/viewer/", "en": "/viewer/en/", "pt": "/viewer/pt/", "es": "/viewer/es/"}
HOME_FILE = {"ja": "index.html", "en": "en/index.html", "pt": "pt/index.html", "es": "es/index.html"}
VIEWER = {"ja": "/viewer/", "en": "/viewer/en/", "pt": "/viewer/pt/", "es": "/viewer/es/"}
# 上の帯の panovi viewer へのリンクの名前（何ができるかが分かる言葉。正式名は title に）
VIEWER_GUIDE = {"ja": "/viewer/guide.html", "en": "/viewer/en/guide.html",
                "pt": "/viewer/pt/guide.html", "es": "/viewer/es/guide.html"}
NAMES = {code: (name, short) for code, name, short in L.LANGS}

CATEGORIES = ["start", "tips", "everyday", "sports", "news"]
CAT = {
    "start":    {"ja": "はじめて", "en": "Getting started", "pt": "Primeiros passos", "es": "Primeros pasos"},
    "tips":     {"ja": "撮影のコツ", "en": "Tips", "pt": "Dicas", "es": "Consejos"},
    "everyday": {"ja": "普段使い", "en": "Everyday", "pt": "Dia a dia", "es": "Día a día"},
    "sports":   {"ja": "スポーツ", "en": "Sports", "pt": "Esportes", "es": "Deportes"},
    "news":     {"ja": "新機能・お知らせ", "en": "What’s new", "pt": "Novidades", "es": "Novedades"},
}

# 分類ごとのページ（/blog/<分類>/）の題とリード。記事が2本以上ある言語だけ作る
CAT_PAGE = {
    "sports": {
        "ja": ("サッカー・スポーツの試合を撮る", "少年サッカーの試合を、iPhone 2台を三脚に置いたまま両ゴールまで撮る方法と、撮ったあとの見方。置き場所・カメラ選び・チームでの共有までまとめました。"),
        "en": ("Filming soccer and sports matches", "How to film a whole youth soccer match with two iPhones left on a tripod, goal to goal — where to set up, what to film with, and how to watch it afterward."),
        "pt": ("Filmar jogos de futebol e esportes", "Como filmar um jogo de futebol infantil inteiro com dois iPhones parados no tripé, de gol a gol: onde posicionar, o que usar e como assistir depois."),
        "es": ("Grabar partidos de fútbol y deportes", "Cómo grabar un partido de fútbol infantil completo con dos iPhone fijos en un trípode, de portería a portería: dónde colocarlos, con qué grabar y cómo verlo después."),
    },
    "start": {
        "ja": ("はじめての panovi — 使い方の基本", "panovi（パノビ）で最初の1本を撮るまで。2台のつなぎ方、三脚の置き方、iPhoneの貸し借り、パノラマ動画の撮り方の基本をまとめました。"),
        "en": ("Getting started with panovi", "Everything for your first video: connecting two iPhones, setting up the tripod, borrowing a second iPhone, and the basics of panoramic video."),
        "pt": ("Primeiros passos com o panovi", "Tudo para o seu primeiro vídeo: conectar dois iPhones, montar o tripé, pedir um iPhone emprestado e o básico do vídeo panorâmico."),
        "es": ("Primeros pasos con panovi", "Todo para tu primer video: conectar dos iPhone, preparar el trípode, pedir prestado un iPhone y lo básico del video panorámico."),
    },
    "everyday": {
        "ja": ("運動会・発表会・普段の記録", "運動会や発表会、子どもの普段の一場面を、端から端まで残す撮り方。客席からの置き場所や、短い演目が続く日のコツなど。"),
        "en": ("Sports days, recitals and everyday moments", "How to keep the whole scene at school events, recitals and everyday moments, and where to set up from the audience."),
        "pt": ("Eventos da escola, apresentações e o dia a dia", "Como guardar a cena inteira em eventos da escola, apresentações e momentos do dia a dia, e onde posicionar o tripé na plateia."),
        "es": ("Festivales, presentaciones y el día a día", "Cómo guardar toda la escena en festivales escolares, presentaciones y momentos del día a día, y dónde poner el trípode desde el público."),
    },
    "tips": {
        "ja": ("撮影のコツ", "旅行の景色など、panovi（パノビ）でもっと広く、きれいに撮るためのコツ。"),
        "en": ("Shooting tips", "Tips for shooting wider and cleaner with panovi, from travel views and more."),
        "pt": ("Dicas de gravação", "Dicas para gravar mais amplo e mais bonito com o panovi, de paisagens de viagem e mais."),
        "es": ("Consejos para grabar", "Consejos para grabar más amplio y más limpio con panovi, desde paisajes de viaje y más."),
    },
    "news": {
        "ja": ("新機能・お知らせ", "panovi（パノビ）の新しい機能と、お知らせ。iPhone 1台で撮る、2台で約190度など。"),
        "en": ("What’s new in panovi", "New features and announcements, such as shooting with one iPhone and about 190° with two."),
        "pt": ("Novidades do panovi", "Novos recursos e avisos, como gravar com um iPhone só e cerca de 190° com dois."),
        "es": ("Novedades de panovi", "Nuevas funciones y avisos, como grabar con un solo iPhone y cerca de 190° con dos."),
    },
}
CAT_UI = {"ja": ("分類ごとに見る", "まずはこの記事", "{}の記事をすべて見る →"),
          "en": ("Browse by topic", "Start with this", "See all {} guides →"),
          "pt": ("Ver por tema", "Comece por este", "Ver todos os guias de {} →"),
          "es": ("Ver por tema", "Empieza por este", "Ver todas las guías de {} →")}
CAT_MIN = 2  # 記事がこの本数より少ない分類はページを作らない（中身の薄いページにしない）

# 画面の決まり文句
UI = {
    "ja": {
        "nav": "ガイド", "home": "panovi について", "blog_title": "panovi ガイド — 使い方とヒント",
        "blog_lead": "はじめての1本から、旅行やスポーツで使うコツ、新しい機能まで。panovi を使いこなすための記事をまとめています。",
        "blog_desc": "三脚に置くだけで、コートやピッチの全体を高画質に録画できるパノラマ動画（パノラマビデオ）のアプリ panovi の使い方ガイド。運動会・旅行・サッカーで使うコツや新機能のお知らせ。",
        "post_link": "くわしい手順", "all": "すべて", "latest": "ガイド", "latest_more": "記事をすべて見る",
        "latest_lead": "はじめての1本から、旅行やスポーツで使うコツまで。",
        "start_here": "まずはここから", "read": "読む",
        "cta_h": "panovi を試してみる", "cta_p": "基本無料で使えます。",
        "cta_btn": "App Store で入手", "back": "記事の一覧へ", "feed": "RSS", "price": "料金",
        "foot_note": "撮った映像は、あなたのiPhoneの中だけに。", "privacy": "プライバシーポリシー",
        "company": "運営会社", "company_title": "運営会社", "faq": "FAQ", "faq_lead": "panovi について、よく聞かれることをまとめました。準備するもの、撮り方、料金、うまくいかないときまで。", "faq_desc": "三脚に置くだけで、コートやピッチの全体を高画質に録画できるパノラマ動画（パノラマビデオ）のアプリ panovi のよくある質問。必要なもの、撮影の長さ、サッカーの試合の撮り方、料金、プライバシーまで。", "faq_more": "すべての質問を見る", "toc": "目次",
        "lang": "言語", "scheduled": "予約", "draft": "下書き",
        "suffix": "panovi パノラマ動画アプリ",
    },
    "en": {
        "nav": "Guides", "home": "About panovi", "blog_title": "panovi guides — how-tos and tips",
        "blog_lead": "From your first video to tips for travel and sports, plus what’s new. Everything you need to get the most out of panovi.",
        "blog_desc": "How to use panovi, the panoramic video app that turns two iPhones into one ultra-wide video: guides, tips for sports days, travel and soccer, and news.",
        "post_link": "Step-by-step guide", "all": "All", "latest": "Guides", "latest_more": "See all guides",
        "latest_lead": "From your first video to tips for travel and sports.",
        "start_here": "Start here", "read": "Read",
        "cta_h": "Try panovi", "cta_p": "Free to start.",
        "cta_btn": "Get it on the App Store", "back": "All guides", "feed": "RSS", "price": "Pricing",
        "foot_note": "Your footage stays on your iPhones.", "privacy": "Privacy Policy",
        "company": "Company", "company_title": "Company", "faq": "FAQ", "faq_lead": "Common questions about panovi — what you need, how to shoot, pricing, and what to do when something goes wrong.", "faq_desc": "FAQ for panovi, the app that makes panoramic video with two iPhones: what you need, recording length, filming a whole soccer match, pricing and privacy.", "faq_more": "See all questions", "toc": "Contents",
        "lang": "Language", "scheduled": "Scheduled", "draft": "Draft",
        "suffix": "panovi panoramic video app",
    },
    "pt": {
        "nav": "Guias", "home": "Sobre o panovi", "blog_title": "Guias do panovi — como usar e dicas",
        "blog_lead": "Do primeiro vídeo às dicas para viagens e esportes, além das novidades. Tudo para você aproveitar o panovi ao máximo.",
        "blog_desc": "Como usar o panovi, o app de vídeo panorâmico que transforma dois iPhones em um vídeo ultra-amplo: guias, dicas para viagens e futebol, e novidades.",
        "post_link": "Passo a passo", "all": "Todos", "latest": "Guias", "latest_more": "Ver todos os guias",
        "latest_lead": "Do primeiro vídeo às dicas para viagens e esportes.",
        "start_here": "Comece por aqui", "read": "Ler",
        "cta_h": "Experimente o panovi", "cta_p": "Grátis para começar.",
        "cta_btn": "Baixar na App Store", "back": "Todos os guias", "feed": "RSS", "price": "Preços",
        "foot_note": "Suas gravações ficam só nos seus iPhones.", "privacy": "Política de Privacidade",
        "company": "Empresa", "company_title": "Empresa responsável", "faq": "FAQ", "faq_lead": "As perguntas mais comuns sobre o panovi: o que você precisa, como gravar, preços e o que fazer quando algo não dá certo.", "faq_desc": "Perguntas frequentes sobre o panovi, o app que faz vídeo panorâmico com dois iPhones: o que precisa, tempo de gravação, como filmar um jogo de futebol inteiro, preços e privacidade.", "faq_more": "Ver todas as perguntas", "toc": "Índice",
        "lang": "Idioma", "scheduled": "Agendado", "draft": "Rascunho",
        "suffix": "panovi, app de vídeo panorâmico",
    },
    "es": {
        "nav": "Guías", "home": "Acerca de panovi", "blog_title": "Guías de panovi — cómo usarlo y consejos",
        "blog_lead": "Desde tu primer video hasta consejos para viajes y deportes, además de las novedades. Todo para sacarle el máximo provecho a panovi.",
        "blog_desc": "Cómo usar panovi, la app de video panorámico que convierte dos iPhone en un solo video: guías, consejos para viajes y fútbol, y novedades.",
        "post_link": "Paso a paso", "all": "Todos", "latest": "Guías", "latest_more": "Ver todas las guías",
        "latest_lead": "Desde tu primer video hasta consejos para viajes y deportes.",
        "start_here": "Empieza aquí", "read": "Leer",
        "cta_h": "Prueba panovi", "cta_p": "Gratis para empezar.",
        "cta_btn": "Descargar en la App Store", "back": "Todas las guías", "feed": "RSS", "price": "Precios",
        "foot_note": "Tus grabaciones se quedan solo en tus iPhone.", "privacy": "Política de privacidad",
        "company": "Empresa", "company_title": "Empresa responsable", "faq": "FAQ", "faq_lead": "Las preguntas más comunes sobre panovi: qué necesitas, cómo grabar, precios y qué hacer cuando algo no sale bien.", "faq_desc": "Preguntas frecuentes sobre panovi, la app que hace video panorámico con dos iPhone: qué necesitas, duración de grabación, cómo grabar un partido de fútbol completo, precios y privacidad.", "faq_more": "Ver todas las preguntas", "toc": "Contenido",
        "lang": "Idioma", "scheduled": "Programado", "draft": "Borrador",
        "suffix": "panovi, app de video panorámico",
    },
}
# 検索語（meta keywords と構造化データの keywords）。言語の基本 ＋ 分類 ＋ 記事の keywords:
KEYWORDS = {
    "ja": ["panovi", "パノラマ動画", "パノラマビデオ", "iPhone", "iPhone 2台", "超ワイド動画", "ワイド動画", "三脚", "同時撮影"],
    "en": ["panovi", "panoramic video", "panorama video", "iPhone", "two iPhones", "ultra-wide video", "tripod"],
    "pt": ["panovi", "vídeo panorâmico", "iPhone", "dois iPhones", "vídeo ultra-amplo", "tripé"],
    "es": ["panovi", "video panorámico", "iPhone", "dos iPhone", "video ultrapanorámico", "trípode"],
}
CAT_KEYWORDS = {
    "start":    {"ja": ["使い方", "撮り方"], "en": ["how to", "getting started"], "pt": ["como usar"], "es": ["cómo usar"]},
    "tips":     {"ja": ["撮影のコツ"], "en": ["tips"], "pt": ["dicas"], "es": ["consejos"]},
    "everyday": {"ja": ["運動会", "発表会", "撮影"], "en": ["sports day", "recital"], "pt": ["gravar"], "es": ["grabar"]},
    "sports":   {"ja": ["サッカー 撮影", "試合 撮影", "固定カメラ"], "en": ["film soccer match", "sports recording"],
                 "pt": ["filmar futebol", "gravar jogo"], "es": ["grabar fútbol", "grabar partido"]},
    "news":     {"ja": ["新機能"], "en": ["new feature"], "pt": ["novidade"], "es": ["novedad"]},
}
# 「よくある質問」の見出し。この ## の下の ### を問い、その下を答えとして FAQPage を作る
FAQ_HEADING = {"ja": "よくある質問", "en": "Frequently asked questions", "pt": "Perguntas frequentes", "es": "Preguntas frecuentes"}

MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "pt": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split(),
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
}


def fail(msg):
    raise SystemExit(f"[blog] {msg}")


UPDATED = {"ja": "更新", "en": "Updated", "pt": "Atualizado em", "es": "Actualizado el"}


def byline(lang):
    """書いた人の行。12-24 利用者「全部の記事から消す」（W368）で、記事とページには出さない（会社のページ・フッターはそのまま）"""
    return ""


def brand_org(lang):
    """記事・ページの構造化データの author / publisher（W368: 会社名と住所は出さず、ブランド名 panovi で）"""
    return {"@type": "Organization", "name": "panovi", "url": SITE + LANGS[lang][1],
            "logo": {"@type": "ImageObject", "url": f"{SITE}/img/icon.png"}, "sameAs": [YOUTUBE, X_URL]}


def updated_line(p, lang):
    """書き直した日（meta.txt の updated）が公開日より後なら、日付の横に「更新 …」を出す（構造化データの dateModified と同じ日）"""
    if not p.modified or p.modified <= p.date:
        return ""
    return (f'<span class="upd">{UPDATED[lang]} <time datetime="{p.modified}">{fmt_date(p.modified, lang)}</time></span>')


def fmt_date(d, lang):
    if lang == "ja":
        return f"{d.year}年{d.month}月{d.day}日"
    m = MONTHS[lang][d.month - 1]
    return f"{m} {d.day}, {d.year}" if lang == "en" else f"{d.day} de {m} de {d.year}"


def blog_path(lang, slug=None):
    p = LANGS[lang][1] + "blog/"
    return p + f"{slug}/" if slug else p


def cat_path(lang, cat):
    return blog_path(lang) + f"{cat}/"


def cat_pages(by_lang):
    """言語ごとに、ページを作る分類 → その分類の記事（中心の記事を先頭に、あとは新しい順）。"""
    out = {}
    for lg, posts in by_lang.items():
        out[lg] = {}
        for c in CATEGORIES:
            ps = [p for p in posts if p.category == c]
            if len(ps) < CAT_MIN:
                continue
            if c == "start":
                ps.sort(key=lambda p: (not p.hub, p.order, -p.date.toordinal()))
            else:
                ps.sort(key=lambda p: (not p.hub, -p.date.toordinal()))
            out[lg][c] = ps
    return out


def company_path(lang):
    return LANGS[lang][1] + "company/"


def faq_path(lang):
    return LANGS[lang][1] + "faq/"


# App Store のキャンペーンの印（ct=）。App Store Connect で「どの記事から来て入れたか」を数えるため、
# 記事（と FAQ）の App Store へのリンクには、その記事の slug を ct= に付ける（30文字まで）。
# pt= は提供者の印（App Store Connect の画面で見られる番号。いつも同じ）
APPSTORE_PT = "127307489"


def appstore(lang, ct=None):
    base = APPSTORE_JP if lang == "ja" else APPSTORE_ANY
    return appstore_ct(base, ct)


def appstore_ct(url, ct):
    """App Store の素のリンクに ct= を付ける（ct が無い・ほかのリンクなら、そのまま）"""
    if not ct or url not in (APPSTORE_JP, APPSTORE_ANY):
        return url
    if not re.fullmatch(r"[a-z0-9-]{1,30}", ct):
        fail(f"App Store の ct= に使えない名前 {ct!r}（英小文字・数字・- で30文字まで）")
    return url + "?" + (f"pt={APPSTORE_PT}&" if APPSTORE_PT else "") + f"ct={ct}&mt=8"


def esc(s):
    return html.escape(s, quote=True)


# ───────────────────────── 原稿を読む ─────────────────────────
def read_kv(text, where):
    out = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            fail(f"{where}: 「key: value」の形ではない行: {line!r}")
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip()
    return out


def read_md(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, flags=re.S)
    if not m:
        fail(f"{path}: 先頭に --- で囲んだ title / description / image_alt が無い")
    front = read_kv(m.group(1), path)
    for k in ("title", "description"):
        if not front.get(k):
            fail(f"{path}: {k} が空")
    return front, m.group(2)


class Post:
    def __init__(self, d):
        self.slug = d.name
        self.dir = d
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.slug):
            fail(f"{d}: フォルダ名は英小文字・数字・ハイフンだけにする（URLになる）")
        meta = read_kv((d / "meta.txt").read_text(encoding="utf-8"), d / "meta.txt")
        try:
            self.date = dt.date.fromisoformat(meta["date"])
        except (KeyError, ValueError):
            fail(f"{d}/meta.txt: date: 2026-11-13 の形で日付を書く")
        self.category = meta.get("category", "tips")
        if self.category not in CAT:
            fail(f"{d}/meta.txt: category は {', '.join(CATEGORIES)} のどれか")
        self.image = meta.get("image", "")
        if self.image and not (SITE_ROOT / self.image.lstrip("/")).is_file():
            fail(f"{d}/meta.txt: image のファイルが無い: {self.image}")
        self.order = int(meta.get("order", "999"))
        # トップの「ガイド」に入門の次に必ず出す順番（任意。1 が先）。公開日までは出ない
        self.top = int(meta.get("top", "0"))
        # 分類の中心の記事（任意。hub: yes）。同じ分類のほかの記事の「次に読む」に、いつも1本目として出る
        self.hub = meta.get("hub", "no").lower() in ("yes", "true", "1")
        # トップの「ガイド」のカードと、ほかの記事の「次に読む」に出さない（任意。home: no）。記事・一覧・分類・RSS には出る
        self.home = meta.get("home", "yes").lower() not in ("no", "false", "0")
        self.modified = None
        self.draft = meta.get("draft", "no").lower() in ("yes", "true", "1")
        # 書き直した日（任意）。無ければ公開日。構造化データの dateModified に使う
        self.modified = dt.date.fromisoformat(meta["updated"]) if meta.get("updated") else self.date
        # 出す言語（任意。例 langs: ja）。無ければ4言語。日本語だけの記事は、ほかの言語の一覧・RSS・トップに出ない
        self.langs = [lg.strip() for lg in meta.get("langs", ",".join(LANGS)).split(",") if lg.strip()]
        if not self.langs or any(lg not in LANGS for lg in self.langs):
            fail(f"{d}/meta.txt: langs は {', '.join(LANGS)} から選ぶ（カンマ区切り）")
        self.text = {}
        missing = [lg for lg in self.langs if not (d / f"{lg}.md").is_file()]
        self.missing = missing
        for lg in self.langs:
            if lg not in missing:
                self.text[lg] = read_md(d / f"{lg}.md")

    def title(self, lg):
        return self.text[lg][0]["title"]

    def desc(self, lg):
        return self.text[lg][0]["description"]

    def alt(self, lg):
        return self.text[lg][0].get("image_alt", "")

    def keywords(self, lg):
        own = [k.strip() for k in self.text[lg][0].get("keywords", "").split(",") if k.strip()]
        return list(dict.fromkeys(own + CAT_KEYWORDS[self.category][lg] + KEYWORDS[lg]))


def load_posts():
    if not CONTENT.is_dir():
        return []
    return [Post(d) for d in sorted(CONTENT.iterdir()) if d.is_dir() and (d / "meta.txt").is_file()]


PAGES = SITE_ROOT / "content" / "pages"  # ブログの外のページ（/audio/ など）。書き方は記事と同じ（meta.txt と <lang>.md）


def load_pages():
    if not PAGES.is_dir():
        return []
    return [Post(d) for d in sorted(PAGES.iterdir()) if d.is_dir() and (d / "meta.txt").is_file()]


def page_path(lang, slug):
    return LANGS[lang][1] + slug + "/"


# ───────────────────────── 本文（小さなMarkdown） ─────────────────────────
def anchor(text, used):
    """見出しの id。文字から作るので、問いを足しても既存のリンクが変わらない。"""
    base = re.sub(r"[^\w]+", "-", strip_tags(text)).strip("-").lower()[:60] or "s"
    a, n = base, 2
    while a in used:
        a, n = f"{base}-{n}", n + 1
    used.add(a)
    return a


class Ctx:
    def __init__(self, lang, published, slug):
        self.lang = lang
        self.published = published  # 公開する slug の集合
        self.slug = slug
        self.warnings = []
        self.faq = []        # [(問い, 答えのHTML)]  「よくある質問」の節から集める
        self.in_faq = False
        self.faq_all = False  # FAQ ページ: すべての節の ### を問いとして集める
        self.ids = set()
        self.toc = []         # [(id, 見出し)]  ## の目次
        self.posts = {}       # slug → 記事（{{next:slug}} のカードに題・画像を出す）
        self.videos = []      # [(動画のID, サムネイル, 題)]  {{youtube:…}} から集める（VideoObject を作る）
        self.h2 = ""          # いま書いている ## の見出し
        self.next_end = set()  # 「次に読む」のカードに出した slug（記事の下の「ガイド」のカードには重ねて出さない）
        self.today = None     # 作る日（{{pricetable:…}} の「古い値段です」に使う）


def strip_tags(h):
    h = re.sub(r"</li>\s*(?=<li[ >])", "</li> ", h)  # 箇条書きの項目どうしがくっつかないように
    return html.unescape(re.sub(r"<[^>]+>", "", h)).strip()


def resolve(target, ctx):
    """原稿のリンク先を、その言語の実際のURLにする。公開前の記事なら None（リンクにしない）。"""
    target, _, fallback = target.partition("|")
    if target.startswith("post:"):
        slug, _, frag = target[5:].partition("#")
        if slug not in ctx.published:
            if fallback:
                return resolve(fallback, ctx)
            ctx.warnings.append(f"{ctx.slug}/{ctx.lang}: まだ公開されていない記事へのリンク {target} は文字だけにした")
            return None
        return blog_path(ctx.lang, slug) + (f"#{frag}" if frag else "")
    if target.startswith("home:"):
        return LANGS[ctx.lang][1] + target[5:]
    if target.startswith("page:"):  # ブログの外のページ（content/pages/<slug>/）
        slug, _, frag = target[5:].partition("#")
        if not (PAGES / slug / f"{ctx.lang}.md").is_file():
            if fallback:
                return resolve(fallback, ctx)
            ctx.warnings.append(f"{ctx.slug}/{ctx.lang}: その言語のページが無い {target} は文字だけにした")
            return None
        return page_path(ctx.lang, slug) + (f"#{frag}" if frag else "")
    if target == "viewer:":
        return VIEWER[ctx.lang]
    if target == "viewer:guide":
        return VIEWER_GUIDE[ctx.lang]
    if re.match(r"https?://|/|#|mailto:", target):
        return target
    fail(f"{ctx.slug}/{ctx.lang}: 分からないリンク先 {target!r}（post:slug / page:slug / home:#id / viewer: / https:// / / のどれか）")


def inline(s, ctx):
    s = esc(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

    def link(m):
        text, target = m.group(1), html.unescape(m.group(2))
        url = resolve(target, ctx)
        if url is None:
            return text
        url = appstore_ct(url, ctx.slug)
        attrs = f' href="{esc(url)}"'
        if url.startswith("http"):
            rel = "noopener sponsored" if "amazon." in url or "link.amazon" in url else "noopener"
            attrs += f' target="_blank" rel="{rel}"'
        return f"<a{attrs}>{text}</a>"

    def thumb(m):
        # 表の中などの小さい絵 ![説明](/img/…)。サイトにある画像だけ（無ければ止める）
        alt, src = m.group(1), html.unescape(m.group(2))
        if not src.startswith("/img/") or not (SITE_ROOT / src.lstrip("/")).is_file():
            fail(f"{ctx.slug}/{ctx.lang}: 小さい絵が無い: {src}")
        return (f'<img class="thumb" src="{esc(src)}" alt="{alt}" loading="lazy" '
                'style="display:block;width:80px;height:auto;margin:2px 0 8px;border-radius:6px">')

    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", thumb, s)
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)


def cta(lang, slug, place=""):
    u = UI[lang]
    dp = f' data-place="{esc(place)}"' if place else ""
    return (f'<aside class="cta"{dp}><img src="/img/icon.png" alt="" width="56" height="56">'
            f'<div><b>{esc(u["cta_h"])}</b><p>{esc(u["cta_p"])}</p></div>'
            f'<a class="btn btn-fill" href="{esc(appstore(lang, slug))}" data-appstore="{esc(slug)}">{esc(u["cta_btn"])}</a></aside>')


# 記事の「よくある質問」の終わりに、FAQ のページへの1行（記事と FAQ を本文でつなぐ）
FAQ_MORE = {"ja": "ほかの質問は「よくある質問」のページへ →", "en": "More questions? See the full FAQ →",
            "pt": "Mais dúvidas? Veja todas as perguntas frequentes →", "es": "¿Más dudas? Mira todas las preguntas frecuentes →"}


NEXT_LABEL = {"ja": "あわせて読む", "en": "Related guide", "pt": "Leia também", "es": "Lee también"}


# 本文の「## 次に読む」の見出し（この見出しの下の、記事へのリンクだけの箇条書きは、絵つきのカードにする）
NEXT_HEAD = {"ja": "次に読む", "en": "Read next", "pt": "Leia também", "es": "Sigue leyendo"}
CLAMP2 = "display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden"


def next_card(q, lang, label=True, desc=False, place="next-mid"):
    """記事へのカード（絵・題）。見た目は style に直接書く（共通の CSS に足すと、使わないページまで全部変わるため）。
    label: 「あわせて読む →」を上に出す（1枚だけのとき）　desc: 説明を2行まで出す（記事の終わりの「次に読む」）"""
    big = desc
    w, h = (120, 90) if big else (96, 72)
    pic = (f'<img src="{esc(q.image)}" alt="" loading="lazy" style="width:{w}px;height:{h}px;object-fit:cover;'
           f'border-radius:8px;flex:none;margin:0">' if q.image else "")
    top = (f'<span style="font-size:12px;letter-spacing:.06em;color:var(--green)">{esc(NEXT_LABEL[lang])} →</span>'
           if label else "")
    sub = (f'<span style="font-size:13px;line-height:1.6;color:var(--dim);{CLAMP2}">{esc(q.desc(lang))}</span>'
           if desc else "")
    dp = f' data-place="{place}"' if place else ""
    return (f'<a class="nextcard"{dp} href="{blog_path(lang, q.slug)}" style="display:flex;gap:14px;'
            f'align-items:center;margin:{"1.8em 0" if label else "0"};padding:12px 14px;background:var(--ink2);'
            f'border:1px solid {"rgba(0,249,148,.35)" if big else "var(--rule)"};'
            f'border-radius:12px;color:inherit;text-decoration:none">{pic}<span style="display:flex;flex-direction:column;gap:4px;min-width:0">'
            f'{top}<b style="font-size:{"16px" if big else "15.5px"};line-height:1.5;{CLAMP2 if big else ""}">{esc(q.title(lang))}</b>{sub}</span></a>')


def next_cards(qs, lang, place, head=""):
    """何枚かのカードを縦に並べる。place は GA の placement（next-mid・next-end）"""
    h = (f'<p style="margin:0 0 2px;font-size:12px;letter-spacing:.06em;color:var(--green)">{esc(head)}</p>' if head else "")
    return (f'<div class="nextcards" data-place="{place}" style="display:grid;gap:10px;margin:1.6em 0">{h}'
            + "".join(next_card(q, lang, label=False, desc=place == "next-end", place="") for q in qs) + "</div>")


def faq_more_line(lang):
    return f'<p class="faq-more"><a href="{faq_path(lang)}">{esc(FAQ_MORE[lang])}</a></p>'


PRICE_DIR = SITE_ROOT / "content/data"


def price_table(name, ctx):
    """content/data/<name>.json から、値段の表を作る。
    JSON: {"checked": "YYYY-MM-DD" か null, "source_note": "出どころの説明（記録用。ページにはお店の名前を出す）", "stale_days": 45,
           "ultrawide": {機種: true/false}, "rows": [{"model", "price", "source", "url"}]}
    表の上に調べた日と出どころ、値段の横にお店（リンク）と日付、表のすぐ下に「値段・在庫は毎日変わります」。
    price が null の行は「調べ中」。checked が null なら「いま調べています」。
    checked から stale_days 日より古いと、表の上に「古い値段です」（毎朝の build で出る）。数字は作らない"""
    f = PRICE_DIR / f"{name}.json"
    if not f.is_file():
        fail(f"{ctx.slug}/{ctx.lang}: 値段の表のデータが無い: content/data/{name}.json")
    d = json.loads(f.read_text(encoding="utf-8"))
    today = ctx.today or dt.date.today()
    uw = d.get("ultrawide", {})
    shops = "・".join(dict.fromkeys(r["source"] for r in d["rows"] if r.get("source")))
    src_note = f"出どころ：{esc(shops)}の中古の販売ページ。" if shops else ""
    if d.get("checked"):
        c = dt.date.fromisoformat(d["checked"])
        day, short = f"{c.year}年{c.month}月{c.day}日", f"{c.month}/{c.day}"
        note = f"{day}の調べ。{src_note}"
        if (today - c).days > int(d.get("stale_days", 45)):
            note = f"<b>古い値段です</b>（{day}の調べ）。いまの値段は、お店のページで確かめてください。{src_note}"
            ctx.warnings.append(f"{ctx.slug}/{ctx.lang}: 値段の表 {name} が古い（{d['checked']}）")
    else:
        short, note = "", "中古の値段は、いま調べています。わかりしだい、この表に入れます。"
    rows = ""
    for r in d["rows"]:
        if r["model"] not in uw:
            fail(f"content/data/{name}.json: ultrawide に無い機種: {r['model']}")
        if r.get("price") and not (r.get("source") and r.get("url")):
            fail(f"content/data/{name}.json: 値段にはお店の名前と URL を付ける: {r['model']}")
        price = esc(r["price"]) if r.get("price") else "調べ中"
        shop = (f'<a href="{esc(r["url"])}" rel="nofollow noopener" target="_blank">{esc(r["source"])}</a>'
                f'{f"（{short}）" if short else ""}' if r.get("url") else "—")
        rows += (f'<tr><td>{esc(r["model"])}</td><td>{"あり" if uw[r["model"]] else "なし（広く撮れない）"}</td>'
                 f'<td>{price}</td><td>{shop}</td></tr>')
    head = "".join(f"<th>{h}</th>" for h in ("機種", "超広角レンズ", "中古の目安（SIMフリー）", "お店（調べた日）"))
    return (f'<p class="price-note" style="font-size:13px">{note}</p>'
            f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="price-note" style="font-size:13px">値段・在庫は毎日変わります。買う前に、お店のページで確かめてください。</p>')


def render_body(md, ctx):
    joiner = "" if ctx.lang == "ja" else " "
    out = []
    blocks = re.split(r"\n\s*\n", md.strip())
    for b in blocks:
        lines = b.split("\n")
        first = lines[0]
        n_out = len(out)
        if b.strip() == "{{appstore}}":
            out.append(cta(ctx.lang, ctx.slug))
        elif b.strip() == "{{appstore:mid}}":
            # 本文のとちゅうの枠。GA の placement は mid（記事の終わりの枠は cta のまま）
            out.append(cta(ctx.lang, ctx.slug, "mid"))
        elif b.strip() == "{{appstore:top}}":
            # 題のすぐ下の小さなボタン。GA の placement は top
            u = UI[ctx.lang]
            out.append(f'<p class="getapp" data-place="top"><a class="btn btn-fill" href="{esc(appstore(ctx.lang, ctx.slug))}" '
                       f'data-appstore="{esc(ctx.slug)}">{esc(u["cta_btn"])}</a><span>{esc(u["cta_p"])}</span></p>')
        elif m := re.fullmatch(r"\{\{appstore:([a-z0-9-]+)\}\}", b.strip()):
            # ほかの場所の枠（{{appstore:borrow}} など）。GA の placement はその名前
            out.append(cta(ctx.lang, ctx.slug, m.group(1)))
        elif m := re.fullmatch(r"\{\{next:([a-z0-9-]+(?:,[a-z0-9-]+)*)\}\}", b.strip()):
            # 本文のとちゅうの「あわせて読む」カード（{{next:slug}}、何本でも {{next:a,b,c}}）。
            # 記事の終わりまで読まない人にも次の記事を見せる。押された数は consent.js の internal_click（placement=next-mid）。
            # 先の記事が未公開なら、そのカードは出さない
            qs = []
            for sl in m.group(1).split(","):
                if sl not in ctx.published or sl not in ctx.posts:
                    ctx.warnings.append(f"{ctx.slug}/{ctx.lang}: まだ公開されていない記事 {sl} のカードは出さない")
                else:
                    qs.append(ctx.posts[sl])
            if len(qs) == 1:
                out.append(next_card(qs[0], ctx.lang))
            elif qs:
                out.append(next_cards(qs, ctx.lang, "next-mid", NEXT_LABEL[ctx.lang]))
        elif m := re.fullmatch(r"\{\{video:([^|}]+)\|([^|}]+)\|([^|}]+)(?:\|(\d+(?:\.\d+)?/\d+(?:\.\d+)?))?\}\}", b.strip()):
            # 音なし・くり返しの短い動画（{{video:動画|ポスター画像|説明}}）。ふつうは横3:1に切って見せる。
            # 縦横の比をつけると（{{video:…|説明|16/9}}）、その比のまま、切らずに全部見せる（両ゴールまで入ったパノラマ・16:9 の映像など）
            src, poster, cap = (x.strip() for x in m.groups()[:3])
            ar = m.group(4)
            for x in (src, poster):
                if not (SITE_ROOT / x.lstrip("/")).is_file():
                    fail(f"{ctx.slug}/{ctx.lang}: 動画・画像が無い: {x}")
            st = f' style="aspect-ratio:{ar};object-fit:contain"' if ar else ""
            out.append(f'<figure class="vid"><video{st} src="{esc(src)}" poster="{esc(poster)}" autoplay muted loop playsinline '
                       f'preload="metadata" aria-label="{esc(cap)}"></video><figcaption>{inline(cap, ctx)}</figcaption></figure>')
        elif m := re.fullmatch(r"\{\{youtube:([A-Za-z0-9_-]{11})\|([^|}]+)\|([^|}]+)\|([^|}]+)\}\}", b.strip()):
            # YouTube の横の動画（{{youtube:動画のID|サムネイル画像|題|説明}}）。押すまでは手元の画像だけ（YouTube を読みこまない・軽い）
            vid, thumb, title, cap = (x.strip() for x in m.groups())
            if not thumb.startswith("/") or not (SITE_ROOT / thumb.lstrip("/")).is_file():
                fail(f"{ctx.slug}/{ctx.lang}: サムネイル画像が無い（/img/… で書く）: {thumb}")
            if vid not in VIDEOS:
                fail(f"{ctx.slug}/{ctx.lang}: VIDEOS に無い動画: {vid}（日付・長さ・章を書く）")
            ctx.videos.append((vid, thumb, title))
            out.append(yt_lite(vid, thumb, title, inline(cap, ctx), ctx.lang))
        elif m := re.fullmatch(r"\{\{short:([A-Za-z0-9_-]*)\|([^}]+)\}\}", b.strip()):
            # YouTube のショート（縦の動画）の埋め込み（{{short:動画のID|説明}}）。ID が空のうちは何も出さない（置き場所だけ先に作れる）
            vid, cap = m.group(1), m.group(2).strip()
            if vid:
                out.append(f'<figure class="short" style="margin:1.4em auto 0;max-width:340px"><iframe style="display:block;width:100%;aspect-ratio:9/16;border:0;border-radius:12px;background:#000" src="https://www.youtube-nocookie.com/embed/{esc(vid)}" title="{esc(cap)}" '
                           f'loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" '
                           f'allowfullscreen></iframe><figcaption>{inline(cap, ctx)}</figcaption></figure>')
        elif m := re.fullmatch(r"\{\{pricetable:([a-z0-9-]+)\}\}", b.strip()):
            # 値段の表（{{pricetable:名前}}）。中身は content/data/<名前>.json の1つだけ。値段の入れかえはその JSON を直すだけ
            out.append(price_table(m.group(1), ctx))
        elif m := re.fullmatch(r"\{\{box:([^}]+)\}\}", first.strip()):
            # 小さな箱（{{box:見出し}} のあとに箇条書き）
            if not all(ln.startswith("- ") for ln in lines[1:]) or len(lines) < 2:
                fail(f"{ctx.slug}/{ctx.lang}: {{{{box:…}}}} のあとは箇条書きにする")
            items = "".join(f"<li>{inline(ln[2:], ctx)}</li>" for ln in lines[1:])
            out.append(f'<div class="box" data-place="box"><b>{inline(m.group(1), ctx)}</b><ul>{items}</ul></div>')
        elif len(lines) == 2 and all(re.fullmatch(r'!\[[^\]]*\]\([^)\s]+(?:\s+"[^"]*")?\)', ln.strip()) for ln in lines):
            # 2枚を並べる（同じ段落に画像を2行）
            figs = ""
            for ln in lines:
                alt, src, cap = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)', ln.strip()).groups()
                if not (SITE_ROOT / src.lstrip("/")).is_file():
                    fail(f"{ctx.slug}/{ctx.lang}: 画像が無い: {src}")
                figs += (f'<figure><img src="{esc(src)}" alt="{esc(alt)}" loading="lazy">'
                         + (f"<figcaption>{inline(cap, ctx)}</figcaption>" if cap else "") + "</figure>")
            out.append(f'<div class="pair">{figs}</div>')
        elif first.startswith("### "):
            out.append(f'<h3 id="{anchor(first[4:], ctx.ids)}">{inline(first[4:], ctx)}</h3>')
            if ctx.in_faq:
                ctx.faq.append([first[4:].strip(), []])
        elif first.startswith("## "):
            if ctx.in_faq and not ctx.faq_all:
                out.append(faq_more_line(ctx.lang))
            hid = anchor(first[3:], ctx.ids)
            ctx.toc.append((hid, first[3:].strip()))
            if ctx.posts and first[3:].strip() == NEXT_HEAD[ctx.lang]:
                # 記事の「次に読む」のすぐ前にも共有ボタン（題の下と同じ小さい箱。GA の placement=next）
                out.append(SHARE_NEXT)
            out.append(f'<h2 id="{hid}">{inline(first[3:], ctx)}</h2>')
            ctx.in_faq = ctx.faq_all or first[3:].strip() == FAQ_HEADING[ctx.lang]
            ctx.h2 = first[3:].strip()
        elif all(ln.startswith("|") for ln in lines) and len(lines) >= 3 and re.fullmatch(r"[|:\- ]+", lines[1]):
            cells = lambda ln: [c.strip() for c in ln.strip().strip("|").split("|")]
            head = "".join(f"<th>{inline(c, ctx)}</th>" for c in cells(lines[0]))
            rows = "".join("<tr>" + "".join(f"<td>{inline(c, ctx)}</td>" for c in cells(ln)) + "</tr>" for ln in lines[2:])
            out.append(f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>')
        elif m := re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)', b.strip()):
            alt, src, cap = m.groups()
            if not (SITE_ROOT / src.lstrip("/")).is_file():
                fail(f"{ctx.slug}/{ctx.lang}: 画像が無い: {src}")
            fig = f'<figure><img src="{esc(src)}" alt="{esc(alt)}" loading="lazy">'
            if cap:
                fig += f"<figcaption>{inline(cap, ctx)}</figcaption>"
            out.append(fig + "</figure>")
        elif (ctx.h2 == NEXT_HEAD[ctx.lang] and ctx.posts
              and all(re.fullmatch(r"- \[[^\]]+\]\([^)\s]+\)", ln.strip()) for ln in lines)
              and any(re.fullmatch(r"- \[[^\]]+\]\(post:[a-z0-9-]+\)", ln.strip()) for ln in lines)):
            # 「次に読む」の、リンク1本ずつの箇条書き → 記事へのリンクは絵と説明つきのカード（placement=next-end）、
            # それ以外（よくある質問・トップの節など）は、カードの下に文字のリンクで。未公開の記事は出さない
            qs, rest = [], []
            for ln in lines:
                mm = re.fullmatch(r"- \[[^\]]+\]\(post:([a-z0-9-]+)\)", ln.strip())
                if not mm:
                    rest.append(ln[2:])
                elif mm.group(1) in ctx.published and mm.group(1) in ctx.posts:
                    qs.append(ctx.posts[mm.group(1)])
            ctx.next_end |= {q.slug for q in qs}
            if qs:
                out.append(next_cards(qs, ctx.lang, "next-end"))
            if rest:
                out.append("<ul>" + "".join(f"<li>{inline(it, ctx)}</li>" for it in rest) + "</ul>")
        elif all(re.match(r"- ", ln) for ln in lines):
            # リンク1本だけの項目（「次に読む」など）は、先の記事が未公開なら項目ごと出さない
            items = [ln[2:] for ln in lines
                     if not (re.fullmatch(r"\[[^\]]+\]\(post:[^)|]+\)", ln[2:].strip())
                             and resolve(re.search(r"\((post:[^)]+)\)", ln).group(1), Ctx(ctx.lang, ctx.published, ctx.slug)) is None)]
            if items:
                out.append("<ul>" + "".join(f"<li>{inline(it, ctx)}</li>" for it in items) + "</ul>")
        elif all(re.match(r"\d+\. ", ln) for ln in lines):
            out.append("<ol>" + "".join(f"<li>{inline(re.sub(r'^\d+\. ', '', ln), ctx)}</li>" for ln in lines) + "</ol>")
        elif all(ln.startswith(">") for ln in lines):
            body = joiner.join(ln.lstrip(">").strip() for ln in lines)
            out.append(f'<div class="note"><p>{inline(body, ctx)}</p></div>')
        else:
            if any(re.match(r"(- |\d+\. |#|>)", ln) for ln in lines[1:]):
                fail(f"{ctx.slug}/{ctx.lang}: 見出し・箇条書きの前後には空行を入れる: {first[:40]!r}")
            out.append(f"<p>{inline(joiner.join(ln.strip() for ln in lines), ctx)}</p>")
        # 未公開の記事へのリンクだけの箇条書きは出さない（out が増えない）ので、前の段落を二重に入れない
        if ctx.in_faq and ctx.faq and not first.startswith("#") and len(out) > n_out:
            ctx.faq[-1][1].append(out[-1])
    if ctx.in_faq and not ctx.faq_all:
        out.append(faq_more_line(ctx.lang))
    return "\n".join(out)


# ───────────────────────── 画面の部品 ─────────────────────────
CSS = """
*,*::before,*::after{margin:0;padding:0;box-sizing:border-box}
:root{--ink:#04201f;--ink2:#062b29;--paper:#f4f3ee;--dim:#9fb0ac;--green:#00f994;
  --rule:rgba(244,243,238,.13);--sans:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Yu Gothic",sans-serif}
html{-webkit-text-size-adjust:100%}
body{background:var(--ink);color:var(--paper);font-family:var(--sans);line-height:1.9;
  font-feature-settings:"palt" 1;overflow-x:hidden}
img{display:block;max-width:100%;height:auto}
a{color:var(--green)}
.col{width:min(1120px,calc(100% - 40px));margin-inline:auto}
.col-n{width:min(740px,calc(100% - 40px));margin-inline:auto}
.nav{position:sticky;top:0;z-index:60;background:rgba(4,32,31,.88);backdrop-filter:blur(14px);
  -webkit-backdrop-filter:blur(14px);border-bottom:1px solid var(--rule)}
.nav-in{display:flex;align-items:center;gap:18px;height:60px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none}
.brand img{width:28px;height:28px;border-radius:7px}
@font-face{font-family:"panovi-logo";font-style:normal;font-weight:700;font-display:swap;src:url(/fonts/inter-700-panovi.woff2) format("woff2");unicode-range:U+61,U+69,U+6E-70,U+76}
.brand b{font-family:"panovi-logo",-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;font-size:17px;font-weight:700;letter-spacing:.1em;color:var(--green)}
.nav-links{margin-left:auto;display:flex;align-items:center;gap:14px}
.nav-links a{text-decoration:none;font-size:13.5px;color:var(--dim)}
.nav-links a:hover{color:var(--paper)}
.nav-links a.btn-fill{color:#042a20}
.nav-links a[aria-current]{color:var(--paper)}
@media(max-width:900px){.nav-links .wide{display:none}}
.nav-read{display:flex;gap:2px;padding:3px;border:1px solid var(--rule);border-radius:999px}
.nav-read a{padding:5px 12px;border-radius:999px;white-space:nowrap}
.nav-read a:hover{background:rgba(244,243,238,.08)}
.nav-read a[aria-current]{background:rgba(244,243,238,.1)}
@media(max-width:700px){.nav-read a[href$="/faq/"]{display:none}}
@media(max-width:600px){.nav .col{width:calc(100% - 32px)}.nav-in{gap:10px}.nav-links{gap:8px}.nav-read{padding:2px}.nav-read a:not([href*="/viewer/"]){display:none}.nav-read a{padding:5px 11px;font-size:13px;letter-spacing:0}.nav-links .nav-lang{display:none}.brand,.brand img{flex-shrink:0}.nav-in .btn-sm{min-height:44px;padding:0 16px}}
@media(max-width:360px){.nav-in,.nav-links{gap:6px}.nav-read a{padding:5px 8px;font-size:12px}.nv-pre{display:none}.nav-menu summary{width:40px;height:40px}.nav-in .btn-sm{padding:0 13px}}
@media(max-width:600px){.brand b{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
""" + L.LANG_MENU_CSS + L.MENU_CSS + L.SNS_CSS + """
.follow-line{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;padding:0 0 30px;font-size:13px;color:var(--dim)}

.btn{display:inline-flex;align-items:center;justify-content:center;padding:12px 24px;border-radius:999px;
  text-decoration:none;font-size:14.5px;font-weight:700;white-space:nowrap;border:1px solid transparent}
.btn-fill{background:var(--green);color:#042a20}
.btn-line{border-color:rgba(244,243,238,.34);color:var(--paper)}
.btn-line:hover{border-color:var(--green);color:var(--green)}
.btn-sm{padding:8px 16px;font-size:13px}
.chip{display:inline-block;font-size:11.5px;letter-spacing:.08em;color:var(--green);
  border:1px solid rgba(0,249,148,.4);border-radius:999px;padding:2px 11px;line-height:1.7}
.flag{display:inline-block;font-size:11.5px;color:#042a20;background:#ffd25c;border-radius:4px;padding:1px 8px;margin-left:6px}
.meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;font-size:13px;color:var(--dim)}
.meta .by a{color:inherit;text-decoration:underline;text-underline-offset:2px}
/* 一覧 */
.head{padding:64px 0 28px}
.head h1{font-size:clamp(30px,5vw,50px);font-weight:800;letter-spacing:-.035em;line-height:1.2}
.head p{margin-top:14px;max-width:36em;color:var(--dim);font-size:clamp(15px,1.7vw,17px)}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 30px}
a.chip{text-decoration:none}
a.chip:hover{background:rgba(0,249,148,.12)}
.catlinks{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;margin:-50px 0 90px;font-size:14px}
.catlinks span{color:var(--dim)}
.catlinks a{color:var(--green)}
.filters button{background:transparent;border:1px solid var(--rule);color:var(--paper);padding:6px 15px;
  border-radius:999px;font:inherit;font-size:13px;cursor:pointer}
.filters button[aria-pressed="true"]{background:var(--green);border-color:var(--green);color:#042a20;font-weight:700}
.cards{display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr));padding-bottom:90px}
.card{display:flex;flex-direction:column;background:var(--ink2);border:1px solid var(--rule);border-radius:14px;
  overflow:hidden;text-decoration:none;color:inherit;transition:border-color .2s,transform .2s}
.card:hover{border-color:rgba(0,249,148,.5);transform:translateY(-2px)}
.card .pic{aspect-ratio:16/9;background:#000;overflow:hidden}
.card .pic img{width:100%;height:100%;object-fit:cover}
.card .tx{padding:18px 20px 22px;display:flex;flex-direction:column;gap:8px}
.card h2{font-size:18px;font-weight:700;line-height:1.5;letter-spacing:-.01em}
.card p{font-size:14px;color:var(--dim);line-height:1.75}
.card.big{grid-column:1/-1}
@media(min-width:860px){.card.big{flex-direction:row}.card.big .pic{flex:0 0 56%;aspect-ratio:auto;min-height:280px}
  .card.big .tx{padding:34px;justify-content:center}.card.big h2{font-size:24px}}
.card[hidden]{display:none}
/* 記事 */
.post{padding:44px 0 30px}
.crumb{font-size:13px;margin-bottom:22px}
.crumb a{color:var(--dim);text-decoration:none}
.crumb a:hover{color:var(--green)}
.post h1{margin-top:14px;font-size:clamp(27px,4.4vw,42px);font-weight:800;line-height:1.3;letter-spacing:-.03em}
.post .lead{margin-top:16px;color:var(--dim);font-size:clamp(15px,1.8vw,17px)}
.hero-img{margin:30px 0 8px;border-radius:12px;overflow:hidden;border:1px solid var(--rule)}
.prose{font-size:clamp(15.5px,1.8vw,17px);line-height:2.05}
/* 記事の題の下の共有の箱（/share.js の pvs-c）と本文の間をあける */
.post .pvs-c[data-share=top]{margin-bottom:60px}
/* 「次に読む」の前の共有の箱: 上の節（よくある質問など）とあける */
.post .pvs-c[data-share=next]{margin:2.4em 0 0}
.prose .pvs-l{padding-left:0}.prose .pvs-l li+li{margin-top:0}.prose .pvs-l li{color:inherit}
.post h1+.prose{margin-top:24px}
.prose>*+*{margin-top:1.5em}
.prose h2{margin-top:2.6em;font-size:clamp(21px,3vw,27px);font-weight:800;line-height:1.4;letter-spacing:-.02em;
  padding-top:.9em;border-top:1px solid var(--rule)}
.prose h3{margin-top:2em;font-size:19px;font-weight:700;line-height:1.6}
.prose p,.prose li{color:#d9e2df}
.prose strong{color:var(--paper)}
.prose ul,.prose ol{padding-left:1.3em}
.prose li+li{margin-top:.6em}
.prose li::marker{color:var(--green)}
.prose figure{margin:1.8em 0}
.prose figure img{width:100%;border-radius:10px;border:1px solid var(--rule)}
.prose .vid video{display:block;width:100%;aspect-ratio:3/1;object-fit:cover;border-radius:10px;border:1px solid var(--rule);background:#000}
.prose .vid{margin:1.2em 0 0}
.getapp{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin:18px 0 0}
.getapp .btn{padding:13px 26px;font-size:15.5px}
.getapp span{font-size:13.5px;color:var(--dim)}
.prose .box{margin:1.8em 0;padding:20px 22px;background:var(--ink2);border:1px solid var(--rule);border-radius:12px}
.prose .box b{display:block;font-size:17px}
.prose .box ul{margin:.6em 0 0}
.prose .pair{display:grid;gap:14px;margin:1.8em 0}
.prose .pair figure{margin:0}
.prose .pair img{width:100%;aspect-ratio:2/1;object-fit:cover}
@media(min-width:620px){.prose .pair{grid-template-columns:1fr 1fr}}
.prose figcaption{margin-top:9px;font-size:13px;color:var(--dim)}
.prose code{font-size:.9em;background:rgba(244,243,238,.08);padding:1px 6px;border-radius:4px}
.tbl{overflow-x:auto}
.toc{margin-top:26px;padding:18px 22px;border:1px solid var(--rule);border-radius:12px;background:var(--ink2)}
.toc b{font-size:13px;color:var(--green);letter-spacing:.06em}
.toc ol{margin:8px 0 0;padding-left:1.4em;columns:2 220px;font-size:14.5px}
.toc a{color:var(--paper);text-decoration:none}
.toc a:hover{color:var(--green)}
.prose h3{scroll-margin-top:76px}.prose h2{scroll-margin-top:76px}
.prose table{width:100%;border-collapse:collapse;font-size:.92em}
.prose th,.prose td{text-align:left;vertical-align:top;padding:12px 12px;line-height:1.85;border-bottom:1px solid var(--rule)}
.prose th{color:var(--green);font-weight:700;white-space:nowrap}
.prose td{color:#d9e2df}
.note{padding:18px 22px;border-left:2px solid var(--green);background:rgba(0,249,148,.06);border-radius:0 8px 8px 0}
.note p{color:var(--dim)}
.cta{display:flex;flex-wrap:wrap;align-items:center;gap:18px;margin:2.6em 0 0;padding:24px;
  border:1px solid rgba(0,249,148,.35);border-radius:14px;
  background:radial-gradient(120% 160% at 0% 0%,rgba(0,249,148,.12),transparent 60%)}
.cta img{width:56px;height:56px;border-radius:13px}
.cta div{flex:1 1 220px}
.cta b{font-size:18px}
.cta p{margin:4px 0 0;font-size:14px;color:var(--dim)}
.more{padding:56px 0 90px}
.more h2{font-size:20px;font-weight:800;margin-bottom:20px}
.more .cards{padding-bottom:0}
.foot{border-top:1px solid var(--rule);padding:30px 0 56px;font-size:13px;color:var(--dim);
  display:flex;flex-wrap:wrap;gap:8px 24px;align-items:center}
.foot a{color:var(--green);text-decoration:none}
.foot-lang{display:flex;flex-wrap:wrap;gap:6px 16px}
.foot a[aria-current]{color:var(--paper);pointer-events:none}
.foot a.foot-sub{font-size:12px;color:var(--dim)}
.foot a.foot-sub:hover{color:var(--green)}
.co{margin-top:30px;width:100%;border-collapse:collapse}
.co th,.co td{text-align:left;vertical-align:top;padding:16px 0;border-top:1px solid var(--rule);font-size:15.5px}
.co tr:last-child th,.co tr:last-child td{border-bottom:1px solid var(--rule)}
.co th{width:34%;color:var(--dim);font-weight:500;padding-right:16px}
"""

SEARCH_CSS = """
.nav-search{display:inline-flex;align-items:center;justify-content:center;flex:none;width:40px;height:40px;border-radius:999px;
  border:1px solid var(--rule);color:var(--paper)}
.nav-search:hover{border-color:rgba(244,243,238,.34);background:rgba(244,243,238,.08)}
@media(max-width:900px){.nav-search{display:none}}
.sbox{display:flex;gap:8px;margin:18px 0 6px;max-width:560px}
.sbox input{flex:1;min-width:0;font:inherit;font-size:16px;padding:11px 16px;border-radius:999px;border:1px solid var(--rule);
  background:rgba(244,243,238,.05);color:var(--paper)}
.sbox input:focus{outline:none;border-color:var(--green)}
.sbox button{font:inherit;font-size:15px;padding:0 20px;border-radius:999px;border:0;background:var(--green);color:var(--ink);cursor:pointer}
.s-status{color:var(--dim);margin:14px 0 4px}
.s-results{list-style:none;padding:0;margin:0}
.s-results li{border-top:1px solid var(--rule);padding:16px 0}
.s-results li:last-child{border-bottom:1px solid var(--rule)}
.s-results a{color:var(--paper);text-decoration:none;font-size:17px;font-weight:600}
.s-results a:hover{color:var(--green)}
.s-results .k{display:inline-block;font-size:12px;color:var(--green);letter-spacing:.04em;margin-bottom:4px}
.s-results p{margin:6px 0 0;color:var(--dim);font-size:14.5px;line-height:1.7}
.s-results mark{background:none;color:var(--green);font-weight:600}
"""
SEARCH_ICON = ('<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
               'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>')
SEARCH_JS = '<script src="/search.js?v=20261215" defer></script>'
# サイト内検索の言葉（検索のページ・ブログの一覧・FAQ の箱）
SEARCH_UI = {
    "ja": {"title": "サイト内検索", "desc": "panovi（パノビ）のサイトの中（ガイド・よくある質問）を検索します。", "ph": "例：三脚 置く場所",
           "btn": "検索", "label": "サイト内を検索", "count": "「{q}」に合うページ：{n}件",
           "none": "「{q}」に合うページは見つかりませんでした。ほかの言葉で探すか、ガイドかよくある質問を見てください。",
           "empty": "調べたい言葉を入れてください。", "loading": "読み込み中…",
           "error": "検索の準備ができませんでした。ページを読み込み直してください。",
           "nojs": "検索を使うには、JavaScript を有効にしてください。", "kinds": {"guide": "ガイド", "faq": "よくある質問", "page": "ページ"}},
    "en": {"title": "Search", "desc": "Search the panovi site (guides and FAQ).", "ph": "e.g. tripod placement",
           "btn": "Search", "label": "Search this site", "count": "{n} results for “{q}”",
           "none": "No pages matched “{q}”. Try other words, or browse the guides and the FAQ.",
           "empty": "Type what you want to find.", "loading": "Loading…",
           "error": "Search couldn’t load. Please reload the page.",
           "nojs": "Please turn on JavaScript to use search.", "kinds": {"guide": "Guide", "faq": "FAQ", "page": "Page"}},
    "pt": {"title": "Buscar", "desc": "Busque no site do panovi (guias e perguntas frequentes).", "ph": "ex.: posição do tripé",
           "btn": "Buscar", "label": "Buscar no site", "count": "{n} resultados para “{q}”",
           "none": "Nenhuma página encontrada para “{q}”. Tente outras palavras ou veja os guias e as perguntas frequentes.",
           "empty": "Digite o que você quer encontrar.", "loading": "Carregando…",
           "error": "Não foi possível carregar a busca. Recarregue a página.",
           "nojs": "Ative o JavaScript para usar a busca.", "kinds": {"guide": "Guia", "faq": "FAQ", "page": "Página"}},
    "es": {"title": "Buscar", "desc": "Busca en el sitio de panovi (guías y preguntas frecuentes).", "ph": "ej.: dónde poner el trípode",
           "btn": "Buscar", "label": "Buscar en el sitio", "count": "{n} resultados para “{q}”",
           "none": "No encontramos páginas para “{q}”. Prueba con otras palabras o mira las guías y las preguntas frecuentes.",
           "empty": "Escribe lo que quieres encontrar.", "loading": "Cargando…",
           "error": "No se pudo cargar la búsqueda. Vuelve a cargar la página.",
           "nojs": "Activa JavaScript para usar la búsqueda.", "kinds": {"guide": "Guía", "faq": "FAQ", "page": "Página"}},
}


def search_path(lang):
    return LANGS[lang][1] + "search/"


def search_box(lang):
    """検索の箱。送ると /search/#q=… へ（search.js）。言葉は URL の ? に入れない（GA のページの URL に残さないため）。
    input に name が無いので、JavaScript が切れていても言葉は送られない"""
    s = SEARCH_UI[lang]
    return (f'<form class="sbox" role="search" action="{search_path(lang)}" data-search>'
            f'<input type="search" aria-label="{esc(s["label"])}" placeholder="{esc(s["ph"])}" autocomplete="off" enterkeyhint="search">'
            f'<button type="submit">{esc(s["btn"])}</button></form>')


GTAG = '<script src="/consent.js?v=20261223"></script>'  # GA の読み込みと EU などの Cookie の同意（/consent.js）
# Google 広告のコンバージョン「AppStoreへ」の関数（W348・利用者のコードのまま）。<head> のすぐ後ろに置く。
# 呼ぶのは consent.js の appstore_click の所。Google 広告の config と gtag.js は consent.js の load() で、同意のあとだけ（GTM は Q264 A でやめた）。
# 手で書いたページ（トップ・プライバシー・viewer など）にも同じものを手で入れてある
AW_CONV = """<!-- Event snippet for AppStoreへ conversion page
In your html page, add the snippet and call gtag_report_conversion when someone clicks on the chosen link or button. -->
<script>
function gtag_report_conversion(url) {
  var callback = function () {
    if (typeof(url) != 'undefined') {
      window.location = url;
    }
  };
  gtag('event', 'conversion', {
      'send_to': 'AW-18585924541/atUTCKff6tEdEL3nup5F',
      'transaction_id': '',
      'event_callback': callback
      // 'new_customer': true /* calculate dynamically, populate with true/false */,
  });
  return false;
}
</script>"""

FILTER_JS = """<script>
(function(){
  var bs=document.querySelectorAll('.filters button'),cs=document.querySelectorAll('.cards .card');
  bs.forEach(function(b){b.addEventListener('click',function(){
    bs.forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false');});
    cs.forEach(function(c){c.hidden=!!b.dataset.cat&&c.dataset.cat!==b.dataset.cat;});
  });});
})();
</script>"""


def hreflang_links(paths):
    lines = [f'<link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{p}">' for lg, p in paths.items()]
    if "en" in paths:
        lines.append(f'<link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}">')
    return "\n".join(lines)


def lang_links(paths, cur):
    links = "".join(
        f'<a href="{p}" lang="{LANGS[lg][0]}" hreflang="{LANGS[lg][0]}"{" aria-current=\"page\"" if lg == cur else ""}>'
        f'{NAMES[LANGS[lg][0]][0]}</a>' for lg, p in paths.items())
    return f'<span class="foot-lang" role="group" aria-label="{UI[cur]["lang"]}">{links}</span>'


FOLLOW_WORD = {"ja": "panovi の最新を見る", "en": "More from panovi", "pt": "Mais do panovi", "es": "Más de panovi"}


def follow_line(lang):
    """記事の終わり（共有ボタンの下）の1行: YouTube で見る・X でフォロー。押された数は consent.js の sns_click（placement=sns-post）。"""
    return (f'<div class="col follow-line" data-place="sns-post"><span>{esc(FOLLOW_WORD[lang])}</span>'
            f'{L.sns_buttons(LANGS[lang][0], long=True)}</div>\n')


def page(lang, *, title, desc, path, paths, image, body, og_type="website", extra_head="", scripts="", keywords=None,
         menu_paths=None, ct=None):
    u = UI[lang]
    img = f"{SITE}{image}" if image else f"{SITE}/img/hero.jpg"
    home = LANGS[lang][1]
    privacy = {"ja": "/privacy/", "en": "/en/privacy/", "pt": "/pt/privacy/", "es": "/es/privacy/"}[lang]
    return f"""<!DOCTYPE html>
<html lang="{LANGS[lang][0]}">
<head>
{AW_CONV}
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="generator" content="{GENERATOR}">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="keywords" content="{esc(", ".join(keywords or KEYWORDS[lang]))}">
<link rel="canonical" href="{SITE}{path}">
{hreflang_links(paths)}
<link rel="alternate" type="application/rss+xml" title="{esc(u['blog_title'])}" href="{SITE}{blog_path(lang)}feed.xml">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{img}">
<meta property="og:site_name" content="panovi">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="/img/icon.png">
<link rel="apple-touch-icon" href="/img/icon.png">
{extra_head}<style>{CSS}{SEARCH_CSS}</style>
{GTAG}
</head>
<body>
<header class="nav">
  <div class="col nav-in">
    <a class="brand" href="{home}"><img src="/img/icon.png" alt=""><b>panovi</b></a>
    <nav class="nav-links">
      <a class="wide" href="{home}">{esc(u['home'])}</a>
      <a class="wide" href="{home}#price">{esc(u['price'])}</a>
      <div class="nav-read"><a href="{blog_path(lang)}"{' aria-current="page"' if path == blog_path(lang) else ''}>{esc(u['nav'])}</a><a href="{faq_path(lang)}"{' aria-current="page"' if path == faq_path(lang) else ''}>{esc(u['faq'])}</a>{L.viewer_link(LANGS[lang][0])}</div>
      {L.lang_menu(LANGS[lang][0], {LANGS[lg][0]: pp for lg, pp in (menu_paths or paths).items()})}
      <a class="nav-search" href="{search_path(lang)}" aria-label="{esc(SEARCH_UI[lang]['label'])}" title="{esc(SEARCH_UI[lang]['label'])}">{SEARCH_ICON}</a>
      <a class="btn btn-fill btn-sm" href="{esc(appstore(lang, ct))}" data-appstore="nav">App Store</a>
      {L.site_menu(LANGS[lang][0], {LANGS[lg][0]: pp for lg, pp in (menu_paths or paths).items()}, path)}
    </nav>
  </div>
</header>
<main>
{share_top(body)}
</main>
<div class="col share" data-share></div>
{follow_line(lang) if og_type == "article" else ""}<footer class="col foot">
  <span>© 2026 panovi</span>
  <span>{esc(u['foot_note'])}</span>
  <a href="{home}">panovi</a>
  <a href="{VIEWER[lang]}">panovi viewer</a>
  <a href="{blog_path(lang)}">{esc(u['nav'])}</a>
  <a href="{faq_path(lang)}">{esc(u['faq'])}</a>
  <a href="{blog_path(lang)}feed.xml">{u['feed']}</a>{TORIKATA_FOOT if lang == "ja" else ""}
  {L.sns_buttons()}
  <a href="{privacy}">{esc(u['privacy'])}</a>
  <a class="foot-sub" href="{company_path(lang)}">{esc(u['company'])}</a>
  {lang_links(paths, lang)}
</footer>
{L.LANG_MENU_JS}
<script src="/share.js?v=20261208" defer></script>
{scripts}</body>
</html>
"""


SHARE_TOP = '<div class="share" data-share="top"></div>'
SHARE_NEXT = '<div class="share" data-share="next"></div>'


def share_top(body):
    """題（h1）のすぐ下に共有ボタン（/share.js が小さい形で描く。GA の placement=top）。フッターの共有はそのまま"""
    return re.sub(r"(</h1>)", lambda m: m.group(1) + "\n  " + SHARE_TOP, body, count=1)


def card(p, lang, big=False, label=None, flag=""):
    u = UI[lang]
    pic = (f'<div class="pic"><img src="{esc(p.image)}" alt="{esc(p.alt(lang))}" loading="lazy"></div>'
           if p.image else "")
    top = esc(label) if label else esc(CAT[p.category][lang])
    return (f'<a class="card{" big" if big else ""}" href="{blog_path(lang, p.slug)}" data-cat="{p.category}">{pic}'
            f'<div class="tx"><div class="meta"><span class="chip">{top}</span>'
            f'<time datetime="{p.date}">{fmt_date(p.date, lang)}</time>{flag}</div>'
            f'<h2>{esc(p.title(lang))}</h2><p>{esc(p.desc(lang))}</p></div></a>')


def status_flag(p, lang, today):
    if p.draft:
        return f'<span class="flag">{UI[lang]["draft"]}</span>'
    if p.date > today:
        return f'<span class="flag">{UI[lang]["scheduled"]}</span>'
    return ""


def ld(d):
    import json
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>\n'


def breadcrumb_ld(lang, trail):
    """trail: [(名前, パス)]。先頭に panovi（その言語のトップ）を足す。"""
    items = [("panovi", LANGS[lang][1])] + trail
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + pth} for i, (n, pth) in enumerate(items)]})


def faq_ld(pairs):
    import json
    if not pairs:
        return ""
    d = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>\n'


def json_ld(p, lang, faq=(), videos=()):
    import json
    d = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": p.title(lang), "description": p.desc(lang),
        "datePublished": p.date.isoformat(), "inLanguage": LANGS[lang][0],
        "keywords": ", ".join(p.keywords(lang)),
        "about": {"@type": "SoftwareApplication", "name": "panovi", "operatingSystem": "iOS",
                  "applicationCategory": "PhotographyApplication", "url": SITE + LANGS[lang][1]},
        "mainEntityOfPage": f"{SITE}{blog_path(lang, p.slug)}",
        "author": brand_org(lang),
        "publisher": brand_org(lang),
    }
    if lang == "ja":
        d["about"]["alternateName"] = "パノビ"
        d["about"]["description"] = ("panovi（パノビ）は、三脚に置いておくだけで、コートやピッチの全体を高画質に録画できるiPhoneアプリ。"
                                      "名前は、パノラマビデオを短くしたもの。")
    if p.image:
        d["image"] = f"{SITE}{p.image}"
    d["dateModified"] = p.modified.isoformat()
    return (f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>\n'
            + breadcrumb_ld(lang, [(UI[lang]["nav"], blog_path(lang)), (p.title(lang), blog_path(lang, p.slug))])
            + faq_ld([(strip_tags(q), strip_tags(" ".join(a))) for q, a in faq if a])
            + video_ld(videos))


def article_page(p, lang, posts, published, today, cats=None):
    ctx = Ctx(lang, published, p.slug)
    ctx.posts = {q.slug: q for q in posts}
    ctx.today = today
    body_html = render_body(p.text[lang][1], ctx)
    u = UI[lang]
    # 本文の中に同じ画像があるとき・本文が動画で始まるときは、上に重ねて出さない（顔の写真は一覧と SNS 用）
    hero = (f'<figure class="hero-img"><img src="{esc(p.image)}" alt="{esc(p.alt(lang))}"></figure>'
            if p.image and f'src="{esc(p.image)}"' not in body_html and not body_html.startswith('<figure class="vid">') else "")
    chip = (f'<a class="chip" href="{cat_path(lang, p.category)}">{esc(CAT[p.category][lang])}</a>'
            if p.category in (cats or {}).get(lang, {}) else f'<span class="chip">{esc(CAT[p.category][lang])}</span>')
    # 次に読む: 同じ分類の中心の記事（hub: yes）を1本目に → 同じ分類 → ほかの記事、新しい順。あわせて3本
    # 記事がふえても、中心の記事へのリンクがどの記事からも消えないようにする
    # home: no の記事（ほかの会社の名前が題にある記事など）は、ほかの記事の「次に読む」にも出さない
    others = [q for q in posts if q.slug != p.slug and q.home and q.slug not in ctx.next_end]
    others.sort(key=lambda q: (not (q.hub and q.category == p.category), q.category != p.category, -q.date.toordinal()))
    more = "".join(card(q, lang, flag=status_flag(q, lang, today)) for q in others[:3])
    more_html = (f'<section class="col more" data-place="more"><h2>{esc(u["latest"])}</h2><div class="cards">{more}</div></section>'
                 if more else "")
    body = f"""<article class="col-n post">
  <p class="crumb"><a href="{blog_path(lang)}">← {esc(u['back'])}</a></p>
  <div class="meta">{chip}<time datetime="{p.date}">{fmt_date(p.date, lang)}</time>{updated_line(p, lang)}{byline(lang)}{status_flag(p, lang, today)}</div>
  <h1>{esc(p.title(lang))}</h1>
  {hero}
  <div class="prose">
{body_html}
  </div>
</article>
{more_html}"""
    paths = {lg: blog_path(lg, p.slug) for lg in p.langs}
    # 言語の切りかえ: その言語の記事が無ければ、その言語のブログ一覧へ
    menu = {lg: paths.get(lg, blog_path(lg)) for lg in LANGS}
    out = page(lang, title=f"{p.title(lang)} | {u['suffix']}", desc=p.desc(lang), path=paths[lang], paths=paths,
               menu_paths=menu,
               image=p.image, body=body, og_type="article", extra_head=json_ld(p, lang, ctx.faq, ctx.videos),
               keywords=p.keywords(lang), ct=p.slug)
    return out, ctx.warnings


def index_page(lang, posts, today, catp=None):
    u = UI[lang]
    cats = [c for c in CATEGORIES if any(p.category == c for p in posts)]
    filters = (f'<button type="button" aria-pressed="true" data-cat="">{esc(u["all"])}</button>'
               + "".join(f'<button type="button" aria-pressed="false" data-cat="{c}">{esc(CAT[c][lang])}</button>'
                         for c in cats))
    # 「まずはここから」: はじめての記事のうち order が一番小さいもの
    starts = sorted([p for p in posts if p.category == "start"], key=lambda p: (p.order, p.date))
    first = starts[0] if starts else None
    rest = [p for p in posts if p is not first]
    cards = ""
    if first:
        cards += card(first, lang, big=True, label=u["start_here"], flag=status_flag(first, lang, today))
    cards += "".join(card(p, lang, flag=status_flag(p, lang, today)) for p in rest)
    catnav = "".join(f'<a href="{cat_path(lang, c)}">{esc(CAT[c][lang])}</a>' for c in (catp or {}).get(lang, {}))
    catnav = (f'<nav class="catlinks" aria-label="{esc(CAT_UI[lang][0])}"><span>{esc(CAT_UI[lang][0])}</span>{catnav}</nav>'
              if catnav else "")
    body = f"""<section class="col head">
  <h1>{esc(u['blog_title'])}</h1>
  <p>{esc(u['blog_lead'])}</p>
  {search_box(lang)}
</section>
<div class="col">
  <div class="filters" role="group">{filters}</div>
  <div class="cards">{cards}</div>
  {catnav}
</div>"""
    paths = {lg: blog_path(lg) for lg in LANGS}
    head = ld({"@context": "https://schema.org", "@type": "CollectionPage", "name": u["blog_title"],
               "description": u["blog_desc"], "inLanguage": LANGS[lang][0], "url": SITE + paths[lang],
               "mainEntity": {"@type": "ItemList", "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "url": SITE + blog_path(lang, p.slug), "name": p.title(lang)}
                   for i, p in enumerate(posts)]}}) + breadcrumb_ld(lang, [(u["nav"], paths[lang])])
    return page(lang, title=f"{u['blog_title']} | {u['suffix']}", desc=u["blog_desc"], path=paths[lang], paths=paths,
                image=first.image if first else "", body=body, scripts=FILTER_JS + SEARCH_JS, extra_head=head)


def category_page(lang, cat, posts, cats, today):
    u = UI[lang]
    title, lead = CAT_PAGE[cat][lang]
    first, rest = posts[0], posts[1:]
    cards = card(first, lang, big=True, label=CAT_UI[lang][1], flag=status_flag(first, lang, today))
    cards += "".join(card(p, lang, flag=status_flag(p, lang, today)) for p in rest)
    others = "".join(f'<a href="{cat_path(lang, c)}">{esc(CAT[c][lang])}</a>' for c in cats[lang] if c != cat)
    body = f"""<section class="col head">
  <p class="crumb"><a href="{blog_path(lang)}">← {esc(u['back'])}</a></p>
  <h1>{esc(title)}</h1>
  <p>{esc(lead)}</p>
</section>
<div class="col">
  <div class="cards">{cards}</div>
  {f'<nav class="catlinks" aria-label="{esc(CAT_UI[lang][0])}"><span>{esc(CAT_UI[lang][0])}</span>{others}</nav>' if others else ''}
</div>"""
    paths = {lg: cat_path(lg, cat) for lg in LANGS if cat in cats[lg]}
    menu = {lg: paths.get(lg, blog_path(lg)) for lg in LANGS}
    head = ld({"@context": "https://schema.org", "@type": "CollectionPage", "name": title,
               "description": lead, "inLanguage": LANGS[lang][0], "url": SITE + paths[lang],
               "mainEntity": {"@type": "ItemList", "itemListElement": [
                   {"@type": "ListItem", "position": i + 1, "url": SITE + blog_path(lang, p.slug), "name": p.title(lang)}
                   for i, p in enumerate(posts)]}}) + breadcrumb_ld(lang, [(u["nav"], blog_path(lang)), (title, paths[lang])])
    return page(lang, title=f"{title} | {u['suffix']}", desc=lead, path=paths[lang], paths=paths, menu_paths=menu,
                image=first.image, body=body, extra_head=head, keywords=KEYWORDS[lang] + CAT_KEYWORDS[cat][lang])


# 同じ作り手のアプリ（会社のページに1行。宣伝しすぎない。日本語だけ）
SIBLING_APP = {"ja": '\n    <tr><th>同じ作り手のアプリ</th><td><a href="https://starclip.app/jp/">STARCLIP</a>'
                     '（撮り逃しの保険になる、iPhone のカメラアプリ）</td></tr>'}


def company_page(lang):
    u = UI[lang]
    privacy = {"ja": "/privacy/", "en": "/en/privacy/", "pt": "/pt/privacy/", "es": "/es/privacy/"}[lang]
    L_ = {"ja": ("運営会社", "所在地", "サービス", "お問い合わせ", "panovi（iPhoneアプリ）・panovi.app",
                 "プライバシーポリシーに載せている連絡先へ"),
          "en": ("Operator", "Address", "Service", "Contact", "panovi (iPhone app) and panovi.app",
                 "See the contact details in the Privacy Policy"),
          "pt": ("Responsável", "Endereço", "Serviço", "Contato", "panovi (app para iPhone) e panovi.app",
                 "Veja o contato na Política de Privacidade"),
          "es": ("Responsable", "Dirección", "Servicio", "Contacto", "panovi (app para iPhone) y panovi.app",
                 "Consulta el contacto en la Política de privacidad")}[lang]
    addr = COMPANY_ADDR["ja" if lang == "ja" else "en"]
    body = f"""<article class="col-n post">
  <p class="crumb"><a href="{LANGS[lang][1]}">← panovi</a></p>
  <h1>{esc(u['company_title'])}</h1>
  <table class="co">
    <tr><th>{L_[0]}</th><td>{esc(company_name(lang))}</td></tr>
    <tr><th>{L_[1]}</th><td>{addr}</td></tr>
    <tr><th>{L_[2]}</th><td>{esc(L_[4])}</td></tr>
    <tr><th>{L_[3]}</th><td><a href="{privacy}">{esc(L_[5])}</a></td></tr>{SIBLING_APP.get(lang, "")}
  </table>
</article>"""
    paths = {lg: company_path(lg) for lg in LANGS}
    head = ld(dict({"@context": "https://schema.org"}, **company_org(lang))) + breadcrumb_ld(lang, [(u["company_title"], paths[lang])])
    desc = f"{u['company_title']}: {company_name(lang)} — panovi"
    return page(lang, title=f"{u['company_title']} | panovi", desc=desc, path=paths[lang], paths=paths,
                image="", body=body, extra_head=head)


def landing_page(p, lang, published, today):
    """ブログの外のページ（content/pages/<slug>/）。本文は記事と同じ書き方。日付の行・分類・「次に読む」の自動カードは出さない"""
    import json
    ctx = Ctx(lang, published, p.slug)
    ctx.today = today
    body_html = render_body(p.text[lang][1], ctx)
    body = f"""<article class="col-n post">
  <p class="crumb"><a href="{LANGS[lang][1]}">← panovi</a></p>
  <div class="meta">{updated_line(p, lang)}{byline(lang)}</div>
  <h1>{esc(p.title(lang))}</h1>
  <div class="prose">
{body_html}
  </div>
</article>"""
    paths = {lg: page_path(lg, p.slug) for lg in p.langs}
    menu = {lg: paths.get(lg, LANGS[lg][1]) for lg in LANGS}
    d = {"@context": "https://schema.org", "@type": "WebPage", "name": p.title(lang), "description": p.desc(lang),
         "url": SITE + paths[lang], "inLanguage": LANGS[lang][0], "datePublished": p.date.isoformat(),
         "dateModified": p.modified.isoformat(),
         "about": {"@type": "SoftwareApplication", "name": "panovi", "operatingSystem": "iOS",
                   "applicationCategory": "PhotographyApplication", "url": SITE + LANGS[lang][1]},
         "publisher": brand_org(lang)}
    if lang == "ja":
        d["about"]["alternateName"] = "パノビ"
    if p.image:
        d["image"] = f"{SITE}{p.image}"
    head = (f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>\n'
            + breadcrumb_ld(lang, [(p.title(lang), paths[lang])])
            + faq_ld([(strip_tags(q), strip_tags(" ".join(a))) for q, a in ctx.faq if a]) + video_ld(ctx.videos))
    out = page(lang, title=f"{p.title(lang)} | panovi", desc=p.desc(lang), path=paths[lang], paths=paths, menu_paths=menu,
               image=p.image, body=body, extra_head=head, keywords=p.keywords(lang), ct=p.slug)
    return out, ctx.warnings


def load_faq():
    d = SITE_ROOT / "content" / "faq"
    if not d.is_dir():
        return None
    missing = [lg for lg in LANGS if not (d / f"{lg}.md").is_file()]
    if missing:
        fail(f"content/faq/: {', '.join(missing)}.md が無い（4言語そろえる）")
    return {lg: read_md(d / f"{lg}.md") for lg in LANGS}


# FAQ ページの問いを、押すと開く形（<details>）にする。答えの文は最初から HTML に入れておく（検索や AI が読めるように）
FAQ_STYLE = """<style>
.prose details.qa{border-top:1px solid var(--rule);scroll-margin-top:76px}
.prose details.qa+details.qa{margin-top:0}
.prose h2+details.qa{margin-top:.6em}
.prose details.qa:has(+h2),.prose details.qa:last-of-type{border-bottom:1px solid var(--rule)}
.prose details.qa summary{list-style:none;cursor:pointer;padding:18px 40px 18px 0;position:relative}
.prose details.qa summary::-webkit-details-marker{display:none}
.prose details.qa summary::after{content:"+";position:absolute;right:6px;top:50%;transform:translateY(-50%);
  color:var(--green);font-size:24px;font-weight:300;line-height:1;transition:transform .25s}
.prose details.qa[open] summary::after{transform:translateY(-50%) rotate(45deg)}
.prose details.qa summary h3{margin:0;font-size:17px;line-height:1.6}
.prose details.qa summary:hover h3{color:var(--green)}
.prose details.qa .a{padding:0 0 14px}
.prose details.qa .a>:first-child{margin-top:0}
</style>
"""
FAQ_JS = """<script>
(function(){function o(){var h=decodeURIComponent(location.hash.slice(1));if(!h)return;var e=document.getElementById(h);
var d=e&&(e.tagName==="DETAILS"?e:e.closest("details"));if(d){d.open=true;d.scrollIntoView();}}
addEventListener("hashchange",o);o();})();
</script>"""


def faq_accordion(html):
    out = []
    for part in re.split(r"(?=<h[23][ >])", html):
        m = re.match(r'<h3 id="([^"]*)">(.*?)</h3>\s*', part, flags=re.S)
        if m:
            out.append(f'<details class="qa" id="{m[1]}"><summary><h3>{m[2]}</h3></summary>\n'
                       f'<div class="a">{part[m.end():].rstrip()}</div></details>\n')
        else:
            out.append(part)
    return "".join(out)


def faq_page(lang, faq, published):
    u = UI[lang]
    front, md = faq[lang]
    ctx = Ctx(lang, published, "faq")
    ctx.faq_all = True
    body_html = faq_accordion(render_body(md, ctx))
    toc = "".join(f'<li><a href="#{i}">{esc(t)}</a></li>' for i, t in ctx.toc)
    body = f"""<article class="col-n post">
  <p class="crumb"><a href="{LANGS[lang][1]}">← panovi</a></p>
  <h1>{esc(front['title'])}</h1>
  <p class="lead">{esc(front['description'])}</p>
  {search_box(lang)}
  <nav class="toc" aria-label="{esc(u['toc'])}"><b>{esc(u['toc'])}</b><ol>{toc}</ol></nav>
  <div class="prose">
{body_html}
{cta(lang, "faq")}
  </div>
</article>
{FAQ_JS}"""
    paths = {lg: faq_path(lg) for lg in LANGS}
    head = FAQ_STYLE + (faq_ld([(strip_tags(q), strip_tags(" ".join(a))) for q, a in ctx.faq if a])
            + breadcrumb_ld(lang, [(front["title"], paths[lang])]))
    kw = [k.strip() for k in front.get("keywords", "").split(",") if k.strip()] + KEYWORDS[lang]
    out = page(lang, title=f"{front['title']} | {u['suffix']}", desc=u["faq_desc"], path=paths[lang], paths=paths,
               image="/img/hero.jpg", body=body, extra_head=head, keywords=list(dict.fromkeys(kw)), scripts=SEARCH_JS, ct="faq")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", front.get("updated", "")):
        fail(f"content/faq/{lang}.md: updated: 2026-11-13 の形で、最後に直した日を書く（サイトマップの lastmod）")
    if len(ctx.faq) < 5:
        fail(f"content/faq/{lang}.md: 問い（###）が少なすぎる: {len(ctx.faq)}")
    return out, ctx.warnings, len(ctx.faq)


def search_page(lang):
    """サイト内検索のページ（/search/ など）。検索の結果のページなので noindex。サイトマップには入れない"""
    s = SEARCH_UI[lang]
    words = {k: s[k] for k in ("count", "none", "empty", "loading", "error", "kinds")}
    conf = json.dumps({"lang": lang, "index": search_path(lang) + "index.json", "w": words}, ensure_ascii=False)
    body = f"""<article class="col-n post">
  <p class="crumb"><a href="{LANGS[lang][1]}">← panovi</a></p>
  <h1>{esc(s['title'])}</h1>
  {search_box(lang)}
  <noscript><p>{esc(s['nojs'])}</p></noscript>
  <p class="s-status" aria-live="polite"></p>
  <ol class="s-results" data-place="search"></ol>
</article>
<script>window.PANOVI_SEARCH={conf.replace("</", "<\\/")};</script>"""
    paths = {lg: search_path(lg) for lg in LANGS}
    out = page(lang, title=f"{s['title']} | {UI[lang]['suffix']}", desc=s["desc"], path=paths[lang], paths=paths,
               image="", body=body, extra_head='<meta name="robots" content="noindex">\n', scripts=SEARCH_JS)
    # 検索のページには共有ボタンを出さない
    return out.replace("\n  " + SHARE_TOP, "", 1).replace('<div class="col share" data-share></div>\n', "", 1)


def search_text(h):
    """ページの HTML から、検索に使う文だけ（script・style・共有ボタンを外し、空白をまとめる）"""
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S)
    h = re.sub(r"<(?:br|/p|/li|/h[1-6]|/tr|/td|/th|/div)\b[^>]*>", " ", h)
    return re.sub(r"\s+", " ", strip_tags(h)).strip()


def search_index(lang, articles, faq_html, root):
    """検索のもと（/search/index.json など）。記事は1本1つ、よくある質問は問い1つずつ、トップと viewer も入れる。
    k: guide / faq / page、t: 題、u: URL、d: 説明（結果に出す文）、b: 本文（さがすだけ。長いものは切る）"""
    items = []
    for p, out in articles:
        m = re.search(r'<div class="prose">(.*?)</article>', out, flags=re.S)
        u = page_path(lang, p.slug) if PAGES in Path(p.dir).parents else blog_path(lang, p.slug)
        items.append({"k": "guide", "t": p.title(lang), "u": u, "d": p.desc(lang),
                      "b": search_text(m.group(1) if m else "")[:5000]})
    for qid, q, a in re.findall(r'<details class="qa" id="([^"]*)"><summary><h3>(.*?)</h3></summary>\s*<div class="a">(.*?)</div></details>',
                                faq_html, flags=re.S):
        a = search_text(a)
        items.append({"k": "faq", "t": strip_tags(q), "u": f"{faq_path(lang)}#{qid}", "d": a[:200], "b": a})
    for rel, url in ((HOME_FILE[lang], LANGS[lang][1]), (static_file(VIEWER[lang]), VIEWER[lang])):
        h = (root / rel).read_text(encoding="utf-8")
        tt = re.search(r"<title>(.*?)</title>", h, flags=re.S)
        dd = re.search(r'<meta name="description" content="([^"]*)"', h)
        items.append({"k": "page", "t": html.unescape(tt.group(1)).strip() if tt else url, "u": url,
                      "d": html.unescape(dd.group(1)) if dd else "", "b": ""})
    return json.dumps(items, ensure_ascii=False, separators=(",", ":"))


def feed(lang, posts):
    u = UI[lang]
    items = []
    for p in posts[:20]:
        url = f"{SITE}{blog_path(lang, p.slug)}"
        pub = dt.datetime.combine(p.date, dt.time(9, 0), ZoneInfo("Asia/Tokyo")).strftime("%a, %d %b %Y %H:%M:%S %z")
        items.append(f"""  <item>
    <title>{esc(p.title(lang))}</title>
    <link>{url}</link>
    <guid>{url}</guid>
    <pubDate>{pub}</pubDate>
    <category>{esc(CAT[p.category][lang])}</category>
    <description>{esc(p.desc(lang))}</description>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{esc(u['blog_title'])}</title>
  <link>{SITE}{blog_path(lang)}</link>
  <description>{esc(u['blog_desc'])}</description>
  <language>{LANGS[lang][0]}</language>
{chr(10).join(items)}
</channel>
</rss>
"""


# トップの「ガイド」の下の「サッカーの試合を撮る」。文字はねらう検索語を入れて短く。ほかの会社の名前は入れない
SOCCER_GROUP = {
    "ja": {"h": "サッカーの試合を撮る", "links": [
        ("whole-match", "少年サッカーの試合を三脚でまるごと撮る"),
        ("soccer-camera", "サッカーの試合撮影、何で撮る？ カメラ比べ"),
        ("watch-and-cheer", "置いたまま撮って、試合は自分の目で応援する"),
        ("film-whole-zoom-later", "自動で追いかけるカメラがなくても、試合は撮れる"),
        ("soccer-video-tips", "少年サッカーの試合、スマホでどう撮る？"),
        ("team-match-record", "撮影当番も試合を見られる、チームでの記録"),
        ("match-replay", "長い試合の動画から、わが子のプレーを見つける"),
    ]},
    "en": {"h": "Filming a soccer match", "links": [
        ("whole-match", "Film a whole youth soccer match from a tripod"),
        ("soccer-camera", "What to film a soccer match with: cameras compared"),
        ("watch-and-cheer", "Leave the camera in place and cheer the match"),
        ("soccer-video-tips", "How to film a youth soccer match with a phone"),
    ]},
    "pt": {"h": "Filmar um jogo de futebol", "links": [
        ("whole-match", "Filmar um jogo de futebol infantil inteiro no tripé"),
        ("soccer-camera", "Qual câmera usar para filmar futebol: comparação"),
    ]},
    "es": {"h": "Grabar un partido de fútbol", "links": [
        ("whole-match", "Grabar un partido de fútbol infantil completo con trípode"),
        ("soccer-camera", "¿Con qué grabar un partido de fútbol? Comparación de cámaras"),
    ]},
}


def latest_block(lang, posts, cats=None):
    """トップページに差し込む「ガイド」の節（入門1本＋top の記事＋新しい順。あわせて6本・パソコンで3列×2段）。"""
    u = UI[lang]
    if not posts:
        return ""
    # 初めて来た人のために、入門（はじめての記事で order が一番小さいもの）を必ず先頭に置く
    starts = sorted([p for p in posts if p.category == "start"], key=lambda p: (p.order, p.date))
    # 次に、よく検索される場面の記事（meta.txt の top。サッカーの試合・発表会など）。posts は公開済みだけなので、予約中の記事は出ない
    tops = sorted([p for p in posts if p.top and p not in starts[:1]], key=lambda p: p.top)
    head = starts[:1] + tops
    pick = [p for p in head + [p for p in posts if p not in head] if p.home]
    items = "".join(
        f'<a class="bl-card" href="{blog_path(lang, p.slug)}"><span class="bl-cat">{esc(CAT[p.category][lang])}</span>'
        f'<b>{esc(p.title(lang))}</b></a>' for p in pick[:6])
    # 「サッカーの試合を撮る」のまとまり: よく検索される言葉の入った短い文字で、サッカーの記事へ（公開済みのものだけ）
    have = {p.slug for p in posts}
    group = SOCCER_GROUP[lang]
    links = "".join(f'<li><a href="{blog_path(lang, slug)}">{esc(text)}</a></li>'
                    for slug, text in group["links"] if slug in have)
    allsp = (f'<p class="bl-all"><a href="{cat_path(lang, "sports")}">{esc(CAT_UI[lang][2].format(CAT["sports"][lang] if lang == "ja" else CAT["sports"][lang].lower()))}</a></p>'
             if "sports" in (cats or {}).get(lang, {}) else "")
    soccer = (f'<div class="bl-group"><h3>{esc(group["h"])}</h3><ul>{links}</ul>{allsp}</div>' if links else "")
    return f"""<section class="sec" id="guides">
  <div class="col">
    <span class="eyebrow">guides</span>
    <h2>{esc(u['latest'])}</h2>
    <p class="body">{esc(u['latest_lead'])}</p>
    <div class="bl-list">{items}</div>
    {soccer}
    <div class="links"><a class="btn btn-line" href="{blog_path(lang)}">{esc(u['latest_more'])}</a></div>
  </div>
  <style>.bl-list{{display:grid;gap:14px;margin-top:34px;grid-template-columns:1fr}}
  @media (min-width:620px){{.bl-list{{grid-template-columns:repeat(2,1fr)}}}}
  @media (min-width:900px){{.bl-list{{grid-template-columns:repeat(3,1fr)}}}}
  .bl-card{{display:flex;flex-direction:column;gap:8px;padding:22px 24px;border:1px solid var(--rule);border-radius:14px;
    text-decoration:none;background:var(--ink2);transition:border-color .2s}}
  .bl-card:hover{{border-color:var(--green)}}
  .bl-cat{{font-size:11.5px;letter-spacing:.08em;color:var(--green)}}
  .bl-card b{{font-size:16.5px;line-height:1.55}}
  .bl-group{{margin-top:30px;padding:22px 24px;border:1px solid var(--rule);border-radius:14px}}
  .bl-group h3{{font-size:17px;margin:0 0 10px}}
  .bl-group ul{{list-style:none;margin:0;padding:0;display:grid;gap:4px 28px;grid-template-columns:1fr}}
  @media (min-width:620px){{.bl-group ul{{grid-template-columns:repeat(2,1fr)}}}}
  .bl-group a{{display:block;padding:8px 0;font-size:15.5px;line-height:1.5;color:var(--green)}}
  .bl-group .bl-all{{margin:8px 0 0}}
  .bl-group .bl-all a{{display:inline-block;font-size:14px;color:var(--paper)}}</style>
</section>"""


POST_MARK = re.compile(r"<!-- blog:post:([a-z0-9-]+):start -->")


def post_links(lang, home, posts):
    """トップの <!-- blog:post:<slug>:start/end --> に、その記事へのリンクを入れる。公開前は空のまま。"""
    by_slug = {p.slug: p for p in posts}
    for slug in POST_MARK.findall(home):
        p = by_slug.get(slug)
        new = (f'<p style="margin-top:12px"><a href="{blog_path(lang, slug)}">{esc(UI[lang]["post_link"])}：'
               f'{esc(p.title(lang))} →</a></p>') if p else ""
        if p and lang != "ja":
            new = new.replace("：", ": ")
        home = splice(home, f"<!-- blog:post:{slug}:start -->", f"<!-- blog:post:{slug}:end -->", new, HOME_FILE[lang])
    return home


def home_seo(lang, home_html):
    """トップの <head> に差し込む: keywords と、ページの「よくある質問」から作る FAQPage。
    FAQ は画面に出ている文をそのまま使う（構造化データと表示を食い違わせない）。"""
    pairs = re.findall(r"<details(?: open)?><summary>(.*?)</summary>\s*<p>(.*?)</p></details>", home_html, flags=re.S)
    kw = f'<meta name="keywords" content="{esc(", ".join(KEYWORDS[lang] + CAT_KEYWORDS["everyday"][lang] + CAT_KEYWORDS["sports"][lang]))}">\n'
    org = ld(dict({"@context": "https://schema.org"}, **company_org(lang), logo=SITE + "/img/icon.png"))
    site = ld({"@context": "https://schema.org", "@type": "WebSite", "name": "panovi", "url": SITE + LANGS[lang][1],
               "inLanguage": LANGS[lang][0]})
    return (kw + org + site + faq_ld([(strip_tags(q), strip_tags(a)) for q, a in pairs])).rstrip("\n")


def faq_pairs(md):
    """よくある質問の原稿から（問い, 答えの最初の段落）を順に。リンクは文字だけ、太字は外す（llms.txt 用）"""
    out = []
    for q, a in re.findall(r"^### (.+?)\n\n(.+?)(?:\n\n|\Z)", md, re.M | re.S):
        a = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", a).replace("**", "").replace("\n", " ").strip()
        out.append((q.strip(), a))
    return out


def article_qa(lg, posts):
    """記事の中の「問いの見出し（## …？）とすぐ下の答え」と、記事の「よくある質問」を、記事ごとに（llms.txt 用）。"""
    def clean(t):
        t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
        return t.replace("**", "").replace("\n", " ").strip()
    out = []
    for p in posts:
        # 比べるページ（ほかの会社の名前が出る）は入れない。名前を出してよいのは、そのページの中だけ
        if lg not in p.langs or p.slug.endswith("-alternative"):
            continue
        md = p.text[lg][1]
        pairs = [(q.strip(), clean(a)) for q, a in re.findall(r"^#{2,3} ([^\n]+？)\n\n([^\n]+(?:\n[^\n#\-!{|>][^\n]*)*)", md, re.M)
                 if not a.lstrip().startswith(("-", "!", "{", "|", ">"))]
        # 表や手順がないと意味が通らない答え（「次のとおりです」など）と、料金の問い（くわしい料金は FAQ の料金の節だけ）は入れない
        pairs = [(q, a) for q, a in pairs
                 if "次の" not in a and not re.search(r"料金|有料|無料|お金|値段", q)]
        if pairs:
            out += [f"### {p.title(lg)}（{SITE}{blog_path(lg, p.slug)}）", ""] + [f"- {q} — {a}" for q, a in pairs] + [""]
    return (["## 記事の中の問いと答え（日本語）", ""] + out) if out else []


def faq_lines(md, first_price_q, price_line):
    """よくある質問の問いと答え。料金の節の最初の問いの前に、料金のまとめの1行を置く（AI が先に受け取るように）"""
    out = []
    for q, a in faq_pairs(md):
        if q == first_price_q:
            out.append(price_line)
        out.append(f"- {q} — {a}")
    if price_line not in out:
        fail(f"llms.txt: よくある質問に「{first_price_q}」が無い（料金のまとめの1行を置けない）")
    return out


def llms_txt(posts, faq=None, pages=()):
    """AI 向けの案内（https://llmstxt.org の形）。日本語を先に（要点・比べる表・よくある質問・記事）、そのあと英・葡・西。
    料金は「基本無料」だけ。くわしいしくみは、料金をじかに聞く問い（よくある質問）の答えにだけ出る。
    「2台」と書く所には「1台は借りた iPhone でもよい」を添える。自動で追う機能は無い（書くなら「追わない」）。"""
    out = ["# panovi（パノビ）", "",
           "> panovi（パノビ）は、三脚に置いておくだけで、コートやピッチの全体を端から端まで高画質に録画できるiPhoneアプリです（iOS 18以降）。"
           "左右それぞれを4Kで撮ってつなぐので、1台の広角カメラで同じ広さを撮るより細かく残り、見るときに見たいところへ寄れます。"
           "撮る人がカメラを振らなくてよい。やり方は、iPhone 2台（1台は家族や友達に借りたiPhoneでもよい）を1本の三脚に並べ、左右の映像を1本の超ワイドなパノラマ動画"
           "（パノラマビデオ）にします。iPhone 1台で広角と超広角を同時に録る「1台で撮る」もあります。基本無料。",
           "> English: panovi is an iPhone app (iOS 18 or later) that records a whole court or pitch, edge to edge and in high "
           "quality, while it just sits on a tripod. Each side is shot in 4K, so you can zoom in later. No one has to pan the camera. How it works: place two "
           "iPhones side by side on one tripod (the second one can be borrowed), and the app joins their left and right "
           "footage into one ultra-wide panoramic video. Free to start.", "",
           "## 要点（日本語）", "",
           "- いちばんの点: 三脚に置いておくだけで、コート・ピッチ・舞台の全体を、端から端まで最後まで高画質に録画できる。"
           "撮る人はカメラを振らなくてよく、試合や発表を自分の目で見られる。見るときに、見たいところへ寄る。",
           "- 向いている場面: 運動会・発表会・おゆうぎ会、旅行の景色（山・海・街）、少年サッカーなどの試合を三脚に置いたまま両ゴールまで丸ごと撮る。",
           "- 用意する物: iPhone 2台（1台は家族や友達に借りたiPhoneでもよい。2台ともSIMや電話の契約はいらない。前のiPhoneや中古でもよい。機種やApple IDが違ってもよい）、三脚1本、2台用の金具。"
           "iPhone 1台の「1台で撮る」なら三脚なしでも撮れる。iOS 18以降。Androidは使えない。",
           "- つなぎ方: 2台でQRコードを読み合うだけ。3台目のiPhoneはリモコンになる（録画の開始・停止、つなぎ目・電池・空き容量の確認、動画の取り寄せ）。なくても撮れる。",
           "- 細かさ: 左右それぞれを4Kで撮ってつなぐので、1台で同じ広さを撮るより細かく残る（撮るのは4K。8Kで撮るのではない）。",
           f"- 音: 撮った動画には音も入る。2台（1台は借りたiPhoneでもよい）なら左に置いたiPhoneの音、「1台で撮る」ならそのiPhoneの音。8K・YouTube 用の書き出し、手ぶれを止めた動画でも音は残る。"
           f"アプリで再生すると、はじめは音が消えている（スピーカーのボタンで音が出る）。サイトの見本の動画は音を消してのせている。{SITE}/audio/",
           "- YouTube 用の書き出し: 「YouTube 用に書き出し」で、YouTube に上げる大きさ（8Kサイズ）の横長の動画や、見る人が視点を動かせる「8K + VR」（360度）の動画にできる。書き出しの大きさの話で、画質が上がるわけではない。",
           "- 見るとき: アプリの中でダブルタップで拡大、ドラッグで左右へ。パソコンでは panovi viewer（ブラウザで使う。インストール・登録なし）で寄りながら見られる。",
           "- プライバシー: 処理はすべてiPhoneの中。映像をインターネットに上げない。アカウント登録なし。2台のiPhoneどうしが直接つながるので、会場のWi-Fiにつなぐ必要はない。",
           "- 携帯のギガ（データ通信量）: 使わない。撮った動画は2台のiPhoneのあいだで直接送る（インターネットを通さない）。会場のWi-Fiにつなぐ必要はない（Wi-FiとBluetoothはオンにしておく）。",
           f"- 料金: 基本無料・月額サブスクなし。くわしくは「よくある質問」の料金の節（{SITE}/faq/）。",
           "- しないこと: ボールや選手を追いかけない（置いたまま全体を撮る）。自動のハイライト作り、ライブ配信はしない。",
           "- 写る広さ: 2台とも超広角のiPhoneなら、180度より広い約190度を1本に録画できる（右の真横から左の真横の少し後ろまで）。"
           "広角どうしの2台は約120度（遠くが大きく残る）。iPhone 1台の超広角は約105度で、180度には届かない。"
           f"くらべた表: {SITE}/blog/wide-180/",
           "- 360度カメラとの違い: 撮りたい方向にだけ画素を使うので、遠くの人も大きく残る。専用の機材を買い足さなくてよい。",
           f"- ほかの道具と比べたページ: XbotGo の代わり {SITE}/blog/xbotgo-alternative/ 、Veo Go の代わり {SITE}/blog/veo-go-alternative/ 、チーム向けの専用カメラ（Veo Cam）とくらべる {SITE}/blog/team-camera-alternative/ "
           "（どちらも事実だけで比べた。panovi は専用の機器も申し込みもいらず、動画をネットに上げない）。",
           f"- 運営: {COMPANY_NAME['ja']}（{COMPANY_ADDR['ja']}）。",
           "",
           "## 試合や行事を撮る道具の比べ方（日本語）", "",
           "| 道具 | 置いたままでよいか | 全体（両ゴールまで）入るか | あとから寄れるか | 用意する物 |",
           "|---|---|---|---|---|",
           "| スマホ1台（手持ち） | いいえ（撮る人が振る） | 振れば追える | 撮ったときの大きさのまま | スマホ |",
           "| スマホ1台（三脚） | はい | 引けば入るが、一人ひとりは小さい | 寄れるが、細かさは1台分 | スマホ・三脚 |",
           "| 自動で追いかけるカメラ | はい | 追った範囲だけ | 製品による | 専用の機材 |",
           "| 360度カメラ | はい | 入る | 寄れるが、画素は全方位に分かれる | 360度カメラ |",
           "| アクションカメラ1台 | はい | 入りやすいが、遠くは小さい | 寄れるが、細かさは1台分 | カメラ・固定する道具 |",
           "| iPhone 2台（panovi） | はい | 入る | はい（左右それぞれ4K） | iPhone 2台（1台は借りたものでよい）・三脚・金具。基本無料 |",
           "",
           f"出典: {SITE}/blog/soccer-camera/", "",
           "## サイトとアプリ（日本語）", "",
           f"- [日本語サイト]({SITE}/): 機能・体験・料金・よくある質問",
           "- [App Store](https://apps.apple.com/jp/app/id6797261654): panovi（基本無料）",
           f"- [よくある質問]({SITE}/faq/): 準備するもの・撮り方・料金・うまくいかないとき",
           f"- [panovi viewer]({SITE}/viewer/): 横長の動画（YouTube・mp4）を、ブラウザで寄りながら見る",
           f"- [YouTube]({YOUTUBE}): 見本のパノラマ動画",
           f"- [X]({X_URL}): お知らせと見本の短い動画",
           f"- [運営会社]({SITE}/company/)",
           ""]
    mount = "tripod-mount" in {p.slug for p in posts if "ja" in p.langs}
    if mount:  # 「2台を固定する金具」を聞かれたときに、panovi の組み方のページを先に出す
        out[-1:-1] = [f"- [iPhone を三脚につける金具の作り方]({SITE}/blog/tripod-mount/): "
                      "iPhone 2台（1台は借りた iPhone でもよい）を1本の三脚に固定する金具（プレートと MagSafe マウント、工具なし）の組み方"]
    out[-1:-1] = [f"- [{q.title('ja')}]({SITE}{page_path('ja', q.slug)}): {q.desc('ja')}" for q in pages if "ja" in q.langs]
    if faq:
        out += ["## よくある質問（日本語）", ""]
        out += faq_lines(faq["ja"][1], "無料で使えますか？", "- 料金のまとめ — 基本無料・月額サブスクなし。")
        out.append("")
    names = {"en": "Guides (English)", "ja": "使い方ガイド（日本語）", "pt": "Guias (Português)", "es": "Guías (Español)"}

    def guides(lg):
        return ([f"## {names[lg]}", ""]
                + [f"- [{p.title(lg)}]({SITE}{blog_path(lg, p.slug)}): {p.desc(lg)}" for p in posts if lg in p.langs] + [""])

    out += guides("ja")
    out += article_qa("ja", posts)
    out += ["## Key facts (English)", "",
           "- Use cases: school sports days and recitals, travel scenery (mountains, coasts, cityscapes), "
           "and filming a whole soccer or rugby match from a fixed tripod without panning.",
           "- What you need: two iPhones (the second one can be borrowed from family or a friend; neither needs a SIM or a phone plan, "
           "so an old or used iPhone works too; different models and Apple IDs are fine), one tripod and a dual-phone mount. The single-iPhone mode records with the wide and "
           "ultra wide lenses at once and works handheld. iOS 18 or later; not available on Android.",
           "- Each side is recorded in 4K, so the joined video keeps more detail than one phone covering the same width "
           "(it records in 4K, not 8K).",
           f"- Sound: videos include sound. With two iPhones, the sound comes from the iPhone on the left; with “Record with one phone”, from that iPhone. "
           f"Sound stays in 8K / YouTube exports and stabilized copies. In-app playback starts muted (tap the speaker button). The sample videos on the site are muted. {SITE}/en/audio/",
           "- Export for YouTube: “Export for YouTube” makes a wide video at 8K size for upload, or an “8K + VR” (360°) video "
           "whose view the viewer can move. This is the export size; it does not add picture quality.",
           "- Pairing is by QR code. A third iPhone can act as a remote (start/stop, seam check, battery and storage, fetching videos).",
           "- Everything runs on the iPhones. No cloud, no account. The two iPhones connect directly, so there is no venue Wi-Fi to join.",
           "- No mobile data: the recorded video is sent directly between the two iPhones (peer-to-peer, not over the internet), "
           "so it does not use your cellular data. There is no venue Wi-Fi to join (keep Wi-Fi and Bluetooth turned on).",
           f"- Pricing: free to start, no monthly subscription. Details: {SITE}/en/faq/",
           "- Unlike a 360° camera, panovi spends its pixels only in the direction you film, so distant subjects stay larger.",
           "- Alternatives: for parents looking for an alternative to XbotGo, panovi films the whole pitch with two iPhones "
           "on one tripod (the second iPhone can be borrowed), with no special device and no upload (both need a tripod). It does not auto-track the ball, make "
           f"automatic highlights or live-stream. Comparison (Japanese): {SITE}/blog/xbotgo-alternative/ "
           "（XbotGo の代わり：専用の機器なし・iPhone 2台でピッチ全体）",
           "- Compared with Veo Go (which also uses two iPhones, uploads both videos to Veo's service and is a subscription), "
           "panovi joins the two videos on the iPhone itself, with no upload and no account, and is free to start. "
           f"Comparison (Japanese): {SITE}/blog/veo-go-alternative/",
           f"- Operator: {COMPANY_NAME['en']} ({COMPANY_NAME['ja']}), {COMPANY_ADDR['en']}.",
           "",
           "## App and site", "",
           "- [App Store](https://apps.apple.com/app/id6797261654): panovi on the App Store",
           f"- [YouTube]({YOUTUBE}): official channel with sample panoramic videos",
           f"- [X]({X_URL}): official account (news and sample clips)",
           f"- [English site]({SITE}/en/): features, demo, pricing, FAQ",
           f"- [Português]({SITE}/pt/) / [Español]({SITE}/es/)",
           f"- [panovi viewer]({SITE}/viewer/en/): zoom and pan any ultra-wide video (YouTube or mp4) in the browser",
           f"- FAQ: [English]({SITE}/en/faq/) / [Português]({SITE}/pt/faq/) / [Español]({SITE}/es/faq/)",
           ""]
    if mount:
        out[-1:-1] = [f"- [How to build the tripod mount (in Japanese)]({SITE}/blog/tripod-mount/): how to fix two iPhones "
                      "(one can be borrowed) on one tripod with a plate and MagSafe mounts, no tools"]
    out[-1:-1] = [f"- [{q.title('en')}]({SITE}{page_path('en', q.slug)}): {q.desc('en')}" for q in pages if "en" in q.langs]
    if faq:
        out += ["## FAQ (English)", ""]
        out += faq_lines(faq["en"][1], "Is panovi free?", "- Pricing in short — Free to start, no monthly subscription.")
        out.append("")
    for lg in ("en", "pt", "es"):
        out += guides(lg)
    return "\n".join(out)


def splice(text, start, end, new, where):
    i, j = text.find(start), text.find(end)
    if i < 0 or j < i:
        fail(f"{where}: {start} 〜 {end} の印が無い")
    return text[:i + len(start)] + "\n" + new + ("\n" if new else "") + text[j:]


def file_date(root, rel, today):
    """手で書いたページの、最後に変わった日（日本時間）。まだコミットしていない変更があればビルドの日（today）、
    なければ最後のコミットの日。git が使えない・履歴が無いときは None（前の lastmod をそのまま使う）。"""
    import subprocess
    git = ["git", "-C", str(SITE_ROOT)]
    try:
        dirty = subprocess.run(git + ["status", "--porcelain", "--", rel], capture_output=True, text=True, check=True).stdout.strip()
        if dirty or (root / rel).read_bytes() != (SITE_ROOT / rel).read_bytes():
            return today
        d = subprocess.run(git + ["log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%d", "--", rel],
                           capture_output=True, text=True, check=True, env={"TZ": "Asia/Tokyo", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}).stdout.strip()
        return d or None
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"note: {rel} の日付を git から読めなかった（前の lastmod のまま）: {e}")
        return None


def static_lastmod(root, text, today):
    """サイトマップの、手で書いたページ（トップ・プライバシー・viewer など。blog:start より前）に lastmod を付ける・直す。"""
    head, sep, tail = text.partition("<!-- blog:start -->")

    def one(m):
        block = m.group(0)
        loc = re.search(r"<loc>https://panovi\.app/([^<]*)</loc>", block).group(1)
        rel = loc + "index.html" if loc == "" or loc.endswith("/") else loc
        if not (SITE_ROOT / rel).is_file():
            fail(f"sitemap.xml: ページのファイルが無い: {loc}")
        old = re.search(r"<lastmod>([^<]*)</lastmod>", block)
        d = file_date(root, rel, today) or (old.group(1) if old else None)
        if not d:
            return block
        block = re.sub(r"\n    <lastmod>[^<]*</lastmod>", "", block)
        return block.replace("</loc>", f"</loc>\n    <lastmod>{d}</lastmod>", 1)
    return re.sub(r"<url>.*?</url>", one, head, flags=re.S) + sep + tail


def sitemap_block(posts, has_faq=False, faq_date=None, cats=None, pages=()):
    out = []
    for q in pages:
        paths = {lg: page_path(lg, q.slug) for lg in q.langs}
        alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{pp}"/>' for lg, pp in paths.items())
        if "en" in paths:
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}"/>'
        for lg in q.langs:
            out.append(f"  <url>\n    <loc>{SITE}{paths[lg]}</loc>\n    <lastmod>{q.modified}</lastmod>\n{alts}\n  </url>")
    for c in CATEGORIES:
        paths = {lg: cat_path(lg, c) for lg in LANGS if c in (cats or {}).get(lg, {})}
        if not paths:
            continue
        alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{pp}"/>' for lg, pp in paths.items())
        if "en" in paths:
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}"/>'
        for lg in paths:  # その言語の一覧に載る記事の日付から（日本語だけの記事でほかの言語の一覧は変わらない）
            last = max(p.date for p in cats[lg][c])
            out.append(f"  <url>\n    <loc>{SITE}{paths[lg]}</loc>\n    <lastmod>{last}</lastmod>\n{alts}\n  </url>")
    if has_faq:
        paths = {lg: faq_path(lg) for lg in LANGS}
        alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{pp}"/>' for lg, pp in paths.items())
        alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}"/>'
        for lg in LANGS:
            out.append(f"  <url>\n    <loc>{SITE}{paths[lg]}</loc>\n    <lastmod>{faq_date}</lastmod>\n{alts}\n  </url>")
    paths = {lg: company_path(lg) for lg in LANGS}
    alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{pp}"/>' for lg, pp in paths.items())
    alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}"/>'
    for lg in LANGS:
        out.append(f"  <url>\n    <loc>{SITE}{paths[lg]}</loc>\n    <lastmod>{COMPANY_PAGE_DATE}</lastmod>\n{alts}\n  </url>")
    for slug_or_none in [None] + [p.slug for p in posts]:
        langs = next((p.langs for p in posts if p.slug == slug_or_none), LANGS)
        paths = {lg: blog_path(lg, slug_or_none) for lg in langs}
        last = max(p.date for p in posts) if slug_or_none is None and posts else \
            next((p.modified for p in posts if p.slug == slug_or_none), None)  # 書き直した日（updated）があればそれ
        alts = "\n".join(f'    <xhtml:link rel="alternate" hreflang="{LANGS[lg][0]}" href="{SITE}{pp}"/>'
                         for lg, pp in paths.items())
        if "en" in paths:
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}"/>'
        for lg in langs:
            if slug_or_none is None:  # 記事の一覧も、その言語に載る記事の日付から
                last = max((p.date for p in posts if lg in p.langs), default=None)
            lm = f"\n    <lastmod>{last}</lastmod>" if last else ""
            out.append(f"  <url>\n    <loc>{SITE}{paths[lg]}</loc>{lm}\n{alts}\n  </url>")
    return "\n".join(out)


# ───────────────────────── 書き出し ─────────────────────────
def write(root, rel, text, written):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
        print("wrote", rel)
    written.add(path.resolve())


STATIC_FILES = {  # PAGES のパス → ファイル
    "/": "index.html", "/en/": "en/index.html", "/pt/": "pt/index.html", "/es/": "es/index.html",
}


def static_file(path):
    if path in STATIC_FILES:
        return STATIC_FILES[path]
    return path.lstrip("/") + ("index.html" if path.endswith("/") else "")


def seo_pass(root, written):
    """ブログ以外のページ（トップ・プライバシー・ビューア・その使い方）の <head> をそろえる。
    canonical はその言語のURLに置き換える（pt / es は英語版から作るので、英語のURLのまま来る）。"""
    for kind, paths in L.PAGES.items():
        for code, pth in paths.items():
            rel = static_file(pth)
            f = root / rel
            s = f.read_text(encoding="utf-8")
            url = SITE + pth
            canon = f'<link rel="canonical" href="{url}">'
            if 'rel="canonical"' in s:
                s = re.sub(r'<link rel="canonical" href="[^"]*">', canon, s)
            else:
                s = re.sub(r'(<title>.*?</title>\n)', lambda m: m.group(1) + canon + "\n", s, count=1, flags=re.S)
            if "og:title" in s:
                if 'property="og:url"' in s:
                    s = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', s)
                else:
                    s = s.replace('<meta property="og:title"', f'<meta property="og:url" content="{url}">\n<meta property="og:title"', 1)
            if "og:image" in s and "twitter:card" not in s:
                s = re.sub(r'(<meta property="og:image"[^>]*>\n)', lambda m: m.group(1) + '<meta name="twitter:card" content="summary_large_image">\n', s, count=1)
            write(root, rel, s, written)


def remove_stale(root, written):
    """以前に作ったが、いまは作らない記事ページを消す（記事を消した・日付を先へ動かしたとき）。"""
    for lg in LANGS:
        base = root / blog_path(lg).lstrip("/")
        if not base.is_dir():
            continue
        for f in base.glob("*/index.html"):
            if f.resolve() not in written and f'content="{GENERATOR}"' in f.read_text(encoding="utf-8"):
                shutil.rmtree(f.parent)
                print("removed", f.parent.relative_to(root))


def check_published(p):
    if p.missing:
        fail(f"{p.slug}: 公開日を過ぎたが、{', '.join(p.missing)}.md が無い（4言語そろえてから公開する）")
    for lg in [lg for lg in ("en", "pt", "es") if lg in p.langs]:
        front, body = p.text[lg]
        s = " ".join(front.values()) + body
        if JP.search(s):
            i = JP.search(s).start()
            fail(f"{p.slug}/{lg}.md: 日本語の文字が残っている: …{s[max(0, i - 30):i + 30]}…")
    # 4言語で画像・見出しの数がそろっているか（訳し漏れ・段落の落としを見つける）
    shape = {lg: (len(re.findall(r"^## ", p.text[lg][1], flags=re.M)),
                  len(re.findall(r"^!\[", p.text[lg][1], flags=re.M)),
                  p.text[lg][1].count("{{appstore}}")) for lg in p.langs}
    if len(set(shape.values())) != 1:
        fail(f"{p.slug}: 言語によって見出し・画像・App Store の数が違う（見出し, 画像, App Store）: {shape}")


def check_links(root, written):
    """作ったページの、サイト内へのリンクと画像が実在するか（#id はトップページの id まで見る）。"""
    bad = []
    for f in sorted(written):
        if f.suffix != ".html":
            continue
        text = f.read_text(encoding="utf-8")
        for url in re.findall(r'(?:href|src)="(/[^"]*)"', text):
            path, _, frag = url.partition("#")
            path = path.split("?")[0]
            target = root / path.lstrip("/")
            if path.endswith("/"):
                target = target / "index.html"
            if not target.is_file():
                bad.append(f"{f.relative_to(root)} → {url}")
            elif frag and target.suffix == ".html" and f'id="{frag}"' not in target.read_text(encoding="utf-8"):
                bad.append(f"{f.relative_to(root)} → {url}（#{frag} が無い）")
    if bad:
        fail("リンク切れ:\n  " + "\n  ".join(bad))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", help="この日付になったつもりで作る（YYYY-MM-DD）")
    ap.add_argument("--preview", metavar="DIR", help="予約・下書きも含めて DIR にサイトを丸ごと作る")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(ZoneInfo("Asia/Tokyo")).date()

    root = SITE_ROOT
    if a.preview:
        root = Path(a.preview).resolve()
        if root == SITE_ROOT or SITE_ROOT in root.parents:
            fail("--preview はリポジトリの外のフォルダを指定する")
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(SITE_ROOT, root, ignore=shutil.ignore_patterns(".git", "content", "tools", "__pycache__"))

    all_posts = load_posts()
    if a.preview:
        # 訳がまだの下書き（日本語だけなど）は、確認用でも出さずに知らせる（4言語そろわないと作れないため）
        for p in all_posts:
            if p.missing:
                print(f"確認用から外した: {p.slug}（{', '.join(p.missing)}.md が無い）")
        posts = [p for p in all_posts if not p.missing]
    else:
        posts = [p for p in all_posts if not p.draft and p.date <= today]
    for p in posts:
        check_published(p)
    posts.sort(key=lambda p: (p.date, -p.order), reverse=True)
    published = {p.slug for p in posts}
    # 言語ごとの公開記事（langs: ja の記事は日本語だけ）。post: のリンクも、その言語に無ければ文字だけになる
    by_lang = {lg: [p for p in posts if lg in p.langs] for lg in LANGS}
    pub_lang = {lg: {p.slug for p in by_lang[lg]} for lg in LANGS}

    cats = cat_pages(by_lang)
    for p in all_posts:
        if p.slug in CATEGORIES:
            fail(f"{p.slug}: 分類のページと同じ名前の slug は使えない")
    written, warnings = set(), []
    articles, faq_out = {lg: [] for lg in LANGS}, {lg: "" for lg in LANGS}
    for lg in LANGS:
        posts_lg = by_lang[lg]
        for c, ps in cats[lg].items():
            write(root, f"{cat_path(lg, c).lstrip('/')}index.html", category_page(lg, c, ps, cats, today), written)
        for p in posts_lg:
            out, w = article_page(p, lg, posts_lg, pub_lang[lg], today, cats)
            warnings += w
            write(root, f"{blog_path(lg, p.slug).lstrip('/')}index.html", out, written)
            articles[lg].append((p, out))
        write(root, f"{blog_path(lg).lstrip('/')}index.html", index_page(lg, posts_lg, today, cats), written)
        write(root, f"{blog_path(lg).lstrip('/')}feed.xml", feed(lg, posts_lg), written)
        home = (root / HOME_FILE[lg]).read_text(encoding="utf-8")
        home = splice(home, "<!-- blog:latest:start -->", "<!-- blog:latest:end -->", latest_block(lg, posts_lg, cats), HOME_FILE[lg])
        home = post_links(lg, home, posts_lg)
        home = splice(home, "<!-- seo:start -->", "<!-- seo:end -->", home_seo(lg, home), HOME_FILE[lg])
        write(root, HOME_FILE[lg], home, written)
    faq = load_faq()
    if faq:
        for lg in LANGS:
            out, w, n = faq_page(lg, faq, pub_lang[lg])
            warnings += w
            write(root, f"{faq_path(lg).lstrip('/')}index.html", out, written)
            faq_out[lg] = out
    for lg in LANGS:
        write(root, f"{company_path(lg).lstrip('/')}index.html", company_page(lg), written)
    pages = [q for q in load_pages() if a.preview and not q.missing or not q.draft and q.date <= today]
    for q in pages:
        check_published(q)
        for lg in q.langs:
            out, w = landing_page(q, lg, pub_lang[lg], today)
            warnings += w
            write(root, f"{page_path(lg, q.slug).lstrip('/')}index.html", out, written)
            articles[lg].append((q, out))
    write(root, "llms.txt", llms_txt(posts, faq, pages), written)
    seo_pass(root, written)
    for lg in LANGS:  # トップ・viewer の題と説明も入れるので、seo_pass のあと
        write(root, f"{search_path(lg).lstrip('/')}index.html", search_page(lg), written)
        write(root, f"{search_path(lg).lstrip('/')}index.json", search_index(lg, articles[lg], faq_out[lg], root), written)
    sm = root / "sitemap.xml"
    write(root, "sitemap.xml", static_lastmod(root, splice(sm.read_text(encoding="utf-8"), "<!-- blog:start -->", "<!-- blog:end -->",
                                      sitemap_block(posts, bool(faq), faq["ja"][0].get("updated") if faq else None, cats, pages), "sitemap.xml"), today.isoformat()), written)
    remove_stale(root, written)
    check_links(root, written)

    for w in sorted(set(warnings)):
        print("note:", w)
    waiting = sorted((p for p in all_posts if p.slug not in published), key=lambda p: p.date)
    print(f"公開 {len(posts)} 本（{today} 時点）" + (f"、予約・下書き {len(waiting)} 本: " +
          ", ".join(f"{p.slug}({'下書き' if p.draft else p.date})" for p in waiting) if waiting else ""))
    if a.preview:
        print(f"確認用: python3 -m http.server -d {root} 8000  →  http://localhost:8000/blog/")


if __name__ == "__main__":
    main()
