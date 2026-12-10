/* Pure logic for the Map Explorer page (no DOM, no D3): unit-tested in Node (tests/test_atlas_core.py).
 * Research rules it enforces:
 *   - a time slider only ever offers steps for which the source publishes a value; a missing value stays missing
 *     (null). Nothing is interpolated, carried forward or estimated;
 *   - each source segment is its own "family": the three Census population vintages, the 2001-2025 NAICS and 1990-2000
 *     SIC employment series, and the ACS windows are never chained or shown on one time axis;
 *   - "change since" values are computed only between two published values of the same family, forward in time, using the
 *     guards of history_core.js (e.g. no growth across the 2000/2001 SIC-to-NAICS break);
 *   - real dollars are an optional view: CPI-U annual averages, expressed in the dollars of the family's last year. */
(function (root) {
  "use strict";
  const HC = root.HC || (typeof require !== "undefined" ? require("./history_core.js") : null);
  const MON = { 1: "Jan", 4: "Apr", 7: "Jul" };
  const pop = (id, seg, vals) => {
    const steps = seg.points.map(p => ({ year: p.year, kind: p.kind, label: p.label, short: (p.kind === "july" ? "Jul " : "Apr ") + p.year + (p.kind === "census" ? " (census)" : p.kind === "base" ? " (base)" : "") }));
    return { id: "pop-" + id, kind: "pop", segId: id, steps, seg, values: vals, role: "headline",
      label: ({ inter2000: "Population, 2000–2010 (intercensal estimates)", inter2010: "Population, 2010–2020 (intercensal estimates)", v2025: "Population, 2020–2025 (Vintage 2025 estimates)" })[id] || id,
      source: "U.S. Census Bureau Population Estimates Program, " + (seg.label || id),
      note: "One Census estimate vintage only. Other vintages are separate datasets and are never joined to this one.",
      indicators: [{ key: "pop", label: "Population", fmt: "int", type: "level", scale: "log" }, { key: "pop_chg", label: "Population change since the start point (%)", fmt: "pct", type: "change", scale: "diverging" }] };
  };
  const qcew = (id, label, emp, wag, role, note) => ({ id, kind: "qcew", role, label, emp, wag, values: null,
    steps: emp.years.map(y => ({ year: y, label: String(y), short: String(y) })), classification: emp.classification,
    source: "BLS Quarterly Census of Employment and Wages, annual averages (" + emp.classification + ")", note,
    indicators: [{ key: "emp", label: "Covered employment (jobs)", fmt: "int", type: "level", scale: "log" },
      { key: "emp_chg", label: "Employment change since the base year (%)", fmt: "pct", type: "change", scale: "diverging" },
      { key: "wag", label: "Total annual wages ($)", fmt: "usd", type: "level", scale: "log", real: true },
      { key: "wpj", label: "Average annual wage per job ($)", fmt: "usd", type: "level", scale: "linear", real: true },
      { key: "wpj_chg", label: "Change in average wage per job since the base year (%)", fmt: "pct", type: "change", scale: "diverging", real: true }] });
  const acs = (a) => ({ id: "acs", kind: "acs", role: "headline", label: "ACS 5-year estimates (four separate windows)", acs: a, values: a.values,
    steps: a.windows.map((w, i) => ({ year: a.end_years[i], label: w, short: w })), source: "U.S. Census Bureau, American Community Survey 5-year estimates",
    note: "Each window pools five years of survey responses, so these are four separate observations, not annual data. Values are dollars of each window's final year unless the real view is chosen. Margins of error (90%) are shown for the selected county.",
    indicators: [{ key: "med_income", label: "Median household income ($)", fmt: "usd", type: "level", scale: "linear", real: true, moe: "med_income_moe" },
      { key: "med_home_value", label: "Median home value ($)", fmt: "usd", type: "level", scale: "linear", real: true, moe: "med_home_value_moe" },
      { key: "med_rent", label: "Median gross rent ($/month)", fmt: "usd", type: "level", scale: "linear", real: true, moe: "med_rent_moe" }] });

  /* D = docs/data/history.json, hs = docs/data/history_summary.json. Returns the dataset families in display order. */
  function families(D, hs) {
    const out = [];
    out.push(qcew("qcew", "Employment and wages, 2001–2025 (QCEW, NAICS)", D.emp_headline, D.wages_headline, "headline", "Annual averages by county; 'wages' are total annual wages in nominal dollars."));
    ["inter2000", "inter2010", "v2025"].forEach(id => D.pop_segments[id] && out.push(pop(id, (hs.population_segments || []).find(s => s.id === id) || { points: D.pop_segments[id].points, label: id }, D.pop_segments[id].values)));
    out.push(acs(D.acs));
    out.push(qcew("sic", "Employment and wages, 1990–2000 (QCEW, SIC) — separate context", D.emp_sic_context, D.wages_sic_context, "context", "Older industry classification (SIC). Not comparable with the 2001+ NAICS series: levels and changes are never combined across the break."));
    return out;
  }
  const num = v => v != null && isFinite(v);
  const cpiOf = (cpi, y) => num(cpi && cpi[y]) ? cpi[y] : null;
  /* Value of indicator `ind` for county `fips` at step i. opts: {real:boolean, base:index, cpi}. null whenever any needed published value is missing. */
  function valueAt(fam, ind, fips, i, opts) {
    opts = opts || {}; const k = typeof ind === "string" ? ind : ind.key, base = opts.base == null ? 0 : opts.base, real = !!opts.real && !!(fam.indicators.find(x => x.key === k) || {}).real;
    const yr = idx => fam.steps[idx].year, last = fam.steps[fam.steps.length - 1].year, cpi = opts.cpi;
    const lvl = (arr, idx) => { const v = arr ? arr[idx] : null; if (!num(v)) return null; if (!real) return v; const a = cpiOf(cpi, last), b = cpiOf(cpi, yr(idx)); return a && b ? v * a / b : null; };
    if (fam.kind === "qcew") {
      const e = fam.emp.values[fips], w = fam.wag.values[fips];
      if (k === "emp") return e ? (num(e[i]) ? e[i] : null) : null;
      if (k === "wag") return lvl(w, i);
      if (k === "wpj") { if (!e || !w || !num(e[i]) || !num(w[i]) || e[i] === 0) return null; const v = w[i] / e[i]; if (!real) return v; const a = cpiOf(cpi, last), b = cpiOf(cpi, yr(i)); return a && b ? v * a / b : null; }
      if (i < base) return null; if (i === base) return (k === "emp_chg" ? (e && num(e[base]) ? 0 : null) : (w && e && num(w[base]) && num(e[base]) && e[base] !== 0 ? 0 : null));
      const blk = { years: fam.emp.years, classification: fam.classification };
      if (k === "emp_chg") return e ? HC.growth(blk, e, yr(base), yr(i)) : null;
      if (k === "wpj_chg") { if (!e || !w) return null; const pj = w.map((x, j) => num(x) && num(e[j]) && e[j] !== 0 ? x / e[j] : null); const g = HC.growth(blk, pj, yr(base), yr(i)); if (!real) return g; const f = HC.cpiFactor(cpi || {}, yr(base), yr(i)); return HC.toReal(g, f); }
    }
    if (fam.kind === "pop") {
      const a = fam.values[fips]; if (!a) return null;
      if (k === "pop") return num(a[i]) ? a[i] : null;
      if (i < base) return null; if (i === base) return num(a[base]) ? 0 : null;
      return HC.segmentChange(fam.seg, a, base, i);
    }
    if (fam.kind === "acs") { const r = fam.values[fips]; return r ? lvl(r[k], i) : null; }
    return null;
  }
  const seriesFor = (fam, ind, fips, opts) => fam.steps.map((_, i) => valueAt(fam, ind, fips, i, opts));
  /* Margin of error for an ACS value at step i (scaled with the value when real). */
  function moeAt(fam, ind, fips, i, opts) {
    if (fam.kind !== "acs" || !ind.moe) return null; const r = fam.values[fips]; const m = r && r[ind.moe] ? r[ind.moe][i] : null; if (!num(m)) return null;
    if (!(opts && opts.real)) return m; const last = fam.steps[fam.steps.length - 1].year, a = cpiOf(opts.cpi, last), b = cpiOf(opts.cpi, fam.steps[i].year); return a && b ? m * a / b : null;
  }
  const quantile = (sorted, p) => { if (!sorted.length) return null; const x = (sorted.length - 1) * p, lo = Math.floor(x), hi = Math.ceil(x); return sorted[lo] + (sorted[hi] - sorted[lo]) * (x - lo); };
  /* One colour domain for every step, so frames of an animation are directly comparable: pooled 5th-95th percentile of all published values
   * shown by this indicator (steps before the base year are excluded for "change since"). */
  function pooledDomain(fam, ind, fips, opts) {
    opts = opts || {}; const base = opts.base == null ? 0 : opts.base, vals = [];
    for (const f of fips) for (let i = ind.type === "change" ? base + 1 : 0; i < fam.steps.length; i++) { const v = valueAt(fam, ind, f, i, opts); if (num(v) && (ind.scale !== "log" || v > 0)) vals.push(v); }
    vals.sort((a, b) => a - b); if (vals.length < 10) return null;
    let lo = quantile(vals, 0.05), hi = quantile(vals, 0.95);
    if (ind.scale === "diverging") { const m = Math.max(Math.abs(lo), Math.abs(hi)) || 1; lo = -m; hi = m; }
    return { lo, hi, mode: ind.scale, n: vals.length };
  }
  const coverage = (fam, ind, fips, i, opts) => { let n = 0; for (const f of fips) if (num(valueAt(fam, ind, f, i, opts))) n++; return n; };
  /* Median across counties for each step (a plain reference line; each step uses the counties that have a value that step). */
  function medianSeries(fam, ind, fips, opts) {
    return fam.steps.map((_, i) => { const v = []; for (const f of fips) { const x = valueAt(fam, ind, f, i, opts); if (num(x)) v.push(x); } v.sort((a, b) => a - b); return quantile(v, 0.5); });
  }
  const api = { families, valueAt, seriesFor, moeAt, pooledDomain, coverage, medianSeries, quantile };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.AtlasCore = api;
})(typeof window !== "undefined" ? window : globalThis);
