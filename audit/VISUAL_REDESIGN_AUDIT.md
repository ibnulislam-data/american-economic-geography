# Visual redesign audit

Branch `feature/visual-redesign` (not merged, not deployed). Approved design: nine boards (direction, home, chapter, explorer, components, mobile, dark pages, dark parts, mobile 2).

## Results of the review items
1. **Stacked cards on phones (Methodology).** The datasets table and the variable-definitions table (and any 2-3 column reference table on Methodology, Sources and Limitations) become stacked cards at <= 600 px, each cell labelled with its column name. No sideways scroll at 375 px in light or dark. Numeric tables elsewhere (regions, county tables) keep the horizontal-scroll table.
2. **PNG export, light and dark.** The exported image uses the active scheme (background #F7F3EA light, #16130F dark), the scheme's map ramp, striped missing-value counties in dark, labels and legend readable. A defect found: the source/credit line ran off the right edge of the image; it now wraps and the canvas grows to fit. Automated in `smoke_browser.py` (background colour per scheme).
3. **Chart and map tooltips, light and dark.** Map and History-chart tooltips appear and use a dark panel in both schemes (#16130F on #EFE9DC, 15.3:1). Automated in the smoke test (shown, contrast >= 7:1).
4. **Final visual review.** All 14 pages at 1280 px and 375 px in light and dark (56 renders) were checked for sideways overflow and console errors (none) and reviewed as contact sheets. Fixes from the review: empty gap above the "In plain English" box on Methodology/Limitations/Sources; folded-section summaries were cramped beside the heading on phones (now a two-line header with chevron) and some ran words together (fixed).
5. **Existing features.** Browser smoke test passes in full: navigation (desktop dropdowns, phone Menu, Escape), search and county lookup, real/nominal toggle with URL hash, significance filter, resident/county weighting, time slider and play, zoom and state names, full screen, touch tap selection, typology map tooltips, History controls, county detail panels. 164 pytest, smoke and accessibility audit pass.

## Earlier fixes
- Clay text was 4.46:1 on tinted nav backgrounds; clay darkened to #A83F14. Smoke test opens the folded map section before a phone tap; audit reads textContent for links in closed menus.

## Remaining limitations
- The colour scheme is read at page load; changing the system setting needs a reload (no manual toggle by design).
- Tooltips use the same dark panel in both schemes (a design choice, high contrast).
- Offline test runs use a local d3 copy; maps and charts were verified with real data in the repo but not against live CDN delivery or live Census/BLS endpoints from the sandbox.
- Not tested on real iOS/Android devices or Safari/Firefox; Chromium only, at 375 and 1280 px (other widths were not reviewed one by one).
- Fonts are OFL subsets (`docs/assets/fonts/OFL-*.txt`); characters outside the subset fall back to system fonts.
- Folded sections on phones are closed by default; the intro, plain-English notes and view options stay open, and links/hash targets open their section.
