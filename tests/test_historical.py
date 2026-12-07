"""Tests for pipeline/historical.py. Fixtures are SYNTHETIC; saved-table tests run on whatever the runner committed and skip if absent."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import historical as h

def pep_frame():
    return pd.DataFrame({"SUMLEV": ["040", "050", "050"], "STATE": ["01", "01", "01"], "COUNTY": ["000", "001", "003"],
        "ESTIMATESBASE2020": ["10", "4", "6"], "POPESTIMATE2020": ["11", "5", "6"], "POPESTIMATE2021": ["12", "6", "6"],
        "NATURALCHG2021": ["1", "1", "x"], "NETMIG2021": ["0", "0", "0"]})

def test_melt_pep_keeps_vintage_labels_counties_only_and_nan():
    t = h.melt_pep(pep_frame(), "Vintage X", "2020-2025", "f.csv")
    assert set(t.fips) == {"01001", "01003"} and set(t.vintage) == {"Vintage X"}
    assert set(t.measure) >= {"population_july1", "april1_base_or_census", "naturalchg", "netmig"}
    bad = t[(t.fips == "01003") & (t.measure == "naturalchg")].value.iloc[0]
    assert np.isnan(bad)                           # unparseable stays missing

def test_vintages_are_never_chained_in_one_table():
    a = h.melt_pep(pep_frame(), "V1", "2000-2010", "a"); b = h.melt_pep(pep_frame(), "V2", "2010-2020", "b")
    for t in (a, b): assert t.vintage.nunique() == 1 and t.segment.nunique() == 1

def test_base_tie_out_exact_and_mismatch():
    a = pd.Series({"01001": 4.0, "01003": 6.0, "09001": 9.0}); b = pd.Series({"01001": 4.0, "01003": 7.0})
    r = h.base_tie_out(a, b)
    assert r["n_compared"] == 2 and r["n_mismatch"] == 1 and "01003" in r["mismatches"] and r["only_in_v2025"] == ["09001"]
    assert h.base_tie_out(a.iloc[:2], a.iloc[:2])["n_mismatch"] == 0

def test_state_tie_out_handles_connecticut_style_regrouping():
    counties_old = pd.Series({"09001": 60.0, "09003": 40.0}); regions_new = pd.Series({"09110": 30.0, "09120": 70.0})
    r = h.state_tie_out(counties_old.groupby(counties_old.index.str[:2]).sum(), regions_new.groupby(regions_new.index.str[:2]).sum())
    assert r["n_states"] == 1 and r["n_mismatch"] == 0

def test_parse_intercensal_xlsx_maps_names_and_flags_unmapped():
    rows = [["Table with row headers", *[""] * 12], ["Intercensal Estimates", *[""] * 12], ["Geographic Area", *["b"] * 12], ["", *[""] * 12],
            ["Alabama", *[str(i) for i in range(100, 112)]],
            [".Autauga County, Alabama", *[str(i) for i in range(10, 22)]], [".Mystery County, Alabama", *[str(i) for i in range(1, 13)]]]
    raw = pd.DataFrame(rows)
    t, unm, sr = h.parse_intercensal_xlsx(raw, {"Autauga County, Alabama": "01001"})
    assert unm == ["Mystery County, Alabama"] and sr["name"] == "Alabama"
    assert t[(t.measure == "april1_base_or_census") & (t.year == 2020)].value.iloc[0] == 21.0
    assert len(t[t.measure == "population_july1"]) == 10

def comp_table():
    rows = []
    for f, st in (("01001", "stable_fips_no_documented_change"), ("09001", "not_comparable_connecticut"), ("08014", "boundary_changed")):
        for y in range(1999, 2004):
            rows.append((f, y, st, "", int(not (f == "08014" and y < 2002))))
    return pd.DataFrame(rows, columns=["fips", "year", "geography_status", "event_id", "observed_in_qcew"])

def qcew_table():
    return pd.DataFrame([(f, y, 100.0 + y - 1999, 1.0) for f in ("01001", "09001", "08014") for y in range(1999, 2004)], columns=["fips", "year", "employment", "total_wages"])

def test_headline_panel_is_naics_stable_only_and_refuses_sic_span():
    p = h.qcew_panel(qcew_table(), comp_table(), 2001, 2003)
    assert set(p.fips) == {"01001"} and set(p.classification) == {"NAICS"}
    with pytest.raises(ValueError):
        h.qcew_panel(qcew_table(), comp_table(), 2000, 2003)

def test_context_panel_is_sic_and_labelled_supplementary():
    ys = range(1990, 2001)
    q = pd.DataFrame([("01001", y, 100.0, 1.0) for y in ys], columns=["fips", "year", "employment", "total_wages"])
    c = pd.DataFrame([("01001", y, "stable_fips_no_documented_change", "", 1) for y in ys], columns=["fips", "year", "geography_status", "event_id", "observed_in_qcew"])
    p = h.qcew_context_1990_2000(q, c)
    assert len(p) == 11 and set(p.classification) == {"SIC"} and set(p.role) == {"supplementary context"}

def test_gap_profile_flags_an_outlier_break_year():
    yrs = list(range(1991, 2011))
    ces = pd.Series(100.0, index=yrs); ces = ces * np.cumprod(np.r_[1, np.full(len(yrs) - 1, 1.01)])
    q = ces.copy()
    q.loc[2001:] = q.loc[2001:] * 0.97                   # inject a 3% level shift at 2001
    r = h.gap_profile(q, ces, 2001)
    assert r["break_year_gap_pp"] == pytest.approx(-3.0, abs=0.1) and r["rank_abs_among_years"] == 1 and r["z"] is not None
    flat = h.gap_profile(ces, ces, 2001)
    assert abs(flat["break_year_gap_pp"]) < 1e-9 and flat["z"] is None

def test_county_growth_distribution_uses_pairs_present_only():
    w = pd.DataFrame({2000: [100.0, 100.0, np.nan], 2001: [110.0, 90.0, 50.0]}, index=["a", "b", "c"])
    d = h.county_growth_distribution(w)[2001]
    assert d["n"] == 2 and d["median"] == pytest.approx(0.0)

def test_acs_window_change_refuses_the_2000_long_form():
    acs = pd.DataFrame({"fips": ["01001"], "source": ["acs5"], "med_income": [50000.0]})
    sf3 = pd.DataFrame({"fips": ["01001"], "source": ["census2000_sf3_long_form"], "med_income": [40000.0]})
    with pytest.raises(ValueError):
        h.acs_window_change(sf3, acs, "med_income")
    new = acs.assign(med_income=55000.0)
    assert h.acs_window_change(acs, new, "med_income").iloc[0] == pytest.approx(10.0)

def test_clean_negatives_turns_sentinels_into_missing():
    s = h.clean_negatives(pd.Series(["50000", "-666666666", "x"]))
    assert s.iloc[0] == 50000 and s.iloc[1:].isna().all()

def test_headline_window_constants():
    assert (h.HEADLINE_START, h.HEADLINE_END) == (2001, 2025)

# ---- saved outputs written by the runner
HIST = ROOT / "data" / "historical"
def _need(name):
    p = HIST / name
    if not p.exists(): pytest.skip(f"{name} not generated yet")
    return pd.read_csv(p, dtype={"fips": str})

def test_saved_headline_panel_contract():
    p = _need("qcew_headline_2001_2025.csv")
    assert p.year.min() == 2001 and p.year.max() == 2025 and set(p.classification) == {"NAICS"}
    assert not p.duplicated(["fips", "year"]).any() and p.groupby("fips").size().eq(25).all()
    assert not p.fips.str.startswith("09").any()                  # Connecticut never in the headline panel

def test_saved_context_panel_is_separate_sic():
    p = _need("qcew_context_1990_2000_sic.csv")
    assert p.year.max() == 2000 and set(p.classification) == {"SIC"}

def test_saved_population_tables_have_exactly_one_vintage_each():
    for n in ("pop_2000_2010_intercensal.csv", "pop_components_2000_2010_evaluation.csv.gz", "pop_2010_2020_intercensal.csv", "pop_2010_2020_vintage2020.csv.gz", "pop_2020_2025_vintage2025.csv"):
        t = _need(n); assert t.vintage.nunique() == 1, n

def test_saved_acs_windows_and_2000_context_are_separate():
    a = _need("acs5_windows.csv"); c = _need("census2000_sf3_context.csv")
    assert set(a.source) == {"acs5"} and set(c.source) == {"census2000_sf3_long_form"}
    assert not (set(c.columns) & {"window", "acs_end_year"})

def test_coverage_record_exists_and_lists_every_table():
    p = HIST / "SOURCES_COVERAGE.json"
    if not p.exists(): pytest.skip("coverage record not generated yet")
    import json
    r = json.loads(p.read_text())
    on_disk = {x.name for x in HIST.glob("*.csv")} | {x.name for x in HIST.glob("*.csv.gz")}
    assert on_disk <= set(r["tables"]), on_disk - set(r["tables"])

def test_base_check_and_break_results_are_recorded():
    import json
    p = HIST / "SOURCES_COVERAGE.json"
    if not p.exists(): pytest.skip("coverage record not generated yet")
    c = json.loads(p.read_text())["checks"]["vintage2025_base_vs_2020_census"]
    assert "county_level_vs_intercensal_xlsx_census2020" in c and "state_level_vs_intercensal_xlsx_census2020" in c and "national_sum" in c
    b = ROOT / "audit" / "qcew_break.json"
    if b.exists():
        r = json.loads(b.read_text()); assert "national_employment" in r and r["caveats"]


def test_large_population_tables_are_lossless_gzip_with_recorded_hashes():
    """The two large tables are stored as .csv.gz; this must not skip, and the decompressed bytes must match the recorded hash."""
    import gzip, hashlib, json
    r = json.loads((HIST / "SOURCES_COVERAGE.json").read_text())["tables"]
    for n in ("pop_components_2000_2010_evaluation.csv.gz", "pop_2010_2020_vintage2020.csv.gz"):
        assert (HIST / n).exists(), n
        assert not (HIST / n[:-3]).exists(), "an uncompressed duplicate is still tracked: " + n[:-3]
        raw = gzip.open(HIST / n, "rb").read()
        assert hashlib.sha256(raw).hexdigest() == r[n]["uncompressed_sha256"] and len(raw) == r[n]["uncompressed_bytes"]
        assert raw.count(b"\n") - 1 == r[n]["rows"] == 282870

def test_gzip_writer_is_deterministic_and_round_trips(tmp_path):
    import gzip, sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
    import historical as h
    raw = b"fips,year,value\n01001,2000,1\n"
    h.write_gzip(tmp_path / "a.csv.gz", raw); h.write_gzip(tmp_path / "b.csv.gz", raw)
    assert (tmp_path / "a.csv.gz").read_bytes() == (tmp_path / "b.csv.gz").read_bytes() and gzip.open(tmp_path / "a.csv.gz").read() == raw
    assert pd.read_csv(tmp_path / "a.csv.gz").shape == (1, 3)
