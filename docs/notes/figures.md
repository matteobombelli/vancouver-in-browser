# People (figures): where it stands, 24 Dec, late evening

Files: viewer/src/layers/people.ts (unchanged), viewer/src/layers-lib/life/people/* (kinds.ts untouched). Type check clean. Nothing half-applied.

## Done
- Skin, gloss, shoulders, ten faces, hair, seated skirts, runner's arm, steps while turning on the spot, snow as a dusting, rain: looked at in pictures.
- Far people were inside out (hair where the face is, see-through skirts, a gap at the belt): fixed in far.ts; seen in v1.png.
- Closed sheets are drawn from outside only (build.worker.ts `closed`), far people have a short shader (skin.ts `AWAY`). Draw calls: 4 for bodies + shadows + patches + bone pass = 7.
- `Guest` has optional v, px, pz (walking passengers). Legs are fed by v x STEP. Standing foot 0.000 m/s over the floor, also in a train at 15 m/s. Seated guests looked at again after it: gu.png.

## Cost (busy computer, 1600x900, crowd of 800, whole layer, `parts.mjs` against before.json, 160 frames each)
- quickest 5% / 10% / 25% of frames: before 4.5 / 5.5 / 10.0 ms, now 3.4 / 3.4 / 3.5 ms (+- 0.5 to 2). Not yet the 0.6 ms asked for; not measured on a quiet computer.
- Granville street: `mult.mjs` shows no saving in the bodies (0.68 of a 16.0 ms frame before, 0.82 of 19.6 now). That tool favours the page opened first by 10-20% and cannot see overdraw: use SWAP=1 as well, or parts.mjs.
- About 1.4 to 1.9 ms of the 3.4 goes with the bone pass, though its painting is only 0.07.
- Flight (before the last three edits): 128 programs from start to end, 3 mine, none built on the way.

## Second round, 24 Dec 15:28 to 15:45, stopped by the user
- Step 1 is IN and kept: each listed person gets the next free strip of the bone picture (2048 places), cleared instead of loaded, no "every third frame". Type check clean; gear, dogs and leashes looked at (b1_0.png, b2_0.png): same picture, and no finger comes through the pockets any more.
- Crowd of 800, whole layer, quickest 10% of 240 frames, both page orders: 4.33 -> 3.02 ms and 3.14 -> 1.85 ms (+- 0.3 to 0.8). Bone pass alone: 1.98 -> 0.33 and 1.73 -> 0.45. Very busy computer (load up to 23): still no quiet figure, still above 0.6.

## Next
1. The split of what remains is in the fourth round below. Not measured there: the bone pass, and a street with about 150 people.
2. A dense crowd of 800 stays above 0.6 ms because of the people near by, not the far ones: see the fourth round.
3. Tried and dropped: drawing with last frame's bones (slower).
4. Not looked at since the last edits: long hair two-sided again (a1.png had slits at the temples), Granville street with the far people turned right, rain and snow. Never checked: fade-in by BORN, real stairs (walks tiles, kind 5), shoe tips close by, flight.mjs once more.

Tools in data/work/life/people/: pics.mjs, parts.mjs (part by part), mult.mjs, level.mjs, flight.mjs, guest.mjs, walkguest.mjs (feet of walking guests; SHOTS=1 for pictures), snap.mjs (keeps the present version to measure against).

## Third round, 24 Dec evening, on a Windows PC (RTX 3070, Edge, busy computer, no city tiles: `?people=...` and the made-up town)
- **Windows showed nothing at all once people appeared.** Browsers there draw with Direct3D 11, whose compiler refused the bone shader (writing into an array at an index known only while running), and the page lost its picture. Mended in pose.ts, pass.ts and skin.ts.
- The bones are now worked out in two steps, each thing once: legs and back in the vertex shader; the arms in a picture of their own (four columns a person: left, right, each for now and before); then the bones, which read them. Before, each of a person's 32 bones did the whole pose again. `upper()` does one arm, the one on side `I`: everything only says where the hand should go (`aim`, `hangs`), the last one wins, `place()` works it out.
- Same poses: 12,288 random people (every act, gear, seat, speed, change of act, rain, dogs), 393,216 bones: 2 differ by more than half a degree (phone and umbrella together, 2.7), none by more than 0.2 mm. Line-ups of acts, gear, dogs and changes of act: at most one pixel of 800,000 differs visibly.
- Under Direct3D: refused -> 2.9 s for both shaders. What matters there, all measured: a loop round `lower()` or `upper()` costs about a minute each; several targets at once make it compile everything a second time at the first draw (3.8 s of standing still, now 0.2); `p.foot[i]` of something that came from the vertex shader is refused.
- The bone pass for 1,024 people: 0.115 -> about 0.08 ms (Vulkan).
- Direct3D works out `hash()` a little differently, so somebody may have another habit there than on the Mac. Nothing depends on it.
- The page's own work for a new state (one frame in six), `crowd.ts`: 150 people 0.49-0.80 -> 0.36-0.52 ms, 400 0.85-1.61 -> 0.50-0.78, 800 1.02-1.88 -> 0.58-0.96; other frames about 0.1 as before. Sorting by drawers instead of `sort()` brought most. What reaches the chip is equal bit for bit over 11,400 frames. Newcomers get 1 ms a state instead of 1.5 and still appear at least as fast.
- Whole layer with the chip finished: about 0.7-1.1 ms with 150 people and 0.9-1.6 with 800, not measurably changed: **still above 0.6**. What is left is drawing: bodies 0.34-0.48, shadows 0.18, patches 0.03-0.08 (800 people, one fairly quiet run).
- The dark patch under each takes the fog now; in thick fog it had stood there alone, without its person.

## Fourth round, 24 Dec, late evening, same PC, busy
- Whoever is under 20 pixels tall (beyond about 66 m at 900 lines) is still one sheet, but drawn with 39 triangles between 31 corners instead of 64 between 45 (`few` in `crowd.ts`), in a list and a draw call of their own. Same shapes, same shader. Nearer people are untouched.
- Old and new side by side at 72 and 100 m from the front (at 160 m only a first version with 37 triangles), and at 72 m from the side walking, from behind and by night: no gaps, same colours. Rows of 16 from the front: 32 pixels at 72 m and 27 at 100 m differ by more than 12 of 255. Not looked at: the change-over in a moving picture.
- Cost, by the chip's own timer (`EXT_disjoint_timer_query_webgl2`), old and new net in turns in one page, 800 people spread over 280 m, 688 of them in one sheet: these cost 0.14 ms, now 0.09 (median; quickest tenth 0.08 -> 0.05). Measured twice in the run, the same to 0.02. Between two pages it is lost in the noise.
- Where the rest goes, 800 people, ms saved when a part is hidden (median, before this change):

| spread over | near people | three sheets and one | shadows | all of these |
|---|---|---|---|---|
| 36 m | 0.94 | 0.27 | 0.22 | 1.48 |
| 120 m | 0.56 | 0.20 | 0.23 | 1.10 |
| 280 m | 0.06 | 0.17 | 0.25 | 0.49 |

- So a crowd spread out is within 0.6 ms (without patches, about 0.03, and bones), a dense one is not, and there it is the near people that cost.
- Shadows: 26 sheets cost as much as 888. So it is not the people's triangles; from the code it should be putting back the kept shadow map every frame (`core/shade.ts`), which moving cars need as well (not timed by itself). Fewer people with shadows would save next to nothing, so that was left as it is.
