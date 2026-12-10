/* Plain-English explanations for maps (pure; no DOM). "Measures" and "why it matters" are fixed definitions; "main finding" is computed
 * from the values the map is drawn from, so it can never disagree with the map. Findings are descriptive: they say what the numbers show,
 * never why. */
(function (root) {
  const D = {
    pop_change_pct: ["How much the number of people living in the county changed between two Census population estimates, as a percent of the starting population.", "Growing and shrinking communities need different amounts of housing, schools, roads and jobs."],
    dom_mig_rate: ["People who moved to the county from elsewhere in the U.S. minus people who moved away to elsewhere in the U.S., as a percent of the county's April 2020 population.", "Domestic migration moves people between places without changing the national total, so it shows how Americans are spreading out across the country."],
    intl_mig_rate: ["People who moved to the county from other countries minus those who left for other countries (Census estimate), as a percent of the April 2020 population.", "It shows which places are receiving people from abroad, a source of population change that does not come from other U.S. counties."],
    natural_rate: ["Births minus deaths in the county since April 2020, as a percent of the April 2020 population.", "Natural change shows whether a county's population is replacing itself without any moving."],
    estab_change_pct: ["How the number of business locations (a store, factory or office that pays employees) changed between two years, as a percent. Source: BLS QCEW.", "More or fewer business locations hints at where business activity is expanding or shrinking."],
    emp_change_pct: ["How the number of jobs at businesses covered by unemployment insurance changed between two years, as a percent. It leaves out the self-employed and some government and farm jobs. Source: BLS QCEW.", "Job growth or loss is one of the clearest signs of whether a local economy is expanding."],
    wage_per_worker: ["Total wages paid by employers in the county in a year divided by the number of jobs they report: the average pay per job located in the county, in dollars not adjusted for inflation. It is not household income.", "It shows where jobs pay more or less, though pay also reflects the kinds of jobs and how many hours they involve."],
    wage_change_pct: ["How average pay per job changed between two years, as a percent, in dollars not adjusted for inflation.", "If prices overall rose over the same years, part of this change only keeps pace with higher prices."],
    price_to_income: ["The county's median home value divided by its median household income: how many years of a typical household's income a typical home would cost. 4.0× means about four years of income.", "It is a simple affordability yardstick: higher values mean homes cost more relative to local incomes."],
    rent_burden: ["The middle (median) share of household income that renting households in the county spend on gross rent (Census table B25071).", "Spending a large share of income on rent leaves less for other needs."],
    hu_vs_pop_gap: ["Percent growth in the number of housing units minus percent growth in population over the same ACS windows, in percentage points.", "It compares whether homes were added faster or slower than the number of people. It does not by itself show whether housing is affordable."],
    home_value_change_pct: ["How the median home value changed between two ACS 5-year windows, as a percent, in dollars not adjusted for inflation.", "Changes in home values affect owners' wealth and what newcomers must pay."],
    rent_change_pct: ["How the median monthly rent changed between two ACS 5-year windows, as a percent, in dollars not adjusted for inflation.", "Rent is a large part of many household budgets."],
    income_change_pct: ["How the median household income changed between two ACS 5-year windows, as a percent, in dollars not adjusted for inflation. Half of households earn more than the median, half less.", "Income growth shows how household earnings changed, but prices changed too; compare with the inflation-adjusted option."],
    med_income: ["The middle household income in the county: half of households earn more and half earn less (Census ACS 5-year estimate, with a margin of error).", "It describes typical household resources, not the very high or very low incomes."],
    med_home_value: ["The middle value of owner-occupied homes in the county, as estimated by their owners (Census ACS 5-year estimate, with a margin of error).", "It describes how expensive typical owner-occupied housing is."],
    med_rent: ["The middle monthly rent paid by renters, including utilities (Census ACS 5-year estimate, with a margin of error).", "It describes how expensive typical rental housing is."],
    pop: ["The Census Bureau's estimate of how many people live in the county.", "Population size shows how big a place is, which shapes the services and jobs it needs."],
    emp: ["The average number of jobs at businesses covered by unemployment insurance in the county during the year (BLS QCEW). It leaves out the self-employed and some government and farm jobs.", "It shows where the jobs are, and how large each local job market is."],
    wag: ["All wages paid by employers in the county during the year, in dollars (BLS QCEW). It is a total, so larger counties have larger totals.", "It shows how much money local employers pay out, which is a rough size of the local payroll economy."],
    typology: ["Each county is put in one of four groups. “Growing” means both its population growth and its job growth are above the median county's; otherwise it is “Lagging”. “Higher cost” means its price-to-income ratio is above the median county's; otherwise “Lower cost”.", "It lets you see at a glance where growth and housing costs go together or come apart. The groups describe patterns; they do not explain them."]
  };
  const PRE = [[/^h_emp_/, "emp_change_pct"], [/^h_wag_/, "wage_change_pct"], [/^h_pop_/, "pop_change_pct"], [/^h_sf3_inc/, "med_income"], [/^h_sf3_val/, "med_home_value"], [/^h_sf3_rent/, "med_rent"]];
  const ALIAS = { pop_chg: "pop_change_pct", emp_chg: "emp_change_pct", wpj: "wage_per_worker", wpj_chg: "wage_change_pct" };
  const defOf = key => D[key] || D[ALIAS[key]] || (PRE.find(([re]) => re.test(key)) ? D[PRE.find(([re]) => re.test(key))[1]] : null);
  const num = v => v != null && typeof v === "number" && isFinite(v);
  const q = (s, p) => { const x = (s.length - 1) * p, lo = Math.floor(x), hi = Math.ceil(x); return s[lo] + (s[hi] - s[lo]) * (x - lo); };
  /* spec: { key, mode, label, lowWord, highWord }; vals: array of the map's values (null/undefined where no data); fmt: v => text;
   * cats: for mode "cat", the array of category strings */
  function explainMap(spec, vals, fmt, label) {
    const d = defOf(spec.key), f = fmt || String, ok = (vals || []).filter(num).sort((a, b) => a - b), n = ok.length;
    const out = { what: `A map of U.S. counties, each coloured by: ${label || spec.label}.`, measures: d ? d[0] : (label || spec.label) + ".", why: d ? d[1] : "", finding: "" };
    if (spec.mode === "cat") {
      const c = {}; (vals || []).filter(x => typeof x === "string").forEach(x => c[x] = (c[x] || 0) + 1); const tot = Object.values(c).reduce((a, b) => a + b, 0);
      out.finding = tot ? "Counties by group: " + Object.entries(c).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v.toLocaleString("en-US")} (${(v / tot * 100).toFixed(0)}%)`).join("; ") + "." : "No counties have all the data needed.";
      return out;
    }
    if (n < 5) { out.finding = "Too few counties have a published value to summarise."; return out; }
    const med = q(ok, 0.5), lo = q(ok, 0.05), hi = q(ok, 0.95), miss = (vals || []).length - n;
    if (spec.mode === "div") {
      const up = ok.filter(v => v > 0).length, dn = ok.filter(v => v < 0).length, hw = (spec.highWord || "increase").toLowerCase(), lw = (spec.lowWord || "decrease").toLowerCase();
      out.finding = `Of ${n.toLocaleString("en-US")} counties with data, ${up.toLocaleString("en-US")} (${(up / n * 100).toFixed(0)}%) show ${hw === "increase" ? "an increase" : hw} and ${dn.toLocaleString("en-US")} (${(dn / n * 100).toFixed(0)}%) show ${lw === "decrease" ? "a decrease" : lw}. The middle county's value is ${f(med)}, and the middle 90% of counties range from ${f(lo)} to ${f(hi)}.`;
    } else out.finding = `The middle county's value is ${f(med)}. The middle 90% of the ${n.toLocaleString("en-US")} counties with data range from ${f(lo)} to ${f(hi)}.`;
    if (miss > 0) out.finding += ` ${miss.toLocaleString("en-US")} counties have no value and are grey.`;
    return out;
  }
  /* ranking lists ("top ten") */
  const RANK = {
    pop_gain_abs: ["The ten counties that added the most people between April 2020 and the latest estimate.", "Bar length is the number of people gained. Big counties can add many people while growing slowly in percent terms, so see the percent list too."],
    pop_loss_abs: ["The ten counties that lost the most people over the same period.", "Bar length is the number of people lost."],
    pop_gain_pct: ["The ten fastest-growing counties as a percent of their 2020 population (counties with fewer than 10,000 people in 2020 are left out: tiny counties show huge percentages from small changes).", "Bar length is the percent change in population."],
    pop_loss_pct: ["The ten fastest-shrinking counties as a percent of their 2020 population (counties under 10,000 people are left out).", "Bar length is the percent change in population."],
    estab_change_abs_top: ["The ten counties that added the most business locations between the two years compared.", "Bar length is the number of business locations added."],
    estab_change_abs_bottom: ["The ten counties that lost the most business locations.", "Bar length is the number of business locations lost."],
    emp_change_abs_top: ["The ten counties that added the most covered jobs between the two years compared.", "Bar length is the number of jobs added. Large counties dominate absolute changes."],
    emp_change_abs_bottom: ["The ten counties that lost the most covered jobs.", "Bar length is the number of jobs lost."]
  };
  function explainRank(key, list, fmt) {
    const r = RANK[key], f = fmt || String; if (!r || !list || !list.length) return null;
    const a = list[0], b = list[list.length - 1];
    return { what: r[0], measures: r[1], finding: `${a.name} is first (${f(a.value)}) and ${b.name} is tenth (${f(b.value)}).`, why: "These lists show where the largest changes happened, which is not the same as where change was most unusual for a place of that size. They describe what happened, not why." };
  }
  /* scatter plots: words for a Spearman rank correlation */
  function rhoWords(rho) {
    const a = Math.abs(rho), dir = rho >= 0 ? "positive" : "negative", s = a < 0.1 ? "almost no" : a < 0.3 ? "a weak" : a < 0.5 ? "a moderate" : "a strong";
    return a < 0.1 ? "almost no consistent relationship" : `${s} ${dir} relationship`;
  }
  function explainScatter(xKey, yKey, xLabel, yLabel, rho, n, outliers) {
    const dx = defOf(xKey), dy = defOf(yKey);
    return { what: `Each dot is one county. How far right it sits shows ${xLabel}; how high it sits shows ${yLabel}.`,
      measures: [dx && `${xLabel}: ${dx[0]}`, dy && `${yLabel}: ${dy[0]}`].filter(Boolean).join(" "),
      finding: `Across ${n.toLocaleString("en-US")} counties there is ${rhoWords(rho)} (rank correlation \u03c1 = ${rho.toFixed(2)}). A rank correlation compares how counties rank on each measure: +1 means counties that rank high on one always rank high on the other, 0 means no pattern, and \u22121 means the reverse.${outliers ? " " + outliers.toLocaleString("en-US") + " extreme counties are left off the picture so the rest stays readable, but they are counted in the correlation." : ""}`,
      why: "A pattern across counties can point to something worth investigating. It does not show that one thing causes the other; other factors can drive both." };
  }
  const api = { explainMap, explainRank, explainScatter, rhoWords, defOf, DEFS: D };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ExplainCore = api;
})(typeof window !== "undefined" ? window : globalThis);
