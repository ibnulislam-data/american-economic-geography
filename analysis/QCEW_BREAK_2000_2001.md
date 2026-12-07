# QCEW 2000 to 2001 classification break: size and implications

Evidence: `audit/qcew_break.json` (built by `pipeline/historical.py break` on a GitHub runner). QCEW uses SIC through 2000 and NAICS from 2001.
No BLS bridge from SIC-basis 2000 to NAICS-basis 2000 was obtained, so an exact break size cannot be computed. What can be computed is below.

## Method
National all-industries employment growth from QCEW is compared with BLS Current Employment Statistics (CEU0000000001, total nonfarm, annual averages of 12 months, 1990-2025).
`gap_t = growth_QCEW(t) - growth_CES(t)`. If the classification change moved QCEW levels, the 2001 gap should stand out from the other 34 years. The two programs are different surveys, so the gap also holds real differences.

## Results
- 2001 gap: -0.23 percentage points. Other years: mean -0.02, standard deviation 0.18. z = -1.2. Six other years have an equal or larger absolute gap (rank 6 of 35). Larger gaps include 1991 (-0.63), 2021 (+0.48) and 2020 (-0.30).
- County level (3,118 stable counties, all 36 years): median county employment growth was +1.34% in 2000 and -0.39% in 2001; the share of counties with falling employment rose from 31% to 55%. Median wage growth fell from 5.08% to 2.83%.

## What this means
1. At the national level the 2001 QCEW-CES gap is within the normal range, so there is no evidence of a large all-industries level break. This is an absence of evidence at one aggregate, not proof of none.
2. The county-level drop in 2001 coincides with the 2001 recession. Classification and business-cycle effects cannot be separated with these data, so the county 2000-to-2001 change must not be read as either pure economics or pure artefact.
3. Industry-level series cannot cross 2000/2001: SIC divisions and NAICS sectors do not map one-to-one.
4. Decisions: the headline window is 2001-2025 (uniform NAICS). 1990-2000 is supplementary context, stored in a separate file labelled SIC, and `qcew_panel` refuses any headline window that spans 2000 and 2001. No growth rate across 2000/2001 is reported as a headline result.
