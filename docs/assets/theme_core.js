/* Colour themes for maps and charts (pure; no DOM except isDark). Light is the primary identity; dark is an alternative that
 * follows the device setting. A theme only chooses colours. It never changes, fills or smooths a data value.
 * Diverging ramps run from "less / lower" (clay) through the middle to "more / higher" (teal).
 * Sequential ramps: light mode goes pale sand (low) to deep plum (high); dark mode goes dark (low) to pale gold (high). */
(function (root) {
  const THEMES = {
    light: {
      name: "light",
      div: ["#A83F14", "#E9A982", "#F4EEDD", "#7DB7B2", "#0F5C63"],
      seq: ["#F6EBCB", "#E7C27A", "#C98B4A", "#8E5B3C", "#3C3A4E"],
      nofill: "#E4DED0", ns: "#F1ECDD", lines: ["#0F5C63", "#A83F14", "#3B7D23", "#7B3FA0"],
      hist: ["#A83F14", "#0F5C63", "#7B5EA7", "#B8860B"],
      typ: { "Growing, lower cost": "#2A9D8F", "Growing, higher cost": "#E9C46A", "Lagging, lower cost": "#8AB6D6", "Lagging, higher cost": "#C0504D" },
      bg: "#F7F3EA", fg: "#1E1B16", boundary: "#2A2823", countyEdge: "#FFFFFF", label: "#1B1B1B", labelHalo: "#FFFFFF"
    },
    dark: {
      name: "dark",
      div: ["#E8845A", "#A6532F", "#3D372E", "#2B706E", "#58B3AE"],
      seq: ["#3A332A", "#6B4A2E", "#B9793A", "#E7C27A", "#FBEFC9"],
      nofill: "#26231D", ns: "#332E25", lines: ["#5CC2BD", "#E8845A", "#8FCB6B", "#C79BE0"],
      hist: ["#E8845A", "#5CC2BD", "#B9A2E0", "#E5B94A"],
      typ: { "Growing, lower cost": "#58B3AE", "Growing, higher cost": "#E5B94A", "Lagging, lower cost": "#8AB6D6", "Lagging, higher cost": "#E8845A" },
      bg: "#16130F", fg: "#EFE9DC", boundary: "#16130F", countyEdge: "#16130F", label: "#EFE9DC", labelHalo: "#16130F"
    }
  };
  const isDark = () => !!(typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  const get = name => THEMES[name === "dark" ? "dark" : "light"];
  const cur = () => get(isDark() ? "dark" : "light");
  /* d3 helpers (d3 passed in so this file stays testable without it) */
  const interp = (d3, stops) => d3.piecewise(d3.interpolateRgb, stops);
  const diverging = (d3, lo, hi, t) => d3.scaleDiverging(interp(d3, (t || cur()).div)).domain([lo, 0, hi]).clamp(true);
  const sequential = (d3, lo, hi, t) => d3.scaleSequential(interp(d3, (t || cur()).seq)).domain([lo, hi]).clamp(true);
  const unit = (d3, t) => interp(d3, (t || cur()).seq);
  /* WCAG relative luminance and contrast, used by tests and the audit */
  const lum = hex => { const c = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(x => x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
  const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const api = { THEMES, isDark, get, cur, interp, diverging, sequential, unit, contrast, lum };
  root.Theme = api; if (typeof module !== "undefined") module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
