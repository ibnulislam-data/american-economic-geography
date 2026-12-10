"""Tests for the interactive-map helpers (docs/assets/map_core.js, run with Node) and the vendored boundary file.
The helpers only match names, build zoom transforms and encode URL state; none of them touches a data value."""
import gzip, hashlib, json, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "docs" / "data" / "geo" / "counties-10m.json"


def node(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", f"const M=require({json.dumps(str(ROOT / 'docs/assets/map_core.js'))});\n{js}"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

ROWS = json.dumps([{"fips": "48201", "county": "Harris County", "state": "Texas", "pop_latest": 4780913}, {"fips": "13145", "county": "Harris County", "state": "Georgia", "pop_latest": 36000},
    {"fips": "17031", "county": "Cook County", "state": "Illinois", "pop_latest": 5200000}, {"fips": "22071", "county": "Orleans Parish", "state": "Louisiana", "pop_latest": 380000},
    {"fips": "02063", "county": "Chugach Census Area", "state": "Alaska", "pop_latest": 7000}, {"fips": "48113", "county": "Dallas County", "state": "Texas", "pop_latest": 2600000}])


def test_search_ranks_exact_prefix_then_population_and_never_invents_places():
    out = node(f"const R={ROWS}; console.log(JSON.stringify({{a:M.searchPlaces(R,'harris',5).map(x=>x.id), b:M.searchPlaces(R,'Harris County, Texas',3).map(x=>x.id), c:M.searchPlaces(R,'orleans',3).map(x=>x.id), d:M.searchPlaces(R,'x',5), e:M.searchPlaces(R,'zzzzzz',5), f:M.searchPlaces(R,'tex',8,[{{id:'48',name:'Texas'}}]).map(x=>x.label)}}))")
    assert out["a"] == ["48201", "13145"]            # equal match: the more populous county first
    assert out["b"][0] == "48201"
    assert out["c"] == ["22071"]                     # 'Parish' is optional in the query
    assert out["d"] == [] and out["e"] == []         # too short / no match: nothing is offered
    assert out["f"][0] == "Texas" and "Dallas County, Texas" in out["f"]


def test_search_flags_counties_without_a_map_shape():
    out = node(f"const R={ROWS}; console.log(JSON.stringify(M.searchPlaces(R,'chugach',3,[],new Set(['48201']))))")
    assert out[0]["id"] == "02063" and out[0]["mapped"] is False


def test_isMapped_keeps_states_and_dc_only():
    out = node("console.log(JSON.stringify(['01001','11001','56045','72001','60010','66010','69085','78010','02261'].map(M.isMapped)))")
    assert out == [True, True, True, False, False, False, False, False, True]


def test_fit_transform_centres_and_clamps():
    out = node("console.log(JSON.stringify({a:M.fitTransform([[400,200],[500,260]],960,650,0.5,1,9), b:M.fitTransform([[0,0],[960,650]],960,650,0.1,1,24), c:M.fitTransform([[10,10],[10.0001,10.0001]],960,650,0,1,24)}))")
    a = out["a"]; assert 1 <= a["k"] <= 9
    assert abs(a["k"] * 450 + a["x"] - 480) < 1e-6 and abs(a["k"] * 230 + a["y"] - 325) < 1e-6      # the box centre lands mid-view
    assert out["b"]["k"] == 1                       # a full-map box never zooms out past the whole map
    assert out["c"]["k"] == 24                      # a point is clamped, not infinite


def test_hash_helpers_preserve_other_keys():
    out = node("console.log(JSON.stringify({a:M.hashSet('#basis=real&sig=1','county','48201'), b:M.hashSet('#basis=real&county=48201','county',null), c:M.hashGet('#basis=real&county=48201','county'), d:M.validFips('4820'), e:M.validFips('48201'), f:M.hashSet('','county','17031')}))")
    assert out == {"a": "#basis=real&sig=1&county=48201", "b": "#basis=real", "c": "48201", "d": None, "e": "48201", "f": "#county=17031"}


def test_vendored_geometry_is_the_audited_file():
    a = json.loads((ROOT / "audit" / "GEOMETRY_AUDIT.json").read_text())
    raw = GEO.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == a["sha256"] and len(raw) == a["bytes"]
    assert a["license"] == "ISC" and (ROOT / "docs/data/geo/LICENSE-us-atlas.txt").exists() and (ROOT / "docs/data/geo/ATTRIBUTION.md").exists()
    vj = ROOT / "docs/assets/vendor/topojson-client.min.js"
    assert hashlib.sha256(vj.read_bytes()).hexdigest() == a["topojson_client"]["sha256"]


def test_every_data_county_is_either_drawable_or_documented_as_unmapped():
    """No county silently disappears from the map: each data row has a 2017 shape or is on the documented unmapped list."""
    topo = json.loads(GEO.read_text()); geo = {str(g["id"]).zfill(5) for g in topo["objects"]["counties"]["geometries"]}
    rows = json.loads((ROOT / "docs/data/counties.json").read_text()); data = {r["fips"] for r in rows}
    unmapped = sorted(data - geo)
    assert unmapped == sorted(["02063", "02066"] + [f"09{n}" for n in range(110, 200, 10)])
    a = json.loads((ROOT / "audit" / "GEOMETRY_AUDIT.json").read_text()); assert unmapped == a["counties_json_not_in_geometry"]
    lim = (ROOT / "docs" / "limitations.html").read_text().lower() + (ROOT / "docs" / "data" / "geo" / "ATTRIBUTION.md").read_text().lower()
    assert "chugach" in lim and "planning region" in lim


def test_state_labels_cover_every_mapped_state_and_only_show_where_they_fit():
    out = node("console.log(JSON.stringify({n:Object.keys(M.STATE_ABBR).length, tx:M.STATE_ABBR['48'], dc:M.STATE_ABBR['11'], big:M.labelFits(120,100,1), small:M.labelFits(6,5,1), smallZoomed:M.labelFits(6,5,8)}))")
    assert out["n"] == 51 and out["tx"] == "TX" and out["dc"] == "DC"
    assert out["big"] is True and out["small"] is False and out["smallZoomed"] is True
