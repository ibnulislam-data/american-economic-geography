"""Generate analysis/DATA_RECORD.md (sources, coverage, gaps, geography) from docs/data/*.json. Nothing typed in."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]
S = json.loads((R / "docs/data/summary.json").read_text()); M = json.loads((R / "docs/data/meta.json").read_text())
w = S["windows"]; I = M.get("inflation", {}); miss = S.get("missing", {})
L = ["# Data record (generated; do not edit by hand)", "", f"Retrieved {M['retrieved_utc']}. {S['n_counties']} county-equivalents.", "",
     "## Sources and actual coverage", "| Source | Status | Coverage used |", "|---|---|---|"]
cov = {"popest": f"population {w['pop_years'][0]}-{w['pop_years'][1]}; county components", "acs_new": f"ACS 5-year ending {w['acs'][1] if w['acs'] else 'n/a'}",
       "acs_base": f"ACS 5-year ending {w['acs'][0] if w['acs'] else 'n/a'}", "qcew_new": f"QCEW annual {w['qcew'][1] if w['qcew'] else 'n/a'}", "qcew_base": f"QCEW annual {w['qcew'][0] if w['qcew'] else 'n/a'}"}
for k, v in M["sources"].items():
    L.append(f"| {v.get('label','')} | {v.get('status')} | {cov.get(k,'')} |")
L += ["", "## Prices", f"- Index: {I.get('index')}", f"- {I.get('primary_index_status')}", f"- Factors: {I.get('factors')}",
      f"- National validation: {I.get('validation')}", f"- Site default: {I.get('site_default')} (real values are an optional view)", "",
      "## Missing values (counties with no value; never filled)"]
for k, n in sorted(miss.get("missing_by_variable", {}).items(), key=lambda x: -x[1]): L.append(f"- {k}: {n}")
c = miss.get("connecticut", {})
L += ["", "## Geography", f"- Connecticut: {c.get('n_rows')} rows on {c.get('geography')}; {c.get('change_measures_available')} have ACS change measures. Map shapes use the former eight counties, so Connecticut is grey.",
      "- All other states: stable county codes across the windows used (not independently verified for Alaska and Virginia independent cities; see missing-value counts above).", "",
      "## Statistical significance (ACS, 90%)"]
for k, v in S.get("significance", {}).items(): L.append(f"- {k}: {v['n_significant']} of {v['n_testable']} testable counties significant")
(R / "analysis/DATA_RECORD.md").write_text("\n".join(L) + "\n")
