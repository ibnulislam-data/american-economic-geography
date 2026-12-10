"""Legend wording (docs/assets/legend_core.js): every sentence must describe what the colour scale really does, and must not use
'above average' or 'below average' (the scales are not centred on an average)."""
import json, shutil, subprocess, re
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]

def run(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", f"const L=require({json.dumps(str(ROOT / 'docs/assets/legend_core.js'))});\n{js}"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

def test_sequential_linear_names_ends_scale_scope_and_capping():
    d = run("console.log(JSON.stringify(L.describe({mode:'seq',log:false,lo:10,hi:90,fmt:v=>'$'+v,scopeAll:false})))")
    assert "$10 or less" in d["low"] and "$90 or more" in d["high"] and d["mid"] == "Middle range"
    assert "linear" in d["scale"] and "logarithmic" not in d["scale"]
    assert "counties shown on this map" in d["scope"]
    assert "5th to 95th percentile" in d["cap"] and "not hidden" in d["cap"]
    assert "$10 to $90" in d["cap"]

def test_log_scale_is_explained_and_pooled_scope_says_all_periods():
    d = run("console.log(JSON.stringify(L.describe({mode:'seq',log:true,lo:1000,hi:900000,fmt:String,scopeAll:true})))")
    assert "log" in d["scale"] and "multiplies" in d["scale"]
    assert "every period" in d["scope"] and "same colour means the same value" in d["scope"]

def test_diverging_is_centred_on_zero_and_uses_custom_words():
    d = run("console.log(JSON.stringify(L.describe({mode:'div',lo:-5,hi:5,fmt:v=>v+'%',lowWord:'Net outflow',highWord:'Net inflow'})))")
    assert d["low"].startswith("Net outflow") and d["high"].startswith("Net inflow") and "(0)" in d["mid"]
    assert "centred on zero" in d["scale"] and "zero stays in the middle" in d["cap"]
    assert "Clay (orange-brown) means net outflow" in d["summary"] and "teal means net inflow" in d["summary"]
    dk = run("console.log(JSON.stringify(L.describe({mode:'div',lo:-5,hi:5,fmt:v=>v+'%',lowWord:'Net outflow',highWord:'Net inflow',dark:true})))")
    assert "Orange means net outflow" in dk["summary"] and "dark middle" in dk["summary"]

def test_missing_text_never_calls_grey_zero_and_mentions_significance_only_when_used():
    a = run("console.log(JSON.stringify(L.describe({mode:'seq',lo:1,hi:2,fmt:String})))")["missing"]
    b = run("console.log(JSON.stringify(L.describe({mode:'div',lo:-1,hi:1,fmt:String,sigNote:true})))")["missing"]
    assert "never zero" in a and "cream" not in a and "cream" in b

def test_no_average_claims_anywhere_in_legend_text_or_pages():
    d = run("console.log(JSON.stringify([L.describe({mode:'seq',lo:1,hi:2}),L.describe({mode:'div',lo:-1,hi:1}),L.describe({mode:'cat'})]))")
    assert not re.search(r"above[- ]average|below[- ]average", json.dumps(d), re.I)
    for f in [ROOT / "docs/assets/atlas.js", ROOT / "docs/assets/app.js", ROOT / "docs/assets/legend_core.js"]:
        assert not re.search(r"above[- ]average|below[- ]average", f.read_text(), re.I), f

def test_tooltip_repeats_measure_unit_and_period_when_given_context():
    js = "const C=require(%s);" % json.dumps(str(ROOT / "docs/assets/chapters.js"))
    r = subprocess.run(["node", "-e", js + "console.log(JSON.stringify([C.tipHtml({key:'x',fmt:'pct'},{county:'A County',state:'Ohio',x:2.5},{label:'Population change, 2020–2025 (%)'}),C.tipHtml({key:'x',fmt:'pct'},{county:'A County',state:'Ohio',x:2.5})]))"], capture_output=True, text=True)
    if shutil.which("node") is None: pytest.skip("node")
    assert r.returncode == 0, r.stderr
    with_ctx, plain = json.loads(r.stdout)
    assert "A County, Ohio" in with_ctx and "Population change, 2020–2025 (%)" in with_ctx and "+2.5%" in with_ctx
    assert "Population change" not in plain          # old callers unchanged
