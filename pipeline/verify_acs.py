"""Independent verification of the ACS values used for county / state / U.S. comparisons (runs on GitHub Actions; needs api.census.gov).

Checks, per ACS 5-year vintage (2009, 2014, 2019, 2024):
  1. variable metadata (label, concept) from the official variables.json: same three variables, and which dollar year the Census Bureau
     states for each (printed verbatim in the audit so the site wording can be checked against it);
  2. a SECOND, differently shaped request (one variable at a time, estimate and margin of error separately, US / state / county) is compared
     value-by-value with (a) data/context/acs5_state_us.csv and (b) the county values in docs/data/history.json;
  3. all three geographic levels use the same windows and the same variable IDs.
Writes audit/ACS_VERIFICATION.json; exit 1 on any mismatch."""
import json, os, sys, time
from pathlib import Path
import pandas as pd, requests

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2009, 2014, 2019, 2024)
VARS = {"med_income": "B19013_001", "med_home_value": "B25077_001", "med_rent": "B25064_001"}
UA = {"User-Agent": "american-economic-geography verification (+https://github.com/ibnulislam-data/american-economic-geography)"}
KEY = os.environ.get("CENSUS_API_KEY", "").strip()

def get(u):
    u = u + (f"&key={KEY}" if KEY and "?" in u else "")
    for i in range(4):
        try:
            r = requests.get(u, headers=UA, timeout=120)
            if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}: {r.text[:100]!r}")
            return r.json()
        except Exception:
            if i == 3: raise
            time.sleep(5 * (i + 1))

def num(x):
    try: v = float(x)
    except (TypeError, ValueError): return None
    return v if v >= 0 else None

def one(y, var, geo):
    j = get(f"https://api.census.gov/data/{y}/acs/acs5?get=NAME,{var}E,{var}M&for={geo}")
    return {(r[-1] if geo.startswith("us") else (r[-1] if geo.startswith("state") else r[-2] + r[-1])): (num(r[1]), num(r[2])) for r in j[1:]}

def main():
    rec = {"vintages": {}, "mismatches": [], "problems": []}
    st = pd.read_csv(ROOT / "data" / "context" / "acs5_state_us.csv", dtype={"geo_id": str})
    hist = json.load(open(ROOT / "docs" / "data" / "history.json"))["acs"]
    if hist["end_years"] != list(YEARS): rec["problems"].append(f"county windows differ: {hist['end_years']}")
    for yi, y in enumerate(YEARS):
        w = f"{y-4}-{y}"; v = {"window": w, "variables": {}, "state_compared": 0, "county_compared": 0, "county_only_in_api": 0, "county_only_in_site": 0}
        try:
            meta = get(f"https://api.census.gov/data/{y}/acs/acs5/variables.json")["variables"]
            for col, var in VARS.items():
                e, m = meta.get(var + "E", {}), meta.get(var + "M", {})
                v["variables"][col] = {"id": var, "estimate_label": e.get("label"), "concept": e.get("concept"), "moe_label": m.get("label")}
        except Exception as ex: rec["problems"].append(f"{y} variables.json: {repr(ex)[:150]}")
        try:
            for col, var in VARS.items():
                us, states, counties = one(y, var, "us:1"), one(y, var, "state:*"), one(y, var, "county:*")
                s = st[st.window == w]
                for gid, (e, m) in {**{"US": us.get("1", (None, None))}, **states}.items():
                    row = s[s.geo_id == (gid if gid == "US" else gid)]
                    if len(row) != 1: rec["mismatches"].append(f"{w} {col} {gid}: not exactly one row in the state/US table"); continue
                    ce, cm = row[col].iloc[0], row[col + "_moe"].iloc[0]
                    ce = None if pd.isna(ce) else float(ce); cm = None if pd.isna(cm) else float(cm)
                    v["state_compared"] += 1
                    if (ce, cm) != (e, m): rec["mismatches"].append(f"{w} {col} {gid}: site {ce, cm} vs API {e, m}")
                site = hist["values"]
                for fips, (e, m) in counties.items():
                    if fips not in site: v["county_only_in_api"] += 1; continue
                    rec_ = site[fips]; se = (rec_.get(col) or [None] * 4)[yi]; sm = (rec_.get(col + "_moe") or [None] * 4)[yi]
                    v["county_compared"] += 1
                    if (None if se is None else float(se), None if sm is None else float(sm)) != (e, m): rec["mismatches"].append(f"{w} {col} {fips}: site {se, sm} vs API {e, m}")
                v["county_only_in_site"] = len(set(site) - set(counties))
        except Exception as ex: rec["problems"].append(f"{y} compare: {repr(ex)[:200].replace(KEY, '***') if KEY else repr(ex)[:200]}")
        rec["vintages"][w] = v
    rec["n_mismatches"] = len(rec["mismatches"]); rec["mismatches"] = rec["mismatches"][:50]
    (ROOT / "audit").mkdir(exist_ok=True); (ROOT / "audit" / "ACS_VERIFICATION.json").write_text(json.dumps(rec, indent=2))
    print(json.dumps(rec, indent=2)[:6000]); return 1 if rec["n_mismatches"] or rec["problems"] else 0

if __name__ == "__main__": sys.exit(main())
