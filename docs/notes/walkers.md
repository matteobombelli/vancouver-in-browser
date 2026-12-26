# Walkers: where it stands (Windows PC, night of 24 to 25 December)

Code: `viewer/src/layers-lib/life/sim/` walkers.ts, walkers-net.ts, walkers-who.ts, walkers-steer.ts, toy-walks.ts, check-people.ts.

Fifth round, with the traffic (numbers in traffic.md), toy town only, 24 runs of 20 min, before -> after:
| people hit | by a turning vehicle | on a walkway on the carriageway | walked into a standing car | other |
|---|---|---|---|---|
| 1808 -> 2047 | 1191 -> 1448 | 345 -> 330 | 48 -> 17 | 220 -> 250 |
- 15 % more vehicles cross the bars now, because hardly any stand jammed. Touches at walking pace by turning cars fell (187 -> 74 in the step that brought positions on crossings); most of what is left are long vehicles whose inner side passes over people standing at the toy's square corners.
- People tell the traffic which part of a crossing they are on or heading for (`people()`, `ahead()`), and at the kerb let a vehicle go that has waited 15 s for them (`may()`).
- Tried and not kept: people at the kerb step back faster from the side of a vehicle (about 17 of the 24 runs, then stopped: hit by turning vehicles 890 -> 904, people into each other 3646 -> 4641).
- First count on real walks (490100,5457450, 17 h, 5 min, no traffic, 523 people): nobody on the road, 5 into each other, 26 outside the band, 9 off the ground, 4 waiting on the roadway.

Fourth round (24 Dec, evening, on the Windows PC), toy town only: the real places below were not counted again.
- 24 runs of 10 min, before -> after: people hit 1827 -> 791, by standing vehicles 573 -> 10, by turning ones 1000 -> 506; jams over 3 min 20 -> 15, bus stops served 523 -> 531. "Against the hand" 14 -> 22, stops skipped 4 -> 10.
- Cause: a turning car waits with its tail over the crossing, and people looked up only once on it. `round()` works from 2.5 m before a crossing until 2 m after it; `flank()` keeps people at the kerb and dogs off vehicle sides; `may()` says no while a standing vehicle leaves more than 2 m to walk round either end. Those who wait for that do not go into `people()`, or the vehicle waits for them and they for it. At a lane mouth one goes round after 5 s, seen only with a vehicle parked there on purpose.
- Locks: people and vehicles waited for each other in a circle, before this round too. In 20 min a crossing was jammed for over 60 s in 14 of 72 runs before, in 20 with the lines above, in none with `getOn()` (longest 40 s). Every wait of a person must end by the clock: a crossing closed "until it is empty" locked by itself.
- Test locks with runs of 20 minutes; 10 minutes hide most of them.
- Left: turning vehicles (about 260 in 12 runs), the toy seawall that lies on a road (about 90).
- About 7 % more work a step than before the round.

Third round, only the "before" count was made: people hit in 10 min at 17 h, tiles in `walkers/snap6/`, code (traffic too) frozen in `walkers/base/`:
- 491330,5458830: 81, of which 41 by standing vehicles
- 492750,5456250: 10, of which 2 by standing vehicles
- 490000,5457200: 46, of which 16 by standing vehicles

Real tiles of 25 December (region with lanes, before the walks mend of 06:32), 10 min, both halves, at 17.0 h and again at 17.2 h; tiles and code both differ from the "before" count:
- 491330,5458830: 58 and 30 (before 81); mostly turning cars, 18 of the 58 at 491325,5458935
- 492750,5456250: 6 and 8 (before 10)
- 490000,5457200: 42 and 42 (before 46); 17 and 14 of them on a walkway that a lane runs over
- One run each: 58 against 30 twelve minutes later shows how far single runs scatter. A fall at the first place is likely, at the other two not shown.
- By the lead's runs at 492300,5456700: 32 at 8 h, 74 at 13 h, 39 of these at 492676,5456865, where a junction lane runs over the sidewalk (see walks.md).

Next:
1. With real roads: the same count at the three places above, with runs of 20 minutes (10 minutes done, see above). First the lane mouth at 491298.8,5458910.6 (it had about 20 of the 81), then the crossing at 491686.6,5458846.4 and 491291,5458915.
2. Steps of 15 to 49 ms: earlier traces showed garbage collection after tiles change, or the thread waiting on a busy Mac. Measure again on a quiet Mac before changing anything.
3. "Against the hand" 0 to 9: those traced were people on corner pieces that touch a crossing (491954.5,5459098.0; 491119.7,5457993.0). 491031.1,5458754.0 not looked at.
4. Picture under an awning in rain: not made. `go.mjs E,N 17 1.5 --rain .35 --dry` lists who stands where (why 2 = pause).

Tools in `walkers/`: `LABEL=x SRC=$PWD/base/ TILES=$PWD/snap6/ ./hit3.sh 10` (leave SRC out for the live code; then `hits.mjs 1 < h-x-491330.txt.h` for places), `all.sh`, `places.sh`, `meet.mjs` (back lanes), `r.sh`.
