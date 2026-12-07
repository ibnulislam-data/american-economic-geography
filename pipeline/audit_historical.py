"""Historical (2000-2025, and 1990s context) source audit. Probes and records; integrates NOTHING and fills nothing.
Writes audit/historical_audit.json and audit/HISTORICAL_AUDIT.md. Run on the Actions runner (open internet).
Every probe is wrapped so a failure is recorded as a finding, not hidden."""
import datetime, io, json, os, re, sys, traceback, zipfile
from pathlib import Path
import pandas as pd, requests

UA = {"User-Agent": "american-economic-geography historical audit (+https://github.com/ibnulislam-data/american-economic-geography)"}
OUT = Path(__file__).resolve().parents[1] / "audit"
KEY = os.environ.get("CENSUS_API_KEY", "").strip()
R = {"run_utc": datetime.datetime.utcnow().isoformat() + "Z", "probes": {}, "fips": {}}
CENSUS = "https://www2.census.gov/programs-surveys/popest/"

def get(url, **kw):
    return requests.get(url, headers=UA, timeout=600, **kw)

def probe(name):
    def deco(fn):
        try:
            R["probes"][name] = {"ok": True, **(fn() or {})}
        except Exception as e:
            R["probes"][name] = {"ok": False, "error": repr(e)[:400], "trace": traceback.format_exc()[-400:]}
        print(name, {k: v for k, v in R["probes"][name].items() if k not in ("trace",)}, flush=True)
        return fn
    return deco

def csv_probe(url, **read):
    r = get(url); info = {"url": url, "status": r.status_code, "bytes": len(r.content)}
    r.raise_for_status()
    df = pd.read_csv(io.BytesIO(r.content), encoding="latin-1", dtype=str, **read)
    return df, info

def county_fips(df, state="STATE", county="COUNTY", sumlev="SUMLEV"):
    d = df[df[sumlev].astype(str).str.lstrip("0") == "50"] if sumlev in df else df
    return sorted((d[state].str.zfill(2) + d[county].str.zfill(3)).unique())

# ---------- Population estimates ----------
@probe("pep_2000_2010_intercensal_totals")
def _():
    df, info = csv_probe(CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-tot.csv")
    f = county_fips(df); R["fips"]["pep2000int"] = f
    pop = [c for c in df.columns if c.startswith(("POPESTIMATE", "ESTIMATESBASE", "CENSUS"))]
    return {**info, "n_columns": len(df.columns), "pop_columns": pop, "n_counties": len(f), "has_components": any("NATURAL" in c or "MIG" in c for c in df.columns)}

@probe("pep_2000_2010_evaluation_alldata")
def _():
    df, info = csv_probe(CENSUS + "datasets/2010/2010-eval-estimates/co-est2010-alldata.csv")
    f = county_fips(df); R["fips"]["pep2010eval"] = f
    comp = [c for c in df.columns if re.match(r"(NATURALINC|NETMIG|INTERNATIONALMIG|DOMESTICMIG|RESIDUAL|BIRTHS|DEATHS|NPOPCHG)", c)]
    return {**info, "n_columns": len(df.columns), "component_columns": comp, "n_counties": len(f), "columns_head": list(df.columns)[:12]}

@probe("pep_2010_2020")
def _():
    df, info = csv_probe(CENSUS + "datasets/2010-2020/counties/totals/co-est2020-alldata.csv")
    f = county_fips(df); R["fips"]["pep2020"] = f
    comp = [c for c in df.columns if re.match(r"(NATURALCHG|NETMIG|INTERNATIONALMIG|DOMESTICMIG|RESIDUAL)", c)]
    # consistency: Census 2010 population here vs the 2000-2010 intercensal file's 2010 value
    out = {**info, "n_counties": len(f), "component_columns": comp[:12], "has_estimatesbase2020": "POPESTIMATE2020" in df.columns}
    try:
        a = df[df.SUMLEV.astype(str).str.lstrip("0") == "50"].copy(); a["fips"] = a.STATE.str.zfill(2) + a.COUNTY.str.zfill(3)
        b, _i = csv_probe(CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-tot.csv")
        b = b[b.SUMLEV.astype(str).str.lstrip("0") == "50"].copy(); b["fips"] = b.STATE.str.zfill(2) + b.COUNTY.str.zfill(3)
        m = a.merge(b, on="fips", suffixes=("_20", "_00"))
        c10 = [c for c in b.columns if c.startswith("CENSUS2010POP")]
        if c10 and "CENSUS2010POP_20" in m:
            d = (pd.to_numeric(m["CENSUS2010POP_20"]) - pd.to_numeric(m[c10[0]] if c10[0] in m else m[c10[0] + "_00"])).abs()
            out["census2010_pop_mismatch_counties"] = int((d > 0).sum()); out["census2010_pop_max_abs_diff"] = float(d.max()); out["n_merged"] = int(len(m))
    except Exception as e:
        out["cross_vintage_check_error"] = repr(e)[:200]
    return out

@probe("pep_1990s_page_links")
def _():
    r = get("https://www.census.gov/data/tables/time-series/demo/popest/1990s-county.html"); r.raise_for_status()
    links = sorted(set(re.findall(r'href="([^"]+\.(?:txt|csv|xls|xlsx|zip))"', r.text, re.I)))
    return {"status": r.status_code, "data_links": links[:40]}

@probe("county_change_reference_page")
def _():
    r = get("https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes.html")
    links = sorted(set(re.findall(r'href="([^"]+\.(?:txt|csv|xls|xlsx|pdf))"', r.text, re.I)))
    return {"status": r.status_code, "bytes": len(r.content), "links": links[:30], "title": (re.search(r"<title>(.*?)</title>", r.text, re.S) or [None, ""])[1].strip()[:120]}

# ---------- ACS / decennial via API ----------
def api(url, params):
    p = dict(params); 
    if KEY: p["key"] = KEY
    r = get(url, params=p); info = {"status": r.status_code, "ctype": r.headers.get("Content-Type"), "bytes": len(r.content)}
    try:
        j = r.json(); return j, info
    except Exception:
        info["head"] = r.text[:200].replace("\n", " "); return None, info

ACSV = "NAME,B19013_001E,B19013_001M,B25077_001E,B25077_001M,B25064_001E,B25064_001M,B25071_001E,B01003_001E"
for y in (2009, 2014, 2019, 2024):
    @probe(f"acs5_{y}_county")
    def _(y=y):
        j, info = api(f"https://api.census.gov/data/{y}/acs/acs5", {"get": ACSV, "for": "county:*"})
        if j is None: return {**info, "ok": False}
        df = pd.DataFrame(j[1:], columns=j[0]); f = sorted((df.state + df.county).unique()); R["fips"][f"acs{y}"] = f
        num = pd.to_numeric(df["B19013_001E"], errors="coerce")
        return {**info, "n_counties": len(f), "income_missing_or_sentinel": int((num.isna() | (num < 0)).sum()), "ct": [x for x in f if x.startswith("09")]}

DEC00 = {"P053001": "median household income 1999", "H076001": "median home value", "H063001": "median gross rent", "P001001": "total population"}
@probe("decennial_2000_sf3_county")
def _():
    j, info = api("https://api.census.gov/data/2000/dec/sf3", {"get": "NAME," + ",".join(DEC00), "for": "county:*"})
    if j is None: return {**info, "ok": False}
    df = pd.DataFrame(j[1:], columns=j[0]); f = sorted((df.state + df.county).unique()); R["fips"]["dec2000sf3"] = f
    num = pd.to_numeric(df["P053001"], errors="coerce")
    return {**info, "n_counties": len(f), "variables": DEC00, "income_missing": int(num.isna().sum()), "sample_row": j[1]}

@probe("decennial_1990_api_variables_endpoint")
def _():
    out = {}
    for ds in ("1990/dec/sf3", "1990/dec/sf1", "2000/dec/sf1"):
        r = get(f"https://api.census.gov/data/{ds}/variables.json"); out[ds] = {"status": r.status_code, "ctype": r.headers.get("Content-Type"), "bytes": len(r.content)}
    return out

# ---------- BLS QCEW annual files ----------
@probe("qcew_zip_availability_by_year")
def _():
    out = {}
    for y in range(1990, 2026):
        h = requests.head(f"https://data.bls.gov/cew/data/files/{y}/csv/{y}_annual_by_industry.zip", headers=UA, timeout=60, allow_redirects=True)
        out[y] = {"status": h.status_code, "mb": round(int(h.headers.get("Content-Length", 0)) / 1e6, 1) if h.ok else None}
    return {"years": out, "available": [y for y, v in out.items() if v["status"] == 200]}

def qcew_total(y):
    url = f"https://data.bls.gov/cew/data/files/{y}/csv/{y}_annual_by_industry.zip"
    r = get(url); r.raise_for_status(); z = zipfile.ZipFile(io.BytesIO(r.content))
    names = [n for n in z.namelist() if "Total, all industries" in n and n.endswith(".csv")]
    if not names: raise RuntimeError(f"no total file; sample {z.namelist()[:5]}")
    df = pd.read_csv(z.open(names[0]), dtype={"area_fips": str}, low_memory=False)
    cty = df[(df.agglvl_code == 70) & (df.own_code == 0)]
    us = df[(df.area_fips == "US000") & (df.own_code == 0)]
    f = sorted(cty.area_fips.unique()); R["fips"][f"qcew{y}"] = f
    out = {"member": names[0], "columns": list(df.columns)[:14], "n_rows": len(df), "n_county_rows": len(cty), "n_counties": len(f),
           "industry_codes": sorted(df.industry_code.astype(str).unique())[:5], "disclosure_nonblank": int(cty.disclosure_code.notna().sum()) if "disclosure_code" in cty else None,
           "emp_missing_or_zero": int((pd.to_numeric(cty.annual_avg_emplvl, errors="coerce").fillna(0) <= 0).sum()),
           "ct": [x for x in f if x.startswith("09")], "county_sum_employment": int(pd.to_numeric(cty.annual_avg_emplvl, errors="coerce").sum()),
           "county_sum_wages": float(pd.to_numeric(cty.total_annual_wages, errors="coerce").sum())}
    if len(us):
        ue = float(us.annual_avg_emplvl.iloc[0]); out.update(us_emp=ue, us_wages=float(us.total_annual_wages.iloc[0]),
                                                             county_over_us_emp=round(out["county_sum_employment"] / ue, 4))
    return out

for y in (1990, 1999, 2000, 2001, 2010):
    probe(f"qcew_{y}_total_all_industries")(lambda y=y: qcew_total(y))

@probe("qcew_open_api_old_year")
def _():
    out = {}
    for y in (2000, 2010):
        r = get(f"https://data.bls.gov/cew/data/api/{y}/a/industry/10.csv"); out[y] = {"status": r.status_code, "bytes": len(r.content)}
    return out

# ---------- CPI-U ----------
@probe("cpi_u_annual_1990_2025")
def _():
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", headers=UA, timeout=60, json={"seriesid": ["CUUR0000SA0"], "startyear": "1990", "endyear": "2009", "annualaverage": True})
    r2 = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", headers=UA, timeout=60, json={"seriesid": ["CUUR0000SA0"], "startyear": "2010", "endyear": "2025", "annualaverage": True})
    vals = {}
    for rr in (r, r2):
        for d in rr.json()["Results"]["series"][0]["data"]:
            if d["period"] == "M13": vals[int(d["year"])] = float(d["value"])
    return {"years_with_annual_average": sorted(vals), "missing_1990_2025": [y for y in range(1990, 2026) if y not in vals], "messages": [r.json().get("message"), r2.json().get("message")], "values": {str(k): v for k, v in sorted(vals.items())}}

# ---------- geographic comparability ----------
@probe("geographic_comparability_vs_2025")
def _():
    base = set(R["fips"].get("acs2024", []))
    pairs = {}
    for k, f in R["fips"].items():
        s = set(f)
        pairs[k] = {"n": len(s), "only_in_source_not_in_acs2024": sorted(s - base)[:40], "only_in_acs2024_not_in_source": sorted(base - s)[:40],
                    "n_only_source": len(s - base), "n_only_2024": len(base - s)}
    return {"reference": "acs2024 county list (planning regions in Connecticut)", "comparison": pairs}

OUT.mkdir(exist_ok=True)
(OUT / "historical_audit.json").write_text(json.dumps(R, indent=1, default=str))
lines = [f"# Historical source audit\n\nRun (UTC): {R['run_utc']}\n", "| Probe | OK | Key facts |", "|---|---|---|"]
for k, v in R["probes"].items():
    facts = "; ".join(f"{a}={str(b)[:90]}" for a, b in v.items() if a not in ("ok", "trace", "comparison", "years", "values"))
    lines.append(f"| {k} | {v['ok']} | {facts[:420]} |")
(OUT / "HISTORICAL_AUDIT.md").write_text("\n".join(lines) + "\n")
