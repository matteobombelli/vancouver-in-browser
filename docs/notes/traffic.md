# Traffic: where it stands (24 Dec, stopped at the usage limit)

Files: `viewer/src/layers-lib/life/sim/traffic.ts`, `traffic-net.ts`, `traffic-crowd.ts`, `check-traffic.ts`, `run.ts`, `toy.ts`, `viewer/tools/life.mjs`. Type check clean. Nothing committed.

## The last edits were counted and taken back (24 Dec, stopped at the user's wish)
Buses changing lanes from a stop at the very end of a lane (`late`), 40 s of waiting, cars letting them in from 45 m: 10 min on snap7, 8 | 17 h, before -> after: jams at 492300 2 -> 13 | 10 -> 11, overlaps at 491270 56 -> 63 | 55 -> 70, buses seen the same. `traffic.ts` and `traffic-crowd.ts` are the state before them again; type check clean, not run again since.
New in `check-traffic.ts`: 'buses gave up their line' (per 10 min: 491270 12 | 8, 492300 4 | 4, 490000 0 | 0) and 'people hit, of these' (walkway on the carriageway / back lane / standing car / turning car / bicycle / other). The second has NOT been run with people yet.

## Counted, this state
- 10 min, 17 h, both halves, public tiles of 12:04, at 492300,5456700 | 490000,5457400 | 491270,5459020: vehicles 1284 | 1090 | 2120; overlaps 55 | 69 | 110; red lights 0 | 3 | 2; off lane 0 | 1 | 6; over 6 m/s2 31 | 26 | 29; people hit 37 | 57 | 66; jams over 3 min 1 | 1 | 1; stops skipped 6 | 6 | 5; came up or vanished in view 0; median step 1.9 | 1.5 | 2.7 ms, worst 48 | 19 | 24 ms.
- 10 min, traffic only, on `data/work/life/traffic/snap7` (roads stage of 13:30), 8 and 17 h: overlaps 35 to 60, jams 1 to 2, but 10 at 492300,5456700 at 17 h (a queue in one narrow street). Buses seen against timetable: 38 (40.7), 36 (39.8), 15 (14.7), 12 (13.7), 14 (12.0), 16 (12.3).
- Walker in the narrowest lanes, car behind or towards him: stands at most 0.9 s. One touch, in a lane 1.5 m wide; that test walker never steps aside.
- Level crossings with the trains' real times: 0 vehicles on a closed one at 494163,5457439 and 492788,5459095. Blue lights: get through, slowly in full streets.
- User on foot in the browser (E Broadway): the car stops in front and waits. Pictures: `data/work/life/traffic/pics/foot.png`, `cycle.png`, `street1.png` (looked at).

## Known faults
- R5 to Burrard counts 0 at its mark: it goes out of service at the stop at 491738,5459170 (see above). My message to the lead that this was only the mark lying at the terminus was wrong.
- People hit: partly walkways on the carriageway (`data/work/life/traffic/onroad.txt`), partly people walking into standing cars, partly cars turning right.
- Heights: hundreds to thousands of `steps in height`, from slopes of 20 to 40 % in the data. `ride()` rounds them off; it can't remove them.
- Red lights at 490090,5457157: slip lane without a light in the data. Those at 491570,5459306 are a fault of the check, not of the cars: right-turners who cross the bar at red, wait 25 s for a gap at the end of the straight first 8 m, and after 30 s and 9 m have not yet turned by .35 rad. The check should wait until the vehicle has left the junction. NOT fixed. (`onway.js` W=13249 shows it.)

## Next (nothing of 1 to 3 is begun)
1. Buses on their line go straight on from the stop's lane where it only turns right: 10791 -> 10790 (R5), 18076 -> 18075 (14, 16, 20), 16103 -> 16102 (22), 17883 -> 17882 (7), lane numbers of snap7. Probably no new field in the road table needed: the row's next is the lane beside, take that lane's way on.
2. Bicycles give way to people at walkway crossings at a lane's mouth (491439,5458601): the `!bike` exceptions in the people block of `decide()`.
3. The check for red lights (see above), and a run with people for the split of 'people hit'.
4. When the new road tiles are public: full count with both halves at 8, 13, 17, 22, 3 h, then drop the old `every` form, `BUS_PACE`'s guess and the N-line rule in traffic-crowd.ts / traffic-net.ts.
5. Delete in `data/work/life/traffic/`: `alt` (its links go to viewer/, remove with `rm -r`, no trailing slash), `sim-before`, `snap6`, later `snap7`. `cmp.sh` compares two states and needs `alt`.
