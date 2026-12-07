"""Generate analysis/FINDINGS.md from docs/data/summary.json and meta.json. Every number comes from the pipeline output;
nothing is typed in. Descriptive only: associations are not causal. Run: python analysis/make_findings.py"""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]
S = json.loads((R / "docs/data/summary.json").read_text()); M = json.loads((R / "docs/data/meta.json").read_text())
N, W, I = S["national"], S["weighted"], M["inflation"]
def f(x, d=1): return f"{x:,.{d}f}"
def pc(a, b): return (a / b - 1) * 100
L = ["# Findings from real data (descriptive; generated, do not edit by hand)", "",
     f"Sources retrieved {M['retrieved_utc']}. Windows: population {S['windows']['pop_years']}, ACS 5-year {S['windows']['acs']} (non-overlapping "
     f"periods ending in those years), QCEW {S['windows']['qcew']}. {S['n_counties']} county-equivalents. Connecticut has no change measures "
     "(planning-region vs legacy-county mismatch).", "",
     "## 1. Population and migration (Census PEP, Apr 2020 - Jul 2025)",
     f"- U.S. population rose from {N['pop_base']:,.0f} to {N['pop_latest']:,.0f} ({pc(N['pop_latest'], N['pop_base']):.2f}%).",
     f"- Components summed over all counties: natural change {N['natural_total']:,.0f}, net international migration {N['intl_mig_total']:,.0f}; "
     f"domestic migration nets to zero nationally by construction; Census residual total {N['residual_total']:,.0f}.",
     f"- {N['counties_gaining']:,} of {S['n_counties']:,} counties gained population; the 50 largest gains account for {N['top50_share_of_gross_gain']*100:.1f}% of all gross county gains.",
     f"- Reconciliation: components match total change exactly in {S['reconciliation']['n_exact']:,} of {S['reconciliation']['n_checked']:,} counties.",
     "- Regions (population change %, net domestic migration): " + "; ".join(
         f"{r['region']} {pc(r['pop_latest'], r['pop_base']):.2f}% ({r['dom_mig']:,.0f})" for r in S["regions"]) + ".",
     f"- Typical county vs typical resident: median county population change {f(W['pop_change_pct']['unweighted_median'],2)}%, "
     f"population-weighted median {f(W['pop_change_pct']['weighted_median'],2)}%. Resident-weighted growth is higher because larger counties grew faster on average.", "",
     "## 2. Jobs and establishments (BLS QCEW covered employment, 2019 - " + str(S['windows']['qcew'][1]) + ")",
     f"- Covered employment {N['emp_base']:,.0f} to {N['emp_latest']:,.0f} ({pc(N['emp_latest'], N['emp_base']):.2f}%) in {N['n_emp']:,} counties with both years; "
     f"establishments {N['estabs_base']:,.0f} to {N['estabs_latest']:,.0f} ({pc(N['estabs_latest'], N['estabs_base']):.2f}%).",
     f"- Median county employment change {f(W['emp_change_pct']['unweighted_median'],2)}%; weighting counties by 2020 population instead gives a median of {f(W['emp_change_pct']['weighted_median'],2)}%.",
     f"- Average wage per covered worker, nominal change: median county {f(W['wage_change_pct']['unweighted_median'],1)}%; after CPI-U adjustment (QCEW years): median county "
     f"{f(W['wage_change_real_pct']['unweighted_median'],1)}%, population-weighted median {f(W['wage_change_real_pct']['weighted_median'],1)}%. "
     f"{I.get('caveat_2025','')}", "",
     "## 3. Housing and incomes (ACS 5-year; real = CPI-U-adjusted, fallback index)",
     f"- National median household income validation: ours {I['validation']['our_real_change_pct']}% vs Census-published {I['validation']['census_published_pct']}% "
     f"(gap {I['validation']['gap_pp']} pp, tolerance {I['validation']['tolerance_pp']} pp, passed={I['validation']['passed']}). Census uses R-CPI-U-RS; this project uses CPI-U, so real figures are close approximations, not Census's own.",
     f"- Median county real income change {f(W['income_change_real_pct']['unweighted_median'],1)}% (nominal {f(W['income_change_pct']['unweighted_median'],1)}%); "
     f"home values {f(W['home_value_change_real_pct']['unweighted_median'],1)}% real; rents {f(W['rent_change_real_pct']['unweighted_median'],1)}% real "
     f"(population-weighted: {f(W['rent_change_real_pct']['weighted_median'],1)}%).",
     "- Statistical significance (90% margins, non-overlapping periods): " + "; ".join(
         f"{k.replace('_change_real_sig','')} {v['share_significant']*100:.1f}% of {v['n_testable']:,} counties" for k, v in S["significance"].items()) +
     ". Most counties' income changes are within sampling error; home-value increases are widespread and mostly significant.",
     f"- Price-to-income: median county {f(W['price_to_income']['unweighted_median'],2)}, resident-weighted median {f(W['price_to_income']['weighted_median'],2)}; "
     f"median rent burden {f(W['rent_burden']['unweighted_median'],1)}% of income (weighted {f(W['rent_burden']['weighted_median'],1)}%).", "",
     "## 4. Typology (descriptive 2x2: growth above medians in BOTH population and employment x price-to-income vs median)"]
for g in S["typology"]["groups"]:
    L.append(f"- {g['group']}: {g['n']:,} counties, {g['pop_share']*100:.1f}% of the typed population.")
L += ["", "## 5. Rankings (largest absolute gains / losses)",
      "- Gains: " + "; ".join(f"{x['name']} ({x['value']:,.0f})" for x in S["rankings"]["pop_gain_abs"][:5]),
      "- Losses: " + "; ".join(f"{x['name']} ({x['value']:,.0f})" for x in S["rankings"]["pop_loss_abs"][:5]), "",
      "## Interpretation limits",
      "- Spearman correlations in `summary.json` are associations across counties, not causal effects.",
      "- The Chapter 6 2035 figures are a mechanical extrapolation of the 2020-2025 growth rate, not a forecast.",
      "- Population estimates are model-based estimates, not counts; ACS values are survey estimates with margins of error.",
      "- Not covered: 1990-2019 history, boundary changes before 2020, industry detail, housing permits, commuting."]
(R / "analysis/FINDINGS.md").write_text("\n".join(L) + "\n")
