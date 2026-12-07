# Project guide: The Geographic Redistribution of Economic Activity and Prosperity in America

This file is named `PROJECT_GUIDE.md` (not `README.md`) so that copying this project into your existing
GitHub repository does not overwrite your repository's README. Merge the text into your README if you wish.

## What is here

| Path | Purpose |
|---|---|
| `pipeline/build_data.py` | Downloads Census PEP, ACS 5-year and BLS QCEW county data; merges and derives indicators; writes `docs/data/*.json` and `data/processed/counties.csv` |
| `tests/` | Unit tests plus an end-to-end smoke test (synthetic fixtures, network mocked; run `pytest tests`) |
| `docs/` | The website (static HTML/CSS/JS; D3 + TopoJSON). Six chapters, regions/county explorer, methodology, sources, limitations, conclusion |
| `.github/workflows/build-site.yml` | Runs tests and the pipeline on GitHub's servers, commits refreshed data, deploys to GitHub Pages |
| `data/user-provided/` | Integration point for your existing research files (`Economic_Geography_OpEds`) |
| `analysis/` | Reserved for exploratory R/Python work |

## Status: what is real and what is not yet

- **Real data have NOT been retrieved yet.** The build environment had no internet access, so `pipeline/build_data.py`
  has never run against the live Census/BLS servers. `docs/data/` is intentionally empty; until the pipeline runs, every
  chart and finding section shows a "no data in this build" notice. Nothing on the site is a placeholder result.
- Tested here: pipeline parsing and derivation logic and the full pipeline-to-website path on **synthetic** fixtures
  (all passing); every page renders in headless Chromium with no JavaScript errors and no mobile overflow.
- Untested: live downloads (URLs, column names and rate limits may need small fixes after the first real run), the map with
  real county geometry (loaded from a CDN at view time), and the GitHub Actions workflow.
- Not included yet: IRS SOI migration, Census BDS, FHFA HPI, BEA, QCEW by industry, ACS margins of error, and your existing research files.

## Steps to publish (GitHub Desktop)

1. Copy everything in this folder into your local clone of `ibnulislam-data/american-economic-geography`
   (keep your existing `README.md`). Commit and push with GitHub Desktop.
2. On github.com: **Settings -> Pages -> Build and deployment -> Source: GitHub Actions**.
3. **Actions tab -> "Build data and deploy site" -> Run workflow.** It runs the tests, downloads the data, commits
   `docs/data/*.json` and `data/processed/counties.csv`, and deploys the site.
4. Open the Actions log. If a source failed (for example the BLS server rejects automated requests), the site's Methodology
   page lists it under "Data status" with the error text; paste that log or message back to Claude for a fix.
5. Optional: add a free Census API key as a repository secret named `CENSUS_API_KEY`.

## Run locally

```
pip install -r requirements.txt
pytest tests
python pipeline/build_data.py
python -m http.server --directory docs     # open http://localhost:8000
```

## Change history

See `CHANGELOG.md` (Phase 1 corrections) and `analysis/INFLATION_ADJUSTMENT.md` (proposed CPI adjustment, not yet applied).

## Next session

Upload your `Economic_Geography_OpEds` files to `data/user-provided/` (or send them in chat), plus the first Actions
log. Then: integrate IRS migration data separately from Census estimates, add BDS / FHFA / BEA, and write the
research narrative around verified results.
