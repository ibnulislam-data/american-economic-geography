/* Pure helpers for the History view (no DOM, no D3): unit-tested in Node (tests/test_history_js.py).
 * They encode the research rules so a chart cannot break them by accident:
 *   - no growth rate across the 2000/2001 SIC-to-NAICS break;
 *   - population changes are computed inside one segment (one Census vintage) only;
 *   - ACS windows are compared only with ACS windows; the 2000 long-form has no change function. */
(function (root) {
  const BREAK = { last_sic: 2000, first_naics: 2001 };
  /* Throws when a requested span would cross the classification break or use the wrong classification. */
  function guardEmployment(y0, y1, cls) {
    if (!(y1 > y0)) throw new Error("end year must follow start year");
    if (y0 <= BREAK.last_sic && y1 >= BREAK.first_naics) throw new Error("growth across the 2000/2001 SIC-to-NAICS break is not calculated");
    if (cls === "NAICS" && y0 < BREAK.first_naics) throw new Error("NAICS series starts in 2001");
    if (cls === "SIC" && y1 > BREAK.last_sic) throw new Error("SIC series ends in 2000");
    return true;
  }
  const pct = (a, b) => (a == null || b == null || a === 0) ? null : (b / a - 1) * 100;
  /* Growth between two years of one classification block ({years, classification, values:[...]}); null if either value is missing. */
  function growth(block, series, y0, y1) {
    guardEmployment(y0, y1, block.classification);
    const i = block.years.indexOf(y0), j = block.years.indexOf(y1);
    if (i < 0 || j < 0) throw new Error("year outside this block");
    return pct(series[i], series[j]);
  }
  /* Index a series to 100 at baseYear (within one block). Missing stays null. */
  function indexTo(years, series, baseYear) {
    const b = series[years.indexOf(baseYear)];
    return series.map(v => (v == null || b == null || b === 0) ? null : v / b * 100);
  }
  /* Column sums over a subset of counties; a county with a missing cell is skipped for that column and counted. */
  function sumSeries(values, fipsList, n) {
    const out = new Array(n).fill(0), miss = new Array(n).fill(0);
    for (const f of fipsList) { const a = values[f]; if (!a) continue; for (let i = 0; i < n; i++) { if (a[i] == null) miss[i]++; else out[i] += a[i]; } }
    return { sums: out, missing: miss };
  }
  const cpiFactor = (cpi, from, to) => { if (cpi[from] == null || cpi[to] == null) return null; return cpi[to] / cpi[from]; };
  const toReal = (nominalPct, factor) => (nominalPct == null || !factor) ? null : ((1 + nominalPct / 100) / factor - 1) * 100;
  /* Population: change inside ONE segment, from its first point to its last (or between two named points of the same segment). */
  function segmentChange(seg, arr, i0, i1) {
    i0 = i0 == null ? 0 : i0; i1 = i1 == null ? seg.points.length - 1 : i1;
    if (i0 < 0 || i1 >= seg.points.length || i1 <= i0) throw new Error("points must be inside one segment");
    return pct(arr[i0], arr[i1]);
  }
  /* Refuses to relate two different segments (different Census vintages). */
  function crossSegment() { throw new Error("population levels from different estimate vintages are never combined"); }
  /* Lines for a chart: one polyline per segment; segments are never joined. */
  const segmentLines = (segs, valuesBySeg, x) => segs.map(s => ({ id: s.id, pts: s.points.map((p, i) => ({ x: x(p), y: valuesBySeg[s.id][i] })).filter(d => d.y != null) }));
  const pointX = p => p.year + (p.kind === "july" ? 0.5 : 0.25);   /* April 1 = .25, July 1 = .5 of the year */
  /* ACS: change between two windows of an ACS table. `acs` must declare source "acs5". */
  function acsChange(acs, rec, key, i, j, opts) {
    if (!acs || acs.source !== "acs5") throw new Error("acsChange accepts only ACS 5-year tables");
    opts = opts || {};
    const a = rec[key], m = rec[key + "_moe"]; if (!a) return { change: null, significant: null };
    let v0 = a[i], v1 = a[j], m0 = m ? m[i] : null, m1 = m ? m[j] : null;
    if (v0 == null || v1 == null) return { change: null, significant: null };
    let f = 1;
    if (opts.real) { f = cpiFactor(opts.cpi, acs.end_years[i], acs.end_years[j]); if (!f) return { change: null, significant: null }; }
    const base = v0 * f, mb = m0 == null ? null : m0 * f;
    const sig = (m1 == null || mb == null) ? null : (Math.abs(v1 - base) > Math.sqrt(m1 * m1 + mb * mb) ? 1 : 0);
    return { change: pct(base, v1), significant: sig, moe_new: m1, moe_base: mb };
  }
  /* The 2000 long-form: values only. There is deliberately no change function. */
  const longFormRow = (ctx, fips) => { const r = ctx.values[fips]; return r ? Object.fromEntries(ctx.fields.map((k, i) => [k, r[i]])) : null; };
  const STATUS_TEXT = {
    stable_fips_no_documented_change: "Stable county code and boundaries in all years shown.",
    not_comparable_connecticut: "Connecticut: eight counties (to 2023 in QCEW) were replaced by nine planning regions; the two geographies are not comparable and no allocation is attempted.",
    boundary_changed: "Boundary changed during the period (documented Census change); values before and after are not like-for-like.",
    discontinued_merged: "Independent city later merged into a county; the series ends and the receiving county's earlier values exclude it.",
    recoded_same_area: "Renamed with a new code (same area); series are linked only through an explicit crosswalk.",
    split_not_comparable: "Split into two successor areas; a single-area comparison across the break is not valid.",
    puerto_rico_partial_source_coverage: "Puerto Rico: present in ACS and QCEW, absent from the Census county population files used here."
  };
  const api = { guardEmployment, growth, indexTo, sumSeries, cpiFactor, toReal, segmentChange, crossSegment, segmentLines, pointX, acsChange, longFormRow, STATUS_TEXT, pct, BREAK };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.HC = api;
})(typeof window !== "undefined" ? window : globalThis);
