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


# ---------- round 2: continuity, identities, and the open questions from round 1 ----------
def page_links(url, pat=r'href="([^"]+\.(?:txt|csv|xls|xlsx|zip|pdf))"'):
    r = get(url); r.raise_for_status()
    return sorted(set(re.findall(pat, r.text, re.I))), r.text

@probe("pep_2010_2020_intercensal_page")
def _():
    out = {}
    for name, url in {"intercensal_2010_2020_counties": "https://www.census.gov/data/datasets/time-series/demo/popest/intercensal-2010-2020-counties.html",
                      "intercensal_2000_2010_counties": "https://www.census.gov/data/datasets/time-series/demo/popest/intercensal-2000-2010-counties.html",
                      "pep_1990s_counties": "https://www.census.gov/data/tables/time-series/demo/popest/1990s-county.html",
                      "pep_1990s_state": "https://www.census.gov/data/tables/time-series/demo/popest/1990s-state.html",
                      "pep_1990s_national": "https://www.census.gov/data/tables/time-series/demo/popest/1990s-national.html"}.items():
        try:
            links, txt = page_links(url)
            keep = [l for l in links if "asrh" not in l][:25]
            out[name] = {"status": 200, "n_links": len(links), "non_asrh_links": keep}
        except Exception as e:
            out[name] = {"error": repr(e)[:150]}
    return out

@probe("pep_2000_2010_identities_and_vintage_gap")
def _():
    ev, _i = csv_probe(CENSUS + "datasets/2010/2010-eval-estimates/co-est2010-alldata.csv")
    ev = ev[ev.SUMLEV.astype(str).str.lstrip("0") == "50"].copy(); ev["fips"] = ev.STATE.str.zfill(2) + ev.COUNTY.str.zfill(3)
    num = lambda c: pd.to_numeric(ev[c], errors="coerce")
    res = {"n": len(ev)}
    ok_nat = ok_chg = ok_mig = 0; tot = 0; maxgap = 0
    for y in range(2001, 2011):
        chg = num(f"NPOPCHG_{y}"); nat = num(f"NATURALINC{y}"); mig = num(f"NETMIG{y}"); resid = num(f"RESIDUAL{y}")
        dom = num(f"DOMESTICMIG{y}"); intl = num(f"INTERNATIONALMIG{y}")
        g1 = (chg - (nat + mig + resid)).abs(); g2 = (mig - (dom + intl)).abs(); g3 = (num(f"POPESTIMATE{y}") - num(f"POPESTIMATE{y-1}") - chg).abs()
        tot += len(ev); ok_nat += int((g1 == 0).sum()); ok_mig += int((g2 == 0).sum()); ok_chg += int((g3 == 0).sum()); maxgap = max(maxgap, float(g1.max()), float(g3.max()))
    res.update(identity_change_eq_nat_mig_resid_exact=f"{ok_nat}/{tot}", netmig_eq_dom_plus_intl_exact=f"{ok_mig}/{tot}", year_over_year_change_eq_npopchg_exact=f"{ok_chg}/{tot}", max_gap=maxgap)
    # vintage gap: evaluation (postcensal-based) vs intercensal totals
    it, _j = csv_probe(CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-tot.csv")
    it = it[it.SUMLEV.astype(str).str.lstrip("0") == "50"].copy(); it["fips"] = it.STATE.str.zfill(2) + it.COUNTY.str.zfill(3)
    m = ev.merge(it, on="fips", suffixes=("_ev", "_it"))
    for y in (2000, 2005, 2009, 2010):
        a = pd.to_numeric(m[f"POPESTIMATE{y}_ev"]); b = pd.to_numeric(m[f"POPESTIMATE{y}_it"]); d = (a - b).abs()
        res[f"POPESTIMATE{y}_eval_vs_intercensal"] = {"counties_differing": int((d > 0).sum()), "max_abs_diff": float(d.max()), "sum_diff": float((a - b).sum())}
    a = pd.to_numeric(m["CENSUS2000POP_ev"] if "CENSUS2000POP_ev" in m else m["CENSUS2000POP"]); res["census2000pop_national_sum"] = float(a.sum())
    return res

@probe("decennial_2000_vs_pep_census2000")
def _():
    j, info = api("https://api.census.gov/data/2000/dec/sf3", {"get": "NAME,P001001", "for": "county:*"})
    d = pd.DataFrame(j[1:], columns=j[0]); d["fips"] = d.state + d.county
    ev, _i = csv_probe(CENSUS + "datasets/2010/2010-eval-estimates/co-est2010-alldata.csv")
    ev = ev[ev.SUMLEV.astype(str).str.lstrip("0") == "50"].copy(); ev["fips"] = ev.STATE.str.zfill(2) + ev.COUNTY.str.zfill(3)
    m = d.merge(ev[["fips", "CENSUS2000POP"]], on="fips")
    diff = (pd.to_numeric(m.P001001) - pd.to_numeric(m.CENSUS2000POP)).abs()
    return {"n_merged": len(m), "counties_differing": int((diff > 0).sum()), "max_abs_diff": float(diff.max()), "sf3_sum": float(pd.to_numeric(m.P001001).sum()), "note": "SF3 is a sample-based long-form tabulation of total population; small differences from the 100% count are expected"}

def qcew_detail(y):
    url = f"https://data.bls.gov/cew/data/files/{y}/csv/{y}_annual_by_industry.zip"
    r = get(url); r.raise_for_status(); z = zipfile.ZipFile(io.BytesIO(r.content))
    name = [n for n in z.namelist() if "Total, all industries" in n and n.endswith(".csv")][0]
    df = pd.read_csv(z.open(name), dtype={"area_fips": str}, low_memory=False); df = df[df.own_code == 0]
    e = lambda x: pd.to_numeric(x.annual_avg_emplvl, errors="coerce").fillna(0).sum()
    cty = df[df.agglvl_code == 70]; real = cty[~cty.area_fips.str.endswith("999")]; unk = cty[cty.area_fips.str.endswith("999")]
    st = df[df.agglvl_code == 50]; us = df[df.area_fips == "US000"]
    return {"agglvls_present": sorted(df.agglvl_code.unique().tolist()), "county_rows": len(cty), "county_rows_excluding_999": len(real), "n_999_rows": len(unk),
            "emp_999_rows": float(e(unk)), "emp_counties_excl_999": float(e(real)), "emp_state_sum": float(e(st)), "emp_us": float(e(us)),
            "ratio_counties_excl_999_to_us": round(float(e(real)) / float(e(us)), 4), "ratio_state_sum_to_us": round(float(e(st)) / float(e(us)), 4),
            "agglvl_70_codes_nonstandard": sorted(set(cty.area_fips[~cty.area_fips.str.match(r"^\d{5}$")]))[:10]}
for yy in (2000, 2001, 2010, 2024):
    probe(f"qcew_{yy}_consistency_detail")(lambda yy=yy: qcew_detail(yy))

@probe("cpi_u_annual_1990_2025_chunked")
def _():
    vals = {}; msgs = []
    for a, b in ((1990, 1999), (2000, 2009), (2010, 2019), (2020, 2025)):
        rr = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", headers=UA, timeout=60, json={"seriesid": ["CUUR0000SA0"], "startyear": str(a), "endyear": str(b), "annualaverage": True})
        j = rr.json(); msgs.append(j.get("message"))
        for d in j["Results"]["series"][0]["data"]:
            if d["period"] == "M13": vals[int(d["year"])] = float(d["value"])
    return {"missing_1990_2025": [y for y in range(1990, 2026) if y not in vals], "values": {str(k): v for k, v in sorted(vals.items())}, "messages": msgs}

@probe("county_change_page_text")
def _():
    r = get("https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes.html"); r.raise_for_status()
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", r.text, flags=re.S); t = re.sub(r"<[^>]+>", " ", t); t = re.sub(r"\s+", " ", t)
    i = t.find("2020")
    return {"excerpt_2010s_2020s": t[t.find("Substantial Changes"): t.find("Substantial Changes") + 200], "mentions": {k: (k in t) for k in ("Broomfield", "Bedford", "Wade Hampton", "Shannon", "Valdez", "Connecticut", "Kusilvak", "Oglala")}}


@probe("pep_2010_2020_intercensal_xlsx_sample")
def _():
    out = {}
    for st in ("01", "09"):
        r = get(f"https://www2.census.gov/programs-surveys/popest/tables/2010-2020/intercensal/county/co-est2020int-pop-{st}.xlsx"); r.raise_for_status()
        raw = pd.read_excel(io.BytesIO(r.content), header=None, dtype=str)
        out[st] = {"bytes": len(r.content), "shape": list(raw.shape), "first_rows": raw.head(6).fillna("").values.tolist(), "last_rows": raw.tail(4).fillna("").values.tolist()}
    return out

@probe("pep_1990s_county_text_samples")
def _():
    links, _t = page_links("https://www.census.gov/data/tables/time-series/demo/popest/1990s-county.html")
    pref = {}
    for l in links:
        m = re.search(r"/counties/totals/([a-z0-9]+)_\d+\.txt", l)
        if m: pref[m.group(1)] = pref.get(m.group(1), 0) + 1
    out = {"totals_file_prefixes": pref}
    for name in sorted(pref)[:6]:
        r = get(f"https://www2.census.gov/programs-surveys/popest/tables/1990-2000/counties/totals/{name}_09.txt")
        out[name + "_09_head"] = r.text[:900] if r.ok else f"status {r.status_code}"
    return out

@probe("pep_2000_2010_intercensal_state_file_columns")
def _():
    r = get(CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-alldata-09.csv"); r.raise_for_status()
    df = pd.read_csv(io.BytesIO(r.content), encoding="latin-1", dtype=str, nrows=3)
    return {"n_columns": len(df.columns), "columns": list(df.columns)[:14], "ct_county_names": df.get("CTYNAME", pd.Series()).tolist()}

OUT.mkdir(exist_ok=True)
(OUT / "historical_audit.json").write_text(json.dumps(R, indent=1, default=str))
lines = [f"# Historical source audit\n\nRun (UTC): {R['run_utc']}\n", "| Probe | OK | Key facts |", "|---|---|---|"]
for k, v in R["probes"].items():
    facts = "; ".join(f"{a}={str(b)[:90]}" for a, b in v.items() if a not in ("ok", "trace", "comparison", "years", "values"))
    lines.append(f"| {k} | {v['ok']} | {facts[:420]} |")
(OUT / "HISTORICAL_AUDIT.md").write_text("\n".join(lines) + "\n")
