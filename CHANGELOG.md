# Changelog

## Visual redesign (branch `feature/visual-redesign`, from `feature/plain-language`; NOT merged, NOT deployed)
- **Identity:** bright, colourful light mode is the primary look (warm paper, clay, teal, sand, plum); the automatic dark mode is a matching alternative and does not limit the light palette. No manual toggle; the scheme is read at page load, so changing the system setting needs a reload.
- **Type:** Newsreader (headings, prose) and Inter (controls, tables, notes), self-hosted as subset WOFF2 in `docs/assets/fonts/` with their OFL licences (`pipeline/fetch_fonts.py`); no external font requests.
- **Home page:** map-first hero with a headline, plain explanation and a live county population-change map and key; "Start the story" and "Explore every county" buttons; Map Explorer promo.
- **Navigation:** the same 14 links, grouped into "Chapters" and "Method & sources" menus plus History, Regions & Counties and an "Explore the map" button; phones keep the Menu button.
- **Maps and charts:** one shared theme (`docs/assets/theme_core.js`): clay/teal diverging ramp, sand-to-plum sequential ramp (reversed in dark), missing values grey in light and diagonal-striped in dark; legends, tooltips, PNG export and chart colours follow the scheme. Maps still never fill missing values.
- **Phones:** long sections on History, Explorer, Methodology, Sources and Limitations are collapsible with a one-line summary; the introduction, "In plain English" notes and view options stay open; links and county selection open the fold they point to. Desktop is unchanged (always open).
- **Accessibility:** contrast measured for both schemes (text >= 7:1, accent text >= 4.5:1, control borders and focus ring >= 3:1); `tests/test_theme_core.py` guards them.
- **Review follow-ups:** stacked cards for reference tables on phones; PNG export credit line wraps; tests for export background, tooltips and stacked tables in both schemes.
- **Tests:** 164 pytest, browser smoke and accessibility audit pass in light and dark. No data, sources, findings or methodology changed.

## Plain-language visualization pass (branch `feature/plain-language`, from `feature/interactive-maps`; NOT merged, NOT deployed)
- **Maps and legends:** every map has a plain key (lightest, middle and darkest colour in the measure's units; linear or log; all periods or the selected one; capping stated; percentile detail in an expandable note), state abbreviations and dark state borders with a "State names" toggle, and tooltips giving county, state, measure, value, unit and period. No "above/below average" wording unless an average or median was calculated.
- **Explanations:** "In plain English" blocks (what you are looking at, what is measured, main finding, why it matters) under maps, ranking lists, scatter plots, History charts, the Regions & Counties tables and the Methodology/Limitations pages; question-style titles; findings are computed from the data and avoid causal wording.
- **County panels:** plain-English measure, rank among comparable counties, median county, trend, comparison box; the chapter-map card gained rank, median county and a link to the Map Explorer.
- **State and U.S. comparison (new data):** published ACS 5-year medians and margins of error for U.S. and 50 states, DC, PR (`pipeline/state_national_acs.py`, `docs/data/acs_state_us.json`). Never averaged from counties. `pipeline/verify_acs.py` re-requests every county, state and U.S. value from the Census API: 0 differences (`audit/ACS_VERIFICATION.json`). Dollar-year wording follows the Census labels.
- **Background notes:** 12 cited notes (`docs/data/context_notes.json`) in the county panel, chapters and Sources page, tagged documented fact / research finding / data pointer, each with stated limits.
- **Accessibility:** colour-vision review (simulated protan/deutan/tritan); comparison lines also differ by dash pattern and marker shape.
- **Tests:** 159 pytest plus extended browser smoke (including 375 px checks) and accessibility audit.
- No existing data, sources, findings or methodology were changed; Connecticut and boundary-change exclusions and segment separation are unchanged.

## Interactive map upgrade (branch `feature/interactive-maps`; NOT merged, NOT deployed)
- **Maps:** every chapter map upgraded in place: zoom/pan (buttons, drag, pinch, Ctrl/Cmd+scroll, keyboard), county and state search, click/tap selection with a readout, shareable `#county=` links, full screen, PNG export. Touch targets are at least 44 px; plain scrolling still scrolls the page.
- **Map Explorer** (`docs/map-explorer.html`, new): six datasets (QCEW 2001-2025, three separate Census population vintages, ACS 5-year windows, QCEW SIC 1990-2000 as context), indicator and base-year switching, optional real dollars, time slider with play/pause, selected-county panel with margins of error, comparison of up to four counties, CSV download.
- **Geometry:** us-atlas 3.0.1 `counties-10m.json` (ISC licence; Census 2017 cartographic boundaries, 1:10m) vendored in `docs/data/geo/` with licence, attribution and sha256 (`audit/GEOMETRY_AUDIT.json`); topojson-client 3.1.0 vendored. Counties with data but no 2017 shape (Alaska 02063, 02066; Connecticut planning regions) are searchable, shown as "no map shape", never drawn.
- **Integrity:** only published periods are offered; missing values stay missing (grey/blank); no interpolation; segments never chained; no growth across the 2000/2001 break; nominal default.
- **Deferred:** browser location; components-of-change maps for 2000-2020 (pending independent validation of exports); address search; tract data (unavailable).
- **Tests:** 134 pytest (was 117) plus extended browser smoke and accessibility audit.
- No research findings, datasets or existing methodology changed.

## v1.0 repository-readiness cleanup (on `main`; `phase1-corrections` fast-forwarded to match)
- **`real-data-audit.yml`:** the earlier failure was a shallow checkout (`git pull --rebase` on one commit gives add/add conflicts when a run starts from `main`). Now: full-history checkout; evidence is committed to the branch the run started from (`main` or `phase1-corrections`; any other branch skips the commit); only the evidence commit is replayed on top of newer commits with this run's files winning on conflict; push is never forced and retries up to five times. The other three bot workflows also got a full-history checkout.
- **Run verified:** three dispatches from `main`; the last two committed evidence with no conflict (117 tests, browser smoke and accessibility audit passed on the runner).
- **External link check** (`pipeline/check_links.py`, evidence in `audit/LINK_CHECK.json`) added to the audit run.
- **Citation fix (text only, no data values):** county-change source URLs used `county-changes/2000.html`; the live pages are `county-changes.2000.html` and `.2010.html`. Corrected in `pipeline/historical_validation.py`, `data/historical_audit/geography_events.json` and `docs/data/history_summary.json`.
- **Inventory:** source URLs were truncated to 95 characters (producing dead links); now complete.
- No research findings, datasets, methodology or site features changed.

## v1.0 release-polish pass (on `main`)

Narrow pass; no research, data, methodology or limitation text changed.
- **Privacy:** removed a local macOS username and filesystem path from `data/user-provided/README.md`; a repo-wide search found no other tracked occurrence, and a test now guards against local paths. The old line still exists in earlier commits (it is a path, not a credential); history was not rewritten again.
- **Overview question:** now asks where people, businesses, jobs and opportunities are growing or declining and how the geographic distribution of prosperity has changed, without implying causes.
- **Mobile navigation:** below 760 px the 13 links collapse behind a Menu button that shows the current page; it is keyboard operable, sets `aria-expanded`, closes on Escape, and opens as a two-column grid of 44 px touch targets. Without JavaScript, and on wider screens, the full list shows. No page was removed.
- **Scope wording:** the Overview page gained an Integrated / Not integrated panel; the README, generated inventory and Chapter 1 note state plainly that Census BDS, FHFA HPI, IRS SOI migration and BEA regional data are not integrated and that no figure comes from them. The README status line was corrected (the branch is merged into `main`; nothing is published).
- **Tests:** one new text/privacy test (117 total); the browser smoke now checks the 375 px menu (13 links, open/close, Escape, no sideways scroll) and the desktop nav.

## Phase 1 corrections

Scope: fixes and clarifications only. No pages removed or redesigned; no real data in the repository was touched (there is
none yet); no synthetic data is written to `docs/data/` or `data/processed/`.

### Fixed
- **Chapter 5 typology map hover tooltip** threw `TypeError: n.toFixed is not a function` (a numeric formatter was applied to a
  category label). `fmtv`, `tipHtml` and `TYP` now live in `docs/assets/chapters.js`; `app.js` uses them. `fmtv` also now returns
  an em dash for non-finite numbers instead of text such as "Infinity%".
- **Population components did not reconcile with total change.** Components summed 2021+ only (omitting Census's April-June
  2020 period) and dropped the residual. They now cover April 1, 2020 to July 1 of the latest year and include `RESIDUAL`.
  **Research-definition change (intentional):** `dom_mig`, `intl_mig`, `natural` and their `_rate` fields now include the
  April-June 2020 period, so values differ slightly from the previous definition. New fields: `residual`, `residual_rate`,
  `components_gap`; new summary blocks `reconciliation` and `national.residual_total`.
- **Scenario description now matches the code.** Calculation unchanged (verified against the legacy expression); the elapsed time
  is (latest year - 2020) + 0.25 years and the target date is July 1, 2035. Parameters are exposed in `summary.json` and shown on
  Chapter 6.
- **"Nominal" wording corrected** for ACS dollar changes (each ACS release is in its own final-year dollars). Text only; no
  calculation changed.

### Added
- `pipeline/inflation.py` and `analysis/INFLATION_ADJUSTMENT.md`: proposed CPI adjustment method; helper functions are tested but
  not yet used by the pipeline.
- Tests: `test_js_helpers.py`, `test_population_reconciliation.py`, `test_scenario.py`, `test_inflation.py`; fixtures in
  `test_pipeline.py` and `test_end_to_end.py` updated to the full Census column layout (synthetic, test-only).

### Not verified
All of the above has been exercised only on synthetic test fixtures. Nothing has run against live Census, ACS or BLS data.

## Phase 2 (in progress) — real-data audit
- Added `pipeline/audit_sources.py` and `.github/workflows/real-data-audit.yml` (feature branch only; no deploy).
- First real run: Census PEP and BLS QCEW OK; ACS blocked by missing API key. See `audit/PHASE2_REPORT.md`.
- Fixed: pipeline ACS download failed on GitHub runner because the API key secret carried whitespace; key is now stripped. Pipeline now reports the Census API's actual error page title (test added; 29 tests).
- Milestone: first complete real-data run (Census PEP V2025 + ACS 2015-2019 & 2020-2024 + QCEW 2019 & 2025), 3,144 county-level rows. ACS dollar changes are still NOT inflation-adjusted; do not present them as real changes.
- Inflation: CPI-U fallback implemented (BLS API, fetched at run time). R-CPI-U-RS: BLS 2019 annual value seen (376.5) but 2024 not verifiable from an official source, so not used. Real columns added beside nominal ones; national validation vs Census-published +4.4% (ours +4.7%, tolerance 0.5 pp, passed). Site default remains nominal.
- Added ACS margins of error, significance flags (90%), population-weighted summaries, `analysis/make_findings.py` -> `analysis/FINDINGS.md` (generated from pipeline output). 39 tests.

## Phase 3 — website integration (feature branch)
- View bar (nominal default; real/CPI-U, typical county/resident, significance filter) on chapters and explorer, shareable through the URL hash.
- Typical-county vs typical-resident panel in each chapter; ACS margin-of-error tooltips; click-through county profiles; regional comparison chart; explorer map of any measure.
- Data-driven findings extended for all six chapters; interpretive clauses are conditional on the numbers.
- Methodology shows inflation status, significance results and the missing-data record from the pipeline output; Limitations and Sources updated.
- `.github/workflows/pages.yml` (build and verify; deploy only manually from main). Headless-browser smoke test `tests/browser/smoke_browser.py` run on the Actions runner (12 pages, no console errors; toggles, filter, profiles verified).
- New: `analysis/HISTORICAL_EXPANSION_PLAN.md`, `analysis/make_data_record.py`; tests `tests/test_site_views.py` (48 tests total).
- Fixed: weighted summary omitted several displayed measures; the real-data test caught it.

## Historical audit (rounds 1-3)
- Added `pipeline/audit_historical.py`, `historical-audit.yml`; evidence in `audit/`. Verdict: `audit/HISTORICAL_VERDICT.md`.
- Fixed component-column names (no underscore) in the identity probe; identities exact for 2000-2010.
- Nothing integrated into the site.

## Historical validation and comparability
- Added `pipeline/historical_validation.py`, `historical-validation.yml`, `tests/test_historical_validation.py` (17+ tests; full suite 68 passed).
- 1990s county population validated against state and national totals (51/51 states exact). QCEW 1990-2025 county/state/national consistency documented.
- County-year comparability table with documented geography events (Connecticut, Broomfield, Bedford, Clifton Forge, Oglala Lakota, Kusilvak, Valdez-Cordova, Alaska, Puerto Rico).
- Integration proposal written for review: `analysis/HISTORICAL_INTEGRATION_PROPOSAL.md`. Nothing integrated into the website.

## Historical loaders (pipeline only)
- Added `pipeline/historical.py`, `historical-build.yml`, `tests/test_historical.py`; tables in `data/historical/`; coverage record `SOURCES_COVERAGE.json`.
- Vintage 2025 April 2020 base differs from the 2020 Census count (documented; no splice). QCEW 2000/2001 break quantified (national gap within normal range; county effect confounded with the 2001 recession).
- Headline employment window set to 2001-2025; 1990-2000 SIC kept separate. ACS windows primary; 2000 long-form context only.
- No website change.

## History view (validated historical data integrated into the site)

### Added
- **History page** (`docs/history.html`, `docs/assets/history.js`, `docs/assets/history_core.js`): interactive, filterable charts, county
  comparison and maps. Headline 2000-2025 with 2019-2025 highlighted; 1990-2000 shown as separate supplementary context.
- Employment/wages: 2001-2025 (NAICS) headline and 1990-2000 (SIC) context are separate charts; no growth rate is computed across the
  2000/2001 break (`HC.guardEmployment`).
- Population: three separate vintage segments (2000-2010 and 2010-2020 intercensal, Vintage 2025 for 2020-2025); change only inside a segment;
  segment lines are never joined; component identity gap shown (0 in all segments).
- Income/housing: ACS 5-year windows with margins of error and significance; the 2000 long-form is shown as values only, with no change function.
- Connecticut ("not comparable") and boundary-change counties are flagged everywhere; missing values are never filled.
- Chapter notes, home-page card, county record in the explorer, and updated methodology/limitations/sources text.
- `pipeline/history_export.py` writes `docs/data/history.json` and `history_summary.json` from `data/historical/`; the historical-build workflow regenerates them.
- Tests: `tests/test_history_js.py` (Node, 9), `tests/test_history_export.py` (data contracts and static wiring), History block in `tests/browser/smoke_browser.py`.

### Not verified here
Map rendering and the explorer record need topojson from the CDN and were checked only by the runner browser smoke test.

## Final audit fixes
- **Mobile:** control labels no longer force horizontal scrolling at phone width (all 13 pages now fit 375 px); a mobile no-overflow check was added to the browser smoke test.
- **Workflows:** bot workflows now share one concurrency group and rebase before pushing (a push race had rejected a run); `real-data-audit` fails the job when pytest or the browser smoke test fails (the evidence is still committed first); `pages.yml` runs configure/upload only on `main`, so it no longer fails on every feature-branch push, and it checks the history files.
- **Docs:** README and PROJECT_GUIDE no longer say real data are missing, the history is only planned, or deployment is via a `build-site.yml` that does not exist; status notes added to the inflation and historical-expansion documents; `.gitignore` added.

## Large population tables compressed
- `pop_components_2000_2010_evaluation.csv` (43 MB) and `pop_2010_2020_vintage2020.csv` (40 MB) are now stored as lossless `.csv.gz` (about 1.5 MB each). Decompressed bytes are identical to the former CSVs (SHA-256 recorded in `SOURCES_COVERAGE.json`); `history.json` regenerates byte-for-byte unchanged.
- `pipeline/historical.py` writes them with a fixed gzip header time, so a rebuild gives identical decompressed content (verified: the runner's fresh build matches the recorded SHA-256; compressed bytes can differ slightly between zlib versions); the exporter reads them through pandas unchanged. Tests now require the files to exist (no skip), reject a leftover uncompressed copy and check the recorded hashes and row counts.
- Git history was also rewritten earlier (author/committer emails normalised to the account's GitHub noreply address); commit hashes changed, contents did not.
- Removed three tracked macOS `.DS_Store` files (root, `data/`, `docs/`); `.gitignore` blocks them.

## Pre-publication review (v1.0 release candidate)
- **Accessibility:** skip-to-content link; consistent `:focus-visible` ring; 24 px minimum touch targets; correlation-matrix cells now choose light or dark text from their background (two cells failed WCAG contrast); the scatter plots have accessible names; History period cards no longer skip a heading level; `aria-live` on the county detail and comparison panels; `<noscript>` message on every page; map note explains the keyboard route (county search and ranking tables). New `tests/browser/a11y_audit.py` (headings, names, contrast in light and dark, skip link, keyboard focus) runs in the real-data workflow.
- **Performance:** the methodology, sources and limitations pages no longer download the county file or D3/TopoJSON (0.06 MB instead of 1.27 MB); the data pages show a "Loading data" status until the data arrive. Measurements are in `audit/FINAL_AUDIT.md`.
- **Integrity:** `tests/test_site_text.py` checks for causal/forecast wording, required limitation disclosures, README-versus-files consistency, and that no private files are tracked. `tests/browser/inventory.py` counts what is actually rendered.
- **Evidence:** browser-smoke output no longer includes per-request server log lines.
