// Search for the bonsai-mac docs: plain JS over window.SEARCH_INDEX (search-index.js).
(function () {
  var input = document.getElementById("search"), box = document.getElementById("search-results");
  var index = window.SEARCH_INDEX || [], active = -1, links = [];
  if (!input || !box) return;
  function esc(s) { return s.replace(/[&<>"]/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function mark(s, terms) {
    var out = esc(s);
    terms.forEach(function (t) {
      if (!t) return;
      var re = new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig");
      out = out.replace(re, "<mark>$1</mark>");
    });
    return out;
  }
  function snippet(text, terms) {
    var low = text.toLowerCase(), at = -1;
    for (var i = 0; i < terms.length && at < 0; i++) at = low.indexOf(terms[i]);
    if (at < 0) return text.slice(0, 140);
    var start = Math.max(0, at - 60);
    return (start ? "…" : "") + text.slice(start, start + 160) + (start + 160 < text.length ? "…" : "");
  }
  function score(e, terms, q) {
    var title = e[0].toLowerCase(), text = e[3].toLowerCase(), s = 0;
    for (var i = 0; i < terms.length; i++) {
      var t = terms[i];
      if (title.indexOf(t) >= 0) s += (title.split(/[.\s_()]+/).indexOf(t) >= 0 ? 12 : 8);
      else if (text.indexOf(t) >= 0) s += 1 + Math.min(3, text.split(t).length - 1) * 0.5;
      else return 0;
    }
    if (title === q || title.endsWith("." + q)) s += 30;
    if (e[4] === 0 && s) s += 2;              // learning pages a little ahead of API entries
    return s;
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    if (q.length < 2) { box.hidden = true; return; }
    var terms = q.split(/\s+/).filter(Boolean), hits = [];
    index.forEach(function (e) { var s = score(e, terms, q); if (s) hits.push([s, e]); });
    hits.sort(function (a, b) { return b[0] - a[0] || a[1][0].length - b[1][0].length; });
    hits = hits.slice(0, 25);
    box.innerHTML = hits.length ? hits.map(function (h) {
      var e = h[1];
      return '<a href="' + esc(e[2]) + '"><span class="r-title">' + mark(e[0], terms) +
        '</span><span class="r-page">' + esc(e[1]) + '</span><div class="r-text">' +
        mark(snippet(e[3], terms), terms) + "</div></a>";
    }).join("") : '<div class="r-none">No results for “' + esc(q) + '”</div>';
    box.hidden = false;
    links = box.querySelectorAll("a"); active = -1;
  }
  function move(d) {
    if (!links.length) return;
    if (active >= 0) links[active].classList.remove("active");
    active = (active + d + links.length) % links.length;
    links[active].classList.add("active");
    links[active].scrollIntoView({block: "nearest"});
  }
  input.addEventListener("input", render);
  input.addEventListener("focus", render);
  input.addEventListener("keydown", function (ev) {
    if (ev.key === "ArrowDown") { move(1); ev.preventDefault(); }
    else if (ev.key === "ArrowUp") { move(-1); ev.preventDefault(); }
    else if (ev.key === "Enter" && links.length) { window.location.href = links[Math.max(active, 0)].href; }
    else if (ev.key === "Escape") { input.value = ""; box.hidden = true; input.blur(); }
  });
  document.addEventListener("keydown", function (ev) {
    var tag = (document.activeElement || {}).tagName;
    if (ev.key === "/" && tag !== "INPUT" && tag !== "TEXTAREA") { input.focus(); ev.preventDefault(); }
  });
  document.addEventListener("click", function (ev) {
    if (!box.contains(ev.target) && ev.target !== input) box.hidden = true;
  });
})();
