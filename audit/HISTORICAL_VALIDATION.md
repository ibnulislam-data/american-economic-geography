# Historical validation results (1990s and 2000-2025)

Evidence files: `audit/historical_validation.json`, `audit/historical_validation_pep.json`, `data/historical_audit/` (QCEW county-year file,
county-year comparability table, geography events). Produced by `pipeline/historical_validation.py` on a GitHub runner. Nothing is on the website.

Scope note: the 1990s *county files that exist at Census* are population estimates (PEP). 1990s *employment* is QCEW. Both were validated.

## 1. 1990s county population (PEP `99c1`, `99c2`)
- 51 of 51 state-level files parsed (50 states + DC; Puerto Rico returned 404). 3,141 counties.
- County sum vs published state total for July 1, 1999: exact in 51/51 states (`st-99-01`) and again in `st-99-02`.
- Sum of states = sum of counties = 272,690,813, equal to the United States row.
- These are the same estimate release, so this proves the parse and the file's internal consistency, not accuracy. The April 1990 base column was not independently checked.
- Level separation: county, state and national figures were compared as checks only and are stored separately. No series combines them.

## 2. QCEW employment, 1990-2025 (county vs state vs national)
- 36 of 36 years downloaded; 0 errors.
- County sums (excluding unallocated "999" rows) as a share of the national row: 98.95%-99.62% in 1990-1999, 97.01%-99.11% in 2000-2025.
- Unallocated rows: none through 2000, 52 in 2001, 51 in 2024. The county share therefore *falls* after 2001 because of the reporting category, not because the economy changed. County sums must never be used as a proxy for national employment.
- State rows sum to about 100.6%-100.85% of the national row (53 state-level rows are present; why they exceed 100% was not investigated).
- Missing or non-positive county employment: 15 county-years in 36 years (all carry a disclosure code); none are filled.

## 3. County-year geographic comparability (`county_year_comparability.csv`)
- 3,240 FIPS appear in QCEW at some point 1990-2025; 3,202 appear in all 36 years.
- For 2000-2025: 3,121 counties have a stable FIPS, no documented boundary event, and employment observed in all 26 years (0 missing values).
- Not comparable or flagged: Connecticut (8 counties through 2023, 9 planning regions only in 2024-2025 in QCEW), Broomfield and its four parent counties, Bedford city/county, Clifton Forge/Alleghany, Oglala Lakota/Shannon, Kusilvak/Wade Hampton, Valdez-Cordova and its two successors, several Alaska reorganisations, and Puerto Rico (in QCEW and ACS, absent from PEP county files and the 1990s files).
- Each status cites a Census, Federal Register or NCHS page (`geography_events.json`). Where the exact date of an Alaska change was not re-verified, the table says so.

## 4. Tests
- Full suite: 68 passed, 0 failed, 0 skipped on the local run after the last change. The runner executes the 17 historical-validation tests first on every run.
- New: `tests/test_historical_validation.py`: parsing, level separation, sum checks, QCEW 999 exclusion and missing-value handling, event and Connecticut rules, saved-table integrity, and static checks that the audit script cannot print the key or impute.
- Limit: `audit_historical.py` runs its network probes when imported, so its tests are static (syntax, unique names, no key printing, no imputation). Its behaviour is verified by the runner output, not by unit tests.
