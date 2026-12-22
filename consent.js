/* アクセス解析（Google Analytics）・Google タグマネージャー（GTM）・Google 広告のコンバージョンの読み込みと、EU などでの Cookie の同意。
   ブラウザのタイムゾーンがヨーロッパの人には、「許可する」を押すまで、どれも読み込まない（Cookie を入れない）。
   それ以外の地域は今までどおり読み込む。どの地域でも「許可しない」を選んだ人には読み込まない。
   選び直しはプライバシーポリシーの「Cookie の設定を変える」（panoviConsent.open()）から。 */
(function () {
  var ID = "G-66MNHHN4NJ", KEY = "panovi-consent";
  var GTM = "GTM-MW7S9MZB";      // Google タグマネージャー（W347・利用者のコードの ID）
  var ADS = "AW-18585924541";    // Google 広告。コンバージョン「AppStoreへ」（W348）は各ページの head の gtag_report_conversion から
  // 利用者の GTM のコードの gtag の定義（dataLayer に push するだけ）。ほかに先に定義されていても、同じことをするだけなので害はない
  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { dataLayer.push(arguments); };
  gtag("js", new Date());
  gtag("config", ID);
  gtag("config", ADS);

  function get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function put(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  var tz = "";
  try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) {}
  // EU・EEA・イギリス・スイス（ヨーロッパのタイムゾーン＋大西洋の島々とキプロス）
  var eu = /^(Europe|Arctic)\//.test(tz) || /^Atlantic\/(Canary|Madeira|Azores|Reykjavik|Faroe)$/.test(tz) ||
    /^Asia\/(Nicosia|Famagusta)$/.test(tz);

  var loaded = false;
  function add(src) {
    var s = document.createElement("script");
    s.async = true;
    s.src = src;
    document.head.appendChild(s);
  }
  // 許可のあと（日本などは、すぐ）にだけ読む。GA と Google 広告は gtag.js（上の config 2つ）、GTM は gtm.js
  function load() {
    if (loaded) return;
    loaded = true;
    add("https://www.googletagmanager.com/gtag/js?id=" + ID);
    dataLayer.push({ "gtm.start": new Date().getTime(), event: "gtm.js" });  // GTM のふつうの形と同じ（All Pages のトリガーが動くように）
    add("https://www.googletagmanager.com/gtm.js?id=" + GTM);
  }
  function clearCookies() {
    document.cookie.split(";").forEach(function (c) {
      var name = c.split("=")[0].trim();
      if (!/^(_ga|_gcl)/.test(name)) return;  // GA と Google 広告の Cookie
      ["", "; domain=" + location.hostname, "; domain=." + location.hostname.replace(/^www\./, "")].forEach(function (d) {
        document.cookie = name + "=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/" + d;
      });
    });
  }

  var T = {
    ja: ["panovi のサイトをよくするために、どのページが読まれているか、広告から App Store へ進んだ人がいるかを数えたいです。お名前やメールアドレスは集めません。Google アナリティクス・Google 広告・Google タグマネージャーの Cookie を使い、許可するまでは読み込みません。", "許可する", "許可しない", "くわしく", "/privacy/"],
    en: ["To make the panovi site better, we’d like to count which pages are read and whether people who came from an ad went on to the App Store. We don’t collect your name or email address. This uses cookies from Google Analytics, Google Ads and Google Tag Manager, and nothing loads unless you allow it.", "Allow", "Decline", "Learn more", "/en/privacy/"],
    pt: ["Para melhorar o site do panovi, queremos contar quais páginas são lidas e se quem veio de um anúncio seguiu para a App Store. Não coletamos seu nome nem seu e-mail. Isso usa cookies do Google Analytics, do Google Ads e do Google Tag Manager, e nada é carregado se você não permitir.", "Permitir", "Recusar", "Saiba mais", "/pt/privacy/"],
    es: ["Para mejorar el sitio de panovi, queremos contar qué páginas se leen y si quienes llegaron desde un anuncio siguieron a la App Store. No recopilamos tu nombre ni tu correo. Esto usa cookies de Google Analytics, Google Ads y Google Tag Manager, y nada se carga si no lo permites.", "Permitir", "Rechazar", "Más información", "/es/privacy/"]
  };

  function banner() {
    var old = document.getElementById("panovi-consent");
    if (old) old.remove();
    var t = T[(document.documentElement.lang || "en").slice(0, 2)] || T.en;
    var b = document.createElement("div");
    b.id = "panovi-consent";
    b.setAttribute("role", "dialog");
    b.setAttribute("aria-label", "Cookie");
    b.innerHTML = '<style>#panovi-consent{position:fixed;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom,0px));z-index:9999;' +
      'max-width:640px;margin:0 auto;padding:16px 18px;border-radius:14px;background:#15171a;color:#eceff1;border:1px solid #2c3035;' +
      'box-shadow:0 8px 30px rgba(0,0,0,.35);font:14px/1.6 system-ui,-apple-system,sans-serif}' +
      '#panovi-consent p{margin:0 0 12px}#panovi-consent a{color:#7fd6a4}' +
      '#panovi-consent .r{display:flex;gap:10px;flex-wrap:wrap;align-items:center}' +
      '#panovi-consent button{font:inherit;padding:8px 18px;border-radius:999px;border:1px solid #7fd6a4;cursor:pointer}' +
      '#panovi-consent .y{background:#7fd6a4;color:#0b0c0d}#panovi-consent .n{background:transparent;color:#eceff1}</style>' +
      '<p></p><div class="r"><button type="button" class="y"></button><button type="button" class="n"></button><a></a></div>';
    b.querySelector("p").textContent = t[0];
    b.querySelector(".y").textContent = t[1];
    b.querySelector(".n").textContent = t[2];
    var a = b.querySelector("a");
    a.textContent = t[3];
    a.href = t[4] + "#analytics";
    b.querySelector(".y").onclick = function () { put("granted"); b.remove(); load(); };
    b.querySelector(".n").onclick = function () {
      put("denied");
      b.remove();
      if (loaded) { clearCookies(); location.reload(); }
    };
    document.body.appendChild(b);
  }

  var choice = get();
  if (choice === "granted" || (!eu && choice !== "denied")) load();
  if (eu && !choice) {
    if (document.body) banner();
    else document.addEventListener("DOMContentLoaded", banner);
  }
  window.panoviConsent = { open: banner };

  // App Store へのボタン・リンクが押されたら appstore_click を送る（どのページのどこからかも）。
  // 全ページのリンクをここ1か所で数える。GA を読み込んでいない人（同意していない人）からは送らない。
  //   page: ページのパス（/ や /en/blog/first-video/）
  //   placement: 押した場所。nav（上の帯）・cta（記事の終わりの枠）・footer・それ以外は節の id か class（top・price・end など）
  //     data-place のある所の中なら、その値（記事の題の下 top・本文のとちゅうの枠 mid・「いるもの」の箱 box・借りてOK のあと borrow など、記事の {{appstore:名前}}）
  //   post: ブログ記事の slug（記事の中の枠のときだけ。data-appstore の値）
  //   lang: ページの言語
  function where(a) {
    var dp = a.closest("[data-place]");
    if (dp) return dp.getAttribute("data-place");
    if (a.closest("header, nav")) return "nav";
    if (a.closest("aside.cta")) return "cta";
    if (a.closest("footer")) return "footer";
    var s = a.closest("section");
    if (s) return s.id || (s.className || "").split(/\s+/).filter(function (c) { return c && c !== "sec" && c !== "alt"; })[0] || "section";
    return "body";
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href*="apps.apple.com"]');
    if (!a || !loaded) return;
    var p = { page: location.pathname, placement: where(a), lang: document.documentElement.lang, transport_type: "beacon" };
    var post = a.getAttribute("data-appstore");
    if (post && post !== "nav") p.post = post;
    gtag("event", "appstore_click", p);
    // Google 広告のコンバージョン「AppStoreへ」（W348）。関数は各ページの <head> にある。
    // url を渡さないので、リンクはいつもどおり開く（callback で window.location を変えない＝2回開かない・止まらない）。
    if (typeof window.gtag_report_conversion === "function") window.gtag_report_conversion();
  });

  // YouTube・X の公式アカウントへのリンクが押されたら sns_click を送る（platform: youtube / x、placement は上と同じ決め方）。
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="https://www.youtube.com/@panoviapp"], a[href^="https://x.com/panoviapp"]');
    if (!a || !loaded) return;
    gtag("event", "sns_click", { platform: /youtube/.test(a.href) ? "youtube" : "x", page: location.pathname,
      placement: where(a), lang: document.documentElement.lang, transport_type: "beacon" });
  });

  // 記事やトップの中の YouTube の動画（figure.yt の再生ボタン）が押されたら yt_play を送る。
  //   video_id: YouTube の動画の ID　page: ページのパス　lang: ページの言語
  //   ボタンは押すと iframe に入れかわって消えるので、入れかわる前（capture）に拾う。
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest('figure.yt button[onclick*="youtube-nocookie.com/embed/"]');
    if (!b || !loaded) return;
    var m = /embed\/([\w-]+)/.exec(b.getAttribute("onclick"));
    gtag("event", "yt_play", { video_id: m ? m[1] : "", page: location.pathname, lang: document.documentElement.lang });
  }, true);

  // サイトの中のほかのページへのリンクが押されたら internal_click を送る（読んだ人が次にどこへ行ったか）。
  //   page: 今のページ　link_to: 行き先のパス
  //   placement: 上と同じ決め方（記事の終わりのカード more・本文のとちゅうのカード next-mid など）。記事の本文の文字のリンクは prose
  //   同じページの中の移動（#だけ違う）と、App Store（appstore_click で数える）は送らない
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || !loaded || a.hostname !== location.hostname) return;
    if (a.pathname === location.pathname) return;
    var pl = where(a);
    if (pl === "body" && a.closest(".prose")) pl = "prose";  // 記事の本文の中の文字のリンク
    gtag("event", "internal_click", { page: location.pathname, link_to: a.pathname, placement: pl,
      lang: document.documentElement.lang, transport_type: "beacon" });
  });

  // どこまで読んだか。GA が自分で数える 90%（scroll）に加えて、25・50・75% を scroll_depth で送る（1ページ1回ずつ）。
  //   percent_scrolled: 25・50・75　page: ページのパス　lang: ページの言語
  var depthSent = {};
  window.addEventListener("scroll", function () {
    if (!loaded) return;
    var h = document.documentElement;
    var pct = (window.scrollY + window.innerHeight) / Math.max(h.scrollHeight, 1) * 100;
    [25, 50, 75].forEach(function (m) {
      if (pct >= m && !depthSent[m]) {
        depthSent[m] = 1;
        gtag("event", "scroll_depth", { percent_scrolled: m, page: location.pathname, lang: h.lang });
      }
    });
  }, { passive: true });
})();
