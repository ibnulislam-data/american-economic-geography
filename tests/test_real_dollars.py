"""Tests for the real-dollar (CPI-U fallback) columns. Fixtures are SYNTHETIC code-path checks only."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import build_data as b


def _pop():
    return pd.DataFrame({"fips": ["01001", "01003"], "pop_base": [100, 200], "pop_latest": [110, 190],
                         "dom_mig": [5, -12], "intl_mig": [3, 2], "natural": [2, 0], "residual": [0, 0]})


def _acs(scale):
    return pd.DataFrame({"fips": ["01001", "01003"], "acs_pop": [100, 200], "med_income": [50000 * scale, 60000 * scale],
                         "med_home_value": [200000 * scale, 300000 * scale], "med_rent": [1000 * scale, 1200 * scale],
                         "rent_burden": [30, 31], "housing_units": [40, 80]})


def test_parse_cpi_api_keeps_only_annual_average_and_omits_missing_years():
    j = {"Results": {"series": [{"data": [
        {"year": "2024", "period": "M13", "value": "313.689"}, {"year": "2024", "period": "M12", "value": "317.604"},
        {"year": "2019", "period": "M13", "value": "255.657"}]}]}}
    assert b.parse_cpi_api(j) == {2024: 313.689, 2019: 255.657}


def test_factors_only_built_from_retrieved_values():
    f = b.inflation_factors({2024: 313.689, 2019: 255.657}, 2024, [2019, 2025])
    assert f["acs"] == pytest.approx(313.689 / 255.657) and "qcew" not in f   # 2025 index missing -> not guessed
    assert b.inflation_factors({2024: 313.689}, 2024, None) == {}


def test_real_columns_added_nominal_preserved_hand_check():
    f = 1.25
    d = b.derive(_pop(), _acs(1.0), _acs(0.8), None, None, {"acs": f})
    # base income 40,000 (2019$) -> 50,000 in 2024$; latest 50,000 -> real change 0%, nominal +25%
    assert d.loc[0, "med_income_base"] == 40000 and d.loc[0, "income_change_pct"] == pytest.approx(25.0)
    assert d.loc[0, "med_income_base_real"] == pytest.approx(50000)
    assert d.loc[0, "income_change_real_pct"] == pytest.approx(0.0)
    assert d.loc[0, "rent_change_pct"] == pytest.approx(25.0) and d.loc[0, "rent_change_real_pct"] == pytest.approx(0.0)


def test_no_real_columns_without_factors():
    d = b.derive(_pop(), _acs(1.0), _acs(0.8), None, None, None)
    assert not [c for c in d.columns if c.endswith("_real") or c.endswith("_real_pct")]
    assert "income_change_pct" in d


def test_real_wage_needs_qcew_factor():
    q = lambda e, w: pd.DataFrame({"fips": ["01001", "01003"], "estabs": [5, 5], "employment": [e, e], "wages": [w, w]})
    d0 = b.derive(_pop(), None, None, q(10, 1000), q(10, 800), None)
    assert "wage_change_pct" in d0 and "wage_change_real_pct" not in d0
    d1 = b.derive(_pop(), None, None, q(10, 1000), q(10, 800), {"qcew": 1.25})
    assert d1.loc[0, "wage_change_pct"] == pytest.approx(25.0) and d1.loc[0, "wage_change_real_pct"] == pytest.approx(0.0)


def test_national_validation_pass_and_fail_are_reported_not_hidden():
    # synthetic numbers chosen so the real change is exactly +4.4% / +6.0% with factor 1.0
    ok = b.national_validation(104.4, 100.0, 1.0)
    assert ok["passed"] and ok["gap_pp"] == pytest.approx(0.0, abs=1e-9)
    bad = b.national_validation(106.0, 100.0, 1.0)
    assert not bad["passed"] and bad["gap_pp"] == pytest.approx(1.6, abs=1e-9)


def _acs_moe(scale):
    d = _acs(scale)
    d["med_income_moe"] = [2000.0, 3000.0]; d["med_home_value_moe"] = [10000.0, 20000.0]; d["med_rent_moe"] = [100.0, 200.0]
    return d


def test_significance_uses_combined_margin_and_base_is_converted():
    # base 40,000 (x1.25 = 50,000) vs new 50,000: diff 0 -> not significant. 2nd county: 48,000*1.25=60,000 vs 60,000 -> 0.
    d = b.derive(_pop(), _acs_moe(1.0), _acs_moe(0.8), None, None, {"acs": 1.25})
    assert d.loc[0, "income_change_real_sig"] == 0.0
    # make county 0 clearly different: new income 60,000 vs 50,000 base-real, moe sqrt(2000^2+(1600*1.25)^2)=2828 -> significant
    a = _acs_moe(1.0); a.loc[0, "med_income"] = 60000.0
    d2 = b.derive(_pop(), a, _acs_moe(0.8), None, None, {"acs": 1.25})
    assert d2.loc[0, "income_change_real_sig"] == 1.0


def test_significance_missing_margin_is_missing_not_false():
    a = _acs_moe(1.0); a.loc[0, "med_income_moe"] = np.nan
    d = b.derive(_pop(), a, _acs_moe(0.8), None, None, {"acs": 1.25})
    assert np.isnan(d.loc[0, "income_change_real_sig"])


def test_weighted_vs_unweighted_hand_check():
    df = pd.DataFrame({"x": [10.0, 0.0, np.nan], "pop_base": [100, 300, 1000]})
    s = b.weighted_summary(df, ["x"])["x"]
    assert s["n"] == 2 and s["unweighted_mean"] == 5.0 and s["weighted_mean"] == pytest.approx(2.5)
    assert s["weighted_median"] == 0.0   # 300 of 400 weight sits at x=0


def test_parse_acs_keeps_margin_columns_and_nulls_jam_values():
    rows = [["NAME", "B01003_001E", "B19013_001E", "B25077_001E", "B25064_001E", "B25071_001E", "B25001_001E", "B19013_001M", "state", "county"],
            ["A", "10", "50000", "1", "1", "1", "1", "-555555555", "01", "001"]]
    out = b.parse_acs(rows)
    assert "med_income_moe" in out and np.isnan(out.loc[0, "med_income_moe"])


def test_regional_weighted_and_missing_record_are_reported_not_filled():
    df = pd.DataFrame({"fips": ["01001", "01003", "09110"], "region": ["South", "South", "Northeast"], "pop_base": [100, 300, 50],
                       "income_change_pct": [10.0, np.nan, np.nan]})
    r = b.weighted_summary(df[df.region == "South"], ["income_change_pct"])
    assert r["income_change_pct"]["n"] == 1 and r["income_change_pct"]["weighted_mean"] == 10.0
    m = b.missing_record(df)
    assert m["missing_by_variable"]["income_change_pct"] == 2 and m["connecticut"]["n_rows"] == 1
    assert m["connecticut"]["change_measures_available"] == 0
