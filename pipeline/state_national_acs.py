"""State and U.S. ACS 5-year medians (pipeline only; NOT wired into the website until the author reviews it).

Why: county median income / home value / rent can only be compared with a valid state or national figure if that figure is
the Census Bureau's own published median for the whole state or country. A median of county medians (or a population-
weighted one) is NOT the state median, so it is never computed here or anywhere in the project.

Same four ACS 5-year windows, same variables and same negative-sentinel cleaning as pipeline/historical.py
(B19013 median household income, B25077 median home value, B25064 median gross rent; estimates and 90% margins of error).
Output: data/context/acs5_state_us.csv plus audit/STATE_US_ACS_AUDIT.json. Nothing is imputed; a missing value stays missing."""
import json, os, sys, time
from pathlib import Path
import pandas as pd, requests

ROOT = Path(__file__).resolve().parents[1]
OUT, AUD = ROOT / "data" / "context", ROOT / "audit"
ACS_VARS = {"B19013_001E": "med_income", "B19013_001M": "med_income_moe", "B25077_001E": "med_home_value", "B25077_001M": "med_home_value_moe",
            "B25064_001E": "med_rent", "B25064_001M": "med_rent_moe"}
YEARS = (2009, 2014, 2019, 2024)
UA = {"User-Agent": "american-economic-geography state/national context (+https://github.com/ibnulislam-data/american-economic-geography)"}

def clean_negatives(s):
    """Census uses large negative codes (e.g. -666666666) for 'not available'; those become missing, never zero."""
    s = pd.to_numeric(s, errors="coerce"); return s.where(s >= 0)

def tidy(j, y, level):
    d = pd.DataFrame(j[1:], columns=j[0])
    d["geo_level"] = level
    d["geo_id"] = d["state"] if level == "state" else "US"
    for v, n in ACS_VARS.items(): d[n] = clean_negatives(d[v])
    d["window"] = f"{y-4}-{y}"; d["acs_end_year"] = y; d["source"] = "acs5"
    return d[["geo_level", "geo_id", "NAME", "window", "acs_end_year", "source", *ACS_VARS.values()]].rename(columns={"NAME": "name"})

def fetch(y, geo, key):
    u = f"https://api.census.gov/data/{y}/acs/acs5?get=NAME,{','.join(ACS_VARS)}&for={geo}&key={key}"
    for i in range(4):
        try:
            r = requests.get(u, headers=UA, timeout=120)
            if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}: {r.text[:120]!r}")
            return r.json()
        except Exception:
            if i == 3: raise
            time.sleep(5 * (i + 1))

def main():
    key = os.environ.get("CENSUS_API_KEY", "").strip(); frames, rec = [], {"windows": {}, "problems": []}
    for y in YEARS:
        for geo, level in (("us:*", "us"), ("state:*", "state")):
            try:
                t = tidy(fetch(y, geo, key), y, level); frames.append(t)
                rec["windows"][f"{y-4}-{y}_{level}"] = {"rows": len(t), "missing_income": int(t.med_income.isna().sum())}
            except Exception as e:
                rec["problems"].append(f"{y} {level}: {(repr(e)[:200].replace(key, '***') if key else repr(e)[:200])}")
    if frames:
        df = pd.concat(frames); OUT.mkdir(parents=True, exist_ok=True); df.to_csv(OUT / "acs5_state_us.csv", index=False)
        rec["rows"] = len(df); rec["us_income"] = {w: float(df[(df.geo_level == "us") & (df.window == w)].med_income.iloc[0]) for w in sorted(df.window.unique())
                                                    if len(df[(df.geo_level == "us") & (df.window == w)])}
        rec["state_rows_per_window"] = df[df.geo_level == "state"].groupby("window").size().to_dict()
    AUD.mkdir(exist_ok=True); (AUD / "STATE_US_ACS_AUDIT.json").write_text(json.dumps(rec, indent=2))
    print(json.dumps(rec, indent=2)); return 1 if rec["problems"] or not frames else 0

if __name__ == "__main__":
    sys.exit(main())
