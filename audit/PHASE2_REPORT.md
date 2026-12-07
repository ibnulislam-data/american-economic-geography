# Phase 2 — initial real-data audit (automated run on GitHub Actions, 2026-12-07 UTC)

Evidence files: `audit/real_data_audit.json`, `audit/REAL_DATA_AUDIT.md`, `audit/pipeline_run_log.txt`, `audit/pytest_output.txt`.

| Source | Result | Actual coverage |
|---|---|---|
| Census PEP Vintage 2025 (`co-est2025-alldata.csv`) | Downloaded, 3,144 county rows | Apr 1 2020 base to Jul 1 2025; Connecticut = 9 planning regions (codes 110-190) |
| BLS QCEW open-data API, 2019 and 2025 | Downloaded (also 2023, 2024) | Annual averages, all industries; 2019 baseline IS available through the API (earlier expectation was wrong) |
| BLS QCEW annual ZIPs 2019, 2025 | Reachable (150 MB / 120 MB) | Not needed for the county total; kept for later industry detail |
| Census ACS 5-year API | **FAILED** all queries: "Missing Key" HTML | Needs a free `CENSUS_API_KEY` (not available to the pipeline yet) |
| us-atlas county map (jsDelivr) | Downloaded | 3,231 shapes; Connecticut = 8 legacy counties (09001-09015) |

Real-data checks passed: 28/28 pytest on the runner; component reconciliation exact in all 3,144 counties (max gap 0);
Autauga County matches the earlier hand check (dom 2,285 / intl 359 / natural 421 / residual 50).
Real totals: population 331,516,113 (Apr 2020) to 341,784,857 (Jul 2025); employment (QCEW, 2019 to 2025) 143.2M to 148.5M.

Known problems: (1) ACS missing, so income/housing/rent chapters and the typology have no real data. (2) Connecticut: map uses
legacy counties, PEP/QCEW 2025 use planning regions, QCEW 2019 has no planning-region base, so Connecticut has no employment change
and is grey on maps. Default treatment: label "not comparable". (3) Pipeline output currently in `docs/data` is PEP+QCEW only and
partial; it must not be presented as complete findings.

Needs the owner: create a free key at https://api.census.gov/data/key_signup.html and add it as repository secret `CENSUS_API_KEY`
(Settings > Secrets and variables > Actions). The workflow already reads it.

## Update — all core sources integrated (automated runner, 2026-12-07 UTC)
ACS now downloads (issue was whitespace in the stored key; fixed). `docs/data/meta.json`: popest ok, acs_new ok, acs_base ok, qcew_new ok, qcew_base ok.
Windows: population Apr 2020-Jul 2025; ACS 2015-2019 vs 2020-2024; QCEW 2019 vs 2025. 3,144 county-equivalents, 29/29 tests pass (synthetic fixtures + runner).
Missing values (real data gaps, not filled): ACS income base 11 counties; employment base 12; typology undefined for 17.
Connecticut: ACS 2020-2024 and PEP use 9 planning regions; ACS 2015-2019 uses 8 legacy counties, so Connecticut has current values but NO change measures.
Not yet done: inflation-adjusted columns (CPI source probe added), margins of error, population-weighted statistics, 2000/1990 coverage.

## Update — inflation, margins of error, weighting
See CHANGELOG and `analysis/FINDINGS.md`. CPI-U fallback validated nationally (+4.7% vs Census +4.4%, within the pre-set 0.5 pp). The share of counties with a significant real income change under our test (29.9%) is consistent with Census's statement that most counties (71.7%) had no significant change. Real values are not the site default; the website has not yet been wired to display real or MOE columns.
