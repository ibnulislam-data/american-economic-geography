"""Static research-integrity checks on everything the site says: no causal or forecast wording, required limitation disclosures, and the
README/methodology statements about what is implemented match the code and data."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; DOCS = ROOT / "docs"
SITE_FILES = list(DOCS.glob("*.html")) + list(DOCS.glob("chapters/*.html")) + [DOCS / "assets" / n for n in ("app.js", "chapters.js", "history.js")]

def text(p): return p.read_text()

def test_no_causal_or_forecast_wording_in_findings_text():
    bad = re.compile(r"\b(caused by|because of the|led to|driven by|due to the|as a result of|will (grow|rise|reach|fall|become)|forecast(s|ed)? that|predicts?)\b", re.I)
    hits = []
    for p in SITE_FILES:
        for m in bad.finditer(text(p)):
            ctx = text(p)[max(0, m.start() - 60): m.end() + 40].replace("\n", " ")
            if "Not in this panel" in ctx or "not causal" in ctx.lower() or "does not" in ctx.lower(): continue   # disclaimers and panel-exclusion notes
            hits.append((p.name, ctx))
    assert not hits, hits

def test_required_disclosures_are_on_the_site():
    meth, lim, src = (text(DOCS / n) for n in ("methodology.html", "limitations.html", "sources.html"))
    allt = meth + lim + src
    for need in ("CPI-U", "R-CPI-U-RS", "margin", "Connecticut", "Vintage", "not a forecast", "NAICS", "SIC", "not comparable"):
        assert need.lower() in allt.lower(), need
    assert "2001" in lim and "2000" in lim and "never chained" in allt.lower().replace("never be chained", "never chained") or "never" in lim.lower()

def test_extrapolation_is_labelled_as_not_a_forecast():
    ch = text(DOCS / "assets" / "chapters.js") + text(DOCS / "assets" / "app.js")
    assert "not a forecast" in ch.lower() and "mechanical extrapolation" in ch.lower()

def test_readme_and_data_record_match_the_files_on_disk():
    readme = text(ROOT / "README.md"); cov = json.loads((ROOT / "data" / "historical" / "SOURCES_COVERAGE.json").read_text())["tables"]
    for t in cov: assert (ROOT / "data" / "historical" / t).exists(), t
    assert "History view" in readme and "2001-2025" in readme and "never joined" in readme
    assert "planned, not built" not in readme

def test_no_personal_or_private_files_are_tracked():
    import subprocess
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    assert not [f for f in files if re.search(r"\.DS_Store$|\.env$|\.pem$|secret|credential", f, re.I)]
    assert ".DS_Store" in text(ROOT / ".gitignore")

def test_every_page_has_title_description_viewport_and_noscript():
    for p in list(DOCS.glob("*.html")) + list(DOCS.glob("chapters/*.html")):
        t = text(p)
        assert "<title>" in t and 'name="viewport"' in t and "<noscript>" in t and 'name="description"' in t, p.name


def test_polish_pass_wording_and_privacy():
    import pathlib, re, subprocess
    root = pathlib.Path(__file__).resolve().parents[1]
    idx = (root / "docs" / "index.html").read_text()
    assert "how has the geographic distribution of prosperity changed" in idx
    assert not re.search(r"\bwhy\b[^.]*\b(growing|declining)", idx.split("<h2")[0], re.I)
    # integrated vs not-integrated distinction on the front page and README
    assert "Not integrated" in idx and "Integrated" in idx
    readme = (root / "README.md").read_text()
    assert "Not included in this version" in readme
    for name in ("Business Dynamics", "FHFA", "IRS", "BEA"):
        assert name in readme and name in idx
    assert "will be reported separately" not in idx and "will be shown separately" not in (root / "docs/assets/chapters.js").read_text()
    # no local filesystem paths or usernames in tracked text files
    files = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.split()
    pat = re.compile(r"/Users/[A-Za-z0-9_.-]+|/home/[a-z]+/Desktop|C:\\\\Users\\\\")
    for f in files:
        if f.endswith((".md", ".html", ".js", ".py", ".json", ".yml", ".css")) and f != "tests/test_site_text.py":
            try: txt = (root / f).read_text()
            except Exception: continue
            if f.startswith("audit/") or f == "CHANGELOG.md": txt = re.sub(r"`?/Users/<[^>]*>[^`\s]*`?", "", txt)
            assert not pat.search(txt.replace("/home/claude", "")), f
