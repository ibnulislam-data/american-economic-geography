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

## Readiness
Data integrity and the History view's separation rules hold up under independent recomputation and tests. Ready to merge on content. Resolve issue 1 first (it is the only item that cannot be undone once published); issues 2-7 can follow after the merge. Publishing is a separate step that needs GitHub Pages enabled and your approval.
