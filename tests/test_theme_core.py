"""Theme palettes (docs/assets/theme_core.js and the CSS tokens): text and control colours must meet WCAG contrast in both
colour schemes, and the map ramps must keep their direction (diverging: clay = loss, teal = gain)."""
import json, re, shutil, subprocess
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "docs/assets/style.css").read_text()

def node(js):
    if shutil.which("node") is None: pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", f"const T=require({json.dumps(str(ROOT / 'docs/assets/theme_core.js'))});\n{js}"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

def tokens(block):
    return dict(re.findall(r"--([a-z0-9]+):(#[0-9A-Fa-f]{6})", block))

def blocks():
    root = re.search(r":root\{(.*?)\}", CSS, re.S).group(1)
    dark = re.search(r"prefers-color-scheme:\s*dark\)\s*\{\s*:root\{(.*?)\}", CSS, re.S).group(1)
    return tokens(root), {**tokens(root), **tokens(dark)}

def cr(a, b): return node(f"console.log(JSON.stringify(T.contrast('{a}','{b}')))")

@pytest.mark.parametrize("scheme", [0, 1])
def test_text_and_controls_meet_wcag(scheme):
    t = blocks()[scheme]
    bg = t["bg"]
    assert cr(t["fg"], bg) >= 7, "body text"
    assert cr(t["accent"], bg) >= 4.5, "accent text"
    assert cr(t["accent2"], bg) >= 4.5, "clay text"
    assert cr(t["ctl"], bg) >= 3, "control borders (WCAG 1.4.11)"
    assert cr(t["focus"], bg) >= 3, "focus ring"

def test_primary_button_text_contrast():
    light = blocks()[0]
    assert cr(light["primtx"], light["prim"]) >= 4.5

def test_diverging_ramp_direction_and_missing_value_distinct():
    for name in ("light", "dark"):
        d = node(f"console.log(JSON.stringify(T.THEMES.{name}))")
        assert len(d["div"]) == 5 and d["div"][0] != d["div"][-1]
        assert d["nofill"] not in d["div"] and d["ns"] != d["nofill"]
    light = node("console.log(JSON.stringify(T.THEMES.light.div))")
    assert light[0].upper().startswith("#A8") and light[-1].upper() == "#0F5C63"  # clay = loss end, teal = gain end
