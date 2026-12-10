# Plain-language visualization pass: final audit (branch `feature/plain-language`)

Not merged, not deployed, GitHub Pages not enabled. Branch is based on `feature/interactive-maps`; `main` and `phase1-corrections` are untouched.

## Completed
| Area | What was done |
|---|---|
| Map legends | Plain key under every map: lightest / middle / darkest colour with units, linear or log, all-periods vs selected-period, capping stated, percentile detail in an expandable note. No "above/below average" wording without a calculated reference (guarded by tests). |
| Tooltips | County, state, measure, value, unit, period (and margin of error where published). |
| Maps | State abbreviations (zoom-aware, toggle), dark state borders, labels never block county clicks. |
| Explanations | "In plain English" blocks (what / measured / finding / why it matters) on maps, rankings, scatters, History charts, Regions & Counties tables; question-style titles; findings computed from data; no causal wording (guarded). |
| County panels | Map Explorer: plain measure, value, period, rank among comparable counties, median county, trend, comparison box, background notes. Chapter-map card: rank, median county, Explorer link. |
| State / U.S. ACS comparison | Published ACS 5-year medians and MOEs for U.S., 50 states, DC, PR (4 windows). Used for income, home value, rent. Never aggregated from counties. Plain-English difference, MOE shown, margin-of-error rule of thumb, dollar-year note, unavailable cases listed. |
| ACS verification | `pipeline/verify_acs.py` re-requested every value from the Census API (one variable at a time): 159 state/U.S. rows and ~9,400 county values per window compared; **0 differences** (`audit/ACS_VERIFICATION.json`, run 48492608334). Same endpoint/vintage/variables for county, state, U.S. |
| Dollar years | Census labels: income = inflation-adjusted dollars of the window's final year; home value and rent = "dollars" (no adjustment stated). Displayed as such. Real view disables state/U.S. comparison (published medians are as released). |
| Background notes | 12 cited notes tagged fact / research finding / data pointer, with limits; county panel, chapters, Sources page. |
| Methodology / Limitations | Plain-English summaries, glossary, new sections on state/U.S. comparisons and on reading legends; new limitations. |
| Regions & Counties | Plain blocks for the regions table and county lookup. |
| Colour accessibility | Simulated protan/deutan/tritan. Typology (min deltaE 18.5 under tritan) acceptable and also named in tooltip/key text. Comparison lines were weak under deutan (deltaE 8.7): now also differ by dash pattern, marker shape and glyph in chips. Sequential YlGnBu and diverging RdBu are CVD-safe. |
| Mobile | 375 px: no sideways scroll on all pages plus Explorer (ACS + 3-county comparison), housing chapter, Regions, Sources, Methodology; panel screenshot reviewed. |
| Tests | 159 pytest; browser smoke and accessibility audit pass locally. |

## Verification
- Runner `real-data-audit` run 48493906662: pytest passed, browser smoke passed; accessibility failed on a heading-level skip in my new Methodology/Limitations blocks (h1 -> h3). Fixed (h2).
- **Re-run 48495286060 (commit 057be44): success.** 159 pytest passed, browser smoke passed, accessibility audit passed (13+ pages, light and dark).
- **Link check:** 64 URLs, 52 reachable. 403 responses from bls.gov and wonder.cdc.gov are the sites refusing automated requests (BLS pages were opened successfully by the search tool; the CDC copy of the Census methods statement was read the same way) and need a manual click. One of my new links (a 2018 Census MOE slide PDF) returned 404 and was removed; the 2025 Census statistical-testing instructions still support the 90%/1.645 statement. Two 404s (Census popest tables page, county-changes page) are older links in the project's existing text/pipeline, not new; they are left for your decision.

## Unresolved / not done
- Rank/median on chapter-map cards cover only counties with a value on that map; chapter pages have no per-county history trend (the Explorer link provides it).
- Source claims in notes were read from official pages or search snippets; only the BLS page was opened in full. Please spot-check before publication.
- Real-data audit does not commit evidence on feature branches by design, so run outputs live in Actions logs.
- U.S. and state medians were not checked against data.census.gov tables by a person; they match the API.

## Known limitations
- A county is part of its state, so no formal significance test is applied; a conservative MOE rule is used and labelled as such.
- ACS windows are not annual and not comparable across windows without the real view (CPI-U fallback).
- Connecticut 2020-2024 planning regions have no matching 2017 shape or prior-county values; state-level CT estimates exist.
- Typology colours rely on tooltip/key text for full CVD distinction.
- Pre-existing: coarse 2017 boundaries; counties.json ~0.9 MB gzipped (used for names).

## Final verification pass
- **Run on exactly `1c4e3cd`:** `real-data-audit` run 48496796728, head SHA `1c4e3cde7e2cb06f68bcd646b61f0b97c9578070`: success. 159 pytest passed, browser smoke passed, accessibility audit passed. Link check: 63 URLs, 52 reachable; the 11 not reachable were 9 bls.gov/CDC pages that answer automated requests with 403 (all opened successfully by hand-style fetch during this review) and 2 code-fragment URLs (below).
- **Background notes re-verified against the opened sources** (all 14 distinct URLs fetched). Corrections made where a note went beyond its source:
  - `qcew-coverage`: BLS page does not say wages follow the worksite; reworded to employer worksite reporting and dropped the residence claim.
  - `housing-supply`: the "suggests, but does not definitively prove" wording is not in the NBER abstract; replaced with the abstract's own claims.
  - `irs-migration`: added the IRS guide's non-filer and mailing-address limits; removed any implication of full county coverage for all years.
  - `bea-county`: removed the residence-vs-workplace statement (the release does not say), kept the quoted definition of personal income.
  - `urban-rural`: added the Census blog's own comparison (about 1,000 areas, 3.5 million people shift to rural under the new population threshold).
  - Unchanged and confirmed: pop-components, vintages, acs-moe, industry-mix, housing-migration, migration-trend, fhfa-hpi.
- **The "two older broken Census links"** were not citations on the site. Both were half-written URL fragments in `pipeline/historical_validation.py` (a base path with a page name added in code) that the link checker read as complete URLs. They now join a host and a path in code, so no half URL appears. At the same time the geography citations were moved to the current canonical Census pages `county-changes/2000.html` and `county-changes/2010.html` (the old dotted form also worked); the "County Population Totals 2020-2025" link on Sources was already live (200).
- **ACS comparisons across all periods:** new exhaustive test checks every county x indicator x window (over 9,000 combinations) against raw arithmetic with the published state and U.S. rows: direction, gap and margin-of-error rule. Every state has a published row.
- **Browser (local, offline harness):** smoke passed (chapter-map card with rank, median county and Explorer link; Map Explorer panel with ACS state/U.S. comparison; Sources page notes; 375 px overflow checks) and accessibility audit passed.
