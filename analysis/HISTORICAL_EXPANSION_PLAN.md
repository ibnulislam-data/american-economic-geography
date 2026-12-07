# Plan: historical expansion (2000-2025, then 1990-2025)

> **Update (final audit):** the 2000-2025 expansion has since been built, validated and integrated as the History view (see `analysis/HISTORICAL_INTEGRATION_PROPOSAL.md`, `audit/HISTORICAL_VERDICT.md`, `README.md`). Where this plan differs from what was built, the later documents govern; the 1990s county population files were validated but are not displayed. The status line below is the original plan's.

STATUS: plan only. No historical data have been downloaded or integrated. Nothing here is a finding.
Items marked VERIFY must be confirmed against the source before building (file names, variables and coverage were not checked).

## Principles
- Keep every source's own coverage period; never splice series with different definitions without a documented bridge.
- County boundaries change (Connecticut 2022; Virginia independent-city mergers, Alaska, Colorado 2001 Broomfield, others). Every historical table needs a boundary crosswalk or a "not comparable" flag. No silent re-assignment.
- Dollar series use the same index policy as now (real columns beside nominal; primary index preferred, fallback documented).
- Each added source gets: a download audit on the Actions runner, schema checks, reconciliation tests, a row in the data record, and a limitation entry.

## Stage A: 2000-2025 core (highest value, reliable)
| Topic | Source | Coverage to confirm | Notes |
|---|---|---|---|
| Population + components | Census PEP intercensal files 2000-2010 and 2010-2020 plus current vintage | VERIFY file names; 2000 and 2010 are census-anchored | Vintages differ in method; show breaks at 2010 and 2020; residual definitions differ (intercensal has a different residual treatment: VERIFY) |
| Income, housing, rent | ACS 5-year 2009 (2005-2009), 2014, 2019, 2024 non-overlapping periods; decennial 2000 Census (SF3) for 2000 baseline | ACS 5-year starts with 2005-2009; county coverage complete for all counties only from 5-year files | Margins of error available from ACS only; 2000 long-form is a sample with different MOE handling (VERIFY) |
| Employment, establishments, wages | BLS QCEW annual by-industry files 2000-2025 | County annual files exist back to 1990 (VERIFY exact URL pattern); NAICS from 2001, SIC before | 2000 uses SIC; use all-industries totals only to avoid classification breaks |
| Prices | CPI-U (and R-CPI-U-RS when verifiable) annual averages 2000-2025 | BLS API | Real values for every period pair |

## Stage B: 1990-2025 where reliable
- Population: 1990 census counts and 1990s intercensal estimates (VERIFY availability and format). Components of change exist but definitions differ.
- Income/housing: 1990 Census STF3 (median household income 1989 dollars, median home value, median rent). Not ACS-comparable in all concepts (VERIFY).
- Employment: QCEW annual 1990-2000 (SIC). Totals only.
- Likely NOT reliable at county level: ACS-style margins for 1990/2000; establishment births/deaths (BDS starts 1978 but is a separate source family).

## Geographic crosswalk work
1. Build a county-year existence table (FIPS valid by year) from Census county change files (VERIFY source).
2. Flag counties that split, merged, renamed or changed code; compute changes only on stable-FIPS counties; report the excluded list per window.
3. Connecticut: planning-region data cannot be mapped to 1990-2021 counties without a Census-supplied crosswalk (VERIFY existence; decision required before allocating).

## Decisions that need the owner
- Whether to allocate Connecticut planning regions to legacy counties (assumption-heavy) or keep "not comparable".
- Whether to include 1990-1999 where only totals, not components or ACS-style variables, exist.
- Whether the main headline window becomes 2000-2025 (preferred by the brief) or stays 2019/2020-2025.

## Test plan
Synthetic fixtures for each parser; reconciliation of components per vintage; national-total checks against published totals (documented with citation); stable-FIPS tests; no-silent-fill tests; browser smoke tests with a window selector.
