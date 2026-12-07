# The Geographic Redistribution of Economic Activity and Prosperity in America

An interactive, county-level research website on where Americans, businesses, jobs and prosperity are moving, built from public Census Bureau and Bureau of Labor Statistics data. Six chapters: population migration, business dynamics, employment, housing affordability, the geography of prosperity, and a clearly labelled mechanical extrapolation.

**Status: research build on the `phase1-corrections` branch. Not published; not merged into `main`.**

## What the data cover (actual, not planned)
| Source | Coverage used |
|---|---|
| Census Population Estimates (Vintage 2025) | April 2020 - July 2025, all counties, with components of change |
| ACS 5-year (Census API) | 2015-2019 and 2020-2024, with 90% margins of error |
| BLS QCEW annual averages | 2019 and 2025, all industries |
| BLS CPI-U (fallback price index) | Annual averages, retrieved at run time |

Longer histories (2000-2025, 1990-2025) are planned, not built: see `analysis/HISTORICAL_EXPANSION_PLAN.md`.

## How to read it
- Nominal dollars are the default. An optional **real** view adjusts for inflation with CPI-U (the preferred R-CPI-U-RS could not be verified for 2024). The national check gives +4.7% real median household income growth versus Census's published +4.4%.
- Summaries show the **typical county** and the **typical resident** (population-weighted); they can differ.
- A significance filter hides ACS changes within sampling error.
- Everything is descriptive. Correlations are not causal; the 2035 table is an extrapolation, not a forecast.
- Connecticut has current values but no change measures (planning regions vs former counties).

## Reproduce
```
pip install -r requirements.txt
export CENSUS_API_KEY=...        # free key from api.census.gov
python pipeline/build_data.py    # writes docs/data/*.json and data/processed/counties.csv
python -m pytest -rs             # unit tests + site JavaScript tests on the real data
python analysis/make_findings.py && python analysis/make_data_record.py
python -m http.server --directory docs
```
GitHub Actions: `real-data-audit.yml` runs the pipeline, tests and a headless-browser test on GitHub's servers and commits results to the feature branch only; `pages.yml` builds and verifies the site and deploys **only** when run manually from `main`.

## Documentation
`PROJECT_GUIDE.md`, `CHANGELOG.md`, `analysis/FINDINGS.md` (generated), `analysis/DATA_RECORD.md` (generated), `analysis/INFLATION_ADJUSTMENT.md`, `audit/` (evidence from real runs).
