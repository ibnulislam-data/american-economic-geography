"""Data-contract tests for pipeline/history_export.py output (docs/data/history*.json): segment boundaries, source compatibility, coverage.
Compares the exported JSON with the validated CSVs in data/historical/ (recomputed, not trusted)."""
import json, math, re, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import history_export as he
D = ROOT / "docs" / "data"

def need():
    if not (D / "history.json").exists() or not (D / "history_summary.json").exists(): pytest.skip("history JSON not generated")
    strict = lambda s: json.loads(s, parse_constant=lambda c: (_ for _ in ()).throw(ValueError("non-finite " + c)))
    return strict((D / "history_summary.json").read_text()), strict((D / "history.json").read_text())

# ---- pure helpers
def test_nul_matrix_and_sum_never_fill():
    assert he.nul(float("nan")) is None and he.nul(np.int64(3)) == 3 and he.nul(np.float64(1.5)) == 1.5
    df = pd.DataFrame({"f": ["a", "a", "b"], "y": [1, 2, 1], "v": [1.0, np.nan, 5.0]})
    m = he.matrix(df, "f", "y", "v", [1, 2])
    assert m == {"a": [1, None], "b": [5, None]}
    sums, miss = he.sum_columns(m)
    assert sums == [6.0, 0.0] and miss == 2

# ---- segment boundaries
def test_population_segments_are_three_separate_vintages_with_exact_bounds():
    s, d = need(); segs = {x["id"]: x for x in s["population_segments"]}
    assert list(segs) == ["inter2000", "inter2010", "v2025"]
    bounds = {"inter2000": (2000, 2010), "inter2010": (2010, 2020), "v2025": (2020, 2025)}
    for sid, (a, b) in bounds.items():
        pts = segs[sid]["points"]; assert min(p["year"] for p in pts) == a and max(p["year"] for p in pts) == b
        for arr in d["pop_segments"][sid]["values"].values(): assert len(arr) == len(pts)
    assert len({x["vintage"] for x in segs.values()}) == 3
    assert "never chained" in s["population_segment_rule"]
    assert not any("2010_2025" in k or "2000_2025" in k for k in json.dumps(s).split('"') if k.startswith(("pop", "population")) and k.endswith("pct"))

def test_segment_totals_equal_the_sum_of_county_arrays_and_match_the_csv():
    s, d = need()
    for sg, fn in (("inter2000", "pop_2000_2010_intercensal.csv"), ("inter2010", "pop_2010_2020_intercensal.csv"), ("v2025", "pop_2020_2025_vintage2025.csv")):
        seg = next(x for x in s["population_segments"] if x["id"] == sg); vals = d["pop_segments"][sg]["values"]
        col = [sum(v[i] for v in vals.values() if v[i] is not None) for i in range(len(seg["points"]))]
        assert col == seg["national_total"]
        t = pd.read_csv(ROOT / "data" / "historical" / fn, dtype={"fips": str})
        last = seg["points"][-1]; meas = "population_july1" if last["kind"] == "july" else "april1_base_or_census"
        sel = t[(t.measure == meas) & (t.year == last["year"])]
        if sg == "inter2010": sel = sel
        assert abs(sel.value.sum() - seg["national_total"][-1]) < 1, sg

def test_components_identity_holds_inside_each_vintage_and_is_labelled_separate():
    s, _ = need()
    for sg in s["population_segments"]:
        c = sg["components"]; assert c["identity_gap"] == 0, sg["id"]
        assert c["vintage"] and (c["vintage"] == sg["vintage"] or "Components come from" in c["note"])

def test_vintage2025_base_differs_from_2020_census_is_not_hidden():
    s, _ = need()
    v25 = next(x for x in s["population_segments"] if x["id"] == "v2025"); i10 = next(x for x in s["population_segments"] if x["id"] == "inter2010")
    assert v25["national_total"][0] != i10["national_total"][-1]          # the two 2020 anchors differ, so they must not be joined
    assert "differs from the 2020 Census count" in s["population_segment_rule"]

# ---- source compatibility
def test_employment_blocks_never_span_the_break_and_exclude_connecticut():
    s, d = need()
    h, c = d["emp_headline"], d["emp_sic_context"]
    assert h["years"] == list(range(2001, 2026)) and h["classification"] == "NAICS"
    assert c["years"] == list(range(1990, 2001)) and c["classification"] == "SIC" and c["role"] == "supplementary context"
    for blk in (h, c, d["wages_headline"], d["wages_sic_context"]):
        assert not any(f.startswith("09") for f in blk["values"])
        assert all(len(v) == len(blk["years"]) for v in blk["values"].values())
    assert not any(k for k in d if re.search(r"emp.*(1990.*2025|2000.*2001)", k))
    assert s["employment_headline"]["missing_cells"] == 0 and s["employment_headline"]["n_counties"] == 3121

def test_headline_totals_match_the_validated_csv():
    s, d = need(); q = pd.read_csv(ROOT / "data" / "historical" / "qcew_headline_2001_2025.csv", dtype={"fips": str})
    for y, tot in zip(range(2001, 2026), s["employment_headline"]["employment"]): assert tot == q[q.year == y].employment.sum()
    for y, tot in zip(range(2001, 2026), s["employment_headline"]["wages_nominal"]): assert math.isclose(tot, q[q.year == y].total_wages.sum(), rel_tol=1e-12)
    r = s["recent_2019_2025"]; e = s["employment_headline"]
    assert r["employment_pct"] == pytest.approx((e["employment"][-1] / e["employment"][e["years"].index(2019)] - 1) * 100)

def test_acs_windows_are_non_overlapping_acs_only_and_2000_context_is_separate():
    s, d = need(); ac = d["acs"]
    assert ac["source"] == "acs5" and ac["end_years"] == [2009, 2014, 2019, 2024] and ac["windows"][0] == "2005-2009"
    assert all(b - a == 5 for a, b in zip(ac["end_years"], ac["end_years"][1:]))
    for rec in ac["values"].values():
        for k, arr in rec.items(): assert len(arr) == 4, k
        for k in ("med_income", "med_home_value", "med_rent"):
            if k in rec: assert k + "_moe" in rec
    c = d["census2000_context"]; assert "NOT comparable" in c["role"] and not any("change" in k or "growth" in k for k in c)
    assert set(c["fields"]) == {"med_hh_income_1999", "med_home_value_2000", "med_gross_rent_2000"}
    assert not any(f.startswith("72") for f in ac["values"]) and not any(f.startswith("72") for f in c["values"])
    blob = json.dumps(s)
    assert "census2000" not in json.dumps(s["acs_windows"])             # nothing in the ACS block references the 2000 table
    a = pd.read_csv(ROOT / "data" / "historical" / "acs5_windows.csv", dtype={"fips": str}); a = a[~a.fips.str.startswith("72")]
    for i, w in enumerate(ac["windows"]):
        assert s["acs_windows"]["median_county"]["med_income"][i] == a[a.window == w].med_income.median()

def test_geography_flags_connecticut_and_boundary_events_are_exported():
    s, d = need(); g = s["geography"]
    ids = {e["id"] for e in g["events"]}
    assert {"CT-2022", "CO-BROOMFIELD-2001", "VA-BEDFORD-2013", "SD-OGLALA-2015", "AK-KUSILVAK-2015", "AK-VALDEZ-CORDOVA-2019"} <= ids
    assert "not comparable" in g["connecticut"]
    assert all(v == "not_comparable_connecticut" for k, v in d["status"].items() if k.startswith("09"))
    assert d["status"].get("08014") and d["status"].get("46113") and d["status"].get("02261")

def test_break_indicator_and_caveats_are_exported_with_the_confounding_note():
    s, _ = need(); b = s["qcew_break"]
    assert any("2001 recession" in c for c in b["caveats"]) and b["n_years"] >= 30

def test_file_size_and_no_causal_language():
    need()
    assert (D / "history.json").stat().st_size < 5_000_000 and (D / "history_summary.json").stat().st_size < 200_000
    src = (ROOT / "docs" / "assets" / "history.js").read_text().lower()
    for bad in (" caused ", " because of the ", "due to the pandemic", "led to ", "drove "): assert bad not in src, bad

# ---- site wiring (static)
def test_every_page_loads_history_scripts_and_nav_links_to_history():
    pages = list((ROOT / "docs").glob("*.html")) + list((ROOT / "docs" / "chapters").glob("*.html"))
    for p in pages:
        t = p.read_text(); assert "history_core.js" in t and "history.js" in t, p.name
        assert t.index("history_core.js") < t.index("history.js") < t.index("app.js"), p.name
    app = (ROOT / "docs" / "assets" / "app.js").read_text(); assert '["history.html", "History"]' in app
    assert 'data-page="history"' in (ROOT / "docs" / "history.html").read_text()

def test_history_js_uses_the_guarded_functions_for_every_growth_calculation():
    src = (ROOT / "docs" / "assets" / "history.js").read_text()
    calls = [l for l in src.splitlines() if "HC.growth(" in l]
    assert calls
    for l in calls: assert re.search(r"\b(1990|2001)\s*,\s*(2000|2025)\b", l), l
    assert "HC.segmentChange" in src and "HC.acsChange" in src
    assert "(v / a[0] - 1)" in src                                      # within-segment % from segment start only
    for need_txt in ("not comparable with ACS", "never chained", "Connecticut", "2001\\u20132025"): assert need_txt in src.replace("–", "\\u2013") or need_txt in src
