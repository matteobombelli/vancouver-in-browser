# People (figures): where it stands, 24 Dec, stopped at the usage limit

Files: viewer/src/layers/people.ts (unchanged), viewer/src/layers-lib/life/people/* (kinds.ts untouched). Type check clean. Nothing half-applied.

## Done
- Skin, gloss, shoulders, ten faces, hair, seated skirts, runner's arm, steps while turning on the spot, snow as a dusting, rain: looked at in pictures.
- Far people were inside out (hair where the face is, see-through skirts, a gap at the belt): fixed in far.ts; seen in v1.png.
- Closed sheets are drawn from outside only (build.worker.ts `closed`), far people have a short shader (skin.ts `AWAY`). Draw calls: 3 for bodies + shadows + patches + bone pass = 6.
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
1. Split of what remains (bodies, shadows, patches, bones) and the street with about 150 people: the run was stopped. `bash queue.sh` in data/work/life/people does both, in both orders, without buildings so that frames are short.
2. If 800 stays far above the budget: cheaper far people first (fewer triangles than 64 below 20 pixels, fewer shadows), not the near ones.
3. Tried and dropped: drawing with last frame's bones (slower).
4. Not looked at since the last edits: long hair two-sided again (a1.png had slits at the temples), Granville street with the far people turned right, rain and snow. Never checked: fade-in by BORN, real stairs (walks tiles, kind 5), shoe tips close by, flight.mjs once more.

Tools in data/work/life/people/: pics.mjs, parts.mjs (part by part), mult.mjs, level.mjs, flight.mjs, guest.mjs, walkguest.mjs (feet of walking guests; SHOTS=1 for pictures), snap.mjs (keeps the present version to measure against).
