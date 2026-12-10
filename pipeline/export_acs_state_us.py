"""Export the published state and U.S. ACS 5-year medians (data/context/acs5_state_us.csv) to docs/data/acs_state_us.json.
Values are the Census Bureau's own published estimates and margins of error, copied unchanged. Nothing here is computed from counties:
no averaging, weighting or imputation; a missing value stays null. Verified against the API by pipeline/verify_acs.py (audit/ACS_VERIFICATION.json)."""
import json
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
COLS = ("med_income", "med_income_moe", "med_home_value", "med_home_value_moe", "med_rent", "med_rent_moe")

def build(csv=ROOT / "data" / "context" / "acs5_state_us.csv"):
    df = pd.read_csv(csv, dtype={"geo_id": str}); wins = sorted(df.window.unique()); ends = [int(df[df.window == w].acs_end_year.iloc[0]) for w in wins]
    def rec(g):
        out = {"name": str(g.name.iloc[0])}
        for c in COLS: out[c] = [None if pd.isna(x) else int(x) for x in (g.set_index("window").loc[wins, c])]
        return out
    return {"windows": wins, "end_years": ends, "source": "U.S. Census Bureau, American Community Survey 5-year estimates (tables B19013, B25077, B25064), api.census.gov",
            "dollars": {"med_income": "inflation-adjusted dollars of the window's final year (as labelled by the Census Bureau)", "med_home_value": "dollars (as labelled by the Census Bureau)", "med_rent": "dollars per month (as labelled by the Census Bureau)"},
            "moe_level": "90% margins of error as published", "us": rec(df[df.geo_level == "us"]),
            "states": {gid: rec(g) for gid, g in df[df.geo_level == "state"].groupby("geo_id")}}

if __name__ == "__main__":
    d = build(); (ROOT / "docs" / "data" / "acs_state_us.json").write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False))
    print(len(d["states"]), "states +", "U.S.;", d["windows"])
