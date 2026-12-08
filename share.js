/* 共有ボタン（全ページ共通）。ページには置き場所と読み込みだけを書く:
     <div class="share" data-share></div>
     <script src="/share.js?v=20261208" defer></script>
   置き場所（data-share の値。GA の share の placement になる）:
     top … 題（h1）のすぐ下。ひとかたまりの箱で、ボタンは各 SNS の色（pvs-c）。スマホでは1行で横にすべり、右端をうすく消して続きを見せる
     next … 記事の「次に読む」のすぐ前。見た目は top と同じ箱
     （空）… フッター
   - SNS の読み込み用スクリプトは使わない（速さ・プライバシーのため）
   - ★広告ブロック（AdGuard の Social・Fanboy の Social の一覧）は .share-btn・.share-list と、SNS の共有 URL への
     <a href> を隠す（「共有」の見出しだけ残る）。だから class 名に share を使わず（pvs-）、ボタンは <button> にして
     共有先の URL は押したときに開く（DOM に書かない）。それでも1つも見えないときは、箱ごと隠す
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
    ".pvs{flex-basis:100%;margin:0 auto;padding:22px 0 26px;display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;line-height:1.4}" +
    ".pvs[hidden]{display:none}" +
    ".pvs-h{font-size:13px;opacity:.75;margin-right:2px}" +
    ".pvs-l{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}" +
    ".pvs-b{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 15px;" +
    "border-radius:999px;border:1px solid currentColor;border-color:rgba(127,127,127,.45);background:transparent;" +
    "color:inherit;font:inherit;font-size:13.5px;font-weight:600;text-decoration:none;white-space:nowrap;cursor:pointer;" +
    "transition:border-color .2s,background .2s}" +
    ".pvs-b:hover,.pvs-b:focus-visible{border-color:currentColor;background:rgba(127,127,127,.12)}" +
    ".pvs-b svg{width:15px;height:15px;flex:none}" +
    ".pvs-b[data-done]{border-color:#00c878}" +
    // 題の下（top）: ひとかたまりの箱にして、ボタンは各 SNS の色で塗る（「App Store で入手」より小さく）
    ".pvs-c{flex-basis:auto;width:fit-content;max-width:100%;margin:20px 0 26px;padding:12px 16px;gap:10px 14px;" +
    "border:1px solid rgba(127,127,127,.3);border-radius:14px;background:rgba(127,127,127,.08)}" +
    ".pvs-c .pvs-h{font-size:14px;font-weight:700;opacity:.95;margin:0}" +
    ".pvs-c{flex-wrap:nowrap}.pvs-c .pvs-h{flex:none}.pvs-c .pvs-l{min-width:0;gap:6px}" +
    ".pvs-c .pvs-b{min-height:36px;padding:0 12px;font-size:13px;color:#fff;border:1px solid rgba(255,255,255,.22)}" +
    ".pvs-c .pvs-b:hover,.pvs-c .pvs-b:focus-visible{filter:brightness(1.15);border-color:rgba(255,255,255,.5)}" +
    ".pvs-c [data-pvs=x],.pvs-c [data-pvs=threads]{background:#000}" +
    ".pvs-c [data-pvs=line]{background:#06c755}" +
    ".pvs-c [data-pvs=facebook]{background:#1877f2}" +
    ".pvs-c [data-pvs=reddit]{background:#ff4500}" +
    ".pvs-c [data-pvs=device]{background:linear-gradient(45deg,#f58529,#dd2a7b 55%,#8134af)}" +
    ".pvs-c [data-pvs=copy]{background:#3a4a48}" +
    ".pvs-c .pvs-b[data-done]{background:#00c878;color:#042a20}" +
    // スマホ: 見出しとボタンを1行に。ボタンは横にすべる。右の端をうすく消して「続きがある」と見せる（端まで行ったら消さない）
    "@media(max-width:600px){.pvs-c{width:auto;flex-wrap:nowrap;padding:10px 0 10px 14px;gap:10px}" +
    ".pvs-c .pvs-h{flex:none;white-space:nowrap}" +
    ".pvs-c .pvs-l{min-width:0}" +
    ".pvs-c .pvs-l{flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;" +
    "padding-right:44px;-webkit-mask-image:linear-gradient(90deg,#000 78%,transparent);mask-image:linear-gradient(90deg,#000 78%,transparent)}" +
    ".pvs-c .pvs-l::-webkit-scrollbar{display:none}" +
    ".pvs-c .pvs-l.at-end{-webkit-mask-image:none;mask-image:none}}" +
    "@media(max-width:420px){.pvs-b{padding:0 13px;font-size:13px}}";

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
    box.classList.add("pvs");
    if (compact) box.classList.add("pvs-c");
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
    var h = '<span class="pvs-h">' + esc(t.head) + '</span><ul class="pvs-l">';
    var go = {};
    links.forEach(function (k) {
      go[k[0]] = k[2];
      h += '<li><button class="pvs-b" type="button" data-pvs="' + k[0] + '">' + k[1] + "</button></li>";
    });
    if (navigator.share) h += '<li><button class="pvs-b" type="button" data-pvs="device">' + MORE + esc(t.more) + "</button></li>";
    h += '<li><button class="pvs-b" type="button" data-pvs="copy">' + LINK + '<span>' + esc(t.copy) + "</span></button></li></ul>";
    box.innerHTML = h;
    if (compact) {
      // 横にすべる列の右端まで来たら、うすく消すのをやめる
      var list = box.querySelector(".pvs-l");
      var atEnd = function () { list.classList.toggle("at-end", list.scrollLeft + list.clientWidth >= list.scrollWidth - 4); };
      list.addEventListener("scroll", atEnd, { passive: true });
      window.addEventListener("resize", atEnd);
      atEnd();
    }
    // 広告ブロックなどでボタンが1つも見えないときは、見出しだけ残さず、箱ごと隠す
    setTimeout(function () {
      var bs = box.querySelectorAll(".pvs-b"), seen = false;
      for (var i = 0; i < bs.length; i++) if (bs[i].offsetWidth > 0 && bs[i].offsetHeight > 0) seen = true;
      if (!seen) box.hidden = true;
    }, 1500);
    if (!box.getAttribute("aria-label")) box.setAttribute("aria-label", t.head);
    box.setAttribute("role", "group");

    box.addEventListener("click", function (e) {
      var b = e.target.closest("[data-pvs]");
      if (!b) return;
      var to = b.getAttribute("data-pvs");
      if (to === "device") {
        navigator.share({ title: title, url: url }).then(function () { track("device", place); }, function () {});
      } else if (to === "copy") {
        copy(url).then(function () {
          var s = b.querySelector("span");
          s.textContent = t.copied; b.setAttribute("data-done", "");
          setTimeout(function () { s.textContent = t.copy; b.removeAttribute("data-done"); }, 2000);
          track("copy", place);
        }, function () { window.prompt(t.copy, url); });
      } else if (go[to]) {
        // "noopener" を付けると window.open は null を返すので、開いたあとで opener を切る
        var w = window.open(go[to], "_blank");
        if (w) { try { w.opener = null; } catch (err) {} } else location.href = go[to];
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
