"""Vendor the county/state TopoJSON used by the maps and record exactly what it is.

Downloads the published npm package us-atlas@3.0.1 (ISC licence; boundaries derived from U.S. Census Bureau
cartographic boundary files, which are U.S. Government works), copies counties-10m.json and the licence/readme
into docs/data/geo/, and writes audit/GEOMETRY_AUDIT.json: checksum, size, feature counts, and the exact match
between geometry FIPS codes and the data tables (no fabricated or fuzzy matching). Runs on the GitHub runner
(the local sandbox cannot reach the npm registry)."""
import hashlib, json, shutil, subprocess, tarfile, tempfile, gzip
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PKG = "us-atlas@3.0.1"
out = ROOT / "docs" / "data" / "geo"; out.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
tgz = subprocess.run(["npm", "pack", PKG, "--silent"], cwd=tmp, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
with tarfile.open(tmp / tgz) as t: t.extractall(tmp)
pk = tmp / "package"
shutil.copy(pk / "counties-10m.json", out / "counties-10m.json")
shutil.copy(pk / "LICENSE", out / "LICENSE-us-atlas.txt")
# topojson-client (ISC): the small library that decodes the TopoJSON; vendored so maps and their tests need no CDN for it
vend = ROOT / "docs" / "assets" / "vendor"; vend.mkdir(parents=True, exist_ok=True)
tj = subprocess.run(["npm", "pack", "topojson-client@3.1.0", "--silent"], cwd=tmp, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
(tmp / "tj").mkdir(); tarfile.open(tmp / tj).extractall(tmp / "tj")
shutil.copy(tmp / "tj" / "package" / "dist" / "topojson-client.min.js", vend / "topojson-client.min.js")
shutil.copy(tmp / "tj" / "package" / "LICENSE", vend / "LICENSE-topojson-client.txt")
tj_bytes = (vend / "topojson-client.min.js").read_bytes()
meta = json.loads((pk / "package.json").read_text())
readme = (pk / "README.md").read_text()
src_lines = [l.strip() for l in readme.splitlines() if any(k in l.lower() for k in ("census", "cartographic", "shapefile", "vintage", "2017", "2018", "2019", "2020", "2021", "2022", "sources", "10m", "projection"))][:40]
topo = json.loads((out / "counties-10m.json").read_text())
cs = topo["objects"]["counties"]["geometries"]; sts = topo["objects"]["states"]["geometries"]
geo = {str(g["id"]).zfill(5) for g in cs}
data = {r["fips"] for r in json.loads((ROOT / "docs/data/counties.json").read_text())}
hist = json.loads((ROOT / "docs/data/history.json").read_text())
raw = (out / "counties-10m.json").read_bytes()
audit = {
  "package": PKG, "license": meta.get("license"), "package_repository": meta.get("repository"),
  "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "gzip_bytes": len(gzip.compress(raw, 6)),
  "topology_keys": list(topo["objects"]), "bbox": topo.get("bbox"), "transform": topo.get("transform"),
  "county_features": len(cs), "state_features": len(sts),
  "readme_source_lines": src_lines,
  "geometry_not_in_counties_json": sorted(geo - data), "counties_json_not_in_geometry": sorted(data - geo),
  "history_status_flagged_in_geometry": {k: (k in geo) for k in sorted(hist["status"])},
  "has_connecticut_planning_regions": sorted(f for f in geo | data if f.startswith("09") and int(f[2:]) >= 110),
  "connecticut_counties_in_geometry": sorted(f for f in geo if f.startswith("09")),
  "topojson_client": {"package": "topojson-client@3.1.0", "license": "ISC", "sha256": hashlib.sha256(tj_bytes).hexdigest(), "bytes": len(tj_bytes)},
  "name_property_present": any("properties" in g and g["properties"].get("name") for g in cs),
}
(ROOT / "audit").mkdir(exist_ok=True)
(ROOT / "audit" / "GEOMETRY_AUDIT.json").write_text(json.dumps(audit, indent=1))
print(json.dumps({k: (v if not isinstance(v, (list, dict)) or len(str(v)) < 300 else str(v)[:300]) for k, v in audit.items()}, indent=1))
