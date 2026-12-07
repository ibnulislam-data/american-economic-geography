"""Exports validated historical tables (data/historical/) to compact JSON for the History view.
Writes docs/data/history_summary.json (small, loaded on several pages) and docs/data/history.json (county arrays, loaded on demand).

Contract (enforced by tests/test_history_export.py):
  * employment/wages: headline = NAICS 2001-2025 stable-FIPS panel; SIC 1990-2000 context is a separate block; no field spans 2000/2001;
  * population: three separate segments, each with exactly one vintage label; no field combines segments;
  * income/housing: ACS 5-year windows only; the 2000 long-form values live in their own block with no change fields;
  * Connecticut (county or planning-region) is never in an employment panel, and never in a cross-segment field;
  * nothing is interpolated; missing values are written as null."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / "data" / "historical"; AUD = ROOT / "audit"; OUT = ROOT / "docs" / "data"
REGION_BY_STATE = None

def nul(x):
    """JSON-safe scalar: NaN/inf -> None, numpy ints/floats -> Python."""
    if x is None: return None
    try:
        if isinstance(x, (float, np.floating)) and not np.isfinite(x): return None
    except TypeError: pass
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.floating,)): return float(x)
    return x

def matrix(df, fips_col, year_col, val_col, years, round_to=None):
    """{fips: [value per year in `years`, None where missing]}. Never fills."""
    p = df.pivot_table(index=fips_col, columns=year_col, values=val_col, aggfunc="first").reindex(columns=years)
    out = {}
    for f, row in p.iterrows():
        out[f] = [None if pd.isna(v) else (round(float(v), round_to) if round_to is not None else (int(v) if float(v).is_integer() else float(v))) for v in row.values]
    return out

def sum_columns(mat, keep=None):
    """Column sums over fips in `keep`, ignoring None; returns (sums, n_missing_cells)."""
    keys = [k for k in mat if keep is None or k in keep]
    n = len(next(iter(mat.values()))) if mat else 0
    sums, miss = [0.0] * n, 0
    for k in keys:
        for i, v in enumerate(mat[k]):
            if v is None: miss += 1
            else: sums[i] += v
    return sums, miss

def region_lookup(counties):
    m = {}
    for r in counties: m[r["fips"][:2]] = r["region"]
    return m

def cpi_values():
    v = json.load(open(AUD / "historical_audit.json"))["probes"]["cpi_u_annual_1990_2025_chunked"]["values"]
    return {int(k): float(x) for k, x in v.items()}

def pct(a, b): return None if a in (None, 0) or b is None else (b / a - 1) * 100

def build():
    counties = json.load(open(OUT / "counties.json")); cur_summary = json.load(open(OUT / "summary.json"))
    reg = region_lookup(counties); cpi = cpi_values()
    cov = json.load(open(HIST / "SOURCES_COVERAGE.json")); events = json.load(open(ROOT / "data" / "historical_audit" / "geography_events.json"))
    comp = pd.read_csv(ROOT / "data" / "historical_audit" / "county_year_comparability.csv", dtype={"fips": str})
    brk = json.load(open(AUD / "qcew_break.json"))
    detail, summ = {}, {"built_from": "data/historical (see SOURCES_COVERAGE.json)", "cpi_u_annual_avg": cpi}

    # ---- employment and wages: headline (NAICS) and context (SIC), separate blocks
    for name, fn, y0, y1, cls, role in (("headline", "qcew_headline_2001_2025.csv", 2001, 2025, "NAICS", "headline"), ("sic_context", "qcew_context_1990_2000_sic.csv", 1990, 2000, "SIC", "supplementary context")):
        q = pd.read_csv(HIST / fn, dtype={"fips": str}); yrs = list(range(y0, y1 + 1))
        assert set(q.classification) == {cls} and q.year.min() == y0 and q.year.max() == y1
        emp = matrix(q, "fips", "year", "employment", yrs); wag = matrix(q, "fips", "year", "total_wages", yrs)
        detail[f"emp_{name}"] = {"years": yrs, "classification": cls, "role": role, "values": emp}
        detail[f"wages_{name}"] = {"years": yrs, "classification": cls, "role": role, "unit": "nominal dollars, total annual wages", "values": wag}
        es, em = sum_columns(emp); ws, wm = sum_columns(wag)
        byreg = {}
        for rg in sorted(set(reg.values())):
            keep = {f for f in emp if reg.get(f[:2]) == rg}
            byreg[rg] = {"employment": sum_columns(emp, keep)[0], "wages": sum_columns(wag, keep)[0], "n_counties": len(keep)}
        summ[f"employment_{name}"] = {"years": yrs, "classification": cls, "role": role, "n_counties": len(emp), "employment": es, "wages_nominal": ws, "missing_cells": em + wm, "by_region": byreg,
            "source": "BLS QCEW annual averages, all industries, own_code 0 (county rows; unallocated 999 rows excluded)", "geography": "stable-FIPS counties only (no documented boundary change, observed every year); Connecticut and boundary-changed counties excluded"}
    # ---- population: three separate segments, never chained
    segs = []
    def seg_from(fn, sid, label, vintage, period, points, comp_file=None, comp_note=""):
        t = pd.read_csv(HIST / fn, dtype={"fips": str}); assert t.vintage.nunique() == 1
        series, labels = {}, []
        for kind, y, col in points:
            sel = t[(t.measure == ("population_july1" if kind == "july" else "april1_base_or_census")) & (t.year == y)]
            if kind != "july" and col is not None: sel = sel[sel.source_column == col] if "source_column" in sel else sel
            for f, v in zip(sel.fips, sel.value): series.setdefault(f, {})[(kind, y)] = nul(v)
            labels.append({"kind": kind, "year": y, "label": ("April 1, " if kind != "july" else "July 1, ") + str(y) + (" (Census)" if kind == "census" else " (estimates base)" if kind == "base" else "")})
        arr = {f: [d.get((k, y)) for k, y, _ in points] for f, d in series.items()}
        tot = [sum(v[i] for v in arr.values() if v[i] is not None) for i in range(len(points))]
        s = {"id": sid, "label": label, "vintage": t.vintage.iloc[0], "period": period, "source_file": t.source_file.iloc[0] if "source_file" in t else fn, "points": labels,
             "n_counties": len(arr), "national_total": tot, "missing_cells": sum(1 for v in arr.values() for x in v if x is None),
             "change_within_segment_pct": pct(tot[0], tot[-1]), "start": labels[0]["label"], "end": labels[-1]["label"]}
        if comp_file:
            c = pd.read_csv(HIST / comp_file, dtype={"fips": str}); assert c.vintage.nunique() == 1
            last = max(y for y, m in zip(c.year, c.measure) if m == "population_july1"); k0, y0 = points[0][0], points[0][1]
            names = ["births", "deaths", "naturalinc", "naturalchg", "internationalmig", "domesticmig", "netmig", "residual"]
            cum = {}
            for m in names:
                lo = (y0 + 1) if k0 == "july" else y0           # July-to-July start: flows begin the next year; April-base start: first column is the partial April-June period
                x = c[(c.measure == m) & (c.year <= last) & (c.year >= lo)]
                if len(x): cum[m] = nul(x.value.sum(skipna=True))
            nat = cum.get("naturalinc", cum.get("naturalchg"))
            pop_last = c[(c.measure == "population_july1") & (c.year == last)].value.sum()
            pop_base = c[(c.measure == "population_july1") & (c.year == y0)].value.sum() if k0 == "july" else c[(c.measure == "april1_base_or_census") & (c.year == y0) & (c.source_column.str.startswith("ESTIMATESBASE"))].value.sum()
            s["components"] = {"file": comp_file, "vintage": c.vintage.iloc[0], "through_july_1": int(last), "natural": nat, "international": cum.get("internationalmig"), "domestic": cum.get("domesticmig"),
                "residual": cum.get("residual"), "start_total": nul(pop_base), "start_label": "July 1, %d estimate (same file)" % y0 if k0 == "july" else "April 1, %d estimates base (same file)" % y0, "population_end": nul(pop_last), "note": comp_note,
                "identity_gap": nul(pop_last - pop_base - (nat + cum["internationalmig"] + cum["domesticmig"] + cum["residual"]))}
        segs.append(s); detail.setdefault("pop_segments", {})[sid] = {"points": labels, "values": arr}
    seg_from("pop_2000_2010_intercensal.csv", "inter2000", "2000–2010 intercensal estimates", "2000-2010 intercensal estimates", "July 1, 2000 to July 1, 2010", [("july", y, None) for y in range(2000, 2011)],
             "pop_components_2000_2010_evaluation.csv.gz", "Components come from the 2010 evaluation-estimates file, a different vintage from the intercensal totals; levels differ, so components describe composition only and will not sum to the intercensal change.")
    seg_from("pop_2010_2020_intercensal.csv", "inter2010", "2010–2020 intercensal estimates", "2010-2020 intercensal estimates", "April 1, 2010 to April 1, 2020", [("base", 2010, None)] + [("july", y, None) for y in range(2010, 2020)] + [("census", 2020, None)],
             "pop_2010_2020_vintage2020.csv.gz", "Components come from the Vintage 2020 postcensal file, a different vintage from the intercensal totals; composition only.")
    seg_from("pop_2020_2025_vintage2025.csv", "v2025", "2020–2025 Vintage 2025 estimates", "Vintage 2025 postcensal estimates", "April 1, 2020 estimates base to July 1, 2025", [("base", 2020, "ESTIMATESBASE2020")] + [("july", y, None) for y in range(2020, 2026)],
             "pop_2020_2025_vintage2025.csv", "Same vintage as the totals (identity holds).")
    summ["population_segments"] = segs
    summ["population_segment_rule"] = "Segments come from different Census estimate vintages and are never chained. The Vintage 2025 April 2020 base differs from the 2020 Census count (see audit/HISTORICAL_BUILD_REPORT.md)."
    # ---- ACS windows (primary income/housing basis) and 2000 long-form (separate context)
    a = pd.read_csv(HIST / "acs5_windows.csv", dtype={"fips": str}); a = a[~a.fips.str.startswith("72")]; assert set(a.source) == {"acs5"}
    wins = sorted(a.window.unique()); ends = [int(a[a.window == w].acs_end_year.iloc[0]) for w in wins]
    acs = {}
    for col in ("med_income", "med_income_moe", "med_home_value", "med_home_value_moe", "med_rent", "med_rent_moe"):
        for f, v in matrix(a, "fips", "window", col, wins).items(): acs.setdefault(f, {})[col] = v
    detail["acs"] = {"windows": wins, "end_years": ends, "source": "acs5", "unit": "nominal dollars of each window's final year; 90% margins of error", "values": acs}
    summ["acs_windows"] = {"windows": wins, "end_years": ends, "n_counties": len(acs), "missing": {c: int(a[c].isna().sum()) for c in ("med_income", "med_home_value", "med_rent")},
        "median_county": {c: [nul(a[a.window == w][c].median()) for w in wins] for c in ("med_income", "med_home_value", "med_rent")}}
    s3 = pd.read_csv(HIST / "census2000_sf3_context.csv", dtype={"fips": str}); s3 = s3[~s3.fips.str.startswith("72")]; assert set(s3.source) == {"census2000_sf3_long_form"}
    detail["census2000_context"] = {"role": "separate historical context; NOT comparable to ACS; no change fields exist", "fields": ["med_hh_income_1999", "med_home_value_2000", "med_gross_rent_2000"],
        "values": {r.fips: [nul(r.med_hh_income_1999), nul(r.med_home_value_2000), nul(r.med_gross_rent_2000)] for r in s3.itertuples()}}
    summ["census2000_context"] = {"n_counties": int(len(s3)), "median_county": {c: nul(s3[c].median()) for c in ("med_hh_income_1999", "med_home_value_2000", "med_gross_rent_2000")}}
    # ---- geography, coverage, break, recent
    st = comp.groupby("fips").geography_status.first(); detail["status"] = {f: s for f, s in st.items() if s != "stable_fips_no_documented_change"}
    cnt = comp[comp.year == 2025].geography_status.value_counts().to_dict() if False else comp.groupby("geography_status").fips.nunique().to_dict()
    summ["geography"] = {"events": events, "status_counts_fips": cnt, "stable_panel_2001_2025": summ["employment_headline"]["n_counties"], "connecticut": "Connecticut's eight counties (QCEW through 2023) and nine planning regions (2024 on) are not comparable; excluded from all employment panels and from cross-segment fields."}
    nb = brk["national_employment"]
    summ["qcew_break"] = {"break_year_gap_pp": nb["break_year_gap_pp"], "other_years_sd_pp": nb["other_years_sd_pp"], "z": nb["z"], "rank_abs_among_years": nb["rank_abs_among_years"], "n_years": nb["n_years"],
        "median_county_employment_growth": {"2000": brk["county_median_growth_by_year_employment"]["2000"]["median"], "2001": brk["county_median_growth_by_year_employment"]["2001"]["median"]},
        "share_counties_declining": {"2000": brk["share_counties_declining"]["2000"], "2001": brk["share_counties_declining"]["2001"]}, "caveats": brk["caveats"]}
    eh = summ["employment_headline"]; i19 = eh["years"].index(2019)
    summ["recent_2019_2025"] = {"employment_pct": pct(eh["employment"][i19], eh["employment"][-1]), "wages_nominal_pct": pct(eh["wages_nominal"][i19], eh["wages_nominal"][-1]),
        "cpi_factor_2019_to_2025": cpi[2025] / cpi[2019], "wages_real_pct": ((1 + pct(eh["wages_nominal"][i19], eh["wages_nominal"][-1]) / 100) / (cpi[2025] / cpi[2019]) - 1) * 100,
        "population_pct_apr2020_to_jul2025": segs[2]["change_within_segment_pct"], "caveat_2025_cpi": (cur_summary.get("inflation") or {}).get("caveat_2025")}
    summ["tables"] = {k: {kk: vv for kk, vv in v.items()} for k, v in cov["tables"].items()}
    summ["periods"] = {"headline": [2000, 2025], "recent": [2019, 2025], "supplementary": [1990, 2000], "employment_headline": [2001, 2025]}
    return summ, detail

def main():
    summ, detail = build()
    (OUT / "history_summary.json").write_text(json.dumps(summ, separators=(",", ":"), default=nul))
    (OUT / "history.json").write_text(json.dumps(detail, separators=(",", ":"), default=nul))
    print({k: (OUT / k).stat().st_size for k in ("history_summary.json", "history.json")})

if __name__ == "__main__":
    main()
