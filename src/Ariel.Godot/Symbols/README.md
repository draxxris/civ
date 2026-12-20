# Symbol icons

The small icons the UI draws inline in text in place of a quantity's name ("+1 food",
"+15% research"). Each is a 64 × 64 RGBA PNG with a transparent background, named by
its key: `food`, `production`, `commerce`, `gold`, `research`, `culture`, `espionage`,
`happy`, `unhappy`, `health`, `unhealthy`, `great_people`, `defence`, `experience`,
`power`, `strength` and `moves`.

Food, commerce, production and gold (the dinar, a coin purse) are painted icons: small original models built in Blender
and rendered in a painted style (three tones per material, a soft highlight, a dark brown
outline, and a surface texture of each material's own), by `mise run art:symbols-painted`
(`tools/art/symbol_models.py`, then `tools/art/symbol_finish.py`). To change one, edit
its model or material there and run the task; never edit a PNG. The task also writes a
proof sheet at 64, 40, 18 and 14 pixels to `/var/tmp/ariel/symbols3d/sheet.png`.

The others are original drawings, hand-written as SVG on a 64 × 64 viewBox in
`tools/art/sources/symbols/<key>.svg` on 2026-12-09, and rasterized by
`mise run art:symbols` (`tools/art/symbols.py`, with CairoSVG). The task renders every
SVG in that folder, so a new icon needs only a new source file. To change an icon, edit
its SVG and run the task; never edit a PNG.

They are drawn to read at 14 to 18 pixels beside 13 pixel text on the dark slate UI: one
bold silhouette and one strong colour each, lit from the top left, inside a 2 pixel dark
outline. The pairs differ in both shape and colour (a yellow smiling face and a red
frowning one, a red cross and a green drop). CairoSVG draws
no SVG filters, so the sources use plain shapes, gradients and transforms only.
`mise run art:symbols -- --sheet /var/tmp/ariel/symbols/sheet.png` writes a proof sheet
of every icon at 64, 18 and 14 pixels on the panel and button colours; look at it after
any change.
