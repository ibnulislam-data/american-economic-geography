/* Pure helpers for the interactive maps (no DOM, no D3), so they can be unit-tested in Node.
 * Nothing here estimates, fills or interpolates data: it only matches names, builds view transforms and encodes state. */
(function (root) {
  "use strict";
  /* State FIPS codes of the 50 states and DC. The vendored 2017 boundary file also holds territories, which have no data in this project. */
  const TERRITORY = new Set(["60", "66", "69", "72", "78"]);
  const isMapped = id => { const s = String(id).padStart(5, "0").slice(0, 2); return +s <= 56 && !TERRITORY.has(s); };
  const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
  const GENERIC = /\b(county|parish|borough|census area|municipality|city and borough)\b/g;

  /* Search counties and states by name. rows: [{fips, county, state}]; states: optional [{id, name}] (state shapes).
   * Returns at most `limit` hits: states first when the query names one, then counties ranked by (exact, prefix, word-prefix, contains).
   * `mapped` (optional Set of county FIPS that have a shape) marks hits that can be zoomed to. */
  function searchPlaces(rows, q, limit, states, mapped) {
    limit = limit || 8; const nq = norm(q); if (nq.length < 2) return [];
    const out = [];
    (states || []).forEach(s => { const n = norm(s.name); if (n.startsWith(nq) || n === nq) out.push({ kind: "state", label: s.name, id: s.id, rank: n === nq ? 0 : 1 }); });
    const parts = nq.split(" "), cq = norm(nq.replace(GENERIC, " "));
    const seen = new Set();
    rows.forEach(r => {
      const full = norm(r.county + " " + r.state), bare = norm(String(r.county).replace(GENERIC, " ")), st = norm(r.state);
      let rank = null;
      if (full === nq || bare === cq) rank = 2;
      else if (bare.startsWith(cq) || full.startsWith(nq)) rank = 3;
      else if (bare.split(" ").some(w => w.startsWith(cq))) rank = 4;
      else if (parts.length > 1 && parts.every(p => full.includes(p))) rank = 5;
      else if (full.includes(nq)) rank = 6;
      else if (st.startsWith(nq)) rank = 7;     /* typing a state name lists its counties after the state itself */
      if (rank != null && !seen.has(r.fips)) { seen.add(r.fips); out.push({ kind: "county", label: r.county + ", " + r.state, id: r.fips, rank, pop: +r.pop_latest || 0, mapped: mapped ? mapped.has(r.fips) : true }); }
    });
    /* equal match quality: the more populous county first (so "Harris" offers Texas before Georgia), then alphabetical */
    out.sort((a, b) => a.rank - b.rank || (b.pop || 0) - (a.pop || 0) || (a.label < b.label ? -1 : a.label > b.label ? 1 : 0));
    return out.slice(0, limit);
  }

  /* Zoom transform {k, x, y} that centres a projected bounding box [[x0,y0],[x1,y1]] in a w x h view with `pad` of margin.
   * k is clamped to [kMin, kMax]; a county is never zoomed past kMax (the 1:10,000,000 outlines are coarse beyond that). */
  function fitTransform(b, w, h, pad, kMin, kMax) {
    pad = pad == null ? 0.12 : pad; kMin = kMin || 1; kMax = kMax || 24;
    const dx = Math.max(b[1][0] - b[0][0], 1e-6), dy = Math.max(b[1][1] - b[0][1], 1e-6);
    let k = Math.min(w / dx, h / dy) * (1 - pad); k = Math.max(kMin, Math.min(kMax, k));
    const cx = (b[0][0] + b[1][0]) / 2, cy = (b[0][1] + b[1][1]) / 2;
    return { k, x: w / 2 - k * cx, y: h / 2 - k * cy };
  }

  /* Hash-state helpers: other keys in the URL hash (basis, weight, sig) are preserved. */
  function hashSet(hash, key, value) { const p = new URLSearchParams(String(hash || "").replace(/^#/, "")); if (value == null || value === "") p.delete(key); else p.set(key, value); const s = p.toString(); return s ? "#" + s : ""; }
  function hashGet(hash, key) { return new URLSearchParams(String(hash || "").replace(/^#/, "")).get(key); }
  const validFips = f => /^\d{5}$/.test(String(f || "")) ? String(f) : null;

  const STATE_ABBR = { "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY" };
  /* A state label is shown only when the state is big enough on screen (map-unit width/height times the zoom factor) to hold its two letters,
   * so labels never pile up on small states or sit over the county detail of a state too small to contain them. */
  const labelFits = (w, h, k, minW, minH) => w * k >= (minW || 38) && h * k >= (minH || 22);

  const api = { STATE_ABBR, labelFits, isMapped, norm, searchPlaces, fitTransform, hashSet, hashGet, validFips };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.MapCore = api;
})(typeof window !== "undefined" ? window : globalThis);
