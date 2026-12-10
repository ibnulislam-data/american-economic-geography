/* History view: employment and wages 2001-2025 (+1990-2000 context), population segments, ACS windows, 2000 long-form context.
 * Reads docs/data/history_summary.json and docs/data/history.json (validated tables exported by pipeline/history_export.py).
 * Rules enforced through window.HC (history_core.js): no growth across the 2000/2001 break; population never chained across vintages;
 * ACS windows compared only with ACS windows; the 2000 long-form has no change calculation. Descriptive only; no causal claims. */
(function () {
  "use strict";
  const HC = window.HC, F = window.F;
  const PAL = ["#b5532a", "#2a9d8f", "#7b5ea7", "#c9971c"];
  let A, H, D, ROWS, BYF, REG;        // AEG helpers, summary, county detail, rows, rows by fips, region by state
  const PICK = []; const subs = []; const redraw = () => subs.forEach(f => f());
  const nameOf = f => { const r = BYF.get(f); return r ? `${r.county}, ${r.state}` : f; };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const regionOf = f => REG[f.slice(0, 2)];
  const nonCT = f => !f.startsWith("09");

  /* ---------- generic line chart (one SVG per call; series are never joined across calls) ---------- */
  function lineChart(o) {
    const d3 = window.d3, m = { t: 14, r: 14, b: 30, l: 60 }, w = o.w || 640, ht = o.h || 300;
    const all = o.series.flatMap(s => s.pts), xs = all.map(p => p.x), ys = all.map(p => p.y).concat(o.hline != null ? [o.hline] : []);
    const x = d3.scaleLinear([o.x0 != null ? o.x0 : d3.min(xs), o.x1 != null ? o.x1 : d3.max(xs)], [m.l, w - m.r]);
    const y = d3.scaleLinear([d3.min(ys), d3.max(ys)], [ht - m.b, m.t]).nice();
    const svg = d3.create("svg").attr("viewBox", `0 0 ${w} ${ht}`).attr("class", "hist-chart").attr("role", "img").attr("aria-label", o.aria).style("font", "12px sans-serif").style("color", "var(--muted)");
    for (const k in (o.data || {})) svg.attr("data-" + k, o.data[k]);
    if (o.shade) svg.append("rect").attr("x", x(o.shade[0])).attr("width", Math.max(0, x(o.shade[1]) - x(o.shade[0]))).attr("y", m.t).attr("height", ht - m.b - m.t).attr("fill", "var(--accent)").attr("opacity", .09).attr("class", "recent-band");
    const xa = d3.axisBottom(x); if (o.xTicks) xa.tickValues(o.xTicks); else xa.ticks(o.ticks || 6); xa.tickFormat(o.xTickFmt || d3.format("d"));
    svg.append("g").attr("transform", `translate(0,${ht - m.b})`).call(xa);
    svg.append("g").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(o.yFmt || (v => v)));
    if (o.hline != null) svg.append("line").attr("x1", m.l).attr("x2", w - m.r).attr("y1", y(o.hline)).attr("y2", y(o.hline)).attr("stroke", "currentColor").attr("stroke-dasharray", "2 3").attr("opacity", .5);
    if (o.ylab) svg.append("text").attr("transform", `translate(12,${ht / 2}) rotate(-90)`).attr("text-anchor", "middle").attr("fill", "currentColor").text(o.ylab);
    const line = d3.line().x(p => x(p.x)).y(p => y(p.y)).defined(p => p.y != null);
    o.series.forEach(s => {
      svg.append("path").datum(s.pts).attr("class", "series").attr("data-label", s.label).attr("d", line).attr("fill", "none").attr("stroke", s.color).attr("stroke-width", s.bold ? 2.6 : 1.8).attr("stroke-dasharray", s.dash || null);
      svg.append("g").selectAll("circle").data(s.pts.filter(p => p.y != null)).join("circle").attr("cx", p => x(p.x)).attr("cy", p => y(p.y)).attr("r", s.pts.length > 14 ? 2.2 : 3.4).attr("fill", s.color)
        .on("mousemove", (ev, p) => A.tip(ev, `<b>${esc(s.label)}</b><br>${esc((o.xFmt || (v => v))(p.x))}: ${esc((o.yFmt || (v => v))(p.y))}`)).on("mouseleave", A.tipHide);
    });
    return svg.node();
  }
  const legend = series => A.h("p", { class: "src" }, ...series.flatMap(s => [A.h("span", { style: `color:${s.color};font-weight:700` }, "▬ "), s.label + "   "]));
  const fmtIdx = v => v.toFixed(0);
  const card = (title, ...kids) => A.h("div", { class: "viz" }, A.h("h3", {}, title), ...kids);
  const badge = (txt, cls) => A.h("span", { class: "badge " + (cls || "") }, txt);
  const row = (...c) => c;
  const pctOrDash = v => v == null ? "—" : F.pct(v);

  /* ---------- shared controls: region filter and county picks ---------- */
  const state = { region: "All" };
  function pickBox() {
    const input = A.h("input", { type: "search", list: "hist-counties", placeholder: "Add a county to compare (up to 4)…", "aria-label": "Add a county to compare" });
    const dl = A.h("datalist", { id: "hist-counties" }, ...ROWS.map(r => A.h("option", { value: `${r.county}, ${r.state}` })));
    const chips = A.h("span", {});
    const sync = () => { chips.replaceChildren(...PICK.map((f, i) => { const b = A.h("button", { type: "button", class: "lnk", "aria-label": "Remove " + nameOf(f) }, "✕"); b.addEventListener("click", () => { PICK.splice(i, 1); redraw(); sync(); });
        return A.h("span", { class: "chip", style: `border-color:${PAL[i]}` }, nameOf(f) + " ", b); })); };
    input.addEventListener("change", () => { const r = ROWS.find(x => `${x.county}, ${x.state}` === input.value); if (r && !PICK.includes(r.fips) && PICK.length < 4) { PICK.push(r.fips); input.value = ""; sync(); redraw(); } });
    const sel = A.h("select", { "aria-label": "Region filter" }, ...["All", "Northeast", "Midwest", "South", "West"].map(r => A.h("option", { value: r }, r === "All" ? "All regions" : r)));
    sel.addEventListener("change", () => { state.region = sel.value; redraw(); });
    return { node: A.h("div", { class: "viz", id: "hist-controls" }, A.h("h3", {}, "Filters and county comparison"), A.h("div", { class: "ctl" }, A.h("label", {}, "Region: ", sel), input, dl, chips),
      A.h("p", { class: "src" }, "Regions and county picks apply to every chart below. Connecticut and counties with documented boundary changes cannot enter the employment panels (see Geographic comparability); they can still be picked for the population and ACS views where data exist."))};
  }
  const regionKeep = () => (f => state.region === "All" || regionOf(f) === state.region);

  /* ---------- employment and wages ---------- */
  function employmentSection() {
    const eh = D.emp_headline, wh = D.wages_headline, es = D.emp_sic_context, ws = D.wages_sic_context, E = H.employment_headline, S0 = H.employment_sic_context;
    const meas = A.h("select", { "aria-label": "Employment measure" }, A.h("option", { value: "emp" }, "Covered employment (jobs)"), A.h("option", { value: "wag" }, "Total annual wages (dollars)"));
    const out1 = A.h("div", {}), out2 = A.h("div", {});
    const build = (block, wblock, sumBlock, base, shade, cls) => {
      const wage = meas.value === "wag", real = wage && A.VIEW.basis === "real", blk = wage ? wblock : block, yrs = blk.years;
      const keep = regionKeep(), fl = Object.keys(blk.values).filter(keep), n = yrs.length;
      let agg = HC.sumSeries(blk.values, fl, n).sums;
      const adj = s => real ? s.map((v, i) => v == null ? v : v / HC.cpiFactor(H.cpi_u_annual_avg, base, yrs[i])) : s;   /* deflate to base-year dollars */
      const series = [{ label: state.region === "All" ? "All stable counties (" + F.int(fl.length) + ")" : state.region + " (" + F.int(fl.length) + " counties)", color: "var(--accent)", bold: true, pts: HC.indexTo(yrs, adj(agg), base).map((v, i) => ({ x: yrs[i], y: v })) }];
      PICK.forEach((f, i) => { const a = blk.values[f]; series.push({ label: nameOf(f), color: PAL[i], pts: a ? HC.indexTo(yrs, adj(a), base).map((v, k) => ({ x: yrs[k], y: v })) : [] }); });
      const missingPicks = PICK.filter(f => !blk.values[f]);
      const svg = lineChart({ series, x0: yrs[0], x1: yrs[n - 1], hline: 100, yFmt: fmtIdx, ylab: `${wage ? "Total wages" : "Jobs"}, ${base} = 100`, shade, ticks: 6, aria: `${wage ? "Total wages" : "Employment"} indexed to ${base}=100, ${yrs[0]}–${yrs[n - 1]}, ${cls} classification`, data: { block: cls.toLowerCase() } });
      const s0 = series[0].pts, a0 = s0[0] && s0[0].y, a1 = s0[s0.length - 1] && s0[s0.length - 1].y, chgTxt = (a0 != null && a1 != null) ? `${a1 >= a0 ? "up" : "down"} ${Math.abs(a1 - a0).toFixed(1)}%` : null;
      const pl = A.plainBox({ what: `Lines show how ${wage ? "total wages paid" : "the number of jobs"} changed year by year. Every line starts at 100 in ${base}, so a line at 120 means 20% more than in ${base} and a line at 90 means 10% less.`,
        measures: wage ? `Total wages are all pay (in dollars) that employers in the counties reported to unemployment insurance (BLS QCEW).${real ? " Here they are adjusted for inflation to " + base + " dollars." : " They are in nominal dollars, so part of any rise reflects higher prices."}` : "Jobs are the average number of workers at businesses covered by unemployment insurance (BLS QCEW). Self-employed people and some government and farm jobs are not counted.",
        finding: chgTxt ? `For the thick line (${series[0].label}), ${wage ? "total wages" : "covered jobs"} in ${yrs[n - 1]} were ${chgTxt.replace(/^(up|down) /, "")} ${a1 >= a0 ? "higher" : "lower"} than in ${yrs[0]}. ${cls === "SIC" ? "This 1990\u20132000 series uses an older industry classification and cannot be joined to the 2001\u20132025 series." : ""}`.trim() : "",
        why: "It shows whether the places in this group were, over a long run, adding or losing jobs and payroll. It describes what happened, not why." });
      return [svg, legend(series), pl, missingPicks.length ? A.h("div", { class: "note" }, "Not in this panel (excluded because of a Connecticut or boundary-change status, or no observation): " + missingPicks.map(nameOf).join("; ") + ".") : null,
        A.h("p", { class: "src" }, `${sumBlock.classification} classification; ${sumBlock.role}. Source: ${sumBlock.source}. ${sumBlock.geography}. Missing values in this panel: ${F.int(sumBlock.missing_cells)} (none are filled). ${wage ? (real ? "Wages are deflated to " + base + " dollars with annual-average CPI-U (national index; single factor for all counties)." : "Wages are nominal dollars; they include general price growth.") : ""}`)];
    };
    const draw = () => {
      out1.replaceChildren(...build(eh, wh, E, 2001, [2019, 2025], "NAICS").filter(Boolean));
      out2.replaceChildren(...build(es, ws, S0, 1990, null, "SIC").filter(Boolean));
    };
    meas.addEventListener("change", draw); A.onView(draw); subs.push(draw); draw();
    const r = H.recent_2019_2025, e = H.employment_headline, i01 = 0, i19 = e.years.indexOf(2019), last = e.years.length - 1;
    const sicG = HC.growth(es, HC.sumSeries(es.values, Object.keys(es.values), es.years.length).sums, 1990, 2000);
    const sicGw = HC.growth(ws, HC.sumSeries(ws.values, Object.keys(ws.values), ws.years.length).sums, 1990, 2000);
    const q = H.qcew_break, f = HC.cpiFactor(H.cpi_u_annual_avg, 2001, 2025);
    const headG = HC.pct(e.employment[0], e.employment[last]), wageG = HC.pct(e.wages_nominal[0], e.wages_nominal[last]);
    return A.h("section", { id: "employment" },
      A.h("h2", {}, "Employment and wages"),
      A.h("div", { class: "note ok" }, A.h("b", {}, "Headline series: 2001–2025 (NAICS). "), `Across ${F.int(E.n_counties)} counties with stable codes and boundaries and an observation in every year, covered employment changed ${F.pct(headG)} from 2001 to 2025 and ${F.pct(r.employment_pct)} from 2019 to 2025 (BLS QCEW annual averages). Total wages changed ${F.pct(wageG)} (2001–2025) and ${F.pct(r.wages_nominal_pct)} (2019–2025) in nominal dollars; adjusted with CPI-U they changed ${F.pct(HC.toReal(wageG, f))} and ${F.pct(r.wages_real_pct)}. These are descriptive totals for the stable-county panel, not national employment, and say nothing about causes.`),
      card("How did jobs and wages change from 2001 to 2025?", A.h("div", { class: "ctl" }, A.h("label", {}, "Measure: ", meas), badge("NAICS 2001–2025", "ok"), badge("2019–2025 shaded = recent developments")), out1),
      A.h("h3", {}, "Why 2000 is shown separately"),
      A.h("div", { class: "note" }, `QCEW changed from SIC to NAICS industry classification in 2001, so growth across 2000→2001 is not calculated anywhere on this site. As an indicator of how large the break could be: the gap between QCEW and BLS Current Employment Statistics national employment growth was ${q.break_year_gap_pp.toFixed(2)} percentage points in 2001, versus a typical year-to-year spread of ${q.other_years_sd_pp.toFixed(2)} (rank ${q.rank_abs_among_years} of ${q.n_years} years), so no large all-industries level break is evident nationally. County-level change in 2001 (median ${F.pct(q.median_county_employment_growth["2001"])} vs ${F.pct(q.median_county_employment_growth["2000"])} in 2000) coincides with the 2001 recession and cannot be separated from any classification effect. See analysis/QCEW_BREAK_2000_2001.md.`),
      card("Earlier context: how did jobs and wages change from 1990 to 2000? (older industry classification, shown separately)", A.h("div", { class: "ctl" }, badge("SIC 1990–2000 — not joined to the series above", "warn")), out2,
        A.h("p", { class: "src" }, `Within this SIC period, employment of the ${F.int(S0.n_counties)}-county stable panel changed ${F.pct(sicG)} and nominal wages ${F.pct(sicGw)} from 1990 to 2000. These figures are not comparable in level or growth with the 2001–2025 series.`)));
  }
  function wageMapSpecs() {
    const kk = ["h_emp_0125", "h_emp_1925", "h_wag_0125", "h_wag_1925"];
    return [{ key: "h_emp_0125", label: "Covered employment change, 2001–2025 (%, QCEW, stable counties)", fmt: "pct", mode: "div" },
      { key: "h_emp_1925", label: "Covered employment change, 2019–2025 (%, QCEW) — recent developments", fmt: "pct", mode: "div" },
      { key: "h_wag_0125", real: "h_wag_0125_real", label: "Total wage change, 2001–2025 (%, nominal)", labelReal: "Total wage change, 2001–2025 (%, real, CPI-U)", fmt: "pct", mode: "div" },
      { key: "h_wag_1925", real: "h_wag_1925_real", label: "Total wage change, 2019–2025 (%, nominal) — recent developments", labelReal: "Total wage change, 2019–2025 (%, real, CPI-U) — recent developments", fmt: "pct", mode: "div" }];
  }

  /* ---------- population (three separate segments) ---------- */
  function populationSection() {
    const segs = H.population_segments, out = A.h("div", { class: "segs" }), tbl = A.h("div", {});
    const draw = () => {
      const keep = regionKeep(), panels = segs.map((s, si) => {
        const vals = D.pop_segments[s.id].values, fl = Object.keys(vals).filter(f => keep(f) && (state.region !== "All" ? true : true));
        let agg = state.region === "All" ? s.national_total : HC.sumSeries(vals, fl, s.points.length).sums;
        const chg = a => a.map(v => v == null ? null : (v / a[0] - 1) * 100);
        const series = [{ label: state.region === "All" ? "United States (all counties of this vintage)" : state.region, color: "var(--accent)", bold: true, pts: chg(agg).map((v, i) => ({ x: HC.pointX(s.points[i]), y: v })) }];
        PICK.forEach((f, i) => { const a = vals[f]; if (a) series.push({ label: nameOf(f), color: PAL[i], pts: chg(a).map((v, k) => ({ x: HC.pointX(s.points[k]), y: v })) }); });
        const svg = lineChart({ series, w: 300, h: 250, yFmt: v => v.toFixed(0) + "%", ylab: "% change from segment start", ticks: 4, hline: 0, aria: `${s.label}: population change from segment start`, data: { seg: s.id }, xFmt: v => v.toFixed(2) });
        return A.h("div", { class: "seg" }, A.h("h4", {}, s.label), svg, A.h("p", { class: "src" }, `${s.period}. Vintage: ${s.vintage}. ${s.n_counties.toLocaleString("en-US")} counties; missing values ${s.missing_cells}.`));
      });
      out.replaceChildren(...panels);
      const trs = [["United States", ...segs.map(s => pctOrDash(HC.segmentChange(s, s.national_total)))]].concat(PICK.map(f => [nameOf(f), ...segs.map(s => { const a = D.pop_segments[s.id].values[f]; return a ? pctOrDash(HC.segmentChange(s, a)) : "n/a (different geography)"; })]));
      tbl.replaceChildren(A.table(["Area", ...segs.map(s => s.label.replace("–", "–") + " (" + s.start.split(", ")[0].replace(" 1", "") + "→" + s.end.split(", ")[0].replace(" 1", "") + ")")], trs),
        A.h("p", { class: "src" }, "Each cell is a change inside one segment only. The three spans differ (10 years July→July; 10 years April→April; 5.25 years April→July), and the segments come from different estimate vintages, so the cells are not added, chained or annualized into a continuous trend."));
    };
    subs.push(draw); draw();
    const mx = Math.max(...segs.flatMap(s => [s.components.natural, s.components.international, s.components.residual].map(v => Math.abs(v / s.components.start_total * 100))));
    const comp = A.h("div", { class: "segs" }, ...segs.map(s => { const c = s.components, st = c.start_total, items = [["Natural change", c.natural], ["International migration", c.international], ["Census residual", c.residual]];
      return A.h("div", { class: "seg" }, A.h("h4", {}, s.label), A.h("div", { class: "bars", style: "grid-template-columns:minmax(90px,45%) 1fr auto" }, ...items.flatMap(([n, v]) => [A.h("span", {}, n), A.h("span", {}, A.h("div", { class: "bar" + (v < 0 ? " neg" : ""), style: `width:${Math.abs(v) / st * 100 / mx * 100}%` })), A.h("span", { class: "n" }, F.pct(v / st * 100, 2))])),
        A.h("p", { class: "src" }, `Cumulative, ${c.start_label} to July 1, ${c.through_july_1}, as % of that start. Vintage: ${c.vintage}. Domestic migration nets to ${F.int(c.domestic || 0)} nationally (it moves people between counties). Identity gap: ${F.int(c.identity_gap)}. ${c.note}`)); }));
    const r = H.recent_2019_2025;
    return A.h("section", { id: "population" }, A.h("h2", {}, "Population: separate census-anchored segments"),
      A.h("div", { class: "note ok" }, `Population change from the April 2020 estimates base to July 1, 2025 is ${F.pct(r.population_pct_apr2020_to_jul2025)} in the Vintage 2025 estimates (recent developments). Earlier decades come from different estimate vintages and are shown as separate panels.`),
      A.h("div", { class: "note" }, H.population_segment_rule + " No continuous 2010–2025 trend is drawn or implied."),
      card("How did population change inside each estimate period?", A.h("p", { class: "src" }, "Dark line: all counties of that vintage (or the selected region); coloured lines: counties picked above. Each panel starts at 0% at its own segment start."), out, tbl),
      A.plainBox({ what: "Three small charts, one for each period the Census Bureau estimated population for. Every line starts at 0% at the start of its own period.",
        measures: "Percent change in the number of people living in an area since the start of that period. The three periods come from different Census estimate releases (vintages), so they are kept apart and are never joined into one line.",
        finding: "Inside each period, the U.S. population changed by " + segs.map(s => `${pctOrDash(HC.segmentChange(s, s.national_total))} (${s.label})`).join("; ") + ". The periods have different lengths, so these numbers should not be compared directly.",
        why: "It shows how fast the country, a region or a chosen county grew within each period." }),
      card("Which components made up the population change in each period?", comp),
      A.plainBox({ what: "Bars show the components of national population change inside each period: births minus deaths (natural change), people moving in from abroad (international migration), and the Census residual.", measures: "Each bar is a share of the population at the start of the period. The residual is the part of the change the Census Bureau's estimates cannot assign to births, deaths or migration. Moves between U.S. counties cancel out nationally.",
        finding: segs.map(s => { const c = s.components, st = c.start_total, pc = v => (v / st * 100).toFixed(1) + "%"; return `${s.label}: natural change ${pc(c.natural)}, international migration ${pc(c.international)}, residual ${pc(c.residual)}`; }).join(". ") + ".",
        why: "It separates growth recorded as births minus deaths, as international migration, and as statistical adjustment. It describes the estimates; it does not explain them." }));
  }
  function popMapSpecs() {
    return H.population_segments.map(s => ({ key: "h_pop_" + s.id, label: `Population change within segment: ${s.label} (%, ${s.start.split(", ").slice(0, 2).join(", ")} → ${s.end.split(", ").slice(0, 2).join(", ")})`, fmt: "pct", mode: "div" }));
  }

  /* ---------- income and housing (ACS windows) ---------- */
  const ACSV = [["med_income", "Median household income", "usd"], ["med_home_value", "Median home value", "usd"], ["med_rent", "Median gross rent (monthly)", "usd"]];
  function acsSection() {
    const ac = D.acs, hs = H.acs_windows, host = A.h("div", { class: "segs" }), sigT = A.h("div", {});
    const wlab = ac.windows.map(w => w.replace("-", "–"));
    const draw = () => {
      const real = A.VIEW.basis === "real", last = ac.end_years.length - 1;
      host.replaceChildren(...ACSV.map(([k, label, fmt]) => {
        const f = i => real ? HC.cpiFactor(H.cpi_u_annual_avg, ac.end_years[i], ac.end_years[last]) : 1;
        const series = [{ label: "Median county (county-weighted)", color: "var(--accent)", bold: true, pts: hs.median_county[k].map((v, i) => ({ x: i, y: v == null ? null : v * f(i) })) }];
        PICK.forEach((fp, pi) => { const r = ac.values[fp]; if (r) series.push({ label: nameOf(fp), color: PAL[pi], pts: r[k].map((v, i) => ({ x: i, y: v == null ? null : v * f(i) })) }); });
        const svg = lineChart({ series, w: 300, h: 250, x0: 0, x1: ac.windows.length - 1, xTicks: ac.windows.map((_, i) => i), xTickFmt: i => wlab[i].slice(2, 4) + "\u2013" + wlab[i].slice(-2), yFmt: v => "$" + Math.round(v).toLocaleString("en-US"), xFmt: v => wlab[v] || v, aria: `${label} by ACS 5-year window`, data: { acs: k } });
        const picked = PICK.filter(fp => ac.values[fp]).map(fp => { const r = ac.values[fp]; return `${nameOf(fp)}: ` + r[k].map((v, i) => v == null ? "—" : "$" + Math.round(v).toLocaleString("en-US") + " ± " + (r[k + "_moe"][i] == null ? "n/a" : "$" + Math.round(r[k + "_moe"][i]).toLocaleString("en-US"))).join(" | "); });
        return A.h("div", { class: "seg" }, A.h("h4", {}, label), svg, A.h("p", { class: "src" }, real ? `Real: each window deflated to ${ac.end_years[last]} dollars (CPI-U annual averages). ` : "Nominal: each window in the dollars of its own final year. ", `Margins of error are 90% (shown for picked counties: ${picked.length ? picked.join("; ") : "pick a county above"}).`));
      }));
      const rows = [];
      ACSV.forEach(([k, label]) => { for (let i = 0; i < ac.windows.length - 1; i++) { let n = 0, s = 0, m = 0; for (const f in ac.values) { const c = HC.acsChange(ac, ac.values[f], k, i, i + 1, { real: true, cpi: H.cpi_u_annual_avg }); if (c.change == null) { m++; continue; } if (c.significant == null) continue; n++; s += c.significant; }
        rows.push([label, `${wlab[i]} → ${wlab[i + 1]}`, F.int(n), n ? F.share(s / n) : "—", F.int(m)]); } });
      sigT.replaceChildren(A.table(["Measure", "Windows compared (non-overlapping)", "Testable counties", "Real change larger than combined 90% margins", "Counties with no value"], rows),
        A.h("p", { class: "src" }, "A change is flagged only when the real-dollar difference exceeds the square root of the sum of the squared 90% margins of error (Census method). Overlapping windows are never compared. Counties missing a value or a margin are counted, not filled."));
    };
    A.onView(draw); subs.push(draw); draw();
    const m = hs.median_county, c0 = H.census2000_context;
    return A.h("section", { id: "income-housing" }, A.h("h2", {}, "Income and housing: ACS 5-year windows"),
      A.h("div", { class: "note ok" }, A.h("b", {}, "Main basis: ACS 5-year estimates, "), `four non-overlapping windows (${wlab.join(", ")}), ${F.int(hs.n_counties)} counties. Median county median household income: ${m.med_income.map(v => F.usd(v)).join(" → ")} (nominal, each window in its own final-year dollars). 2015–19 → 2020–24 is the recent comparison. Values are pooled 5-year samples with margins of error; they are not annual observations.`),
      card("How did typical income, home values and rents change across four time windows?", A.h("p", { class: "src" }, "Dark line: median county; coloured lines: counties picked above. Use the “Dollars” toggle at the top of the page for real (CPI-U adjusted) values."), host),
      A.plainBox({ what: "Three small charts, one each for median household income, median home value and median monthly rent. The thick line is the median county: half of counties are above it and half below. Coloured lines are counties you picked.",
        measures: "Each point is one ACS 5-year window (for example 2020\u20132024), not a single year. The four windows do not overlap. Figures are in the dollars of their own time unless you switch the Dollars toggle to inflation-adjusted.",
        finding: ACSV.map(([k, label]) => { const a = m[k], f0 = a[0], f1 = a[a.length - 1]; return f0 != null && f1 != null ? `${label}: the median county went from $${Math.round(f0).toLocaleString("en-US")} (${wlab[0]}) to $${Math.round(f1).toLocaleString("en-US")} (${wlab[wlab.length - 1]}) in nominal dollars` : null; }).filter(Boolean).join("; ") + ". Nominal dollars include the effect of rising prices.",
        why: "Income, home values and rents together show how much households earn and how much housing costs them." }),
      card("Are the changes bigger than the uncertainty? (margins of error)", sigT),
      A.h("h3", {}, "Separate historical context: 2000 Census long-form"),
      A.h("div", { class: "note" }, A.h("b", {}, "Not comparable with ACS. "), `The 2000 long-form reports calendar-1999 household income and April 2000 housing values and rents from a different survey design (the ${F.int(c0.n_counties)}-county table below is values only). No growth rate between 2000 and any ACS window is calculated on this site. Median county values, for reference only: income ${F.usd(c0.median_county.med_hh_income_1999)} (1999), home value ${F.usd(c0.median_county.med_home_value_2000)}, gross rent ${F.usd(c0.median_county.med_gross_rent_2000)} (2000).`));
  }
  function acsMapSpecs() {
    const ac = D.acs, out = [], wl = i => ac.windows[i].replace("-", "–");
    ACSV.forEach(([k, label]) => { for (let i = 0; i < ac.windows.length - 1; i++) { const t = `${wl(i)} → ${wl(i + 1)}`, rec = i === ac.windows.length - 2 ? " — recent developments" : "", id = `h_${k}_${i}`;
      out.push({ key: id, real: id + "_real", sig: id + "_sig", moe: null, label: `${label}: change ${t} (%, nominal)${rec}`, labelReal: `${label}: change ${t} (%, real, CPI-U)${rec}`, fmt: "pct", mode: "div" }); } });
    return out;
  }
  const ctxMapSpecs = () => [{ key: "h_sf3_inc", label: "2000 Census long-form: median household income, 1999 ($) — context only, not comparable with ACS", fmt: "usd", mode: "seq" },
    { key: "h_sf3_val", label: "2000 Census long-form: median home value ($) — context only", fmt: "usd", mode: "seq" }, { key: "h_sf3_rent", label: "2000 Census long-form: median gross rent ($) — context only", fmt: "usd", mode: "seq" }];

  /* ---------- derived county fields for maps ---------- */
  function enrichRows() {
    const e = D.emp_headline, w = D.wages_headline, ac = D.acs, cpi = H.cpi_u_annual_avg, i19 = e.years.indexOf(2019), L = e.years.length - 1;
    const f0125 = HC.cpiFactor(cpi, 2001, 2025), f1925 = HC.cpiFactor(cpi, 2019, 2025);
    return ROWS.map(r => {
      const o = { ...r }, ev = e.values[r.fips], wv = w.values[r.fips];
      if (ev) { o.h_emp_0125 = HC.pct(ev[0], ev[L]); o.h_emp_1925 = HC.pct(ev[i19], ev[L]); }
      if (wv) { o.h_wag_0125 = HC.pct(wv[0], wv[L]); o.h_wag_1925 = HC.pct(wv[i19], wv[L]); o.h_wag_0125_real = HC.toReal(o.h_wag_0125, f0125); o.h_wag_1925_real = HC.toReal(o.h_wag_1925, f1925); }
      H.population_segments.forEach(s => { const a = D.pop_segments[s.id].values[r.fips]; if (a) o["h_pop_" + s.id] = HC.segmentChange(s, a); });
      const rec = ac.values[r.fips];
      if (rec) ACSV.forEach(([k]) => { for (let i = 0; i < ac.windows.length - 1; i++) { const id = `h_${k}_${i}`, n = HC.acsChange(ac, rec, k, i, i + 1), rl = HC.acsChange(ac, rec, k, i, i + 1, { real: true, cpi }); o[id] = n.change; o[id + "_real"] = rl.change; o[id + "_sig"] = rl.significant; } });
      const c = D.census2000_context.values[r.fips]; if (c) { o.h_sf3_inc = c[0]; o.h_sf3_val = c[1]; o.h_sf3_rent = c[2]; }
      return o;
    });
  }

  /* ---------- county record (also used by the explorer detail) ---------- */
  function countyBlock(fips, HH, DD) {
    H = H || HH; D = D || DD;
    const st = (D.status || {})[fips] || (fips.startsWith("09") ? "not_comparable_connecticut" : "stable_fips_no_documented_change");
    const secs = [], e = D.emp_headline, w = D.wages_headline, ev = e.values[fips], wv = w.values[fips], cpi = H.cpi_u_annual_avg;
    if (ev && wv) { const i19 = e.years.indexOf(2019), L = e.years.length - 1, g1 = HC.pct(wv[0], wv[L]), g2 = HC.pct(wv[i19], wv[L]);
      secs.push(["Jobs and wages, 2001–2025 (QCEW, NAICS — headline)", [["Covered employment 2001 → 2019 → 2025", [ev[0], ev[i19], ev[L]].map(v => v == null ? "—" : F.int(v)).join(" → ")], ["Employment change 2001–2025 / 2019–2025", `${pctOrDash(HC.pct(ev[0], ev[L]))} / ${pctOrDash(HC.pct(ev[i19], ev[L]))}`],
        ["Total wages change 2001–2025, nominal / real", `${pctOrDash(g1)} / ${pctOrDash(HC.toReal(g1, HC.cpiFactor(cpi, 2001, 2025)))}`], ["Total wages change 2019–2025, nominal / real", `${pctOrDash(g2)} / ${pctOrDash(HC.toReal(g2, HC.cpiFactor(cpi, 2019, 2025)))}`]]]); }
    const es = D.emp_sic_context.values[fips], ws = D.wages_sic_context.values[fips];
    if (es) secs.push(["Jobs, 1990–2000 (QCEW, SIC — supplementary, separate)", [["Covered employment 1990 → 2000", `${F.int(es[0])} → ${F.int(es[es.length - 1])}`], ["Change within the SIC period", pctOrDash(HC.pct(es[0], es[es.length - 1]))], ["Note", "Not comparable with the 2001–2025 series; no growth across 2000→2001."]]]);
    const pr = H.population_segments.map(s => { const a = D.pop_segments[s.id].values[fips]; return [s.label, a ? `${F.int(a[0])} → ${F.int(a[a.length - 1])} (${pctOrDash(HC.segmentChange(s, a))})` : "n/a (county not in this vintage's geography)"]; });
    secs.push(["Population, by segment (never chained)", pr]);
    const ac = D.acs, ar = ac.values[fips];
    if (ar) secs.push(["Income and housing, ACS 5-year (± 90% margin of error)", ACSV.map(([k, label]) => [label, ar[k].map((v, i) => v == null ? "—" : "$" + Math.round(v).toLocaleString("en-US") + " ± " + (ar[k + "_moe"][i] == null ? "n/a" : "$" + Math.round(ar[k + "_moe"][i]).toLocaleString("en-US"))).join(" | ")]).concat([["Windows", ac.windows.join(" | ")]]).concat(ACSV.map(([k, label]) => { const c = HC.acsChange(ac, ar, k, ac.windows.length - 2, ac.windows.length - 1, { real: true, cpi }); return [`${label}, ${ac.windows[ac.windows.length - 2]} → ${ac.windows[ac.windows.length - 1]}, real`, `${pctOrDash(c.change)}; significant at 90%: ${c.significant == null ? "not testable" : c.significant ? "yes" : "no"}`]; }))]);
    const sf = HC.longFormRow(D.census2000_context, fips);
    if (sf) secs.push(["2000 Census long-form (separate context — not comparable with ACS)", [["Median household income (1999)", sf.med_hh_income_1999 == null ? "—" : F.usd(sf.med_hh_income_1999)], ["Median home value (2000)", sf.med_home_value_2000 == null ? "—" : F.usd(sf.med_home_value_2000)], ["Median gross rent (2000)", sf.med_gross_rent_2000 == null ? "—" : F.usd(sf.med_gross_rent_2000)]]]);
    return A.h("div", { class: "hist-record" }, A.h("h4", {}, "Historical record (validated tables)"), ...secs.flatMap(([t, rows]) => [A.h("h4", {}, t), A.table(["Measure", "Value"], rows)]),
      A.h("div", { class: "note" }, HC.STATUS_TEXT[st] || st));
  }

  /* ---------- geography and sources ---------- */
  function geographySection() {
    const g = H.geography, c = g.status_counts_fips;
    return A.h("section", { id: "geography" }, A.h("h2", {}, "Geographic comparability"),
      A.h("p", {}, `County-year comparability was assessed for every code that appears in QCEW from 1990 to 2025. ${F.int(g.stable_panel_2001_2025)} counties have stable codes, no documented boundary change and an observation in every year 2001–2025; only these enter the employment panels. Connecticut (${c.not_comparable_connecticut} codes) is not comparable and no planning-region data are allocated to former counties.`),
      A.table(["Event", "Effective", "Status", "Source"], g.events.map(e => [e.id, String(e.effective), e.status.replace(/_/g, " "), A.h("a", { href: e.source }, "Census / Federal Register / NCHS")])),
      A.h("p", { class: "src" }, "Where an event changes only a name or code (Oglala Lakota, Kusilvak) the area is unchanged, but series are still not linked automatically. Puerto Rico appears in QCEW and ACS but not in the Census county population files used here."));
  }
  function sourcesSection() {
    const names = { "qcew_headline_2001_2025.csv": "Employment and wages, headline (NAICS 2001–2025)", "qcew_context_1990_2000_sic.csv": "Employment and wages, supplementary (SIC 1990–2000)", "pop_2000_2010_intercensal.csv": "Population, 2000–2010 intercensal", "pop_2010_2020_intercensal.csv": "Population, 2010–2020 intercensal",
      "pop_2020_2025_vintage2025.csv": "Population, Vintage 2025", "pop_components_2000_2010_evaluation.csv.gz": "Components, 2000–2010 evaluation vintage", "pop_2010_2020_vintage2020.csv.gz": "Components, Vintage 2020", "acs5_windows.csv": "ACS 5-year windows (with margins of error)", "census2000_sf3_context.csv": "2000 Census long-form (context)" };
    const rows = Object.entries(H.tables).filter(([k]) => names[k]).map(([k, v]) => [names[k], v.period || v.role || v.classification || "", F.int(v.rows), F.int(v.n_counties), v.missing_values != null ? F.int(v.missing_values) : (v.missing_employment != null ? F.int(v.missing_employment) : (v.missing_by_column ? Object.entries(v.missing_by_column).map(([a, b]) => `${a}: ${b}`).join("; ") : "—"))]);
    return A.h("section", { id: "sources" }, A.h("h2", {}, "Sources, vintages and coverage"), A.table(["Table", "Period / role", "Rows", "Counties", "Missing values"], rows),
      A.h("p", { class: "src" }, "Machine-readable record: data/historical/SOURCES_COVERAGE.json. Not extended historically: business establishments and the growth/cost typology (not validated for these periods). Everything above is descriptive; associations are not causal."));
  }

  /* ---------- page ---------- */
  function recentTiles() {
    const r = H.recent_2019_2025, ac = H.acs_windows, L = ac.windows.length - 1;
    const s = (b, t) => A.h("div", { class: "stat" }, A.h("b", {}, b), A.h("span", {}, t));
    return A.h("div", { class: "stats" }, s(F.pct(r.employment_pct), "covered employment, 2019→2025 (QCEW, stable counties)"), s(F.pct(r.wages_real_pct), "total wages, real (CPI-U), 2019→2025"),
      s(F.pct(r.population_pct_apr2020_to_jul2025), "population, April 2020 base → July 2025 (Vintage 2025)"), s(F.pct((ac.median_county.med_income[L] / ac.median_county.med_income[L - 1] - 1) * 100), "change in median-county median household income, 2015–19 → 2020–24 (nominal)"));
  }
  async function renderHistory(ctx, aeg) {
    A = aeg; const m = document.querySelector("#main"); H = ctx.hist;
    if (!H) { m.append(A.h("div", { class: "note" }, "The historical data files (docs/data/history_summary.json) are not in this build. Run python pipeline/history_export.py.")); return; }
    m.append(A.h("div", { class: "kicker" }, "Long-run view"), A.h("h1", {}, "History: 2000–2025 and 1990s context"), A.h("p", { class: "lede" }, "How employment, population, income and housing changed across counties, with every source, vintage and break shown rather than smoothed over."));
    m.append(A.h("div", { class: "grid" },
      A.h("div", { class: "card" }, A.h("small", {}, "Headline period"), A.h("div", { class: "card-h" }, "2000–2025"), A.h("p", {}, "Employment and wages 2001–2025 (NAICS); population in separate Census segments; income and housing in ACS 5-year windows.")),
      A.h("div", { class: "card" }, A.h("small", {}, "Recent developments"), A.h("div", { class: "card-h" }, "2019–2025"), A.h("p", {}, "Highlighted on every employment chart and in the tiles below.")),
      A.h("div", { class: "card" }, A.h("small", {}, "Supplementary context"), A.h("div", { class: "card-h" }, "1990–2000"), A.h("p", {}, "Older classification (SIC) and different geography; always shown in its own panel, never joined to the headline series."))));
    m.append(A.h("h2", {}, "Recent developments, 2019–2025"), recentTiles(), A.h("p", { class: "src" }, "Each tile is computed from a different source and window; see the source note under the matching section. " + (H.recent_2019_2025.caveat_2025_cpi || "")));
    m.append(A.h("div", { class: "note" }, "Loading county detail…")); const loading = m.lastChild;
    try { D = await A.loadHistory(); } catch (e) { loading.textContent = "County detail could not be loaded: " + e.message; return; }
    loading.remove();
    ROWS = ctx.rows; BYF = new Map(ROWS.map(r => [r.fips, r])); REG = {}; ROWS.forEach(r => { REG[r.fips.slice(0, 2)] = r.region; }); ["09"].forEach(k => { REG[k] = "Northeast"; });
    const dol = A.h("div", { class: "viz" }, A.h("h3", {}, "Dollar basis and significance"), A.h("div", { class: "ctl" }, A.h("b", {}, "Dollars:"), ...[["nominal", "Nominal (default)"], ["real", "Real (CPI-U adjusted)"]].map(([v, t]) => { const i = A.h("input", { type: "radio", name: "basis", value: v }); i.checked = A.VIEW.basis === v; i.addEventListener("change", () => A.setView({ basis: v })); return A.h("label", {}, i, " " + t); }),
      (() => { const c = A.h("input", { type: "checkbox", id: "hist-sig" }); c.addEventListener("change", () => A.setView({ sig: c.checked })); A.onView(() => { c.checked = A.VIEW.sig; c.disabled = A.VIEW.basis !== "real"; }); c.disabled = A.VIEW.basis !== "real"; return A.h("label", {}, c, " Income/housing maps: show only significant changes (real, 90%)"); })()),
      A.h("p", { class: "src" }, "Applies to wage and ACS views. Nominal is the default. CPI-U is a national index applied uniformly to every county."));
    m.append(pickBox().node, dol);
    m.append(employmentSection());
    const rows = enrichRows();
    m.append(A.h("h3", {}, "County map: employment and wages"), A.mapViz(rows, wageMapSpecs(), ctx.S, {}));
    m.append(populationSection()); m.append(A.h("h3", {}, "County map: population change inside each segment"), A.mapViz(rows, popMapSpecs(), ctx.S, {}));
    m.append(acsSection()); m.append(A.h("h3", {}, "County map: ACS window changes"), A.mapViz(rows, acsMapSpecs(), ctx.S, {}));
    m.append(A.h("h3", {}, "County map: 2000 Census long-form values (context only; no change)"), A.mapViz(rows, ctxMapSpecs(), ctx.S, {}));
    const rec = A.h("div", { class: "viz", id: "hist-record", "aria-live": "polite" }); const drawRec = () => rec.replaceChildren(A.h("h3", {}, "County comparison: historical record"), ...(PICK.length ? PICK.map(f => A.h("div", {}, A.h("h4", {}, nameOf(f)), countyBlock(f))) : [A.h("p", { class: "src" }, "Pick up to four counties above to compare their full historical record.")]));
    subs.push(drawRec); drawRec(); m.append(rec);
    m.append(geographySection(), sourcesSection());
    m.append(A.h("h2", {}, "Limitations"), A.h("ul", { class: "tight" }, ["Employment panels cover stable-code counties only (Connecticut and boundary-changed counties are excluded), and county sums do not equal national employment (unallocated QCEW rows start in 2001).",
      "The 2000/2001 classification break cannot be bridged; the break indicators above are approximate.", "Population segments are different Census vintages with different spans; the Vintage 2025 base is not the 2020 Census count (differences of up to 4,728 persons in a county).",
      "ACS values are pooled 5-year samples with margins of error; many county changes are not statistically distinguishable from zero.", "The 2000 long-form values are shown only as context. All findings are descriptive and do not establish causes."].map(t => A.h("li", {}, t))));
  }
  function historyChapterNote(ctx, slug, aeg) {
    A = aeg; const H0 = ctx.hist; if (!H0) return null; H = H0;
    const link = A.h("a", { href: A.BASE + "history.html" }, "Open the History view"), r = H0.recent_2019_2025, segs = H0.population_segments, e = H0.employment_headline, ac = H0.acs_windows;
    let txt = null;
    if (slug === "population-migration") txt = `Longer record: population change inside each Census estimate segment was ${segs.map(s => `${F.pct(s.change_within_segment_pct)} (${s.label})`).join(", ")}. The three segments come from different vintages and spans, so they are shown side by side and not joined into one trend.`;
    if (slug === "employment") txt = `Longer record: across ${F.int(e.n_counties)} stable-code counties, covered employment changed ${F.pct(HC.pct(e.employment[0], e.employment[e.employment.length - 1]))} from 2001 to 2025 (NAICS) and ${F.pct(r.employment_pct)} from 2019 to 2025. 1990–2000 uses a different classification (SIC) and is shown separately; no growth rate is calculated across 2000→2001.`;
    if (slug === "housing-affordability") txt = `Longer record: median-county median household income by ACS window was ${ac.median_county.med_income.map(v => F.usd(v)).join(" → ")} (nominal, each window in its own final-year dollars). The 2000 Census long-form is shown separately and is not a comparable baseline.`;
    return txt ? A.h("div", { class: "note ok" }, A.h("b", {}, "Historical context. "), txt + " ", link, ".") : null;
  }
  window.renderHistory = renderHistory; window.historyCountyBlock = (fips, aeg, HH, DD) => { A = aeg; return countyBlock(fips, HH, DD); }; window.historyChapterNote = historyChapterNote;
})();
