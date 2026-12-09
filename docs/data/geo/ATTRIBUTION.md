# County and state boundaries

`counties-10m.json` is the TopoJSON file `counties-10m.json` from the npm package **us-atlas 3.0.1**
(https://github.com/topojson/us-atlas), unmodified. Its packaging code and files are released under the ISC licence
(`LICENSE-us-atlas.txt`). The package states that it redistributes the U.S. Census Bureau's cartographic boundary
shapefiles, **2017 edition**, at 1:10,000,000 generalisation. Census Bureau boundary data are U.S. Government works.

What this means for the maps (details in `audit/GEOMETRY_AUDIT.json`):
- The boundaries are from 2017; the data are 2000-2025. Where a county's boundary or code changed, the data table, not the
  shape, is authoritative, and such counties are flagged in the history data (`status`).
- Alaska's Chugach (02063) and Copper River (02066) census areas, created in 2019, and Connecticut's nine planning regions
  (09110-09190) have data but no shape in this file. They are listed as unmapped; nothing is drawn or estimated for them.
- The file also holds counties of the territories and Connecticut's eight former counties, none of which has data in this
  project. They are not drawn.
- At 1:10,000,000 the outlines are generalised: fine for county-level reading, visibly coarse at very high zoom.
