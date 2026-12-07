"""Historical loaders (pipeline only; NOT wired into the website).

Builds tidy, source-labelled tables under data/historical/ plus a reproducible source-and-coverage record.
Rules (user decisions 2026-12-07):
  * Population-estimate vintages stay separate; no table chains levels across vintages.
  * Headline employment/wage period is 2001-2025 (NAICS); 1990-2000 (SIC) is supplementary and labelled.
  * ACS 5-year windows are the primary income/housing basis. 2000 Census long-form values are separate context and
    can never be turned into a growth rate against ACS (guarded in `acs_window_change`).
  * Connecticut and boundary-changed counties keep their documented status; nothing is allocated or imputed.
Pure functions are unit-tested; `build()` / `build_break()` run on the Actions runner (open internet)."""
import datetime, gzip, hashlib, io, json, os, re, sys, zipfile
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / "data" / "historical"
AUD = ROOT / "audit"
CENSUS = "https://www2.census.gov/programs-surveys/popest/"
UA = {"User-Agent": "american-economic-geography historical build (+https://github.com/ibnulislam-data/american-economic-geography)"}
HEADLINE_START, HEADLINE_END = 2001, 2025
COMP = r"^(BIRTHS|DEATHS|NATURALINC|NATURALCHG|INTERNATIONALMIG|DOMESTICMIG|NETMIG|RESIDUAL)(\d{4})$"

# ---------------------------------------------------------------- population (pure)
def county_rows(df):
    d = df[pd.to_numeric(df["SUMLEV"], errors="coerce") == 50].copy()
    d["fips"] = d["STATE"].astype(str).str.zfill(2) + d["COUNTY"].astype(str).str.zfill(3)
    return d

def melt_pep(df, vintage, segment, source):
    """Tidy long table from a Census PEP county file. One row per fips-year-measure.
    Measures: population (July 1 estimates), base_april1 (ESTIMATESBASE / CENSUS*POP) and components (flows, labelled per vintage).
    Nothing is converted, chained or filled; NaN stays NaN."""
    d = county_rows(df); out = []
    for c in d.columns:
        m = re.match(r"^POPESTIMATE(\d{4})$", c)
        if m: out.append(("population_july1", int(m.group(1)), c))
        m = re.match(r"^(ESTIMATESBASE|CENSUS)(\d{4})(POP)?$", c)
        if m: out.append(("april1_base_or_census", int(m.group(2)), c))
        m = re.match(COMP, c)
        if m: out.append((m.group(1).lower(), int(m.group(2)), c))
    frames = []
    for measure, year, col in out:
        f = pd.DataFrame({"fips": d["fips"].values, "year": year, "measure": measure, "value": pd.to_numeric(d[col], errors="coerce").values, "source_column": col})
        frames.append(f)
    t = pd.concat(frames, ignore_index=True)
    t["segment"], t["vintage"], t["source_file"] = segment, vintage, source
    return t

def parse_intercensal_xlsx(raw, name_to_fips):
    """raw: header-less DataFrame of one CO-EST2020INT-POP-XX sheet (strings). Returns (long table, unmapped county names, state_row dict).
    County rows start with '.'; the state row is the first row after the 4 header rows. Columns: base, 2010..2019, April 1 2020 Census."""
    state_row, rows, unmapped = None, [], []
    years = [2010 + i for i in range(10)]
    for _, r in raw.iterrows():
        a = str(r.iloc[0]) if pd.notna(r.iloc[0]) else ""
        vals = pd.to_numeric(pd.Series(list(r.iloc[1:13])), errors="coerce").tolist()
        if len(vals) < 12 or all(pd.isna(v) for v in vals):
            continue
        if a.startswith("."):
            key = a.lstrip(".").strip(); f = name_to_fips.get(key)
            if f is None: unmapped.append(key); continue
            rows.append((f, "april1_base_or_census", 2010, vals[0]))
            for y, v in zip(years, vals[1:11]): rows.append((f, "population_july1", y, v))
            rows.append((f, "april1_base_or_census", 2020, vals[11]))
        elif a and state_row is None and not a.startswith(("Table", "Intercensal", "Geographic")):
            state_row = {"name": a, "values": vals}
    t = pd.DataFrame(rows, columns=["fips", "measure", "year", "value"])
    return t, unmapped, state_row

def base_tie_out(v2025_base, census2020, tol=0.5):
    """Compare two county Series indexed by fips (April 2020 base vs 2020 Census count). Returns dict; mismatches listed, never overwritten."""
    j = pd.concat({"v2025_base": v2025_base, "census2020": census2020}, axis=1, join="inner")
    d = (j.v2025_base - j.census2020)
    bad = j[d.abs() > tol]
    return {"n_compared": int(len(j)), "n_mismatch": int(len(bad)), "max_abs_diff": float(d.abs().max()) if len(j) else None,
            "sum_diff": float(d.sum()), "mismatches": {k: [float(r.v2025_base), float(r.census2020)] for k, r in bad.head(25).iterrows()},
            "only_in_v2025": sorted(set(v2025_base.index) - set(census2020.index))[:30], "only_in_census": sorted(set(census2020.index) - set(v2025_base.index))[:30]}

def state_tie_out(a, b, tol=0.5):
    """a, b: Series indexed by 2-digit state FIPS. Used where counties are not comparable (Connecticut) so state totals still tie out."""
    j = pd.concat({"a": a, "b": b}, axis=1, join="inner"); d = (j.a - j.b).abs()
    return {"n_states": int(len(j)), "n_mismatch": int((d > tol).sum()), "mismatch": {k: [float(r.a), float(r.b)] for k, r in j[d > tol].iterrows()}}

# ---------------------------------------------------------------- QCEW panels and break statistics (pure)
def stable_fips(comp, y0, y1):
    """Counties with a stable-FIPS status and an observation in every year y0..y1."""
    w = comp[(comp.year >= y0) & (comp.year <= y1)]
    g = w.groupby("fips").agg(n=("observed_in_qcew", "sum"), ok=("geography_status", lambda s: (s == "stable_fips_no_documented_change").all()))
    return sorted(g[(g.n == (y1 - y0 + 1)) & g.ok].index)

def qcew_panel(q, comp, y0=HEADLINE_START, y1=HEADLINE_END):
    """Headline panel: stable counties, years y0..y1, with an explicit `classification` label. Refuses a headline window that crosses SIC/NAICS."""
    if y0 <= 2000 <= y1:
        raise ValueError("headline window must not span the 2000/2001 SIC-to-NAICS break; use qcew_context_1990_2000 for SIC years")
    keep = stable_fips(comp, y0, y1)
    p = q[q.fips.isin(keep) & q.year.between(y0, y1)].copy()
    p["classification"] = "NAICS"
    return p

def qcew_context_1990_2000(q, comp):
    keep = stable_fips(comp, 1990, 2000)
    p = q[q.fips.isin(keep) & q.year.between(1990, 2000)].copy(); p["classification"] = "SIC"; p["role"] = "supplementary context"
    return p

def growth(series):
    s = series.sort_index(); return s.pct_change(fill_method=None) * 100

def gap_profile(qcew_total, benchmark_total, break_year=2001):
    """Approximate size of the classification break: gap_t = growth_QCEW(t) - growth_benchmark(t), in percentage points.
    The break year's gap is compared with every other year's gap (mean, sd, z, rank). This is an indicator, not an exact bridge:
    genuine economic differences between the two series are inside the gap."""
    g = (growth(qcew_total) - growth(benchmark_total)).dropna()
    others = g.drop(index=break_year, errors="ignore")
    if break_year not in g.index or len(others) < 3:
        return {"error": "insufficient overlap"}
    sd = others.std(ddof=1); z = (g[break_year] - others.mean()) / sd if sd > 0 else None
    rank = int((others.abs() >= abs(g[break_year])).sum()) + 1
    return {"break_year_gap_pp": float(g[break_year]), "other_years_mean_pp": float(others.mean()), "other_years_sd_pp": float(others.std(ddof=1)),
            "z": None if z is None else float(z), "rank_abs_among_years": rank, "n_years": int(len(g)), "gaps_pp": {int(k): round(float(v), 3) for k, v in g.items()}}

def county_growth_distribution(panel_wide):
    """panel_wide: fips x year. Median and quartiles of county growth by year (percent), computed on counties with both years present only."""
    out = {}
    ys = sorted(panel_wide.columns)
    for a, b in zip(ys[:-1], ys[1:]):
        r = ((panel_wide[b] / panel_wide[a]) - 1).replace([np.inf, -np.inf], np.nan).dropna() * 100
        out[b] = {"n": int(len(r)), "median": round(float(r.median()), 3), "q1": round(float(r.quantile(.25)), 3), "q3": round(float(r.quantile(.75)), 3)}
    return out

# ---------------------------------------------------------------- ACS windows and 2000 context (pure guards)
ACS_VARS = {"B19013_001E": "med_income", "B19013_001M": "med_income_moe", "B25077_001E": "med_home_value", "B25077_001M": "med_home_value_moe",
            "B25064_001E": "med_rent", "B25064_001M": "med_rent_moe"}
SF3_VARS = {"P053001": "med_hh_income_1999", "H076001": "med_home_value_2000", "H063001": "med_gross_rent_2000"}

def clean_negatives(s):
    s = pd.to_numeric(s, errors="coerce"); return s.where(s >= 0)

def acs_window_change(old, new, col):
    """Percent change between two ACS 5-year windows. Only table rows labelled source == 'acs5' are accepted; anything else
    (for example the 2000 Census long-form context table) raises, so a cross-source growth rate cannot be produced by accident."""
    for t in (old, new):
        if set(t["source"].unique()) != {"acs5"}:
            raise ValueError("acs_window_change only accepts ACS 5-year tables; 2000 Census long-form values are context, not a comparable base")
    j = old.set_index("fips")[[col]].join(new.set_index("fips")[[col]], lsuffix="_old", rsuffix="_new", how="inner")
    return (j[f"{col}_new"] / j[f"{col}_old"] - 1) * 100

# ---------------------------------------------------------------- runner code
def _get(url, **kw):
    import requests, time
    r = None
    for wait in (0, 5, 20, 60):
        time.sleep(wait); r = requests.get(url, headers=UA, timeout=600, **kw)
        if r.status_code != 429: break
    r.raise_for_status(); return r

def _csv(url):
    return pd.read_csv(io.BytesIO(_get(url).content), encoding="latin-1", dtype=str)

def write_gzip(path, raw):
    """Lossless gzip with a fixed header time, so rebuilding the same data gives byte-identical files."""
    with open(path, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=9, mtime=0) as g:
        g.write(raw)

def build():
    """Runner: population segments, 2020 base tie-out, ACS windows, 2000 context, coverage record. Writes data/historical/*."""
    HIST.mkdir(parents=True, exist_ok=True); rec = {"built_utc": datetime.datetime.utcnow().isoformat() + "Z", "tables": {}, "checks": {}, "errors": {}}
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    comp = pd.read_csv(HIST.parent / "historical_audit" / "county_year_comparability.csv", dtype={"fips": str})
    status = comp.groupby("fips").geography_status.first().to_dict()

    def save(name, df, **meta):
        df = df.copy(); df["geography_status"] = df["fips"].map(status).fillna("not_in_qcew_comparability_table")
        extra = {}
        if name.endswith(".csv.gz"):          # lossless gzip, mtime=0 so identical content gives identical bytes; the hash of the uncompressed CSV is recorded
            raw = df.to_csv(index=False).encode("utf-8")
            write_gzip(HIST / name, raw)
            extra = {"compression": "gzip (lossless; mtime=0)", "uncompressed_sha256": hashlib.sha256(raw).hexdigest(), "uncompressed_bytes": len(raw)}
        else:
            df.to_csv(HIST / name, index=False)
        rec["tables"][name] = {"rows": int(len(df)), "n_counties": int(df.fips.nunique()), "missing_values": int(df["value"].isna().sum()) if "value" in df else None, **meta, **extra}

    # --- three separate population vintages (never chained)
    try:
        a = _csv(CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-tot.csv")
        save("pop_2000_2010_intercensal.csv", melt_pep(a, "2000-2010 intercensal estimates", "2000-2010", "co-est00int-tot.csv"),
             source=CENSUS + "datasets/2000-2010/intercensal/county/co-est00int-tot.csv", period="2000-2010", note="totals only")
        e = _csv(CENSUS + "datasets/2010/2010-eval-estimates/co-est2010-alldata.csv")
        save("pop_components_2000_2010_evaluation.csv.gz", melt_pep(e, "2010 evaluation estimates (NOT intercensal)", "2000-2010", "co-est2010-alldata.csv"),
             source=CENSUS + "datasets/2010/2010-eval-estimates/co-est2010-alldata.csv", period="2000-2010",
             note="components and population are evaluation-vintage; levels differ from the intercensal totals and must not be combined with them")
        b = _csv(CENSUS + "datasets/2010-2020/counties/totals/co-est2020-alldata.csv")
        save("pop_2010_2020_vintage2020.csv.gz", melt_pep(b, "Vintage 2020 postcensal estimates", "2010-2020", "co-est2020-alldata.csv"),
             source=CENSUS + "datasets/2010-2020/counties/totals/co-est2020-alldata.csv", period="2010-2020", note="includes components")
        c = _csv(CENSUS + "datasets/2020-2025/counties/totals/co-est2025-alldata.csv")
        save("pop_2020_2025_vintage2025.csv", melt_pep(c, "Vintage 2025 postcensal estimates", "2020-2025", "co-est2025-alldata.csv"),
             source=CENSUS + "datasets/2020-2025/counties/totals/co-est2025-alldata.csv", period="2020-2025", note="Connecticut in planning regions; includes components")
    except Exception as ex:
        rec["errors"]["population"] = repr(ex)[:300]; raise
    # --- pending check: Vintage 2025 April 2020 base vs 2020 Census
    try:
        cc, bb = county_rows(c), county_rows(b)
        v25 = pd.to_numeric(cc.set_index("fips")["ESTIMATESBASE2020"], errors="coerce")
        census_cols = [x for x in bb.columns if re.match(r"^CENSUS2020POP$", x)]
        out = {"v2025_columns_with_2020": [x for x in cc.columns if "2020" in x and not x.startswith(("NATURAL", "BIRTH", "DEATH", "INTER", "DOMESTIC", "NETMIG", "RESIDUAL"))][:10], "v2020_file_has_CENSUS2020POP": bool(census_cols)}
        if census_cols:
            census20 = pd.to_numeric(bb.set_index("fips")[census_cols[0]], errors="coerce")
            out["county_level_vs_vintage2020_file_census2020pop"] = base_tie_out(v25, census20)
        # independent file: the 2010-2020 intercensal workbooks carry the April 1, 2020 Census column
        names = {f"{r.CTYNAME}, {r.STNAME}": r.fips for r in bb.itertuples()}
        pieces, unm, strow = [], [], {}
        import openpyxl  # noqa: F401
        for st in sorted(set(bb.STATE.str.zfill(2))):
            xr = _get(CENSUS + f"tables/2010-2020/intercensal/county/co-est2020int-pop-{st}.xlsx")
            raw = pd.read_excel(io.BytesIO(xr.content), header=None, dtype=str)
            t, um, sr = parse_intercensal_xlsx(raw, names); pieces.append(t); unm += um; strow[st] = sr
        inter = pd.concat(pieces, ignore_index=True); inter["vintage"] = "2010-2020 intercensal estimates"
        inter["segment"], inter["source_file"] = "2010-2020", "co-est2020int-pop-XX.xlsx"
        save("pop_2010_2020_intercensal.csv", inter[["fips", "year", "measure", "value", "segment", "vintage", "source_file"]],
             source=CENSUS + "tables/2010-2020/intercensal/county/co-est2020int-pop-XX.xlsx", period="2010-2020", note="totals only; county FIPS joined by county and state name")
        cen_xlsx = inter[(inter.measure == "april1_base_or_census") & (inter.year == 2020)].set_index("fips")["value"]
        out["unmapped_county_names_in_xlsx"] = unm[:20]
        out["county_level_vs_intercensal_xlsx_census2020"] = base_tie_out(v25, cen_xlsx)
        # state totals (covers Connecticut, where counties vs planning regions cannot be compared)
        v25_state = v25.groupby(v25.index.str[:2]).sum()
        out["state_level_vs_intercensal_xlsx_census2020"] = state_tie_out(v25_state, cen_xlsx.groupby(cen_xlsx.index.str[:2]).sum())
        out["national_sum"] = {"v2025_base": float(v25.sum()), "census2020_xlsx": float(cen_xlsx.sum())}
        rec["checks"]["vintage2025_base_vs_2020_census"] = out
    except Exception as ex:
        import traceback; rec["errors"]["base_check"] = repr(ex)[:300] + traceback.format_exc()[-300:]
    # --- ACS 5-year windows (primary income/housing basis) and 2000 long-form (context only)
    try:
        import requests
        frames = []
        for y in (2009, 2014, 2019, 2024):
            u = f"https://api.census.gov/data/{y}/acs/acs5?get=NAME,{','.join(ACS_VARS)}&for=county:*&key={key}"
            r = requests.get(u, headers=UA, timeout=300); r.raise_for_status(); j = r.json()
            d = pd.DataFrame(j[1:], columns=j[0]); d["fips"] = d["state"] + d["county"]
            for v, n in ACS_VARS.items(): d[n] = clean_negatives(d[v])
            d["window"] = f"{y-4}-{y}"; d["source"] = "acs5"; d["acs_end_year"] = y
            frames.append(d[["fips", "window", "acs_end_year", "source", *ACS_VARS.values()]])
        acs = pd.concat(frames); status_map = status
        acs["geography_status"] = acs.fips.map(status_map).fillna("not_in_qcew_comparability_table"); acs.to_csv(HIST / "acs5_windows.csv", index=False)
        rec["tables"]["acs5_windows.csv"] = {"rows": int(len(acs)), "n_counties": int(acs.fips.nunique()), "windows": sorted(acs.window.unique()),
            "missing_by_column": {c: int(acs[c].isna().sum()) for c in ACS_VARS.values()}, "note": "primary income/housing basis; overlapping windows are not used; compare non-overlapping windows only; margins of error retained"}
        u = f"https://api.census.gov/data/2000/dec/sf3?get=NAME,{','.join(SF3_VARS)}&for=county:*&key={key}"
        r = requests.get(u, headers=UA, timeout=300); r.raise_for_status(); j = r.json()
        d = pd.DataFrame(j[1:], columns=j[0]); d["fips"] = d["state"] + d["county"]
        for v, n in SF3_VARS.items(): d[n] = clean_negatives(d[v])
        d["source"] = "census2000_sf3_long_form"; d["role"] = "separate historical context; NOT comparable to ACS; no growth rates"
        d[["fips", "source", "role", *SF3_VARS.values()]].to_csv(HIST / "census2000_sf3_context.csv", index=False)
        rec["tables"]["census2000_sf3_context.csv"] = {"rows": int(len(d)), "n_counties": int(d.fips.nunique()), "missing_by_column": {c: int(d[c].isna().sum()) for c in SF3_VARS.values()},
            "note": "income is calendar-1999 income; housing values are April 2000 self-reports; ACS is a pooled 5-year sample with different definitions and sampling; not bridged"}
    except Exception as ex:
        rec["errors"]["acs_sf3"] = repr(ex)[:300]
    # --- employment: headline (NAICS, 2001-2025) and supplementary (SIC, 1990-2000), separate files
    q = pd.read_csv(HIST.parent / "historical_audit" / "qcew_county_year.csv", dtype={"fips": str})
    hp = qcew_panel(q, comp); hp["geography_status"] = "stable_fips_no_documented_change"; hp.to_csv(HIST / "qcew_headline_2001_2025.csv", index=False)
    sp = qcew_context_1990_2000(q, comp); sp["geography_status"] = "stable_fips_no_documented_change"; sp.to_csv(HIST / "qcew_context_1990_2000_sic.csv", index=False)
    rec["tables"]["qcew_headline_2001_2025.csv"] = {"rows": int(len(hp)), "n_counties": int(hp.fips.nunique()), "missing_employment": int(hp.employment.isna().sum()), "classification": "NAICS", "role": "headline"}
    rec["tables"]["qcew_context_1990_2000_sic.csv"] = {"rows": int(len(sp)), "n_counties": int(sp.fips.nunique()), "missing_employment": int(sp.employment.isna().sum()), "classification": "SIC", "role": "supplementary context"}
    (HIST / "SOURCES_COVERAGE.json").write_text(json.dumps(rec, indent=1, default=str)); print(json.dumps(rec["checks"], indent=1, default=str)[:3000])
    return rec

def _bls(series, y0, y1):
    import requests
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", json={"seriesid": [series], "startyear": str(y0), "endyear": str(y1)}, headers=UA, timeout=120)
    r.raise_for_status(); return r.json()

def ces_annual(series="CEU0000000001", y0=1990, y1=2025):
    """Annual average of monthly CES levels, only for years with all 12 months present (otherwise the year is omitted, never estimated)."""
    rows = {}
    for a in range(y0, y1 + 1, 10):
        j = _bls(series, a, min(a + 9, y1))
        for s in j["Results"]["series"]:
            for d in s["data"]:
                if d["period"].startswith("M") and d["period"] != "M13" and d["value"] not in ("-", ""):
                    rows.setdefault(int(d["year"]), {})[d["period"]] = float(d["value"])
    return pd.Series({y: np.mean(list(m.values())) for y, m in rows.items() if len(m) == 12}).sort_index()

def build_break():
    """Runner: quantify the 2000/2001 QCEW classification break. Benchmarks QCEW national growth against BLS CES total nonfarm growth
    (a different survey, so the gap includes real differences; compare the break-year gap with the other years' gaps)."""
    out = {"built_utc": datetime.datetime.utcnow().isoformat() + "Z", "method": "gap_t = growth_QCEW(t) - growth_CES(t); break-year gap vs other years", "caveats": [
        "QCEW and CES are different programs (census of UI-covered jobs vs establishment survey); gaps contain real differences",
        "2001 also contains the 2001 recession; classification and cycle effects cannot be separated with these data",
        "No BLS bridge from SIC-basis 2000 to NAICS-basis 2000 was obtained"]}
    q = pd.read_csv(HIST.parent / "historical_audit" / "qcew_county_year.csv", dtype={"fips": str})
    comp = pd.read_csv(HIST.parent / "historical_audit" / "county_year_comparability.csv", dtype={"fips": str})
    ces = ces_annual(); out["ces_years"] = [int(ces.index.min()), int(ces.index.max()), int(len(ces))]
    v = json.load(open(AUD / "historical_validation.json"))["qcew"]
    us_e = pd.Series({int(y): s["emp_us"] for y, s in v.items() if s.get("emp_us")}); us_w = pd.Series({int(y): s["wages_us"] for y, s in v.items() if s.get("wages_us")})
    out["national_employment"] = gap_profile(us_e.loc[ces.index.intersection(us_e.index)], ces.loc[ces.index.intersection(us_e.index)])
    keep = stable_fips(comp, 1990, 2025); wide = q[q.fips.isin(keep)].pivot(index="fips", columns="year", values="employment")
    out["n_stable_counties_1990_2025"] = len(keep)
    out["county_median_growth_by_year_employment"] = county_growth_distribution(wide)
    ww = q[q.fips.isin(keep)].pivot(index="fips", columns="year", values="total_wages"); out["county_median_growth_by_year_wages"] = county_growth_distribution(ww)
    # share of counties with a decline each year (employment)
    out["share_counties_declining"] = {int(b): round(float(((wide[b] / wide[a] - 1) < 0).mean()), 4) for a, b in zip(wide.columns[:-1], wide.columns[1:])}
    (AUD / "qcew_break.json").write_text(json.dumps(out, indent=1, default=str)); print(json.dumps({k: out[k] for k in ("national_employment",)}, indent=1)[:2500])
    return out

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("build", "all"): build()
    if which in ("break", "all"): build_break()
