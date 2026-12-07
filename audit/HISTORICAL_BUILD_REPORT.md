# Historical pipeline build report (pipeline only; website unchanged)

Source and coverage record (machine-readable): `data/historical/SOURCES_COVERAGE.json`. Rebuild: workflow `historical-build` or `python pipeline/historical.py build|break`.

## Tables written to `data/historical/`
| File | Role | Rows | Counties | Missing |
|---|---|---|---|---|
| qcew_headline_2001_2025.csv | headline employment and wages (NAICS) | 78,025 | 3,121 stable | 0 |
| qcew_context_1990_2000_sic.csv | supplementary (SIC), separate | 34,309 | 3,119 | 0 |
| pop_2000_2010_intercensal.csv | population totals, intercensal | 40,859 | 3,143 | 0 |
| pop_components_2000_2010_evaluation.csv.gz | components and levels, evaluation vintage | 282,870 | 3,143 | 6 |
| pop_2010_2020_intercensal.csv | population totals, intercensal (from per-state xlsx) | 37,716 | 3,143 | 0 |
| pop_2010_2020_vintage2020.csv.gz | postcensal estimates with components | 282,870 | 3,143 | 2 |
| pop_2020_2025_vintage2025.csv | Vintage 2025 (Connecticut planning regions) | 154,056 | 3,144 | 0 |
| acs5_windows.csv | primary income/housing basis: 2005-09, 2010-14, 2015-19, 2020-24, with margins of error | 12,883 | 3,234 | income 1, home value 9, rent 12 |
| census2000_sf3_context.csv | separate context; not comparable to ACS | 3,219 | 3,219 | 0 |

Each population table has exactly one vintage label; none chains levels from another vintage. Missing values stay missing.

## Check 1: does the Vintage 2025 population base equal the 2020 Census count?
**No.** Compared with the April 1, 2020 Census column in the 2010-2020 intercensal workbooks:
- 3,135 counties compared (Connecticut's 8 counties vs 9 planning regions cannot be compared at county level); 2,869 differ; the largest county difference is 4,728.
- National: Vintage 2025 base 331,516,113 vs 331,449,390 in the intercensal workbooks (+66,723, about 0.02%).
- State totals: 50 of 51 differ (Connecticut is compared at state level, which avoids the county/planning-region problem). Example: California 39,555,703 vs 39,538,265.
- Reason (documented by Census): the Vintage 2025 base includes changes from Count Question Resolution, the Post-Census Group Quarters Review and geographic revisions (Census file layout CC-EST2025-ALLDATA; geographic boundaries as of January 1, 2025), and Census says year-to-year comparisons should only be made within the same vintage (Vintage 2025 release, June 25, 2026).
- Handling: no splice at 2020. 2010-2020 changes use the intercensal segment; 2020-2025 changes use Vintage 2025 from its own April 2020 base. The two are shown as separate segments and no 2010-2025 "continuous" change is reported.

## Check 2: size of the 2000/2001 QCEW break
See `analysis/QCEW_BREAK_2000_2001.md`. National gap -0.23 pp (z -1.2, rank 6 of 35): not unusual; county-level change cannot be separated from the 2001 recession.

## Tests
- Full suite on the runner: 85 passed, 0 failed. New: `tests/test_historical.py` (loaders, vintage separation, 2020 tie-out logic, headline panel refusing a window spanning the break, the ACS guard that refuses a 2000 long-form growth rate, saved-table contracts, and coverage-record completeness).
- No file under `docs/` was changed in this stage.
