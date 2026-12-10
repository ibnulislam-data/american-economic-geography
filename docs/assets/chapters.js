/* Chapter definitions and data-driven findings.
 * Every number in a "finding" is computed from docs/data/*.json at page load; no figures are hard-coded.
 * Findings are descriptive. Correlations are Spearman rank correlations and do not imply causation. */
(function (root) {
  const F = {
    int: n => Math.round(n).toLocaleString("en-US"),
    pct: (n, d = 1) => (n >= 0 ? "+" : "\u2212") + Math.abs(n).toFixed(d) + "%",
    plain: (n, d = 1) => n.toFixed(d) + "%",
    share: n => (n * 100).toFixed(1) + "%",
    ratio: n => n.toFixed(2) + "\u00d7",
    usd: n => "$" + Math.round(n).toLocaleString("en-US"),
    num: (n, d = 2) => n.toFixed(d),
  };
  /* Value formatter shared by map tooltips, tables and rankings. Categorical values (strings such as the
   * Chapter 5 typology labels) are returned as-is: applying a numeric formatter to them threw
   * "n.toFixed is not a function" and broke the typology map's hover tooltip. */
  const fmtv = (f, v) => v == null ? "\u2014" : typeof v === "string" ? v : !isFinite(v) ? "\u2014" : (F[f] || F.plain)(v);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  /* Map tooltip HTML for one county row r under map spec `spec`; r is undefined where the county has no data row. */
  /* Significance text for a change measure: 1 = significant at 90%, 0 = not, missing = not testable (a margin of error is missing). */
  const sigText = v => v == null ? "not testable (margin of error missing)" : v ? "yes" : "no";
  /* ctx.label (optional) = the map's full title, which already names the measure, unit and period; tooltips repeat it so a number is never shown alone. */
  const tipHtml = (spec, r, ctx) => {
    if (!r) return "No data";
    const lab = ctx && ctx.label ? `<br><span class="tip-what">${esc(ctx.label)}:</span> ` : "<br>";
    let h = `<b>${esc(r.county)}, ${esc(r.state)}</b>${lab}${ctx && ctx.label ? "<b>" : ""}${esc(fmtv(spec.fmt, r[spec.key]))}${ctx && ctx.label ? "</b>" : ""}`;
    if (spec.moe && r[spec.moe] != null && isFinite(r[spec.moe])) h += ` \u00b1 ${esc(fmtv(spec.fmt, r[spec.moe]))} <small>(90% margin of error)</small>`;
    if (spec.sigKey) h += `<br><small>Statistically significant change (90%): ${esc(sigText(r[spec.sigKey]))}</small>`;
    return h;
  };
  /* ---- interactive views: nominal/real dollars, county/resident weighting, significance filter ---- */
  const VIEW_DEFAULT = { basis: "nominal", weight: "county", sig: false };
  const resolveSpec = (spec, view) => {
    const v = view || VIEW_DEFAULT, real = v.basis === "real" && !!spec.real;
    return { ...spec, key: real ? spec.real : spec.key, label: real ? (spec.labelReal || spec.label) : spec.label, isReal: real,
             sigKey: real && v.sig && spec.sig ? spec.sig : null };
  };
  const statKey = (st, view) => (view && view.basis === "real" && st.real) ? st.real : st.key;
  const statRow = (S, st, view) => { const w = S.weighted && S.weighted[statKey(st, view)]; return w ? { ...w, key: statKey(st, view) } : null; };
  /* Weighted median of x with weights w over finite x and positive w. */
  const wmed = (x, w) => { const d = x.map((v, i) => [v, w[i]]).filter(([v, ww]) => v != null && isFinite(v) && ww > 0).sort((a, b) => a[0] - b[0]);
    if (!d.length) return null; const tot = d.reduce((a, b) => a + b[1], 0); let c = 0; for (const [v, ww] of d) { c += ww; if (c >= tot / 2) return v; } return null; };
  /* Sentence contrasting the typical county with the typical resident for one measure. */
  const tcSentence = (S, key, label, fmt) => { const r = S.weighted && S.weighted[key];
    if (!r || r.unweighted_median == null || r.weighted_median == null) return null;
    return `${label}: the typical county (median of ${F.int(r.n)} counties) is ${fmtv(fmt, r.unweighted_median)}; the typical resident (population-weighted median) is ${fmtv(fmt, r.weighted_median)}.`; };
  const sigSentence = (S, key, label) => { const g = S.significance && S.significance[key]; return g && g.n_testable ? `${label}: ${F.share(g.share_significant)} of ${F.int(g.n_testable)} testable counties show a change larger than the combined 90% margins of error (${F.int(g.n_significant)} counties); the rest cannot be told apart from sampling noise.` : null; };
  /* County detail: sections of [label, text] for the explorer. Uses only fields present on the row. */
  const detailSections = r => {
    const v = (k, f) => fmtv(f, r[k]), est = (k, f) => r[k] == null ? "\u2014" : fmtv(f, r[k]) + (r[k + "_moe"] != null && isFinite(r[k + "_moe"]) ? " \u00b1 " + fmtv(f, r[k + "_moe"]) : "");
    const S1 = [["Population, April 2020 base", v("pop_base", "int")], ["Population, latest July 1", v("pop_latest", "int")], ["Change", v("pop_change_pct", "pct")],
      ["Net domestic migration (% of base)", v("dom_mig_rate", "pct")], ["Net international migration (% of base)", v("intl_mig_rate", "pct")], ["Natural change (% of base)", v("natural_rate", "pct")], ["Census residual (% of base)", v("residual_rate", "pct")]];
    const S2 = [["Covered employment, 2019 \u2192 latest", `${v("employment_base", "int")} \u2192 ${v("employment", "int")}`], ["Employment change", v("emp_change_pct", "pct")],
      ["Establishments change", v("estab_change_pct", "pct")], ["Wage per worker, nominal, 2019 \u2192 latest", `${v("wage_per_worker_base", "usd")} \u2192 ${v("wage_per_worker", "usd")}`],
      ["Wage change, nominal", v("wage_change_pct", "pct")], ["Wage change, real (CPI-U)", v("wage_change_real_pct", "pct")]];
    const S3 = [["Median household income (\u00b1 90% MOE)", est("med_income", "usd")], ["Income change, nominal", v("income_change_pct", "pct")], ["Income change, real (CPI-U)", v("income_change_real_pct", "pct")], ["Real income change significant at 90%?", sigText(r.income_change_real_sig)],
      ["Median home value (\u00b1 MOE)", est("med_home_value", "usd")], ["Home value change, nominal / real", `${v("home_value_change_pct", "pct")} / ${v("home_value_change_real_pct", "pct")}`], ["Real home value change significant?", sigText(r.home_value_change_real_sig)],
      ["Median gross rent (\u00b1 MOE)", est("med_rent", "usd")], ["Rent change, nominal / real", `${v("rent_change_pct", "pct")} / ${v("rent_change_real_pct", "pct")}`], ["Real rent change significant?", sigText(r.rent_change_real_sig)],
      ["Median rent as % of income", v("rent_burden", "plain")], ["Price-to-income", v("price_to_income", "ratio")], ["Housing-unit growth minus population growth (pp)", v("hu_vs_pop_gap", "pct")]];
    const notes = [];
    if (String(r.fips).startsWith("09")) notes.push("Connecticut: current Census data use planning regions but the 2015\u20132019 ACS and 2019 QCEW baselines use the former eight counties, so change measures cannot be computed.");
    if (r.employment == null) notes.push("No QCEW employment value (suppressed or not published).");
    if (r.typology == null) notes.push("Not placed in the growth/cost typology because at least one of its three indicators is missing.");
    return { sections: [["Population and migration", S1], ["Jobs and wages (BLS QCEW)", S2], ["Income and housing (ACS 5-year)", S3], ["Typology", [["Growth and cost group", r.typology == null ? "\u2014" : r.typology]]]], notes };
  };
  const TYP = (typeof window !== "undefined" && window.Theme) ? window.Theme.cur().typ : { "Growing, lower cost": "#2a9d8f", "Growing, higher cost": "#e9c46a", "Lagging, lower cost": "#8ab6d6", "Lagging, higher cost": "#c0504d" };
  const nums = a => a.filter(x => x != null && isFinite(x)).sort((x, y) => x - y);
  const med = a => { a = nums(a); const m = a.length >> 1; return a.length ? (a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2) : null; };
  const corr = (S, a, b) => { const c = S.correlations; if (!c) return null; const i = c.keys.indexOf(a), j = c.keys.indexOf(b); return i < 0 || j < 0 ? null : c.matrix[i][j]; };
  const W = S => {
    const w = S.windows, o = { pop: `${w.pop_years[0]}\u2013${w.pop_years[1]}` };
    if (w.acs) o.acs = `ACS 5-yr ${w.acs[0] - 4}\u2013${String(w.acs[0]).slice(2)} to ${w.acs[1] - 4}\u2013${String(w.acs[1]).slice(2)}`;
    if (w.qcew) o.qcew = `${w.qcew[0]}\u2013${w.qcew[1]}`;
    return o;
  };
  const cr = (S, a, b, label) => { const v = corr(S, a, b); return v == null ? null : `Across counties, ${label} (Spearman \u03c1 = ${F.num(v)}). This is a descriptive association only; it does not show that one variable causes the other.`; };
  const regionRows = S => S.regions.map(r => ({ ...r, g: (r.pop_latest / r.pop_base - 1) * 100, dm: r.dom_mig / r.pop_base * 100, im: r.intl_mig / r.pop_base * 100, nc: r.natural / r.pop_base * 100, rs: r.residual != null ? r.residual / r.pop_base * 100 : null }));

  /* Population-weighted median of `val` within each category of `grp` (weights = April 2020 population). */
  const groupProfile = (rows, grp, val) => { const m = new Map(); rows.forEach(r => { if (r[grp] == null) return; if (!m.has(r[grp])) m.set(r[grp], []); m.get(r[grp]).push(r); });
    return [...m].map(([g, rs]) => ({ group: g, n: rs.length, wmed: wmed(rs.map(r => r[val]), rs.map(r => r.pop_base)) })).filter(g => g.wmed != null).sort((a, b) => b.wmed - a.wmed); };

  const CHAPTERS = [
    { slug: "population-migration", num: 1, title: "Population Migration",
      short: "Where population is growing or shrinking, and whether domestic migration, international migration or natural change drives it.",
      question: "Where is population growing and declining across U.S. counties, and how much of that change comes from domestic migration, international migration, and births minus deaths?",
      intro: ["Population change is the most visible sign of geographic redistribution, but it combines three different forces. Domestic migration moves people between places and sums to roughly zero nationally; international migration and natural change (births minus deaths) add to or subtract from the national total.",
              "This chapter uses Census Bureau Population Estimates Program (PEP) county estimates. These are model-based estimates anchored to the 2020 Census, not a count of movers and not tax-return data. IRS Statistics of Income migration data measure something different (changes of address on filed returns) and are not integrated in this version."],
      measures: [["Percent change", "Latest July 1 estimate divided by the April 2020 estimates base, minus one. Favors small places."], ["Absolute change", "Residents added or lost. Favors large places. Percent and absolute rankings tell different stories."], ["Net domestic migration rate", "Cumulative estimated net domestic migration from April 1, 2020 to July 1 of the latest year, as a percent of the April 2020 base. (Census reports the first period as April\u2013June 2020; it is included so components cover the same window as total change.)"], ["Net international migration rate", "Same construction using estimated net international migration."], ["Residual", "Census's residual: population change it does not attribute to births, deaths or migration. Natural change + international migration + domestic migration + residual = total change."]],
      maps: [{ key: "pop_change_pct", label: "Population change, {pop} (%)", mode: "div", fmt: "pct" }, { key: "dom_mig_rate", label: "Net domestic migration, cumulative since 2020 (% of 2020 base)", lowWord: "Net outflow", highWord: "Net inflow", mode: "div", fmt: "pct" }, { key: "intl_mig_rate", label: "Net international migration, cumulative since 2020 (% of 2020 base)", lowWord: "Net outflow", highWord: "Net inflow", mode: "div", fmt: "pct" }, { key: "natural_rate", label: "Natural change (births minus deaths), cumulative (% of 2020 base)", lowWord: "More deaths than births", highWord: "More births than deaths", mode: "div", fmt: "pct" }],
      rankings: [["pop_gain_abs", "Largest absolute population gains", "int"], ["pop_loss_abs", "Largest absolute population losses", "int"], ["pop_gain_pct", "Fastest-growing counties (2020 base of 10,000+)", "pct"], ["pop_loss_pct", "Fastest-shrinking counties (2020 base of 10,000+)", "pct"]],
      scatters: [{ x: "natural_rate", y: "dom_mig_rate", xl: "Natural change (% of base)", yl: "Net domestic migration (% of base)" }],
      needs: ["pop_change_pct"],
      stats: [{ key: "pop_change_pct", label: "Population change since April 2020 (%)", fmt: "pct" }, { key: "dom_mig_rate", label: "Net domestic migration (% of 2020 base)", fmt: "pct" }, { key: "intl_mig_rate", label: "Net international migration (% of 2020 base)", fmt: "pct" }, { key: "natural_rate", label: "Natural change (% of 2020 base)", fmt: "pct" }],
      findings: ({ S }) => {
        const n = S.national, w = S.windows.pop_years, out = [];
        out.push(`The ${F.int(S.n_counties)} counties and county equivalents in the file grew from ${F.int(n.pop_base)} residents (April 2020 base) to ${F.int(n.pop_latest)} (July ${w[1]}), a change of ${F.pct((n.pop_latest / n.pop_base - 1) * 100, 2)}.`);
        out.push(`${F.int(n.counties_gaining)} of ${F.int(S.n_counties)} counties gained population. Among gaining counties, the 50 largest gains account for ${F.share(n.top50_share_of_gross_gain)} of the combined gain.`);
        out.push(`${F.int(n.dom_mig_counties_positive)} counties had positive cumulative net domestic migration. Across all counties, estimated international migration totals ${F.int(n.intl_mig_total)} and natural change totals ${F.int(n.natural_total)}${n.residual_total != null ? `; the Census residual totals ${F.int(n.residual_total)}` : ""}.`);
        out.push("By Census region: " + regionRows(S).map(r => `${r.region} ${F.pct(r.g)} total change (domestic migration ${F.pct(r.dm)}, international ${F.pct(r.im)}, natural ${F.pct(r.nc)}${r.rs != null ? `, residual ${F.pct(r.rs)}` : ""} of 2020 base)`).join("; ") + ".");
        const rc = S.reconciliation;
        if (rc && rc.n_checked) out.push(`Reconciliation check: total change equals natural change + net international migration + net domestic migration + the Census residual exactly in ${F.int(rc.n_exact)} of ${F.int(rc.n_checked)} counties and within 1 person in ${F.int(rc.n_within_1)}; the largest absolute gap is ${F.int(rc.max_abs_gap)}.`);
        const tc = tcSentence(S, "pop_change_pct", "Population change", "pct"); if (tc) out.push(tc + (S.weighted.pop_change_pct.weighted_median > S.weighted.pop_change_pct.unweighted_median ? " The resident-weighted figure is higher because larger counties grew faster on average; this describes the pattern, not its cause." : ""));
        const dm = tcSentence(S, "dom_mig_rate", "Net domestic migration (% of 2020 base)", "pct"); if (dm) { const d = S.weighted.dom_mig_rate; out.push(dm + (d.unweighted_median > 0 && d.weighted_median < 0 ? " Domestic migration sums to zero nationally, so a positive county median alongside a negative resident-weighted median means that many smaller counties gained modestly while some very large ones lost." : "")); }
        return out;
      },
      caveats: ["Connecticut is represented by planning regions in recent Census estimates, so Connecticut may appear without data on county maps that use older boundaries.", "Estimates are revised each vintage; the pipeline records which vintage was retrieved.", "The residual is part of Census's published identity and can be large in some counties; it should not be read as migration or natural change."] },

    { slug: "business-dynamics", num: 2, title: "Business Growth and Decline",
      short: "Where the number of business establishments is rising or falling.",
      question: "Where are business establishments concentrating or disappearing, and does business activity follow population?",
      intro: ["This chapter uses BLS Quarterly Census of Employment and Wages (QCEW) counts of establishments covered by state unemployment insurance. An establishment is a single physical work location, not a firm.",
              "QCEW shows net change in the stock of establishments. It does not separate openings from closures, so it cannot measure churn. Census Business Dynamics Statistics (BDS) is the intended source for births and deaths and is listed as planned, not yet retrieved."],
      measures: [["Establishment change", "Annual-average establishments, latest year versus 2019 baseline."], ["Percent versus absolute", "Percent change flatters small counties; absolute change shows where the stock actually grew."]],
      maps: [{ key: "estab_change_pct", label: "Change in establishments, {qcew} (%)", mode: "div", fmt: "pct" }],
      rankings: [["estab_change_abs_top", "Largest absolute gains in establishments", "int"], ["estab_change_abs_bottom", "Largest absolute losses in establishments", "int"]],
      scatters: [{ x: "pop_change_pct", y: "estab_change_pct", xl: "Population change {pop} (%)", yl: "Establishment change {qcew} (%)" }],
      needs: ["estab_change_pct"],
      stats: [{ key: "estab_change_pct", label: "Change in establishments (%)", fmt: "pct" }, { key: "emp_change_pct", label: "Change in covered employment (%)", fmt: "pct" }],
      findings: ({ S }) => {
        const n = S.national, w = W(S), out = [];
        if (n.estabs_base) out.push(`Among the ${F.int(n.n_emp)} counties with usable QCEW data in both years, covered establishments changed from ${F.int(n.estabs_base)} to ${F.int(n.estabs_latest)} (${w.qcew}), ${F.pct((n.estabs_latest / n.estabs_base - 1) * 100)}.`);
        const c = cr(S, "pop_change_pct", "estab_change_pct", "establishment change and population change move together"); if (c) out.push(c);
        const tc = tcSentence(S, "estab_change_pct", "Establishment change", "pct"); if (tc) out.push(tc);
        out.push("The population window and the QCEW window differ slightly, so the two are not strictly contemporaneous.");
        return out;
      },
      caveats: ["QCEW covers employers in UI-covered employment; it excludes most self-employed and sole proprietors without employees.", "Suppressed county values are treated as missing, not zero."] },

    { slug: "employment", num: 3, title: "Employment and Job Creation",
      short: "Where covered employment is growing and how that compares with population.",
      question: "Where are jobs being created or lost, and does employment growth track population growth?",
      intro: ["Jobs and residents are not the same thing. Employment is measured at the place of work by QCEW; population is measured at the place of residence. Commuting, remote work and county boundaries can separate the two.",
              "Industry composition (QCEW by NAICS sector) is a planned extension and is not yet included."],
      measures: [["Employment change", "Annual-average covered employment, latest year versus 2019."], ["Average wage per worker", "Total annual covered wages divided by average employment (nominal dollars)."]],
      maps: [{ key: "emp_change_pct", label: "Change in covered employment, {qcew} (%)", mode: "div", fmt: "pct" }, { key: "wage_per_worker", label: "Annual covered wages per worker, latest year ($, nominal)", mode: "seq", fmt: "usd" },
        { key: "wage_change_pct", real: "wage_change_real_pct", label: "Change in wage per worker, {qcew} (%, nominal)", labelReal: "Change in wage per worker, {qcew} (%, real, CPI-U adjusted)", mode: "div", fmt: "pct" }],
      rankings: [["emp_change_abs_top", "Largest absolute employment gains", "int"], ["emp_change_abs_bottom", "Largest absolute employment losses", "int"]],
      scatters: [{ x: "pop_change_pct", y: "emp_change_pct", xl: "Population change {pop} (%)", yl: "Employment change {qcew} (%)" }],
      needs: ["emp_change_pct"],
      stats: [{ key: "emp_change_pct", label: "Change in covered employment (%)", fmt: "pct" }, { key: "wage_change_pct", real: "wage_change_real_pct", label: "Change in wage per worker (%)", fmt: "pct" }],
      findings: ({ S }) => {
        const n = S.national, w = W(S), out = [];
        if (n.emp_base) out.push(`Covered employment in the ${F.int(n.n_emp)} counties with data in both years changed from ${F.int(n.emp_base)} to ${F.int(n.emp_latest)} (${w.qcew}), ${F.pct((n.emp_latest / n.emp_base - 1) * 100)}.`);
        out.push("By region: " + S.regions.filter(r => r.emp_base).map(r => `${r.region} ${F.pct((r.emp_latest / r.emp_base - 1) * 100)}`).join("; ") + ".");
        const c = cr(S, "pop_change_pct", "emp_change_pct", "employment growth and population growth move together"); if (c) out.push(c);
        const e = tcSentence(S, "emp_change_pct", "Employment change", "pct"); if (e) out.push(e);
        const wn = S.weighted && S.weighted.wage_change_pct, wr = S.weighted && S.weighted.wage_change_real_pct;
        if (wn && wr) out.push(`Average wage per covered worker rose ${F.pct(wn.unweighted_median)} in the typical county in nominal terms, but ${F.pct(wr.unweighted_median)} after CPI-U adjustment (typical resident: ${F.pct(wn.weighted_median)} nominal, ${F.pct(wr.weighted_median)} real). Switch the dollar basis above to map either version.${S.inflation && S.inflation.caveat_2025 ? " Caveat: " + S.inflation.caveat_2025 : ""}`);
        return out;
      },
      caveats: ["Employment is by place of work; population is by place of residence.", "The 2019 baseline predates pandemic disruptions, so the change mixes recovery and longer-run shifts."] },

    { slug: "housing-affordability", num: 4, title: "Housing Affordability",
      short: "How housing costs compare with local incomes, and whether housing supply kept pace.",
      question: "Where is housing expensive relative to income, and did housing growth keep pace with population growth?",
      intro: ["The price-to-income ratio used here is median owner-occupied home value divided by median household income, both from the ACS 5-year estimates. It is a coarse screening measure, not a mortgage-payment or cost-of-living calculation.",
              "FHFA house price indexes and rent data would add price dynamics; they are listed as planned extensions."],
      measures: [["Price-to-income", "Median home value / median household income."], ["Median rent burden", "Median gross rent as a percent of household income (ACS B25071)."], ["Housing-minus-population gap", "Percent growth in housing units minus percent growth in ACS population over the same ACS windows."]],
      maps: [{ key: "price_to_income", label: "Median home value / median household income (ACS latest)", mode: "seq", fmt: "ratio" }, { key: "rent_burden", label: "Median gross rent as % of household income (ACS latest)", mode: "seq", fmt: "plain" }, { key: "hu_vs_pop_gap", lowWord: "Housing grew slower than population", highWord: "Housing grew faster than population", label: "Housing-unit growth minus population growth ({acs}, percentage points)", mode: "div", fmt: "pct" },
        { key: "home_value_change_pct", real: "home_value_change_real_pct", sig: "home_value_change_real_sig", label: "Change in median home value, {acs} (%, not inflation-adjusted)", labelReal: "Change in median home value, {acs} (%, real, CPI-U adjusted)", mode: "div", fmt: "pct" },
        { key: "rent_change_pct", real: "rent_change_real_pct", sig: "rent_change_real_sig", label: "Change in median gross rent, {acs} (%, not inflation-adjusted)", labelReal: "Change in median gross rent, {acs} (%, real, CPI-U adjusted)", mode: "div", fmt: "pct" },
        { key: "med_home_value", moe: "med_home_value_moe", label: "Median home value (ACS latest, $; tooltip shows margin of error)", mode: "seq", fmt: "usd" }, { key: "med_rent", moe: "med_rent_moe", label: "Median gross rent (ACS latest, $ per month; tooltip shows margin of error)", mode: "seq", fmt: "usd" }],
      rankings: [],
      scatters: [{ x: "price_to_income", y: "pop_change_pct", xl: "Price-to-income ratio", yl: "Population change {pop} (%)" }],
      needs: ["price_to_income"],
      stats: [{ key: "price_to_income", label: "Price-to-income ratio", fmt: "ratio" }, { key: "rent_burden", label: "Median rent as % of income", fmt: "plain" }, { key: "home_value_change_pct", real: "home_value_change_real_pct", label: "Change in median home value (%)", fmt: "pct" }, { key: "rent_change_pct", real: "rent_change_real_pct", label: "Change in median gross rent (%)", fmt: "pct" }],
      findings: ({ S, rows }) => {
        const out = [], m = med(rows.map(r => r.price_to_income));
        if (m != null) out.push(`The median county price-to-income ratio is ${F.ratio(m)}.`);
        const byR = S.regions.filter(r => r.median_price_to_income != null);
        if (byR.length) out.push("Median county ratio by region: " + byR.map(r => `${r.region} ${F.ratio(r.median_price_to_income)}`).join("; ") + ".");
        const g = med(rows.map(r => r.hu_vs_pop_gap)); if (g != null) out.push(`The median county's housing-unit growth ${g >= 0 ? "exceeded" : "fell short of"} its population growth by ${F.num(Math.abs(g))} percentage points (ACS windows).`);
        const c = cr(S, "price_to_income", "pop_change_pct", "price-to-income ratios and population growth move together"); if (c) out.push(c);
        const pi = tcSentence(S, "price_to_income", "Price-to-income ratio", "ratio"); if (pi) out.push(pi + (S.weighted.price_to_income.weighted_median > S.weighted.price_to_income.unweighted_median ? " Residents are concentrated in higher-ratio counties, which is why the resident-weighted figure is higher." : ""));
        const hv = S.weighted && S.weighted.home_value_change_pct, hr = S.weighted && S.weighted.home_value_change_real_pct;
        if (hv && hr) out.push(`Median home values rose ${F.pct(hv.unweighted_median)} in the typical county in nominal terms and ${F.pct(hr.unweighted_median)} after CPI-U adjustment (typical resident: ${F.pct(hv.weighted_median)} and ${F.pct(hr.weighted_median)}). The nominal figure overstates the gain in purchasing power.`);
        const rr = S.weighted && S.weighted.rent_change_real_pct; if (rr) out.push(`Real median rent changed ${F.pct(rr.unweighted_median)} in the typical county and ${F.pct(rr.weighted_median)} for the typical resident, ${S.weighted.rent_change_real_pct.weighted_median > S.weighted.rent_change_real_pct.unweighted_median ? "so real rent increases were larger where more people live." : ""}`);
        [["home_value_change_real_sig", "Home values"], ["rent_change_real_sig", "Rents"]].forEach(([k, l]) => { const t = sigSentence(S, k, l + " (real change)"); if (t) out.push(t); });
        return out;
      },
      caveats: ["Home values are owner-reported. Counties with few owner-occupied homes have noisy estimates.", "Percent changes in dollar values (home value, income) compare two ACS 5-year releases, each expressed in the dollars of its own final year (2019 and 2024). They are not adjusted for inflation between those years, so they mix real change with general price growth: compare counties with each other, not as real gains. A CPI-based adjustment is proposed in analysis/INFLATION_ADJUSTMENT.md but is not yet applied."] },

    { slug: "geography-of-prosperity", num: 5, title: "The Geography of Prosperity",
      short: "Combining population, jobs, income and affordability to separate broad-based growth from growth with strain.",
      question: "Which places combine growth with affordability, and which grow without comparable affordability or opportunity?",
      intro: ["This chapter combines the earlier indicators. The grouping below is a transparent descriptive device: a county is \"Growing\" if both its population growth and its employment growth are above the national county medians, and \"lower cost\" if its price-to-income ratio is at or below the county median.",
              "The medians are thresholds of convenience, not standards of prosperity, and the groups say nothing about why a county sits where it does."],
      measures: [["Typology", "2\u00d72 of growth (population and employment above median) by cost (price-to-income at or below median)."], ["Rank correlation matrix", "Spearman correlations among key indicators; descriptive, not causal."]],
      maps: [{ key: "typology", label: "Growth and cost typology", mode: "cat", fmt: "plain" }, { key: "income_change_pct", real: "income_change_real_pct", sig: "income_change_real_sig", label: "Change in median household income, {acs} (%, not inflation-adjusted)", labelReal: "Change in median household income, {acs} (%, real, CPI-U adjusted)", mode: "div", fmt: "pct" }, { key: "med_income", moe: "med_income_moe", label: "Median household income (ACS latest, $; tooltip shows margin of error)", mode: "seq", fmt: "usd" }],
      rankings: [], scatters: [{ x: "med_income", y: "price_to_income", xl: "Median household income ($)", yl: "Price-to-income ratio" }],
      needs: ["typology"], special: "typology",
      stats: [{ key: "income_change_pct", real: "income_change_real_pct", label: "Change in median household income (%)", fmt: "pct" }, { key: "med_income", label: "Median household income ($)", fmt: "usd" }, { key: "price_to_income", label: "Price-to-income ratio", fmt: "ratio" }],
      findings: ({ S, rows }) => {
        const t = S.typology, out = [];
        if (!t) return out;
        out.push(`Thresholds (national county medians): population change ${F.pct(t.thresholds.pop_change_pct, 2)}, employment change ${F.pct(t.thresholds.emp_change_pct, 2)}, price-to-income ${F.ratio(t.thresholds.price_to_income)}.`);
        out.push(t.groups.map(g => `${g.group}: ${F.int(g.n)} counties, ${F.share(g.pop_share)} of the classified population`).join("; ") + ".");
        const ir = S.weighted && S.weighted.income_change_real_pct, inn = S.weighted && S.weighted.income_change_pct;
        if (ir && inn) out.push(`Median household income rose ${F.pct(inn.unweighted_median)} in the typical county in nominal terms; after CPI-U adjustment the typical county's real change is ${F.pct(ir.unweighted_median)} and the typical resident's is ${F.pct(ir.weighted_median)}.`);
        const sg = sigSentence(S, "income_change_real_sig", "Income (real change)"); if (sg) out.push(sg + " Maps of apparent income gains should therefore be read with the significance filter on.");
        if (rows && rows.length) { const gs = groupProfile(rows, "typology", "dom_mig_rate"); if (gs.length) out.push("Typical resident's cumulative net domestic migration (% of 2020 base) by group: " + gs.map(g => `${g.group} ${F.pct(g.wmed)}`).join("; ") + ". This describes where migrants went in 2020\u20132025; it does not show why."); }
        return out;
      },
      caveats: ["Only counties with complete data on all three indicators are classified.", "Different thresholds would produce different groups.", "Income change is not adjusted for inflation between the two ACS windows (see the Chapter 4 caveat)."] },

    { slug: "future", num: 6, title: "The Future of American Economic Geography",
      short: "What the observed patterns imply, and a clearly labelled mechanical extrapolation.",
      question: "If observed regional patterns persisted, what would they imply, and what would change the picture?",
      intro: ["Forecasting county economies is hard, and this project does not claim to do it. The only projection shown is a mechanical extrapolation: each region's observed compound annual growth rate is extended to 2035. It is an illustration of how persistent trends compound, not a prediction.",
              "It ignores aging, changes in migration policy, housing supply responses, climate and economic shocks. Observed 2020\u2013present growth also includes pandemic-era patterns that may not persist."],
      measures: [["Mechanical extrapolation", "Let g = latest regional population \u00f7 April 1, 2020 estimates base, and let elapsed = (latest year \u2212 2020) + 0.25 years (April 1, 2020 to July 1 of the latest year). The extrapolated population for July 1, 2035 = latest population \u00d7 g raised to the power (2035 \u2212 latest year) \u00f7 elapsed. This holds each region's observed average annual compound growth rate constant for the remaining years."]],
      maps: [], rankings: [], scatters: [], needs: ["pop_change_pct"], special: "scenario",
      findings: ({ S }) => {
        const tot = S.scenario.rows.reduce((a, r) => a + r.pop_2035, 0), out = [S.scenario.note], sc = S.scenario;
        if (sc.elapsed_years != null) out.push(`Method used: growth from ${sc.base_date} to ${sc.latest_date} (${F.num(sc.elapsed_years, 2)} years) is converted to a constant annual compound rate and applied for ${F.num(sc.years_ahead, 0)} more years, to ${sc.target_date} (exponent ${F.num(sc.exponent, 3)}).`);
        const cur = S.regions.reduce((a, r) => a + r.pop_latest, 0);
        out.push("Extrapolated 2035 regional shares: " + S.scenario.rows.map(r => `${r.region} ${F.share(r.pop_2035 / tot)}`).join("; ") + ".");
        out.push("Change in share, latest year to extrapolated 2035: " + S.scenario.rows.map(r => { const c0 = S.regions.find(x => x.region === r.region); return `${r.region} ${F.pct((r.pop_2035 / tot - c0.pop_latest / cur) * 100, 2).replace("%", " pp")}`; }).join("; ") + ". These shifts are the arithmetic consequence of holding 2020\u2013present growth rates constant.");
        const dm = S.regions.map(r => `${r.region} ${F.int(r.dom_mig)}`).join("; "); out.push("What the 2020\u2013present data show about the drivers: net domestic migration by region (people) was " + dm + ", and these flows are zero-sum across regions. Whether they persist depends on the factors listed below, which this site does not model.");
        const hc = S.typology && S.typology.groups.find(g => g.group === "Growing, higher cost"), lc = S.typology && S.typology.groups.find(g => g.group === "Growing, lower cost");
        if (hc && lc) out.push(`Growth and cost overlap: ${F.share(hc.pop_share)} of the typed population lives in growing, higher-cost counties and ${F.share(lc.pop_share)} in growing, lower-cost counties.`);
        return out;
      },
      caveats: ["Not a forecast. No uncertainty interval is attached because the method has no probabilistic model behind it."] },
  ];

  root.CHAPTERS = CHAPTERS; root.F = F; root.regionRows = regionRows; root.W = W; root.med = med;
  root.fmtv = fmtv; root.tipHtml = tipHtml; root.TYP = TYP; root.resolveSpec = resolveSpec; root.statRow = statRow; root.statKey = statKey; root.VIEW_DEFAULT = VIEW_DEFAULT;
  root.detailSections = detailSections; root.sigText = sigText; root.wmed = wmed; root.groupProfile = groupProfile;
  if (typeof module !== "undefined") module.exports = { CHAPTERS, F, W, regionRows, fmtv, tipHtml, TYP, resolveSpec, statRow, statKey, VIEW_DEFAULT, detailSections, sigText, wmed, groupProfile, tcSentence, sigSentence };
})(typeof window !== "undefined" ? window : globalThis);
