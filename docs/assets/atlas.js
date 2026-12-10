/* Map Explorer page: one county map you can step through time, with indicator switching, county search, a selected-county panel
 * and a comparison of up to four counties. Original code. All values come from the site's own history.json (QCEW, Census
 * population estimates, ACS); the logic that enforces the research rules lives in atlas_core.js. */
(function () {
  "use strict";
  const AC = window.AtlasCore, MC = window.MapCore, HC = window.HC, NOFILL = "#cfcfcf", LIMIT = 4;
  const PALETTE = ["#0b4f6c", "#b5532a", "#3b7d23", "#7b3fa0"], DASH = ["", "8 4", "2 3", "10 3 2 3"], SYM = [d3.symbolCircle, d3.symbolSquare, d3.symbolTriangle, d3.symbolDiamond], GLYPH = ["\u25CF", "\u25A0", "\u25B2", "\u25C6"];  /* colour is never the only cue: each line also has its own dash pattern and marker shape */
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  window.renderAtlas = async function (ctx, A) {
    const h = A.h, m = document.getElementById("main"), fmtv = window.fmtv;
    m.append(h("div", { class: "kicker" }, "Interactive"), h("h1", {}, "Map Explorer"),
      h("p", { class: "lede" }, "Step through county data over time, switch indicators, and compare places. Every frame shows only values the sources actually publish."));
    const status = h("p", { class: "note", role: "status" }, "Loading the historical county data…"); m.append(status);
    let ACST = null; try { const tr = await fetch(A.BASE + "data/acs_state_us.json"); if (tr.ok) ACST = await tr.json(); } catch (e) { ACST = null; }
    let D; try { D = await A.loadHistory(); } catch (e) { status.textContent = "The historical data could not be loaded: " + e.message; return; }
    status.remove();
    const cpi = (ctx.hist && ctx.hist.cpi_u_annual_avg) || {}, fams = AC.families(D, ctx.hist || {}), rows = ctx.rows, byFips = new Map(rows.map(r => [r.fips, r])), fips = rows.map(r => r.fips);
    const st = { fam: fams[0], ind: fams[0].indicators[0], step: fams[0].steps.length - 1, base: 0, real: false, sel: null, cmp: [], play: null, speed: 800, index: false };

    /* ---------- state in the URL hash (shareable) ---------- */
    const setHash = (k, v) => { try { history.replaceState(null, "", location.pathname + location.search + MC.hashSet(location.hash, k, v)); } catch (e) { /* non-critical */ } };
    const syncHash = () => { setHash("set", st.fam.id); setHash("ind", st.ind.key); setHash("t", st.step); setHash("base", st.ind.type === "change" ? st.base : null); setHash("real", st.real ? 1 : null); setHash("cmp", st.cmp.join(",") || null); };
    (function readHash() {
      const g = k => MC.hashGet(location.hash, k), fam = fams.find(f => f.id === g("set")); if (fam) { st.fam = fam; st.ind = fam.indicators[0]; st.step = fam.steps.length - 1; }
      const ind = st.fam.indicators.find(i => i.key === g("ind")); if (ind) st.ind = ind;
      const n = st.fam.steps.length, t = parseInt(g("t"), 10), b = parseInt(g("base"), 10); if (b >= 0 && b < n - 1) st.base = b; if (t >= 0 && t < n) st.step = t;
      st.real = g("real") === "1" && !!st.ind.real; st.cmp = (g("cmp") || "").split(",").filter(f => MC.validFips(f) && byFips.has(f)).slice(0, LIMIT);
    })();

    /* ---------- controls ---------- */
    const famSel = h("select", { "aria-label": "Dataset" }, fams.map(f => h("option", { value: f.id }, f.label)));
    const indSel = h("select", { "aria-label": "Indicator" });
    const baseSel = h("select", { "aria-label": "Base year for change" }), baseWrap = h("label", {}, "Change since: ", baseSel);
    const realCb = h("input", { type: "checkbox" }), realWrap = h("label", {}, realCb, " Real dollars (CPI-U adjusted)");
    const controls = h("div", { class: "viz" }, h("h2", { style: "margin-top:0" }, "Choose what to map"), h("div", { class: "ctl atlas-ctl" }, h("label", {}, "Dataset: ", famSel), h("label", {}, "Indicator: ", indSel), baseWrap, realWrap));
    const note = h("div", { class: "note" }), cover = h("p", { class: "src", "aria-live": "polite" });
    const playBtn = h("button", { type: "button", class: "mapbtn wide", "aria-pressed": "false" }, "▶ Play");
    const slider = h("input", { type: "range", min: "0", max: "1", step: "1", value: "0", "aria-label": "Time step", class: "atlas-slider" });
    const stepLabel = h("output", { class: "atlas-step", "aria-live": "off" }), spd = h("select", { "aria-label": "Animation speed" }, [["Slow", 1500], ["Normal", 800], ["Fast", 350]].map(([t, v]) => h("option", { value: v }, t)));
    spd.value = "800";
    const ends = h("div", { class: "atlas-ends" }, h("span", {}), h("span", {}));
    const timeBar = h("div", { class: "viz atlas-time" }, h("div", { class: "atlas-time-row" }, playBtn, h("label", { class: "atlas-time-label" }, "Time: ", stepLabel), h("label", {}, "Speed: ", spd)), slider, ends,
      h("p", { class: "src" }, "The slider offers only periods with a published value. Nothing is filled in between them. Colours use one fixed scale for all periods, so frames can be compared."));
    const mapHost = h("div", { class: "map-wrap" }), keyHost = h("div", { class: "map-key" }); const mapBox = h("div", { class: "viz" }, h("h2", { style: "margin-top:0" }, h("span", { id: "atlas-title" }, "")), mapHost, keyHost);
    const csvBtn = h("button", { type: "button", class: "mapbtn wide" }, "Download this view (CSV)");
    const panel = h("div", { class: "viz", id: "atlas-county", "aria-live": "polite" }), cmpBox = h("div", { class: "viz", id: "atlas-compare" });
    m.append(controls, note, timeBar, mapBox, cover, h("p", {}, csvBtn), panel, cmpBox,
      h("h2", {}, "Data and limits"), h("ul", { class: "tight" }, [
        "Counties only: no neighbourhood or tract data are used. Boundaries are the Census Bureau's 2017 cartographic files, so a few counties created or regrouped since (Alaska's Chugach and Copper River areas, Connecticut's planning regions) have data but no shape; searching for one says so.",
        "Employment and wages are BLS QCEW annual averages (2001–2025 NAICS; 1990–2000 SIC is a separate, non-comparable context). Population uses three separate Census estimate vintages. ACS income, home value and rent come as four non-overlapping 5-year windows with margins of error.",
        "Not available at all: annual income, home values or rents; house-price indices; business births and deaths; tax-return migration; components of population change before 2020 (not yet independently validated for this map).",
        "Descriptive only. A map or animation shows where values are high, low or changing, not why. Correlation is not causation."].map(t => h("li", {}, t))));

    /* ---------- colours (one scale for all steps) ---------- */
    let dom = null, colorOf = () => NOFILL;
    const opts = () => ({ real: st.real, base: st.base, cpi });
    function makeColor() {
      dom = AC.pooledDomain(st.fam, st.ind, fips, opts());
      if (!dom) { colorOf = () => NOFILL; return; }
      const { lo, hi, mode } = dom;
      const sc = mode === "diverging" ? d3.scaleDiverging(d3.interpolateRdBu).domain([lo, 0, hi]).clamp(true)
        : mode === "log" ? (v => v > 0 ? d3.interpolateYlGnBu(Math.max(0, Math.min(1, (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo))))) : null) : d3.scaleSequential(d3.interpolateYlGnBu).domain([lo, hi]).clamp(true);
      colorOf = v => v == null ? null : sc(v);
    }
    const valueOf = (fp, i) => AC.valueAt(st.fam, st.ind, fp, i == null ? st.step : i, opts());
    const fmt = v => fmtv(st.ind.fmt, v);
    const unitNote = () => st.ind.real && st.real ? ` (${st.fam.steps[st.fam.steps.length - 1].year} dollars)` : "";
    const title = () => st.ind.label + unitNote() + " — " + st.fam.steps[st.step].label + (st.ind.type === "change" ? " vs " + st.fam.steps[st.base].label : "");

    /* ---------- map ---------- */
    let ctrl = null, starting = null;
    const rowDesc = r => { const v = valueOf(r.fips); return `<b>${esc(r.county)}, ${esc(r.state)}</b><br>${esc(st.ind.label + unitNote())}: <b>${esc(fmt(v))}</b><br><small>${esc(st.fam.steps[st.step].label)}${st.ind.type === "change" ? " vs " + esc(st.fam.steps[st.base].label) : ""}</small>${v == null ? " <small>(no published value for this period)</small>" : ""}`; };
    async function ensureMap() {
      if (ctrl) return ctrl;
      if (!starting) { mapHost.textContent = "Loading map…";
        starting = window.AEGMap.create(mapHost, { base: A.BASE, rows, credit: () => `Source: ${st.fam.source}. Descriptive; not causal. Boundaries: U.S. Census Bureau 2017 cartographic files.`, share: false, hash: { get: k => MC.hashGet(location.hash, k), set: setHash }, cardHtml: rowDesc,
          onTip: (ev, r) => A.tip(ev, r ? rowDesc(r) : "No data"), onTipHide: A.tipHide, onSelectChange: fp => { st.sel = fp; setHash("county", fp); renderPanel(); } }); }
      try { ctrl = await starting; } catch (e) { mapHost.textContent = "County boundaries could not be loaded (data/geo/counties-10m.json)."; starting = null; throw e; }
      return ctrl;
    }
    function keyInfo() {
      if (!dom) return null;
      return window.LegendCore.describe({ mode: dom.mode === "diverging" ? "div" : "seq", log: dom.mode === "log", lo: dom.lo, hi: dom.hi, fmt, scopeAll: true,
        lowWord: st.ind.key === "pop_chg" || /chg$/.test(st.ind.key) ? "Decrease" : undefined, highWord: "Increase" });
    }
    /* "In plain English": what the map shows, what is measured, the main finding (computed from the values on screen) and why it matters */
    function plain() {
      const e = window.ExplainCore.explainMap({ key: st.ind.key, mode: st.ind.scale === "diverging" ? "div" : "seq", label: st.ind.label }, rows.map(r => valueOf(r.fips)), fmt, title());
      return h("div", { class: "plain" }, h("h3", {}, "In plain English"), h("dl", {}, [["What am I looking at?", e.what], ["What is measured?", e.measures], ["Main finding", e.finding + " This describes where values are high or low; it does not show why."], ["Why it matters", e.why]].filter(x => x[1]).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]).flat()));
    }
    function renderKey() {
      const d = keyInfo();
      if (!d) { keyHost.replaceChildren(h("p", { class: "src" }, "Not enough published values to draw a colour scale.")); return; }
      keyHost.replaceChildren(
        h("p", { class: "key-what" }, h("b", {}, "What the colours mean. "), `Measure: ${st.ind.label}${unitNote()}. Period: ${st.fam.steps[st.step].label}${st.ind.type === "change" ? " compared with " + st.fam.steps[st.base].label : ""}.`),
        h("p", {}, d.summary),
        h("ul", { class: "tight" }, [d.low, d.mid, d.high].map(x => h("li", {}, x))),
        h("p", { class: "src" }, d.missing),
        h("details", {}, h("summary", {}, "How the colour range is set (technical note)"), h("p", { class: "src" }, d.technical)),
        plain());
    }
    function legend(lg) {
      const up = Math.max(1, 960 / (mapHost.clientWidth || 960)), s = Math.min(2.2, up), x0 = (960 - 360 * s) / 2;
      const g = lg.attr("transform", `translate(${x0},${650 - 36 * s}) scale(${s})`).style("font", "12px sans-serif").style("fill", "currentColor");
      if (!dom) { g.append("text").attr("y", 0).text("Not enough published values to draw a scale"); return; }
      const id = "ag" + Math.random().toString(36).slice(2), grad = g.append("defs").append("linearGradient").attr("id", id);
      for (let i = 0; i <= 10; i++) { const t = i / 10, v = dom.mode === "log" ? Math.exp(Math.log(dom.lo) + t * (Math.log(dom.hi) - Math.log(dom.lo))) : dom.lo + t * (dom.hi - dom.lo); grad.append("stop").attr("offset", i * 10 + "%").attr("stop-color", colorOf(v)); }
      g.append("rect").attr("x", 0).attr("y", -12).attr("width", 360).attr("height", 10).attr("fill", `url(#${id})`);
      g.append("text").attr("x", 0).attr("y", 14).text(fmt(dom.lo) + (dom.mode === "diverging" ? " (lower)" : " or less")); g.append("text").attr("x", 360).attr("y", 14).attr("text-anchor", "end").text(fmt(dom.hi) + (dom.mode === "diverging" ? " (higher)" : " or more"));
      g.append("text").attr("x", 180).attr("y", 14).attr("text-anchor", "middle").style("font-size", "10.5px").text(dom.mode === "diverging" ? "0 = no change" : dom.mode === "log" ? "middle (log scale)" : "middle range");
    }
    async function draw() {
      document.getElementById("atlas-title").textContent = title();
      try { await ensureMap(); } catch (e) { return; }
      const step = st.step, key = st.ind.key;
      ctrl.update({ colorOf: r => { if (!r) return NOFILL; const c = colorOf(valueOf(r.fips, step)); return c || NOFILL; }, label: title(), legend }); renderKey();
      const n = AC.coverage(st.fam, st.ind, fips, step, opts());
      cover.textContent = `${n.toLocaleString("en-US")} of ${fips.length.toLocaleString("en-US")} counties have a published value for this view; the rest are grey. ${st.ind.type === "change" ? "Change is measured between two published values only." : ""}`;
    }

    /* ---------- selected county panel and comparison ---------- */
    function spark(fp, w, ht) {
      const ser = AC.seriesFor(st.fam, st.ind, fp, opts()), vals = ser.filter(v => v != null);
      const svg = d3.create("svg").attr("viewBox", `0 0 ${w} ${ht}`).attr("role", "img").attr("aria-label", `${st.ind.label} by period for ${byFips.get(fp).county}; values are listed in the table below`).style("width", "100%").style("height", "auto");
      if (vals.length < 2) { svg.append("text").attr("x", 4).attr("y", ht / 2).attr("fill", "currentColor").style("font", "12px sans-serif").text("Too few published values to draw a line"); return svg.node(); }
      const x = d3.scaleLinear([0, st.fam.steps.length - 1], [6, w - 6]), y = d3.scaleLinear(d3.extent(vals), [ht - 8, 8]);
      svg.append("path").attr("fill", "none").attr("stroke", "var(--accent)").attr("stroke-width", 2).attr("d", d3.line().defined(d => d != null).x((d, i) => x(i)).y(d => y(d))(ser));
      svg.selectAll("circle").data(ser.map((v, i) => [v, i]).filter(d => d[0] != null)).join("circle").attr("cx", d => x(d[1])).attr("cy", d => y(d[0])).attr("r", d => d[1] === st.step ? 5 : 2.5).attr("fill", d => d[1] === st.step ? "#e8590c" : "var(--accent)");
      return svg.node();
    }
    const tbl = (head, body) => A.table(head, body);
    function renderPanel() {
      const fp = st.sel, r = fp && byFips.get(fp), notesHost = h("span", {});
      if (!r) { panel.replaceChildren(h("h2", { style: "margin-top:0" }, "Selected county"), h("p", { class: "src" }, "Click or tap a county, or search for one above the map, to see its values for every period and to add it to a comparison.")); return; }
      const v = valueOf(fp), mo = AC.moeAt(st.fam, st.ind, fp, st.step, opts()), stt = D.status && D.status[fp];
      const cf = window.ContextCore.panelFacts({ AC, fam: st.fam, ind: st.ind, fips, fp, step: st.step, opts: opts(), fmt, status: D.status, stateFips: fp.slice(0, 2), stateName: r.state });
      const ac = st.fam.kind === "acs" && st.real ? { lines: [], unavailable: ["Not shown in the inflation-adjusted view: official state and U.S. medians are published only as released, so they are compared with the county only in the as-published view. Switch off \u201creal dollars\u201d to compare."], note: null } : st.fam.kind === "acs" ? window.ContextCore.acsCompare({ key: st.ind.key, step: st.step, v, moe: mo, T: ACST, stateFips: fp.slice(0, 2), stateName: r.state, fmt }) : null;
      const acsBox = ac ? h("div", { class: "atlas-says" }, h("h3", {}, "Compared with the state and the U.S."), h("ul", { class: "tight" }, [...ac.lines, ...ac.unavailable].map(x => h("li", {}, x))), ac.note ? h("p", { class: "src" }, ac.note) : null) : null;
      const rowsT = st.fam.steps.map((s, i) => { const x = valueOf(fp, i), mm = AC.moeAt(st.fam, st.ind, fp, i, opts()); return [s.label, x == null ? "—" : fmt(x) + (mm != null ? " ± " + fmt(mm) : "")]; });
      const add = h("button", { type: "button", class: "mapbtn wide" }, st.cmp.includes(fp) ? "In the comparison" : st.cmp.length >= LIMIT ? `Comparison full (${LIMIT})` : "Add to comparison");
      add.disabled = st.cmp.includes(fp) || st.cmp.length >= LIMIT; add.addEventListener("click", () => { st.cmp.push(fp); syncHash(); renderPanel(); renderCompare(); });
      panel.replaceChildren(...[h("h2", { style: "margin-top:0" }, `${r.county}, ${r.state}`),
        h("p", {}, h("b", {}, fmt(v)), mo != null ? ` ± ${fmt(mo)} (90% margin of error)` : "", v == null ? " — no published value for this period." : "", h("span", { class: "src" }, " " + st.ind.label + unitNote() + ", " + st.fam.steps[st.step].label)),
        h("p", { class: "src" }, h("b", {}, "What this measures: "), cf.measure),
        h("div", { class: "atlas-says" }, h("h3", {}, "How this county compares"), h("ul", { class: "tight" }, [
          "Rank: " + cf.rankText, cf.medianText,
          st.fam.kind === "acs" ? null : (cf.country && cf.country.unavailable ? "State and U.S. comparison: not shown. " + cf.country.unavailable : null),
          st.fam.kind === "acs" ? null : cf.country && cf.country.value != null ? `All counties in this dataset combined: ${fmt(cf.country.value)} (${cf.country.n.toLocaleString("en-US")} of ${cf.country.total.toLocaleString("en-US")} counties; Puerto Rico, Connecticut and counties with documented boundary changes are left out; not an official national figure).` : null,
          st.fam.kind === "acs" ? null : cf.state && cf.state.value != null ? `${r.state}, counties combined: ${fmt(cf.state.value)} (${cf.state.n} of ${cf.state.total} counties with the needed values).` : (cf.state && cf.state.unavailable && cf.country && cf.country.value != null ? `${r.state}: ${cf.state.unavailable}` : null)].filter(Boolean).map(x => h("li", {}, x))),
          cf.trendNote ? h("p", { class: "src" }, cf.trendNote) : null),
        acsBox ? acsBox : null, spark(fp, 360, 90), stt && HC.STATUS_TEXT[stt] && stt !== "stable_fips_no_documented_change" ? h("div", { class: "note" }, HC.STATUS_TEXT[stt]) : null,
        h("details", {}, h("summary", {}, "Values for every period (text alternative to the chart)"), tbl(["Period", "Value"], rowsT)), notesHost, add].filter(Boolean));
      A.notesBox("by_family", st.fam.kind === "pop" ? "pop" : st.fam.kind === "acs" ? "acs" : "qcew", { open: false }).then(e => { if (e && panel.contains(notesHost)) notesHost.replaceWith(e); });
    }
    function renderCompare() {
      const picks = st.cmp.filter(f => byFips.has(f)); syncHash();
      const chips = picks.map((f, i) => { const b = h("button", { type: "button", class: "mapbtn", "aria-label": `Remove ${byFips.get(f).county}, ${byFips.get(f).state} from the comparison` }, "✕"); b.addEventListener("click", () => { st.cmp = st.cmp.filter(x => x !== f); renderCompare(); renderPanel(); });
        return h("li", { class: "atlas-chip" }, h("span", { class: "sw", style: `background:${PALETTE[i]}` }), h("span", { "aria-hidden": "true", style: `color:${PALETTE[i]}` }, GLYPH[i] + " "), `${byFips.get(f).county}, ${byFips.get(f).state}`, b); });
      const idxCb = h("input", { type: "checkbox" }); idxCb.checked = st.index && st.ind.type !== "change"; idxCb.disabled = st.ind.type === "change"; idxCb.addEventListener("change", () => { st.index = idxCb.checked; renderCompare(); });
      const out = [h("h2", { style: "margin-top:0" }, "Compare counties"), h("p", { class: "src" }, `Add up to ${LIMIT} counties from the selected-county panel. Lines break where a value is not published; they are never bridged. The dashed line is the median county for each period.`),
        h("ul", { class: "atlas-chips" }, chips.length ? chips : [h("li", { class: "src" }, "No counties added yet.")]),
        h("div", { class: "ctl" }, h("label", {}, idxCb, " Index to 100 at the first period with a value (compare growth, not size)"))];
      if (picks.length) {
        const index = idxCb.checked, ser = picks.map(f => { const s = AC.seriesFor(st.fam, st.ind, f, opts()); return index ? HC.indexTo(st.fam.steps.map((_, i) => i), s, s.findIndex(v => v != null)) : s; });
        const med = (() => { const s = AC.medianSeries(st.fam, st.ind, fips, opts()); return index ? null : s; })();
        const w = 720, ht = 300, mg = { t: 12, r: 14, b: 44, l: 66 }, all = ser.flat().concat(med || []).filter(v => v != null);
        const svg = d3.create("svg").attr("viewBox", `0 0 ${w} ${ht}`).attr("role", "img").attr("aria-label", `${st.ind.label} by period for ${picks.map(f => byFips.get(f).county).join(", ")}. The same values are in the table below.`).style("width", "100%").style("height", "auto").style("color", "currentColor");
        if (all.length) {
          const x = d3.scaleLinear([0, st.fam.steps.length - 1], [mg.l, w - mg.r]), y = d3.scaleLinear(d3.extent(all), [ht - mg.b, mg.t]).nice();
          const nt = Math.min(st.fam.steps.length, 6), ticks = d3.range(nt).map(i => Math.round(i * (st.fam.steps.length - 1) / Math.max(1, nt - 1)));
          svg.append("g").attr("transform", `translate(0,${ht - mg.b})`).call(d3.axisBottom(x).tickValues(ticks).tickFormat(i => st.fam.steps[i].short)).selectAll("text").style("font-size", "10.5px");
          svg.append("g").attr("transform", `translate(${mg.l},0)`).call(d3.axisLeft(y).ticks(6).tickFormat(v => index ? d3.format(",.0f")(v) : fmt(v)));
          const ln = d3.line().defined(d => d != null).x((d, i) => x(i)).y(d => y(d));
          if (med) svg.append("path").attr("fill", "none").attr("stroke", "currentColor").attr("stroke-opacity", .55).attr("stroke-dasharray", "5 4").attr("stroke-width", 1.5).attr("d", ln(med));
          ser.forEach((s, i) => { svg.append("path").attr("fill", "none").attr("stroke", PALETTE[i]).attr("stroke-width", 2.4).attr("stroke-dasharray", DASH[i] || null).attr("d", ln(s)); svg.selectAll(null).data(s.map((v, j) => [v, j]).filter(d => d[0] != null)).join("path").attr("transform", d => `translate(${x(d[1])},${y(d[0])})`).attr("d", d3.symbol().type(SYM[i]).size(34)).attr("fill", PALETTE[i]); });
          svg.append("line").attr("x1", x(st.step)).attr("x2", x(st.step)).attr("y1", mg.t).attr("y2", ht - mg.b).attr("stroke", "#e8590c").attr("stroke-width", 1.2).attr("stroke-dasharray", "2 3");
        }
        out.push(svg.node());
        out.push(h("details", { open: "" }, h("summary", {}, "Values by period (table)"), tbl(["Period", ...picks.map(f => byFips.get(f).county + ", " + byFips.get(f).state), ...(med ? ["Median county"] : [])],
          st.fam.steps.map((s, i) => [s.label, ...ser.map(a => a[i] == null ? "—" : index ? a[i].toFixed(1) : fmt(a[i])), ...(med ? [med[i] == null ? "—" : fmt(med[i])] : [])]))));
      }
      if (picks.length >= 2 || picks.length === 1) {
        const cfx = window.ContextCore.compareFacts({ AC, fam: st.fam, ind: st.ind, fips, status: D.status, step: st.step, opts: opts(), fmt,
          picks: picks.map((f, i) => ({ fp: f, name: byFips.get(f).county + ", " + byFips.get(f).state, v: valueOf(f), s: AC.seriesFor(st.fam, st.ind, f, opts()), st: D.status && D.status[f] })) });
        out.splice(out.length - (picks.length ? 2 : 0), 0, h("div", { class: "atlas-says" }, h("h3", {}, `What the comparison shows (${st.fam.steps[st.step].label})`),
          cfx.lines.length ? h("ul", { class: "tight" }, cfx.lines.map(x => h("li", {}, x))) : null, cfx.notes.length ? h("ul", { class: "tight src" }, cfx.notes.map(x => h("li", {}, x))) : null,
          h("p", { class: "src" }, "Descriptive only. A difference between places does not show why they differ.")));
      }
      cmpBox.replaceChildren(...out.filter(Boolean));
    }

    /* ---------- CSV of exactly what the map shows (blank = no published value; nothing is filled) ---------- */
    csvBtn.addEventListener("click", () => {
      const q = v => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
      const per = st.fam.steps[st.step].label, base = st.ind.type === "change" ? st.fam.steps[st.base].label : "", dollars = st.ind.real ? (st.real ? "real (CPI-U, " + st.fam.steps[st.fam.steps.length - 1].year + " dollars)" : "nominal") : "";
      const head = ["fips", "county", "state", "dataset", "indicator", "period", "change_base_period", "dollars", "value", "margin_of_error_90", "source"];
      const lines = [head.join(",")].concat(rows.map(r => { const v = valueOf(r.fips), mo = AC.moeAt(st.fam, st.ind, r.fips, st.step, opts());
        return [r.fips, r.county, r.state, st.fam.label, st.ind.label, per, base, dollars, v == null ? "" : v, mo == null ? "" : mo, st.fam.source].map(q).join(","); }));
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }));
      a.download = ("map-explorer-" + st.fam.id + "-" + st.ind.key + "-" + per).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/-$/, "") + ".csv"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    });

    /* ---------- wiring ---------- */
    function fillIndicators() { indSel.replaceChildren(...st.fam.indicators.map(i => h("option", { value: i.key }, i.label))); indSel.value = st.ind.key; }
    function fillBase() { baseSel.replaceChildren(...st.fam.steps.slice(0, -1).map((s, i) => h("option", { value: i }, s.label))); baseSel.value = String(st.base); }
    function sync(redraw) {
      const ch = st.ind.type === "change", n = st.fam.steps.length;
      baseWrap.hidden = !ch; realWrap.hidden = !st.ind.real; if (!st.ind.real) { st.real = false; } realCb.checked = st.real;
      if (st.base > n - 2) st.base = 0; if (ch && st.step <= st.base) st.step = Math.min(n - 1, st.base + 1);
      slider.min = String(ch ? st.base + 1 : 0); slider.max = String(n - 1); slider.value = String(st.step); slider.setAttribute("aria-valuetext", st.fam.steps[st.step].label);
      ends.children[0].textContent = st.fam.steps[+slider.min].short; ends.children[1].textContent = st.fam.steps[n - 1].short;
      stepLabel.textContent = st.fam.steps[st.step].label;
      note.replaceChildren(h("b", {}, st.fam.role === "context" ? "Context only. " : ""), st.fam.note + " Source: " + st.fam.source + ".");
      note.className = "note" + (st.fam.role === "context" ? "" : " ok");
      syncHash(); if (redraw !== false) { makeColor(); draw(); renderPanel(); renderCompare(); }
    }
    famSel.value = st.fam.id; fillIndicators(); fillBase();
    famSel.addEventListener("change", () => { stop(); st.fam = fams.find(f => f.id === famSel.value); st.ind = st.fam.indicators[0]; st.base = 0; st.step = st.fam.steps.length - 1; st.real = false; fillIndicators(); fillBase(); sync(); });
    indSel.addEventListener("change", () => { stop(); st.ind = st.fam.indicators.find(i => i.key === indSel.value); st.real = false; sync(); });
    baseSel.addEventListener("change", () => { stop(); st.base = +baseSel.value; sync(); });
    realCb.addEventListener("change", () => { st.real = realCb.checked; sync(); });
    slider.addEventListener("input", () => { stop(); st.step = +slider.value; stepLabel.textContent = st.fam.steps[st.step].label; slider.setAttribute("aria-valuetext", st.fam.steps[st.step].label); syncHash(); draw(); renderPanel(); renderCompare(); });
    spd.addEventListener("change", () => { st.speed = +spd.value; if (st.play) { stop(); start(); } });
    function stop() { if (st.play) { clearInterval(st.play); st.play = null; } playBtn.textContent = "▶ Play"; playBtn.setAttribute("aria-pressed", "false"); }
    function advance() {
      if (document.hidden) return;
      if (st.step >= st.fam.steps.length - 1) { stop(); playBtn.textContent = "↺ Replay"; return; }
      st.step++; slider.value = String(st.step); stepLabel.textContent = st.fam.steps[st.step].label; slider.setAttribute("aria-valuetext", st.fam.steps[st.step].label); syncHash(); draw(); renderPanel();
      if (st.step >= st.fam.steps.length - 1) { clearInterval(st.play); st.play = null; playBtn.textContent = "↺ Replay"; playBtn.setAttribute("aria-pressed", "false"); renderCompare(); }
    }
    function start() { if (st.step >= st.fam.steps.length - 1) { st.step = +slider.min; slider.value = String(st.step); draw(); } playBtn.textContent = "⏸ Pause"; playBtn.setAttribute("aria-pressed", "true"); st.play = setInterval(advance, st.speed); }
    playBtn.addEventListener("click", () => (st.play ? stop() : start()));
    window.__atlas = { state: st };      /* read-only handle for the browser tests */
    sync();
    if (MC.validFips(MC.hashGet(location.hash, "county"))) { st.sel = MC.hashGet(location.hash, "county"); renderPanel(); try { (await ensureMap()).zoomTo(st.sel); } catch (e) { /* map failed; message already shown */ } }
  };
})();
