/* サイト内検索（静的なサイトのまま動く）。
   - 検索の箱（form[data-search]）を送ると、<その言語の検索ページ>#q=<言葉> へ行く。
     言葉は URL の ? に入れない（# の後ろは GA のページの URL に入らないので、検索した言葉がページの記録に残らない）。
   - 検索ページ（window.PANOVI_SEARCH があるページ）では、/search/index.json など（tools/blog/build.py が作る）を読んで、
     ブラウザの中だけで探す。言葉をサーバーに送ることはない。
   - GA4 へ送るもの（GA を読み込んでいる人＝同意した人だけ。consent.js の gtag を使う）：
       search            search_term（検索した言葉）・results_count（見つかった数）・lang
       search_no_results search_term・lang（0件のときだけ）
     メールアドレスや電話番号らしい言葉は、search_term を "(removed)" にして送る（個人の情報を送らないため）。
     同じページで同じ言葉を2回続けて送らない。 */
(function () {
  "use strict";

  // ── どのページでも：検索の箱を送ったら、検索ページの #q= へ ──
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f.matches || !f.matches("form[data-search]")) return;
    e.preventDefault();
    var q = (f.querySelector("input").value || "").trim();
    var to = f.getAttribute("action") + (q ? "#q=" + encodeURIComponent(q) : "");
    if (window.PANOVI_SEARCH && f.getAttribute("action") === location.pathname) {
      if (location.hash !== (q ? "#q=" + encodeURIComponent(q) : "")) history.pushState(null, "", to);
      run(q, true);
    } else {
      location.href = to;
    }
  });

  var C = window.PANOVI_SEARCH;
  if (!C) return;

  var input = document.querySelector("form[data-search] input");
  var status = document.querySelector(".s-status");
  var list = document.querySelector(".s-results");
  var data = null, loading = null, lastSent = null;

  // 大文字小文字・全角半角をそろえ、カタカナはひらがなにする（「パノラマ」でも「ぱのらま」でも見つかる）
  function norm(s) {
    s = (s || "").normalize("NFKC").toLowerCase();
    return s.replace(/[ァ-ヶ]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0x60); });
  }
  function terms(q) { return norm(q).split(/\s+/).filter(Boolean); }

  function load() {
    if (data) return Promise.resolve(data);
    if (!loading) {
      // C.data があればそれを使う（公開前の確認ページは index.json を読めないので、tools/preview/make.py が中に入れる）
      loading = (C.data ? Promise.resolve(C.data) : fetch(C.index).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      })).then(function (items) {
        items.forEach(function (it) { it.nt = norm(it.t); it.nd = norm(it.d); it.nb = norm(it.b); });
        data = items;
        return data;
      });
    }
    return loading;
  }

  function score(it, ts) {
    var s = 0;
    for (var i = 0; i < ts.length; i++) {
      var w = ts[i], hit = 0;
      if (it.nt.indexOf(w) >= 0) hit += 10;
      if (it.nd.indexOf(w) >= 0) hit += 4;
      var n = it.nb.split(w).length - 1;
      if (n) hit += 1 + Math.min(n, 5) * 0.3;
      if (!hit) return 0;  // 言葉は全部ふくむものだけ
      s += hit;
    }
    if (it.k === "page") s *= 0.6;
    return s;
  }

  // 結果に出す文：本文の中で最初に言葉が出る所のまわり（無ければ説明）
  function snippet(it, ts) {
    var src = it.b || it.d, nsrc = it.b ? it.nb : it.nd;
    if (it.nd && ts.some(function (w) { return it.nd.indexOf(w) >= 0; })) return it.d.slice(0, 160);
    var at = -1;
    ts.forEach(function (w) { var i = nsrc.indexOf(w); if (i >= 0 && (at < 0 || i < at)) at = i; });
    if (at < 0 || nsrc.length !== src.length) return (it.d || src).slice(0, 160);
    var a = Math.max(0, at - 50);
    return (a ? "…" : "") + src.slice(a, a + 160) + (a + 160 < src.length ? "…" : "");
  }

  // 言葉に合う所を <mark> に（文字は textContent で入れるので、HTML としては読まない）
  function fill(el, text, ts) {
    var nt = norm(text);
    if (nt.length !== text.length) { el.textContent = text; return; }
    var marks = [];
    ts.forEach(function (w) {
      var i = 0;
      while ((i = nt.indexOf(w, i)) >= 0) { marks.push([i, i + w.length]); i += w.length; }
    });
    marks.sort(function (x, y) { return x[0] - y[0]; });
    var pos = 0;
    marks.forEach(function (m) {
      if (m[0] < pos) return;
      el.appendChild(document.createTextNode(text.slice(pos, m[0])));
      var k = document.createElement("mark");
      k.textContent = text.slice(m[0], m[1]);
      el.appendChild(k);
      pos = m[1];
    });
    el.appendChild(document.createTextNode(text.slice(pos)));
  }

  function say(tpl, q, n) { return tpl.replace("{q}", q).replace("{n}", n); }

  // GA4 へ。メール・電話番号らしいものは送らない。長い言葉は100文字まで
  function safeTerm(q) {
    q = q.replace(/\s+/g, " ").trim().slice(0, 100);
    if (/[^\s@]+@[^\s@]+/.test(q) || /\d[\d\s\-()]{8,}\d/.test(q)) return "(removed)";
    return q;
  }
  function track(q, n) {
    if (typeof window.gtag !== "function") return;
    var t = safeTerm(q);
    if (!t || t === lastSent) return;
    lastSent = t;
    gtag("event", "search", { search_term: t, results_count: n, lang: C.lang });
    if (n === 0) gtag("event", "search_no_results", { search_term: t, lang: C.lang });
  }

  function run(q, send) {
    if (input && input.value !== q) input.value = q;
    list.textContent = "";
    if (!q) { status.textContent = C.w.empty; return; }
    status.textContent = C.w.loading;
    load().then(function (items) {
      var ts = terms(q);
      var hits = items.map(function (it) { return { it: it, s: score(it, ts) }; })
        .filter(function (h) { return h.s > 0; })
        .sort(function (a, b) { return b.s - a.s; });
      var total = hits.length;
      status.textContent = total ? say(C.w.count, q, total) : say(C.w.none, q, 0);
      hits.slice(0, 30).forEach(function (h) {
        var li = document.createElement("li");
        var k = document.createElement("span");
        k.className = "k";
        k.textContent = C.w.kinds[h.it.k] || "";
        var a = document.createElement("a");
        a.href = h.it.u;
        fill(a, h.it.t, ts);
        var p = document.createElement("p");
        fill(p, snippet(h.it, ts), ts);
        li.appendChild(k);
        li.appendChild(document.createElement("br"));
        li.appendChild(a);
        li.appendChild(p);
        list.appendChild(li);
      });
      if (send) track(q, total);
    }).catch(function () { status.textContent = C.w.error; });
  }

  function fromHash() {
    var m = location.hash.match(/^#q=(.*)$/);
    var q = "";
    if (m) { try { q = decodeURIComponent(m[1]); } catch (e) { q = m[1]; } }
    return q.trim();
  }
  window.addEventListener("hashchange", function () { run(fromHash(), false); });  // 戻る・進むは数えない
  window.addEventListener("popstate", function () { run(fromHash(), false); });
  run(fromHash(), true);
  if (!fromHash() && input) input.focus();
})();
