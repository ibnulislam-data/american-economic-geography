#!/usr/bin/env python3
"""Build county-level datasets for the American Economic Geography project.

Retrieves public data (Census PEP, ACS 5-year, BLS QCEW), merges them on 5-digit
county FIPS, derives indicators, and writes JSON for the website.
Every source is optional except Census PEP; failures are recorded in meta.json,
never filled with substitute values.
"""
import io
import json
import os
import sys
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import inflation as infl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "data"
PROC = ROOT / "data" / "processed"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; american-economic-geography research project; "
                         "+https://github.com/ibnulislam-data/american-economic-geography)"}
REGIONS = {1: "Northeast", 2: "Midwest", 3: "South", 4: "West"}
POPEST_URLS = [
    ("2025", "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/counties/totals/co-est2025-alldata.csv"),
    ("2024", "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv"),
]
# Census PEP components. In the 2020s county files the "2020" column of each component covers
# April 1 - June 30, 2020 (estimates base to the first July 1 estimate); column "Y" for Y >= 2021
# covers July 1, Y-1 - June 30, Y. Census states that total population change includes a residual:
#   POPESTIMATE(latest) - ESTIMATESBASE2020 = NATURALCHG + INTERNATIONALMIG + DOMESTICMIG + RESIDUAL
# summed over every year column from 2020 through the latest year.
# Source: CO-EST2025-ALLDATA file layout, www2.census.gov/programs-surveys/popest/technical-documentation/
COMPONENT_PREFIXES = {"dom_mig": "DOMESTICMIG", "intl_mig": "INTERNATIONALMIG",
                      "natural": "NATURALCHG", "residual": "RESIDUAL"}
BASE_TO_JULY_YEARS = 0.25   # April 1 -> July 1 of the first estimate year (about 91 days)
SCENARIO_HORIZON = 2035     # mechanical extrapolation target: July 1, 2035
ACS_VARS = {"B01003_001E": "acs_pop", "B19013_001E": "med_income", "B25077_001E": "med_home_value",
            "B25064_001E": "med_rent", "B25071_001E": "rent_burden", "B25001_001E": "housing_units"}

# 90% margins of error published with each ACS estimate (Census convention: z = 1.645)
ACS_MOE_VARS = {"B19013_001M": "med_income_moe", "B25077_001M": "med_home_value_moe", "B25064_001M": "med_rent_moe"}
Z90 = 1.645


def get(url, **kw):
    r = requests.get(url, headers=HEADERS, timeout=180, **kw)
    r.raise_for_status()
    return r


# ---------- parsers (pure functions, unit-tested) ----------
def parse_popest(df):
    df = df[pd.to_numeric(df["SUMLEV"], errors="coerce") == 50].copy()
    df["fips"] = df["STATE"].astype(str).str.zfill(2) + df["COUNTY"].astype(str).str.zfill(3)
    years = sorted(int(c[11:]) for c in df.columns if c.startswith("POPESTIMATE") and c[11:].isdigit())
    if not years or years[0] != 2020:
        raise ValueError(f"PEP file has no POPESTIMATE2020 column (found years {years})")
    y1 = years[-1]
    # Components must cover the SAME window as total change (April 1, 2020 -> July 1, y1), so every
    # year column from 2020 (April-June 2020) onward is summed, and the residual is kept.
    missing = [f"{p}{y}" for p in COMPONENT_PREFIXES.values() for y in years if f"{p}{y}" not in df.columns]
    if missing:
        raise ValueError("PEP file is missing component columns needed to reconcile total change: " + ", ".join(missing[:8]))
    s = lambda p: sum(pd.to_numeric(df[f"{p}{y}"], errors="coerce") for y in years)
    out = pd.DataFrame({
        "fips": df["fips"], "state": df["STNAME"], "county": df["CTYNAME"],
        "region": pd.to_numeric(df["REGION"], errors="coerce").map(REGIONS),
        "pop_base": pd.to_numeric(df["ESTIMATESBASE2020"], errors="coerce"),
        "pop_latest": pd.to_numeric(df[f"POPESTIMATE{y1}"], errors="coerce"),
        **{k: s(p) for k, p in COMPONENT_PREFIXES.items()},
    })
    out.attrs["last_year"] = y1
    return out


def acs_json(resp, key_present=False):
    """Return the JSON rows, or raise an error that says what the Census API actually answered."""
    try:
        return resp.json()
    except ValueError:
        import re
        m = re.search(r"<title>(.*?)</title>", resp.text, re.S | re.I)
        raise ValueError(f"Census API returned non-JSON (HTTP {resp.status_code}, "
                         f"title={m.group(1).strip() if m else resp.text[:80]!r}, key_sent={key_present})")


def parse_acs(rows):
    df = pd.DataFrame(rows[1:], columns=rows[0])
    df["fips"] = df["state"] + df["county"]
    allv = {**ACS_VARS, **{k: v for k, v in ACS_MOE_VARS.items() if k in df}}
    for v, n in allv.items():
        df[n] = pd.to_numeric(df[v], errors="coerce")
        df.loc[df[n] < 0, n] = np.nan  # Census uses large negative sentinels for N/A (also for jam-value MOEs)
    return df[["fips", *allv.values()]]


def change_is_significant(new, base_in_new_dollars, moe_new, moe_base_in_new_dollars):
    """True/False when both margins exist, NaN otherwise. Census method: |difference| > z * sqrt(se1^2 + se2^2),
    i.e. |diff| > sqrt(moe1^2 + moe2^2) when both MOEs are 90% margins. Different periods do not overlap."""
    diff = (new - base_in_new_dollars).abs()
    moe = np.sqrt(moe_new ** 2 + moe_base_in_new_dollars ** 2)
    out = (diff > moe).astype(float)
    return out.where(moe.notna() & diff.notna())


def parse_qcew(df):
    df = df[(df["own_code"] == 0) & (df["agglvl_code"] == 70)].copy()
    est = [c for c in df.columns if c.startswith("annual_avg_estabs")][0]
    out = pd.DataFrame({"fips": df["area_fips"].astype(str).str.zfill(5), "estabs": df[est].astype(float),
                        "employment": df["annual_avg_emplvl"].astype(float),
                        "wages": df["total_annual_wages"].astype(float)})
    if "disclosure_code" in df.columns:  # 'N' = suppressed; values are not real zeros
        out.loc[df["disclosure_code"].astype(str).str.strip().eq("N").values, ["estabs", "employment", "wages"]] = np.nan
    return out.drop_duplicates("fips")


def pct(new, old):
    return (new / old.where(old > 0) - 1) * 100


# ---------- inflation (CPI-U fallback; see analysis/INFLATION_ADJUSTMENT.md) ----------
CPI_SERIES = "CUUR0000SA0"   # CPI-U, U.S. city average, all items, not seasonally adjusted
# Published benchmark for the national validation check (Census Bureau press release on the 2020-2024 ACS 5-year,
# January 2026): real median household income rose 4.4% between 2015-2019 and 2020-2024 (2024 dollars).
# Census adjusts with the R-CPI-U-RS; this pipeline uses CPI-U, so a small gap is expected. Tolerance is set in advance.
CENSUS_BENCHMARK_REAL_INCOME_PCT = 4.4
VALIDATION_TOLERANCE_PP = 0.5


def parse_cpi_api(j):
    """Annual-average (period M13) values from a BLS public-API response -> {year: value}. Missing years are absent."""
    out = {}
    for d in j["Results"]["series"][0]["data"]:
        if d.get("period") == "M13":
            out[int(d["year"])] = float(d["value"])
    return out


def fetch_cpi_u(y0, y1):
    r = requests.post("https://api.bls.gov/publicAPI/v1/timeseries/data/", headers=HEADERS, timeout=60,
                      json={"seriesid": [CPI_SERIES], "startyear": str(y0), "endyear": str(y1), "annualaverage": True})
    r.raise_for_status()
    return parse_cpi_api(r.json())


def inflation_factors(cpi, acs_year, q_years):
    """Build the factor dict used by derive(). Only factors whose two index values were actually retrieved are made."""
    f = {}
    if acs_year and (acs_year in cpi) and (acs_year - 5 in cpi):
        f["acs"] = infl.adjustment_factor(cpi[acs_year], cpi[acs_year - 5])
    if q_years and all(y in cpi for y in q_years):
        f["qcew"] = infl.adjustment_factor(cpi[q_years[1]], cpi[q_years[0]])
    return f


def national_validation(med_new, med_base, factor):
    """Compare our CPI-based real change in NATIONAL median household income with Census's published 4.4%."""
    ours = float(infl.real_pct_change(np.array([med_new], float), np.array([med_base], float), factor)[0])
    gap = ours - CENSUS_BENCHMARK_REAL_INCOME_PCT
    return {"our_real_change_pct": round(ours, 2), "census_published_pct": CENSUS_BENCHMARK_REAL_INCOME_PCT,
            "gap_pp": round(gap, 2), "tolerance_pp": VALIDATION_TOLERANCE_PP, "passed": bool(abs(gap) <= VALIDATION_TOLERANCE_PP),
            "national_median_new": med_new, "national_median_base": med_base}


def derive(pop, acs_new, acs_old, q_new, q_old, factors=None):
    df = pop.copy()
    df["pop_change_abs"] = df.pop_latest - df.pop_base
    df["pop_change_pct"] = pct(df.pop_latest, df.pop_base)
    for k in COMPONENT_PREFIXES:
        df[f"{k}_rate"] = df[k] / df.pop_base.where(df.pop_base > 0) * 100
    # Reconciliation: total change minus the sum of all four Census components. Should be 0 (Census
    # identity); kept as a column so any county where it is not 0 is visible rather than hidden.
    df["components_gap"] = df.pop_change_abs - (df.dom_mig + df.intl_mig + df.natural + df.residual)
    if acs_new is not None:
        df = df.merge(acs_new, on="fips", how="left")
        df["price_to_income"] = df.med_home_value / df.med_income
    if acs_new is not None and acs_old is not None:
        o = acs_old.add_suffix("_base").rename(columns={"fips_base": "fips"})
        df = df.merge(o, on="fips", how="left")
        df["income_change_pct"] = pct(df.med_income, df.med_income_base)
        df["home_value_change_pct"] = pct(df.med_home_value, df.med_home_value_base)
        df["acs_pop_change_pct"] = pct(df.acs_pop, df.acs_pop_base)
        df["housing_units_change_pct"] = pct(df.housing_units, df.housing_units_base)
        df["hu_vs_pop_gap"] = df.housing_units_change_pct - df.acs_pop_change_pct
        df["rent_change_pct"] = pct(df.med_rent, df.med_rent_base)
        if factors and "acs" in factors:   # real columns are ADDED; nominal/source columns above are untouched
            f = factors["acs"]
            for v, name in (("med_income", "income"), ("med_home_value", "home_value"), ("med_rent", "rent")):
                df[f"{v}_base_real"] = infl.to_target_dollars(df[f"{v}_base"], f)
                df[f"{name}_change_real_pct"] = infl.real_pct_change(df[v], df[f"{v}_base"], f)
                if f"{v}_moe" in df and f"{v}_moe_base" in df:
                    df[f"{name}_change_real_sig"] = change_is_significant(
                        df[v], df[f"{v}_base_real"], df[f"{v}_moe"], df[f"{v}_moe_base"] * f)
    if q_new is not None:
        df = df.merge(q_new, on="fips", how="left")
        df["wage_per_worker"] = df.wages / df.employment.where(df.employment > 0)
    if q_new is not None and q_old is not None:
        o = q_old.add_suffix("_base").rename(columns={"fips_base": "fips"})
        df = df.merge(o, on="fips", how="left")
        df["emp_change_abs"] = df.employment - df.employment_base
        df["emp_change_pct"] = pct(df.employment, df.employment_base)
        df["estab_change_abs"] = df.estabs - df.estabs_base
        df["estab_change_pct"] = pct(df.estabs, df.estabs_base)
        df["wage_per_worker_base"] = df.wages_base / df.employment_base.where(df.employment_base > 0)
        df["wage_change_pct"] = pct(df.wage_per_worker, df.wage_per_worker_base)
        if factors and "qcew" in factors:
            df["wage_per_worker_base_real"] = infl.to_target_dollars(df.wage_per_worker_base, factors["qcew"])
            df["wage_change_real_pct"] = infl.real_pct_change(df.wage_per_worker, df.wage_per_worker_base, factors["qcew"])
    return df


def typology(df):
    """Descriptive 2x2: growth (population AND employment growth above the median) x price-to-income."""
    need = ["pop_change_pct", "emp_change_pct", "price_to_income"]
    if not all(c in df for c in need):
        return df, None
    ok = df[need].notna().all(axis=1)
    med = {c: float(df.loc[ok, c].median()) for c in need}
    grow = (df.pop_change_pct > med["pop_change_pct"]) & (df.emp_change_pct > med["emp_change_pct"])
    cheap = df.price_to_income <= med["price_to_income"]
    lab = np.select([grow & cheap, grow & ~cheap, ~grow & cheap], ["Growing, lower cost", "Growing, higher cost",
                    "Lagging, lower cost"], default="Lagging, higher cost")
    df["typology"] = np.where(ok, lab, None)
    return df, med


def rank(df, col, n=10, asc=False, min_pop=0):
    d = df[df.pop_base >= min_pop].dropna(subset=[col]).sort_values(col, ascending=asc).head(n)
    return [{"fips": r.fips, "name": f"{r.county}, {r.state}", "value": round(float(r[col]), 2)} for _, r in d.iterrows()]


def weighted_mean(x, w):
    ok = x.notna() & w.notna() & (w > 0)
    return float((x[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() else None


def weighted_median(x, w):
    ok = x.notna() & w.notna() & (w > 0)
    if not ok.any():
        return None
    d = pd.DataFrame({"x": x[ok], "w": w[ok]}).sort_values("x")
    cum = d.w.cumsum()
    return float(d.x[cum >= d.w.sum() / 2].iloc[0])


def weighted_summary(df, cols, weight="pop_base"):
    """County-unweighted vs population-weighted mean and median. Weighted = what the average RESIDENT experienced;
    unweighted = what the average COUNTY experienced. Counties without a value are excluded from both, and n is reported."""
    out = {}
    for c in cols:
        if c not in df:
            continue
        ok = df[c].notna() & (df[weight] > 0)
        out[c] = {"n": int(ok.sum()), "unweighted_mean": float(df.loc[ok, c].mean()), "unweighted_median": float(df.loc[ok, c].median()),
                  "weighted_mean": weighted_mean(df[c], df[weight]), "weighted_median": weighted_median(df[c], df[weight]),
                  "weight": weight}
    return out


REGIONAL_COLS = ["pop_change_pct", "dom_mig_rate", "intl_mig_rate", "natural_rate", "emp_change_pct", "estab_change_pct", "wage_change_pct",
                 "wage_change_real_pct", "income_change_pct", "income_change_real_pct", "home_value_change_pct", "home_value_change_real_pct",
                 "rent_change_pct", "rent_change_real_pct", "price_to_income", "rent_burden", "med_income"]


def missing_record(df):
    """Per-variable count of counties with no value, and the Connecticut status. A record of gaps, never a fill."""
    cols = [c for c in df.columns if c not in ("fips", "state", "county", "region")]
    miss = {c: int(df[c].isna().sum()) for c in cols if df[c].isna().any()}
    ct = df[df.fips.str.startswith("09")]
    return {"n_counties": int(len(df)), "missing_by_variable": miss,
            "connecticut": {"n_rows": int(len(ct)), "geography": "planning regions (Census PEP / ACS 2020-2024 / QCEW 2025)",
                            "change_measures_available": int(ct["income_change_pct"].notna().sum()) if "income_change_pct" in ct else 0}}


def significance_summary(df):
    out = {}
    for c in [c for c in df.columns if c.endswith("_change_real_sig")]:
        v = df[c].dropna()
        out[c] = {"n_testable": int(len(v)), "n_significant": int(v.sum()), "share_significant": float(v.mean()) if len(v) else None,
                  "method": "|difference| > sqrt(MOE_new^2 + MOE_base^2), 90% margins; base converted to latest-period dollars"}
    return out


def reconcile(df):
    """Summarise how well the four Census components add up to total population change."""
    gap = df["components_gap"].dropna()
    return {"definition": "(latest estimate - April 2020 base) - (natural change + net international + net domestic + residual)",
            "n_checked": int(len(gap)), "n_exact": int((gap == 0).sum()), "n_within_1": int((gap.abs() <= 1).sum()),
            "max_abs_gap": float(gap.abs().max()) if len(gap) else None, "sum_gap": float(gap.sum())}


def scenario(rows, y_latest, horizon=SCENARIO_HORIZON):
    """Mechanical extrapolation. NOT a forecast.

    For each region: g = pop_latest / pop_base (growth from April 1, 2020 to July 1, y_latest).
    elapsed = (y_latest - 2020) + 0.25 years. The observed growth is converted to a constant annual
    compound rate (g ** (1/elapsed) - 1) and applied for (horizon - y_latest) more years, i.e. to July 1, horizon:
        pop_horizon = pop_latest * g ** ((horizon - y_latest) / elapsed)
    """
    elapsed = (y_latest - 2020) + BASE_TO_JULY_YEARS
    ahead = horizon - y_latest
    exponent = ahead / elapsed
    out = []
    for r in rows:
        if r["pop_base"] > 0:
            g = r["pop_latest"] / r["pop_base"]
            out.append({"region": r["region"], "pop_2035": r["pop_latest"] * g ** exponent,
                        "annual_growth_pct": (g ** (1 / elapsed) - 1) * 100})
    return {"note": "Mechanical extrapolation of each region's compound annual growth over the observed window. "
                    "NOT a forecast: it ignores changes in births, deaths, migration and the economy.",
            "horizon_year": horizon, "base_date": "April 1, 2020", "latest_date": f"July 1, {y_latest}",
            "target_date": f"July 1, {horizon}", "elapsed_years": elapsed, "years_ahead": ahead, "exponent": exponent,
            "rows": out}


def summarize(df, meta):
    S = {"n_counties": int(len(df)), "windows": meta["windows"]}
    S["national"] = {"pop_base": float(df.pop_base.sum()), "pop_latest": float(df.pop_latest.sum()),
                     "dom_mig_counties_positive": int((df.dom_mig > 0).sum()),
                     "intl_mig_total": float(df.intl_mig.sum()), "natural_total": float(df.natural.sum()),
                     "residual_total": float(df.residual.sum())}
    gain = df.loc[df.pop_change_abs > 0, "pop_change_abs"].sort_values(ascending=False)
    S["national"]["counties_gaining"] = int(len(gain))
    S["national"]["top50_share_of_gross_gain"] = float(gain.head(50).sum() / gain.sum()) if len(gain) else None
    both = df.dropna(subset=["employment", "employment_base"]) if "employment_base" in df else None
    if both is not None and len(both):
        S["national"].update(emp_base=float(both.employment_base.sum()), emp_latest=float(both.employment.sum()),
                             estabs_base=float(both.estabs_base.sum()), estabs_latest=float(both.estabs.sum()), n_emp=int(len(both)))
    rows = []
    for name, g in df.groupby("region"):
        r = {"region": name, "n": int(len(g)), "pop_base": float(g.pop_base.sum()), "pop_latest": float(g.pop_latest.sum()),
             "dom_mig": float(g.dom_mig.sum()), "intl_mig": float(g.intl_mig.sum()), "natural": float(g.natural.sum()),
             "residual": float(g.residual.sum())}
        if "employment_base" in g:
            gg = g.dropna(subset=["employment", "employment_base"])
            r.update(emp_base=float(gg.employment_base.sum()), emp_latest=float(gg.employment.sum()))
        if "med_income" in g:
            r["median_of_county_median_income"] = float(g.med_income.median())
            r["median_price_to_income"] = float(g.price_to_income.median())
        rows.append(r)
    S["regions"] = rows
    yrs = meta["windows"]["pop_years"]
    S["scenario"] = scenario(rows, yrs[1])
    S["reconciliation"] = reconcile(df)
    S["rankings"] = {
        "pop_gain_abs": rank(df, "pop_change_abs"), "pop_loss_abs": rank(df, "pop_change_abs", asc=True),
        "pop_gain_pct": rank(df, "pop_change_pct", min_pop=10000), "pop_loss_pct": rank(df, "pop_change_pct", asc=True, min_pop=10000)}
    for c in ("emp_change_abs", "estab_change_abs"):
        if c in df:
            S["rankings"][c + "_top"] = rank(df, c)
            S["rankings"][c + "_bottom"] = rank(df, c, asc=True)
    keys = [k for k in ["pop_change_pct", "dom_mig_rate", "emp_change_pct", "estab_change_pct", "income_change_pct",
                        "home_value_change_pct", "price_to_income", "med_income"] if k in df]
    c = df[keys].corr(method="spearman")
    S["correlations"] = {"method": "Spearman rank, pairwise complete observations", "keys": keys,
                         "matrix": [[None if pd.isna(v) else round(float(v), 3) for v in row] for row in c.values]}
    S["weighted"] = weighted_summary(df, ["pop_change_pct", "dom_mig_rate", "emp_change_pct", "income_change_pct", "income_change_real_pct",
                                          "home_value_change_real_pct", "rent_change_real_pct", "price_to_income", "rent_burden",
                                          "wage_change_real_pct", "wage_change_pct"])
    S["significance"] = significance_summary(df)
    inf = meta.get("inflation") or {}
    S["inflation"] = {k: inf[k] for k in ("index", "primary_index_status", "real_columns", "validated", "validation", "factors", "caveat_2025", "site_default") if k in inf}
    S["regional_weighted"] = {name: weighted_summary(g, REGIONAL_COLS) for name, g in df.groupby("region")}
    S["missing"] = missing_record(df)
    if "typology" in df:
        t = df.dropna(subset=["typology"]).groupby("typology").agg(n=("fips", "size"), pop=("pop_latest", "sum"))
        S["typology"] = {"thresholds": meta["typology_thresholds"],
                         "groups": [{"group": k, "n": int(v.n), "pop_share": float(v["pop"] / t["pop"].sum())} for k, v in t.iterrows()]}
    return S


def clean(df):
    d = df.round(3).astype(object).where(df.notna(), None)
    return json.loads(json.dumps(d.to_dict("records"), allow_nan=False, default=lambda o: o.item() if hasattr(o, "item") else str(o)))


# ---------- retrieval ----------
def attempt(sources, key, label, fn, url):
    try:
        res = fn()
        sources[key].update(status="ok", url=url, label=label)
        return res
    except Exception as e:  # recorded, never papered over
        sources[key].update(status="failed", url=url, label=label, error=str(e)[:300])
        return None


def main():
    now = dt.datetime.now(dt.timezone.utc)
    src = {k: {} for k in ("popest", "acs_new", "acs_base", "qcew_new", "qcew_base")}
    pop = None
    for vint, url in POPEST_URLS:
        pop = attempt(src, "popest", f"Census Population Estimates Program, Vintage {vint}, county totals and components",
                      lambda u=url: parse_popest(pd.read_csv(io.BytesIO(get(u).content), encoding="latin-1", dtype=str)), url)
        if pop is not None:
            break
    if pop is None:
        print(json.dumps(src, indent=1)); sys.exit("Census PEP unavailable: nothing to publish")
    y1 = pop.attrs["last_year"]

    key = os.environ.get("CENSUS_API_KEY", "").strip()
    def acs(year):
        p = {"get": "NAME," + ",".join([*ACS_VARS, *ACS_MOE_VARS]), "for": "county:*"}
        if key: p["key"] = key
        r = get(f"https://api.census.gov/data/{year}/acs/acs5", params=p)
        return parse_acs(acs_json(r, key_present=bool(key)))
    acs_new, acs_year = None, None
    for y in (2024, 2023, 2022):
        acs_new = attempt(src, "acs_new", f"ACS 5-year estimates {y - 4}-{y} (B01003, B19013, B25077, B25064, B25071, B25001)",
                          lambda y=y: acs(y), f"https://api.census.gov/data/{y}/acs/acs5")
        if acs_new is not None:
            acs_year = y; break
    acs_old = attempt(src, "acs_base", f"ACS 5-year estimates {acs_year - 9}-{acs_year - 5}", lambda: acs(acs_year - 5),
                      f"https://api.census.gov/data/{acs_year - 5}/acs/acs5") if acs_year else None

    def qcew(year):
        return parse_qcew(pd.read_csv(io.BytesIO(get(f"https://data.bls.gov/cew/data/api/{year}/a/industry/10.csv").content), dtype={"area_fips": str}))
    q_new, q_year = None, None
    for y in (2025, 2024, 2023):
        q_new = attempt(src, "qcew_new", f"BLS QCEW annual averages {y}, all industries, total covered",
                        lambda y=y: qcew(y), f"https://data.bls.gov/cew/data/api/{y}/a/industry/10.csv")
        if q_new is not None:
            q_year = y; break
    q_old = attempt(src, "qcew_base", "BLS QCEW annual averages 2019, all industries, total covered", lambda: qcew(2019),
                    "https://data.bls.gov/cew/data/api/2019/a/industry/10.csv")

    # --- inflation: retrieved at run time, never typed in; missing index years -> real columns omitted ---
    infl_meta = {"index": "CPI-U (BLS series " + CPI_SERIES + ", annual average)", "primary_index_status":
                 "R-CPI-U-RS is the preferred index but its 2024 annual value could not be verified from an official source; "
                 "CPI-U is the documented fallback.", "real_columns": False}
    factors = {}
    try:
        yrs = [2019, 2024] if not acs_year else [acs_year - 5, acs_year, 2019, q_year or 2025]
        cpi = fetch_cpi_u(min(yrs), max(yrs))
        infl_meta["cpi_annual_avg"] = {str(k): v for k, v in sorted(cpi.items())}
        factors = inflation_factors(cpi, acs_year, [2019, q_year] if q_year else None)
        infl_meta["factors"] = factors
        if "acs" not in factors: infl_meta["note_acs"] = "CPI-U annual average missing for an ACS year; real ACS columns omitted"
        if q_year == 2025 and "qcew" in factors:
            infl_meta["caveat_2025"] = ("The 2025 CPI-U annual average is reported by BLS although October 2025 was not collected "
                                        "(lapse in appropriations); treat real wage change to 2025 with that caveat.")
        if "qcew" not in factors: infl_meta["note_qcew"] = "CPI-U annual average missing for the QCEW comparison year; real wage columns omitted"
    except Exception as e:
        infl_meta["error"] = str(e)[:300]
    df = derive(pop, acs_new, acs_old, q_new, q_old, factors)
    if "acs" in factors:
        try:
            def us_med(year):
                p = {"get": "B19013_001E", "for": "us:1"}
                if key: p["key"] = key
                return float(acs_json(get(f"https://api.census.gov/data/{year}/acs/acs5", params=p), bool(key))[1][0])
            infl_meta["validation"] = national_validation(us_med(acs_year), us_med(acs_year - 5), factors["acs"])
        except Exception as e:
            infl_meta["validation"] = {"passed": False, "error": str(e)[:300]}
    v = infl_meta.get("validation", {})
    infl_meta["real_columns"] = "acs" in factors
    infl_meta["validated"] = bool(v.get("passed"))
    infl_meta["site_default"] = "nominal"   # real values never the default until validated AND reviewed by the owner
    df, med = typology(df)
    meta = {"retrieved_utc": now.strftime("%Y-%m-%d"), "sources": src, "typology_thresholds": med,
            "inflation": infl_meta, "windows": {"pop_years": [2020, y1], "acs": [acs_year - 5, acs_year] if acs_year else None,
                        "qcew": [2019, q_year] if q_year else None}}
    OUT.mkdir(parents=True, exist_ok=True); PROC.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROC / "counties.csv", index=False)
    (OUT / "counties.json").write_text(json.dumps(clean(df), separators=(",", ":")))
    (OUT / "summary.json").write_text(json.dumps(summarize(df, meta), indent=1, allow_nan=False, default=lambda o: o.item()))
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    print(f"wrote {len(df)} counties; sources: " + ", ".join(f"{k}={v.get('status')}" for k, v in src.items()))


if __name__ == "__main__":
    main()
