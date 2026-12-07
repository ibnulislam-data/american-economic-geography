"""Headless-browser smoke test of the built site (run in CI: needs playwright + chromium + internet for D3/map CDN).
Serves docs/ locally, loads every page, fails on any console error or uncaught exception, then drives the toggles.
Writes audit/browser_smoke.json. Not part of the default pytest run (needs a browser)."""
import functools, http.server, json, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGES = ["index.html", "explorer.html", "methodology.html", "sources.html", "limitations.html", "conclusion.html"] + \
        [f"chapters/{p.name}" for p in sorted((ROOT / "docs/chapters").glob("*.html"))]
report = {"pages": {}, "interactions": {}, "failures": []}

h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "docs"))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{port}/"

def fail(msg): report["failures"].append(msg); print("FAIL", msg)

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1200, "height": 900})
    for page_name in PAGES:
        pg = ctx.new_page(); errs = []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda x, e=errs: e.append(str(x)))
        pg.goto(URL + page_name, wait_until="networkidle"); pg.wait_for_timeout(1500)
        body = pg.inner_text("body")
        bad = [w for w in ("undefined", "NaN", "[object", "display error occurred") if w in body]
        report["pages"][page_name] = {"console_errors": errs, "bad_text": bad, "svg_count": pg.locator("svg").count(), "chars": len(body)}
        if errs: fail(f"{page_name}: console errors {errs[:3]}")
        if bad: fail(f"{page_name}: bad text {bad}")
        pg.close()
    # chapter 4: toggles, map redraw, sig filter, tooltip
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda x: errs.append(str(x))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(URL + "chapters/housing-affordability.html", wait_until="networkidle"); pg.wait_for_selector("svg path")
    sel = pg.locator('select[aria-label="Map variable"]'); n_opts = sel.locator("option").count(); report["interactions"]["ch4_map_options"] = n_opts
    labels = sel.locator("option").all_inner_texts()
    idx = next(i for i, t in enumerate(labels) if "median home value" in t.lower() and "change" in t.lower())
    sel.select_option(str(idx)); pg.wait_for_timeout(1200)
    nominal_label = sel.locator("option").nth(idx).inner_text()
    pg.check('input[name="basis"][value="real"]'); pg.wait_for_timeout(1200)
    real_label = sel.locator("option").nth(idx).inner_text()
    report["interactions"]["labels"] = [nominal_label, real_label]
    if "real" not in real_label.lower() or real_label == nominal_label: fail("real toggle did not change the map label")
    if "basis=real" not in pg.url: fail("view not recorded in URL hash")
    pg.check('input[type="checkbox"]'); pg.wait_for_timeout(1200)
    cream = pg.locator('svg path[fill="#ece6d4"]').count(); report["interactions"]["not_significant_counties_on_map"] = cream
    if cream == 0: fail("significance filter shaded no counties")
    pg.check('input[name="weight"][value="resident"]'); pg.wait_for_timeout(500)
    if pg.locator("span.hl").count() == 0: fail("weighting toggle did not highlight resident column")
    first = pg.locator("svg path[fill]").nth(1500); first.hover(force=True); pg.wait_for_timeout(300)
    report["interactions"]["tooltip"] = pg.inner_text("#tip")[:200]
    pg.uncheck('input[name="basis"][value="nominal"]') if False else pg.check('input[name="basis"][value="nominal"]'); pg.wait_for_timeout(800)
    if pg.locator('input[type="checkbox"]').is_checked(): fail("significance filter should reset when returning to nominal")
    if errs: fail(f"housing page interaction errors {errs[:3]}")
    # explorer: region comparison, map click -> detail, lookup
    pg.goto(URL + "explorer.html", wait_until="networkidle"); pg.wait_for_selector("svg path")
    pg.locator('select[aria-label="Regional measure"]').select_option(index=2); pg.wait_for_timeout(300)
    report["interactions"]["region_bars"] = pg.locator(".bars .bar").count()
    pg.locator("svg path[fill]").nth(1200).click(force=True); pg.wait_for_timeout(500)
    det = pg.inner_text("#detail"); report["interactions"]["detail_chars"] = len(det)
    if "Population and migration" not in det: fail("clicking a county did not open its profile")
    if any(w in det for w in ("undefined", "NaN", "null")): fail("detail profile has bad text")
    pg.fill('input[type="search"]', "Harris"); pg.wait_for_timeout(300)
    pg.locator("button.lnk").first.click(); pg.wait_for_timeout(300)
    if "Harris" not in pg.inner_text("#detail"): fail("lookup link did not open Harris profile")
    # typology map tooltip regression (Chapter 5)
    pg.goto(URL + "chapters/geography-of-prosperity.html", wait_until="networkidle"); pg.wait_for_selector("svg path")
    errs5 = []; pg.on("pageerror", lambda x: errs5.append(str(x)))
    pg.locator("svg path[fill]").nth(900).hover(force=True); pg.wait_for_timeout(300)
    if errs5: fail(f"typology hover error {errs5}")
    b.close()
(ROOT / "audit").mkdir(exist_ok=True)
(ROOT / "audit/browser_smoke.json").write_text(json.dumps(report, indent=1))
print("browser smoke:", "FAILED" if report["failures"] else "passed"); sys.exit(1 if report["failures"] else 0)
