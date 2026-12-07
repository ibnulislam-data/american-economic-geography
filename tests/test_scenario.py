"""Phase 1 correction: the Chapter 6 scenario description must match the calculation in the code.
The calculation itself is unchanged (refactored into build_data.scenario); these tests pin both the numbers and the
wording. All inputs are SYNTHETIC toy numbers."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build_data as b


def legacy(pop_latest, pop_base, y1):
    """The exact expression used before the refactor (build_data.py, summarize())."""
    yrs = [2020, y1]
    return pop_latest * (pop_latest / pop_base) ** (((2035 - yrs[1]) / (yrs[1] - yrs[0] + 0.25)))


def test_refactor_does_not_change_the_calculation():
    for y1 in (2024, 2025):
        rows = [{"region": "R1", "pop_base": 100.0, "pop_latest": 110.0}, {"region": "R2", "pop_base": 5e6, "pop_latest": 5.2e6}]
        out = b.scenario(rows, y1)["rows"]
        for r, src in zip(out, rows):
            assert abs(r["pop_2035"] - legacy(src["pop_latest"], src["pop_base"], y1)) < 1e-6 * r["pop_2035"]


def test_stated_method_matches_numbers_hand_check():
    s = b.scenario([{"region": "R", "pop_base": 100.0, "pop_latest": 110.0}], 2025)
    assert s["elapsed_years"] == 5.25 and s["years_ahead"] == 10 and abs(s["exponent"] - 10 / 5.25) < 1e-12
    assert abs(s["rows"][0]["pop_2035"] - 110 * 1.1 ** (10 / 5.25)) < 1e-9
    # "constant average annual compound growth": applying the implied annual rate for the years ahead gives the same figure
    g = s["rows"][0]["annual_growth_pct"] / 100
    assert abs(110 * (1 + g) ** 10 - s["rows"][0]["pop_2035"]) < 1e-9
    assert abs(100 * (1 + g) ** 5.25 - 110) < 1e-9          # ...and the same rate reproduces the observed growth over 5.25 years
    assert (s["base_date"], s["latest_date"], s["target_date"]) == ("April 1, 2020", "July 1, 2025", "July 1, 2035")


def test_regions_with_no_base_are_skipped_not_invented():
    s = b.scenario([{"region": "Z", "pop_base": 0.0, "pop_latest": 5.0}], 2025)
    assert s["rows"] == []


def test_site_text_states_the_offset_and_target_date_used_by_the_code():
    """The 0.25-year April->July offset and July 1, 2035 target are in the code; the text must say so."""
    assert b.BASE_TO_JULY_YEARS == 0.25 and b.SCENARIO_HORIZON == 2035
    js = (ROOT / "docs/assets/chapters.js").read_text()
    html = (ROOT / "docs/methodology.html").read_text()
    for text in (js, html):
        assert "0.25" in text and "April 1, 2020" in text and "July 1" in text and "2035" in text
    assert not re.search(r"years remaining to 2035 divided by years elapsed", js)   # the old, imprecise wording
