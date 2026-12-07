"""Tests for the interactive-view logic (nominal/real, county/resident, significance) and for every chapter's
data-driven text. Part 1 uses SYNTHETIC samples to exercise code paths. Part 2 runs the site's own JavaScript on the
REAL processed data in docs/data (skipped, with a stated reason, only if that data has not been generated)."""
import json, re, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"


def node(js):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    code = f"const H=require({json.dumps(str(ROOT / 'docs/assets/chapters.js'))});\n{js}"
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_nominal_is_default_and_real_swaps_key_only_when_available():
    out = node('''const sp={key:"income_change_pct",real:"income_change_real_pct",sig:"income_change_real_sig",label:"N",labelReal:"R",mode:"div",fmt:"pct"};
      const plain={key:"pop_change_pct",label:"P",mode:"div",fmt:"pct"};
      console.log(JSON.stringify([H.resolveSpec(sp), H.resolveSpec(sp,{basis:"nominal",sig:true}), H.resolveSpec(sp,{basis:"real",sig:false}),
        H.resolveSpec(sp,{basis:"real",sig:true}), H.resolveSpec(plain,{basis:"real",sig:true}), H.VIEW_DEFAULT]));''')
    d, nom_sig, real, real_sig, plain, vd = out
    assert vd == {"basis": "nominal", "weight": "county", "sig": False}
    assert d["key"] == "income_change_pct" and d["label"] == "N" and d["sigKey"] is None
    assert nom_sig["key"] == "income_change_pct" and nom_sig["sigKey"] is None      # significance is tested on the REAL change only
    assert real["key"] == "income_change_real_pct" and real["label"] == "R" and real["sigKey"] is None
    assert real_sig["sigKey"] == "income_change_real_sig"
    assert plain["key"] == "pop_change_pct" and plain["sigKey"] is None             # nothing to swap -> unchanged


def test_every_real_or_sig_map_has_both_keys_and_labels():
    maps = node('''const o=[];for(const c of H.CHAPTERS)for(const m of c.maps)o.push([c.slug,m]);console.log(JSON.stringify(o));''')
    n_real = 0
    for slug, m in maps:
        if m.get("real"):
            n_real += 1
            assert m["real"].endswith("_real_pct") and m.get("labelReal") and m["labelReal"] != m["label"], (slug, m["key"])
        if m.get("sig"):
            assert m.get("real") and m["sig"].endswith("_real_sig"), (slug, m["key"])
    assert n_real >= 4


def test_tooltip_shows_margin_of_error_and_significance_and_never_undefined():
    out = node('''const r={county:"A",state:"B",med_income:50000,med_income_moe:2000,v:5,s:0};
      console.log(JSON.stringify([H.tipHtml({key:"med_income",moe:"med_income_moe",fmt:"usd"},r),
        H.tipHtml({key:"v",fmt:"pct",sigKey:"s"},r), H.tipHtml({key:"v",fmt:"pct",sigKey:"missing"},r),
        H.tipHtml({key:"med_income",moe:"nope",fmt:"usd"},r)]));''')
    assert "± $2,000" in out[0] and "90% margin" in out[0]
    assert "significant change (90%): no" in out[1] and "not testable" in out[2]
    assert "±" not in out[3]
    assert not any(re.search(r"undefined|NaN", h) for h in out)


def test_detail_sections_missing_values_are_dashes_and_connecticut_is_explained():
    out = node('''console.log(JSON.stringify([H.detailSections({fips:"09110",county:"Capitol Planning Region",state:"Connecticut",pop_base:100,pop_latest:110,med_income:90000,med_income_moe:1500}),
      H.detailSections({fips:"01001",county:"X",state:"Y",employment:5,typology:"Growing, lower cost"})]));''')
    ct, al = out
    txt = json.dumps(ct, ensure_ascii=False)
    assert not re.search(r"undefined|NaN|null", txt)
    assert any("Connecticut" in n for n in ct["notes"]) and "$90,000 ± $1,500" in txt
    assert not any("Connecticut" in n for n in al["notes"])


def test_weighted_median_and_group_profile_hand_check():
    out = node('''console.log(JSON.stringify([H.wmed([1,2,3],[1,1,10]), H.wmed([1,null,3],[5,5,5]), H.wmed([],[]),
      H.groupProfile([{g:"a",v:1,pop_base:1},{g:"a",v:9,pop_base:10},{g:"b",v:2,pop_base:5},{g:null,v:100,pop_base:1}],"g","v")]));''')
    assert out[0] == 3 and out[1] == 1 and out[2] is None
    assert [g["group"] for g in out[3]] == ["a", "b"] and out[3][0]["wmed"] == 9


@pytest.fixture(scope="module")
def real():
    need = ["counties.json", "summary.json", "meta.json"]
    if not all((DATA / n).exists() for n in need):
        pytest.skip("docs/data has not been generated")
    S = json.loads((DATA / "summary.json").read_text())
    if "regional_weighted" not in S:
        pytest.skip("docs/data predates the weighted/MOE summaries; run the pipeline")
    return True


def test_every_chapter_text_on_real_data_has_no_nan_or_undefined(real):
    out = node(f'''const fs=require("fs");const S=JSON.parse(fs.readFileSync({json.dumps(str(DATA/"summary.json"))}));
      const rows=JSON.parse(fs.readFileSync({json.dumps(str(DATA/"counties.json"))}));const res={{}};
      for(const c of H.CHAPTERS){{res[c.slug]=c.findings({{S,rows,meta:{{}}}});}} console.log(JSON.stringify(res));''')
    assert len(out) == 6 and all(len(v) >= 3 for v in out.values()), {k: len(v) for k, v in out.items()}
    for slug, items in out.items():
        for t in items:
            assert not re.search(r"undefined|NaN|\[object|null|Infinity", t), (slug, t)


def test_every_chapter_stat_and_map_key_exists_in_real_data(real):
    out = node(f'''const fs=require("fs");const S=JSON.parse(fs.readFileSync({json.dumps(str(DATA/"summary.json"))}));
      const rows=JSON.parse(fs.readFileSync({json.dumps(str(DATA/"counties.json"))}));const miss=[];
      for(const c of H.CHAPTERS){{for(const m of c.maps)for(const k of [m.key,m.real,m.sig,m.moe].filter(Boolean)) if(!rows.some(r=>r[k]!=null)) miss.push([c.slug,"map",k]);
        for(const st of (c.stats||[])) for(const k of [st.key,st.real].filter(Boolean)) if(!(S.weighted&&S.weighted[k])) miss.push([c.slug,"stat",k]);}}
      console.log(JSON.stringify(miss));''')
    assert out == []


def test_real_view_values_match_hand_computation(real):
    """Independent recomputation of the real income change for one county from the published columns."""
    rows = json.loads((DATA / "counties.json").read_text()); S = json.loads((DATA / "summary.json").read_text())
    f = S["inflation"]["factors"]["acs"]
    r = next(x for x in rows if x.get("med_income") and x.get("med_income_base") and x.get("income_change_real_pct") is not None)
    expect = (r["med_income"] / (r["med_income_base"] * f) - 1) * 100
    assert r["income_change_real_pct"] == pytest.approx(expect, abs=0.01)
    assert r["income_change_pct"] == pytest.approx((r["med_income"] / r["med_income_base"] - 1) * 100, abs=0.01)   # nominal untouched
