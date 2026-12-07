"""Node tests for docs/assets/history_core.js: the rules that keep the History view honest (segment boundaries, source compatibility, no break-crossing growth).
All inputs are SYNTHETIC; they exercise logic, not real findings."""
import json, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]

def node(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    code = f"const HC=require({json.dumps(str(ROOT / 'docs/assets/history_core.js'))});\n{js}"
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

def throws(js):
    return node(f"let t=false;try{{{js}}}catch(e){{t=e.message}}console.log(JSON.stringify(t));")

def test_growth_across_the_2000_2001_break_is_refused():
    for y0, y1 in ((1999, 2001), (2000, 2001), (2000, 2005), (1995, 2010)):
        msg = throws(f'HC.guardEmployment({y0},{y1},"NAICS")')
        assert isinstance(msg, str) and "break" in msg, (y0, y1, msg)
    assert "break" in throws('HC.guardEmployment(2000,2001,"SIC")')

def test_naics_and_sic_windows_stay_inside_their_own_classification():
    assert node('console.log(JSON.stringify([HC.guardEmployment(2001,2025,"NAICS"),HC.guardEmployment(1990,2000,"SIC"),HC.guardEmployment(2019,2025,"NAICS")]))') == [True, True, True]
    assert "starts in 2001" in throws('HC.guardEmployment(1990,2000,"NAICS")')
    assert "ends in 2000" in throws('HC.guardEmployment(2001,2005,"SIC")')
    assert "break" in throws('HC.guardEmployment(1990,2002,"SIC")')

def test_growth_uses_one_block_and_returns_missing_as_null():
    out = node('''const b={years:[2001,2002,2003],classification:"NAICS"};
      console.log(JSON.stringify([HC.growth(b,[100,110,121],2001,2003),HC.growth(b,[100,null,121],2001,2002),HC.growth(b,[0,1,2],2001,2003)]))''')
    assert out[0] == pytest.approx(21.0) and out[1] is None and out[2] is None
    assert throws('HC.growth({years:[1999,2000,2001],classification:"NAICS"},[1,2,3],2000,2001)')

def test_index_and_sum_do_not_fill_missing():
    out = node('''const s=HC.sumSeries({a:[1,null],b:[2,5]},["a","b","zzz"],2);
      console.log(JSON.stringify([HC.indexTo([2001,2002],[50,100],2001),HC.indexTo([2001,2002],[null,100],2001),s.sums,s.missing]))''')
    assert out[0] == [100, 200] and out[1] == [None, None] and out[2] == [3, 5] and out[3] == [0, 1]

def test_population_change_is_inside_one_segment_only():
    seg = '{points:[{},{},{}]}'
    out = node(f'console.log(JSON.stringify([HC.segmentChange({seg},[100,110,120]),HC.segmentChange({seg},[100,110,120],0,1)]))')
    assert out == [pytest.approx(20.0), pytest.approx(10.0)]
    assert throws(f'HC.segmentChange({seg},[1,2,3],1,1)')
    assert throws(f'HC.segmentChange({seg},[1,2,3],0,9)')
    assert "never combined" in throws('HC.crossSegment()')

def test_segment_lines_are_never_joined_and_x_positions_follow_the_calendar():
    out = node('''const segs=[{id:"a",points:[{kind:"july",year:2009},{kind:"july",year:2010}]},{id:"b",points:[{kind:"base",year:2010},{kind:"july",year:2010}]}];
      const L=HC.segmentLines(segs,{a:[1,2],b:[3,null]},HC.pointX);
      console.log(JSON.stringify([L.length,L[0].pts.length,L[1].pts.length,HC.pointX({kind:"base",year:2020}),HC.pointX({kind:"july",year:2020})]))''')
    assert out == [2, 2, 1, 2020.25, 2020.5]

def acs_fixture():
    return '''const acs={source:"acs5",end_years:[2009,2014]};const cpi={2009:100,2014:120};
      const rec={med_income:[50000,66000],med_income_moe:[1000,1000]};'''

def test_acs_change_nominal_real_and_significance():
    out = node(acs_fixture() + '''const n=HC.acsChange(acs,rec,"med_income",0,1);const r=HC.acsChange(acs,rec,"med_income",0,1,{real:true,cpi});
      const flat=HC.acsChange(acs,{med_income:[50000,50500],med_income_moe:[1000,1000]},"med_income",0,1);
      const nomoe=HC.acsChange(acs,{med_income:[50000,66000]},"med_income",0,1,{real:true,cpi});
      console.log(JSON.stringify([n.change,r.change,r.significant,flat.significant,nomoe.significant]))''')
    assert out[0] == pytest.approx(32.0) and out[1] == pytest.approx((66000 / (50000 * 1.2) - 1) * 100) and out[2] == 1 and out[3] == 0 and out[4] is None

def test_acs_change_refuses_non_acs_tables_and_long_form_has_no_change_function():
    assert "only ACS" in throws('HC.acsChange({source:"census2000_sf3_long_form",end_years:[2000,2009]},{x:[1,2]},"x",0,1)')
    assert node('console.log(JSON.stringify(Object.keys(HC).filter(k=>/change|growth/i.test(k)&&/long|sf3|2000/i.test(k))))') == []
    row = node('console.log(JSON.stringify(HC.longFormRow({fields:["a","b"],values:{"01001":[1,2]}},"01001")))')
    assert row == {"a": 1, "b": 2}

def test_real_conversion_and_status_text():
    out = node('console.log(JSON.stringify([HC.toReal(20,1.25),HC.toReal(null,1.25),HC.cpiFactor({2001:100,2025:200},2001,2025),HC.cpiFactor({2001:100},2001,2025)]))')
    assert out[0] == pytest.approx(-4.0) and out[1] is None and out[2] == 2 and out[3] is None
    st = node('console.log(JSON.stringify(HC.STATUS_TEXT))')
    assert "not comparable" in st["not_comparable_connecticut"] and "no allocation" in st["not_comparable_connecticut"]
    assert {"boundary_changed", "split_not_comparable", "recoded_same_area", "discontinued_merged", "stable_fips_no_documented_change"} <= set(st)
