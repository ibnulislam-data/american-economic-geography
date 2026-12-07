# Historical pipeline integration proposal (for review; nothing implemented, nothing on the live site)

Branch `phase1-corrections`. Evidence: `audit/HISTORICAL_VERDICT.md`, `audit/HISTORICAL_VALIDATION.md`.

## 1. Principles
1. **Segments, not a spliced line.** Every source has its own period and vintage. The site shows each segment on its own, labelled with source and vintage. No chart draws a line across a source change.
2. **Compare changes inside a vintage; compare levels only across census anchors.** Levels from different estimate vintages differ (evaluation vs intercensal population differ in about 3,100 counties per year; the gap reaches 236,431 in one county in 2010). Census-year anchors do tie out: 2010 Census population is identical in the 2000-2010 and 2010-2020 intercensal files (0 mismatches in 3,139 merged counties); Census 2000 population equals the 2000 long-form total in every county.
3. **Stable-FIPS panel for any multi-year county comparison.** Only the 3,121 counties flagged `stable_fips_no_documented_change` and observed in every year enter a continuous 2000-2025 panel. Everything else is shown separately and labelled.
4. **No imputation, no allocation.** Missing stays missing and is counted. Connecticut counties and planning regions are never bridged.
5. **Every historical view carries its limits** (coverage, break years, vintage) on the page and in `meta.json`.

## 2. Which indicators can support a continuous 2000-2025 comparison
| Indicator | Continuous 2000-2025? | Plan |
|---|---|---|
| Employment and wages (QCEW), stable-FIPS counties | **Yes for 2001-2025 industry-agnostic totals; 2000 is a SIC-basis year.** | Use all-industries totals only. Show 2000 to 2001 as a flagged break; headline growth windows start in 2001, or 2000 with a visible caveat. Do not publish industry detail across 2000/2001. County sums are never used as national totals. |
| Population totals | **Yes as segments anchored on census years** (2000, 2010, 2020): 2000-2010 intercensal, 2010-2020 intercensal, 2020-2025 Vintage 2025. | Report decade changes within each segment. Do not chain levels across a segment unless the 2020 anchor tie-out is verified (not yet: Vintage 2025 base vs 2020 Census count is a pending check). |
| Population components (births, deaths, migration) | **No.** Separate periods. | 2000-2010 from the evaluation file (identities exact, but its levels differ from intercensal levels), 2010-2020 from the 2020 vintage, 2020-2025 from Vintage 2025. Shown as three panels, rates not summed across them. |
| Income, home value, rent (ACS 5-year) | **No continuous annual series.** Windows: 2005-09 to 2020-24, overlapping. | Compare non-overlapping windows only (e.g. 2005-09, 2010-14, 2015-19, 2020-24), significance-tested with margins of error. No 2000 bridge on the headline view. |
| Income, home value, rent: 2000 Census long-form | **Supplementary only** | An optional "2000 to 2005-09" contrast with a concept-difference notice and no significance claim. |
| Real dollars (CPI-U) | Yes (1990-2025 complete) | Same rules as the existing real view; one national factor; nominal stays the default. |
| 1990s county population and QCEW | **Supplementary context, separate** | Own panel labelled "1990s, different vintage and geography". County, state and national levels remain separate. No cross-over charts. |
| Connecticut | **No** | "Not comparable" label on every historical county view; planning regions only in the periods where they exist. |

## 3. How sources connect without inventing a trend
- Joins are done on FIPS plus an explicit status from `county_year_comparability.csv`; rows whose status is not stable are excluded from panel statistics, not recoded.
- Recoded same-area counties (Shannon to Oglala Lakota, Wade Hampton to Kusilvak) may use an explicit, documented crosswalk. Splits, merges and new counties do not.
- Series that change basis (QCEW SIC to NAICS in 2001; PEP vintages; ACS windows) get a visible break marker. No chart interpolates across a break.
- Growth rates are computed within a segment and presented as separate numbers. A "2000-2025" figure is only shown where one source covers the whole span for the same counties (QCEW all-industries employment and wages).
- Known artefact guarded against: the QCEW county share of the national total falls from 98.8% in 2000 to about 97% in 2025 because unallocated rows begin in 2001; all county statistics use county data only.
- Two things are not yet quantified: the size of the SIC/NAICS break in all-industries employment (BLS bridge not obtained here), and the Vintage 2025 base vs 2020 Census tie-out.

## 4. Implementation plan (each step is tested, committed to this branch, and reported)
1. `pipeline/historical.py`: loaders returning tidy county-year tables with `source`, `vintage`, `geography_status`; unit tests with synthetic fixtures.
2. Extend the runner workflow to produce `docs/data/historical/*.json` (new files only; existing outputs untouched).
3. Add a pending-check probe for the 2020 anchor tie-out and for the 2000/2001 QCEW break.
4. Site: a separate "History" view with a period selector (2001-2025 headline, 2000-2010 / 2010-2020 / 2020-2025 segments, 1990s supplement), segment-aware charts, break markers, and the geography-status legend. Defaults unchanged.
5. Tests: Python, JS helpers, browser smoke test on the runner; no existing test removed.
6. Docs: methodology, limitations, sources, CHANGELOG updated in the same commits.

## 5. Status after user decisions (2026-12-07)
Decided: headline 2001-2025 with 1990-2000 as separate supplementary SIC context; ACS 5-year windows primary with the 2000 long-form as separate context and no cross-source growth; pipeline-only work approved. Pending checks done: see `audit/HISTORICAL_BUILD_REPORT.md` (2020 base does not equal the 2020 Census count; 2000/2001 break not distinguishable at the national level).

## 6. Original decision list (answered)
- (a) Headline start year for employment and wages: 2001 (uniform NAICS basis, recommended) or 2000 with a visible break?
- (b) Whether 2000-Census-to-ACS income and housing contrasts should appear at all, or only the ACS-window comparisons?
- (c) Approve starting implementation steps 1-3 (pipeline only, no website change).
