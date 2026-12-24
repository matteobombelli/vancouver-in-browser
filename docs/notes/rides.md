# Rides: where it stands (24 December, stopped at the user's word)

Type check clean. The published table (`viewer/public/tiles/rides`, 15:28, 226 KB, before that 211 KB) fits the code in the viewer and the pipeline files. The one before is kept in `data/work/life/rides/before/` (`all.1427.bin`, `index.1427.json`).
Scripts in `data/work/life/rides/`, run with `PYTHONPATH=. .venv/bin/python -W ignore`. Never two browsers at once.

## Boats: the fuller harbour is published
- 97 trains, 367 boats, 6 kinds of flight, waiting passengers. `rides_check` passed: no trains and no boats touch each other, nothing jumps; 6 of 500 boat courses come up to 0.8 m into something drawn (3 m raster). Aircraft: least room 540 m aside with 139 m in height.
- `harb.py` (strict count: about 13 pixels high or 19 long), 10 and 14 h: 7 of 23 places still fall under 6 at some moment. The lead's view has 4 at the least, 6 on average (was 2 and 3); CRAB Park the same; Coal Harbour quay 1 to 2 at the least, 4 on average.
- Pictures looked at: `pic/k3.jpg` (Canada Place, lead's view, English Bay; its CRAB Park camera stands under a container crane, move it to about 492640,5459300) and `pic/k4.jpg` (marinas).
- Best three marinas, right for this table (a new boat search shifts the times, look again then): Coal Harbour `?at=490861,5459856,18,15,-11&hour=14`, Burrard Bridge `?at=490048,5457899,18,15,-11&hour=14`, False Creek at Creekside `?at=492343,5457750,18,315,-11&hour=14`.
- Container train: `?at=508245,5450235,16,300,-8&hour=11`, 1 to 3 min after opening. SeaBus: `?at=492960,5460420,30,16,-8&hour=14`.
- Open: marinas in rain and at night, platforms at 3 h. Milltown still has moments without a boat under way.

## Boarding: taken back, nobody boards in the viewer
- `boarding.sh` (read through and corrected) was applied once: type check clean, never seen running, then taken back. The files from before are in `before/*.1530`.
- To go on: run it, add `from pipeline.life.rides_folk import FLOATS` to `rides_water.py`, then `bt1.py` (20 min), `fk.py`, `sv1.py gates` together: the SeaBus gets doors and new berths in the table.
- `folk.pk` was made with the new SeaBus places: without boarding run `fk.py` again before `sv1.py`.
- Then a check without pictures (every edge, one hour: distance between people, closed doors, time per frame), two boardings from close up (above ground, SeaBus), and the cost again with `cost.mjs` (limit 0.2 ms; before boarding 0.04 to 0.07 ms).

## Stations (only after the lead's word that the big run is over)
- Seven new ones are written in `new_stations.py`, dry pictures looked at: insert before `ALL` in `landmarks/skytrain-stations/build.py`, give `expo()` a parameter `low=False` with `s.guideway(low=low, walk=False)`, extend `ALL`, then build the slugs stadium-, main-street-, commercial-, commercial-millennium-, 29th-avenue-, vcc-clark- and marine-drive-station.
- Canada Line platforms to rail + .81, edge 1.4 m from the track's centre: Aberdeen is 0.32 m and Lansdowne 0.25 m too low.
- Horseshoe Bay: take the big ship out of `landmarks/horseshoe-bay-terminal/build.py` (keep `A`, `T`, `f`, `slim`); the Nanaimo ferry then sails by itself.
- Recheck the decks with `d6.py`; level-0 subway drawn as a deck at 504636 to 505003, 5455735 to 5455742 (`decks.py`).
- Last: `python -m pipeline.life.rides` (15 to 20 min), all checks.
- Until then `footprints.py`, `reconstruct.py`, `decks.py`, `cuts.py` and `levels.json` stay as they are.

## The two rail steps (found by the lead, not looked at by me)
After the lead's word run `data/work/life/lead/seams.py` again first (10 s); some of the files compared are older than the corrections. Mend what is left for cls 'rail', so that trains and track run through on one height:
- 494273,5457000: 13.56 m in 493500_5455500, 7.28 m in 493500_5457000
- 492080,5458500: 13.63 m in 492000_5457000, 10.94 m in 492000_5458500
- small: 507000,5455379: 55.36 and 55.25 m
