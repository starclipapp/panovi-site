/* 共有ボタン（全ページ共通）。ページには置き場所と読み込みだけを書く:
     <div class="share" data-share></div>
     <script src="/share.js?v=20261205" defer></script>
   置き場所（data-share の値。GA の share の placement になる）:
     top … 題（h1）のすぐ下。ひとかたまりの箱で、ボタンは各 SNS の色（share-compact）。スマホでは1行で横にすべり、右端をうすく消して続きを見せる
     next … 記事の「次に読む」のすぐ前。見た目は top と同じ箱
     （空）… フッター
   - SNS の読み込み用スクリプトは使わない。ボタンはただのリンク（速さ・プライバシーのため）
   - 共有する URL は <link rel="canonical">（無ければ今の URL から ?・# を外したもの）、題は <title>
   - 言葉は <html lang> で切りかえる（ja・en・pt・es）
   - Instagram はウェブから直接共有できないので、端末の共有シート（navigator.share）を出すボタンにする（使える端末だけ）
   - 押されたら GA に share の出来事を送る（GA の設定は変えない。consent.js が読み込んだときだけ届く）
   見た目もここで一緒に入れる（CSS を別のファイルにしない）。色はまわりの文字色に合わせる。 */
(function () {
  var L = {
    ja: { head: "共有", copy: "リンクをコピー", copied: "コピーしました", more: "Instagram など" },
    en: { head: "Share", copy: "Copy link", copied: "Copied", more: "Instagram & more" },
    pt: { head: "Compartilhar", copy: "Copiar link", copied: "Link copiado", more: "Instagram e mais" },
    es: { head: "Compartir", copy: "Copiar enlace", copied: "Enlace copiado", more: "Instagram y más" }
  };
  var CSS =
    ".share{flex-basis:100%;margin:0 auto;padding:22px 0 26px;display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;line-height:1.4}" +
    ".share[hidden]{display:none}" +
    ".share-head{font-size:13px;opacity:.75;margin-right:2px}" +
    ".share-list{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}" +
    ".share-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 15px;" +
    "border-radius:999px;border:1px solid currentColor;border-color:rgba(127,127,127,.45);background:transparent;" +
    "color:inherit;font:inherit;font-size:13.5px;font-weight:600;text-decoration:none;white-space:nowrap;cursor:pointer;" +
    "transition:border-color .2s,background .2s}" +
    ".share-btn:hover,.share-btn:focus-visible{border-color:currentColor;background:rgba(127,127,127,.12)}" +
    ".share-btn svg{width:15px;height:15px;flex:none}" +
    ".share-btn[data-done]{border-color:#00c878}" +
    // 題の下（top）: ひとかたまりの箱にして、ボタンは各 SNS の色で塗る（「App Store で入手」より小さく）
    ".share-compact{flex-basis:auto;width:fit-content;max-width:100%;margin:20px 0 26px;padding:12px 16px;gap:10px 14px;" +
    "border:1px solid rgba(127,127,127,.3);border-radius:14px;background:rgba(127,127,127,.08)}" +
    ".share-compact .share-head{font-size:14px;font-weight:700;opacity:.95;margin:0}" +
    ".share-compact{flex-wrap:nowrap}.share-compact .share-head{flex:none}.share-compact .share-list{min-width:0;gap:6px}" +
    ".share-compact .share-btn{min-height:36px;padding:0 12px;font-size:13px;color:#fff;border:1px solid rgba(255,255,255,.22)}" +
    ".share-compact .share-btn:hover,.share-compact .share-btn:focus-visible{filter:brightness(1.15);border-color:rgba(255,255,255,.5)}" +
    ".share-compact [data-share-to=x],.share-compact [data-share-to=threads]{background:#000}" +
    ".share-compact [data-share-to=line]{background:#06c755}" +
    ".share-compact [data-share-to=facebook]{background:#1877f2}" +
    ".share-compact [data-share-to=reddit]{background:#ff4500}" +
    ".share-compact [data-share-to=device]{background:linear-gradient(45deg,#f58529,#dd2a7b 55%,#8134af)}" +
    ".share-compact [data-share-to=copy]{background:#3a4a48}" +
    ".share-compact .share-btn[data-done]{background:#00c878;color:#042a20}" +
    // スマホ: 見出しとボタンを1行に。ボタンは横にすべる。右の端をうすく消して「続きがある」と見せる（端まで行ったら消さない）
    "@media(max-width:600px){.share-compact{width:auto;flex-wrap:nowrap;padding:10px 0 10px 14px;gap:10px}" +
    ".share-compact .share-head{flex:none;white-space:nowrap}" +
    ".share-compact .share-list{min-width:0}" +
    ".share-compact .share-list{flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;" +
    "padding-right:44px;-webkit-mask-image:linear-gradient(90deg,#000 78%,transparent);mask-image:linear-gradient(90deg,#000 78%,transparent)}" +
    ".share-compact .share-list::-webkit-scrollbar{display:none}" +
    ".share-compact .share-list.at-end{-webkit-mask-image:none;mask-image:none}}" +
    "@media(max-width:420px){.share-btn{padding:0 13px;font-size:13px}}";

  // 線だけの小さな印（ブランドのロゴは使わない）
  var LINK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/></svg>';
  var MORE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>';

  function lang() {
    var l = (document.documentElement.getAttribute("lang") || "ja").slice(0, 2).toLowerCase();
    return L[l] ? l : "en";
  }
  function pageUrl() {
    var c = document.querySelector('link[rel="canonical"]');
    if (c && /^https?:\/\//.test(c.href)) return c.href;
    return location.origin + location.pathname;
  }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
  }
  // placement: top（題の下）・next（「次に読む」の前）・footer
  function track(method, placement) {
    if (typeof window.gtag === "function") {
      window.gtag("event", "share", { method: method, content_type: "page", item_id: location.pathname,
        placement: placement || "footer" });
    }
  }
  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (ok, ng) {
      var t = document.createElement("textarea");
      t.value = text; t.setAttribute("readonly", ""); t.style.position = "fixed"; t.style.opacity = "0";
      document.body.appendChild(t); t.select();
      try { document.execCommand("copy") ? ok() : ng(); } catch (e) { ng(e); }
      document.body.removeChild(t);
    });
  }

  function render(box) {
    var t = L[lang()], url = pageUrl(), title = document.title, u = encodeURIComponent(url), ti = encodeURIComponent(title);
    var place = box.getAttribute("data-share") || "footer";
    var compact = place === "top" || place === "next";
    if (compact) box.classList.add("share-compact");
    var by = {
      x: ["x", "X", "https://x.com/intent/tweet?text=" + ti + "&url=" + u],
      line: ["line", "LINE", "https://social-plugins.line.me/lineit/share?url=" + u],
      facebook: ["facebook", "Facebook", "https://www.facebook.com/sharer/sharer.php?u=" + u],
      threads: ["threads", "Threads", "https://www.threads.net/intent/post?text=" + encodeURIComponent(title + " " + url)],
      reddit: ["reddit", "Reddit", "https://www.reddit.com/submit?url=" + u + "&title=" + ti]
    };
    // 並び: 日本語は LINE を前に、ほかの言語は Reddit を前に（よく使われる順）
    var order = lang() === "ja" ? ["x", "line", "facebook", "threads", "reddit"] : ["x", "reddit", "facebook", "threads", "line"];
    var links = order.map(function (k) { return by[k]; });
    var h = '<span class="share-head">' + esc(t.head) + '</span><ul class="share-list">';
    links.forEach(function (k) {
      h += '<li><a class="share-btn" data-share-to="' + k[0] + '" href="' + esc(k[2]) +
        '" target="_blank" rel="noopener noreferrer">' + k[1] + "</a></li>";
    });
    if (navigator.share) h += '<li><button class="share-btn" type="button" data-share-to="device">' + MORE + esc(t.more) + "</button></li>";
    h += '<li><button class="share-btn" type="button" data-share-to="copy">' + LINK + '<span>' + esc(t.copy) + "</span></button></li></ul>";
    box.innerHTML = h;
    if (compact) {
      // 横にすべる列の右端まで来たら、うすく消すのをやめる
      var list = box.querySelector(".share-list");
      var atEnd = function () { list.classList.toggle("at-end", list.scrollLeft + list.clientWidth >= list.scrollWidth - 4); };
      list.addEventListener("scroll", atEnd, { passive: true });
      window.addEventListener("resize", atEnd);
      atEnd();
    }
    if (!box.getAttribute("aria-label")) box.setAttribute("aria-label", t.head);
    box.setAttribute("role", "group");

    box.addEventListener("click", function (e) {
      var b = e.target.closest("[data-share-to]");
      if (!b) return;
      var to = b.getAttribute("data-share-to");
      if (to === "device") {
        navigator.share({ title: title, url: url }).then(function () { track("device", place); }, function () {});
      } else if (to === "copy") {
        copy(url).then(function () {
          var s = b.querySelector("span");
          s.textContent = t.copied; b.setAttribute("data-done", "");
          setTimeout(function () { s.textContent = t.copy; b.removeAttribute("data-done"); }, 2000);
          track("copy", place);
        }, function () { window.prompt(t.copy, url); });
      } else {
        track(to, place);
      }
    });
  }

  function init() {
    var boxes = document.querySelectorAll("[data-share]");
    if (!boxes.length) return;
    if (!document.getElementById("share-css")) {
      var st = document.createElement("style");
      st.id = "share-css"; st.textContent = CSS;
      document.head.appendChild(st);
    }
    for (var i = 0; i < boxes.length; i++) render(boxes[i]);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
