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
  const regionRows = S => S.regions.map(r => ({ ...r, g: (r.pop_latest / r.pop_base - 1) * 100, dm: r.dom_mig / r.pop_base * 100, im: r.intl_mig / r.pop_base * 100, nc: r.natural / r.pop_base * 100 }));

  const CHAPTERS = [
    { slug: "population-migration", num: 1, title: "Population Migration",
      short: "Where population is growing or shrinking, and whether domestic migration, international migration or natural change drives it.",
      question: "Where is population growing and declining across U.S. counties, and how much of that change comes from domestic migration, international migration, and births minus deaths?",
      intro: ["Population change is the most visible sign of geographic redistribution, but it combines three different forces. Domestic migration moves people between places and sums to roughly zero nationally; international migration and natural change (births minus deaths) add to or subtract from the national total.",
              "This chapter uses Census Bureau Population Estimates Program (PEP) county estimates. These are model-based estimates anchored to the 2020 Census, not a count of movers and not tax-return data. IRS Statistics of Income migration data measure something different (changes of address on filed returns) and will be shown separately when integrated."],
      measures: [["Percent change", "Latest July 1 estimate divided by the April 2020 estimates base, minus one. Favors small places."], ["Absolute change", "Residents added or lost. Favors large places. Percent and absolute rankings tell different stories."], ["Net domestic migration rate", "Cumulative estimated net domestic migration since 2020, as a percent of the 2020 base."], ["Net international migration rate", "Same construction using estimated net international migration."]],
      maps: [{ key: "pop_change_pct", label: "Population change, {pop} (%)", mode: "div", fmt: "pct" }, { key: "dom_mig_rate", label: "Net domestic migration, cumulative since 2020 (% of 2020 base)", mode: "div", fmt: "pct" }, { key: "intl_mig_rate", label: "Net international migration, cumulative since 2020 (% of 2020 base)", mode: "div", fmt: "pct" }, { key: "natural_rate", label: "Natural change (births minus deaths), cumulative (% of 2020 base)", mode: "div", fmt: "pct" }],
      rankings: [["pop_gain_abs", "Largest absolute population gains", "int"], ["pop_loss_abs", "Largest absolute population losses", "int"], ["pop_gain_pct", "Fastest-growing counties (2020 base of 10,000+)", "pct"], ["pop_loss_pct", "Fastest-shrinking counties (2020 base of 10,000+)", "pct"]],
      scatters: [{ x: "natural_rate", y: "dom_mig_rate", xl: "Natural change (% of base)", yl: "Net domestic migration (% of base)" }],
      needs: ["pop_change_pct"],
      findings: ({ S }) => {
        const n = S.national, w = S.windows.pop_years, out = [];
        out.push(`The ${F.int(S.n_counties)} counties and county equivalents in the file grew from ${F.int(n.pop_base)} residents (April 2020 base) to ${F.int(n.pop_latest)} (July ${w[1]}), a change of ${F.pct((n.pop_latest / n.pop_base - 1) * 100, 2)}.`);
        out.push(`${F.int(n.counties_gaining)} of ${F.int(S.n_counties)} counties gained population. Among gaining counties, the 50 largest gains account for ${F.share(n.top50_share_of_gross_gain)} of the combined gain.`);
        out.push(`${F.int(n.dom_mig_counties_positive)} counties had positive cumulative net domestic migration. Across all counties, estimated international migration totals ${F.int(n.intl_mig_total)} and natural change totals ${F.int(n.natural_total)}.`);
        out.push("By Census region: " + regionRows(S).map(r => `${r.region} ${F.pct(r.g)} total change (domestic migration ${F.pct(r.dm)}, international ${F.pct(r.im)}, natural ${F.pct(r.nc)} of 2020 base)`).join("; ") + ".");
        return out;
      },
      caveats: ["Connecticut is represented by planning regions in recent Census estimates, so Connecticut may appear without data on county maps that use older boundaries.", "Estimates are revised each vintage; the pipeline records which vintage was retrieved."] },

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
      findings: ({ S }) => {
        const n = S.national, w = W(S), out = [];
        if (n.estabs_base) out.push(`Among the ${F.int(n.n_emp)} counties with usable QCEW data in both years, covered establishments changed from ${F.int(n.estabs_base)} to ${F.int(n.estabs_latest)} (${w.qcew}), ${F.pct((n.estabs_latest / n.estabs_base - 1) * 100)}.`);
        const c = cr(S, "pop_change_pct", "estab_change_pct", "establishment change and population change move together"); if (c) out.push(c);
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
      maps: [{ key: "emp_change_pct", label: "Change in covered employment, {qcew} (%)", mode: "div", fmt: "pct" }, { key: "wage_per_worker", label: "Annual covered wages per worker, latest year ($, nominal)", mode: "seq", fmt: "usd" }],
      rankings: [["emp_change_abs_top", "Largest absolute employment gains", "int"], ["emp_change_abs_bottom", "Largest absolute employment losses", "int"]],
      scatters: [{ x: "pop_change_pct", y: "emp_change_pct", xl: "Population change {pop} (%)", yl: "Employment change {qcew} (%)" }],
      needs: ["emp_change_pct"],
      findings: ({ S }) => {
        const n = S.national, w = W(S), out = [];
        if (n.emp_base) out.push(`Covered employment in the ${F.int(n.n_emp)} counties with data in both years changed from ${F.int(n.emp_base)} to ${F.int(n.emp_latest)} (${w.qcew}), ${F.pct((n.emp_latest / n.emp_base - 1) * 100)}.`);
        out.push("By region: " + S.regions.filter(r => r.emp_base).map(r => `${r.region} ${F.pct((r.emp_latest / r.emp_base - 1) * 100)}`).join("; ") + ".");
        const c = cr(S, "pop_change_pct", "emp_change_pct", "employment growth and population growth move together"); if (c) out.push(c);
        return out;
      },
      caveats: ["Employment is by place of work; population is by place of residence.", "The 2019 baseline predates pandemic disruptions, so the change mixes recovery and longer-run shifts."] },

    { slug: "housing-affordability", num: 4, title: "Housing Affordability",
      short: "How housing costs compare with local incomes, and whether housing supply kept pace.",
      question: "Where is housing expensive relative to income, and did housing growth keep pace with population growth?",
      intro: ["The price-to-income ratio used here is median owner-occupied home value divided by median household income, both from the ACS 5-year estimates. It is a coarse screening measure, not a mortgage-payment or cost-of-living calculation.",
              "FHFA house price indexes and rent data would add price dynamics; they are listed as planned extensions."],
      measures: [["Price-to-income", "Median home value / median household income."], ["Median rent burden", "Median gross rent as a percent of household income (ACS B25071)."], ["Housing-minus-population gap", "Percent growth in housing units minus percent growth in ACS population over the same ACS windows."]],
      maps: [{ key: "price_to_income", label: "Median home value / median household income (ACS latest)", mode: "seq", fmt: "ratio" }, { key: "rent_burden", label: "Median gross rent as % of household income (ACS latest)", mode: "seq", fmt: "plain" }, { key: "hu_vs_pop_gap", label: "Housing-unit growth minus population growth ({acs}, percentage points)", mode: "div", fmt: "pct" }, { key: "home_value_change_pct", label: "Change in median home value, {acs} (%, nominal)", mode: "div", fmt: "pct" }],
      rankings: [],
      scatters: [{ x: "price_to_income", y: "pop_change_pct", xl: "Price-to-income ratio", yl: "Population change {pop} (%)" }],
      needs: ["price_to_income"],
      findings: ({ S, rows }) => {
        const out = [], m = med(rows.map(r => r.price_to_income));
        if (m != null) out.push(`The median county price-to-income ratio is ${F.ratio(m)}.`);
        const byR = S.regions.filter(r => r.median_price_to_income != null);
        if (byR.length) out.push("Median county ratio by region: " + byR.map(r => `${r.region} ${F.ratio(r.median_price_to_income)}`).join("; ") + ".");
        const g = med(rows.map(r => r.hu_vs_pop_gap)); if (g != null) out.push(`The median county's housing-unit growth exceeded its population growth by ${F.num(g)} percentage points (ACS windows; negative values mean housing grew more slowly).`);
        const c = cr(S, "price_to_income", "pop_change_pct", "higher price-to-income ratios and population growth"); if (c) out.push(c);
        return out;
      },
      caveats: ["Home values are owner-reported. Counties with few owner-occupied homes have noisy estimates.", "Nominal growth rates are not inflation-adjusted; use them for within-period comparison across counties, not as real gains."] },

    { slug: "geography-of-prosperity", num: 5, title: "The Geography of Prosperity",
      short: "Combining population, jobs, income and affordability to separate broad-based growth from growth with strain.",
      question: "Which places combine growth with affordability, and which grow without comparable affordability or opportunity?",
      intro: ["This chapter combines the earlier indicators. The grouping below is a transparent descriptive device: a county is \"Growing\" if both its population growth and its employment growth are above the national county medians, and \"lower cost\" if its price-to-income ratio is at or below the county median.",
              "The medians are thresholds of convenience, not standards of prosperity, and the groups say nothing about why a county sits where it does."],
      measures: [["Typology", "2\u00d72 of growth (population and employment above median) by cost (price-to-income at or below median)."], ["Rank correlation matrix", "Spearman correlations among key indicators; descriptive, not causal."]],
      maps: [{ key: "typology", label: "Growth and cost typology", mode: "cat", fmt: "plain" }, { key: "income_change_pct", label: "Change in median household income, {acs} (%, nominal)", mode: "div", fmt: "pct" }, { key: "med_income", label: "Median household income (ACS latest, $)", mode: "seq", fmt: "usd" }],
      rankings: [], scatters: [{ x: "med_income", y: "price_to_income", xl: "Median household income ($)", yl: "Price-to-income ratio" }],
      needs: ["typology"], special: "typology",
      findings: ({ S }) => {
        const t = S.typology, out = [];
        if (!t) return out;
        out.push(`Thresholds (national county medians): population change ${F.pct(t.thresholds.pop_change_pct, 2)}, employment change ${F.pct(t.thresholds.emp_change_pct, 2)}, price-to-income ${F.ratio(t.thresholds.price_to_income)}.`);
        out.push(t.groups.map(g => `${g.group}: ${F.int(g.n)} counties, ${F.share(g.pop_share)} of population`).join("; ") + ".");
        return out;
      },
      caveats: ["Only counties with complete data on all three indicators are classified.", "Different thresholds would produce different groups."] },

    { slug: "future", num: 6, title: "The Future of American Economic Geography",
      short: "What the observed patterns imply, and a clearly labelled mechanical extrapolation.",
      question: "If observed regional patterns persisted, what would they imply, and what would change the picture?",
      intro: ["Forecasting county economies is hard, and this project does not claim to do it. The only projection shown is a mechanical extrapolation: each region's observed compound annual growth rate is extended to 2035. It is an illustration of how persistent trends compound, not a prediction.",
              "It ignores aging, changes in migration policy, housing supply responses, climate and economic shocks. Observed 2020\u2013present growth also includes pandemic-era patterns that may not persist."],
      measures: [["Mechanical extrapolation", "Latest regional population \u00d7 (latest / 2020 base) raised to the power of years remaining to 2035 divided by years elapsed."]],
      maps: [], rankings: [], scatters: [], needs: ["pop_change_pct"], special: "scenario",
      findings: ({ S }) => {
        const tot = S.scenario.rows.reduce((a, r) => a + r.pop_2035, 0), out = [S.scenario.note];
        out.push("Extrapolated 2035 regional shares: " + S.scenario.rows.map(r => `${r.region} ${F.share(r.pop_2035 / tot)}`).join("; ") + ".");
        return out;
      },
      caveats: ["Not a forecast. No uncertainty interval is attached because the method has no probabilistic model behind it."] },
  ];

  root.CHAPTERS = CHAPTERS; root.F = F; root.regionRows = regionRows; root.W = W; root.med = med;
  if (typeof module !== "undefined") module.exports = { CHAPTERS, F, W, regionRows };
})(typeof window !== "undefined" ? window : globalThis);
