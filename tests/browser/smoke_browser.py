"""Headless-browser smoke test of the built site (run in CI: needs playwright + chromium + internet for D3/map CDN).
Serves docs/ locally, loads every page, fails on any console error or uncaught exception, then drives the toggles.
Writes audit/browser_smoke.json. Not part of the default pytest run (needs a browser)."""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGES = ["index.html", "history.html", "map-explorer.html", "explorer.html", "methodology.html", "sources.html", "limitations.html", "conclusion.html"] + \
        [f"chapters/{p.name}" for p in sorted((ROOT / "docs/chapters").glob("*.html"))]
report = {"pages": {}, "interactions": {}, "failures": []}

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass          # keep the evidence log readable: no per-request lines
h = functools.partial(QuietHandler, directory=str(ROOT / "docs"))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{port}/"
OFFLINE = os.environ.get("AEG_OFFLINE") == "1"      # local run without the D3 CDN: D3 from AEG_D3_PATH. Map boundaries and topojson-client are vendored in docs/, so maps now render offline too (was: back)

def route_cdn(ctx):
    if not OFFLINE: return
    d3 = Path(os.environ["AEG_D3_PATH"]).read_text()
    ctx.route("**/d3.min.js", lambda r: r.fulfill(body=d3, content_type="application/javascript"))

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
        if errs: fail(f"{page_name}: console errors {errs[:3]}")
        if bad: fail(f"{page_name}: bad text {bad}")
        pg.close()
    # ---- mobile navigation: 14 links collapse behind a Menu button at phone width
    nctx = b.new_context(viewport={"width": 375, "height": 740}); route_cdn(nctx); npg = nctx.new_page(); npg.goto(URL + "index.html"); npg.wait_for_selector("button.navtoggle")
    btn = npg.locator("button.navtoggle")
    if not btn.is_visible(): fail("mobile: Menu button not visible at 375px")
    if npg.locator("#site-nav").is_visible(): fail("mobile: nav list should start collapsed")
    btn.click()
    if btn.get_attribute("aria-expanded") != "true" or not npg.locator("#site-nav").is_visible(): fail("mobile: Menu did not open")
    nlinks = npg.locator("#site-nav a").count()
    if nlinks != 14: fail(f"mobile: expected 14 nav links, found {nlinks}")
    if npg.evaluate("document.documentElement.scrollWidth") > 377: fail("mobile: open menu causes sideways scroll")
    npg.keyboard.press("Escape")
    if btn.get_attribute("aria-expanded") != "false" or npg.locator("#site-nav").is_visible(): fail("mobile: Escape did not close the menu")
    report["interactions"]["mobile_nav"] = {"links": nlinks}
    nctx.close()
    dctx = b.new_context(viewport={"width": 1280, "height": 800}); route_cdn(dctx); dpg = dctx.new_page(); dpg.goto(URL + "index.html"); dpg.wait_for_selector("#site-nav")
    if dpg.locator("button.navtoggle").is_visible() or dpg.locator("#site-nav a").count() != 14: fail("desktop: nav should contain all 14 links and no Menu button")
    dctx.close()
    # ---- mobile: no page may scroll sideways at phone width (regression for wide control labels)
    mctx = b.new_context(viewport={"width": 375, "height": 740}); route_cdn(mctx); report["interactions"]["mobile_overflow"] = {}
    for page_name in PAGES:
        mp = mctx.new_page(); mp.goto(URL + page_name, wait_until="networkidle"); mp.wait_for_timeout(1200)
        sw = mp.evaluate("document.documentElement.scrollWidth"); report["interactions"]["mobile_overflow"][page_name] = sw
        if sw > 377: fail(f"{page_name}: scrolls sideways at 375px (scrollWidth {sw})")
        mp.close()
    for hp in ("map-explorer.html#set=acs&ind=med_income&t=3&county=13121&cmp=13121,48201,17031", "chapters/housing-affordability.html", "explorer.html", "sources.html", "methodology.html"):
        mp = mctx.new_page(); mp.goto(URL + hp, wait_until="networkidle"); mp.wait_for_timeout(1800)
        sw = mp.evaluate("document.documentElement.scrollWidth"); report["interactions"]["mobile_overflow"][hp] = sw
        if sw > 377: fail(f"{hp}: scrolls sideways at 375px (scrollWidth {sw})")
        wide = mp.evaluate("[...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > 377 && !e.closest('table,.tablewrap,svg,.map-wrap,pre,details:not([open])')).map(e => e.tagName + '.' + e.className).slice(0, 5)")
        if wide: fail(f"{hp}: elements wider than the phone screen: {wide}")
        if hp.startswith("map-explorer"):
            if "Compared with the state and the U.S." not in mp.inner_text("#atlas-county"): fail("mobile: ACS state/U.S. comparison missing")
            mp.screenshot(path="/tmp/mobile_explorer.png", full_page=False); mp.locator("#atlas-county").screenshot(path="/tmp/mobile_panel.png")
        mp.close()
    mctx.close()
    # ---- History view: segment boundaries, source separation, filters, county comparison, real toggle
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda x: errs.append(str(x))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    pg.goto(URL + "history.html", wait_until="networkidle"); pg.wait_for_selector('svg.hist-chart[data-block="naics"]', timeout=30000)
    def ticks(sel):
        return pg.locator(sel + " g.tick text").evaluate_all("els => els.map(e => e.textContent)")
    if pg.locator(".plain").count() < 4: fail(f"History page should explain its charts in plain English (found {pg.locator('.plain').count()} blocks)")
    hp = pg.locator(".plain").first.text_content()
    if "Every line starts at 100" not in hp or "Main finding" not in hp: fail("History employment explanation is missing its index explanation or finding")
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
    if True:
        pg.wait_for_timeout(1500); report["interactions"]["history_map_paths"] = pg.locator("svg path[fill]").count()
        if report["interactions"]["history_map_paths"] < 1000: fail("history maps did not draw")
    if errs: fail(f"history page errors {errs[:3]}")
    # chapter notes and explorer historical record
    pg.goto(URL + "chapters/employment.html", wait_until="networkidle"); pg.wait_for_timeout(1200)
    if pg.locator(".viz h3:has-text('related to')").count() < 1: fail("scatter plot lacks a question-style title")
    if pg.locator(".viz .plain:has-text('Each dot is one county')").count() < 1: fail("scatter plot lacks its plain-English block")
    if "Historical context" not in pg.inner_text("main"): fail("employment chapter has no historical note")
    if True:
        pg.goto(URL + "explorer.html", wait_until="networkidle"); pg.wait_for_selector("svg path"); pg.fill('input[type="search"]', "Harris"); pg.wait_for_timeout(300)
        pg.locator("button.lnk").first.click(); pg.wait_for_timeout(1500)
        if "Historical record" not in pg.inner_text("#detail"): fail("explorer detail has no historical record")
    # ---- interactive map: zoom, pan, search, selection, keyboard, hash state, touch (explorer page)
    import re as _re
    def kx(pg_):
        t = pg_.locator(".map-stage g.zl").first.get_attribute("transform") or ""
        m = _re.search(r"translate\(([-\d.e]+),([-\d.e]+)\) scale\(([-\d.e]+)\)", t); return (float(m.group(3)), float(m.group(1)), float(m.group(2))) if m else (1.0, 0.0, 0.0)
    geo = json.loads((ROOT / "docs/data/geo/counties-10m.json").read_text())
    terr = {"60", "66", "69", "72", "78"}; expect = sum(1 for g in geo["objects"]["counties"]["geometries"] if int(str(g["id"]).zfill(5)[:2]) <= 56 and str(g["id"]).zfill(5)[:2] not in terr)
    mp = ctx.new_page(); merrs = []; mp.on("pageerror", lambda x: merrs.append(str(x))); mp.on("console", lambda m: merrs.append(m.text) if m.type == "error" else None)
    mp.goto(URL + "explorer.html", wait_until="networkidle"); mp.wait_for_selector(".map-stage .counties path")
    vis = lambda: mp.evaluate("document.querySelector('.map-stage .statelabels').getAttribute('display') === 'none' ? 0 : [...document.querySelectorAll('.map-stage .statelabels text')].filter(t => t.getAttribute('display') !== 'none').length")
    v0 = vis(); report["interactions"]["state_labels_default"] = v0
    if not (10 <= v0 <= 45): fail(f"default view should label the larger states only, labelled {v0}")
    mp.locator('button[aria-label="Show or hide state abbreviations"]').first.click(); mp.wait_for_timeout(200)
    if vis() != 0: fail("State names toggle did not hide the labels")
    mp.locator('button[aria-label="Show or hide state abbreviations"]').first.click(); mp.wait_for_timeout(200)
    if mp.evaluate("getComputedStyle(document.querySelector('.map-stage .statelabels text')).pointerEvents") != "none": fail("state labels must not intercept clicks")
    pl = mp.locator(".map-key .plain").first.text_content()
    for need in ("In plain English", "What am I looking at?", "What is measured?", "Main finding", "Why it matters", "does not show why"):
        if need not in pl: fail(f"chapter map plain-English block missing: {need}")
    ck = mp.locator(".map-key").first.text_content()
    for need in ("What the colours mean", "Measure and period", "Grey means no published value"):
        if need not in ck: fail(f"chapter map colour key missing: {need}")
    if "logarithmic" in ck: fail("chapter map key wrongly claims a log scale")
    mp.locator(".map-stage .counties path").nth(40).hover(force=True); mp.wait_for_timeout(300)
    tiptxt = mp.evaluate("(document.querySelector('.tip')||{}).textContent||''")
    if tiptxt and (":" not in tiptxt): fail(f"tooltip shows a number without naming the measure: {tiptxt!r}")
    n_paths = mp.locator(".map-stage .counties path").count(); report["interactions"]["map_county_shapes"] = n_paths
    if n_paths != expect: fail(f"map draws {n_paths} county shapes, expected {expect} (50 states and DC from the vendored file)")
    if kx(mp)[0] != 1: fail("map should start unzoomed")
    mp.locator('button[aria-label="Zoom in"]').click(); mp.wait_for_timeout(500)
    k1 = kx(mp)[0]
    if k1 <= 1.2: fail(f"zoom-in button did not zoom (k={k1})")
    mp.locator('button[aria-label="Zoom out"]').click(); mp.wait_for_timeout(500)
    mp.locator('button[aria-label="Zoom in"]').click(); mp.wait_for_timeout(500); mp.locator('button[aria-label="Zoom in"]').click(); mp.wait_for_timeout(500)
    box = mp.locator(".map-stage svg").bounding_box(); before = kx(mp)
    mp.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); mp.mouse.down(); mp.mouse.move(box["x"] + box["width"] / 2 + 80, box["y"] + box["height"] / 2 + 40, steps=6); mp.mouse.up(); mp.wait_for_timeout(300)
    after = kx(mp)
    if abs(after[1] - before[1]) < 5 or after[0] != before[0]: fail(f"dragging did not pan without changing zoom: {before} -> {after}")
    kk = kx(mp)[0]; mp.mouse.move(box["x"] + 200, box["y"] + 200); mp.mouse.wheel(0, -400); mp.wait_for_timeout(300)
    if kx(mp)[0] != kk: fail("plain scroll must not zoom the map (it scrolls the page)")
    mp.evaluate("""() => { const s = document.querySelector('.map-stage svg'), r = s.getBoundingClientRect(); s.dispatchEvent(new WheelEvent('wheel', {deltaY: -120, ctrlKey: true, bubbles: true, cancelable: true, clientX: r.left + 200, clientY: r.top + 200})); }"""); mp.wait_for_timeout(400)
    if kx(mp)[0] <= kk: fail("Ctrl+scroll did not zoom the map")
    mp.locator('button[aria-label="Reset view"]').click(); mp.wait_for_timeout(700)
    if abs(kx(mp)[0] - 1) > 1e-6: fail("Reset did not restore the full view")
    # keyboard
    mp.locator(".map-stage").focus(); mp.keyboard.press("+"); mp.wait_for_timeout(500)
    if kx(mp)[0] <= 1.2: fail("'+' key did not zoom the focused map")
    x0 = kx(mp)[1]; mp.keyboard.press("ArrowLeft"); mp.wait_for_timeout(200)
    if kx(mp)[1] == x0: fail("arrow key did not pan the focused map")
    mp.keyboard.press("0"); mp.wait_for_timeout(500)
    if abs(kx(mp)[0] - 1) > 1e-6: fail("'0' did not reset the focused map")
    # search: county
    q = mp.locator("input.map-search"); q.fill("harris cou"); mp.wait_for_selector(".map-suggest li")
    first = mp.locator(".map-suggest li").first.inner_text(); report["interactions"]["map_search_first_hit"] = first
    if "Harris County, Texas" not in first: fail(f"county search top hit was {first!r}")
    q.press("ArrowDown"); q.press("Enter"); mp.wait_for_timeout(1000)
    if not mp.locator(".map-stage path.selected").first.get_attribute("d"): fail("search did not outline the selected county")
    if kx(mp)[0] < 2: fail("county search did not zoom to the county")
    if "Harris" not in mp.inner_text("#detail"): fail("search selection did not open the county profile")
    if "county=48201" not in mp.url: fail("selected county not recorded in the URL hash")
    if "Harris" not in mp.inner_text(".map-card"): fail("selected-county card missing")
    cx = mp.inner_text(".map-card")
    if "highest of" not in cx or "median county on this map" not in cx or "Map Explorer" not in cx: fail("chapter map card lacks rank, median county or Explorer link")
    if "because" in cx.lower() or "caused" in cx.lower(): fail("causal wording on the county card")
    mp.locator(".map-card button").click(); mp.wait_for_timeout(200)
    if mp.locator(".map-stage path.selected").first.get_attribute("d"): fail("Clear selection left an outline")
    if "county=" in mp.url: fail("clearing the selection left county= in the URL")
    # search: state zooms, selects nothing
    mp.locator('button[aria-label="Reset view"]').click(); mp.wait_for_timeout(700)
    q.fill("Texas"); mp.wait_for_selector(".map-suggest li"); first = mp.locator(".map-suggest li").first.inner_text()
    if "Texas (state)" not in first: fail(f"state search top hit was {first!r}")
    q.press("Enter"); mp.wait_for_timeout(1000)
    if kx(mp)[0] < 1.8: fail("state search did not zoom to the state")
    # search: county with data but no shape in the 2017 file (Chugach, 02063): reported plainly, never drawn
    mp.locator('button[aria-label="Reset view"]').click(); mp.wait_for_timeout(700)
    q.fill("Chugach"); mp.wait_for_selector(".map-suggest li")
    if "no map shape" not in mp.locator(".map-suggest li").first.inner_text(): fail("unmapped county not labelled in search")
    q.press("Enter"); mp.wait_for_timeout(500)
    if "no shape" not in mp.inner_text(".map-card"): fail("unmapped county message missing")
    if mp.locator(".map-stage path.selected").first.get_attribute("d"): fail("an unmapped county must not be outlined")
    # a view toggle must keep other hash keys and the map
    mp.locator('.map-find input').fill("")
    mp.check('input[name="basis"][value="real"]'); mp.wait_for_timeout(500); mp.check('input[name="basis"][value="nominal"]'); mp.wait_for_timeout(300)
    # direct link with a selected county
    mp.goto("about:blank"); mp.goto(URL + "explorer.html#county=17031", wait_until="networkidle"); mp.wait_for_selector(".map-stage .counties path"); mp.wait_for_timeout(1200)
    if not mp.locator(".map-stage path.selected").first.get_attribute("d") or "Cook" not in mp.inner_text(".map-card"): fail("#county= link did not restore the selection")
    mp.goto("about:blank"); mp.goto(URL + "explorer.html#basis=real&county=17031", wait_until="networkidle"); mp.wait_for_selector(".map-stage .counties path"); mp.wait_for_timeout(800)
    mp.check('input[name="weight"][value="resident"]'); mp.wait_for_timeout(300)
    if "county=17031" not in mp.url or "basis=real" not in mp.url or "weight=resident" not in mp.url: fail(f"view toggles dropped map state from the hash: {mp.url}")
    # every page with a map gets the same controls; history has several independent maps
    for pn, want in (("chapters/population-migration.html", 1), ("chapters/geography-of-prosperity.html", 1), ("history.html", 4)):
        mp.goto(URL + pn, wait_until="networkidle"); mp.wait_for_selector(".map-stage .counties path", timeout=20000); mp.wait_for_timeout(800)
        got = mp.locator(".map-stage").count(); report["interactions"].setdefault("map_stages", {})[pn] = got
        if got != want: fail(f"{pn}: expected {want} interactive map(s), found {got}")
    if merrs: fail(f"map page errors {merrs[:3]}")
    mp.close()
    # touch: tap selects and shows the value card (no hover on phones); one finger must not be captured by the map
    tctx = b.new_context(viewport={"width": 375, "height": 740}, has_touch=True, is_mobile=True); route_cdn(tctx); tp = tctx.new_page()
    tp.goto(URL + "explorer.html", wait_until="networkidle"); tp.wait_for_selector(".map-stage .counties path", state="attached")
    # on phones the long sections start folded: the person opens the map section with a tap
    tp.evaluate("document.querySelectorAll('details.fold').forEach(d => { if (d.querySelector('.map-stage')) d.open = true; })"); tp.wait_for_selector(".map-stage .counties path")
    tp.locator(".map-stage .counties path").nth(1200).tap(force=True); tp.wait_for_timeout(500)
    if not tp.locator(".map-card .map-card-body").count(): fail("tapping a county did not select it")
    if tp.evaluate("getComputedStyle(document.querySelector('.map-stage')).touchAction") != "pan-x pan-y": fail("map must leave one-finger scrolling to the page")
    if tp.evaluate("document.documentElement.scrollWidth") > 377: fail("mobile map page scrolls sideways")
    for sel_ in ('button[aria-label="Zoom in"]', 'button[aria-label="Zoom out"]', 'button[aria-label="Reset view"]', "input.map-search"):
        bb = tp.locator(sel_).bounding_box()
        if bb["height"] < 43.5 or bb["width"] < 43.5: fail(f"touch target too small on phone: {sel_} {bb}")
    tctx.close()
    # ---- Map Explorer: dataset separation, time steps over published values only, animation, indicators, compare
    ap = ctx.new_page(); aerrs = []; ap.on("pageerror", lambda x: aerrs.append(str(x))); ap.on("console", lambda m: aerrs.append(m.text) if m.type == "error" else None)
    ap.goto(URL + "map-explorer.html", wait_until="networkidle"); ap.wait_for_selector(".map-stage .counties path"); ap.wait_for_timeout(1200)
    # plain-language colour key (Map Explorer): words for low/middle/high, scale type, scope and a technical note
    ktxt = ap.locator(".map-key").text_content()
    for need in ("What the colours mean", "Lower (", "Middle range", "Higher (", "5th to 95th percentile", "every period", "Grey means no published value"):
        if need not in ktxt: fail(f"Map Explorer colour key missing: {need}")
    if ap.locator(".map-key details summary").count() != 1: fail("Map Explorer key lacks the expandable technical note")
    if "percentile of all periods" in ap.locator(".map-stage svg").text_content(): fail("old jargon legend text still on the map")
    pla = ap.locator(".map-key .plain").text_content()
    for need in ("What am I looking at?", "Main finding", "Why it matters"):
        if need not in pla: fail(f"Map Explorer plain-English block missing: {need}")
    fam = ap.locator('select[aria-label="Dataset"]'); opts_ = fam.locator("option").all_inner_texts(); report["interactions"]["atlas_datasets"] = opts_
    if len(opts_) != 6: fail(f"expected 6 separate datasets, got {opts_}")
    for need in ("2000\u20132010", "2010\u20132020", "2020\u20132025", "ACS", "1990\u20132000", "2001\u20132025"):
        if not any(need in o for o in opts_): fail(f"dataset list missing {need}")
    slider = ap.locator("input.atlas-slider"); stepn = lambda: ap.evaluate("window.__atlas.state.step")
    if slider.get_attribute("max") != "24" or slider.get_attribute("min") != "0": fail("QCEW slider should offer exactly the 25 published years")
    labels = lambda: ap.evaluate("window.__atlas.state.fam.steps.map(s => s.label)")
    if labels()[0] != "2001" or labels()[-1] != "2025": fail("QCEW steps are not 2001-2025")
    # the map recolours when the slider moves
    fills = lambda: ap.evaluate("[...document.querySelectorAll('.map-stage .counties path')].slice(400, 460).map(p => p.getAttribute('fill')).join()")
    f_end = fills(); slider.fill("0"); ap.wait_for_timeout(500)
    if fills() == f_end and ap.locator(".atlas-step").inner_text() != "2001": fail("moving the slider did not change the map")
    if ap.locator(".atlas-step").inner_text() != "2001": fail("slider label did not follow the step")
    # animation: plays forward one published step at a time, then stops at the end (never loops or skips)
    ap.select_option('select[aria-label="Animation speed"]', "350"); ap.locator('button[aria-pressed]').first.click(); ap.wait_for_timeout(1200)
    mid = stepn()
    if not (1 <= mid < 24): fail(f"animation did not advance (step {mid})")
    ap.locator('button[aria-pressed]').first.click(); ap.wait_for_timeout(500); held = stepn(); ap.wait_for_timeout(900)
    if stepn() != held: fail("Pause did not stop the animation")
    ap.locator('button[aria-pressed]').first.click(); ap.wait_for_function("window.__atlas.state.step === 24", timeout=20000); ap.wait_for_timeout(1200)
    if stepn() != 24 or ap.locator('button[aria-pressed]').first.get_attribute("aria-pressed") != "false": fail("animation did not stop at the last published period")
    # population: each vintage is its own dataset with its own steps; no 2000-2025 chaining
    steps_by = {}
    for label_ in [o for o in opts_ if "Population" in o]:
        fam.select_option(label=label_); ap.wait_for_timeout(500); steps_by[label_] = labels()
    report["interactions"]["atlas_population_steps"] = {k[:30]: len(v) for k, v in steps_by.items()}
    if sorted(len(v) for v in steps_by.values()) != [7, 11, 12]: fail(f"population segments have unexpected step counts {steps_by}")
    if any(("2000" in v[0]) and ("2025" in v[-1]) for v in steps_by.values()): fail("a population dataset spans 2000-2025")
    # change indicators: base year selector, the slider starts after the base, and a missing value is never filled
    fam.select_option(index=0); ap.wait_for_timeout(400); ap.select_option('select[aria-label="Indicator"]', "emp_chg"); ap.wait_for_timeout(500)
    if not ap.locator('select[aria-label="Base year for change"]').is_visible(): fail("base-year selector missing for a change indicator")
    ap.select_option('select[aria-label="Base year for change"]', "10"); ap.wait_for_timeout(500)
    if int(slider.get_attribute("min")) != 11 or stepn() < 11: fail("slider offers periods at or before the base year for a change indicator")
    # real dollars only where meaningful
    ap.select_option('select[aria-label="Indicator"]', "wpj"); ap.wait_for_timeout(400)
    if not ap.locator("label:has-text('Real dollars')").is_visible(): fail("real-dollar option missing for wages")
    ap.select_option('select[aria-label="Indicator"]', "emp"); ap.wait_for_timeout(300)
    if ap.locator("label:has-text('Real dollars')").is_visible(): fail("real-dollar option must not appear for job counts")
    # selection panel and comparison (limit of four)
    q2 = ap.locator("input.map-search")
    for name in ("harris cou", "cook cou", "los angeles", "maricopa", "king cou"):
        q2.fill(name); ap.wait_for_selector(".map-suggest li"); q2.press("Enter"); ap.wait_for_timeout(900)
        btn_ = ap.locator("#atlas-county button:has-text('Add to comparison'), #atlas-county button:has-text('Comparison full')").first
        if "full" in btn_.inner_text() or btn_.is_disabled():
            report["interactions"]["atlas_compare_limit"] = btn_.inner_text(); break
        btn_.click(); ap.wait_for_timeout(300)
    if ap.locator("#atlas-compare .atlas-chip").count() != 4: fail(f"comparison should hold exactly four counties, holds {ap.locator('#atlas-compare .atlas-chip').count()}")
    if ap.locator("#atlas-compare svg path[stroke-dasharray]").count() < 1: fail("median reference line missing from the comparison chart")
    if "cmp=" not in ap.url: fail("comparison not recorded in the URL")
    ctxt = ap.inner_text("#atlas-compare")
    for need in ("What the comparison shows", "is highest", "median county", "Descriptive only"):
        if need not in ctxt: fail(f"comparison explanation missing: {need}")
    ptx = ap.inner_text("#atlas-county")
    for need in ("What this measures", "How this county compares", "Rank:"):
        if need not in ptx: fail(f"county panel missing: {need}")
    ap.locator("#atlas-compare .atlas-chip button").first.click(); ap.wait_for_timeout(300)
    if ap.locator("#atlas-compare .atlas-chip").count() != 3: fail("could not remove a county from the comparison")
    ptxt = ap.inner_text("#atlas-county") + ap.inner_text("#atlas-compare")
    if any(w in ptxt.split() for w in ("null", "undefined", "NaN")): fail("Map Explorer panels contain a stray null/undefined/NaN")
    if aerrs: fail(f"Map Explorer errors {aerrs[:3]}")
    # a shared link restores the view
    ap.goto("about:blank"); ap.goto(URL + "map-explorer.html#set=pop-v2025&ind=pop_chg&t=4&base=1&county=48201", wait_until="networkidle"); ap.wait_for_selector(".map-stage .counties path"); ap.wait_for_timeout(1500)
    s_ = ap.evaluate("({f: window.__atlas.state.fam.id, i: window.__atlas.state.ind.key, t: window.__atlas.state.step, b: window.__atlas.state.base, c: window.__atlas.state.sel})")
    if s_ != {"f": "pop-v2025", "i": "pop_chg", "t": 4, "b": 1, "c": "48201"}: fail(f"shared link did not restore the view: {s_}")
    body_ = ap.inner_text("main")
    for need in ("Counties only", "never bridged", "Nothing is filled in"):
        if need not in body_ and need.replace("never bridged", "never bridged") not in body_: fail(f"Map Explorer missing statement: {need}")
    ap.goto("about:blank"); ap.goto(URL + "map-explorer.html#set=acs&ind=med_income&t=3&county=13121", wait_until="networkidle"); ap.wait_for_selector(".map-stage .counties path"); ap.wait_for_timeout(1200)
    pt = ap.inner_text("#atlas-county")
    for need in ("Compared with the state and the U.S.", "Georgia median", "United States median", "not averages of counties", "2020-2024"):
        if need not in pt: fail(f"ACS state/U.S. comparison missing: {need}")
    if "have not been added" in pt: fail("stale 'not added yet' text still shown")
    if "null" in ap.inner_text(".map-card"): fail("Map Explorer county card shows stray 'null' text")
    ap.wait_for_selector(".ctx-notes", state="attached", timeout=5000)
    if ap.locator(".ctx-notes .ctx-note").count() < 2: fail("county panel is missing the background notes")
    if "not specific to the selected place" not in ap.locator(".ctx-notes").first.text_content(): fail("panel notes lack the general-background statement")
    ap.goto("about:blank"); ap.goto(URL + "sources.html", wait_until="networkidle"); ap.wait_for_selector("#background-notes .ctx-note", timeout=5000)
    if ap.locator("#background-notes .ctx-note a").count() < 12: fail("Sources page is missing note links")
    ap.goto("about:blank"); ap.goto(URL + "chapters/housing-affordability.html", wait_until="networkidle"); ap.wait_for_selector(".ctx-notes .ctx-note", timeout=5000)
    ap.goto("about:blank"); ap.goto(URL + "map-explorer.html#set=pop-v2025&ind=pop_chg&t=4&base=1&county=48201", wait_until="networkidle"); ap.wait_for_selector(".map-stage .counties path"); ap.wait_for_timeout(1000)
    # ---- full screen, image export and CSV export
    ap.goto("about:blank"); ap.goto(URL + "map-explorer.html", wait_until="networkidle"); ap.wait_for_selector(".map-stage .counties path"); ap.wait_for_timeout(1000)
    ap.locator('button:has-text("Full screen")').click(); ap.wait_for_timeout(400)
    if not ap.locator(".map-wrap.map-full").count(): fail("Full screen did not open")
    if ap.locator(".map-wrap.map-full .map-stage").bounding_box()["height"] < 300: fail("full-screen map area is too small")
    ap.keyboard.press("Escape"); ap.wait_for_timeout(300)
    if ap.locator(".map-wrap.map-full").count() or ap.evaluate("document.body.classList.contains('map-lock')"): fail("Escape did not leave full screen")
    with ap.expect_download(timeout=20000) as dl:
        ap.locator('button:has-text("Save image")').click()
    png = Path(dl.value.path()).read_bytes(); report["interactions"]["atlas_png_bytes"] = len(png)
    if png[:8] != b"\x89PNG\r\n\x1a\n" or len(png) < 20000: fail("Save image did not produce a PNG")
    with ap.expect_download(timeout=20000) as dl2:
        ap.locator('button:has-text("Download this view")').click()
    import csv as _csv, io as _io
    txt = Path(dl2.value.path()).read_text(encoding="utf-8-sig"); rows_ = list(_csv.DictReader(_io.StringIO(txt)))
    hist = json.loads((ROOT / "docs/data/history.json").read_text())
    harris = next(r for r in rows_ if r["fips"] == "48201")
    if float(harris["value"]) != hist["emp_headline"]["values"]["48201"][-1] or harris["period"] != "2025": fail(f"CSV value for Harris does not equal the published 2025 value: {harris}")
    n_blank = sum(1 for r in rows_ if r["value"] == ""); n_have = sum(1 for r in rows_ if r["value"] != "")
    want_have = sum(1 for r in rows_ if hist["emp_headline"]["values"].get(r["fips"]) and hist["emp_headline"]["values"][r["fips"]][-1] is not None)
    if len(rows_) != 3144 or n_have != want_have: fail(f"CSV rows/values do not match the published data ({len(rows_)} rows, {n_have} values, expected {want_have})")
    if any(r["value"] != "" and r["fips"] not in hist["emp_headline"]["values"] for r in rows_): fail("CSV contains a value for a county with no published series")
    report["interactions"]["atlas_csv"] = {"rows": len(rows_), "with_value": n_have, "blank": n_blank}
    ap.close()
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
    cream = pg.locator('svg path[fill="#F1ECDD"]').count(); report["interactions"]["not_significant_counties_on_map"] = cream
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

    # ---- redesign checks, both colour schemes: PNG export background, tooltips, stacked reference tables on phones
    import re as _re
    def _lum(c): f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4; r, g_, b_ = [f(x / 255) for x in c]; return .2126 * r + .7152 * g_ + .0722 * b_
    def _cr(a, b2): x, y = _lum(a), _lum(b2); return (max(x, y) + .05) / (min(x, y) + .05)
    for scheme, want_bg in (("light", (247, 243, 234)), ("dark", (22, 19, 15))):
        sc = b.new_context(viewport={"width": 1280, "height": 900}, color_scheme=scheme, accept_downloads=True); route_cdn(sc); sp = sc.new_page()
        sp.goto(URL + "map-explorer.html", wait_until="networkidle"); sp.wait_for_selector(".map-stage .counties path"); sp.wait_for_timeout(800)
        with sp.expect_download() as dl: sp.get_by_role("button", name="Save the current map view as an image").click()
        png = ROOT / f"audit/_tmp_export_{scheme}.png"; dl.value.save_as(str(png))
        try:
            from PIL import Image
            px = Image.open(png).convert("RGB").getpixel((3, 3))
            if px != want_bg: fail(f"{scheme}: PNG export background {px} != {want_bg}")
        except ImportError: report["interactions"]["png_check"] = "PIL missing; background not checked"
        png.unlink(missing_ok=True)
        sp.locator(".map-stage .counties path").nth(1500).hover(force=True); sp.wait_for_timeout(300)
        t = sp.evaluate("(() => { const e = document.getElementById('tip'), s = getComputedStyle(e); return [s.display, s.backgroundColor, s.color, e.innerText]; })()")
        if t[0] == "none" or not t[3].strip(): fail(f"{scheme}: map tooltip not shown")
        elif _cr([int(v) for v in _re.findall(r"\d+", t[1])[:3]], [int(v) for v in _re.findall(r"\d+", t[2])[:3]]) < 7: fail(f"{scheme}: map tooltip contrast below 7:1")
        sp.goto(URL + "history.html", wait_until="networkidle"); sp.wait_for_timeout(1500)
        sp.locator("svg circle").first.hover(force=True); sp.wait_for_timeout(300)
        if sp.evaluate("getComputedStyle(document.getElementById('tip')).display") == "none": fail(f"{scheme}: chart tooltip not shown")
        sc.close()
        pc = b.new_context(viewport={"width": 375, "height": 800}, color_scheme=scheme); route_cdn(pc); pp = pc.new_page()
        pp.goto(URL + "methodology.html", wait_until="networkidle"); pp.wait_for_timeout(1200)
        if pp.locator("table.stack[data-nostack], table.stack").count() < 2: fail(f"{scheme}: methodology tables not stacked on phone")
        if pp.locator("table.stack td[data-label]").count() < 6: fail(f"{scheme}: stacked cells lack column labels")
        if pp.evaluate("document.documentElement.scrollWidth") > 377: fail(f"{scheme}: methodology page scrolls sideways on phone")
        pc.close()

    b.close()
(ROOT / "audit").mkdir(exist_ok=True)
(ROOT / "audit/browser_smoke.json").write_text(json.dumps(report, indent=1))
print("browser smoke:", "FAILED" if report["failures"] else "passed"); sys.exit(1 if report["failures"] else 0)
