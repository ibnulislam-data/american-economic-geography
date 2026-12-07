# Data record (generated; do not edit by hand)

Retrieved 2026-12-07. 3144 county-equivalents.

## Sources and actual coverage
| Source | Status | Coverage used |
|---|---|---|
| Census Population Estimates Program, Vintage 2025, county totals and components | ok | population 2020-2025; county components |
| ACS 5-year estimates 2020-2024 (B01003, B19013, B25077, B25064, B25071, B25001) | ok | ACS 5-year ending 2024 |
| ACS 5-year estimates 2015-2019 | ok | ACS 5-year ending 2019 |
| BLS QCEW annual averages 2025, all industries, total covered | ok | QCEW annual 2025 |
| BLS QCEW annual averages 2019, all industries, total covered | ok | QCEW annual 2019 |

## Prices
- Index: CPI-U (BLS series CUUR0000SA0, annual average)
- R-CPI-U-RS is the preferred index but its 2024 annual value could not be verified from an official source; CPI-U is the documented fallback.
- Factors: {'acs': 1.2269916333212076, 'qcew': 1.259277078272842}
- National validation: {'our_real_change_pct': 4.7, 'census_published_pct': 4.4, 'gap_pp': 0.3, 'tolerance_pp': 0.5, 'passed': True, 'national_median_new': 80734.0, 'national_median_base': 62843.0}
- Site default: nominal (real values are an optional view)

## Missing values (counties with no value; never filled)
- rent_change_pct: 19
- rent_change_real_pct: 19
- rent_change_real_sig: 19
- typology: 17
- home_value_change_pct: 16
- home_value_change_real_pct: 16
- home_value_change_real_sig: 16
- med_rent_base: 15
- med_rent_moe_base: 15
- med_rent_base_real: 15
- med_home_value_base: 13
- rent_burden_base: 13
- med_home_value_moe_base: 13
- med_home_value_base_real: 13
- income_change_pct: 12
- income_change_real_pct: 12
- income_change_real_sig: 12
- estabs_base: 12
- employment_base: 12
- wages_base: 12
- emp_change_abs: 12
- emp_change_pct: 12
- estab_change_abs: 12
- estab_change_pct: 12
- wage_per_worker_base: 12
- wage_change_pct: 12
- wage_per_worker_base_real: 12
- wage_change_real_pct: 12
- acs_pop_base: 11
- med_income_base: 11
- housing_units_base: 11
- med_income_moe_base: 11
- acs_pop_change_pct: 11
- housing_units_change_pct: 11
- hu_vs_pop_gap: 11
- med_income_base_real: 11
- med_rent: 7
- med_rent_moe: 7
- price_to_income: 6
- med_home_value: 5
- rent_burden: 5
- med_home_value_moe: 5
- med_income: 1
- med_income_moe: 1
- estabs: 1
- employment: 1
- wages: 1
- wage_per_worker: 1

## Geography
- Connecticut: 9 rows on planning regions (Census PEP / ACS 2020-2024 / QCEW 2025); 0 have ACS change measures. Map shapes use the former eight counties, so Connecticut is grey.
- All other states: stable county codes across the windows used (not independently verified for Alaska and Virginia independent cities; see missing-value counts above).

## Statistical significance (ACS, 90%)
- income_change_real_sig: 938 of 3132 testable counties significant
- home_value_change_real_sig: 2273 of 3128 testable counties significant
- rent_change_real_sig: 1016 of 3125 testable counties significant
