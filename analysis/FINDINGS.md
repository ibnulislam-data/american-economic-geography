# Findings from real data (descriptive; generated, do not edit by hand)

Sources retrieved 2026-12-07. Windows: population [2020, 2025], ACS 5-year [2019, 2024] (non-overlapping periods ending in those years), QCEW [2019, 2025]. 3144 county-equivalents. Connecticut has no change measures (planning-region vs legacy-county mismatch).

## 1. Population and migration (Census PEP, Apr 2020 - Jul 2025)
- U.S. population rose from 331,516,113 to 341,784,857 (3.10%).
- Components summed over all counties: natural change 1,939,907, net international migration 8,328,837; domestic migration nets to zero nationally by construction; Census residual total 0.
- 1,845 of 3,144 counties gained population; the 50 largest gains account for 39.9% of all gross county gains.
- Reconciliation: components match total change exactly in 3,144 of 3,144 counties.
- Regions (population change %, net domestic migration): Midwest 1.11% (-512,765); Northeast 0.74% (-1,504,304); South 5.98% (3,157,525); West 1.94% (-1,140,456).
- Typical county vs typical resident: median county population change 1.02%, population-weighted median 2.14%. Resident-weighted growth is higher because larger counties grew faster on average.

## 2. Jobs and establishments (BLS QCEW covered employment, 2019 - 2025)
- Covered employment 143,198,362 to 148,450,874 (3.67%) in 3,132 counties with both years; establishments 9,416,903 to 10,749,545 (14.15%).
- Median county employment change 1.55%; weighting counties by 2020 population instead gives a median of 3.14%.
- Average wage per covered worker, nominal change: median county 32.0%; after CPI-U adjustment (QCEW years): median county 4.8%, population-weighted median 3.9%. The 2025 CPI-U annual average is reported by BLS although October 2025 was not collected (lapse in appropriations); treat real wage change to 2025 with that caveat.

## 3. Housing and incomes (ACS 5-year; real = CPI-U-adjusted, fallback index)
- National median household income validation: ours 4.7% vs Census-published 4.4% (gap 0.3 pp, tolerance 0.5 pp, passed=True). Census uses R-CPI-U-RS; this project uses CPI-U, so real figures are close approximations, not Census's own.
- Median county real income change 3.4% (nominal 26.8%); home values 18.3% real; rents 1.1% real (population-weighted: 6.2%).
- Statistical significance (90% margins, non-overlapping periods): income 29.9% of 3,132 counties; home_value 72.7% of 3,128 counties; rent 32.5% of 3,125 counties. Most counties' income changes are within sampling error; home-value increases are widespread and mostly significant.
- Price-to-income: median county 2.93, resident-weighted median 3.92; median rent burden 27.6% of income (weighted 30.5%).

## 4. Typology (descriptive 2x2: growth above medians in BOTH population and employment x price-to-income vs median)
- Growing, higher cost: 835 counties, 47.5% of the typed population.
- Growing, lower cost: 240 counties, 2.9% of the typed population.
- Lagging, higher cost: 728 counties, 37.6% of the typed population.
- Lagging, lower cost: 1,324 counties, 12.0% of the typed population.

## 5. Rankings (largest absolute gains / losses)
- Gains: Harris County, Texas (314,618); Maricopa County, Arizona (264,256); Collin County, Texas (230,978); Denton County, Texas (162,816); Montgomery County, Texas (160,643)
- Losses: Los Angeles County, California (-322,480); Cook County, Illinois (-84,385); Kings County, New York (-82,328); Bronx County, New York (-66,308); San Francisco County, California (-52,471)

## Interpretation limits
- Spearman correlations in `summary.json` are associations across counties, not causal effects.
- The Chapter 6 2035 figures are a mechanical extrapolation of the 2020-2025 growth rate, not a forecast.
- Population estimates are model-based estimates, not counts; ACS values are survey estimates with margins of error.
- Not covered: 1990-2019 history, boundary changes before 2020, industry detail, housing permits, commuting.
