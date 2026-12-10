/* Interactive county map component: zoom and pan, county and state search, hover and tap selection, keyboard control.
 * Original code on D3 v7 (ISC) and topojson-client (ISC); boundaries from docs/data/geo (see ATTRIBUTION.md).
 * It draws whatever colours it is given. It never computes, fills or smooths data values. */
(function () {
  "use strict";
  const MC = window.MapCore, TH = window.Theme.cur(), W = 960, H = 650, KMAX = 24;
  let topoP;
  /* Boundaries are served from this site (vendored, checksummed), not from a CDN. */
  const loadTopo = base => topoP || (topoP = fetch(base + "data/geo/counties-10m.json").then(r => { if (!r.ok) throw new Error("geometry"); return r.json(); }));
  const el = (tag, attrs, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) { if (k === "class") e.className = v; else if (k === "html") e.innerHTML = v; else e.setAttribute(k, v); } kids.flat().forEach(k => k != null && e.append(k.nodeType ? k : document.createTextNode(k))); return e; };
  const reduced = () => window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* create(host, {base, rows, onTip, onTipHide, cardHtml, onSelect, share, hash}) -> controller */
  async function create(host, o) {
    const topo = await loadTopo(o.base);
    const feats = topojson.feature(topo, topo.objects.counties).features.filter(f => MC.isMapped(f.id));
    const stateFeats = topojson.feature(topo, topo.objects.states).features.filter(f => MC.isMapped(f.id + "000"));
    const by = new Map(o.rows.map(r => [r.fips, r])), shape = new Map(feats.map(f => [String(f.id).padStart(5, "0"), f]));
    const path = d3.geoPath(d3.geoAlbersUsa().scale(1150).translate([480, 272]));
    const mapped = new Set(shape.keys());
    let sel = null, colorOf = () => TH.nofill, describe = () => "", cur = d3.zoomIdentity;

    /* ---- structure ---- */
    const uid = "m" + Math.random().toString(36).slice(2, 7);
    const input = el("input", { type: "text", class: "map-search", placeholder: "Find a county or state…", "aria-label": "Find a county or state on this map", role: "combobox", "aria-expanded": "false", "aria-controls": uid + "-list", "aria-autocomplete": "list", autocomplete: "off" });
    const list = el("ul", { class: "map-suggest", id: uid + "-list", role: "listbox", hidden: "" });
    const btn = (label, text, cls) => el("button", { type: "button", class: "mapbtn " + (cls || ""), "aria-label": label, title: label }, text);
    const zin = btn("Zoom in", "+"), zout = btn("Zoom out", "−"), reset = btn("Reset view", "Reset", "wide");
    const stBtn = btn("Show or hide state abbreviations", "State names", "wide"), fsBtn = btn("Show the map full screen", "Full screen", "wide"), pngBtn = btn("Save the current map view as an image", "Save image", "wide"); fsBtn.setAttribute("aria-pressed", "false"); stBtn.setAttribute("aria-pressed", "true");
    const hint = el("p", { class: "map-hint", "aria-live": "polite" }, "Drag to pan. Pinch, or hold Ctrl or ⌘ and scroll, to zoom. Or use the buttons, or the arrow keys, + and − when the map is focused.");
    const readout = el("div", { class: "map-card", role: "status", "aria-live": "polite" });
    const tools = el("div", { class: "map-tools" }, el("div", { class: "map-find" }, input, list), el("div", { class: "map-zoom", role: "group", "aria-label": "Map controls" }, zin, zout, reset, stBtn, fsBtn, pngBtn));
    const svgN = el("div", { class: "map-stage", tabindex: "0", role: "group", "aria-label": "Interactive county map. Arrow keys pan, plus and minus zoom, 0 resets. Use the search box above to select a county by name." });
    host.replaceChildren(tools, svgN, hint, readout);

    const svg = d3.select(svgN).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img").attr("preserveAspectRatio", "xMidYMid meet");
    /* Missing values: a flat tone in light mode; a diagonal hatch in dark mode, so "no published value" can never be mistaken for a dark "no change" county. */
    const hatchId = uid + "-hatch";
    svg.append("defs").append("pattern").attr("id", hatchId).attr("width", 4).attr("height", 4).attr("patternUnits", "userSpaceOnUse").attr("patternTransform", "rotate(45)").html(`<rect width="4" height="4" fill="${TH.nofill}"/><line x1="0" y1="0" x2="0" y2="4" stroke="#857C69" stroke-width="1"/>`);
    const fillOf = c => (TH.name === "dark" && (c == null || c === TH.nofill)) ? `url(#${hatchId})` : (c == null ? TH.nofill : c);
    const layer = svg.append("g").attr("class", "zl");
    const cg = layer.append("g").attr("class", "counties");
    const paths = cg.selectAll("path").data(feats).join("path").attr("d", path).attr("data-fips", d => String(d.id).padStart(5, "0"));
    layer.append("path").attr("class", "mesh").attr("d", path(topojson.mesh(topo, topo.objects.states, (a, b) => a !== b)));
    /* state abbreviations: placed at each state's centre, shown only where the state is large enough on screen, never block clicks */
    const slab = layer.append("g").attr("class", "statelabels").attr("aria-hidden", "true");
    const sl = stateFeats.map(f => { const b = path.bounds(f), ab = MC.STATE_ABBR[String(f.id).padStart(2, "0")]; return ab ? { ab, c: path.centroid(f), w: b[1][0] - b[0][0], h: b[1][1] - b[0][1] } : null; }).filter(Boolean);
    slab.selectAll("text").data(sl).join("text").attr("x", d => d.c[0]).attr("y", d => d.c[1]).attr("text-anchor", "middle").attr("dominant-baseline", "central").text(d => d.ab)
      .style("fill", TH.label).style("font", "700 10px sans-serif").style("stroke", TH.labelHalo).style("paint-order", "stroke").style("pointer-events", "none").style("opacity", ".82");
    let labelsOn = true;
    const drawLabels = () => { const k = cur.k; slab.attr("display", labelsOn ? null : "none");
      slab.selectAll("text").attr("display", d => MC.labelFits(d.w, d.h, k) ? null : "none").style("font-size", 10 / k + "px").style("stroke-width", 2.4 / k + "px"); };
    const hov = layer.append("path").attr("class", "hover"), selP = layer.append("path").attr("class", "selected");
    const lg = svg.append("g").attr("class", "legend");

    /* ---- zoom and pan ---- */
    const zoom = d3.zoom().scaleExtent([1, KMAX]).translateExtent([[0, 0], [W, H]]).extent([[0, 0], [W, H]])
      .filter(ev => ev.type === "wheel" ? (ev.ctrlKey || ev.metaKey) : ev.touches ? ev.touches.length >= 2 : !ev.button && ev.type !== "dblclick")
      .on("zoom", ev => { cur = ev.transform; layer.attr("transform", cur); svg.classed("zoomed", cur.k >= 2.2); drawLabels(); zin.disabled = cur.k >= KMAX - 1e-6; zout.disabled = cur.k <= 1 + 1e-6; reset.disabled = cur.k === 1 && cur.x === 0 && cur.y === 0; });
    svg.call(zoom).on("dblclick.zoom", null); drawLabels();
    stBtn.addEventListener("click", () => { labelsOn = !labelsOn; stBtn.setAttribute("aria-pressed", String(labelsOn)); drawLabels(); });
    let flash; svgN.addEventListener("wheel", ev => { if (!(ev.ctrlKey || ev.metaKey)) { hint.classList.add("flash"); clearTimeout(flash); flash = setTimeout(() => hint.classList.remove("flash"), 1800); } }, { passive: true });
    const go = (tr, ms) => (reduced() || !ms ? svg.call(zoom.transform, tr) : svg.transition().duration(ms).call(zoom.transform, tr));
    const toTr = t => d3.zoomIdentity.translate(t.x, t.y).scale(t.k);
    const zoomBy = f => (reduced() ? svg.call(zoom.scaleBy, f, [W / 2, H / 2]) : svg.transition().duration(220).call(zoom.scaleBy, f, [W / 2, H / 2]));
    zin.addEventListener("click", () => zoomBy(1.7)); zout.addEventListener("click", () => zoomBy(1 / 1.7)); reset.addEventListener("click", () => go(d3.zoomIdentity, 350));
    svgN.addEventListener("keydown", ev => {
      const step = 60 / cur.k * 1; const k = ev.key;
      if (k === "+" || k === "=") { zoomBy(1.7); ev.preventDefault(); } else if (k === "-" || k === "_") { zoomBy(1 / 1.7); ev.preventDefault(); } else if (k === "0") { go(d3.zoomIdentity, 250); ev.preventDefault(); }
      else if (k === "ArrowLeft") { svg.call(zoom.translateBy, step, 0); ev.preventDefault(); } else if (k === "ArrowRight") { svg.call(zoom.translateBy, -step, 0); ev.preventDefault(); }
      else if (k === "ArrowUp") { svg.call(zoom.translateBy, 0, step); ev.preventDefault(); } else if (k === "ArrowDown") { svg.call(zoom.translateBy, 0, -step); ev.preventDefault(); }
    });
    reset.disabled = true; zout.disabled = true;

    /* ---- hover, tap and selection ---- */
    const rowOf = d => by.get(String(d.id).padStart(5, "0"));
    paths.on("pointermove", (ev, d) => { if (ev.pointerType === "touch") return; hov.attr("d", path(d)); o.onTip(ev, rowOf(d), d); })
      .on("pointerleave", () => { hov.attr("d", null); o.onTipHide(); })
      .on("click", (ev, d) => select(String(d.id).padStart(5, "0"), { zoom: false }));
    function select(fips, opt) {
      opt = opt || {}; sel = fips && by.has(fips) || (fips && shape.has(fips)) ? fips : null;
      const f = sel && shape.get(sel); selP.attr("d", f ? path(f) : null);
      const r = sel && by.get(sel);
      if (!sel) readout.replaceChildren(); else readout.replaceChildren(...[el("div", { class: "map-card-body", html: r ? o.cardHtml(r) : `<b>${sel}</b><br>No data row for this county.` }), r && o.cardNode ? o.cardNode(r) : null,
        el("button", { type: "button", class: "mapbtn wide", "aria-label": "Clear the selected county" }, "Clear selection")].filter(Boolean));
      const cb = readout.querySelector("button"); if (cb) cb.addEventListener("click", () => select(null));
      if (f && opt.zoom) go(toTr(MC.fitTransform(path.bounds(f), W, H, 0.5, 1, 9)), 650);
      if (o.share && o.hash) o.hash.set("county", sel);
      if (r && o.onSelect && !opt.silent) o.onSelect(r);
      o.onSelectChange && o.onSelectChange(sel);
    }

    /* ---- search (counties and states) ---- */
    let hits = [], active = -1;
    const stIdx = stateFeats.map(f => ({ id: f.id, name: f.properties.name }));
    const closeList = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; };
    const choose = h => {
      closeList(); input.value = h.label;
      if (h.kind === "state") { const f = stateFeats.find(s => s.id === h.id); if (f) go(toTr(MC.fitTransform(path.bounds(f), W, H, 0.1, 1, 12)), 650); hint.textContent = h.label + ": showing the state. Click a county to select it."; }
      else if (!shape.has(h.id)) { select(h.id, { zoom: false }); readout.prepend(el("p", { class: "note" }, "This county has data but no shape in the map's 2017 boundary file (a county created or regrouped since), so it cannot be drawn. Its values are in the profile and tables.")); }
      else select(h.id, { zoom: true });
    };
    const renderList = () => {
      hits = MC.searchPlaces(o.rows, input.value, 8, stIdx, mapped);
      list.replaceChildren(...hits.map((h, i) => el("li", { role: "option", id: uid + "-o" + i, "aria-selected": "false" }, h.label + (h.kind === "state" ? " (state)" : h.mapped === false ? " (no map shape)" : ""))));
      list.hidden = !hits.length; input.setAttribute("aria-expanded", String(!!hits.length)); active = -1;
      [...list.children].forEach((li, i) => li.addEventListener("pointerdown", e => { e.preventDefault(); choose(hits[i]); }));
    };
    const mark = i => { active = i; [...list.children].forEach((li, j) => li.setAttribute("aria-selected", String(j === i))); if (i >= 0) input.setAttribute("aria-activedescendant", uid + "-o" + i); else input.removeAttribute("aria-activedescendant"); };
    input.addEventListener("input", renderList);
    input.addEventListener("keydown", ev => {
      if (ev.key === "ArrowDown") { if (hits.length) mark((active + 1) % hits.length); ev.preventDefault(); } else if (ev.key === "ArrowUp") { if (hits.length) mark((active - 1 + hits.length) % hits.length); ev.preventDefault(); }
      else if (ev.key === "Enter") { const h = hits[active >= 0 ? active : 0]; if (h) { choose(h); ev.preventDefault(); } } else if (ev.key === "Escape") { closeList(); }
    });
    input.addEventListener("blur", () => setTimeout(closeList, 120));

    /* ---- full screen (a large working area on phones) ---- */
    const setFull = on => { host.classList.toggle("map-full", on); document.body.classList.toggle("map-lock", on); fsBtn.textContent = on ? "Exit full screen" : "Full screen"; fsBtn.setAttribute("aria-pressed", String(on)); fsBtn.setAttribute("aria-label", on ? "Leave full screen" : "Show the map full screen"); if (on) svgN.focus(); else fsBtn.focus(); };
    fsBtn.addEventListener("click", () => setFull(!host.classList.contains("map-full")));
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && host.classList.contains("map-full") && list.hidden) setFull(false); });

    /* ---- save the current view as a PNG: title, map as zoomed, legend, source line (drawn from what is on screen, nothing re-computed) ---- */
    async function exportPNG() {
      const NS = "http://www.w3.org/2000/svg", clone = svg.node().cloneNode(true); clone.setAttribute("xmlns", NS); clone.querySelectorAll(".hover").forEach(e => e.remove());
      const css = document.createElementNS(NS, "style"); css.textContent = `.counties path{stroke:${TH.countyEdge};stroke-width:.3px;stroke-opacity:${cur.k >= 2.2 ? 0.8 : 0}}.mesh{fill:none;stroke:${TH.boundary};stroke-opacity:.55;stroke-width:.9px}.selected{fill:none;stroke:#e8590c;stroke-width:2.6px}.legend text{fill:${TH.fg};font-family:sans-serif}`;
      clone.insertBefore(css, clone.firstChild); const bg = document.createElementNS(NS, "rect"); bg.setAttribute("width", W); bg.setAttribute("height", H); bg.setAttribute("fill", TH.bg); clone.insertBefore(bg, css.nextSibling);
      clone.setAttribute("width", W); clone.setAttribute("height", H);
      const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml;charset=utf-8" }));
      const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => rej(new Error("render")); i.src = url; });
      const credit = ((typeof o.credit === "function" ? o.credit() : o.credit) || "American Economic Geography (descriptive research; not causal). Boundaries: U.S. Census Bureau 2017 cartographic files.") + (cur.k > 1 ? "  View zoomed." : "");
      const mg = document.createElement("canvas").getContext("2d"); mg.font = "13px sans-serif"; const cl = []; { let ln = ""; credit.split(" ").forEach(w => { if (ln && mg.measureText(ln + " " + w).width > W - 40) { cl.push(ln); ln = w; } else ln = ln ? ln + " " + w : w; }); if (ln) cl.push(ln); }
      const sc = 2, top = 64, bot = 16 + 20 * cl.length, cv = document.createElement("canvas"); cv.width = W * sc; cv.height = (H + top + bot) * sc; const g = cv.getContext("2d"); g.scale(sc, sc);
      g.fillStyle = TH.bg; g.fillRect(0, 0, W, H + top + bot); g.fillStyle = TH.fg; g.font = "600 22px sans-serif";
      const words = String(describe || "County map").split(" "); let line = "", y = 30; words.forEach(w => { if (g.measureText(line + w).width > W - 40) { g.fillText(line, 20, y); line = ""; y += 26; } line += w + " "; }); g.fillText(line, 20, y);
      g.drawImage(img, 0, top); g.font = "13px sans-serif"; g.fillStyle = TH.name === "dark" ? "#B3AB9A" : "#5F5A4E";
      cl.forEach((t, i) => g.fillText(t, 20, H + top + 22 + 20 * i));
      URL.revokeObjectURL(url);
      return new Promise(res => cv.toBlob(res, "image/png"));
    }
    pngBtn.addEventListener("click", async () => {
      try { const b = await exportPNG(), a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = (String(describe || "map").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 70) || "map") + ".png"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
      catch (e) { hint.textContent = "The image could not be created in this browser."; }
    });

    /* ---- public controller ---- */
    function update(u) {
      colorOf = u.colorOf; describe = u.label || "";
      paths.attr("fill", d => fillOf(colorOf(rowOf(d))));
      svg.attr("aria-label", u.label + ". Interactive: zoom and pan, hover or tap a county for its value.");
      lg.selectAll("*").remove(); if (u.legend) u.legend(lg);
      if (sel) select(sel, { silent: true });    /* refresh the card for the new indicator */
    }
    const initial = o.share && o.hash ? MC.validFips(o.hash.get("county")) : null;
    if (initial) setTimeout(() => select(initial, { zoom: true, silent: true }), 0);
    return { update, exportPNG, select, zoomTo: (fips) => select(fips, { zoom: true }), svg: svg.node(), reset: () => go(d3.zoomIdentity, 0), mappedCount: feats.length };
  }
  window.AEGMap = { create };
})();
