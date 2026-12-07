"""Headless-browser smoke test of the built site (run in CI: needs playwright + chromium + internet for D3/map CDN).
Serves docs/ locally, loads every page, fails on any console error or uncaught exception, then drives the toggles.
Writes audit/browser_smoke.json. Not part of the default pytest run (needs a browser)."""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGES = ["index.html", "history.html", "explorer.html", "methodology.html", "sources.html", "limitations.html", "conclusion.html"] + \
        [f"chapters/{p.name}" for p in sorted((ROOT / "docs/chapters").glob("*.html"))]
report = {"pages": {}, "interactions": {}, "failures": []}

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass          # keep the evidence log readable: no per-request lines
h = functools.partial(QuietHandler, directory=str(ROOT / "docs"))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{port}/"
OFFLINE = os.environ.get("AEG_OFFLINE") == "1"      # local dry run without CDNs: D3 from AEG_D3_PATH, topojson/us-atlas stubbed (maps then show their documented fallback)

def route_cdn(ctx):
    if not OFFLINE: return
    d3 = Path(os.environ["AEG_D3_PATH"]).read_text()
    ctx.route("**/d3.min.js", lambda r: r.fulfill(body=d3, content_type="application/javascript"))
    ctx.route("**/topojson-client.min.js", lambda r: r.fulfill(body="window.topojson=window.topojson||{};", content_type="application/javascript"))
    ctx.route("**/counties-10m.json", lambda r: r.abort())

def fail(msg): report["failures"].append(msg); print("FAIL", msg)

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1200, "height": 900}); route_cdn(ctx)
    for page_name in PAGES:
        pg = ctx.new_page(); errs = []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda x, e=errs: e.append(str(x)))
        pg.goto(URL + page_name, wait_until="networkidle"); pg.wait_for_timeout(1500)
        body = pg.inner_text("body")
        bad = [w for w in ("undefined", "NaN", "[object", "display error occurred") if w in body]
        report["pages"][page_name] = {"console_errors": errs, "bad_text": bad, "svg_count": pg.locator("svg").count(), "chars": len(body)}
        errs = [e for e in errs if not (OFFLINE and "Failed to load resource" in e)]
        if errs: fail(f"{page_name}: console errors {errs[:3]}")
        if bad: fail(f"{page_name}: bad text {bad}")
        pg.close()
    # ---- mobile navigation: 13 links collapse behind a Menu button at phone width
    nctx = b.new_context(viewport={"width": 375, "height": 740}); route_cdn(nctx); npg = nctx.new_page(); npg.goto(URL + "index.html"); npg.wait_for_selector("button.navtoggle")
    btn = npg.locator("button.navtoggle")
    if not btn.is_visible(): fail("mobile: Menu button not visible at 375px")
    if npg.locator("#site-nav").is_visible(): fail("mobile: nav list should start collapsed")
    btn.click()
    if btn.get_attribute("aria-expanded") != "true" or not npg.locator("#site-nav").is_visible(): fail("mobile: Menu did not open")
    nlinks = npg.locator("#site-nav a").count()
    if nlinks != 13: fail(f"mobile: expected 13 nav links, found {nlinks}")
    if npg.evaluate("document.documentElement.scrollWidth") > 377: fail("mobile: open menu causes sideways scroll")
    npg.keyboard.press("Escape")
    if btn.get_attribute("aria-expanded") != "false" or npg.locator("#site-nav").is_visible(): fail("mobile: Escape did not close the menu")
    report["interactions"]["mobile_nav"] = {"links": nlinks}
    nctx.close()
    dctx = b.new_context(viewport={"width": 1280, "height": 800}); route_cdn(dctx); dpg = dctx.new_page(); dpg.goto(URL + "index.html"); dpg.wait_for_selector("#site-nav")
    if dpg.locator("button.navtoggle").is_visible() or dpg.locator("#site-nav a:visible").count() != 13: fail("desktop: nav should show all 13 links without a Menu button")
    dctx.close()
    # ---- mobile: no page may scroll sideways at phone width (regression for wide control labels)
    mctx = b.new_context(viewport={"width": 375, "height": 740}); route_cdn(mctx); report["interactions"]["mobile_overflow"] = {}
    for page_name in PAGES:
        mp = mctx.new_page(); mp.goto(URL + page_name, wait_until="networkidle"); mp.wait_for_timeout(1200)
        sw = mp.evaluate("document.documentElement.scrollWidth"); report["interactions"]["mobile_overflow"][page_name] = sw
        if sw > 377: fail(f"{page_name}: scrolls sideways at 375px (scrollWidth {sw})")
        mp.close()
    mctx.close()
    # ---- History view: segment boundaries, source separation, filters, county comparison, real toggle
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda x: errs.append(str(x))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    pg.goto(URL + "history.html", wait_until="networkidle"); pg.wait_for_selector('svg.hist-chart[data-block="naics"]', timeout=30000)
    def ticks(sel):
        return pg.locator(sel + " g.tick text").evaluate_all("els => els.map(e => e.textContent)")
    nav = ticks('svg.hist-chart[data-block="naics"]'); sic = ticks('svg.hist-chart[data-block="sic"]')
    xs = lambda L: [int(t) for t in L if t and t.strip().isdigit() and len(t.strip()) == 4]
    report["interactions"]["naics_x_ticks"] = xs(nav); report["interactions"]["sic_x_ticks"] = xs(sic)
    if not xs(nav) or min(xs(nav)) < 2001: fail("headline employment chart shows years before 2001")
    if not xs(sic) or max(xs(sic)) > 2000: fail("SIC context chart shows years after 2000")
    if pg.locator('svg.hist-chart[data-block="naics"] path.series').count() != 1: fail("expected one aggregate series before any county is picked")
    if pg.locator('svg.hist-chart[data-block="naics"] rect.recent-band').count() != 1: fail("2019-2025 band missing on the headline chart")
    if pg.locator('svg.hist-chart[data-block="sic"] rect.recent-band').count() != 0: fail("recent band must not appear on the 1990-2000 context chart")
    segs = pg.locator("svg.hist-chart[data-seg]"); ids = [segs.nth(i).get_attribute("data-seg") for i in range(segs.count())]
    report["interactions"]["population_segment_panels"] = ids
    if ids != ["inter2000", "inter2010", "v2025"]: fail(f"population panels are not the three separate segments: {ids}")
    for i in range(segs.count()):
        if segs.nth(i).locator("path.series").first.get_attribute("d").count("M") != 1: fail("a population segment line is broken or joined")
    if pg.locator('svg.hist-chart[data-acs]').count() != 3: fail("expected three ACS window charts")
    pg.fill('input[aria-label="Add a county to compare"]', "Harris County, Texas"); pg.dispatch_event('input[aria-label="Add a county to compare"]', "change"); pg.wait_for_timeout(500)
    n_series = pg.locator('svg.hist-chart[data-block="naics"] path.series').count(); report["interactions"]["series_after_pick"] = n_series
    if n_series != 2: fail("picking a county did not add a series")
    if "Harris" not in pg.inner_text("#hist-record"): fail("county comparison record did not render the picked county")
    rec = pg.inner_text("#hist-record")
    for need in ("2000 Census long-form", "Population, by segment", "margin of error"):
        if need not in rec: fail(f"county record missing: {need}")
    pg.locator('select[aria-label="Region filter"]').select_option("South"); pg.wait_for_timeout(400)
    if "South" not in pg.locator('svg.hist-chart[data-block="naics"] path.series').first.get_attribute("data-label"): fail("region filter did not change the aggregate series")
    pg.locator('select[aria-label="Employment measure"]').select_option("wag"); pg.wait_for_timeout(400)
    if "wages" not in pg.locator('svg.hist-chart[data-block="naics"]').get_attribute("aria-label").lower(): fail("wage measure did not redraw")
    pg.check('input[name="basis"][value="real"]'); pg.wait_for_timeout(500)
    if "deflated" not in pg.inner_text("main"): fail("real toggle did not deflate wages")
    pg.check('input[name="basis"][value="nominal"]'); pg.wait_for_timeout(300)
    body = pg.inner_text("main"); bad = [w for w in ("undefined", "NaN", "[object") if w in body]
    if bad: fail(f"history page bad text {bad}")
    for need in ("2001\u20132025", "1990\u20132000", "not comparable with ACS", "Connecticut", "never chained"):
        if need not in body and need.replace("\u2013", "–") not in body: fail(f"history page missing required statement: {need}")
    if not OFFLINE:
        pg.wait_for_timeout(1500); report["interactions"]["history_map_paths"] = pg.locator("svg path[fill]").count()
        if report["interactions"]["history_map_paths"] < 1000: fail("history maps did not draw")
    if errs: fail(f"history page errors {errs[:3]}")
    # chapter notes and explorer historical record
    pg.goto(URL + "chapters/employment.html", wait_until="networkidle"); pg.wait_for_timeout(1200)
    if "Historical context" not in pg.inner_text("main"): fail("employment chapter has no historical note")
    if not OFFLINE:
        pg.goto(URL + "explorer.html", wait_until="networkidle"); pg.wait_for_selector("svg path"); pg.fill('input[type="search"]', "Harris"); pg.wait_for_timeout(300)
        pg.locator("button.lnk").first.click(); pg.wait_for_timeout(1500)
        if "Historical record" not in pg.inner_text("#detail"): fail("explorer detail has no historical record")
    if OFFLINE:
        report["interactions"]["offline_dry_run"] = "map-dependent checks skipped"
        b.close(); (ROOT / "audit").mkdir(exist_ok=True); print("offline dry run:", report["failures"] or "passed"); print(report["interactions"]); sys.exit(1 if report["failures"] else 0)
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
