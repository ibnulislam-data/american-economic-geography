# Proposal: comparing ACS (and QCEW) dollar values across periods

> **Update (final audit):** this method has since been implemented. `build_data.py` calls `pipeline/inflation.py`, adds real (CPI-U) columns, validates the national result against Census's published +4.4% (ours +4.7%, within the 0.5 pp tolerance), and the site shows real values as an optional view with nominal as the default. The text below is the original proposal and its "nothing calls them" status line is out of date.

**Status: proposal only (Phase 1).** Helper functions exist in `pipeline/inflation.py` with unit tests, but nothing in
`build_data.py` calls them, so no published figure has changed. No price-index values are stored anywhere in this repository.

## 1. The problem

`build_data.py` compares ACS 5-year estimates for 2015-2019 and 2020-2024 (`income_change_pct`, `home_value_change_pct`) and
QCEW wages for 2019 and the latest year. The earlier audit called these "nominal". More precisely:

- The Census Bureau expresses every ACS multi-year dollar value (income, rent, home value) in the dollars of the **final year
  of that release's period**: 2015-2019 values are in **2019 dollars**, 2020-2024 values in **2024 dollars**. It builds them
  using the All Items CPI-U-RS annual averages for each year in the period (ACS General Handbook, chapter 10).
- Census guidance for comparing non-overlapping 5-year releases is to inflate the earlier release's dollars to the later
  release's year with the CPI-U-RS ratio before comparing (its published example multiplies 2010-2014 values by 1.08096469 to
  reach 2019 dollars).
- So `new / old - 1` as currently computed is **not** a real change and not a pure nominal change either: it mixes real change
  with five years of general price growth. The site now labels these "not inflation-adjusted" and says so on the Methodology and
  Limitations pages.

Not affected: `price_to_income` and `rent_burden` (ratios computed inside one window, so numerator and denominator share the same
dollars), population and housing-unit counts, and every percentage that compares counts.

## 2. Proposed method

1. **Index:** All Items **CPI-U-RS**, annual averages, the same series Census uses for ACS dollar adjustment. Fallback if the
   needed year is not yet published: CPI-U All Items (US city average, annual average), recorded in `meta.json` as the series
   actually used. Never mix series within one factor.
2. **Factor:** `F = CPI(2024) / CPI(2019)`, applied as `old_in_2024_dollars = old * F` (`inflation.adjustment_factor`,
   `inflation.to_target_dollars`).
3. **Real change:** `real_change_pct = (new_2024$ / (old_2019$ * F) - 1) * 100` (`inflation.real_pct_change`); identical to
   `((1 + nominal_change) / F - 1) * 100`.
4. **Variables:** B19013 median household income, B25077 median home value, B25064 median gross rent. Counts and ratios are not
   adjusted.
5. **One national factor for every county.** There is no county price index. "Real" therefore means purchasing power against
   *national consumer prices*, not local cost of living (BEA Regional Price Parities could be a later refinement).
6. **Home values** deflated by all-items CPI measure appreciation relative to general inflation, not relative to rents or
   shelter costs; wording on the site must say so.
7. **QCEW wages** (if a wage-change measure is added) are calendar-year current dollars. Deflate 2019 to the latest QCEW year
   with the same series. Because that year (2025) differs from the ACS end year (2024), label each column with its own price
   year; do not combine 2024-dollar and 2025-dollar columns.
8. **Additive implementation:** keep the existing unadjusted columns; add `*_real` columns. Switching map defaults to the real
   versions is a research-definition change and needs your approval first.
9. **Provenance and failure behaviour:** record the series ID, the annual-average values used, the factor and the retrieval date
   in `meta.json`. If the CPI series cannot be retrieved, omit the `*_real` columns and say so in the data-status table, exactly
   like a failed Census/BLS source. Never substitute a guessed or hard-coded index.

## 3. Validation plan (needs live data, Phase 2)

- **National check:** apply `F` to the national B19013 for 2015-2019 and compare with Census's published statement that U.S.
  median household income, in 2024 dollars, rose 4.4% between 2015-2019 and 2020-2024 (Census press release, Jan. 29, 2026).
  Census adjusts microdata, so small differences are expected and are not necessarily errors; investigate large ones.
- Confirm which years of CPI-U-RS BLS has actually published, and read BLS's notes on the 2025 annual average (the 2025 federal
  funding lapse affected some BLS series; check before relying on a 2025 annual value).
- Spot-check three counties by hand.

## 4. Limits that remain after adjustment

- ACS county estimates carry sampling error (margins of error are not yet shown); a "real change" for a small county can be
  statistically indistinguishable from zero.
- Median home value is owner-reported.
- A national deflator cannot capture local price changes.

## 5. Decisions needed from you

1. Approve CPI-U-RS as the index (with CPI-U as documented fallback)?
2. Approve adding `*_real` columns now, with the real versions becoming the map defaults only after the national check passes?
3. Should wage change be added in this step or later?
