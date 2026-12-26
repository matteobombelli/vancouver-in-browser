# Traffic: where it stands (Windows PC, night of 24 to 25 December)

Files: `viewer/src/layers-lib/life/sim/traffic.ts`, `traffic-net.ts`, `traffic-crowd.ts`, `check-traffic.ts`, `run.ts`, `toy.ts`, `viewer/tools/life.mjs`. Type check clean. Nothing committed.

## 25 December, 06:45: why cars stood for minutes
The check now says after every jam who waits for whom and why (`chain()` in `check-traffic.ts`).
- Two narrow streets at one junction: who comes out of one stands where the other wants to go in, and the other way round. After 25 s one of them takes another way out of the junction (`Crowd.detour`, called by `ring()`).
- Dead ends in view: cars drove in and stood at the end. Weight .05 -> .004. Prince Edward Street at 493011,5456594 was one of the 141 broken links of the map's network (see roads.md); its right-turn lane leads nowhere else.
- Opposite lanes 1.7 m apart at Metrotown: lanes.py, see roads.md.
- Two cars nose to nose at the mouth of a narrow street, no other way out: after 45 s one squeezes past for 10 s (`squeeze`), the bodies may touch for a moment.
- Who waits 70 s for a street that never empties (left turn at 492851,5456474) drives on another way.
- Counted on the published tiles of 07:21 (new lanes, new walkways), 10 min with people, six runs (492300,5456700 at 13 and 17.2 h, 492750,5456250 at 8 and 17 h, 490000,5457200 at 17 h, 499700,5452600 at 8 h), same lanes, without -> with the last two rules: jams over 3 min 52 -> 10, overlaps 390 -> 433, red lights run 20 -> 28, over 6 m/s2 166 -> 182, people hit 166 -> 177, stops skipped 26 -> 32, bars crossed 85,580 -> 85,756.
- Against the tiles of 06:12: Metrotown (499700,5452600, 17 h) 24 -> 0 jams, 493011,5456600 7 -> 0.
- Left: cars that come to the end of a cul-de-sac (Hemlock Court 490088,5457277, Birch Walk 490216,5457303) stay there with their lights on as long as one looks; they don't turn round. 190 of the overlaps are at 490000,5457200.

## Done on the Windows PC, only counted in the toy town (24 Dec)
Not one of these was counted on real streets yet: count again at 491270,5459020 | 492300,5456700 | 490000,5457400 before trusting it, jams first.
**Last round, vehicles that lock among themselves.** 24 runs of 20 min (8, 13, 17 h, eight starts, some in rain), before -> after:
| jams over 3 min | runs with a jam | overlaps | over 6 m/s2 | red lights run | bars crossed | stops served | stops skipped | buses seen | people hit |
|---|---|---|---|---|---|---|---|---|---|
| 314 -> 17 | 18 -> 7 | 131 -> 109 | 109 -> 108 | 1 -> 1 | 36,432 -> 41,943 | 1104 -> 1225 | 28 -> 18 | 350 -> 403 | 1808 -> 2047 |

In steps (jams 314 -> 196 -> 96 -> 46 -> 17):
1. `clash()`: at a fresh green, vehicles still in the junction from the last green get out first. `slip()`: a car already half over the bar goes before the bus.
2. `decide()`: a bus that slips into the lane beside ignores the car next to it at the bar; both waited for each other.
3. `World.on` says *where* on a crossing people are or will be (32 parts), not how many. A vehicle waits only for those in or heading into its own strip (`trodden()`).
4. After 15 s of standing for people at a crossing without a signal, those at the kerb let the vehicle go for 6 s (`World.gap` below 0).

Worse: people hit +13 %, by turning vehicles 1191 -> 1448, with 15 % more vehicles over the bars (see walkers.md). "Wrong way" 5 -> 41: single vehicles that pass a bicycle 2.4 to 2.7 m out, counted every half second; there before too.
Earlier the same evening:
- **Buses go straight on from a stop in a lane that only turns right** (`slip()` in `traffic.ts`, `bar` in `next()` of `traffic-crowd.ts`; no new field in the road table). The bus rolls to the bar. When the light is green and there is room behind the junction, the lane beside waits at its bar for a second (`hush()`) and the bus takes that lane's way, 16 m to move over. A bus that stands at its stop no longer keeps the 11 m to the lane's end from an earlier search for a gap (`eager`): that alone blocked a stop for minutes.
- Toy, 24 runs of 10 min (8, 13, 17 h, eight starts, one in rain), before -> after, with the bicycles below: buses gave up their line 103 -> 0, stops served 372 -> 523, people hit 2890 -> 1827 (by turning vehicles 1918 -> 1000: most of the difference were buses turning right where they should not), jams 40 -> 20, overlaps 71 -> 58, over 6 m/s2 48 -> 46. Worse: stops skipped 0 -> 4, a stop 75 m after the junction that the bus does not get over to in time.
- Tried and taken out: the bus looks for left-turners in its way before it moves over. 24 runs: jams 20 -> 62, stops served 521 -> 472. Nobody sees it coming while it waits, so it hardly ever gets its turn.
- **Bicycles** roll over the sidewalk at a lane's mouth at 2 m/s and pass people on a crossing at 1.4 m/s; they do not stop to look as cars do. One bicycle every 12 s from the toy's back lane: fastest at the mouth 5.3 -> 3.5 m/s.
- **The check for red lights** waits until the vehicle has left the junction (`within()`). Tried with two made-up cars: 9.5 m straight, 45 s of waiting, then right: counted before, not now; straight over at red: counted before and now.
- **Two runs with the same options now give the same result.** `walkers.ts` stopped filling after 5 and 9 ms by the clock, so a busy computer changed the outcome (`SPARE`, switched off in `run.ts`). All numbers with people below this section are from before that. One changed line still shuffles all that follows: compare sums of 24 runs, never one.
- The toy has a back lane that comes out on the wide street, a stop in a lane that only turns right, and bus rows as `pipeline/life/buses.py` writes them. `life.mjs --list N` prints N places of each fault instead of 4.

## The last edits were counted and taken back (24 Dec, stopped at the user's wish)
Buses changing lanes from a stop at the very end of a lane (`late`), 40 s of waiting, cars letting them in from 45 m: 10 min on snap7, 8 | 17 h, before -> after: jams at 492300 2 -> 13 | 10 -> 11, overlaps at 491270 56 -> 63 | 55 -> 70, buses seen the same. `traffic.ts` and `traffic-crowd.ts` are the state before them again; type check clean, not run again since.
New in `check-traffic.ts`: 'buses gave up their line' (per 10 min: 491270 12 | 8, 492300 4 | 4, 490000 0 | 0) and 'people hit, of these' (walkway on the carriageway / back lane / standing car / turning car / bicycle / other). The second has NOT been run with people yet.

## Counted, this state
- (on the Mac, before all of the above) 10 min, 17 h, both halves, public tiles of 12:04, at 492300,5456700 | 490000,5457400 | 491270,5459020: vehicles 1284 | 1090 | 2120; overlaps 55 | 69 | 110; red lights 0 | 3 | 2; off lane 0 | 1 | 6; over 6 m/s2 31 | 26 | 29; people hit 37 | 57 | 66; jams over 3 min 1 | 1 | 1; stops skipped 6 | 6 | 5; came up or vanished in view 0; median step 1.9 | 1.5 | 2.7 ms, worst 48 | 19 | 24 ms.
- 10 min, traffic only, on `data/work/life/traffic/snap7` (roads stage of 13:30), 8 and 17 h: overlaps 35 to 60, jams 1 to 2, but 10 at 492300,5456700 at 17 h (a queue in one narrow street). Buses seen against timetable: 38 (40.7), 36 (39.8), 15 (14.7), 12 (13.7), 14 (12.0), 16 (12.3).
- Walker in the narrowest lanes, car behind or towards him: stands at most 0.9 s. One touch, in a lane 1.5 m wide; that test walker never steps aside.
- Level crossings with the trains' real times: 0 vehicles on a closed one at 494163,5457439 and 492788,5459095. Blue lights: get through, slowly in full streets.
- User on foot in the browser (E Broadway): the car stops in front and waits. Pictures: `data/work/life/traffic/pics/foot.png`, `cycle.png`, `street1.png` (looked at).

## Second round of 25 December
- A car at the end of a dead-end street goes to the kerb and parks: all lamps off, nobody at the wheel (`PARKED` in `state.ts`, flag 16 in `looks.ts`), until nobody looks; then it is taken away. The check no longer counts it as a jam. Six runs of 10 min: jams over 3 min 52 before both rounds, 10 after the first, 5 now.
- Where vehicles touch people: 81 of 171 touches were at three spots, and all three are faults of place, not of driving: two lanes over the sidewalk's corner at 492676,5456860 (Main Street at Kingsway) and a bus queue too near the lane at 492352,5456709. `hits.mjs`-like grouping by place first, before changing how cars drive.
- Where vehicles overlap: 165 of 418 at two spots with lanes of the same direction 1.8 m apart (491760,5458000 and 499760,5453240).
- **Old city against new city, same code, 18 runs of 10 min each** (six places, 8.2, 12.6 and 17.3 h; the tiles of the morning against those of 13:28, after the new lanes, stop bars and walkways): overlaps 1,765 -> 643, people hit 383 -> 239, jams over 3 min 85 -> 38, wrong way 5 -> 0, stops skipped 86 -> 85, red lights run 47 -> 55, off lane 153 -> 350.
  - Six runs are too few to judge by: with nothing changed but two lanes, people hit went from 54 to 80. The numbers of six runs further up are to be read with that in mind.
  - Off lane is no fault one sees: 75 are cars halfway between two lanes 5 to 6 m apart (490200,5456760, where `crowded()` took out the middle one), 127 one e-bike that rides past something in one run.
  - Red lights: 43 of the 55 at 489440,5456800, where the lane that carries the light is 3.6 m long, shorter than a car (26 before).
  - Where it still happens: people at 490000,5457480 (16), 491280,5458760 (11), 489920,5457160 (11); overlaps at 499080,5453320 (44) and 490680,5458120 (26, mostly bicycles beside a trolley bus); jams at 498280,5456520 (6) and in one run a ring round the block at 492900,5456440 (17.3 h).

## Known faults
- 17 jams in 24 runs of 20 min are left in the toy town; each was not looked into.
- Real tiles of 25 December, 17 h, 10 min, both halves, at 491330,5458830 | 492750,5456250 | 490000,5457200: jams over 3 min 1 | 45 | 8 (at 17.2 h 2 | 29 | 14); overlaps 244 | 26 | 172, nearly all at 491757,5458006 and 490746,5458052 (lanes, not looked into); red lights run 0 | 3 | 9; buses seen against timetable 36 (40.5) | 14 (13.7) | 25 (20.8).
- The jam at 492750,5456250 is a ring of standing traffic round one block. It starts with one vehicle at 492851.6,5456474.2 (lane 3289 of 492000_5455500) that wants to turn left into a narrow two-way street (3290 -> 3057) and never gets in, over two and more greens, while others come out. Same with traffic only (15 jams in 5 min), so not caused by people. Not mended.
- Long vehicles swing their inner side over people who stand at the toy's square kerb corners. If real corners show it too: let them swing wider (`lean`, turns).
- R5 to Burrard counts 0 at its mark: it goes out of service at the stop at 491738,5459170 (mended, see the top; not run there yet). My message to the lead that this was only the mark lying at the terminus was wrong.
- People hit: partly walkways on the carriageway (`data/work/life/traffic/onroad.txt`), partly people walking into standing cars, partly cars turning right.
- Heights: hundreds to thousands of `steps in height`, from slopes of 20 to 40 % in the data. `ride()` rounds them off; it can't remove them.
- Red lights at 490090,5457157: slip lane without a light in the data. Those at 491570,5459306 are a fault of the check, not of the cars: right-turners who cross the bar at red, wait 25 s for a gap at the end of the straight first 8 m, and after 30 s and 9 m have not yet turned by .35 rad. Fixed in the check, not run there yet. (`onway.js` W=13249 shows it.)

## Next
1. Look at the new way of the buses on real tiles, where it only turns right: 10791 -> 10790 (R5), 18076 -> 18075 (14, 16, 20), 16103 -> 16102 (22), 17883 -> 17882 (7), lane numbers of snap7. A bus row whose next is the lane beside is all it needs.
2. Bicycles at the lane's mouth at 491439,5458601, the same.
3. A run with people on real tiles for the split of 'people hit'.
4. When the new road tiles are public: full count with both halves at 8, 13, 17, 22, 3 h, then drop the old `every` form, `BUS_PACE`'s guess and the N-line rule in traffic-crowd.ts / traffic-net.ts.
5. Delete in `data/work/life/traffic/`: `alt` (its links go to viewer/, remove with `rm -r`, no trailing slash), `sim-before`, `snap6`, later `snap7`. `cmp.sh` compares two states and needs `alt`.
