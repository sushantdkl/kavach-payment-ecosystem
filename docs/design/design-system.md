# Kavach design system

Updated 16 December 2026. The source of truth is [globals.css](../../frontend/src/app/globals.css). Components use Tailwind and the existing React primitives in [ui](../../frontend/src/components/ui).

| Purpose | Value and use |
|---|---|
| Primary | Deep green #102f2c on the wallet and submit controls. White on dark surfaces. Lime #d6f889 highlights funding and key actions on dark green. |
| Secondary | #24476a. The operations area overrides ink to #132d45, text to #162f44, accent to #164f80 and selected surface to #e2edf8. |
| Neutral | #f4f7f6 background, white panels, #e3efea inset, #d8e2df separators and #778d89 input outlines. Body #102f2c, secondary text #4c6360, links #00685c. |
| Feedback | #1b6b45 success on #e6f2ec, #8a5a00 warning on #fbf1dc and #a6281f error on #faeae8. Pair colour with text. |
| Charts | Teal #00786c or operations blue #16639f for the first series and amber #b45309 for the second. Provide legend, units, times and a data table. |
| Type | Instrument Sans, 30/36 page headings, 18/26 section headings, 15/22 body, 16 inputs and 12–13 metadata in CSS pixels. Tabular figures for financial and service data. Geist Mono for identifiers. |
| Rhythm | Use 4, 8, 12, 16, 24, 32, 48 and 64 px steps. Standard margins 16 px then 32 px. Form sheet up to 510 px with 20–36 px padding. |
| Geometry | 6, 8 and 14 px corners. Panels have a border. The dialog has a 16 px vertical offset and 56 px blur. |
| Actions | Normal button minimum 48 px, small 44 px. Tabler stroke 1.75, navigation icons 19 px, wallet actions 24 px. Label the action in words. |
| Focus | A 3 px outline with offset and a white inner edge. White outer outline inside dark panels. Reduced motion turns off CSS animations and transitions. |

The signed-in frame stops at 1380 px. Area links wrap on phones. The navigation rail is 212 px at 1024 px and wider. Grids expand from one column where space permits. Tailwind breakpoints are 640, 768, 1024, 1280 and 1536 px. Keep tables inside their own scroll region and align money columns to the right. Use the common Table, Button, Field, Notice, Panel and PageTitle components before adding local rules.
