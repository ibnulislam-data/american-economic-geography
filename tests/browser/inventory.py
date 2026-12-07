# Counts what is actually rendered on each page (real DOM, default state, real CDNs): map panels, charts, bar lists, tables, controls and
# the number of views each map selector offers. Writes audit/VISUALIZATION_INVENTORY.json. Nothing here is an estimate.
import functools, http.server, threading, glob, os, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; DOCS = ROOT / "docs"
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(DOCS))); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
pages = [os.path.relpath(p, DOCS) for p in sorted(glob.glob(str(DOCS / "*.html")) + glob.glob(str(DOCS / "chapters/*.html")))]
JS = """()=>{
 const svgs=[...document.querySelectorAll('main svg')];
 const maps=svgs.filter(s=>s.querySelectorAll('path').length>=1000);
 const charts=svgs.filter(s=>s.querySelectorAll('path').length<1000);
 const sel=[...document.querySelectorAll('main select')].map(s=>({label:s.getAttribute('aria-label')||'',options:s.options.length}));
 const radios=new Set([...document.querySelectorAll('main input[type=radio]')].map(r=>r.name));
 return {map_panels:maps.length, charts:charts.length, chart_kinds:[...new Set(charts.map(s=>s.getAttribute('class')||(s.querySelector('circle')?'scatter':'chart')))],
  bar_lists:document.querySelectorAll('main .bars').length, tables:document.querySelectorAll('main table').length, selects:sel,
  map_views:sel.filter(s=>/map variable/i.test(s.label)).reduce((a,s)=>a+s.options,0),
  radio_groups:[...radios], checkboxes:document.querySelectorAll('main input[type=checkbox]').length,
  search_inputs:document.querySelectorAll('main input[type=search]').length}}"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={"width": 1200, "height": 900})
    for pg_ in pages:
        pg = c.new_page(); pg.goto(f"http://127.0.0.1:{port}/{pg_}", wait_until="networkidle"); pg.wait_for_timeout(2500)
        out[pg_] = pg.evaluate(JS); pg.close()
    b.close()
# the basis (nominal/real) and weighting radios live in the shared header block on the pages that show them; counted per page above
tot = lambda k: sum(v[k] for v in out.values())
out["_totals"] = {"pages": len(pages), "map_panels": tot("map_panels"), "charts": tot("charts"), "bar_lists": tot("bar_lists"), "tables": tot("tables"),
                  "map_views_selectable": tot("map_views"), "selects": sum(len(v["selects"]) for k, v in out.items() if k != "_totals"), "checkboxes": tot("checkboxes"), "search_inputs": tot("search_inputs")}
(ROOT / "audit").mkdir(exist_ok=True); (ROOT / "audit" / "VISUALIZATION_INVENTORY.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out["_totals"]))
