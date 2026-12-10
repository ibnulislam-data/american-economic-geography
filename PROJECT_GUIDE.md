# Project guide: The Geographic Redistribution of Economic Activity and Prosperity in America

This file is named `PROJECT_GUIDE.md` (not `README.md`) so that copying this project into your existing
GitHub repository does not overwrite your repository's README. Merge the text into your README if you wish.

## What is here

| Path | Purpose |
|---|---|
| `pipeline/build_data.py` | Downloads Census PEP, ACS 5-year and BLS QCEW county data; merges and derives indicators; writes `docs/data/*.json` and `data/processed/counties.csv` |
| `tests/` | Unit tests, JavaScript tests and data-contract tests (run `pytest tests`); `tests/browser/smoke_browser.py` is the Playwright check |
| `docs/` | The website (static HTML/CSS/JS; D3 + vendored TopoJSON). Six chapters, History view, Map Explorer (time slider, comparison), regions/county explorer, methodology, sources, limitations, conclusion. Map code: `assets/map.js` (component), `map_core.js` and `atlas_core.js` (tested logic), `atlas.js` (Map Explorer page); boundaries in `data/geo/` |
| `.github/workflows/` | See the workflow table below |
| `data/user-provided/` | Integration point for your existing research files (`Economic_Geography_OpEds`) |
| `analysis/` | Reserved for exploratory R/Python work |

## Status (updated in the final audit)

- Real data **have** been retrieved and validated, on GitHub Actions runners (the author's sandbox has no access to census.gov or bls.gov).
  `docs/data/` holds the real site data; `data/historical/` holds the validated historical tables; `audit/` holds the run logs and reports.
- Tested: 134 automated tests (on the map branch; 117 on main) (pipeline logic, JavaScript helpers on the real data, historical data contracts) and a headless-Chromium
  smoke test of every page and the main interactions, run by `.github/workflows/real-data-audit.yml`.
- Nothing is published. The site is not deployed, `main` is untouched, and GitHub Pages is not enabled. `pages.yml` can deploy only when run
  by hand from `main` with `deploy=true`.
- Not included: IRS SOI migration, Census BDS, FHFA HPI, BEA, QCEW by industry, and the author's own earlier research files (`data/user-provided/`).

## Workflows (`.github/workflows/`)

| File | What it does |
|---|---|
| `real-data-audit.yml` | Audits sources, runs the pipeline and all tests, runs the browser smoke test, commits evidence and `docs/data` to the feature branch |
| `historical-validation.yml`, `historical-audit.yml` | Validate 1990s files and build the comparability table (evidence only) |
| `historical-build.yml` | Builds `data/historical/` and regenerates `docs/data/history*.json` |
| `pages.yml` | Verifies the site; deploys only from `main`, manually, with `deploy=true` |

## Run locally

```
pip install -r requirements.txt
pytest tests
python pipeline/build_data.py
python -m http.server --directory docs     # open http://localhost:8000
```

## Plain-language layer (feature/plain-language)
`legend_core.js` (keys), `explain_core.js` (plain-English findings), `context_core.js` (ranks, state/U.S. comparison), `docs/data/context_notes.json` (cited notes), `docs/data/acs_state_us.json` (published state/U.S. ACS medians; export with `pipeline/export_acs_state_us.py`; verify with `pipeline/verify_acs.py`).

## Change history

See `CHANGELOG.md` (Phase 1 corrections) and `analysis/INFLATION_ADJUSTMENT.md` (CPI adjustment method; the optional real-dollar view is implemented).

## Next steps (not started)

Integrate the author's own research files (`data/user-provided/`), then consider IRS migration, BDS, FHFA and BEA data as separate, clearly labelled sources.
Publishing requires enabling GitHub Pages and merging to `main`, both of which need the owner's explicit approval.
