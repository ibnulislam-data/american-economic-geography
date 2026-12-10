# The Geographic Redistribution of Economic Activity and Prosperity in America

An interactive, county-level research website on where Americans, businesses, jobs and prosperity are moving, built from public Census Bureau and Bureau of Labor Statistics data. Six chapters: population migration, business dynamics, employment, housing affordability, the geography of prosperity, and a clearly labelled mechanical extrapolation.

**Status: Version 1.0 release candidate on `main`. Not published: GitHub Pages is not enabled and nothing is deployed. The interactive-map upgrade below lives on the branch `feature/interactive-maps` and is not merged.**

## What the data cover (actual, not planned)
| Source | Coverage used |
|---|---|
| Census Population Estimates (Vintage 2025) | April 2020 - July 2025, all counties, with components of change |
| ACS 5-year (Census API) | 2015-2019 and 2020-2024, with 90% margins of error |
| BLS QCEW annual averages | 2019 and 2025, all industries |
| BLS CPI-U (fallback price index) | Annual averages, retrieved at run time |

**History view (`docs/history.html`)**, from `data/historical/` (see `data/historical/SOURCES_COVERAGE.json`): QCEW employment and wages 2001-2025 (NAICS, headline) and 1990-2000 (SIC, separate context; never joined across the 2000/2001 break); Census population estimates in three separate vintage segments (2000-2010 and 2010-2020 intercensal, Vintage 2025 for 2020-2025); ACS 5-year windows 2005-2009 to 2020-2024 with margins of error; 2000 Census long-form values as non-comparable context. The 1990s county population files were validated but are not displayed. Connecticut and boundary-change counties are excluded from the historical employment panels. Validation: `audit/HISTORICAL_VALIDATION.md`, `audit/HISTORICAL_BUILD_REPORT.md`, `analysis/QCEW_BREAK_2000_2001.md`.

Exact counts of datasets, maps, charts and controls are in `analysis/PROJECT_INVENTORY.md` (generated from the data files and from what the browser actually renders). Accessibility, performance and integrity checks: `audit/FINAL_AUDIT.md`.

**Not included in this version:** Census Business Dynamics Statistics, FHFA House Price Index, IRS Statistics of Income migration data and BEA regional data. They are listed as possible future work on the Sources page; no figure on the site comes from them. The business chapter uses QCEW establishment counts (net change only), and migration is measured with Census estimates, not tax returns.

## Interactive maps (branch `feature/interactive-maps`)
Every county map can be zoomed and panned (buttons, drag, pinch or Ctrl/Cmd+scroll, keyboard), searched by county or state name, selected by click or tap, shown full screen and saved as an image. The new **Map Explorer** page (`docs/map-explorer.html`) steps county maps through time and compares up to four counties. It offers only periods the sources publish; each dataset (QCEW 2001-2025, three Census population vintages, ACS windows, QCEW 1990-2000 as context) is separate, missing values stay missing and nothing is interpolated. County boundaries are the Census Bureau's 2017 cartographic files (via us-atlas, ISC licence), kept in `docs/data/geo/` with an audit. Counties-only: no tract data. Components of population change before 2020 are not mapped until their exports are independently validated. See `analysis/PROJECT_INVENTORY.md` (section D) and `audit/GEOMETRY_AUDIT.json`.

## Plain-language layer (branch `feature/plain-language`, not merged)
Every map has a plain-English key, tooltips and county panels state measure, value, unit and period, and charts carry question titles and "In plain English" blocks. Income, home-value and rent comparisons with the state and U.S. use the Census Bureau's published medians (verified against the API; see `audit/ACS_VERIFICATION.json`). Cited background notes are in `docs/data/context_notes.json`. See `audit/PLAIN_LANGUAGE_AUDIT.md`.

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
