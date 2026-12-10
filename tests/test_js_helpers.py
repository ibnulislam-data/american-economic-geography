"""Regression tests for the website's JavaScript helpers (run with Node; skipped, with a notice, if Node is absent).

Bug fixed in Phase 1: hovering the Chapter 5 typology map threw "TypeError: n.toFixed is not a function", because the
map tooltip applied a numeric formatter to a category label (a string such as "Growing, lower cost"). The tooltip
and formatter now live in docs/assets/chapters.js (loadable in Node) and these tests exercise exactly that code path
for every map defined in the site. Values are SYNTHETIC samples, used only to exercise formatting."""
import json, re, shutil, subprocess, sys
from pathlib import Path
import pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build_data as b


def node(js):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    code = f"const H=require({json.dumps(str(ROOT / 'docs/assets/chapters.js'))});\n{js}"
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_fmtv_does_not_throw_on_category_labels():
    """The exact call that threw before the fix: the 'plain' numeric formatter applied to a typology label."""
    out = node('''const out={};for(const k of Object.keys(H.TYP)){out[k]=H.fmtv("plain",k);}console.log(JSON.stringify(out));''')
    assert out and all(k == v for k, v in out.items())


def test_fmtv_numeric_and_missing_behaviour_unchanged():
    out = node('''console.log(JSON.stringify([H.fmtv("pct",1.234),H.fmtv("pct",-2),H.fmtv("int",1234567),H.fmtv("ratio",3.456),
      H.fmtv("usd",55000.4),H.fmtv("plain",12.34),H.fmtv("pct",null),H.fmtv("pct",undefined),H.fmtv("pct",NaN),H.fmtv("pct",Infinity)]));''')
    assert out == ["+1.2%", "\u22122.0%", "1,234,567", "3.46\u00d7", "$55,000", "12.3%", "\u2014", "\u2014", "\u2014", "\u2014"]


def test_tooltip_works_for_every_map_in_every_chapter():
    """Builds the tooltip the way app.js does, for each map spec, with a numeric row, a missing value, a category row
    and a county with no data row. None may throw; the county name must appear; 'undefined'/'NaN' must not."""
    out = node('''const res=[];for(const c of H.CHAPTERS){for(const spec of c.maps){
      const samples = spec.mode==="cat" ? Object.keys(H.TYP) : [12.345, -3.2, 0, null];
      for(const v of samples){ res.push([c.slug, spec.key, spec.mode, String(v), H.tipHtml(spec,{county:"Test County",state:"Test State",[spec.key]:v})]); }
      res.push([c.slug, spec.key, spec.mode, "nodata", H.tipHtml(spec, undefined)]);
    }} console.log(JSON.stringify(res));''')
    assert len(out) >= 20
    for slug, key, mode, v, html in out:
        assert not re.search(r"undefined|NaN|\[object", html), (slug, key, v, html)
        if v == "nodata":
            assert html == "No data"
        else:
            assert "Test County, Test State" in html, (slug, key, v, html)
    typ = [o for o in out if o[1] == "typology" and o[3] != "nodata"]
    assert {o[3] for o in typ} == {"Growing, lower cost", "Growing, higher cost", "Lagging, lower cost", "Lagging, higher cost"}
    assert all(o[3] in o[4] for o in typ)          # the category label itself is shown in the tooltip


def test_tooltip_escapes_markup_in_place_names():
    out = node('''console.log(JSON.stringify(H.tipHtml({key:"v",fmt:"plain"},{county:"<img src=x>",state:"A&B",v:1})));''')
    assert "<img" not in out and "&lt;img" in out and "A&amp;B" in out


def test_every_formatter_name_used_by_the_site_exists():
    """A misspelled fmt would silently fall back to 'plain'; make that visible."""
    out = node('''const f=new Set();for(const c of H.CHAPTERS){c.maps.forEach(m=>f.add(m.fmt));c.rankings.forEach(r=>f.add(r[2]));}
      console.log(JSON.stringify([[...f],Object.keys(H.F)]));''')
    used, known = out
    assert set(used) <= set(known), set(used) - set(known)


def test_typology_labels_in_pipeline_match_map_colour_keys():
    """If the pipeline's labels drift from the colour table the typology map would silently turn grey."""
    keys = set(node('''console.log(JSON.stringify(Object.keys(H.TYP)));'''))
    # exercise every branch of typology() with synthetic rows
    df = pd.DataFrame({"fips": list("abcdefgh"), "pop_change_pct": [5, 5, -5, -5, 1, 2, 3, 4],
                       "emp_change_pct": [5, 5, -5, -5, 1, 2, 3, 4], "price_to_income": [1, 9, 1, 9, 2, 3, 4, 5]})
    labels = set(b.typology(df)[0].typology.dropna())
    assert labels == keys


def test_app_js_uses_the_shared_helpers_and_no_longer_defines_its_own():
    """Static guard: app.js must not reintroduce a local numeric-only formatter or tooltip."""
    app = (ROOT / "docs/assets/app.js").read_text()
    assert "tipHtml(curSpec" in app and "window.fmtv" in app and "window.TYP" in app
    assert not re.search(r"const fmtv\s*=\s*\(f, v\)", app)
    assert "${fmtv(spec.fmt, r[spec.key])}" not in app
    if shutil.which("node"):
        assert subprocess.run(["node", "--check", str(ROOT / "docs/assets/app.js")], capture_output=True).returncode == 0
