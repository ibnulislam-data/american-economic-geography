"""Real-data source audit. Downloads nothing it does not report on; fabricates nothing.

Writes audit/real_data_audit.json and audit/REAL_DATA_AUDIT.md describing, per source:
HTTP status, size, header/columns, coverage actually observed, and Connecticut geography.
Run: python pipeline/audit_sources.py
"""
import io, json, os, sys, zipfile, datetime
from pathlib import Path
import pandas as pd, requests

UA = {"User-Agent": "american-economic-geography audit (+https://github.com/ibnulislam-data/american-economic-geography)"}
OUT = Path(__file__).resolve().parents[1] / "audit"
res = {"run_utc": datetime.datetime.utcnow().isoformat() + "Z", "sources": {}}

def rec(key, **kw):
    res["sources"][key] = kw
    print(key, {k: v for k, v in kw.items() if k != "detail"}, flush=True)

def fetch(url, **kw):
    return requests.get(url, headers=UA, timeout=300, **kw)

# 1. Census PEP
for vint, url in [("2025", "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/counties/totals/co-est2025-alldata.csv")]:
    try:
        r = fetch(url); r.raise_for_status()
        df = pd.read_csv(io.BytesIO(r.content), encoding="latin-1", dtype={"STATE": str, "COUNTY": str})
        cols = list(df.columns)
        cty = df[df.SUMLEV == 50]
        ct = cty[cty.STNAME == "Connecticut"]
        pe = [c for c in cols if c.startswith("POPESTIMATE")]
        rec(f"census_pep_{vint}", ok=True, bytes=len(r.content), rows=len(df), county_rows=len(cty),
            popestimate_cols=pe, has_residual=[c for c in cols if c.startswith("RESIDUAL")],
            ct_county_codes=sorted(ct.COUNTY.tolist()), ct_names=ct.CTYNAME.tolist())
    except Exception as e:
        rec(f"census_pep_{vint}", ok=False, error=repr(e)[:300])

# 2. ACS 5-year (records raw HTTP diagnostics so failures are explained, not guessed)
for y in (2024, 2019):
    for label, params in [("full", {"get": "NAME,B01003_001E,B19013_001E,B25077_001E,B25064_001E,B25071_001E,B25001_001E", "for": "county:*"}),
                          ("state_only", {"get": "NAME,B01003_001E", "for": "state:09"}),
                          ("ct_counties", {"get": "NAME,B01003_001E", "for": "county:*", "in": "state:09"})]:
        try:
            KEY = os.environ.get("CENSUS_API_KEY", "").strip()
            if KEY: params = dict(params, key=KEY)
            r = fetch(f"https://api.census.gov/data/{y}/acs/acs5", params=params)
            info = dict(status=r.status_code, ctype=r.headers.get("Content-Type"), bytes=len(r.content), head=r.text[:160].replace("\n", " "), key_present=bool(KEY), key_length=len(KEY))
            ok = False
            try:
                rows = r.json(); df = pd.DataFrame(rows[1:], columns=rows[0]); ok = True
                info.update(rows=len(df))
                if "state" in df and "county" in df:
                    info["ct_county_codes"] = sorted(df[df.state == "09"].county.tolist())
            except Exception as e:
                info["json_error"] = repr(e)[:120]
            rec(f"acs5_{y}_{label}", ok=ok, **info)
        except Exception as e:
            rec(f"acs5_{y}_{label}", ok=False, error=repr(e)[:300])

# 3. BLS QCEW: open-data API (what the pipeline uses) and downloadable annual ZIP
for y in (2019, 2023, 2024, 2025):
    url = f"https://data.bls.gov/cew/data/api/{y}/a/industry/10.csv"
    try:
        r = fetch(url)
        info = dict(status=r.status_code, bytes=len(r.content))
        if r.ok:
            df = pd.read_csv(io.BytesIO(r.content), dtype={"area_fips": str})
            info.update(rows=len(df), columns=list(df.columns)[:12])
        rec(f"qcew_api_{y}", ok=r.ok, **info)
    except Exception as e:
        rec(f"qcew_api_{y}", ok=False, error=repr(e)[:300])
for y in (2019, 2025):
    url = f"https://data.bls.gov/cew/data/files/{y}/csv/{y}_annual_by_industry.zip"
    try:
        h = requests.head(url, headers=UA, timeout=60, allow_redirects=True)
        info = dict(status=h.status_code, content_length=h.headers.get("Content-Length"))
        if h.ok:
            r = fetch(url); z = zipfile.ZipFile(io.BytesIO(r.content))
            names = z.namelist(); info.update(bytes=len(r.content), n_members=len(names), sample_members=names[:5])
        rec(f"qcew_zip_{y}", ok=h.ok, **info)
    except Exception as e:
        rec(f"qcew_zip_{y}", ok=False, error=repr(e)[:300])

# 4. Map geometry (TopoJSON used by the site)
try:
    r = fetch("https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json"); r.raise_for_status()
    geoms = r.json()["objects"]["counties"]["geometries"]
    ids = [g["id"] for g in geoms]
    rec("us_atlas_counties", ok=True, n=len(ids), ct_ids=sorted(i for i in ids if str(i).startswith("09")))
except Exception as e:
    rec("us_atlas_counties", ok=False, error=repr(e)[:300])

# 5. Price-index sources for the inflation phase (probe only: records what is reachable, estimates nothing)
import re
for key, url in [("cpi_urs_page", "https://www.bls.gov/cpi/research-series/r-cpi-u-rs-home.htm"),
                 ("cpi_urs_page_alt", "https://www.bls.gov/cpi/research-series/home.htm")]:
    try:
        r = fetch(url)
        links = sorted(set(re.findall(r'href="([^"]+\.(?:xlsx?|csv|txt|pdf))"', r.text, re.I)))
        rec(key, ok=r.ok, status=r.status_code, bytes=len(r.content), data_links=links[:25],
            mentions_allitems=bool(re.search("all items", r.text, re.I)))
    except Exception as e:
        rec(key, ok=False, error=repr(e)[:200])
try:
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": ["CUUR0000SA0"], "startyear": "2019", "endyear": "2024", "annualaverage": True}, headers=UA, timeout=60)
    j = r.json()
    ann = [(d["year"], d["value"]) for d in j["Results"]["series"][0]["data"] if d["period"] == "M13"]
    rec("cpi_u_api_annual_avg", ok=True, status=r.status_code, message=j.get("message"), annual=ann)
except Exception as e:
    rec("cpi_u_api_annual_avg", ok=False, error=repr(e)[:200])

OUT.mkdir(exist_ok=True)
(OUT / "real_data_audit.json").write_text(json.dumps(res, indent=2))
lines = [f"# Real-data source audit\n\nRun (UTC): {res['run_utc']}\n", "| Source | OK | Key facts |", "|---|---|---|"]
for k, v in res["sources"].items():
    facts = "; ".join(f"{a}={b}" for a, b in v.items() if a != "ok")
    lines.append(f"| {k} | {v['ok']} | {facts[:400]} |")
(OUT / "REAL_DATA_AUDIT.md").write_text("\n".join(lines) + "\n")
