/* Site shell, data loading, and D3 visualisations. Requires d3 v7 and topojson-client (loaded by each page that draws charts). */
(function () {
  "use strict";
  const BASE = document.body.dataset.base || "", PAGE = document.body.dataset.page || "index";
  const C = window.CHAPTERS, F = window.F, W = window.W, med = window.med;
  const $ = (s, r = document) => r.querySelector(s);
  const TH = window.Theme.cur(), NOFILL = TH.nofill, TYP = window.TYP, fmtv = window.fmtv, tipHtml = window.tipHtml;  /* defined in chapters.js so they can be unit-tested */
  const LABELS = ["Migration", "Business", "Jobs", "Housing", "Prosperity", "Future"];
  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) { if (k === "html") e.innerHTML = v; else if (k === "class") e.className = v; else e.setAttribute(k, v); }
    for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
    return e;
  }
  /* ---------- interactive views (nominal default; shareable through the URL hash) ---------- */
  const VIEW = Object.assign({}, window.VIEW_DEFAULT), subs = [];
  (function () { const p = new URLSearchParams(location.hash.slice(1)); if (p.get("basis") === "real") VIEW.basis = "real"; if (p.get("weight") === "resident") VIEW.weight = "resident"; if (p.get("sig") === "1") VIEW.sig = true; })();
  const onView = f => subs.push(f);
  function setView(patch) {
    Object.assign(VIEW, patch); if (VIEW.basis !== "real") VIEW.sig = false;
    const p = new URLSearchParams(location.hash.slice(1)); ["basis", "weight", "sig"].forEach(k => p.delete(k));   /* keep map keys such as county= */
    if (VIEW.basis === "real") p.set("basis", "real"); if (VIEW.weight === "resident") p.set("weight", "resident"); if (VIEW.sig) p.set("sig", "1");
    try { history.replaceState(null, "", location.pathname + location.search + (p.toString() ? "#" + p : "")); } catch (e) { /* non-critical */ }
    subs.forEach(f => f());
  }
  function viewBar(ctx) {
    const inf = ctx.S.inflation || {}, realOk = !!inf.real_columns, v = inf.validation || {};
    const radio = (name, val, text, checked, disabled) => { const i = h("input", { type: "radio", name, value: val }); i.checked = checked; i.disabled = !!disabled; i.addEventListener("change", () => setView({ [name]: val })); return h("label", {}, i, " " + text); };
    const sig = h("input", { type: "checkbox" }); sig.addEventListener("change", () => setView({ sig: sig.checked }));
    const note = h("p", { class: "src" });
    const sync = () => { sig.checked = VIEW.sig; sig.disabled = !(realOk && VIEW.basis === "real");
      note.textContent = VIEW.basis === "real"
        ? `Real = dollar changes between the two ACS (or QCEW) periods adjusted with annual-average CPI-U${realOk && v.our_real_change_pct != null ? `. National check: this method gives ${F.pct(v.our_real_change_pct)} real change in median household income versus Census's published ${F.pct(v.census_published_pct)} (${v.passed ? "within" : "OUTSIDE"} the pre-set ${v.tolerance_pp}-point tolerance). Census uses the R-CPI-U-RS, which is not used here, so real values are close approximations` : " (not available in this build)"}.`
        : "Nominal = values as published; the two ACS periods are each in the dollars of their own final year (2019, 2024), so dollar changes include general price growth.";
      document.querySelectorAll('input[name="basis"]').forEach(x => x.checked = x.value === VIEW.basis); document.querySelectorAll('input[name="weight"]').forEach(x => x.checked = x.value === VIEW.weight); };
    onView(sync); sync();
    return h("div", { class: "viz", id: "views" }, h("h3", {}, "View options"), h("div", { class: "ctl" },
      h("b", {}, "Dollars:"), radio("basis", "nominal", "Nominal (default)", VIEW.basis === "nominal"), radio("basis", "real", "Real (CPI-U adjusted)", VIEW.basis === "real", !realOk),
      h("b", {}, "Summaries:"), radio("weight", "county", "Typical county", VIEW.weight === "county"), radio("weight", "resident", "Typical resident (population-weighted)", VIEW.weight === "resident"),
      h("label", {}, sig, " Show only statistically significant changes (real dollars, 90% margins)")), note);
  }
  const fill = (s, S) => { const w = S ? W(S) : {}; return s.replace(/\{(pop|acs|qcew)\}/g, (_, k) => w[k] || "n/a"); };

  /* ---------- shell ---------- */
  /* Phone navigation: the same 14 links, collapsed behind a Menu button below 760 px (without JavaScript the full list simply shows). */
  function navToggle(nav, links) {
    const cur = links.find(([href]) => href.replace(/^chapters\//, "").replace(".html", "") === PAGE);
    const btn = h("button", { type: "button", class: "navtoggle", "aria-expanded": "false", "aria-controls": "site-nav" }, "Menu" + (cur ? " \u00b7 " + cur[1] : ""));
    nav.classList.add("collapsible");
    const set = open => { nav.classList.toggle("open", open); btn.setAttribute("aria-expanded", String(open)); };
    btn.addEventListener("click", () => set(!nav.classList.contains("open")));
    document.addEventListener("keydown", e => { if (e.key === "Escape" && nav.classList.contains("open")) { set(false); btn.focus(); } });
    return btn;
  }
  function shell(ctx) {
    const links = [["index.html", "Overview"], ...C.map((c, i) => ["chapters/" + c.slug + ".html", LABELS[i]]),
      ["history.html", "History"], ["map-explorer.html", "Map Explorer"], ["explorer.html", "Regions & Counties"], ["methodology.html", "Methodology"], ["sources.html", "Sources"], ["limitations.html", "Limitations"], ["conclusion.html", "Conclusion"]];
    const isCur = href => href.replace(/^chapters\//, "").replace(".html", "") === PAGE;
    const link = ([href, t], cls) => { const a = h("a", { href: BASE + href, class: cls || "" }, t); if (isCur(href)) a.setAttribute("aria-current", "page"); return a; };
    const by = href => links.find(l => l[0] === href);
    const group = (label, items) => { const d = h("details", { class: "navgroup" }, h("summary", {}, label), h("div", { class: "menu" }, items.map(l => link(l)))); if (items.some(l => isCur(l[0]))) d.classList.add("has-current"); return d; };
    
    const pick = hrefs => hrefs.map(x => by(x));
    const chapGroup = group("Chapters", pick(["index.html", ...C.map(c => "chapters/" + c.slug + ".html"), "conclusion.html"]));
    const methGroup = group("Method & sources", pick(["methodology.html", "sources.html", "limitations.html"]));
    const nav = h("nav", { "aria-label": "Primary", id: "site-nav" }, chapGroup, link(by("history.html")), link(by("explorer.html")), methGroup, link([by("map-explorer.html")[0], "Explore the map"], "navcta"));
    /* dropdown groups: one open at a time on desktop; always open (as plain lists) inside the phone menu */
    const groups = [...nav.querySelectorAll("details.navgroup")], phone = () => window.matchMedia("(max-width: 860px)").matches;
    const sync = () => groups.forEach(g => { if (phone()) g.open = true; else if (g.dataset.p === "1") g.open = false; g.dataset.p = phone() ? "1" : "0"; });
    groups.forEach(g => g.addEventListener("toggle", () => { if (g.open && !phone()) groups.forEach(o => { if (o !== g) o.open = false; }); }));
    document.addEventListener("click", e => { if (!phone() && !nav.contains(e.target)) groups.forEach(g => { g.open = false; }); });
    document.addEventListener("keydown", e => { if (e.key === "Escape" && !phone()) groups.forEach(g => { if (g.open) { g.open = false; g.querySelector("summary").focus(); } }); });
    window.matchMedia("(max-width: 860px)").addEventListener("change", sync); sync();
    if (!document.querySelector("a.skip")) document.body.prepend(h("a", { class: "skip", href: "#main" }, "Skip to main content"));
    const hd = $("#site-header"); if (hd) hd.replaceWith(h("header", { class: "site" }, h("div", { class: "in" }, h("a", { class: "brand", href: BASE + "index.html" }, "American Economic Geography"), navToggle(nav, links), nav)));
    const ft = $("#site-footer"); if (ft) ft.replaceWith(h("footer", { class: "site" },
      ctx ? `County data retrieved ${ctx.meta.retrieved_utc} (UTC) from U.S. Census Bureau and BLS public sources. ` : "Data have not been generated in this build. ",
      "Descriptive research; correlations are not causal. ", h("a", { href: "https://github.com/ibnulislam-data/american-economic-geography" }, "Source code and pipeline")));
    document.body.append(h("div", { class: "tip", id: "tip" }));
  }
  /* County rows (about 5 MB, 0.9 MB gzipped) are fetched only by pages that draw county data; the static text pages need just the summary and meta files. */
  const NEEDS_ROWS = !["methodology", "sources", "limitations"].includes(PAGE);
  async function loadData() {
    try {
      const rs = await Promise.all(["counties", "summary", "meta"].map(n => n === "counties" && !NEEDS_ROWS ? Promise.resolve({ ok: true, json: async () => [] }) : fetch(BASE + "data/" + n + ".json")));
      if (rs.some(r => !r.ok)) throw new Error("missing");
      const [rows, S, meta] = await Promise.all(rs.map(r => r.json()));
      let hist = null; try { const hr = await fetch(BASE + "data/history_summary.json"); if (hr.ok) hist = await hr.json(); } catch (e) { hist = null; }
      return { rows, S, meta, hist };
    } catch (e) { return null; }
  }
  let histP; const loadHistory = () => histP || (histP = fetch(BASE + "data/history.json").then(r => { if (!r.ok) throw new Error("history.json missing"); return r.json(); }));
  const noData = () => h("div", { class: "note" }, h("b", {}, "No data in this build. "), "The data files (docs/data/*.json) have not been generated yet. Run ",
    h("code", {}, "python pipeline/build_data.py"), " or the GitHub Actions workflow, then reload. If you opened this page directly from disk, serve it with ", h("code", {}, "python -m http.server --directory docs"), " so the browser can fetch the data.");
  const has = (rows, k) => rows.some(r => r[k] != null);

  /* ---------- tooltip ---------- */
  function tip(ev, html) { const t = $("#tip"); t.innerHTML = html; t.style.display = "block"; t.style.left = Math.min(ev.clientX + 12, window.innerWidth - 270) + "px"; t.style.top = (ev.clientY + 12) + "px"; }
  const tipHide = () => { $("#tip").style.display = "none"; };

  /* ---------- map ---------- */
  function scaleFor(spec, vals) {
    const s = vals.filter(v => v != null && isFinite(v)).sort((a, b) => a - b), q = p => d3.quantile(s, p);
    if (spec.mode === "div") { const m = Math.max(Math.abs(q(.05)), Math.abs(q(.95))) || 1; return { color: window.Theme.diverging(d3, -m, m), domain: [-m, m] }; }
    return { color: window.Theme.sequential(d3, q(.05), q(.95)), domain: [q(.05), q(.95)] };
  }
  const NS = TH.ns;   /* change measured but not statistically significant at 90% */
  const mapHash = { get: k => window.MapCore.hashGet(location.hash, k), set: (k, v) => { try { history.replaceState(null, "", location.pathname + location.search + window.MapCore.hashSet(location.hash, k, v)); } catch (e) { /* non-critical */ } } };
  /* County card extras: where this county sits among the counties on THIS map, the median county, and a link to the full profile. Ranks use only counties that have a value on this map (Connecticut and boundary-changed counties have none, so they are not ranked). */
  function cardExtra(rows, spec, r) {
    if (!r || spec.mode === "cat") return h("div", {}); const v = r[spec.key], CC = window.ContextCore, f = x => fmtv(spec.fmt, x);
    const link = h("a", { href: BASE + "map-explorer.html#county=" + r.fips }, "Open this county in the Map Explorer (history, comparison, background)");
    if (v == null || !isFinite(v)) return h("div", { class: "card-extra" }, h("p", { class: "src" }, "No published value for this county on this map, so it is not ranked."), h("p", { class: "src" }, link));
    const vals = rows.map(x => x[spec.key]).filter(x => x != null && isFinite(x)), rk = CC.rank(vals, v), sorted = vals.slice().sort((a, b) => a - b), med = d3.quantile(sorted, .5);
    const rel = v > med ? "higher than" : v < med ? "lower than" : "equal to";
    return h("div", { class: "card-extra" }, h("ul", { class: "tight" }, rk ? h("li", {}, `Rank: ${CC.ord(rk.rank)} highest of ${rk.n.toLocaleString("en-US")} counties with a value on this map (1st = highest).`) : null,
      h("li", {}, `The median county on this map has ${f(med)}; this county is ${rel} it. This compares values only and does not explain the difference.`)), h("p", { class: "src" }, link));
  }
  function mapViz(rows, specs, S, opts) {
    opts = opts || {};
    const avail = specs.filter(s => has(rows, s.key) || (s.real && has(rows, s.real)));
    if (!avail.length) return h("div", { class: "note" }, "The data needed for this map were not available in the latest pipeline run (see Methodology, data status).");
    const note = h("div", {}), stage = h("div", { class: "map-wrap" }), keyBox = h("div", { class: "map-key" }), host = h("div", {}, note, stage, keyBox), sel = h("select", { "aria-label": "Map variable" });
    const fillOpts = () => { const cur = sel.value || "0"; sel.replaceChildren(...avail.map((s, i) => h("option", { value: i }, fill(window.resolveSpec(s, VIEW).label, S)))); sel.value = cur; }; fillOpts();
    const box = h("div", { class: "viz" }, h("h3", {}, "County map"), h("div", { class: "ctl" }, h("label", {}, "Show: "), sel), host,
      h("p", { class: "src" }, "Grey = no matching data (including counties whose boundaries or codes changed between sources, e.g. Connecticut; boundaries are the Census Bureau's 2017 cartographic files, see data/geo/ATTRIBUTION.md). Colour scales are clipped at the 5th and 95th percentiles. Hover or tap a county for its value" + (opts.onSelect ? "; selecting one also opens its full profile." : ".") + " Cream = change not statistically significant at 90% (real dollars)."));
    let ctrl = null, starting = null, curSpec = null;
    async function draw() {
      const spec = window.resolveSpec(avail[+sel.value], VIEW);
      if (!has(rows, spec.key)) { stage.hidden = true; note.replaceChildren(h("div", { class: "note" }, "This measure is not available in the current view (the data it needs were not produced in the latest run).")); return; }
      note.replaceChildren(); stage.hidden = false; curSpec = spec;
      if (!ctrl) {
        if (!starting) { stage.textContent = "Loading map\u2026"; starting = window.AEGMap.create(stage, { base: BASE, rows, share: !!opts.share, hash: mapHash, onSelect: opts.onSelect,
          onTip: (ev, r) => tip(ev, tipHtml(curSpec, r, { label: fill(curSpec.label, S) })), onTipHide: tipHide, cardHtml: r => tipHtml(curSpec, r, { label: fill(curSpec.label, S) }), cardNode: r => cardExtra(rows, curSpec, r) }); }
        try { ctrl = await starting; } catch (e) { stage.textContent = "County boundaries could not be loaded (data/geo/counties-10m.json)."; starting = null; return; }
        if (spec !== curSpec) return;     /* a newer choice arrived while loading */
      }
      const sc = spec.mode === "cat" ? null : scaleFor(spec, rows.map(r => r[spec.key]));
      const col = r => { const v = r && r[spec.key]; if (v == null) return NOFILL; if (spec.sigKey && r[spec.sigKey] === 0) return NS; return spec.mode === "cat" ? (TYP[v] || NOFILL) : sc.color(v); };
      ctrl.update({ colorOf: col, label: fill(spec.label, S), legend: lg => {
        /* the legend scales up on phones so its labels stay readable when the 960-unit map is shown about 370 px wide */
        const up = Math.max(1, 960 / (stage.clientWidth || 960)), s = spec.mode === "cat" ? Math.min(1.5, up) : Math.min(2.2, up), x0 = spec.mode === "cat" ? 250 - 40 * (s - 1) - 20 * (s - 1) : (960 - 360 * s) / 2;
        const g = lg.attr("transform", `translate(${x0},${650 - 36 * s}) scale(${s})`).style("font", "12px sans-serif").style("fill", "currentColor");
        if (spec.mode === "cat") Object.entries(TYP).forEach(([k, c], i) => { g.append("rect").attr("x", (i % 2) * 230 - 40).attr("y", Math.floor(i / 2) * 16 - 12).attr("width", 11).attr("height", 11).attr("fill", c); g.append("text").attr("x", (i % 2) * 230 - 24).attr("y", Math.floor(i / 2) * 16 - 2).text(k); });
        else {
          const id = "g" + Math.random().toString(36).slice(2), [lo, hi] = sc.domain, grad = g.append("defs").append("linearGradient").attr("id", id);
          for (let i = 0; i <= 10; i++) grad.append("stop").attr("offset", i * 10 + "%").attr("stop-color", sc.color(lo + (hi - lo) * i / 10));
          g.append("rect").attr("x", 0).attr("y", -12).attr("width", 360).attr("height", 10).attr("fill", `url(#${id})`);
          g.append("text").attr("x", 0).attr("y", 14).text(fmtv(spec.fmt, lo)); g.append("text").attr("x", 360).attr("y", 14).attr("text-anchor", "end").text(fmtv(spec.fmt, hi));
        } } });
      renderKey(spec, sc);
    }
    /* Plain-language key under the map (same words the Map Explorer uses). Built from the same colour domain the map is coloured with. */
    function plain(spec) {
      const e = window.ExplainCore.explainMap(spec, rows.map(r => r[spec.key]), v => fmtv(spec.fmt, v), fill(spec.label, S));
      return h("div", { class: "plain" }, h("h3", {}, "In plain English"), h("dl", {}, [["What am I looking at?", e.what], ["What is measured?", e.measures], ["Main finding", e.finding + " This describes where values are high or low; it does not show why."], ["Why it matters", e.why]].filter(x => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]).flat()));
    }
    function renderKey(spec, sc) {
      const lc = window.LegendCore;
      if (spec.mode === "cat") {
        keyBox.replaceChildren(h("p", { class: "key-what" }, h("b", {}, "What the colours mean. "), fill(spec.label, S) + "."),
          h("ul", { class: "tight" }, Object.entries(TYP).map(([k, c]) => h("li", {}, h("span", { class: "sw", style: "background:" + c, "aria-hidden": "true" }), " " + k))),
          h("p", { class: "src" }, lc.describe({ mode: "cat" }).missing), plain(spec));
        return;
      }
      const [lo, hi] = sc.domain, d = lc.describe({ mode: spec.mode === "div" ? "div" : "seq", log: false, lo, hi, fmt: v => fmtv(spec.fmt, v), scopeAll: false, lowWord: spec.lowWord, highWord: spec.highWord, sigNote: !!spec.sigKey });
      keyBox.replaceChildren(h("p", { class: "key-what" }, h("b", {}, "What the colours mean. "), "Measure and period: " + fill(spec.label, S) + "."),
        h("p", {}, d.summary), h("ul", { class: "tight" }, [d.low, d.mid, d.high].map(x => h("li", {}, x))), h("p", { class: "src" }, d.missing),
        h("details", {}, h("summary", {}, "How the colour range is set (technical note)"), h("p", { class: "src" }, d.technical)),
        plain(spec));
    }
    sel.addEventListener("change", draw); onView(() => { fillOpts(); draw(); }); draw(); return box;
  }

  /* ---------- bars, scatter, tables ---------- */
  /* Background notes (docs/data/context_notes.json): cited general background, tagged by evidence type. Never specific to one county. */
  let notesP; const loadNotes = () => notesP || (notesP = fetch(BASE + "data/context_notes.json").then(r => r.ok ? r.json() : null).catch(() => null));
  function noteEl(n) {
    return h("div", { class: "ctx-note" }, h("p", {}, h("span", { class: "ctx-tag" }, n.kind), " ", h("b", {}, n.title)), h("p", {}, n.text), n.limits ? h("p", { class: "src" }, h("b", {}, "Limits: "), n.limits) : null,
      h("p", { class: "src" }, h("b", {}, "Sources: "), n.sources.map((s, i) => [i ? "; " : "", h("a", { href: s.url, rel: "noopener" }, s.title)]).flat()));
  }
  async function notesBox(kind, key, opts) {
    const d = await loadNotes(); if (!d) return null;
    const ids = (d[kind] && d[kind][key]) || []; const list = ids.map(id => d.notes.find(n => n.id === id)).filter(Boolean); if (!list.length) return null;
    const body = [h("p", { class: "src" }, "General background from the cited sources. It is not specific to the selected place and does not explain it. Each note says what kind of evidence it is."), ...list.map(noteEl)];
    return opts && opts.open === false ? h("details", { class: "ctx-notes" }, h("summary", {}, "Background and evidence (general, not specific to this county)"), ...body) : h("div", { class: "ctx-notes" }, h("h2", {}, "Background reading"), ...body);
  }
  const plainBox = e => e ? h("div", { class: "plain" }, h("h3", {}, "In plain English"), h("dl", {}, [["What am I looking at?", e.what], ["What is measured?", e.measures], ["Main finding", e.finding], ["Why it matters", e.why]].filter(x => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]).flat())) : null;
  function barList(title, list, fmt, key) {
    const max = Math.max(...list.map(d => Math.abs(d.value))) || 1, g = h("div", { class: "bars" });
    list.forEach(d => g.append(h("span", {}, d.name), h("span", {}, h("div", { class: "bar" + (d.value < 0 ? " neg" : ""), style: `width:${Math.abs(d.value) / max * 100}%` })), h("span", { class: "n" }, fmtv(fmt, d.value))));
    return h("div", { class: "viz" }, h("h3", {}, title), g, plainBox(window.ExplainCore.explainRank(key, list, v => fmtv(fmt, v))));
  }
  function spearman(a, b) {
    const rk = v => { const ix = v.map((x, i) => [x, i]).sort((p, q) => p[0] - q[0]), r = new Array(v.length); let i = 0; while (i < ix.length) { let j = i; while (j + 1 < ix.length && ix[j + 1][0] === ix[i][0]) j++; const avg = (i + j) / 2 + 1; for (let k = i; k <= j; k++) r[ix[k][1]] = avg; i = j + 1; } return r; };
    const x = rk(a), y = rk(b), mx = d3.mean(x), my = d3.mean(y); let sxy = 0, sxx = 0, syy = 0;
    for (let i = 0; i < x.length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) ** 2; syy += (y[i] - my) ** 2; }
    return sxy / Math.sqrt(sxx * syy);
  }
  function scatter(rows, sp, S) {
    const d = rows.filter(r => r[sp.x] != null && r[sp.y] != null && isFinite(r[sp.x]) && isFinite(r[sp.y]));
    if (d.length < 20) return h("div", { class: "note" }, "Not enough data for this scatter plot in the latest pipeline run.");
    const q = (k, p) => d3.quantile(d.map(r => r[k]).sort((a, b) => a - b), p), xr = [q(sp.x, .01), q(sp.x, .99)], yr = [q(sp.y, .01), q(sp.y, .99)];
    const shown = d.filter(r => r[sp.x] >= xr[0] && r[sp.x] <= xr[1] && r[sp.y] >= yr[0] && r[sp.y] <= yr[1]);
    const m = { t: 10, r: 10, b: 48, l: 60 }, w = 960, ht = 520, x = d3.scaleLinear(xr, [m.l, w - m.r]).nice(), y = d3.scaleLinear(yr, [ht - m.b, m.t]).nice();
    const svg = d3.create("svg").attr("viewBox", `0 0 ${w} ${ht}`).attr("role", "img").attr("aria-label", `Scatter plot of ${fill(sp.yl, S)} against ${fill(sp.xl, S)} for ${d.length.toLocaleString("en-US")} counties (descriptive; correlation is not causation). Central 98% of values shown.`).style("color", "var(--muted)").style("font", "12px sans-serif");
    svg.append("g").attr("transform", `translate(0,${ht - m.b})`).call(d3.axisBottom(x).ticks(8)); svg.append("g").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(8));
    svg.append("text").attr("x", w / 2).attr("y", ht - 10).attr("text-anchor", "middle").attr("fill", "currentColor").text(fill(sp.xl, S));
    svg.append("text").attr("transform", `translate(14,${ht / 2}) rotate(-90)`).attr("text-anchor", "middle").attr("fill", "currentColor").text(fill(sp.yl, S));
    svg.append("g").selectAll("circle").data(shown).join("circle").attr("cx", r => x(r[sp.x])).attr("cy", r => y(r[sp.y])).attr("r", 2.4).attr("fill", "var(--accent)").attr("fill-opacity", .35)
      .on("mousemove", (ev, r) => tip(ev, `<b>${r.county}, ${r.state}</b><br>${sp.xl.split("(")[0].trim()}: ${r[sp.x].toFixed(2)}<br>${sp.yl.split("(")[0].trim()}: ${r[sp.y].toFixed(2)}`)).on("mouseleave", tipHide);
    const rho = spearman(d.map(r => r[sp.x]), d.map(r => r[sp.y]));
    return h("div", { class: "viz" }, h("h3", {}, "Is " + fill(sp.xl, S).replace(/\s*\(.*$/, "").toLowerCase() + " related to " + fill(sp.yl, S).replace(/\s*\(.*$/, "").toLowerCase() + "?"), h("p", { class: "src" }, "Technical title: " + fill(sp.yl, S) + " vs. " + fill(sp.xl, S)), svg.node(),
      plainBox(window.ExplainCore.explainScatter(sp.x, sp.y, fill(sp.xl, S), fill(sp.yl, S), rho, d.length, d.length - shown.length)),
      h("p", { class: "src" }, `n = ${F.int(d.length)} counties; Spearman \u03c1 = ${F.num(rho)} (descriptive association, not causation). Axes show the 1st\u201399th percentile range; ${F.int(d.length - shown.length)} outlying counties are not plotted but are included in \u03c1.`));
  }
  /* Phone layout: reference tables (datasets, definitions, source status) become stacked cards; every cell carries its column name. */
  const Stack = { run(root) { (root || document).querySelectorAll("main table").forEach(t => { if (t.classList.contains("stack") || t.closest("[data-nostack]")) return; const hs = [...t.querySelectorAll("thead th")].map(x => x.textContent.trim()); if (hs.length < 2 || hs.length > 3) return; t.classList.add("stack", "prose"); t.querySelectorAll("tbody tr").forEach(tr => [...tr.children].forEach((td, i) => td.setAttribute("data-label", hs[i] || ""))); }); } };
  function table(head, body, cls) {
    return h("div", { class: "scroll" }, h("table", { class: cls || "" }, h("thead", {}, h("tr", {}, head.map((t, i) => h("th", { class: i ? "n" : "" }, t)))), h("tbody", {}, body.map(r => h("tr", {}, r.map((c, i) => h("td", { class: i ? "n" : "" }, c)))))));
  }
  function corrMatrix(S) {
    const c = S.correlations, nm = { pop_change_pct: "Pop. change", dom_mig_rate: "Dom. migration", emp_change_pct: "Employment chg.", estab_change_pct: "Estab. chg.", income_change_pct: "Income chg.", home_value_change_pct: "Home value chg.", price_to_income: "Price/income", med_income: "Median income" };
    const t = table(["", ...c.keys.map(k => nm[k] || k)], c.matrix.map((row, i) => [nm[c.keys[i]] || c.keys[i], ...row.map(v => v == null ? "\u2014" : h("span", { style: `display:block;background:${d3.interpolateRdBu((v + 1) / 2)};color:${d3.lab(d3.interpolateRdBu((v + 1) / 2)).l > 55 ? "#111" : "#fff"};padding:.1rem .3rem`, }, v.toFixed(2)))]), "heat");
    return h("div", { class: "viz" }, h("h3", {}, "Rank correlation matrix"), t, h("p", { class: "src" }, c.method + ". Descriptive only; correlation does not establish causation."));
  }


  /* ---------- typical county vs typical resident ---------- */
  function statsPanel(S, stats) {
    const box = h("div", { class: "viz" }), body = h("div", {});
    box.append(h("h3", {}, "Typical county vs. typical resident"), body,
      h("p", { class: "src" }, "County statistics treat every county equally; resident statistics weight each county by its April 2020 population, so they describe the experience of the average person. Only counties with a value for the measure are included (n shown). The highlighted columns follow the \u201cSummaries\u201d option above."));
    const render = () => {
      const w = VIEW.weight === "resident", cell = (v, f, hl) => h("span", { class: hl ? "hl" : "" }, v == null ? "\u2014" : fmtv(f, v));
      const rows = stats.map(st => { const r = window.statRow(S, st, VIEW); return r ? [st.label + (r.key !== st.key ? " \u2014 real" : ""), F.int(r.n), cell(r.unweighted_median, st.fmt, !w), cell(r.weighted_median, st.fmt, w), cell(r.unweighted_mean, st.fmt, false), cell(r.weighted_mean, st.fmt, false)] : null; }).filter(Boolean);
      body.replaceChildren(rows.length ? table(["Measure", "Counties (n)", "Median county", "Median resident", "Mean county", "Mean resident"], rows) : h("div", { class: "note" }, "Summary statistics were not produced for these measures in the latest run."));
    };
    onView(render); render(); return box;
  }
  const REG_MEASURES = [{ key: "pop_change_pct", label: "Population change since April 2020 (%)", fmt: "pct" }, { key: "dom_mig_rate", label: "Net domestic migration (% of 2020 base)", fmt: "pct" }, { key: "intl_mig_rate", label: "Net international migration (% of 2020 base)", fmt: "pct" },
    { key: "natural_rate", label: "Natural change (% of 2020 base)", fmt: "pct" }, { key: "emp_change_pct", label: "Change in covered employment (%)", fmt: "pct" }, { key: "estab_change_pct", label: "Change in establishments (%)", fmt: "pct" },
    { key: "wage_change_pct", real: "wage_change_real_pct", label: "Change in wage per worker (%)", fmt: "pct" }, { key: "income_change_pct", real: "income_change_real_pct", label: "Change in median household income (%)", fmt: "pct" },
    { key: "home_value_change_pct", real: "home_value_change_real_pct", label: "Change in median home value (%)", fmt: "pct" }, { key: "rent_change_pct", real: "rent_change_real_pct", label: "Change in median gross rent (%)", fmt: "pct" },
    { key: "price_to_income", label: "Price-to-income ratio", fmt: "ratio" }, { key: "rent_burden", label: "Median rent as % of income", fmt: "plain" }, { key: "med_income", label: "Median household income ($)", fmt: "usd" }];
  function regionCompare(S) {
    const rw = S.regional_weighted || {}, avail = REG_MEASURES.filter(m => Object.values(rw).some(r => r[m.key])), sel = h("select", { "aria-label": "Regional measure" }, avail.map((m, i) => h("option", { value: i }, m.label)));
    const out = h("div", {}), box = h("div", { class: "viz" }, h("h3", {}, "Regional comparison"), h("div", { class: "ctl" }, h("label", {}, "Measure: "), sel), out);
    if (!avail.length) return h("div", { class: "note" }, "Regional summaries were not produced in the latest run.");
    const render = () => {
      const m = avail[+sel.value], k = window.statKey(m, VIEW), res = VIEW.weight === "resident", real = k !== m.key;
      const list = Object.entries(rw).map(([name, r]) => r[k] ? { name, value: res ? r[k].weighted_median : r[k].unweighted_median, n: r[k].n } : null).filter(x => x && x.value != null).sort((a, b) => b.value - a.value);
      out.replaceChildren(list.length ? barList((res ? "Typical resident (population-weighted median)" : "Typical county (median)") + " \u2014 " + m.label + (real ? ", real" : ""), list.map(x => ({ name: `${x.name} (n=${x.n})`, value: x.value })), m.fmt) : h("div", { class: "note" }, "Not available for this view."));
    };
    sel.addEventListener("change", render); onView(render); render(); return box;
  }
  function detailCard(host, ctx) {
    const show = r => {
      const d = window.detailSections(r);
      host.replaceChildren(h("h3", {}, `${r.county}, ${r.state}`), ...d.sections.map(([t, rows]) => h("div", {}, h("h4", {}, t), table(["Measure", "Value"], rows.map(([a, b]) => [a, b])))),
        ...d.notes.map(t => h("div", { class: "note" }, t)),
        h("p", { class: "src" }, "\u00b1 = 90% margin of error (ACS). Real = CPI-U adjusted (fallback index; see Methodology). Nominal and real changes are both shown; neither is a causal estimate."));
      if (ctx && ctx.hist && window.historyCountyBlock) { const slot = h("div", {}, h("p", { class: "src" }, "Loading historical record\u2026")); host.append(slot);
        loadHistory().then(D => slot.replaceChildren(window.historyCountyBlock(r.fips, AEG, ctx.hist, D))).catch(e => { slot.textContent = "Historical record unavailable: " + e.message; }); }
      Fold.openFor(host); host.scrollIntoView({ block: "nearest", behavior: "smooth" });
    };
    return show;
  }

  /* ---------- pages ---------- */
  function chapterPage(ctx) {
    const i = C.findIndex(x => x.slug === PAGE), c = C[i], m = $("#main"), S = ctx && ctx.S;
    m.append(h("div", { class: "kicker" }, `Chapter ${c.num} of ${C.length}`), h("h1", {}, c.title), h("p", { class: "lede" }, c.question), ...c.intro.map(p => h("p", {}, p)));
    m.append(h("h2", {}, "Key measures"), h("ul", { class: "tight" }, c.measures.map(([t, d]) => h("li", {}, h("b", {}, t + ": "), d))));
    if (!ctx) m.append(noData());
    else if (!has(ctx.rows, c.needs[0])) m.append(h("div", { class: "note" }, "The source for this chapter did not load in the latest pipeline run. See the data status table on the Methodology page. No results are shown rather than substituting other data."));
    else {
      const f = c.findings(ctx); m.append(h("h2", {}, "Findings from the data"), h("ul", { class: "tight" }, f.map(t => h("li", { html: t }))),
        h("p", { class: "src" }, "Sentences above are generated from the processed data at page load. Interpretation is limited to description."));
      const hn = window.historyChapterNote && window.historyChapterNote(ctx, PAGE, AEG); if (hn) m.append(hn);
      if (c.maps.length || c.stats) m.append(h("h2", {}, "Interactive views"), viewBar(ctx));
      if (c.stats) m.append(statsPanel(S, c.stats));
      if (c.maps.length) m.append(h("h2", {}, "Map"), mapViz(ctx.rows, c.maps, S, { share: true }));
      if (c.rankings.length) { m.append(h("h2", {}, "Rankings")); c.rankings.forEach(([k, t, f2]) => { if (S.rankings[k]) m.append(barList(t, S.rankings[k], f2, k)); }); }
      c.scatters.forEach(sp => { if (!m.querySelector("h2.sc")) m.append(h("h2", { class: "sc" }, "Relationships")); m.append(scatter(ctx.rows, sp, S)); });
      if (c.special === "typology" && S.typology) {
        m.append(h("h2", {}, "Typology summary"), table(["Group", "Counties", "Share of population"], S.typology.groups.map(g => [h("span", {}, h("span", { style: `display:inline-block;width:.8em;height:.8em;background:${TYP[g.group]};margin-right:.4em` }), g.group), F.int(g.n), F.share(g.pop_share)])), corrMatrix(S));
      }
      if (c.special === "scenario") {
        const tot = S.scenario.rows.reduce((a, r) => a + r.pop_2035, 0), tn = S.regions.reduce((a, r) => a + r.pop_latest, 0), w = S.windows.pop_years[1];
        m.append(h("h2", {}, "Mechanical extrapolation (not a forecast)"), table(["Region", `Population ${w}`, "Extrapolated 2035", `Share ${w}`, "Share 2035", "Implied annual growth"], S.scenario.rows.map(r => { const cur = S.regions.find(x => x.region === r.region); return [r.region, F.int(cur.pop_latest), F.int(r.pop_2035), F.share(cur.pop_latest / tn), F.share(r.pop_2035 / tot), r.annual_growth_pct != null ? F.pct(r.annual_growth_pct, 2) : "\u2014"]; })),
          h("div", { class: "note" }, S.scenario.note), h("h2", {}, "What would change the picture"),
          h("ul", { class: "tight" }, ["Housing supply: where permitting and construction respond to demand, growth can continue without pushing price-to-income ratios as high; where supply is constrained, growth and affordability may trade off. (Hypothesis consistent with the housing literature; not tested here.)", "Remote and hybrid work, which can separate where people live from where firms are located.", "Population aging and lower birth rates, which reduce natural increase and raise the importance of migration.", "Immigration policy and international migration flows.", "Local fiscal capacity and infrastructure."].map(t => h("li", {}, t))));
      }
    }
    m.append(h("h2", {}, "Caveats"), h("ul", { class: "tight" }, c.caveats.map(t => h("li", {}, t))));
    const nb = h("div", {}); m.append(nb); notesBox("by_chapter", c.slug).then(e => { if (e) nb.replaceWith(e); });
    const p = C[i - 1], n = C[i + 1];
    m.append(h("div", { class: "pager" }, p ? h("a", { href: p.slug + ".html" }, "\u2190 " + p.title) : h("a", { href: "../index.html" }, "\u2190 Overview"), n ? h("a", { href: n.slug + ".html" }, n.title + " \u2192") : h("a", { href: "../conclusion.html" }, "Conclusion \u2192")));
  }
  /* Home page hero: a live, non-interactive county map of population change drawn from the same data and the same colour scale as the chapter maps. */
  async function heroMap(ctx) {
    const host = $("#hero-map"); if (!host || !ctx) { if (host) host.replaceChildren(); return; }
    try {
      const topo = await (await fetch(BASE + "data/geo/counties-10m.json")).json(), MC = window.MapCore;
      const feats = topojson.feature(topo, topo.objects.counties).features.filter(f => MC.isMapped(f.id));
      const by = new Map(ctx.rows.map(r => [r.fips, r])), path = d3.geoPath(d3.geoAlbersUsa().scale(1150).translate([480, 272]));
      const sc = scaleFor({ mode: "div" }, ctx.rows.map(r => r.pop_change_pct)), m = sc.domain[1], dark = TH.name === "dark";
      const svg = d3.create("svg").attr("viewBox", "0 0 960 560").attr("role", "img").attr("aria-label", "County map of population change since April 2020. Counties that gained people are teal; counties that lost people are clay. Use the Map Explorer to read any county.");
      svg.append("defs").append("pattern").attr("id", "hero-hatch").attr("width", 4).attr("height", 4).attr("patternUnits", "userSpaceOnUse").attr("patternTransform", "rotate(45)").html(`<rect width="4" height="4" fill="${TH.nofill}"/><line x1="0" y1="0" x2="0" y2="4" stroke="#857C69" stroke-width="1"/>`);
      svg.append("g").selectAll("path").data(feats).join("path").attr("d", path).attr("fill", d => { const r = by.get(String(d.id).padStart(5, "0")), v = r && r.pop_change_pct; return v == null || !isFinite(v) ? (dark ? "url(#hero-hatch)" : NOFILL) : sc.color(v); });
      svg.append("path").attr("d", path(topojson.mesh(topo, topo.objects.states, (a, b) => a !== b))).attr("fill", "none").attr("stroke", TH.boundary).attr("stroke-opacity", .5).attr("stroke-width", .8);
      const grad = `linear-gradient(90deg,${[0, .25, .5, .75, 1].map(t => sc.color(-m + 2 * m * t)).join(",")})`, f1 = x => (Math.round(x * 10) / 10).toFixed(1);
      host.replaceChildren(svg.node(), h("div", { class: "hero-legend" }, h("b", {}, "Population change, April 2020 to July " + ctx.S.windows.pop_years[1]), h("span", { class: "bar-g", style: `background:${grad}`, "aria-hidden": "true" }), h("span", { class: "ends" }, h("span", {}, `Lost ${f1(m)}%+`), h("span", {}, "No change"), h("span", {}, `Gained ${f1(m)}%+`)),
        h("span", {}, dark ? "Striped counties have no published value." : "Grey counties have no published value.")));
    } catch (e) { host.replaceChildren(h("p", { class: "src" }, "The map could not be loaded here. Open the Map Explorer to see it.")); }
  }
  function homePage(ctx) {
    const st = $("#stats"), cards = $("#chapter-cards"), status = $("#status");
    cards.append(...C.map(c => h("a", { class: "card", href: "chapters/" + c.slug + ".html" }, h("small", {}, "Chapter " + c.num), h("h3", {}, c.title), h("p", {}, c.short))),
      h("a", { class: "card", href: "map-explorer.html" }, h("small", {}, "Interactive"), h("h3", {}, "Map Explorer"), h("p", {}, "Zoom, search and step county maps through time; compare up to four counties. Only published periods are offered.")),
      h("a", { class: "card", href: "history.html" }, h("small", {}, "Long-run view"), h("h3", {}, "History: 2000\u20132025"), h("p", {}, "Employment, population, income and housing over time, with every source break shown; 1990s as separate context.")));
    if (!ctx) { status.append(noData()); return; }
    heroMap(ctx);
    { const n0 = ctx.S.national, w0 = ctx.S.windows, L = $("#hero-lede"); if (L && n0.counties_gaining != null) L.textContent = `Between April 2020 and July ${w0.pop_years[1]}, ${F.int(n0.counties_gaining)} of ${F.int(ctx.S.n_counties)} counties gained population. The chapters below look at jobs, housing and incomes.`; }
    const n = ctx.S.national, w = ctx.S.windows, s = (b, t) => h("div", { class: "stat" }, h("b", {}, b), h("span", {}, t));
    st.append(s(F.int(ctx.S.n_counties), "counties and county equivalents in the dataset"), s(F.pct((n.pop_latest / n.pop_base - 1) * 100, 2), `population change, April 2020 \u2192 July ${w.pop_years[1]} (Census PEP)`),
      s(F.int(n.counties_gaining), "counties gained population"), ...(n.emp_base ? [s(F.pct((n.emp_latest / n.emp_base - 1) * 100), `covered employment change, ${w.qcew[0]}\u2013${w.qcew[1]} (BLS QCEW)`)] : []));
    const failed = Object.values(ctx.meta.sources).filter(x => x.status === "failed");
    status.append(h("div", { class: "note" + (failed.length ? "" : " ok") }, failed.length ? `${failed.length} data source(s) failed in the latest run; affected sections are omitted rather than filled in. See Methodology \u2192 data status.` : "All configured data sources loaded in the latest pipeline run."));
  }
  function explorerPage(ctx) {
    const m = $("#main"); if (!ctx) { m.append(noData()); return; }
    const S = ctx.S, rr = window.regionRows(S);
    $("#regions").append(table(["Region", "Population (latest)", "Total change", "Domestic migration", "International migration", "Natural change", "Other (Census residual)", "Covered employment change", "Median price/income"],
      rr.map(r => { const s0 = S.regions.find(x => x.region === r.region); return [r.region, F.int(r.pop_latest), F.pct(r.g, 2), F.pct(r.dm, 2), F.pct(r.im, 2), F.pct(r.nc, 2), r.rs != null ? F.pct(r.rs, 2) : "\u2014", s0.emp_base ? F.pct((s0.emp_latest / s0.emp_base - 1) * 100) : "\u2014", s0.median_price_to_income != null ? F.ratio(s0.median_price_to_income) : "\u2014"]; })));
    { const ok = rr.filter(r => r.g != null && isFinite(r.g)).sort((a, b) => b.g - a.g), pc = x => (x >= 0 ? "+" : "") + x.toFixed(1) + "%";
      $("#regions").append(plainBox({ what: "A table comparing the four Census regions (Northeast, Midwest, South, West), one row per region.",
        measures: "Total population change over the study period, split into its parts: domestic migration (people moving between U.S. places), international migration (people arriving from abroad), natural change (births minus deaths) and a small \u201cother\u201d leftover the Census Bureau reports so the parts add up to the total. All parts are shown as a percent of the region's starting population. \u201cMedian price/income\u201d takes each county's typical (median) home value divided by its typical household income and reports the middle county of the region; a higher number means homes cost more years of income.",
        finding: ok.length > 1 ? `${ok[0].region} grew the most (${pc(ok[0].g)}) and ${ok[ok.length - 1].region} the least (${pc(ok[ok.length - 1].g)}). The columns describe how the change was made up; they do not by themselves explain why people moved.` : null,
        why: "Regions are big areas that hide large differences between counties. Use the county map and lookup below to see those differences." })); }
    const detailHost = h("div", { class: "viz", id: "detail", "aria-live": "polite" }, h("p", { class: "src" }, "Click a county on the map, or choose one from the lookup below, to see its full profile with margins of error.")), showDetail = detailCard(detailHost, ctx);
    $("#views-host").append(viewBar(ctx)); $("#compare-host").append(regionCompare(S));
    const allMaps = []; window.CHAPTERS.forEach(c => c.maps.forEach(mp => { if (!allMaps.some(x => x.key === mp.key)) allMaps.push(mp); }));
    $("#map-host").append(mapViz(ctx.rows, allMaps, S, { onSelect: showDetail, share: true })); $("#detail-host").append(detailHost);
    const cases = $("#cases");
    [["pop_gain_abs", "Largest absolute gains", "int"], ["pop_loss_abs", "Largest absolute losses", "int"], ["pop_gain_pct", "Fastest growth (10k+ base)", "pct"], ["pop_loss_pct", "Fastest decline (10k+ base)", "pct"]].forEach(([k, t, f]) => cases.append(h("div", { class: "card" }, h("h3", {}, t), h("ol", { class: "tight" }, S.rankings[k].slice(0, 5).map(d => h("li", {}, `${d.name}: ${fmtv(f, d.value)}`))))));
    const baseCols = [["pop_latest", "Population", "int"], ["pop_change_pct", "Pop. change", "pct"], ["dom_mig_rate", "Net domestic migration", "pct"], ["emp_change_pct", "Employment change", "pct"], ["income_change_pct", "Income change", "pct", "income_change_real_pct"], ["price_to_income", "Price/income", "ratio"]];
    const colsNow = () => baseCols.map(([k, t, f, real]) => VIEW.basis === "real" && real ? [real, t + " (real)", f] : [k, t, f]); let cols = colsNow();
    const q = h("input", { type: "search", placeholder: "Search county or state\u2026", "aria-label": "Search counties" }), so = h("select", { "aria-label": "Sort by" }), out = h("div", {});
    const fillSort = () => { const cur = so.selectedIndex < 0 ? 1 : so.selectedIndex; cols = colsNow(); so.replaceChildren(...cols.map(([k, t]) => h("option", { value: k }, "Sort: " + t))); so.selectedIndex = cur; }; fillSort();
    const render = () => { const t = q.value.toLowerCase(), k = so.value; const d = ctx.rows.filter(r => (r.county + ", " + r.state).toLowerCase().includes(t)).sort((a, b) => (b[k] ?? -Infinity) - (a[k] ?? -Infinity)).slice(0, 30);
      const link = r => { const b = h("button", { type: "button", class: "lnk" }, r.county + ", " + r.state); b.addEventListener("click", () => showDetail(r)); return b; };
      out.replaceChildren(table(["County", ...cols.map(c => c[1])], d.map(r => [link(r), ...cols.map(([k2, , f]) => fmtv(f, r[k2]))])), h("p", { class: "src" }, `Showing up to 30 of ${F.int(ctx.rows.length)} counties; click a name for its full profile. \u2014 = not available.`)); };
    q.addEventListener("input", render); so.addEventListener("change", render); onView(() => { fillSort(); render(); }); $("#counties").append(plainBox({ what: "A searchable list of counties, shown 30 at a time and sorted by the column you choose.", measures: "Population, population change, net domestic migration (people moving in minus moving out, as a percent of the starting population), change in covered jobs, change in median household income, and price/income (typical home value divided by typical household income).", finding: "Sorting by a column puts the highest values first. A dash means no published value, and Connecticut and counties whose boundaries changed are left blank rather than estimated.", why: "Use it to find a county quickly, then click its name for the full profile with margins of error. Small counties can rank at the top or bottom because a few people or jobs are a large share of a small base." }), h("div", { class: "ctl" }, q, so), out); render();
  }
  function methodPage(ctx) {
    const t = $("#data-status"); if (!t) return;
    if (!ctx) { t.append(noData()); return; }
    const w = ctx.S.windows;
    t.append(h("p", {}, `Last pipeline run: ${ctx.meta.retrieved_utc} (UTC). Windows used: population ${w.pop_years.join("\u2013")}; ACS ${w.acs ? (w.acs[0] - 4) + "\u2013" + w.acs[0] + " vs " + (w.acs[1] - 4) + "\u2013" + w.acs[1] : "not available"}; QCEW ${w.qcew ? w.qcew.join(" vs ") : "not available"}.`),
      table(["Source", "Status", "URL / error"], Object.values(ctx.meta.sources).map(s => [s.label || "(not attempted)", s.status || "\u2014", h("span", {}, s.url ? h("a", { href: s.url }, s.url) : "", s.error ? h("div", { class: "src" }, s.error) : "")])));
  }
  function methodExtras(ctx) {
    const inf = ctx.S.inflation, host = $("#inflation-status");
    if (host) {
      if (!inf || !inf.real_columns) host.append(h("div", { class: "note" }, "Real-dollar columns were not produced in the latest run; only nominal values are shown."));
      else { const v = inf.validation || {}, f = inf.factors || {};
        host.append(h("ul", { class: "tight" }, h("li", {}, h("b", {}, "Index used: "), inf.index + "."), h("li", {}, h("b", {}, "Primary-index status: "), inf.primary_index_status),
          h("li", {}, h("b", {}, "Factors: "), `ACS (${ctx.S.windows.acs[0]} \u2192 ${ctx.S.windows.acs[1]} dollars) = ${f.acs ? f.acs.toFixed(4) : "n/a"}; QCEW (${ctx.S.windows.qcew[0]} \u2192 ${ctx.S.windows.qcew[1]}) = ${f.qcew ? f.qcew.toFixed(4) : "n/a"}. One national factor is applied to every county; local price differences are not adjusted for.`),
          h("li", {}, h("b", {}, "National validation: "), v.our_real_change_pct != null ? `real change in national median household income ${F.pct(v.our_real_change_pct)} by this method vs. ${F.pct(v.census_published_pct)} published by the Census Bureau (gap ${F.num(v.gap_pp, 1)} points; tolerance ${v.tolerance_pp}; ${v.passed ? "passed" : "NOT passed"}).` : "not available."),
          ...(inf.caveat_2025 ? [h("li", {}, h("b", {}, "Caveat: "), inf.caveat_2025)] : []), h("li", {}, h("b", {}, "Site default: "), (inf.site_default || "nominal") + ". Real values are an optional view.")));
      }
    }
    const rec = $("#data-record");
    if (rec && ctx.S.missing) { const m = ctx.S.missing, rowsM = Object.entries(m.missing_by_variable).sort((a, b) => b[1] - a[1]);
      rec.append(h("p", {}, `${F.int(m.n_counties)} county-equivalents. Counties with no value are left blank, never filled. Connecticut: ${m.connecticut.n_rows} rows on ${m.connecticut.geography}; ${m.connecticut.change_measures_available} have ACS change measures.`),
        table(["Variable", "Counties with no value"], rowsM.map(([k, n]) => [k, F.int(n)])));
      const sg = ctx.S.significance; if (sg) rec.append(h("h3", {}, "Statistical significance of ACS changes"), table(["Measure", "Testable counties", "Significant at 90%", "Share"], Object.entries(sg).map(([k, v]) => [k.replace("_change_real_sig", " (real change)"), F.int(v.n_testable), F.int(v.n_significant), F.share(v.share_significant)])), h("p", { class: "src" }, "Test: absolute difference exceeds sqrt(MOE\u2081\u00b2 + MOE\u2082\u00b2), the Census Bureau's approach for non-overlapping 5-year periods; the earlier-period margin is scaled by the same CPI factor as its estimate."));
    }
  }
  function conclusionPage(ctx) {
    const r = $("#recap"); if (!r) return; if (!ctx) { r.append(noData()); return; }
    ["population-migration", "employment", "housing-affordability"].forEach(sl => { const n = window.historyChapterNote && window.historyChapterNote(ctx, sl, AEG); if (n) r.append(n); });
    C.forEach(c => { if (!has(ctx.rows, c.needs[0]) || c.special === "scenario") return; r.append(h("h3", {}, `${c.num}. ${c.title}`), h("ul", { class: "tight" }, c.findings(ctx).map(t => h("li", { html: t })))); });
  }

  /* ---------- collapsible sections on phones ----------
   * Below 761 px each top-level section of the long pages folds into a row that still shows its heading and a one-line summary.
   * The plain-English notes, view options and the first section stay open, so introductions and findings are never hidden.
   * On larger screens every section stays open and the rows are not interactive. Headings stay real <h2> elements. */
  const KEEP_OPEN = /plain english|view options|region comparison/i;
  const Fold = (function () {
    const mq = window.matchMedia("(max-width: 760px)");
    const summaryOf = nodes => { const p = nodes.find(n => n.nodeType === 1 && /^(P|DIV)$/.test(n.tagName) && !n.querySelector("svg,table,button,select,input,label") && n.textContent.trim().length > 30); if (!p) return ""; const t = (p.tagName === "P" ? p.textContent : (w => { const o = []; while (w.nextNode()) o.push(w.currentNode.nodeValue.trim()); return o.filter(Boolean).join(" "); })(document.createTreeWalker(p, NodeFilter.SHOW_TEXT))).trim().replace(/\s+/g, " "); return t.length > 110 ? t.slice(0, 107).replace(/\s+\S*$/, "") + "\u2026" : t; };
    function wrap(h2, first) {
      if (h2.closest("details.fold") || h2.parentElement !== document.getElementById("main")) return;
      const kids = []; let n = h2.nextSibling;
      while (n && !(n.nodeType === 1 && (/^H[12]$/.test(n.tagName) || n.classList.contains("pager") || n.tagName === "DETAILS" && n.classList.contains("fold")))) { kids.push(n); n = n.nextSibling; }
      if (!kids.some(k => k.nodeType === 1)) return;
      const d = h("details", { class: "fold" }), sum = h("summary", {}), body = h("div", { class: "fold-body" }), sm = summaryOf(kids);
      h2.replaceWith(d); sum.append(h2); if (sm) sum.append(h("span", { class: "fold-sum" }, sm)); body.append(...kids); d.append(sum, body);
      d.open = !mq.matches || first || KEEP_OPEN.test(h2.textContent); apply(d);
    }
    const apply = d => { const s = d.firstElementChild; if (!mq.matches) { d.open = true; s.tabIndex = -1; } else s.removeAttribute("tabindex"); };
    function run() { const m = document.getElementById("main"); if (!m) return; const hs = [...m.children].filter(e => e.tagName === "H2" || (e.tagName === "DETAILS" && e.classList.contains("fold"))); let first = true; hs.forEach(e => { if (e.tagName === "H2") wrap(e, false); first = false; }); }
    function openFor(el) { for (let d = el && el.closest && el.closest("details.fold"); d; d = d.parentElement && d.parentElement.closest("details.fold")) d.open = true; }
    function start() { run(); mq.addEventListener("change", () => document.querySelectorAll("details.fold").forEach(apply)); let t; const m = document.getElementById("main"); if (m) new MutationObserver(() => { clearTimeout(t); t = setTimeout(run, 250); }).observe(m, { childList: true });
      window.addEventListener("hashchange", () => openFor(document.getElementById(location.hash.slice(1)))); openFor(document.getElementById(location.hash.slice(1))); }
    return { start, openFor };
  })();
  window.AEGFold = Fold;

  const AEG = { notesBox, loadNotes, noteEl, plainBox, h, table, tip, tipHide, mapViz, barList, VIEW, setView, onView, BASE, loadHistory };
  (async function () {
    const ctx = await loadData(); shell(ctx); const ld = document.getElementById("loading"); if (ld) ld.remove();
    try {
      if (C.some(c => c.slug === PAGE)) chapterPage(ctx);
      else if (PAGE === "index") homePage(ctx);
      else if (PAGE === "explorer") explorerPage(ctx);
      else if (PAGE === "map-explorer") { if (!ctx) $("#main").append(noData()); else await window.renderAtlas(ctx, AEG); }
      else if (PAGE === "history") { if (!ctx) $("#main").append(noData()); else await window.renderHistory(ctx, AEG); }
      else if (PAGE === "sources") { const host = $("#background-notes"); if (host) loadNotes().then(d => { if (!d) return; host.append(h("p", { class: "src" }, d.about), ...d.notes.map(noteEl)); }); }
      else if (PAGE === "methodology") { methodPage(ctx); if (ctx) methodExtras(ctx); }
      else if (PAGE === "conclusion") conclusionPage(ctx);
    } catch (e) { console.error(e); $("#main").append(h("div", { class: "note" }, "A display error occurred: " + e.message)); }
    if (["history", "explorer", "methodology", "sources", "limitations"].includes(PAGE)) Fold.start();
    if (["methodology", "sources", "limitations"].includes(PAGE)) { Stack.run(); const mn = document.getElementById("main"); if (mn) { let tm; new MutationObserver(() => { clearTimeout(tm); tm = setTimeout(() => Stack.run(), 50); }).observe(mn, { childList: true, subtree: true }); } }
  })();
})();
