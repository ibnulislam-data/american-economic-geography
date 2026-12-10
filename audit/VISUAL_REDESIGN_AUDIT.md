# Visual redesign audit

Branch `feature/visual-redesign`. Approved design: nine boards (direction, home, chapter, explorer, components, mobile, dark pages, dark parts, mobile 2).

## Checks run
- pytest (164 passed), browser smoke (desktop 1280, phone 375, touch, console errors, interactions) and accessibility audit (contrast, names, focus, landmarks, targets) in both light and dark.
- Screenshots reviewed: home, History, Regions, Methodology, Map Explorer and a chapter, desktop and 375 px, light and dark.

## Fixed during review
- Clay text was 4.46:1 on tinted nav backgrounds; clay darkened to #A83F14.
- Smoke test now opens the folded map section before a phone tap; the significance test uses the new not-significant colour; the audit reads textContent for links inside closed menus.

## Known limits
- Colour scheme is read at load (no live switch). Dark and light were reviewed visually on the pages listed above, not every chapter at every width.
- Fonts are OFL-licensed subsets (see `docs/assets/fonts/OFL-*.txt`).
