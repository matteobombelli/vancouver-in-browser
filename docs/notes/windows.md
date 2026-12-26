# Windows (Direct3D) and shaders

24 Dec 2026, on a Windows PC (RTX 3070, i5-14500, Edge), busy with other work, without the city's tiles. On Windows a browser translates every shader for Direct3D 11, and Microsoft's compiler builds it. That compiler writes out every call and every loop of fixed length in full, and its time grows much faster than the size of the shader. Vulkan does not show the problem, and Metal has shown none so far.

## Where it stands
- Before: nothing at all as soon as people appeared (the bone shader was refused, `figures.md`), and the ground after five minutes. Now the made-up town is complete after 12 s, or 23 s on a computer busy with other work (226 s before, without people).
- Seconds to build one shader alone, computer busy: ground 331 -> 6 to 8, streets 53 -> 2.4, vehicles 18 -> 4, fence panel 5.4 -> 1. Under Vulkan the ground 11.8 -> 1.6.
- All layers built once under Direct3D with invented tiles: about 152 programs, none refused, the slowest left is the near facade (about 10 s). All of them together took about a minute with the processor fully busy.
- **What it costs:** the ground is 6 to 16 % slower to draw under Direct3D, 0 to 6.5 % under Vulkan (0.06 to 0.19 ms at 2560x1440, lawn most). The kinds now share one recipe that reads its numbers from a table (`LOOKS` in `layers-lib/ground/detail.ts`). Not measured on the Mac.
- **What looks different:** some soft blots on lawn and paving, where the old noise differed between drivers, and some passengers' shirts and hats. Otherwise 20 views of ground and streets by day and night are the same but for single pixels.
- The ground uses 246 uniform vectors in its pixel shader. Computers have 1,024, some old phones only 224.
- Tried, not installed: facade and roof worked out four stripes at a time. 9.8 -> 6.7 s alone, but the whole page did not get measurably faster, and it moves a few patches on flat roofs.

## With real tiles: the first visit
Downtown (491250,5459250, 90 m up) needs about 136 programs before the view is complete. A browser keeps them, so this is the first visit only.
- **Before:** the page stood still for 98 s in all, 34 s at a time, and was not complete after 95 s. three.js waits for a program the moment it is first drawn, and so do shadows, the sky's cube and every late layer.
- **Now** (`viewer/src/core/gate.ts`): a draw whose program is not ready is left out and tried again a moment later, in the scene and in the shadows. Nothing freezes for longer than about 3 s, 22 s in all, complete after about 70 s. Measured while the computer was also building the city, so a quiet one is faster. A small notice at the bottom says how far it is.
- **The price:** for the first half minute things appear one after another, balconies before their towers.
- **The driver translates once more.** When Direct3D says a program is ready, the graphics driver still works on it, and a draw before it is through stops everything: 955 ms for the ground at once, 21 ms after a rest of 4 s. So once the first view is up, a program that took over 0.5 s to build rests 4 s before anything uses it (`gate.ts`). Such things appear 4 s later on a first visit. The rest is a guess that fits this PC: no browser call says when the driver is through.
- **Fades need no shader** (`viewer/src/core/fade.ts`). They were fading copies of every shader; the first draw of the ground's stopped the flight (worst frame of five first visits 1.04 to 1.20 s, now 0.10 to 0.14 s, on a computer busy with the city's build). Now old and new share the 4 samples of a pixel (sample coverage, a switch of the card). Half way it is an even blend instead of a dot pattern.
- **Not all at once** (`buildAll` in `viewer/src/core/warm.ts`): at most 8 programs under way for things out of view. Asking for all of them stopped the picture for up to 3.5 s.
- **To measure it:** a new browser profile is not enough, because the driver has a store of its own. Use `FRESH=1 node viewer/tools/hitch.mjs 4 --cold`. Its "ready after" can also mean that it stopped waiting.
- A mistake to know about: **a one-byte attribute that a shader reads as a float** makes Direct3D build the whole program a second time at its first draw, and no browser call tells you. The birds had one: 10 and 12 s of standstill. Use floats or normalized bytes.

## What to avoid in a shader here
- A recipe for every kind that calls the big helpers (photo, noise, stripes) in each branch. Let the branches choose numbers only, then call the helper once after them.
- A big function called from several places or in a loop: every call is a full copy. `inside()` of the vehicles calls `sitter()` twice, not six times.
- `return`, `continue` or `break` inside a loop (one `return` made the ground 2.7 times slower to build), and early returns in small helpers that are used often.
- Constant arrays: they are filled again for every pixel. Use a uniform array.
- Writing into an array at an index known only while running: refused. Several render targets at once: built a second time at the first draw.
- Hashes work at the limit of a float's precision: regrouping their sums changes what is random. In noise write `floor(i.x + vec4(.5, 1.5, .5, 1.5))`, not `i + 1.`, or seams can show between cells.
- The warnings X4000 (`gStreetDetail`) and X3550 (loop unrolled) are harmless.

## To check
Build the shader alone in a fresh browser, beside the ground as a yardstick, since the load of the computer changes everything two- to fourfold; aim for under 8 s. Then compare old and new pictures from the same places, with clouds and time standing still.

Without the city's tiles: `node viewer/tools/toy-tiles.mjs viewer/public/tiles` makes the test town, `viewer/tools/shot.mjs` takes the pictures (both say how at the top). `ANGLE=vulkan` before a tool draws with Vulkan instead.

## Shores of ponds (25 December, afternoon)
- The ground's triangles are 2.5 m wide, so between a pond's bed and its bank they come up through the water in teeth, and round every wall that stands in a pond as whole plates. They were painted in the ground's pale teal and lit like land: seen at nearly every one of the 366 ponds.
- Now (`viewer/src/layers-lib/ground/still.ts`): where the ground is of the kind `pond`, it is drawn as the water would be, with the same colour and the same mirrored sky (`uLit`, `uEvening`, `uMoon`, `uGrey` are shared with `layers/water.ts`), without waves and without sparks. Beyond the four sharp leaves near the camera the kind is told from the picture's colour. No tile had to be built again.
- Looked at by day, in the evening, at night, in rain and in snow at 490538,5454044 and by day at five more ponds. Left: the plates are a little darker than the water beside them, and the sun's sparks stop at their edge. It costs less than 0.1 ms a frame at 2560x1440 (`cost.mjs --base`, three views).

## Fast in Firefox (25 December, evening)
- Where a second went before, in Firefox in a street: 38 ms of script a frame, of which 36.7 ms were questions to the graphics card (some 1,100 `getQueryParameter` a frame for what is hidden, each waiting for another process). Now .04 ms.
- Where the 66 s of the first load went: 53 s shaders (133 of them), 11 s waiting for late answers, 3 s script. Now 14.3 s shaders (91) and .3 s for all the rest.
- What did it: leaner shaders, nothing built twice, the depth picture instead of occlusion queries (`core/hidden.ts`), one setup for many meshes (`core/bundle.ts`), a worker that waits in the page's stead (`core/mark.ts`).
- Measuring: a Firefox or Edge without a window tells lies about motion. Firefox copies every picture back (78 instead of 178 frames a second), Edge without a limit fills its line to the card (stops of 100 ms that no screen shows). So `perf.mjs` opens real windows beyond the edge of the screen.
- Gone or changed in the picture: a 2 cm moulding over windows of before 1930, drip shadows under vents, collars of downpipes, a thin gas pipe; other blinds and lit windows; bus passengers have slightly other shapes; parked cars far off have no door gaps.
- Not looked at after it: trains with open doors, a cyclist from near, boats at night, light of headlamps near by in night rain, long flights in snow.
- `hiding.mjs`: 10 of 10 places good. It fails `spit` by .004 %: leaves go on swaying between its two pictures.
