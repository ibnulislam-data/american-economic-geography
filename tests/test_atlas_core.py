"""Tests for the Map Explorer logic (docs/assets/atlas_core.js, run with Node) against the real exported history data.
They check the research rules: only published periods are offered, missing stays missing, segments are never chained,
changes follow the history_core guards, and real dollars are an optional CPI-U view."""
import json, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "docs/data/history.json").read_text()); HS = json.loads((ROOT / "docs/data/history_summary.json").read_text())


def node(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    pre = (f"const HCm=require({json.dumps(str(ROOT / 'docs/assets/history_core.js'))}); globalThis.HC=HCm;"
           f"const A=require({json.dumps(str(ROOT / 'docs/assets/atlas_core.js'))});"
           f"const D=require({json.dumps(str(ROOT / 'docs/data/history.json'))}), HS=require({json.dumps(str(ROOT / 'docs/data/history_summary.json'))}); const cpi=HS.cpi_u_annual_avg; const F=A.families(D,HS);")
    r = subprocess.run(["node", "-e", pre + js], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_six_separate_families_with_the_published_step_counts():
    out = node("console.log(JSON.stringify(F.map(f=>[f.id,f.steps.length,f.role])))")
    assert out == [["qcew", 25, "headline"], ["pop-inter2000", 11, "headline"], ["pop-inter2010", 12, "headline"], ["pop-v2025", 7, "headline"], ["acs", 4, "headline"], ["sic", 11, "context"]]


def test_steps_match_the_exported_arrays_exactly_so_no_year_is_invented():
    out = node("""const r={};for(const f of F){const n=f.steps.length;let bad=0;
      const fips=f.kind==='qcew'?Object.keys(f.emp.values):Object.keys(f.values);
      for(const k of fips.slice(0,400)){const arrs=f.kind==='qcew'?[f.emp.values[k],f.wag.values[k]]:f.kind==='pop'?[f.values[k]]:[f.values[k].med_income];for(const a of arrs)if(a&&a.length!==n)bad++;}
      r[f.id]=bad;} console.log(JSON.stringify(r))""")
    assert all(v == 0 for v in out.values()), out


def test_missing_values_stay_missing_and_are_never_filled():
    # ACS: a county with a missing income cell must give null at that step, in both nominal and real views
    out = node("""const f=F.find(x=>x.id==='acs');let hit=null;for(const [k,r] of Object.entries(f.values)){const i=r.med_income.findIndex(v=>v==null);if(i>=0){hit=[k,i];break;}}
      console.log(JSON.stringify({hit, nominal: hit?A.valueAt(f,'med_income',hit[0],hit[1],{cpi}):null, real: hit?A.valueAt(f,'med_income',hit[0],hit[1],{cpi,real:true}):null, series: hit?A.seriesFor(f,f.indicators[0],hit[0],{cpi}):null}))""")
    if out["hit"] is None: pytest.skip("no missing ACS income cell in this export")
    assert out["nominal"] is None and out["real"] is None and out["series"][out["hit"][1]] is None


def test_employment_change_uses_published_endpoints_only_and_matches_a_hand_calculation():
    out = node("""const f=F[0];const k='48201';const e=f.emp.values[k];console.log(JSON.stringify({got:A.valueAt(f,'emp_chg',k,24,{base:0}),want:(e[24]/e[0]-1)*100,zero:A.valueAt(f,'emp_chg',k,0,{base:0}),before:A.valueAt(f,'emp_chg',k,3,{base:5})}))""")
    assert abs(out["got"] - out["want"]) < 1e-9 and out["zero"] == 0 and out["before"] is None


def test_no_growth_across_the_sic_naics_break_because_the_families_never_meet():
    out = node("""const s=F.find(x=>x.id==='sic'), q=F[0];console.log(JSON.stringify({sic:[s.steps[0].year,s.steps.at(-1).year], q:[q.steps[0].year,q.steps.at(-1).year], sicLast:A.valueAt(s,'emp_chg','48201',s.steps.length-1,{base:0})}))""")
    assert out["sic"] == [1990, 2000] and out["q"] == [2001, 2025] and isinstance(out["sicLast"], (int, float))


def test_population_change_stays_inside_one_vintage():
    out = node("""const p=F.filter(f=>f.kind==='pop');const r={};for(const f of p){const a=f.values['48201'];r[f.id]=[A.valueAt(f,'pop_chg','48201',f.steps.length-1,{base:0}),(a.at(-1)/a[0]-1)*100];}console.log(JSON.stringify(r))""")
    for k, (got, want) in out.items(): assert abs(got - want) < 1e-9, k


def test_real_dollars_are_optional_cpi_u_in_the_last_period_dollars_and_only_for_dollar_indicators():
    out = node("""const f=F[0];const k='48201';const w=f.wag.values[k], e=f.emp.values[k];
      console.log(JSON.stringify({nom:A.valueAt(f,'wpj',k,0,{cpi}),real:A.valueAt(f,'wpj',k,0,{cpi,real:true}),want:(w[0]/e[0])*cpi['2025']/cpi['2001'],last:A.valueAt(f,'wpj',k,24,{cpi,real:true}),lastNom:A.valueAt(f,'wpj',k,24,{cpi}),jobsReal:A.valueAt(f,'emp',k,0,{cpi,real:true}),jobs:A.valueAt(f,'emp',k,0,{cpi})}))""")
    assert abs(out["real"] - out["want"]) < 1e-6 and abs(out["last"] - out["lastNom"]) < 1e-6 and out["jobsReal"] == out["jobs"]
    assert out["real"] > out["nom"]          # 2001 dollars are worth more in 2025 dollars


def test_wage_per_job_is_null_when_employment_is_zero_or_missing():
    out = node("""const f={kind:'qcew',classification:'NAICS',steps:[{year:2001},{year:2002}],emp:{years:[2001,2002],classification:'NAICS',values:{x:[0,null],y:[10,20]}},wag:{values:{x:[5,6],y:[100,null]}},indicators:[{key:'wpj',real:true}]};
      console.log(JSON.stringify([A.valueAt(f,'wpj','x',0,{}),A.valueAt(f,'wpj','x',1,{}),A.valueAt(f,'wpj','y',0,{}),A.valueAt(f,'wpj','y',1,{})]))""")
    assert out == [None, None, 10, None]


def test_colour_domain_is_pooled_over_all_periods_and_symmetric_for_change():
    out = node("""const f=F[0];const fips=Object.keys(f.emp.values);const d=A.pooledDomain(f,f.indicators.find(i=>i.key==='emp_chg'),fips,{base:0}), l=A.pooledDomain(f,f.indicators[0],fips,{});console.log(JSON.stringify({d,l}))""")
    assert out["d"]["lo"] == -out["d"]["hi"] and out["d"]["mode"] == "diverging" and out["d"]["n"] > 50000
    assert 0 < out["l"]["lo"] < out["l"]["hi"] and out["l"]["mode"] == "log"


def test_acs_margins_of_error_are_returned_for_the_same_period():
    out = node("""const f=F.find(x=>x.id==='acs');const ind=f.indicators[0];console.log(JSON.stringify([A.moeAt(f,ind,'48201',3,{cpi}),f.values['48201'].med_income_moe[3]]))""")
    assert out[0] == out[1] and out[0] > 0
