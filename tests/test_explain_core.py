"""Plain-English map explanations (docs/assets/explain_core.js): definitions exist for every map variable, findings are computed
from the values (hand-checkable), and nothing claims a cause."""
import json, re, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]


def run(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", f"const E=require({json.dumps(str(ROOT / 'docs/assets/explain_core.js'))});\n{js}"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_finding_is_computed_from_the_values_and_counts_missing_counties():
    vals = [-4, -2, -1, 1, 2, 3, 5, 7, 9, 11, None, None]
    out = run(f"console.log(JSON.stringify(E.explainMap({{key:'pop_change_pct',mode:'div'}},{json.dumps(vals)},v=>v.toFixed(1)+'%','Population change (%)')))")
    f = out["finding"]
    assert "Of 10 counties with data, 7 (70%) show an increase and 3 (30%) show a decrease" in f
    assert "middle county's value is 2.5%" in f                      # median of the ten values
    assert "2 counties have no value and are grey" in f


def test_categorical_finding_counts_groups_and_sequential_gives_median_and_middle_90_percent():
    c = run("console.log(JSON.stringify(E.explainMap({key:'typology',mode:'cat'},['A','A','B',null],String,'T')))")
    assert "A 2 (67%)" in c["finding"] and "B 1 (33%)" in c["finding"]
    s = run("console.log(JSON.stringify(E.explainMap({key:'med_income',mode:'seq'},[1,2,3,4,5,6,7,8,9,10],v=>'$'+v,'Income')))")
    assert "middle county's value is $5.5" in s["finding"] and "10 counties" in s["finding"]


def test_every_chapter_and_history_map_variable_has_a_plain_definition():
    keys = set()
    for f in ("docs/assets/chapters.js", "docs/assets/history.js"):
        keys |= set(re.findall(r'\{ key: "([a-z_0-9]+)"[^{}]*?mode: "(?:div|seq|cat)"', (ROOT / f).read_text()))
    keys |= {"h_emp_0125", "h_wag_0125", "h_pop_inter2000", "h_sf3_inc", "h_sf3_val", "h_sf3_rent", "pop", "emp", "wag", "wpj", "wpj_chg", "emp_chg", "pop_chg"}
    out = run(f"console.log(JSON.stringify({json.dumps(sorted(keys))}.filter(k=>!E.defOf(k))))")
    assert out == [], f"map variables without a plain-English definition: {out}"


def test_no_causal_claims_in_the_fixed_text():
    src = (ROOT / "docs/assets/explain_core.js").read_text().lower()
    for bad in ("because", "caused", "leads to", "results in", "due to", "above average", "below average", "proves"):
        assert bad not in src, bad
