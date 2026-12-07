"""Unit tests for parsing/derivation logic. Fixtures are SYNTHETIC and exist only to test code paths;
they are never written to the website or to data/processed."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import build_data as b


# SYNTHETIC test fixture (never written to the website or data/processed). Per county and year the tuple is
# (natural change, net international, net domestic, residual). The 2020 column is the April-June 2020 period, as in
# the Census CO-EST files. Population estimates are built so that the Census identity holds exactly:
#   POPESTIMATE(y) = POPESTIMATE(y-1) + natural + international + domestic + residual
COUNTIES = [("1", "1", "C1", 100, {2020: (1, 2, -3, 1), 2021: (2, 3, 4, -1), 2022: (1, 1, 2, 0)}),
            ("1", "3", "C2", 200, {2020: (0, 0, -1, 0), 2021: (-1, 1, -10, 2), 2022: (-1, 0, -10, 1)}),
            ("2", "13", "C3", 300, {2020: (0, 1, 2, 0), 2021: (0, 1, 5, 0), 2022: (1, 2, 5, -1)}),
            ("2", "16", "C4", 400, {2020: (-1, 0, 0, 3), 2021: (0, 0, 0, 0), 2022: (0, 1, -5, 0)})]
NAMES = ["NATURALCHG", "INTERNATIONALMIG", "DOMESTICMIG", "RESIDUAL"]


def popest_fixture(drop=(), bump_pop2022=0):
    cols = {"SUMLEV": ["040"], "REGION": ["3"], "DIVISION": ["5"], "STATE": ["1"], "COUNTY": ["0"], "STNAME": ["A"],
            "CTYNAME": ["S"], "ESTIMATESBASE2020": ["999"]}
    for y in (2020, 2021, 2022):
        cols[f"POPESTIMATE{y}"] = ["999"]
        for n in NAMES:
            cols[f"{n}{y}"] = ["0"]            # row 0 is a state-level row (SUMLEV 040) that must be filtered out
    for st, co, nm, base, comp in COUNTIES:
        cols["SUMLEV"].append("050"); cols["REGION"].append("3"); cols["DIVISION"].append("5")
        cols["STATE"].append(st); cols["COUNTY"].append(co); cols["STNAME"].append("A"); cols["CTYNAME"].append(nm)
        cols["ESTIMATESBASE2020"].append(str(base)); pop = base
        for y in (2020, 2021, 2022):
            pop += sum(comp[y])
            cols[f"POPESTIMATE{y}"].append(str(pop + (bump_pop2022 if (y == 2022 and nm == "C2") else 0)))
            for n, v in zip(NAMES, comp[y]):
                cols[f"{n}{y}"].append(str(v))
    for c in drop:
        del cols[c]
    return pd.DataFrame(cols)


def test_popest_filters_counties_and_builds_fips():
    p = b.parse_popest(popest_fixture())
    assert list(p.fips) == ["01001", "01003", "02013", "02016"]
    assert p.attrs["last_year"] == 2022
    assert p.loc[p.fips == "01001", "dom_mig"].item() == 3   # -3 (Apr-Jun 2020) + 4 + 2: the 2020 period is included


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


def test_acs_html_error_page_is_reported_with_its_title():
    import pytest
    class R:
        status_code = 200
        text = "<html><head><title>Invalid Key</title></head></html>"
        def json(self): raise ValueError("no json")
    with pytest.raises(ValueError, match="Invalid Key.*key_sent=True"):
        b.acs_json(R(), key_present=True)
