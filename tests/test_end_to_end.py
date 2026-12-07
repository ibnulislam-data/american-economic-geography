"""End-to-end smoke test of pipeline -> JSON -> site findings code.
All data here are SYNTHETIC test fixtures generated in memory with the network mocked.
They are written only to a temporary directory and never to the website or data/processed."""
import io, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np, pandas as pd, pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build_data as b


def synth(seed=0, n=200):
    rng = np.random.default_rng(seed)
    st = np.repeat([1, 2, 3, 4], n // 4); co = np.tile(np.arange(1, n // 4 + 1) * 2 - 1, 4)
    base = rng.integers(5_000, 900_000, n)
    pop = pd.DataFrame({"SUMLEV": "050", "REGION": st, "DIVISION": 1, "STATE": st, "COUNTY": co,
                        "STNAME": [f"State{s}" for s in st], "CTYNAME": [f"County{i}" for i in range(n)], "ESTIMATESBASE2020": base})
    cum = base.astype(float)
    for y in range(2020, 2026):          # 2020 = April-June 2020, as in the Census files; estimates obey the Census identity
        tot = 0
        for p in ("DOMESTICMIG", "INTERNATIONALMIG", "NATURALCHG", "RESIDUAL"):
            c = (base * rng.normal(0, .004, n)).round(); pop[f"{p}{y}"] = c; tot = tot + c
        cum = cum + tot; pop[f"POPESTIMATE{y}"] = cum
    fips = [f"{s:02d}{c:03d}" for s, c in zip(st, co)]
    acs = lambda: [["NAME", *b.ACS_VARS, "state", "county"]] + [[f"c{i}", str(int(base[i])), str(int(rng.integers(30000, 120000))), str(int(rng.integers(80000, 900000))),
                   str(int(rng.integers(600, 2500))), str(int(rng.integers(20, 40))), str(int(base[i] / 2.5)), f[:2], f[2:]] for i, f in enumerate(fips)]
    q = lambda: pd.DataFrame({"area_fips": fips, "own_code": 0, "agglvl_code": 70, "annual_avg_estabs_count": rng.integers(50, 20000, n),
                              "annual_avg_emplvl": rng.integers(500, 400000, n), "total_annual_wages": rng.integers(10**7, 10**10, n), "disclosure_code": " "}).to_csv(index=False).encode()
    return pop.to_csv(index=False).encode("latin-1"), acs, q


def test_pipeline_to_site_findings(monkeypatch):
    popcsv, acs, q = synth()
    def fake_get(url, **kw):
        if "co-est" in url: return SimpleNamespace(content=popcsv)
        if "api.census.gov" in url: return SimpleNamespace(json=acs)
        if "bls.gov" in url: return SimpleNamespace(content=q())
        raise AssertionError(url)
    tmp = Path(tempfile.mkdtemp())
    try:
        monkeypatch.setattr(b, "get", fake_get); monkeypatch.setattr(b, "OUT", tmp / "docs_data"); monkeypatch.setattr(b, "PROC", tmp / "proc")
        b.main()
        S = json.loads((tmp / "docs_data" / "summary.json").read_text())
        rows = json.loads((tmp / "docs_data" / "counties.json").read_text())
        meta = json.loads((tmp / "docs_data" / "meta.json").read_text())
        assert len(rows) == 200 and all(v["status"] == "ok" for v in meta["sources"].values())
        assert "NaN" not in (tmp / "docs_data" / "counties.json").read_text()
        # Phase 1: components + residual reconcile with total change, end to end (synthetic data)
        rc = S["reconciliation"]
        assert rc["n_checked"] == 200 and rc["n_exact"] == 200 and rc["max_abs_gap"] == 0
        assert all(abs(r["components_gap"]) < 1e-6 for r in rows) and all("residual" in r for r in rows)
        for r in S["regions"]:
            assert abs((r["pop_latest"] - r["pop_base"]) - (r["dom_mig"] + r["intl_mig"] + r["natural"] + r["residual"])) < 1e-6
        assert S["scenario"]["elapsed_years"] == 5.25 and S["scenario"]["target_date"] == "July 1, 2035"
        if shutil.which("node") is None: pytest.skip("node not installed")
        js = f"""const {{CHAPTERS}}=require({json.dumps(str(ROOT / 'docs/assets/chapters.js'))});
const S=require({json.dumps(str(tmp / 'docs_data/summary.json'))}),rows=require({json.dumps(str(tmp / 'docs_data/counties.json'))});
let out=[];for(const c of CHAPTERS){{for(const t of c.findings({{S,rows}}))out.push(t);}}
console.log(JSON.stringify(out));"""
        res = subprocess.run(["node", "-e", js], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        lines = json.loads(res.stdout)
        assert len(lines) >= 12 and not any(("NaN" in l or "undefined" in l or "null" in l) for l in lines), lines
        assert any("Reconciliation check" in l and "200 of 200" in l for l in lines), lines
        assert any("residual" in l for l in lines) and any(l.startswith("Method used:") for l in lines), lines
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
