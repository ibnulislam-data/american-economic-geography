"""Unit tests for parsing/derivation logic. Fixtures are SYNTHETIC and exist only to test code paths;
they are never written to the website or to data/processed."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import build_data as b


def popest_fixture():
    return pd.DataFrame({"SUMLEV": ["040", "050", "050", "050", "050"], "REGION": ["3"] * 5, "DIVISION": ["5"] * 5,
        "STATE": ["1", "1", "1", "2", "2"], "COUNTY": ["0", "1", "3", "13", "16"],
        "STNAME": ["A"] * 5, "CTYNAME": ["S", "C1", "C2", "C3", "C4"],
        "ESTIMATESBASE2020": ["100", "100", "200", "300", "400"], "POPESTIMATE2020": ["100"] * 5,
        "POPESTIMATE2021": ["101", "101", "190", "310", "400"], "POPESTIMATE2022": ["105", "105", "180", "330", "390"],
        "DOMESTICMIG2021": ["0", "1", "-10", "5", "0"], "DOMESTICMIG2022": ["0", "3", "-10", "5", "-5"],
        "INTERNATIONALMIG2021": ["0", "1", "0", "1", "0"], "INTERNATIONALMIG2022": ["0", "1", "0", "1", "0"],
        "NATURALCHG2021": ["0", "0", "-1", "0", "0"], "NATURALCHG2022": ["0", "1", "-1", "0", "0"]})


def test_popest_filters_counties_and_builds_fips():
    p = b.parse_popest(popest_fixture())
    assert list(p.fips) == ["01001", "01003", "02013", "02016"]
    assert p.attrs["last_year"] == 2022
    assert p.loc[p.fips == "01001", "dom_mig"].item() == 4


def test_acs_sentinels_become_nan():
    rows = [["NAME", *b.ACS_VARS, "state", "county"], ["x", "10", "-666666666", "5", "6", "7", "8", "01", "001"]]
    a = b.parse_acs(rows)
    assert a.fips.item() == "01001" and np.isnan(a.med_income.item()) and a.acs_pop.item() == 10


def test_qcew_filters_and_masks_suppressed():
    q = pd.DataFrame({"area_fips": ["01001", "01003", "01000"], "own_code": [0, 0, 0], "agglvl_code": [70, 70, 50],
                      "annual_avg_estabs_count": [5, 0, 99], "annual_avg_emplvl": [50, 0, 999],
                      "total_annual_wages": [1000, 0, 9999], "disclosure_code": [" ", "N", " "]})
    r = b.parse_qcew(q)
    assert list(r.fips) == ["01001", "01003"] and r.employment.isna().tolist() == [False, True]


def test_derive_typology_and_summary_roundtrip():
    pop = b.parse_popest(popest_fixture())
    acs = pd.DataFrame({"fips": pop.fips, "acs_pop": 1.0, "med_income": [50, 60, 70, 80], "med_home_value": [100, 300, 280, 160],
                        "med_rent": 1.0, "rent_burden": 1.0, "housing_units": 1.0})
    q = pd.DataFrame({"fips": pop.fips, "estabs": [10, 11, 12, 13], "employment": [100, 110, 90, 120], "wages": 1.0})
    qb = q.assign(employment=[100, 100, 100, 100], estabs=[10, 10, 10, 10])
    df, med = b.typology(b.derive(pop, acs, acs, q, qb))
    assert set(df.typology.dropna()) <= {"Growing, lower cost", "Growing, higher cost", "Lagging, lower cost", "Lagging, higher cost"}
    meta = {"windows": {"pop_years": [2020, 2022]}, "typology_thresholds": med}
    S = b.summarize(df, meta)
    json.dumps(S, allow_nan=False, default=lambda o: o.item())
    assert json.dumps(b.clean(df), allow_nan=False)
