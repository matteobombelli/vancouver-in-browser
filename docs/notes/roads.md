# Roads: stopped 24 Dec, about 15:45 (this part is the newest; the rest is from 15:00 and still holds where not said otherwise)

- NOT finished, nothing built or published since; the stage is still that of 13:52.
- Done: lanes.py `middle(deck)`, so `S.guide` comes from `xs`/`zs` with `z` as fall-back (called on two tiles, no lanes built with it). roads.py `sources`: now also the deck files (G9) and streets/pack.py; without them neighbours kept old row numbers after a change of the decks.
- roads_check.py runs through on 490500_5454000 (old build of 13:52, so its faults are of the old lanes; its FAILS are ref 58, touch 49, noway 36, sharp 23, next 10, light 2). 492000_5455500 and 490500_5457000 were not reached.
- Prepared, NOT tried: `bash data/work/life/roads/run.sh first` (16 tiles) and `bash data/work/life/roads/run.sh all 5` (266, five at once). Builds, checks, bus lines; publishes nothing; will not start while pipeline.follow runs; moves the stage to tiles.old and deletes an older tiles.old. Try it on two tiles without decks first.
- Not done: pictures of `fork` and the link rule (`newpic.py OUT SIZE E,N ...` draws old above new; not run yet). deck_lines.py went to another agent; I have no file of it.

# Roads: where it stands (24 Dec, about 15:00)

NOT finished. No final build, nothing published from today; `viewer/public/tiles/roads` holds the older consistent set of the first tiles.
The stage `data/work/life/roads/tiles` holds the 15 tiles of 13:52, except 489000_5460000 (rebuilt alone at about 13:55). None of it has the code below: rebuild all of them together, never single ones.
All modules in pipeline/life load. No process of mine is running.

## In the code since that build
- turns.py: turns keep .9 m off raised pavement (`off_kerb`, `push`); ways that cross an island go if there is another; `touch` limits 2.0 m cars, 1.25 car and bicycle, 1.2 bicycles, the old ones where only ends meet; links without a painted stop bar are not part of a signal, they give way (Hemlock 490098,5457131; also 491618,5457107 and 491780,5458007).
- lanes.py: mouths of narrow stretches 2.1 m apart (under 2.05 m: 79 -> 2 in 492000_5455500, 108 -> 3 in 489000_5458500); `fork`: lanes beyond an island belong to the other road (13 chains in the first tiles).
- bikes.py: pieces that all but touch are joined; 5 paths mapped twice dropped (`twins`).
- heights.py: fewer points on lanes only (.08/.04/40).
- roads_check.py: new kinds kerb, halves, mouth, light; `loose` corrected; tile without roads.
Measured on lanes from network(), not in a finished build. fork and the link rule were run on test tiles only; no picture of the result looked at yet.

## Not proven
- roads_check.py has NOT run through since the last edits: it crashed twice on my own mistakes (both fixed), the third run was stopped while waiting. Run `chk.py` first.
- Level 1 roads (Cambie Street Ramp): code treats them as bridges; NOT measured there.

## Numbers
- Dense tile 492000_5455500: 48 s with neighbours known, 375 s cold with neighbours, 1.8 to 2.0 GB, busy machine; 180 KB zipped (was 187). Region estimate 66 KB on average before the thinning.
- Real conflicts among touching ways, old build: 34 of 3,432 and 28 of 2,692, nearly all bicycles. New code, 490500_5457000: 24 -> 4.

## Next
1. lanes.py line 117 (`S.guide`): use the deck's `xs`/`zs` at the middle, `z` as fall-back. Not started. Lane heights are read from the drawn triangles anyway; `guide` only picks the surface. The middle differs from `z` by up to .6 m.
2. `chk.py`, then deck_lines.py: `lines(src)` -> (n x 3 points, kind) from the lanes: yellow double only between opposite directions, white, dash as in streets/pack.py, bus and bicycle lanes; nothing across ramp mouths or twice on overlapping decks; ends in line with the street's paint. Do not edit bridges/pack.py. Test on 489000_5457000 and 490500_5457000; plan picture of both ends of Granville Bridge and the south end of Cambie Bridge to the lead. Not started.
3. After the lead's word that the ground is done: the first 15 tiles, cliffs, kinks and steps, Cambie ramp, audit, pictures (bridges, Lions Gate, roundabout, Burnaby interchange, Broadway & Commercial, Kingsway & Main).
4. After his second word: all 266, at most 5 at once, check, `--region`, publish as one set; final report.

## Scratch, in data/work/life/roads
Import `queued` first in heavy scripts: it takes a turn in the machine's queue. chk.py, real.py, mouths.py, side.py, forks.py, slips.py, runred.py, trial.py OUT SRC, audit4.sh E,N. Run with PYTHONPATH=.:data/work/life/roads
Known, left as it is: Kingsway at Main 492681,5456829, a left turn passes a second stop line inside the junction.
HOOKS: streets/pack.py `highway(plan)`, `paint(plan)`, `bars`, `l.lay`, `l.bike` (output-neutral, proven on two tiles).
