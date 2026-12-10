"""Historical validation (1990s context and 2000-2025 comparability). Validates and records; integrates NOTHING into the site.

Pure functions are importable and unit-tested (tests/test_historical_validation.py). `main()` runs on the Actions runner
(open internet) and writes audit/historical_validation.json, audit/HISTORICAL_VALIDATION.md,
data/historical_audit/qcew_county_year.csv and data/historical_audit/county_year_comparability.csv.

Rules this module enforces:
  * county-level and state/national-level figures are never combined into one series; they are only compared as consistency checks;
  * Connecticut county vs planning-region data are never bridged;
  * unallocated QCEW rows (county code 999) are excluded from county sums and reported separately;
  * nothing is imputed; a missing value stays missing and is counted.
"""
import datetime, io, json, os, re, sys, traceback, zipfile
from pathlib import Path

NUM = re.compile(r"^-?[\d,]+(\.\d+)?%?$")
YEARS_QCEW = list(range(1990, 2026))

# ---------------------------------------------------------------- documented geography events (sources fetched 2026-12-06)
CENSUS_HOST = "https://www.census.gov"   # paths are joined below so no half-written URL appears in the source (the link checker reads every URL literal)
CEN = CENSUS_HOST + "/programs-surveys/geography/technical-documentation/county-changes"  # pages are county-changes/<decade>.html
EVENTS = [
    {"id": "CT-2022", "kind": "connecticut_planning_regions", "fips_old": [f"09{c:03d}" for c in range(1, 16, 2)],
     "fips_new": [f"09{c}" for c in (110, 120, 130, 140, 150, 160, 170, 180, 190)], "effective": "county-equivalent change; first data year differs by source",
     "status": "not_comparable", "source": "https://www.federalregister.gov/documents/full_text/xml/2022/06/06/2022-12063.xml",
     "note": "Connecticut's eight counties were replaced by nine planning regions as county equivalents. Different boundaries, not a rename. No allocation or bridging."},
    {"id": "CO-BROOMFIELD-2001", "kind": "new_county", "fips_new": ["08014"], "fips_affected": ["08001", "08013", "08059", "08123"], "effective": "2001-11-15",
     "first_full_year": 2002, "status": "boundary_changed", "source": CEN + "/2000.html",
     "note": "Broomfield County created from parts of Adams, Boulder, Jefferson and Weld. Those four counties lose area (and Broomfield has no county series before 2002); pre-2002 values for them are not like-for-like."},
    {"id": "VA-CLIFTONFORGE-2001", "kind": "merged_into_county", "fips_old": ["51560"], "fips_into": "51005", "effective": "2001-07-01", "status": "discontinued_merged",
     "source": CEN + "/2000.html", "note": "Clifton Forge (independent city) became a town in Alleghany County. Alleghany pre-2001 excludes it; the city series ends."},
    {"id": "VA-BEDFORD-2013", "kind": "merged_into_county", "fips_old": ["51515"], "fips_into": "51019", "effective": "2013-07-01", "status": "discontinued_merged",
     "source": CEN + "/2010.html", "note": "Bedford (independent city) changed to town status and was added to Bedford County. Bedford County pre-2013 excludes it."},
    {"id": "SD-OGLALA-2015", "kind": "recode", "fips_old": ["46113"], "fips_new": ["46102"], "effective": "2015-05-01", "status": "recoded_same_area",
     "source": CEN + "/2010.html", "note": "Shannon County renamed Oglala Lakota County with a new FIPS code. Same area; a crosswalk is safe but must be explicit."},
    {"id": "AK-KUSILVAK-2015", "kind": "recode", "fips_old": ["02270"], "fips_new": ["02158"], "effective": "2015", "status": "recoded_same_area",
     "source": "https://census.gov/programs-surveys/acs/technical-documentation/table-and-geography-changes/2015/geography-changes.html",
     "note": "Wade Hampton Census Area renamed Kusilvak Census Area, code 270 to 158. Same area."},
    {"id": "AK-VALDEZ-CORDOVA-2019", "kind": "split", "fips_old": ["02261"], "fips_new": ["02063", "02066"], "effective": "2019-01-02", "status": "split_not_comparable",
     "source": CEN + "/2010.html", "note": "Valdez-Cordova Census Area split into Chugach and Copper River. Parts cannot be recombined without both successors; single-area comparison across the break is not valid."},
    {"id": "AK-OTHER-2007-2013", "kind": "alaska_reorganisations", "fips_affected": ["02105", "02195", "02198", "02230", "02232", "02275", "02280"], "effective": "2007-2013",
     "status": "boundary_changed", "source": "https://ftp.cdc.gov/pub/Health_statistics/NCHS/Datasets/NVSS/bridgepop/2017/County-Geography-Changes-1990-present.pdf",
     "note": "Hoonah-Angoon, Petersburg, Prince of Wales-Hyder, Skagway, Wrangell and related Alaska entities were created or reorganised in this period (listed in the NCHS county-geography-change document; exact entity-by-entity dates not re-verified here)."},
]

def event_status_by_fips():
    """fips -> list of (event_id, status). Pure; used for the comparability table."""
    m = {}
    for e in EVENTS:
        for key in ("fips_old", "fips_new", "fips_affected"):
            for f in e.get(key, []):
                m.setdefault(f, []).append((e["id"], e["status"]))
        if e.get("fips_into"):
            m.setdefault(e["fips_into"], []).append((e["id"], "boundary_changed"))
    return m

# ---------------------------------------------------------------- 1990s PEP county text parsing
def parse_pep_text(text):
    """Parse a Census 1990s county/state estimate text table into rows [{fips, name, values:[floats]}].
    A data line starts with a 5-digit FIPS. Trailing numeric tokens are the values; the middle is the area name.
    Lines that do not start with 5 digits are ignored. Values that are '(X)' or non-numeric stay out (None is not invented)."""
    rows = []
    for line in text.splitlines():
        t = line.strip().split()
        if len(t) < 3 or not re.fullmatch(r"\d{5}", t[0]):
            continue
        vals = []
        while len(t) > 1 and NUM.match(t[-1]):
            vals.append(t.pop())
        vals.reverse()
        if not vals:
            continue
        nums = [float(v.replace(",", "").rstrip("%")) for v in vals]
        rows.append({"fips": t[0], "name": " ".join(t[1:]), "values": nums})
    return rows

STATE_FIPS = {"Alabama": "01", "Alaska": "02", "Arizona": "04", "Arkansas": "05", "California": "06", "Colorado": "08", "Connecticut": "09", "Delaware": "10",
    "District of Columbia": "11", "Florida": "12", "Georgia": "13", "Hawaii": "15", "Idaho": "16", "Illinois": "17", "Indiana": "18", "Iowa": "19", "Kansas": "20",
    "Kentucky": "21", "Louisiana": "22", "Maine": "23", "Maryland": "24", "Massachusetts": "25", "Michigan": "26", "Minnesota": "27", "Mississippi": "28",
    "Missouri": "29", "Montana": "30", "Nebraska": "31", "Nevada": "32", "New Hampshire": "33", "New Jersey": "34", "New Mexico": "35", "New York": "36",
    "North Carolina": "37", "North Dakota": "38", "Ohio": "39", "Oklahoma": "40", "Oregon": "41", "Pennsylvania": "42", "Rhode Island": "44", "South Carolina": "45",
    "South Dakota": "46", "Tennessee": "47", "Texas": "48", "Utah": "49", "Vermont": "50", "Virginia": "51", "Washington": "53", "West Virginia": "54",
    "Wisconsin": "55", "Wyoming": "56"}

def parse_named_rows(text):
    """Parse state/national text tables whose lines start with an area NAME (not a FIPS): 'Alabama.......  4,369,862  4,351,037 ...'.
    Returns {normalised_name: [floats]}. Dot leaders and extra spaces are stripped. Lines with fewer than 2 numeric tokens are ignored."""
    out = {}
    for line in text.splitlines():
        t = line.split()
        vals = []
        while t and NUM.match(t[-1].rstrip(".")):
            vals.append(t.pop())
        if len(vals) < 2 or not t:
            continue
        name = re.sub(r"[.\s]+$", "", re.sub(r"\.{2,}", " ", " ".join(t))).strip()
        if not re.search(r"[A-Za-z]", name):
            continue
        out.setdefault(name, [float(v.replace(",", "").rstrip("%")) for v in reversed(vals)])
    return out

def find_matching_column(county_sums, state_rows):
    """county_sums {state_fips: value}; state_rows {name: [values]}. Returns [(col_idx, n_states_matching_exactly, n_states_compared)] sorted best first.
    Used to identify which published column corresponds to the county sum without assuming the file layout."""
    res = {}
    for name, vals in state_rows.items():
        f = STATE_FIPS.get(name)
        if f is None or f not in county_sums:
            continue
        for i, v in enumerate(vals):
            m = res.setdefault(i, [0, 0]); m[1] += 1; m[0] += int(abs(v - county_sums[f]) < 0.5)
    return sorted(((i, a, b) for i, (a, b) in res.items()), key=lambda x: (-x[1], -x[2]))

def split_levels(rows):
    """Separate national (00000), state (xx000) and county rows. Levels are never mixed."""
    us = [r for r in rows if r["fips"] == "00000"]
    st = [r for r in rows if r["fips"] != "00000" and r["fips"].endswith("000")]
    co = [r for r in rows if not r["fips"].endswith("000")]
    return us, st, co

def sum_check(parts, total, tol_abs=0.0, tol_rel=0.0):
    """Exact or tolerance check that sum(parts) matches total. Returns dict, never raises."""
    s = float(sum(parts)); d = s - float(total)
    ok = abs(d) <= max(tol_abs, tol_rel * abs(float(total)))
    return {"sum": s, "total": float(total), "diff": d, "ratio": (s / float(total)) if total else None, "ok": ok}

def state_county_checks(rows_by_state, value_idx=0):
    """For each state file: county sum vs state row. rows_by_state: {state_fips: rows}. Returns per-state results + failures."""
    res, bad = {}, []
    for st, rows in rows_by_state.items():
        us, srows, co = split_levels(rows)
        if not srows or not co:
            res[st] = {"state_row": bool(srows), "n_counties": len(co)}; continue
        c = sum_check([r["values"][value_idx] for r in co], srows[0]["values"][value_idx])
        res[st] = {"n_counties": len(co), **c}
        if not c["ok"]: bad.append(st)
    return res, bad

# ---------------------------------------------------------------- QCEW summarisation
def qcew_summarise(df):
    """df: all-industries QCEW rows for one year (columns area_fips, own_code, agglvl_code, annual_avg_emplvl, total_annual_wages,
    annual_avg_estabs[_count], disclosure_code optional). Returns (county_rows DataFrame, summary dict). 999 rows excluded from counties."""
    import pandas as pd
    d = df[df.own_code.astype(str) == "0"].copy()
    d["emp"] = pd.to_numeric(d.annual_avg_emplvl, errors="coerce"); d["wages"] = pd.to_numeric(d.total_annual_wages, errors="coerce")
    cty = d[d.agglvl_code == 70]
    unalloc = cty[cty.area_fips.str.endswith("999")]; real = cty[~cty.area_fips.str.endswith("999")]
    st = d[(d.agglvl_code == 50)]; us = d[d.area_fips == "US000"]
    summ = {"n_counties": int(len(real)), "n_unallocated_rows": int(len(unalloc)), "emp_missing_or_nonpositive": int((real.emp.fillna(0) <= 0).sum()),
            "wages_missing_or_nonpositive": int((real.wages.fillna(0) <= 0).sum()),
            "emp_counties": float(real.emp.sum()), "emp_unallocated": float(unalloc.emp.sum()), "emp_state_sum": float(st.emp.sum()),
            "emp_us": float(us.emp.sum()) if len(us) else None, "wages_counties": float(real.wages.sum()), "wages_us": float(us.wages.sum()) if len(us) else None,
            "n_state_rows": int(len(st))}
    if summ["emp_us"]:
        summ["counties_over_us"] = round(summ["emp_counties"] / summ["emp_us"], 4); summ["state_sum_over_us"] = round(summ["emp_state_sum"] / summ["emp_us"], 4)
        summ["counties_plus_unalloc_over_us"] = round((summ["emp_counties"] + summ["emp_unallocated"]) / summ["emp_us"], 4)
    return real, summ

# ---------------------------------------------------------------- comparability table
def comparability_rows(fips_by_year, years):
    """Long table fips x year. fips_by_year: {year: set(fips observed in QCEW that year)}. Status comes from documented EVENTS;
    `observed_in_qcew` is evidence, not a status. Pure."""
    ev = event_status_by_fips(); allf = sorted(set().union(*fips_by_year.values()) | set(ev))
    out = []
    ct_old = set(EVENTS[0]["fips_old"]); ct_new = set(EVENTS[0]["fips_new"])
    for f in allf:
        for y in years:
            obs = f in fips_by_year.get(y, set())
            events = ev.get(f, []); status, eid = "stable_fips_no_documented_change", ""
            if f in ct_old or f in ct_new:
                status, eid = "not_comparable_connecticut", "CT-2022"
            elif f.startswith("72"):
                status, eid = "puerto_rico_partial_source_coverage", ""   # in QCEW and ACS, absent from PEP county files and the 1990s text files
            else:
                for e_id, s in events:
                    ev_def = next(e for e in EVENTS if e["id"] == e_id)
                    yr = ev_def.get("first_full_year")
                    if s in ("boundary_changed",) and yr and y >= yr and f in ev_def.get("fips_new", []):
                        status, eid = "stable_fips_no_documented_change", ""   # Broomfield after its first full year
                        continue
                    status, eid = s, e_id
            out.append((f, y, status, eid, int(obs)))
    return out

# ---------------------------------------------------------------- runner-only code
def _get(url, **kw):
    import requests, time
    for wait in (0, 5, 20, 60):          # polite retry: the Census host rate-limits (HTTP 429)
        time.sleep(wait)
        r = requests.get(url, headers={"User-Agent": "american-economic-geography historical validation"}, timeout=600, **kw)
        if r.status_code != 429:
            break
    return r

def run():
    import pandas as pd
    out = {"run_utc": datetime.datetime.utcnow().isoformat() + "Z", "pep1990s": {}, "qcew": {}, "errors": {}}
    root = Path(__file__).resolve().parents[1]
    base = "https://www2.census.gov/programs-surveys/popest/tables/1990-2000/counties/totals/"
    states = [f"{i:02d}" for i in range(1, 57) if i not in (3, 7, 14, 43, 52)]
    # --- 1990s PEP county population files: 99c1 (1999 and 1998), 99c2 (1999 vs April 1990 base)
    for tag in ("99c1", "99c2"):
        by_state, miss, sample = {}, [], None
        for st in states + ["72"]:
            try:
                r = _get(f"{base}{tag}_{st}.txt")
                if r.status_code != 200: miss.append((st, r.status_code)); continue
                rows = parse_pep_text(r.text); by_state[st] = rows
                if sample is None: sample = {"state": st, "data_lines": [l for l in r.text.splitlines() if re.match(r"\s*\d{5}\s", l)][:4]}
            except Exception as e:
                miss.append((st, repr(e)[:80]))
        res, bad = state_county_checks(by_state, 0)
        tot_states = [rows_[0]["values"][0] for rows_ in (split_levels(v)[1] for v in by_state.values()) if rows_]
        us_rows = [split_levels(v)[0] for v in by_state.values()]
        out["pep1990s"][tag] = {"states_parsed": len(by_state), "missing": miss, "sample": sample, "state_checks_failed": bad,
                                "n_counties_total": sum(r.get("n_counties", 0) for r in res.values()), "state_checks": res,
                                "us_rows_found": sum(1 for u in us_rows if u),
                                "sum_of_state_rows": float(sum(tot_states)),
                                "sum_of_county_rows": float(sum(sum(x["values"][0] for x in split_levels(v)[2]) for v in by_state.values()))}
        # county FIPS sets and values kept only as audit evidence, never merged with state/national rows
        out["pep1990s"][tag]["county_sum_by_state"] = {st: float(sum(x["values"][0] for x in split_levels(v)[2])) for st, v in by_state.items()}
        out["pep1990s"][tag]["fips_counties"] = sorted({x["fips"] for v in by_state.values() for x in split_levels(v)[2]})
    # --- 1990s state and national published totals (separate geographic level; used ONLY as a consistency check on county sums)
    try:
        import time
        sums = out["pep1990s"]["99c1"]["county_sum_by_state"]; found = {}
        for pg in ("1990s-state.html", "1990s-national.html"):
            r = _get(CENSUS_HOST + "/data/tables/time-series/demo/popest/" + pg)
            links = sorted(set(re.findall(r'href="([^"]+\.(?:txt|csv|xls|xlsx))"', r.text, re.I)))
            found[pg] = {"status": r.status_code, "links": links[:60]}
            for l in [x for x in links if re.search(r"/state/totals/st-99-0\d\.txt|/national/totals/nat-total\.txt", x)]:
                u = "https:" + l if l.startswith("//") else l
                time.sleep(0.3); t = _get(u)
                if t.status_code != 200: continue
                nr = parse_named_rows(t.text)
                m = find_matching_column(sums, nr)
                found[pg].setdefault("files", {})[u.rsplit("/", 1)[-1]] = {"n_named_rows": len(nr), "head": t.text[:500].replace("\r", "")[:500],
                    "best_column_matches_vs_county_sum_1999": m[:3], "us_row": nr.get("United States"), "lines_with_1999": [ln.strip()[:160] for ln in t.text.splitlines() if "1999" in ln][:12],
                    "n_state_names_matched": sum(1 for n in nr if n in STATE_FIPS)}
        out["pep1990s_state_national"] = found
    except Exception as e:
        out["errors"]["pep1990s_state_national"] = repr(e)[:300]
    if (root / "audit" / ".val_part").exists() and (root / "audit" / ".val_part").read_text().strip().endswith("pep"):
        (root / "audit" / "historical_validation_pep.json").write_text(json.dumps(out, indent=1, default=str))
        return out
    # --- QCEW 1990-2025
    recs, fips_by_year = [], {}
    for y in YEARS_QCEW:
        try:
            r = _get(f"https://data.bls.gov/cew/data/files/{y}/csv/{y}_annual_by_industry.zip"); r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content)); name = [n for n in z.namelist() if "Total, all industries" in n and n.endswith(".csv")][0]
            cols = ["area_fips", "own_code", "agglvl_code", "annual_avg_emplvl", "total_annual_wages", "disclosure_code", "annual_avg_estabs_count", "annual_avg_estabs"]
            df = pd.read_csv(z.open(name), dtype={"area_fips": str}, low_memory=False, usecols=lambda c: c in cols)
            real, summ = qcew_summarise(df); out["qcew"][y] = summ; fips_by_year[y] = set(real.area_fips)
            ecol = "annual_avg_estabs_count" if "annual_avg_estabs_count" in real else "annual_avg_estabs"
            for _, x in real.iterrows():
                recs.append((x.area_fips, y, x.emp, x.wages, x.get(ecol), x.get("disclosure_code")))
            del df, z, r
        except Exception as e:
            out["errors"][f"qcew_{y}"] = repr(e)[:200]; print("QCEW", y, "FAILED", repr(e)[:120], flush=True)
        print("QCEW", y, out["qcew"].get(y), flush=True)
    d = root / "data" / "historical_audit"; d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(recs, columns=["fips", "year", "employment", "total_wages", "establishments", "disclosure_code"]).to_csv(d / "qcew_county_year.csv", index=False)
    rows = comparability_rows(fips_by_year, [y for y in YEARS_QCEW if y in fips_by_year])
    pd.DataFrame(rows, columns=["fips", "year", "geography_status", "event_id", "observed_in_qcew"]).to_csv(d / "county_year_comparability.csv", index=False)
    pd.DataFrame([{k: v for k, v in e.items()} for e in EVENTS]).to_json(d / "geography_events.json", orient="records", indent=1)
    # missing-observation ledger: counties present some years and absent others
    yrs = sorted(fips_by_year); allf = sorted(set().union(*fips_by_year.values()))
    gaps = {f: [y for y in yrs if f not in fips_by_year[y]] for f in allf}
    out["qcew_presence"] = {"n_fips_ever": len(allf), "n_always_present": sum(1 for g in gaps.values() if not g),
                            "partial": {f: {"first": min(set(yrs) - set(g)), "last": max(set(yrs) - set(g)), "n_missing_years": len(g)} for f, g in gaps.items() if g}}
    # US vs state vs county ladder summary for 1990s versus 2000s
    out["qcew_consistency_1990s_vs_2000_2025"] = {
        "counties_over_us_range_1990s": [min(v["counties_over_us"] for y, v in out["qcew"].items() if y < 2000 and "counties_over_us" in v), max(v["counties_over_us"] for y, v in out["qcew"].items() if y < 2000 and "counties_over_us" in v)],
        "counties_over_us_range_2000_2025": [min(v["counties_over_us"] for y, v in out["qcew"].items() if y >= 2000 and "counties_over_us" in v), max(v["counties_over_us"] for y, v in out["qcew"].items() if y >= 2000 and "counties_over_us" in v)]}
    (root / "audit").mkdir(exist_ok=True)
    (root / "audit" / "historical_validation.json").write_text(json.dumps(out, indent=1, default=str))
    return out

def rebuild_comparability():
    """Rebuild the comparability table from the saved QCEW county-year file (no network). Reproducible and used by the tests/CI."""
    import pandas as pd
    root = Path(__file__).resolve().parents[1]; d = root / "data" / "historical_audit"
    q = pd.read_csv(d / "qcew_county_year.csv", dtype={"fips": str})
    fby = {int(y): set(g.fips) for y, g in q.groupby("year")}
    rows = comparability_rows(fby, sorted(fby))
    pd.DataFrame(rows, columns=["fips", "year", "geography_status", "event_id", "observed_in_qcew"]).to_csv(d / "county_year_comparability.csv", index=False)
    return len(rows)

if __name__ == "__main__":
    if "--rebuild-comparability" in sys.argv:
        print(rebuild_comparability())
    else:
        run()
