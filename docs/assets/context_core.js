/* County-context helpers for the Map Explorer panel and comparison text (pure; no DOM; Node-testable).
 * Rules: only compare like with like (same dataset, same period); never rank or aggregate counties whose geography is not comparable
 * (Connecticut, boundary changes); "all counties combined" is a sum over the counties that have a published value, with the count shown;
 * medians (ACS income, home value, rent) are NEVER added up or averaged across counties, so no state/national median is computed here. */
(function (root) {
  const num = v => v != null && isFinite(v);
  const MEASURE = {
    pop: "The Census Bureau's estimate of how many people live in the county.",
    pop_chg: "How much the county's population grew or shrank between the start point and the selected date, as a percent of the starting population.",
    emp: "The average number of jobs held by workers covered by unemployment insurance in the county during the year (BLS QCEW). It leaves out the self-employed and some government and farm jobs.",
    emp_chg: "How much the county's covered jobs grew or shrank between the base year and the selected year, as a percent of the base-year jobs.",
    wag: "All wages paid by employers in the county during the year, in dollars (BLS QCEW). It is a total, so bigger counties have bigger totals.",
    wpj: "Total wages divided by the number of covered jobs: what a job in the county pays on average per year. It is not household income, and it counts jobs located in the county, not where workers live.",
    wpj_chg: "How much the average wage per job grew or shrank between the base year and the selected year, as a percent.",
    med_income: "The middle household income in the county: half of households earn more, half earn less (Census ACS, a 5-year estimate with a margin of error).",
    med_home_value: "The middle value of owner-occupied homes, as reported by owners (Census ACS, 5-year estimate with a margin of error).",
    med_rent: "The middle monthly rent that renters pay, including utilities (Census ACS, 5-year estimate with a margin of error)."
  };
  const ADDITIVE = { pop: ["pop"], pop_chg: ["pop"], emp: ["emp"], emp_chg: ["emp"], wag: ["wag"], wpj: ["wag", "emp"], wpj_chg: ["wag", "emp"] };
  const rank = (vals, v) => { if (!num(v)) return null; const f = vals.filter(num); if (f.length < 2) return null; let above = 0; for (const x of f) if (x > v) above++; return { rank: above + 1, n: f.length }; };
  const ord = n => { const s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
  /* difference of a from b. Percent-valued measures get a difference in percentage points only (a percent of a percent would mislead). */
  function diff(a, b, isPct) {
    if (!num(a) || !num(b)) return null;
    return { abs: a - b, pct: !isPct && b > 0 ? (a - b) / b * 100 : null, dir: a > b ? "higher" : a < b ? "lower" : "equal" };
  }
  const STABLE = s => !s || s === "stable_fips_no_documented_change";
  /* All counties (or one state's counties) combined for the same measure, using only counties with a published value in every period the
   * measure needs. Additive measures only. Returns { value, n, total } or { unavailable: reason }. */
  function aggregate(AC, fam, ind, fipsList, i, opts, status, onlyState) {
    const key = ind.key, parts = ADDITIVE[key];
    if (!parts) return { unavailable: "A combined value is not computed for medians: the median of a state or country cannot be built from county medians." };
    const isChg = ind.type === "change", base = (opts && opts.base) == null ? 0 : opts.base, lv = k => (fam.indicators.find(x => x.key === k) || { key: k });
    const sel = fipsList.filter(f => (!onlyState || f.slice(0, 2) === onlyState) && STABLE(status && status[f]));
    if (onlyState === "09") return { unavailable: "Connecticut's counties were replaced by planning regions; a state total across the change is not comparable." };
    const at = (f, k, j) => AC.valueAt(fam, lv(k), f, j, opts), steps = isChg ? [base, i] : [i];
    const needsJobs = key === "wpj" || key === "wpj_chg";
    const use = sel.filter(f => parts.every(k => steps.every(j => num(at(f, k, j)) && (!(needsJobs && k === "emp") || at(f, k, j) > 0))) && (!isChg || num(AC.valueAt(fam, ind, f, i, opts))));
    if (!use.length) return { unavailable: "No counties with the published values needed." };
    const S = (k, j) => use.reduce((a, f) => a + at(f, k, j), 0), val = j => key === "wpj" || key === "wpj_chg" ? S("wag", j) / S("emp", j) : S(parts[0], j);
    const total = sel.length;
    if (!isChg) return { value: val(i), n: use.length, total };
    const b = val(base); return b > 0 ? { value: (val(i) / b - 1) * 100, n: use.length, total } : { unavailable: "Base value is zero." };
  }
  /* Facts shown in the selected-county panel. c = { AC, fam, ind, fips (all county ids), byFips (Map), fp, step, opts, fmt, status, stateName } */
  function panelFacts(c) {
    const { AC, fam, ind, fips, fp, step, opts, fmt, status } = c, isPct = ind.fmt === "pct", out = {};
    const v = AC.valueAt(fam, ind, fp, step, opts), stable = STABLE(status && status[fp]);
    out.measure = MEASURE[ind.key] || "";
    const all = fips.filter(f => STABLE(status && status[f])).map(f => AC.valueAt(fam, ind, f, step, opts)).filter(num);
    out.rank = stable && num(v) ? rank(all, v) : null;
    out.rankText = out.rank ? `${ord(out.rank.rank)} highest of ${out.rank.n.toLocaleString("en-US")} counties with a published value for this period (1st = highest). Counties whose boundaries or codes changed are left out of this ranking.` : (num(v) ? "Not ranked: this county's geography is not directly comparable with the others (see the status note)." : "No published value, so no ranking.");
    all.sort((a, b) => a - b); const med = AC.quantile(all, 0.5), d = diff(v, med, isPct);
    out.median = med; out.medianText = med == null || !d ? null : isPct ? `The median county is ${fmt(med)}; this county is ${Math.abs(d.abs).toFixed(1)} percentage points ${d.dir}.` : `The median county is ${fmt(med)}; this county is ${d.dir}${d.pct != null ? " by " + fmt(Math.abs(d.abs)) + " (" + Math.abs(d.pct).toFixed(0) + "%)" : ""}.`;
    out.country = aggregate(AC, fam, ind, fips, step, opts, status);
    out.state = c.stateFips ? aggregate(AC, fam, ind, fips, step, opts, status, c.stateFips) : null;
    out.stateName = c.stateName || "";
    out.trendNote = fam.kind === "pop" ? "Population values come from separate Census estimate vintages; this trend covers only the vintage selected above." : fam.kind === "acs" ? "ACS values are 5-year windows that do not overlap, not yearly data." : "";
    return out;
  }
  /* ACS state and U.S. comparison. The state/U.S. numbers are the Census Bureau's own published medians (docs/data/acs_state_us.json);
     they are never computed from county values. c = { key, step, v, moe, T (acs_state_us.json), stateFips, stateName, fmt } */
  const DOLLAR = { med_income: "inflation-adjusted dollars of the last year of the window (Census wording)", med_home_value: "dollars (Census wording; no inflation adjustment is stated)", med_rent: "dollars per month (Census wording; no inflation adjustment is stated)" };
  function acsCompare(c) {
    const T = c.T, out = { lines: [], note: null, unavailable: [] };
    if (!T || !T.us || !T.us[c.key]) { out.unavailable.push("Official state and U.S. medians are not loaded."); return out; }
    const win = T.windows[c.step], f = c.fmt, v = c.v, moe = c.moe, name = c.stateName || "the state";
    const one = (label, rec) => {
      const e = rec && rec[c.key] ? rec[c.key][c.step] : null, m = rec && rec[c.key + "_moe"] ? rec[c.key + "_moe"][c.step] : null;
      if (!num(e)) { out.unavailable.push(`${label}: the Census Bureau publishes no value for this period.`); return; }
      if (!num(v)) { out.lines.push(`${label} median: ${f(e)}${num(m) ? " \u00b1 " + f(m) : ""} (no published county value to compare).`); return; }
      const d = diff(v, e, false), same = Math.abs(v - e) < 0.5;
      let t = `${label} median: ${f(e)}${num(m) ? " \u00b1 " + f(m) : ""}. This county is ${same ? "equal to it" : d.dir + " by " + f(Math.abs(d.abs)) + (d.pct != null ? " (" + Math.abs(d.pct).toFixed(0) + "%)" : "")}.`;
      if (!same && num(moe) && Math.abs(v - e) <= moe) t += " That gap is no larger than this county's own margin of error, so the data do not show a clear difference.";
      out.lines.push(t);
    };
    if (c.stateFips && T.states && T.states[c.stateFips]) one(name, T.states[c.stateFips]); else out.unavailable.push(`${name}: no official state estimate is available for this county's state.`);
    one("United States", T.us);
    out.note = `Same ACS release for county, state and U.S. (${win}); the state and U.S. figures are the Census Bureau's own published medians, not averages of counties. Dollars: ${DOLLAR[c.key] || "dollars"}. Margins of error are 90%. The comparison shows how values differ and does not explain why.`;
    return out;
  }
  /* Text for the comparison box. picks = [{ fp, name, v (value at step), s (series), st (status) }]. */
  function compareFacts(c) {
    const { AC, fam, ind, picks, step, fmt, opts, fips, status } = c, isPct = ind.fmt === "pct", lines = [], notes = [];
    const ok = picks.filter(p => num(p.v) && STABLE(p.st)), no = picks.filter(p => !num(p.v)), bad = picks.filter(p => num(p.v) && !STABLE(p.st));
    no.forEach(p => notes.push(`${p.name}: no published value for this period, so it is not compared here.`));
    bad.forEach(p => notes.push(`${p.name}: not ranked or compared (its geography changed or is not comparable; see its status note).`));
    if (ok.length >= 2) {
      const s = ok.slice().sort((a, b) => b.v - a.v), hi = s[0], lo = s[s.length - 1], d = diff(hi.v, lo.v, isPct);
      lines.push(isPct ? `${hi.name} is highest (${fmt(hi.v)}) and ${lo.name} is lowest (${fmt(lo.v)}): a gap of ${d.abs.toFixed(1)} percentage points.`
        : `${hi.name} is highest (${fmt(hi.v)}) and ${lo.name} is lowest (${fmt(lo.v)}): a gap of ${fmt(d.abs)}${d.pct != null ? ", so the highest is " + (d.pct >= 100 ? (hi.v / lo.v).toFixed(1) + " times the lowest" : d.pct.toFixed(0) + "% above the lowest") : ""}.`);
    } else if (ok.length < 2 && picks.length >= 2) notes.push("Fewer than two of the selected counties can be compared for this period.");
    for (const p of ok) {
      const idx = p.s.map((x, i) => num(x) ? i : -1).filter(i => i >= 0);
      if (ind.type === "level" && idx.length >= 2 && !isPct) { const a = p.s[idx[0]], b = p.s[idx[idx.length - 1]]; if (a > 0) lines.push(`${p.name}: ${fmt(a)} in ${fam.steps[idx[0]].label} to ${fmt(b)} in ${fam.steps[idx[idx.length - 1]].label} (${(b / a * 100 - 100 >= 0 ? "+" : "−") + Math.abs(b / a * 100 - 100).toFixed(1)}%).`); }
    }
    const all = fips.filter(f => STABLE(status && status[f])).map(f => AC.valueAt(fam, ind, f, step, opts)).filter(num).sort((a, b) => a - b), med = AC.quantile(all, 0.5);
    if (med != null) lines.push(`For reference, the median county in this dataset and period is ${fmt(med)}.`);
    const cm = fam.kind === "acs" ? "ACS windows are 5-year estimates and are not inflation-adjusted unless the real-dollars option is on." : fam.kind === "pop" ? "Population comparisons stay within one Census estimate vintage." : fam.id === "sic" ? "This 1990–2000 dataset uses an older industry classification and is context only." : "";
    if (cm) notes.push(cm);
    return { lines, notes };
  }
  const api = { acsCompare, DOLLAR, MEASURE, rank, ord, diff, aggregate, panelFacts, compareFacts, STABLE };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ContextCore = api;
})(typeof window !== "undefined" ? window : globalThis);
