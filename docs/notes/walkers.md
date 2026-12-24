# Walkers: where it stands (24 Dec, 15:40)

Code: `viewer/src/layers-lib/life/sim/` walkers.ts, walkers-net.ts, walkers-who.ts, walkers-steer.ts, toy-walks.ts, check-people.ts. Nothing was edited in the third round; the last edit is from 14:28.

Third round, only the "before" count was made: people hit in 10 min at 17 h, tiles in `walkers/snap6/`, code (traffic too) frozen in `walkers/base/`:
- 491330,5458830: 81, of which 41 by standing vehicles
- 492750,5456250: 10, of which 2 by standing vehicles
- 490000,5457200: 46, of which 16 by standing vehicles

Next:
1. Standing vehicles. Worst spot: the lane mouth at 491298.8,5458910.6 (about 20 of the 81), then the crossing at 491686.6,5458846.4 and 491291,5458915. Idea, not tried: `may()` returns false while a standing vehicle covers the crossing and leaves no 1 m to pass; `round()` also for mouths and the sidewalk pieces next to them.
2. Steps of 15 to 49 ms: earlier traces showed garbage collection after tiles change, or the thread waiting on a busy Mac. Measure again on a quiet Mac before changing anything.
3. "Against the hand" 0 to 9: those traced were people on corner pieces that touch a crossing (491954.5,5459098.0; 491119.7,5457993.0). 491031.1,5458754.0 not looked at.
4. Picture under an awning in rain: not made. `go.mjs E,N 17 1.5 --rain .35 --dry` lists who stands where (why 2 = pause).

Tools in `walkers/`: `LABEL=x SRC=$PWD/base/ TILES=$PWD/snap6/ ./hit3.sh 10` (leave SRC out for the live code; then `hits.mjs 1 < h-x-491330.txt.h` for places), `all.sh`, `places.sh`, `meet.mjs` (back lanes), `r.sh`.
