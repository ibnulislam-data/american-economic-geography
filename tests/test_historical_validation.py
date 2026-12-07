"""Tests for pipeline/historical_validation.py (pure functions, synthetic inputs) and static checks on pipeline/audit_historical.py.
All numbers below are SYNTHETIC test fixtures, not Census/BLS data. The network runner code is exercised on the Actions runner, not here."""
import ast, re, sys
from pathlib import Path
import pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import historical_validation as hv

SAMPLE = """(CO-99-1) header text
FIPS State/County Code and Area Name   7/1/99  7/1/98
01000  Alabama                     4,369,862   4,351,037     18,825    0.4
01001  Autauga County                 41,141      40,358        783    1.9
01003  Baldwin County                137,000     133,000      4,000    3.0
01005  Bibb (X) County               99     98
 no fips line 12,345
"""

def test_parse_rows_levels_and_values():
    rows = hv.parse_pep_text(SAMPLE)
    assert [r["fips"] for r in rows] == ["01000", "01001", "01003", "01005"]
    assert rows[0]["name"] == "Alabama" and rows[0]["values"][0] == 4369862.0
    assert rows[1]["values"][-1] == 1.9

def test_split_levels_never_mixes():
    rows = hv.parse_pep_text(SAMPLE) + [{"fips": "00000", "name": "United States", "values": [1.0]}]
    us, st, co = hv.split_levels(rows)
    assert len(us) == 1 and len(st) == 1 and len(co) == 3
    assert all(not r["fips"].endswith("000") for r in co)

def test_sum_check_detects_mismatch_and_accepts_exact():
    assert hv.sum_check([1, 2, 3], 6)["ok"]
    bad = hv.sum_check([1, 2, 3], 7)
    assert not bad["ok"] and bad["diff"] == -1
    assert hv.sum_check([99, 1], 101, tol_rel=0.02)["ok"]

def test_state_county_checks_flags_failures():
    good = [{"fips": "01000", "name": "S", "values": [30.0]}, {"fips": "01001", "name": "a", "values": [10.0]}, {"fips": "01003", "name": "b", "values": [20.0]}]
    off = [{"fips": "02000", "name": "T", "values": [31.0]}, {"fips": "02013", "name": "c", "values": [10.0]}, {"fips": "02016", "name": "d", "values": [20.0]}]
    res, bad = hv.state_county_checks({"01": good, "02": off})
    assert bad == ["02"] and res["01"]["ok"]

def _qcew():
    return pd.DataFrame({
        "area_fips": ["US000", "01000", "01001", "01003", "01999", "09001"], "own_code": ["0"] * 6, "agglvl_code": [10, 50, 70, 70, 70, 70],
        "annual_avg_emplvl": [100, 60, 30, 20, 5, None], "total_annual_wages": [1000, 600, 300, 200, 50, None]})

def test_qcew_excludes_999_and_keeps_missing_missing():
    real, s = hv.qcew_summarise(_qcew())
    assert set(real.area_fips) == {"01001", "01003", "09001"}
    assert s["n_unallocated_rows"] == 1 and s["emp_unallocated"] == 5
    assert s["emp_counties"] == 50 and s["emp_missing_or_nonpositive"] == 1   # missing is counted, never filled
    assert real.set_index("area_fips").loc["09001", "emp"] != real.set_index("area_fips").loc["09001", "emp"]  # NaN stays NaN
    assert s["counties_over_us"] == 0.5

def test_events_have_sources_and_required_cases():
    ids = {e["id"] for e in hv.EVENTS}
    assert {"CT-2022", "CO-BROOMFIELD-2001", "VA-BEDFORD-2013", "SD-OGLALA-2015", "AK-KUSILVAK-2015", "AK-VALDEZ-CORDOVA-2019"} <= ids
    assert all(e["source"].startswith("https://") and e["status"] and e["note"] for e in hv.EVENTS)

def test_connecticut_is_not_comparable_and_never_bridged():
    rows = hv.comparability_rows({2000: {"09001", "01001"}, 2024: {"09110", "01001"}}, [2000, 2024])
    st = {(f, y): s for f, y, s, _e, _o in rows}
    assert st[("09001", 2000)] == "not_comparable_connecticut" and st[("09110", 2024)] == "not_comparable_connecticut"
    assert st[("01001", 2000)] == "stable_fips_no_documented_change"
    obs = {(f, y): o for f, y, _s, _e, o in rows}
    assert obs[("09001", 2024)] == 0 and obs[("09110", 2000)] == 0   # no county <-> region carry-over

def test_recode_split_and_merge_statuses():
    ev = hv.event_status_by_fips()
    assert ("SD-OGLALA-2015", "recoded_same_area") in ev["46113"] and ("SD-OGLALA-2015", "recoded_same_area") in ev["46102"]
    assert ("AK-VALDEZ-CORDOVA-2019", "split_not_comparable") in ev["02261"]
    assert any(s == "boundary_changed" for _i, s in ev["51019"]) and any(s == "boundary_changed" for _i, s in ev["08001"])

def test_broomfield_status_changes_after_first_full_year():
    rows = hv.comparability_rows({y: {"08014"} for y in (2001, 2002)}, [2001, 2002])
    st = {y: s for f, y, s, _e, _o in rows if f == "08014"}
    assert st[2001] == "boundary_changed" and st[2002] == "stable_fips_no_documented_change"

# ---- static checks on the audit script (importing it would hit the network, so it is parsed, not run)
SRC = (ROOT / "pipeline" / "audit_historical.py").read_text()

def test_audit_script_parses_and_probe_names_unique():
    tree = ast.parse(SRC); names = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "probe" and n.args and isinstance(n.args[0], ast.Constant):
            names.append(n.args[0].value)
    assert len(names) >= 15 and len(names) == len(set(names)), [x for x in names if names.count(x) > 1]

def test_audit_script_never_prints_or_embeds_the_key():
    assert ".strip()" in SRC and "CENSUS_API_KEY" in SRC
    assert not re.search(r"print\([^)]*\bKEY\b", SRC)
    assert not re.search(r"['\"][0-9a-f]{40}['\"]", SRC)

def test_audit_script_records_failures_instead_of_hiding_them():
    assert '"ok": False' in SRC and "traceback" in SRC

def test_audit_script_fills_nothing():
    # fillna(0) only inside zero-count diagnostics; fillna("") only to print a preview of raw spreadsheet cells
    assert not re.findall(r"fillna\((?!0\)|\"\"\))", SRC)
    assert "interpolate" not in SRC and "ffill" not in SRC

def test_validation_module_has_no_imputation():
    s = (ROOT / "pipeline" / "historical_validation.py").read_text()
    assert "interpolate" not in s and "ffill" not in s and "bfill" not in s


def test_parse_named_rows_handles_dot_leaders_and_ignores_headers():
    txt = "Table header 1990\nUnited States...........  272,690,813  270,298,524  2,392,289  0.9\nAlabama.......  4,369,862 4,351,037\n\nsome words 12\n"
    r = hv.parse_named_rows(txt)
    assert r["Alabama"] == [4369862.0, 4351037.0] and r["United States"][0] == 272690813.0 and "some words" not in r

def test_find_matching_column_identifies_the_right_column_without_assuming_layout():
    rows = {"Alabama": [99.0, 30.0, 5.0], "Alaska": [88.0, 20.0, 6.0], "United States": [187.0, 50.0, 11.0]}
    m = hv.find_matching_column({"01": 30.0, "02": 20.0}, rows)
    assert m[0] == (1, 2, 2) and all(c[1] < 2 for c in m[1:])

def test_state_fips_table_is_complete():
    assert len(hv.STATE_FIPS) == 51 and hv.STATE_FIPS["Connecticut"] == "09"


def test_puerto_rico_is_flagged_as_partial_coverage_not_dropped():
    rows = hv.comparability_rows({2000: {"72001"}}, [2000])
    pr = [r for r in rows if r[0] == "72001"][0]
    assert pr[2] == "puerto_rico_partial_source_coverage" and pr[4] == 1

def test_saved_comparability_table_matches_rules_and_has_no_unknown_status():
    path = ROOT / "data" / "historical_audit" / "county_year_comparability.csv"
    if not path.exists():
        pytest.skip("comparability table not generated yet")
    df = pd.read_csv(path, dtype={"fips": str})
    allowed = {"stable_fips_no_documented_change", "not_comparable_connecticut", "boundary_changed", "discontinued_merged", "recoded_same_area",
               "split_not_comparable", "puerto_rico_partial_source_coverage"}
    assert set(df.geography_status) <= allowed
    assert not df.duplicated(["fips", "year"]).any()
    ct = df[df.fips.str.startswith("09")]
    assert (ct.geography_status == "not_comparable_connecticut").all()      # Connecticut is never marked comparable
    assert set(df.year) == set(range(1990, 2026))

def test_saved_qcew_table_never_imputes():
    path = ROOT / "data" / "historical_audit" / "qcew_county_year.csv"
    if not path.exists():
        pytest.skip("qcew table not generated yet")
    q = pd.read_csv(path, dtype={"fips": str})
    assert not q.fips.str.endswith("999").any()                              # unallocated rows excluded
    assert not q.duplicated(["fips", "year"]).any()
    assert (q.employment.dropna() >= 0).all()
