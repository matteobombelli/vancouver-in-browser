# Weather: where it stands (24 December, stopped at the usage limit)

Scratch: `data/work/life/weather/` (below: W/). `W/base` = viewer before the weather, `W/dev` = my working copy, `W/last` = what I installed last.
`W/sync.sh` brings others' work into dev, `W/install.sh` puts my files into `viewer/src` and refuses if somebody else changed one.
Type check prints no errors in `viewer` and in dev. Nothing of mine is still running.

## In viewer/ now
All weathers, wet streets with streaks, snow, fog, shelter map, HUD control, plus since the last report: landmark roofs in the shelter map and in the sky-openness map, clouds passing overhead, softer lamp glow, stronger lamp streaks, contact shade and trolley wires fading in fog.

## Only in dev, NOT installed
- `layers/water.ts`: two sizes of ripples (50 and 21 cm) close to the eye. This exact version has only been timed, nobody has looked at it. The pictures in `W/out/w2.jpg` show an earlier version with three sizes.
- `core/day.ts`: see the second session below.
- `layers/sky.ts`: fog takes more of the sun (factor 1.7 in `sky.veil`), because shadows on the road were too sharp in fog. Not looked at either.

## Water at low angles
- The olive sheet at Canada Place was the sea bed: ground there is -6.0 m, water .29 m, so my camera stood at -4.3 m, under a surface that is only drawn from above. Not a fault of the water's colour.
- From 2 to 6 m above the zero of heights, at Canada Place, False Creek and English Bay, in fair, overcast and at 19.6 h (`W/out/w1.jpg` = installed version): it mirrors sky and shore, but near by it looked like oil, without small waves. Hence the ripples; in `w2.jpg` that is much better.
- At dusk in False Creek some mirrored lights are blown out to white patches. Looked at, not worked on.

## Open: the weather costs something in fair over open water
Correction to my message "cost in fair is settled": that holds for the street, the side street and the towers only.
English Bay from 4.3 m (488900,5458700, heading 340), fair, 1600x900, GPU timer, median of 30 pairs, frame about 4.1 to 4.4 ms:

| against base | ms |
|---|---|
| base (control) | +0.07 |
| viewer/ as installed | +0.55 |
| dev, three ripple sizes | +0.40, +0.46 |
| dev, two ripple sizes | +0.30, +0.62 |
| dev with the old water.ts | +0.34 |

So it is there without the ripples too, and the old water.ts does not remove it. Cause not found. Next suspects: the weather branches in the sky dome (`W/ab_b` = dev with the old dome.ts) and the fog code in every material (`W/ab_c` = without it). Neither was measured. Run: `sh W/runs3.sh ab_b ab_c`.
Side street, old against new: +0.33, +0.02, +0.32; control +0.02, +0.27. Not distinguishable from noise.

### Second session, 15:28 to 15:45, stopped by the user. Nothing was installed.
- 1600x900, against base: old dome.ts (ab_b) +0.35 ms, without the fog code in materials (ab_c) +0.20 ms. So the dome is not it; the fog code may be a part of it. Not proven, one run each.
- At 3200x1800 the control alone gave +0.15 ms, dev +0.01, dev with the old paint.ts (ab_e) +0.35: too noisy to decide anything, but it did not grow with the number of pixels.
- Guess: the extra value `vFogRay` for every corner of every triangle. Tried in dev only, `core/day.ts`: materials that know their place in the world (`DAY_AT`) no longer hand it over. Type check clean, no console errors in two timing runs in fair, no picture looked at. Timed at 1600x900 against base: +0.32 and -0.01 ms; the control between them gave -0.35 ms. So the noise is as large as the cost looked for: neither the cost nor the mending is proven. Next: more pairs in a quiet hour (`SIZE=1600x900 sh W/runs3.sh dev base dev base dev`), then look at fog pictures.
- Vehicle lights in fog: their shader does have the fog (`glows()` in `layers-lib/life/vehicles/draw.ts`), but by day it counts only 0.4 of it, on purpose. To mend: let that share rise to 1 when the fog is thick. Not changed.
- Not started: blown-out lights in False Creek, awning, change of weather, cold flight, check-hud, first picture, parent's name in snap.mjs.

## Next, in this order
1. `runs3.sh ab_b ab_c`, find the cost over water, bring it to 0. Then time the ripples alone.
2. `sync.sh`, look at water (`sh W/sea.sh NAME`) and fog by day in dev, repeat the fair pixel check, install.
3. Not done yet: pictures under an awning and frame times while the weather changes (`W/chain4.sh`; an earlier run had one 63 ms frame at the change to fog, the last run's worst frames were not read), cold flight with weather, `viewer/tools/check-hud.mjs` on the live page, size of the first picture (limit +30 KB).
4. The round of six weathers in five places at 13, 19.3 and 22 h is done and looked at (`W/out/g_*.jpg`, no console errors), with the version before the two dev changes. `clear` was not in it.

## Known faults
- Lights of vehicles still show as small dots through thick fog and cloud from above. Probably their shader lacks the fog; I did not check.
- Snow and wet do not change the sand of the beach by night much; leaves do not blow about (optional, not done).
- Seen once in dev, not again on the live page: "computeBoundingSphere: radius is NaN". `W/snap.mjs` now prints the geometry's name, attributes and call stack, not yet the parent's name and tile.
- Survey for false roofs is a sample of 22 places: at most 0.5 % of a square wrong.

## Hooks outside my own files
`layers/water.ts`, `layers/lamps.ts`, `layers/wires.ts` (one line for fog), `layers-lib/trees/material.ts`, `layers/hud.ts`, `layers-lib/hud/dom.ts`.
