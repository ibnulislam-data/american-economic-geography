# Final project-wide audit (phase1-corrections)

Scope: check, fix clear bugs and documentation inconsistencies, report the rest. No features added. `main` untouched, nothing merged, published, deployed; GitHub Pages not enabled.
Limit of independence: the audit was run by the same assistant that built the History view, with fresh scripts rather than the build's own tests. It is not a human or third-party review.

## Results by question
1. **Chapters and History page.** Every page renders with no console errors or "undefined/NaN/[object" text (runner smoke test, real data). Chapter statistics recompute from `data/processed/counties.csv` (national population 331,516,113 to 341,784,857, +3.10%; 3,144 rows; 9 Connecticut rows with no change measures; 3,132 counties with employment). History employment uses 3,121 stable counties, so 2019-2025 employment is +3.66% there versus +3.67% in Chapter 3; both are labelled with their county sets.
2. **Traceability.** `tests/test_history_export.py` recomputes the History totals from the CSVs in `data/historical/` (employment, wages, population segments, ACS medians, component identity gap 0). Chapter numbers come from `summary.json`/`counties.json`, written by `pipeline/build_data.py`. Static pages hard-code almost no statistics; the one external figure (Census: real median household income +4.4%, 2015-2019 to 2020-2024) was confirmed on the Census press release dated 29 Jan 2026.
3. **Interactions.** Browser smoke test (runner): nominal/real toggle, significance filter, resident weighting, region and measure filters, county pick and comparison, map redraw and tooltip, explorer click and record, URL-hash state. Not covered: History map variable select/tooltip, keyboard-only use, touch gestures.
4. **Historical vs recent.** NAICS 2001-2025 and SIC 1990-2000 are separate charts; population is three separate vintage segments; the 2000 long-form has no change function; enforced in code and by tests.
5. **Docs vs implementation.** Found and fixed stale claims (see below). Methodology, limitations and sources pages match what is implemented.
6. **Tests.** 108 pass locally and on the runner; browser smoke test passes with real data.
7. **Mobile / accessibility / performance / links.** Bug found and fixed: at 375 px every chapter, the explorer and History scrolled sideways (wide control labels). All 13 pages now fit (runner-verified). All internal links, scripts and anchors resolve; every page has a language, title, viewport tag and one h1 (added by JavaScript); all form controls are labelled; tables have headers. Not done: automated contrast or screen-reader testing, real-network performance timing.
8. **Workflows.** No workflow can deploy from this branch (deploy requires `main`, manual dispatch, `deploy=true`). Found and fixed: bot workflows could race (one push was rejected); `real-data-audit` reported success even if tests or the browser test failed; `pages.yml` failed on every push because Pages is not enabled. No workflow deletes data; they only `git add` named paths.
9. **Repository hygiene.** No secrets found (the audit logs record only the key's length). No duplicate datasets (identical-hash check). See open issues for the rest.

## Fixes made in this audit
- CSS: control labels wrap at phone width; mobile no-overflow check added to the smoke test.
- Workflows: shared concurrency group, rebase before push, fail-on-test/smoke-failure step, Pages configure/upload only on `main`, history files checked.
- Docs: README and PROJECT_GUIDE rewritten where they said real data were missing, history was only planned, or a non-existent workflow deploys to Pages; status notes on the inflation and historical-plan documents; CHANGELOG; `.gitignore`.

## Open issues, ranked
1. **Personal email in commit metadata.** Two commits were authored with a personal email address (the others used noreply addresses). This becomes visible if the repository is public. Needs your decision (rewrite the branch history before merging, or accept). Not changed.
2. **Tracked junk and bulk data.** `.DS_Store` (root and `data/`) is tracked; `data/historical` holds about 121 MB of CSVs, including 42 MB and 39 MB intermediate population files. Under GitHub's limits but heavy; consider removing `.DS_Store` and moving the two large intermediates to releases/LFS. Not changed (needs your approval to delete).
3. **Methodological caveats that must stay visible (not new, all documented):** real values use CPI-U, not R-CPI-U-RS (national check +4.7% vs Census +4.4%); the 2025 CPI-U carries a missing-October-2025 caveat; Vintage 2025's 2020 base differs from the 2020 Census count; the 2000/2001 QCEW break cannot be separated from the 2001 recession; county sums are not national totals; Connecticut has no change measures. I found no new major methodological problem.
4. **Accessibility gaps not tested:** colour contrast, screen-reader reading of charts (they have labels, with tables alongside), keyboard-only map use; 3-5 small tap targets per page; pages are blank without JavaScript (no noscript message).
5. **Performance:** pages load about 8 MB of JSON (`counties.json` 5 MB, `history.json` 3.3 MB) plus D3/TopoJSON from CDNs; not timed on a slow network.
6. **Pipeline step tolerance:** `build_data.py` is run with `|| true` in the audit workflow, so a pipeline crash is caught only indirectly by the tests.
7. **Coverage:** only Chromium was tested; only 1 of the 15 external source links was opened (the sandbox blocks census.gov and bls.gov; the rest were not checked for liveness); older point-in-time reports in `audit/` (e.g. PHASE2_REPORT, REAL_DATA_AUDIT) describe earlier states.

## Follow-up (resolved after this audit)
Issue 1: history rewritten on `main` and `phase1-corrections` (all emails now the account's GitHub noreply address; contents, names, dates and messages unchanged; old-history backup kept outside the repository). Issue 2 (large files): the two largest tables are now lossless `.csv.gz`; `.DS_Store` removal is still pending approval.

## Release-polish pass (after the pre-publication review)

Items: local path removal, causal-neutral Overview question, collapsible phone navigation, integrated versus not-integrated wording. Research, historical data, methodology and limitations were not changed. 117 tests pass; the offline browser smoke and accessibility audit pass locally; the runner repeats the real-data pipeline, smoke (including the 375 px menu check) and accessibility audit.
Remaining notes: (1) the removed local path still appears in earlier commits (a path only; no credential or email); (2) the earlier GitHub cached-commit purge request is still the author's to make; (3) Pages remains disabled; nothing was published.

## Repository-readiness cleanup

- **Workflow:** root cause was a shallow checkout; fixed as described in the changelog. Verified by runs dispatched from `main` that committed fresh evidence without conflict.
- **Branches:** `main` and `phase1-corrections` are at the same commit (zero differences, code, data and audit evidence alike). Future automated runs may add audit-only commits to whichever branch they start from.
- **Local path:** absent from all current tracked files (the only mentions are the guard test and this note's description). It remains in earlier commits; history was not rewritten again.
- **External links (runner check, 47 distinct URLs after excluding generated evidence): 40 reachable.** Not confirmed by the automated check: (a) four `bls.gov` / `data.bls.gov` pages answer automated clients with HTTP 403. Three (`/cew/`, `/cpi/`, the R-CPI-U-RS page) were confirmed by a separate fetch (a stored copy, so recency is not guaranteed). Not verified: `https://data.bls.gov/cew/data/files/` and `https://www.bls.gov/cpi/research-series/home.htm` (the latter is used only in the audit script). (b) Two URLs are prefixes that code completes at run time (`.../demo/popest/` + page name; `.../county-changes` + `.<decade>.html`), so the bare prefix returning 404 is expected; they are not user-facing links. Links in the generated `audit/` evidence were not rechecked as user links, and some are truncated there for display.
- **Real broken citation found and fixed** (county-change pages; see changelog).

## Readiness
Data integrity and the History view's separation rules hold up under independent recomputation and tests. Ready to merge on content. Resolve issue 1 first (it is the only item that cannot be undone once published); issues 2-7 can follow after the merge. Publishing is a separate step that needs GitHub Pages enabled and your approval.


---

# Pre-publication review (v1.0 release candidate)

Reviewer: the same assistant that built the project (not an independent human review). Environment: Linux sandbox, headless Chromium; real-data runs on GitHub Actions. No GitHub Pages, publishing or deployment was done at any point.

## Readiness
Release candidate: **ready to publish on content, with the limitations below disclosed.** Data integrity rules, historical separation, Connecticut handling and CPI-U/ACS caveats hold under tests and recomputation. The remaining risks are about presentation reach (screen-reader access to maps, load time on slow connections), not about the findings.

## 1. State
Evidence commits from the audit workflow (four files under `audit/`) were useful as the record of the run on merged `main`, so they were integrated by fast-forward with all history kept. Working tree clean before changes.

## 2. Accessibility (automated, all 13 pages, light and dark; `tests/browser/a11y_audit.py`, also run on the runner)
Fixed: no skip link (added); correlation-matrix cells with dark text on dark colours failed contrast (text colour now chosen from the cell colour; 2 cells, both modes); scatter plots had no accessible name; History skipped a heading level; touch targets under 24 px (links and radio labels now at least 24 px; the 18 px radio buttons sit inside 24 px labels); no consistent focus ring (added `:focus-visible`); no message without JavaScript (added `<noscript>` text on every page); county detail and comparison panels now announce updates (`aria-live`).
After fixes: one h1 per page, no skipped heading levels, every chart/map SVG named, every control named, no contrast failures, visible focus on the first 40 keyboard stops per page.
Not resolvable here: the county **maps are pictures**: individual counties cannot be reached by keyboard or screen reader on the map itself. Mitigation: the Regions & Counties page offers a county search, a sortable county table and ranking tables that expose the same values, and the maps' notes say so. Hover tooltips have no keyboard equivalent. Not tested: real screen readers (NVDA, VoiceOver), Safari and Firefox, Windows high-contrast mode.

## 3. Performance (measured, headless Chromium, local server with gzip, throttled profile 1.6 Mbps and 150 ms round trip; these are lab numbers, not user data)
| Item | Raw | Gzipped (what GitHub Pages sends) |
|---|---|---|
| `counties.json` | 5.19 MB | 0.93 MB |
| `history.json` | 3.35 MB | 1.39 MB |
| all JavaScript and CSS together | 0.15 MB | 0.04 MB |

| Page group | Transferred | Time to settle, throttled |
|---|---|---|
| Methodology, Sources, Limitations (after) | 0.06 MB | about 1.5 s |
| Same pages (before this review) | 0.99 to 1.27 MB | about 6.2 s |
| Overview, Explorer, Conclusion | 1.27 MB | about 6.2 s |
| Six chapters | 1.27 MB | about 6.2 s (content appears after the data arrive; a "Loading data" status shows at about 0.6 s) |
| History | 2.66 MB | about 13.4 s |
Unthrottled local load of every page settles in 0.6 to 0.9 s. The "8 MB" figure was decoded size; the transfer is about 1.3 MB per data page and 2.7 MB for History, and browsers cache the files after the first visit. Tried and reverted: fetching the History file in parallel with the county file (time to first content got worse on a constrained link, total unchanged). The data files already use rounded numbers and no whitespace; a smaller History payload would need a columnar file format, which is a larger change left for after release.

## 4. Research integrity
Checked and unchanged: findings text is generated from `summary.json` (there are almost no hard-coded statistics in static pages; the one external figure, Census's +4.4% real income, was confirmed on its press release); no causal or forecast wording (new test `tests/test_site_text.py`); the 2035 table is labelled a mechanical extrapolation, not a forecast; Connecticut, boundary changes, Vintage differences, the 2000/2001 break, CPI-U substitution (national check +4.7% vs Census +4.4%, 2025 CPI caveat), ACS 90% margins of error and the significance rule are disclosed on Methodology, Limitations or Sources and enforced in code (historical tests). Open wording issue for you: the Overview question asks "what explains the geographic redistribution of prosperity?", which reads as a causal ambition while the site makes no causal claims. I did not change your research question.

## 5. Security and repository
No secrets in the tree or in any commit (patterns for API keys, tokens, private keys, 40-character keys, `key=` URLs); workflows read the Census key only from the repository secret and logs record its length only. No `.DS_Store` or private files tracked (`.gitignore` blocks them; a test enforces it). Public data files contain a Census Bureau contact address only. `data/user-provided/README.md` names a local folder path that includes a macOS user name; harmless but you may prefer to edit it. Workflows: nothing deploys from branches; deployment needs a manual run from `main` with `deploy=true`; bot workflows are serialized and rebase before pushing; third-party actions are pinned by version tag, not by commit hash (acceptable for this scope). After the branch is retired its path-triggered workflows go dormant; the audit can still be run from the Actions tab.
**Old commit hashes.** History was rewritten so that every commit uses the account's GitHub noreply address. Before the rewrite, the first two commits (starting `145584b` and `898d165`) carried a personal email. GitHub still serves old commits by hash until it garbage-collects them. To request removal: open a request at support.github.com/contact (topic: remove sensitive data from a repository), give the repository name and those two hashes, state that it is a personal email exposure and ask that the unreferenced commits and cached views be purged; also turn on "Keep my email addresses private" and "Block command line pushes that expose my email". Anyone who cloned before the rewrite still has the old history.

## 6. Testing
116 tests pass locally and on the runner (pipeline, JavaScript helpers on real data, historical data contracts, site-text integrity). Real-data pipeline run and browser smoke test passed on the runner; the smoke test covers all 13 pages, maps, nominal/real, significance filter, weighting, region and measure filters, county pick and comparison, explorer detail, URL-hash state, and 375 px layout of every page. The accessibility audit also passed on the runner. Not completed: Firefox/Safari, real screen readers, real-device touch testing, field performance data.

## 8. Portfolio inventory and first-visitor review
Exact dataset and visualization counts are in `analysis/PROJECT_INVENTORY.md`, generated from the data files and from the pages as rendered on the runner: 13 pages, 10 county map panels offering 55 selectable map views, 13 SVG charts (8 on History), 12 ranked bar lists, 19 tables, 14 dropdowns, 7 checkboxes, 2 search boxes. Six chapters plus History, Regions & Counties, Methodology, Sources, Limitations and Conclusion.
First-visitor review: the Overview states the question, shows four real numbers, links all chapters and carries the research standards; every chapter leads with its question, definitions and generated findings; the History page opens with the three periods and labels every series with source, vintage and classification. Weak spots: 13 navigation items wrap to three rows on a phone; there is no "start here" or "about the author" section; the Overview says nothing about the project's purpose beyond the question; there is no downloadable data or citation guidance.
Stronger portfolio (no new scope proposed here, only options): add an About/How-to-cite page with a short author note and a "key findings in five bullets" summary on the Overview; a collapsible mobile menu; a downloadable CSV of the displayed county table; a short methods note showing one worked reproducible example (for a finance/accounting audience: how real-dollar conversion and margin-of-error significance are computed); a one-page PDF or README GIF of the History view; and a written reflection on what the data cannot show.

## Remaining limitations and unresolved issues
1. Maps are not keyboard or screen-reader explorable (alternatives provided). 2. History loads 2.7 MB (13 s on the throttled profile). 3. Only Chromium tested. 4. External source links: three were opened and loaded (the Census 2020s county population-totals page, the BLS R-CPI-U-RS page and the Census ACS press release); the others (FHFA, IRS, BEA, BLS CEW/CPI, Census BDS and ACS API pages, D3, GitHub) could not be fetched from this environment and were not checked for liveness. 5. Wording question on the Overview (see section 4). 6. All earlier methodological caveats stand: CPI-U instead of R-CPI-U-RS; Vintage 2025 base differs from the 2020 Census count; 2000/2001 QCEW break confounded with the 2001 recession; county sums are not national totals; Connecticut has no change measures. 7. The old commit hashes remain reachable on GitHub until Support purges them.


## Addendum: interactive map upgrade (feature branch only)
Developed on `feature/interactive-maps`; `main` and `phase1-corrections` untouched; nothing merged or deployed. Geometry licence, vintage (2017), size (842 KB raw) and checksum verified in `audit/GEOMETRY_AUDIT.json`. 134 tests, browser smoke and accessibility audit pass locally (offline, vendored geometry) and on the runner for the earlier phases; the final runner dispatch is recorded in the release report. Limits: 2017 boundaries; Chugach and Copper River (02063, 02066) and Connecticut planning regions have data but no shape; ACS values are 5-year windows, not annual.

## Addendum: plain-language pass (feature branch only)
See `audit/PLAIN_LANGUAGE_AUDIT.md`. Nothing merged or deployed.
