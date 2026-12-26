# Weather: where it stands (25 December, early morning, Windows PC)

All of it is in `viewer/`: all weathers, wet streets with streaks, snow, fog, shelter map, HUD control, landmark roofs in the shelter map and in the sky-openness map, clouds passing overhead, lamp glow and streaks, contact shade and wires fading in fog, and what is described below. The working copy `W/dev` on the Mac is no longer needed: its two unfinished changes were written again here.

## Water close to the eye
- It looked like oil for three reasons: no small waves; the mirrored shore was looked up below the horizon of the city picture, so the water mirrored that picture's own dark sea; and the city picture's paler sky.
- `layers/water.ts`: ripples of 50 and 21 cm that cross each other, gone before they get finer than the pixels. They run with the wind (at most 1.25 and .81 m/s) and get steeper with it; the larger waves grow with it too, and are exactly the old ones in fair (3 m/s). The shore is mirrored as if it stood at least 200 m away (`DAY_AFLOAT` in `core/day.ts`): nearer, reflections did not lie under their buildings.
- In fog the water mirrors neither the towers nobody can see (it always had) nor a lavender sky, but grey.
- Close by no wave mirrors the foot of the shore any more (the soft fold in the shore's `mirror()` line): a wave tilted past the horizon showed the pale quay twice, as closed rings with a bright rim. In rain that picture is blurred more. Far off the quay is still mirrored.
- Looked at from 2.5 to 4.3 m at Canada Place, Coal Harbour and English Bay (24 December, before the soft fold) and at False Creek, off Kitsilano, Stanley Park and in Lost Lagoon (25 December): fair, overcast, rain, dusk, night, fog, though not every weather at every place. Horseshoe Bay from 22 and 95 m. Moving: nine frames 0.1 s apart, Coal Harbour, fair only. Rivers: not looked at.

## Lights mirrored in the water
- The white patches came from `streaks()` in `layers/backdrop.ts`, not from the water: one strip of light per shore lamp, made for a harbour seen from far away. Close by the strips were up to about 90 pixels wide, lay over each other and added up to white.
- Now within 400 m, and from less than 20 m up, a strip is long, narrow and soft, from the quay to our feet; beyond 1200 m or above 80 m it is as before; in between it changes over. Strips no longer add up: each lights only what the others left dark. Fog counts on the whole way from the lamp.
- Across the harbour (three views at 21 h, 80 to 520 m up or 1.5 km away) the streaks look like the old ones, a little softer where many overlap.
- Seen with the real `backdrop.glb` and `shore.bin` at False Creek and across the harbour, 19.6 and 21 h: long and soft, no white patches.

## Wet ground and grey water
- The last pass (`layers-lib/weather/wet.ts`) takes a flat grey surface for wet pavement where the ground is not painted. Since the sea is grey in bad weather it got puddles and a stepped edge about 110 m off (seen off Kitsilano in rain). It now leaves out all below .45 m; the sea lies at .29 m.
- Ponds have the same fault as long as the ground round them is not painted (seen in Lost Lagoon in rain). By the code it goes away with the paint, as painted water has a kind of its own; not seen yet.
- Do not mark water in the picture's alpha: the pools of the headlights count in it (`layers-lib/life/vehicles/draw.ts`).

## Fog
- `sky.veil`: fog takes 1.7 times as much of the sun as along the ground, reckoned 15 m lower. Three places by day (street level at 491000,5458900 at 11 and 15.2 h; from 45 m at 491120,5459050; the lawn at 491330,5459560): shadows of posts and lamps are only just there.
- Fair weather is the same picture away from the water: 491120,5459050 by day and at 22 h, 0 of 840,000 pixels differ (one run of five differed a little in the windows, from the next run of the same version as well). Two street-level views have leaves that vary between runs of the same version (up to about 40,000 pixels, most by less than 12 of 255), so there it cannot be shown to the pixel.

## Cost in fair weather over open water
The 0.3 to 0.6 ms feared here are not there on this PC. English Bay from 4.3 m (488900,5458700, heading 340), 1600x900, RTX 3070, the chip's own timer, three versions in turns in one run, 40 rounds of 6 frames, layers sky, water, terrain, buildings, weather, frame about 0.8 ms:

| against the viewer before the weather (commit 5406b5e) | ms |
|---|---|
| the same again (control) | -0.001 |
| with the weather, before today's changes | +0.03 |
| with today's water as well | +0.06 |

The two small changes for fog in the water and the soft fold came after this and were not measured. The Mac was not measured again. Its frame took about five times as long, so 0.2 to 0.3 ms there would fit these figures; that is a reckoning, not a measurement.
How to measure so finely while the computer is busy: `EXT_disjoint_timer_query_webgl2` round each frame, pages in turns, the difference taken round by round.

## Shaders under Direct3D
Seconds to build one alone in a fresh browser, computer busy: sea 0.54 -> 0.66, ponds 0.73 -> 0.84, streaks 0.51 (the old ones were not timed). The ground beside them took 16 to 18.

## Vehicle and boat lamps
- Vehicle lights in fog: their shader does have the fog (`glows()` in `layers-lib/life/vehicles/draw.ts`), but it counted only 0.4 of it whenever the lamps were on, by night too. Mended on the Windows PC (24 Dec): the full fog, as for the street lamps, and the pools of light on the road have it too, which had none. A car placed by hand, thick fog, night, white light over the background (of 255) at 50, 100, 200, 400 m: 199, 142, 60, 30 -> 185, 66, 9, 0. Fair weather is the same picture, bit for bit. Not seen in the real city yet.
- Boats, trains and aircraft have the fog as well by now (`airLoss()` in `glows()`, `layers-lib/life/rides/draw.ts`).

## Left
1. Seaplanes tied up at the dock in Coal Harbour have their landing lights on, at noon in fair weather too (491600,5459895,2.9,215,0). These are the white lamps seen through day fog. `layers/rides.ts`, `body()`: lamps of kind 6 burn for every craft; those of `berths` should be off. Not done, another job's file.
2. Canada Place itself is not mirrored in the water: the city picture draws landmarks from `landmarks/far.glb`, not built yet. Look again.
3. Wet rock on the shore shines blue-white in moonlight (False Creek, 21 h): `layers-lib/ground/detail.ts`, HOW_SHORE, `gRough = mix(gRough, .45, ...)`. With .7 the patch is gone; tried in the running page only, by night only.
4. Mountains: in overcast, by day and at night looked at, good; in rain and in fog from near sea level they are hidden. Parts of them are pink-grey where the near ground is not painted yet. Look again when it is. Windows in fog (`uDayVeil`): one look, 491120,5459050 from 45 m.
5. Not done: pictures under an awning, frame times while the weather changes (an earlier run had one 63 ms frame at the change to fog), cold flight with weather, `viewer/tools/check-hud.mjs` on the live page, size of the first picture (limit +30 KB).

## Known faults
- Lights of vehicles showed as small dots through thick fog from above: mended, see above. Through rain cloud from above: not looked at.
- Snow and wet do not change the sand of the beach by night much; leaves do not blow about (optional, not done).
- Seen once in dev, not again on the live page: "computeBoundingSphere: radius is NaN". `main.ts` now names the mesh, its parents, its place and the first bad corner. Two ways to it were found: a craft of `layers/rides.ts` resting exactly on a fold of its course (mended) and `van.frame()` called without a time, which made the clock NaN for good (now it takes the time itself; check whether `W/snap.mjs` did that).
- Survey for false roofs is a sample of 22 places: at most 0.5 % of a square wrong.

## Hooks outside my own files
`layers/water.ts`, `layers/lamps.ts`, `layers/wires.ts` (one line for fog), `layers-lib/trees/material.ts`, `layers/hud.ts`, `layers-lib/hud/dom.ts`.
