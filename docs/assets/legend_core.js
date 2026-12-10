/* Plain-language map-legend text (pure; no DOM). Used by the chapter maps and the Map Explorer so both explain colours the same way.
 * Every sentence describes what the colour scale really does (it is built from the same domain the colours use); nothing here
 * uses an average-based comparison, because the scales are not centred on an average. */
(function (root) {
  const PCT = "5th to 95th percentile";
  /* o: { mode: "seq"|"div"|"cat", log: bool, lo, hi, fmt: n => text, scopeAll: bool (range pooled over every period),
   *      lowWord, highWord (diverging ends), measure, unit, sigNote: bool } */
  function describe(o) {
    const f = o.fmt || String, mode = o.mode, dark = o.dark != null ? !!o.dark : !!(root.Theme && root.Theme.isDark());
    if (mode === "cat") return { mode, summary: "Each colour is one group (see the key). Colour is also named in the tooltip, so you do not need to tell colours apart.", scale: "", scope: "", technical: "", missing: missing(o) };
    const lo = o.lo, hi = o.hi, log = !!o.log;
    let low, mid, high, summary;
    if (mode === "div") {
      const lw = o.lowWord || "Decrease", hw = o.highWord || "Increase";
      low = `${lw} (${f(lo)} or lower)`; mid = "Little or no change (0)"; high = `${hw} (${f(hi)} or higher)`;
      summary = dark
        ? `Orange means ${lw.toLowerCase()}; teal means ${hw.toLowerCase()}; the dark middle means close to zero. The brighter the colour, the bigger the change.`
        : `Clay (orange-brown) means ${lw.toLowerCase()}; teal means ${hw.toLowerCase()}; the pale middle means close to zero. The deeper the colour, the bigger the change.`;
    } else {
      low = `Lower (${f(lo)} or less)`; mid = "Middle range"; high = `Higher (${f(hi)} or more)`;
      summary = dark
        ? "The darkest colour is the lower end of the range and the lightest colour is the higher end. Colours in between are in between."
        : "The lightest colour is the lower end of the range and the darkest colour is the higher end. Colours in between are in between.";
    }
    const scale = mode === "div"
      ? "The colour bar is linear and centred on zero: equal steps along the bar mean equal differences in the value."
      : log ? "The colour bar is a logarithmic (log) scale: each step along the bar multiplies the value by about the same factor instead of adding the same amount. This keeps both small and very large counties readable."
            : "The colour bar is linear: equal steps along the bar mean equal differences in the value.";
    const scope = o.scopeAll
      ? "The colour range is calculated across every period in this dataset, so the same colour means the same value in any period you select."
      : "The colour range is calculated from the counties shown on this map for the period shown.";
    const cap = mode === "div"
      ? `The ends of the bar are set by the ${PCT} range of the data (the larger of the two sides is used on both, so zero stays in the middle). Counties beyond the ends are drawn in the end colour; they are not hidden.`
      : `The ends of the bar are the ${PCT} of the values (${f(lo)} to ${f(hi)}). The lowest 5% and highest 5% of counties are drawn in the end colours, so a few extreme values do not wash out the rest. They are not hidden.`;
    const technical = `A percentile shows where a value sits among all values: the 5th percentile is the value that 5% of counties fall below, and the 95th is the value that 95% fall below. ${cap} ${scale} ${scope}`;
    return { mode, low, mid, high, ends: [f(lo), f(hi)], summary, scale, scope, cap, technical, missing: missing(o, dark) };
  }
  function missing(o, dark) {
    const base = dark ? "Diagonal grey stripes mean no published value for that county (for example, its boundaries or codes changed between sources). Stripes are never zero."
      : "Grey means no published value for that county (for example, its boundaries or codes changed between sources). Grey is never zero.";
    return base + (o.sigNote ? " " + (dark ? "A slightly lighter dark tone" : "Pale cream") + " means the change was measured but is not statistically significant at the 90% level." : "");
  }
  const api = { describe };
  root.LegendCore = api; if (typeof module !== "undefined") module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
