# Historical audit verdict (2000-2025), rounds 1-3

Evidence: `audit/historical_audit.json`, `audit/HISTORICAL_AUDIT.md`. Nothing here is integrated into the site or pipeline yet.

## Can support 2000-2025
| Dataset | Coverage | Verified | Caveats |
|---|---|---|---|
| Population totals, 2000-2010 intercensal | county, 2000-2010 | files fetch; 2000 SF3 total = PEP Census 2000 pop in all counties | different vintage from evaluation series (see below) |
| Population totals, 2010-2020 intercensal | county, per-state xlsx | CT and AL parse; CT shown as 2010-2019 + 2020 Census | CT is 2010-2020 counties; 2022+ uses planning regions |
| Population totals, 2020-2025 (Vintage 2025) | county, in site already | identity exact in 3,144/3,144 | |
| Population components, 2000-2010 (evaluation file) | county, 3,143 counties | change = natural + net migration + residual exact in 31,430/31,430 county-years; net migration = domestic + international exact; yearly change = NPOPCHG exact | evaluation estimates, NOT intercensal: levels differ from intercensal in 3,093-3,142 counties per year (max abs gap 5,423 in 2000 up to 236,431 in 2010; national sum gap up to -298,873 in 2010). Do not splice levels across vintages. |
| QCEW employment and wages, 1990-2025 | county, every year | county sums (excl. xx999) are 97.1-99.0% of US row | SIC to NAICS break at 2001; unallocated 999 rows; use 2001+ for a consistent industry basis |
| CPI-U 1990-2025 | national | complete when fetched in 10-year chunks | single national factor |
| ACS 5-year | county, 2005-09 through 2020-24 | API works | 2005-09 and 2006-10 era has limited small-county coverage; MOE required; overlapping windows are not independent |
| 2000 Census SF3 (income, home value, rent) | county | API works | concept differences vs ACS; treat as an approximate bridge, not an exact series |

## Cannot (or not yet) support
- 2000-2010 intercensal components: the per-state alldata CSVs are age/sex/race detail (YEAR, AGEGRP, TOT_POP...), no births/migration components. Components for the decade come only from the evaluation file.
- 1990 decennial via API: not available (404).
- Connecticut: county series ends at the 2020 vintage; kept "not comparable" as decided. No allocation of planning regions.
- Boundary-changed counties (AK, SD Oglala/Shannon, VA Bedford, CO Broomfield): FIPS differences verified, but the cause was not citable from the page checked. Flag, do not bridge.
- 1990s county data: files exist (`99c1`-`99c8`, 52 each, i.e. states+DC+US; format confirmed from the Connecticut sample), but full parsing and totals validation have NOT been done. Treat as pending; keep county-level and state/national levels separate.
- Real-dollar income/rent comparison across 2000 vs ACS: not validated.

## Next
1. Parse and validate 1990s files (county sum vs state vs national).
2. Build county-year comparability table with flags.
3. Then propose pipeline integration for approval-free validation steps only; website integration after validation.
