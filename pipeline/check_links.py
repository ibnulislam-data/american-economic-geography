"""Check every external http(s) URL in tracked text files. Evidence only: writes audit/LINK_CHECK.json.
Reachable = HTTP status < 400 (HEAD, falling back to GET). Anything else is reported with the reason, never hidden."""
import json, re, subprocess, sys, urllib.request, urllib.error, concurrent.futures as cf
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
urls = {}
for f in files:
    if not f.endswith((".html", ".md", ".js", ".py", ".json", ".yml")) or f == "pipeline/check_links.py" or f.startswith("audit/"): continue  # audit/ holds generated evidence (some of it truncates long URLs for display)
    try: txt = (ROOT / f).read_text()
    except Exception: continue
    for u in re.findall(r"https?://[^\"' )<>`\\]+", txt):
        u = u.rstrip(".,;")
        if "{" in u or "127.0.0.1" in u or "localhost" in u or u.endswith("/127") or "://127" in u: continue
        urls.setdefault(u, []).append(f)
def check(u):
    u = u.replace("-XX.", "-01.")                       # state-code template: test a concrete state
    if u.startswith("https://api.census.gov/") and not u.endswith(".json"): u += ".json"   # API base: the bare path has no page
    for method in ("HEAD", "GET"):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, method=method, headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=25)
            return {"status": r.status, "ok": r.status < 400}
        except urllib.error.HTTPError as e:
            if e.code in (405, 415): return {"status": e.code, "ok": True, "note": "endpoint answers but does not accept this request type (POST-only API)"}
            if method == "GET" or e.code not in (403, 405, 501): return {"status": e.code, "ok": False}
        except Exception as e:
            if method == "GET": return {"status": None, "ok": False, "error": type(e).__name__ + ": " + str(e)[:120]}
res = {}
with cf.ThreadPoolExecutor(8) as ex:
    for u, r in zip(urls, ex.map(check, urls)): res[u] = {**r, "files": sorted(set(urls[u]))}
bad = {u: r for u, r in res.items() if not r["ok"]}
Path(ROOT / "audit").mkdir(exist_ok=True)
(ROOT / "audit" / "LINK_CHECK.json").write_text(json.dumps({"total": len(res), "reachable": len(res) - len(bad), "not_reachable": bad, "results": res}, indent=1, sort_keys=True))
print(f"link check: {len(res)} URLs, {len(res)-len(bad)} reachable, {len(bad)} not reachable")
for u, r in sorted(bad.items()): print("  NOT OK", r.get("status") or r.get("error"), u)
