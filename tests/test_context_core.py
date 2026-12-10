"""County-panel and comparison logic (docs/assets/context_core.js) against the real exported data. Checks the research rules:
ranks are among comparable counties only, differences are hand-checkable, 'all counties combined' sums only counties with published values,
medians are never aggregated, and Connecticut/boundary-changed counties are never ranked or summed into a state total."""
import json, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]


def node(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    pre = (f"const HCm=require({json.dumps(str(ROOT / 'docs/assets/history_core.js'))}); globalThis.HC=HCm;"
           f"const AC=require({json.dumps(str(ROOT / 'docs/assets/atlas_core.js'))}); const X=require({json.dumps(str(ROOT / 'docs/assets/context_core.js'))});"
           f"const D=require({json.dumps(str(ROOT / 'docs/data/history.json'))}), HS=require({json.dumps(str(ROOT / 'docs/data/history_summary.json'))}); const F=AC.families(D,HS);"
           "const fam=id=>F.find(f=>f.id===id), ind=(f,k)=>f.indicators.find(i=>i.key===k); const fmt=v=>String(Math.round(v*100)/100);")
    r = subprocess.run(["node", "-e", pre + js], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_rank_and_difference_are_hand_checkable():
    out = node("console.log(JSON.stringify({r:X.rank([5,1,9,3,null],5), none:X.rank([1],1), nul:X.rank([1,2],null), d:X.diff(150,100,false), p:X.diff(3,5,true), z:X.diff(5,0,false), o:[X.ord(1),X.ord(2),X.ord(3),X.ord(11),X.ord(22),X.ord(112)]}))")
    assert out["r"] == {"rank": 2, "n": 4} and out["none"] is None and out["nul"] is None
    assert out["d"]["abs"] == 50 and out["d"]["pct"] == 50 and out["d"]["dir"] == "higher"
    assert out["p"]["abs"] == -2 and out["p"]["pct"] is None            # percent-valued measures: percentage points only
    assert out["z"]["pct"] is None                                      # no percent difference from a zero base
    assert out["o"] == ["1st", "2nd", "3rd", "11th", "22nd", "112th"]


def test_all_counties_combined_population_equals_a_direct_sum_over_counties_with_values():
    out = node("""const f=fam('pop-v2025'), i=ind(f,'pop'), fips=Object.keys(f.values), last=f.steps.length-1;
      let s=0,n=0; for(const k of fips){ if(D.status[k]&&D.status[k]!=='stable_fips_no_documented_change')continue; const v=f.values[k][last]; if(v!=null&&isFinite(v)){s+=v;n++;}}
      const a=X.aggregate(AC,f,i,fips,last,{}, D.status); console.log(JSON.stringify({a, s, n}))""")
    assert abs(out["a"]["value"] - out["s"]) < 1 and out["a"]["n"] == out["n"] and out["a"]["n"] > 3000


def test_connecticut_is_never_summed_into_a_state_total_and_medians_are_never_aggregated():
    out = node("""const q=fam('qcew'), fips=Object.keys(q.emp.values);
      const ct=X.aggregate(AC,q,ind(q,'emp'),fips,24,{},D.status,'09'); const a=fam('acs'), m=X.aggregate(AC,a,ind(a,'med_income'),Object.keys(a.values),3,{},D.status);
      console.log(JSON.stringify({ct,m}))""")
    assert "unavailable" in out["ct"] and "planning regions" in out["ct"]["unavailable"]
    assert "unavailable" in out["m"] and "median" in out["m"]["unavailable"]


def test_employment_change_for_all_counties_combined_uses_matching_counties_at_both_ends():
    out = node("""const q=fam('qcew'), c=ind(q,'emp_chg'), fips=Object.keys(q.emp.values), base=10, step=24;
      const a=X.aggregate(AC,q,c,fips,step,{base},D.status); let s0=0,s1=0;
      for(const k of fips){ if((D.status&&D.status[k]&&D.status[k]!=='stable_fips_no_documented_change'))continue; const g=AC.valueAt(q,c,k,step,{base}); if(g==null)continue;
        s0+=q.emp.values[k][base]; s1+=q.emp.values[k][step]; }
      console.log(JSON.stringify({a, hand:(s1/s0-1)*100}))""")
    assert abs(out["a"]["value"] - out["hand"]) < 1e-9


def test_panel_facts_do_not_rank_unstable_geography_and_say_why():
    out = node("""const a=fam('acs'), i=ind(a,'med_income'), fips=Object.keys(a.values);
      const bad=Object.keys(D.status).find(k=>D.status[k]==='boundary_changed'&&a.values[k]&&a.values[k].med_income[3]!=null);
      const good=fips.find(k=>!D.status[k]&&a.values[k].med_income[3]!=null);
      const mk=fp=>X.panelFacts({AC,fam:a,ind:i,fips,fp,step:3,opts:{},fmt,status:D.status,stateFips:fp.slice(0,2),stateName:'S'});
      const x=mk(bad), y=mk(good); console.log(JSON.stringify({bad:!!bad,good:!!good,a:x.rankText,b:y.rankText,m:y.median!=null,c:y.country.unavailable||null}))""")
    assert out["bad"] and out["good"], "fixtures: a boundary-changed and a stable county with ACS values must exist"
    assert out["a"].startswith("Not ranked") and "highest of" in out["b"] and out["m"]
    assert "median" in out["c"]                      # ACS medians: no state/national value is computed from counties


def test_compare_facts_state_gap_levels_and_skip_unpublished_or_unstable_places():
    out = node("""const q=fam('qcew'), i=ind(q,'emp'), fips=Object.keys(q.emp.values), st=null;
      const good=fips.filter(k=>!D.status[k]||D.status[k]==='stable_fips_no_documented_change').slice(0,2);
      const mkp=(k,n,stt)=>({fp:k,name:n,v:AC.valueAt(q,i,k,24,{}),s:AC.seriesFor(q,i,k,{}),st:stt});
      const r=X.compareFacts({AC,fam:q,ind:i,fips,status:D.status,step:24,opts:{},fmt,picks:[mkp(good[0],'A'),mkp(good[1],'B'),{fp:'x',name:'C',v:null,s:[],st:null},{fp:'y',name:'D',v:5,s:[5],st:'not_comparable_connecticut'}]});
      console.log(JSON.stringify(r))""")
    assert any("is highest" in l for l in out["lines"]) and any("median county" in l for l in out["lines"])
    assert any(n.startswith("C:") and "no published value" in n for n in out["notes"])
    assert any(n.startswith("D:") and "not ranked" in n for n in out["notes"])


def test_no_causal_or_average_language_in_context_text():
    src = (ROOT / "docs/assets/context_core.js").read_text().lower()
    for bad in ("because of", "caused by", "above average", "below average", "due to the"):
        assert bad not in src, bad


def test_acs_state_us_comparison_uses_published_values_and_is_hand_checkable():
    T = json.loads((ROOT / "docs/data/acs_state_us.json").read_text())
    import csv
    rows = list(csv.DictReader(open(ROOT / "data/context/acs5_state_us.csv")))
    us = [r for r in rows if r["geo_level"] == "us" and r["window"] == "2020-2024"][0]
    assert T["us"]["med_income"][3] == int(us["med_income"]) and T["us"]["med_income_moe"][3] == int(us["med_income_moe"])
    ga = [r for r in rows if r["geo_id"] == "13" and r["window"] == "2015-2019"][0]
    assert T["states"]["13"]["med_rent"][2] == int(ga["med_rent"])
    out = node("""const T=require(%s); const c=X.acsCompare({key:'med_income',step:3,v:80000,moe:1000,T,stateFips:'13',stateName:'Georgia',fmt});
      const d=X.acsCompare({key:'med_income',step:3,v:T.us.med_income[3]+500,moe:1000,T,stateFips:'13',stateName:'Georgia',fmt});
      const m=X.acsCompare({key:'med_income',step:3,v:80000,moe:1000,T,stateFips:'99',stateName:'Nowhere',fmt});
      console.log(JSON.stringify({c,d,m}))""" % json.dumps(str(ROOT / "docs/data/acs_state_us.json")))
    assert len(out["c"]["lines"]) == 2 and "Georgia median" in out["c"]["lines"][0] and "United States median" in out["c"]["lines"][1]
    assert "not averages of counties" in out["c"]["note"] and "2020-2024" in out["c"]["note"] and "inflation-adjusted" in out["c"]["note"]
    assert "do not show a clear difference" in out["d"]["lines"][1]            # gap of 500 is inside the 1,000 margin of error
    assert any("no official state estimate" in u for u in out["m"]["unavailable"])
    text = json.dumps(out).lower()
    assert "because" not in text and "caused" not in text


def test_exported_state_table_has_every_state_and_no_county_derived_values():
    T = json.loads((ROOT / "docs/data/acs_state_us.json").read_text())
    assert len(T["states"]) == 52 and T["windows"] == ["2005-2009", "2010-2014", "2015-2019", "2020-2024"]
    src = (ROOT / "pipeline/export_acs_state_us.py").read_text()
    assert "counties" not in src.split('"""')[2] and "mean(" not in src and ".median(" not in src      # copies published values only


def test_acs_comparison_is_correct_for_every_county_indicator_and_period():
    """Exhaustive: for every county, indicator and window with a published county value, the stated direction and gap match raw arithmetic against the published state and U.S. rows."""
    out = node("""const T=require(%s); const f=fam('acs'); const res={n:0,bad:[],noState:0,noUS:0,flagged:0};
      for (const fp of Object.keys(f.values)) for (const k of ['med_income','med_home_value','med_rent']) for (let s=0;s<4;s++){
        const rec=f.values[fp][k]; const v=rec?rec[s]:null; if(v==null) continue; const moe=(f.values[fp][k+'_moe']||[])[s];
        const c=X.acsCompare({key:k,step:s,v,moe,T,stateFips:fp.slice(0,2),stateName:'S',fmt:x=>String(Math.round(x))});
        const st=T.states[fp.slice(0,2)], us=T.us; res.n++;
        if(!st) res.noState++; if(us[k][s]==null) res.noUS++;
        const lines=c.lines; const exp=[]; if(st&&st[k][s]!=null) exp.push([st[k][s],'S']); if(us[k][s]!=null) exp.push([us[k][s],'United States']);
        if(lines.length!==exp.length){res.bad.push([fp,k,s,'line count']);continue}
        exp.forEach(([e,name],i)=>{const L=lines[i]; const want=v>e?'higher by':v<e?'lower by':'equal to it'; const gap=Math.abs(v-e);
          if(!L.startsWith(name+' median')||!L.includes(want)) res.bad.push([fp,k,s,'direction']);
          if(v!==e && !L.includes(String(Math.round(gap)))) res.bad.push([fp,k,s,'gap']);
          const clear=!(v!==e && moe!=null && gap<=moe); if(clear===L.includes('do not show a clear difference')) res.bad.push([fp,k,s,'moe rule']);});
      }
      res.bad=res.bad.slice(0,5); console.log(JSON.stringify(res))""" % json.dumps(str(ROOT / "docs/data/acs_state_us.json")))
    assert out["n"] > 9000 and out["bad"] == [] and out["noState"] == 0 and out["noUS"] == 0, out
