# Walks: where it stands (Windows PC, night of 24 to 25 December)

Code: `pipeline/life/walks*.py`, `table.py`, `viewer/src/layers-lib/life/table.ts`. The tiles built on the Mac are not here; every tile has to be built once on this PC.

## To run, in this order
1. `life.walks` on all 266, when cars, shoreworks, bridges and terrain of the tile and those around it are there. By follow, or by hand `.venv/bin/python -m pipeline.life.walks SRC`. A tile needs the raw net and the gates of its west and south neighbours: **go from the south-west to the north-east**, then they are there already. In any other order it is right too, only slower; two jobs never make the same one (`once()` in walks_net.py locks).
2. After the last roads build: `.venv/bin/python -m pipeline.life.walks --over SRC ...` on all (follow: `life.over`).
3. `.venv/bin/python -m pipeline.life.walks_check [--list] SRC ...` on all. `joints wrong` at a tile's edge = a neighbour was built with other data: build that one again.

## Time and memory
Densest tile (490500_5458500, 3429 ways), machine under load (12 to 14), two rounds one after the other, seconds:
| | from nothing, with both neighbours | the tile alone, neighbours ready |
|---|---|---|
| code before | 275, 218 | 135, 100 |
| code now | 216, 121 | 120, 68 |

The rounds differ as much as the codes do: count on 70 to 120 s for a dense tile. 489000_5457000 took 47 s with its neighbours ready. Other sizes of tile were not measured.
Most memory 1.3 GB (2.1 GB with the code before). A tile of water takes about 10 s of its own.

## What changed on this PC
- **Size.** `table.py` stores numbers in the shortest of four ways, two of them with the bytes apart (`how` in the header; table.ts reads all, old files too). With a coarser `TOL` dense tiles are 104 to 124 KB zipped, before up to 157 (limit 130). Round trip of 353 arrays the same in Python and Node.
- **Decks.** A tie from the end of a deck's sidewalk may bend round the end of a parapet (`ties()`). The raised strip of a road deck gives way to the map's own footway on the same deck (`alone()`): before, two lines ran 1 m apart on 10 % of the deck ways of 489000_5457000. `level()` agrees with the drawn meshes to 1 cm (three tiles).
- **Speed.** Decoded meshes are kept once for all tiles (`data/work/life/walks/f32`), map layers read once a run, `cover()` works in small pieces. Compared with the older code, before `alone()` came in: raw nets and gates of three tiles and the whole table of 490500_5458500 are the same.
- **Edge of the road (25 December, 05:00).** People get a way along the edge of a street only where it has no sidewalk. That used to be asked within 2.4 m of the kerb, so a sidewalk behind a strip of grass did not count: 390 of 1,623 km of such ways in 137 tiles ran beside a sidewalk (within 8 m). Now a way within 9 m behind the kerb counts too (`edges()`). In quiet streets (486000_5454000, 489000_5452500) that halves them, 38 to 19 and 36 to 17 km; sidewalks stay as they were.
- **Decks at a tile's edge.** Each tile fits a bridge deck to its own cut of the scan, and that fit runs wild outside the tile. Heights outside now come from the tile that draws them (`built()`), so both sides find the same sidewalk. An end whose nearest neighbour is joined to something else already is joined to it too (`attach()`), and the two ends at a joint may differ by 0.75 m in height (`STEP`), because the drawn decks dip there.
- Because raw nets follow the date of the code, these changes make all of them stale: build all 266 again.
- Empty tiles: two that are all water end with "nobody walks here"; 487500_5460000, nearly all water, gives 106 ways. 489000_5472000 and 481500_5451000, which failed once on the Mac, had no input here yet.

## Looked at and measured
25 December, 05:10 to 05:45, final bridges, shoreworks, terrain and cars, new code, built in a scratch folder, without roads (no lanes, no `--over`):
| Tile | km | in one piece | loose ends | waiting places on the carriageway | zipped KB |
|---|---|---|---|---|---|
| 489000_5455500 | 78.7 | 100 % | 41 | 1.30 % | 82 |
| 490500_5455500 | 90.1 | 100 % | 80 | 1.61 % | 105 |
| 492000_5455500 | 96.0 | 99 % | 86 | 1.37 % | 111 |
| 489000_5457000 | 76.5 | 98 % | 147 | 1.38 % | 101 |
| 490500_5457000 | 82.3 | 98 % | 176 | 0.68 % | 121 |
| 492000_5457000 | 80.3 | 98 % | 133 | 0.68 % | 100 |
| 489000_5458500 | 61.7 | 100 % | 43 | 0.62 % | 84 |
| 490500_5458500 (shore, downtown) | 77.1 | 99 % | 141 | 0.59 % | 124 |
| 492000_5458500 | 43.2 | 99 % | 79 | 0.96 % | 66 |
| 490500_5463000 (hill) | 49.8 | 89 % | 229 | 3.27 % | 67 |

The nine pass walks_check, joints wrong 0 in all ten; the hill tile fails on "in pieces" (89 %) and 3 curls, and did so with the old code too (90 %, 4). Heights are off by 0.9 cm (half) and 3.3 to 3.4 cm (95 %). 41 to 136 s a tile, once 208 s (490500_5455500; 94 s in another round), and 0.9 to 1.6 GB on a busy machine, more when the neighbours' raw nets are missing.
Three tiles (490500_5458500, 492000_5457000, 490500_5463000) and 489000_5455500 were built just before the last change (`STEP`), which only touches ends of deck ways.
Drawings looked at: Granville Bridge, east sidewalk at 490500,5457920, whole; its south end, whole but for the 47 m below; a street with grass strips at 489700,5456000, ways on the sidewalks only.
Tile edges, 130 tiles with the old code: 272 of 4,680 gates had no way to go on in the next tile. On four edges counted with both codes: 31 before, 2 now; for the region see below.
People without traffic, 17 h (older tiles): 10 min at 492300,5456700 (485) and 491270,5459020 (1517), nobody on a road.

### The whole region, 25 December, 06:14 to 06:40, with lanes and `--over` (before the mend "between two carriageways" below)
266 tiles, 9,572 km: 120 pass, 12 are empty, 134 fail (some for two or more reasons); joints wrong 0 and no roads newer than `--over` anywhere.
- crossings over no lane 61 tiles (1,402 of 41,009 crossings; mostly outer tiles), m on a carriageway 55 (8.6 km of 9,572), jumps in height 26 (30 places), lines that curl 21, waiting places on the carriageway 14, crossing ends off the kerb 11, in pieces 9, height off 2, spots, on the carriageway and loose ends 1 each. 65 of the 134 fail only for reasons that need lanes.
- "m on a carriageway" means a lane's middle runs over a walkway. In four of the worst tiles (481500_5455500, 496500_5461500, 502500_5451000, 489000_5457000; 592 m) only 3 % of it is walkway on drawn carriageway, 42 % is on a sidewalk and the rest on other ground: there the lanes leave the road. Not looked at in the other 51.
- In pieces: 498000_5461500 76 %, 489000_5448000 and 508500_5452500 69 %, 484500_5455500 83 %, 496500_5464500 85 %, 493500_5464500 87 %, 487500_5455500, 499500_5454000 and 490500_5463000 89 %. Not looked into.
- Tile edges: 303 of 7,281 gates (4.2 %) have no way to go on. In the published tiles 793 of 16,692 ends at an edge (4.8 %) stop there, 762 of them sidewalks; most in 487500_5464500 (19).
- **Mend, in the code since 06:32, tiles not made yet when this was written:** the rule "nobody walks along a median" dropped every narrow strip of pavement, also sidewalks with a carriageway on one side only. `between()` asks for one on both sides. Tried on three tiles: 487500_5464500 44.1 -> 49.9 km, 501000_5449500 42.1 -> 44.2, 490500_5457000 82.3 -> 83.0; ends without a partner on six edges 23 -> 6; drawings of the added ways looked at. The count above has to be made again after the next round.

**Not done:** the seawall round the Convention Centre with the new shoreworks was not judged (two pictures from bad places).

## Bus stops, waiting places, crossings (25 December, 10:30; region made again 12:55, numbers below)

- **Poles.** 347 served stops had nothing within 25 m: 315 are not in OSM, 31 were lost in `furniture.pack` (under a drawn building, on a platform mapped as a path, moved too far), 1 had another form. `pipeline/furniture/stops.py` now joins OSM's stops and TransLink's one to one and adds the rest at the kerb on the right of the bus. A plain sign, no marks. A shelter only where OSM says so: TransLink's file has none, so a stop that OSM lacks gets none.
- Tried on the 118 tiles they lie in: every stop has its pole but one (10972, Production Way Bay 2, 27.7 m off). 11641 (Capilano Rd at Fullerton) has one 30.5 m from TransLink's point, which lies in a car park, on the southbound side: wrong, left so. 16 of the tiles fail the check for lamps, with the same numbers as before.
- Lonsdale Quay: a drawn building covers the bus loop, so 8 poles stand at its edge, 16 to 42 m from a drawn road, and nobody waits there.
- **Waiting places.** Nobody waits nearer than 2.1 m to the middle of a lane at the same height (back lanes and bicycle lanes 1.3 m: `LANE`, `NARROW` in walks.py). `life.walks` lays out 8 spare places a stop and keeps them in `data/work/life/walks/spots`; `life.over` picks, because only it knows the lanes. Without that file (a tile made before) `over` leaves the places as they are: run `life.walks` first.
- Region before: 2,426 of 79,812 places too near, 1,914 of them at stops. Four tiles made with the rule: 337 before, 0 after; places at stops 1,891 to 1,807. Four stops there lost everybody: their only free places lie on a bicycle track (492728,5456590; 493870,5462287; 493904,5462240; 493768,5462508).
- **Bands beside a lane.** `beside()` in walks.py takes the part of a walkway's band that a lane alongside sweeps (1.6 m from its middle; people walked there, not only stood). Ways on the road itself are left alone: trimming those too went with 11 jams in one run.
- Simulated round Broadway and Ontario, 10 minutes, one run each: people hit within 20 m of the stop 13 to 1 (17 h) and 5 to 0 (12 h); in the whole run 49 to 16 and 42 to 38. One run each says little about the whole.
- **"Lanes through crossings not named".** 143 of 150 were lanes that end at the stop bar: the crossing belongs to the lanes that go on, those name it, and cars do stop. The check was wrong and now asks for that. One more was the same; 6 were real (height compared at the crossing's first point, or a lane under it for less than 1 m), mended in `over()` and tried on their six tiles.
- **Jumps in height** (about 30): nearly all lie on drawn ground that climbs that steeply itself. Not changed.

## Cars that waited on a crossing (25 December, 11:50; region made again 12:55, numbers below)

- **Cause.** Region, published tiles of 09:56: 20,069 street lanes stop at a junction with a crossing near; 4,077 ended inside the crossing's drawn width, 3,496 of them within 0.6 m of its middle. 3,710 of the 4,077 lie at crossings where nothing is painted: `turns.py` knew only painted ones and put the end at a painted bar (1,041) or at a guess (2,658). The walkways are right: where both are there, walkway and painted crosswalk mostly lie within 0.3 m of each other.
- **Rule** (`behind()` in `pipeline/life/turns.py`, written in by the roads job): a lane ends 0.8 m before the crossing, painted or only walked on, at most 8 m further out than before. `pipeline/life/walks_cross.py` gives the crossings from the finished tiles of `life.walks`; where there is no such tile, nothing changes. So for a build from zero: `life.walks`, then `life.lanes`, then `life.over`.
- Six tiles, before and after: car's front on a crossing 206 to 15 of about 1,675, only its body on it 52 to 20, less than 0.6 m before it 110 to 5; back lanes 25 to 1 of 921. `roads_check` about level (sharp 109 to 99, next 66 to 55, touch 297 to 301, height 169 to 172, parked 2 to 4), bus lines the same.
- Left: signals between junctions, legs without a hard edge, ends moved again by `fit()`. At 493033,5456857 and 493021,5456864 `taper()` moves the end almost 20 m too far back.
- **Painted in the wrong place** (`streets.pack`, not changed): of 7,918 painted stop bars 2,644 lie on a crossing (2,134 of these crossings are unpainted) and 635 beyond it, in 173 tiles; they would have to go back by 2.4 m (median). Until then cars stop visibly before such a bar. Of 10,168 painted crosswalks 1,407 have nobody walking on them. Lists: `data/work/life/walks/bars/bars_on_crossings.csv`, `crosswalks_unused.csv`.

## The region after the run of 25 December, 12:55 (counted 12:56 to 13:30; before = the tiles of 09:56)

- **Cars at crossings.** About 20,170 street lanes wait at a crossing. Car standing on it 3,809 to 323, with its front on it 2,868 to 134, front less than 0.6 m before it 1,670 to 39. Against painted crosswalks alone (9,430 lanes): on it 487 to 269. Back lanes and service roads 409 to 48 of 13,400. (A car is taken to stand 0.5 to 4.9 m behind its lane's end; nothing simulated for this.)
- What is left: 371 lanes in 253 places, list `data/work/life/walks/bars/cars_on_crossings_left.csv`. 133 of the 323 street lanes are 3 to 6 m long, a stub between two junctions with no room further back. Worst: 497065,5462298 (6 lanes); 499672,5455774 (5); 491123,5450610 (5); 490354,5448467 (4); 494604,5453320 (3); 491279,5458744 (2).
- Painted bars that lie on a crossing are still there (`streets.pack` has not changed): cars now stop before them.
- **Bus stops.** 4,186 served stops: 347 had no pole within 25 m, now 2: 59315 Production Way Bay 2 (505955,5455673; nearest 30.7 m) and 59990 Capilano Rd at Fullerton (491324,5463790; 30.2 m). `roads_check` finds 2 as well. 92.5 % have theirs within 10 m. Four new ones looked at in the viewer (Main at 39th, Ewen Ave at McGillivray, Inglewood at 13th, No. 5 Rd at McNeely): each at the kerb or the edge of the road.
- People wait within 15 m of 3,793 stops (before 3,721; 70 lost everybody, 142 won somebody), 19,038 places at stops (19,755).
- The sign on the poles carries a white T on blue (`busStop` in viewer/src/layers-lib/things/models.ts, older than the new poles). TransLink's sign has one too: to be judged against "no marks".
- Broadway at Ontario, 17 h, two pictures: cars wait clear of the crosswalk, people cross inside the marks, nobody waits in the road.
- **Waiting places nearer than 2.1 m to a lane:** 2,426 to 0, the same count as in the morning. `walks_check` still names 10 in 3 tiles; the ones looked up stand at 2.10 m, so that is rounding.
- **`walks_check`, all 255 tiles with walks:** 120 pass, 135 fail (06:14: 120 pass, 134 fail, 12 empty, with an older version of the check, so not strictly the same). No better as a whole. Joints wrong 0, crossings that end in the road 0, lanes through crossings not named 0.
- Tiles that fail, 06:14 to now: crossings over no lane 61 to 60 (1,402 to 1,555 crossings, of 41,009 and 42,908), m on a carriageway 55 to 53 (8.6 to 8.4 km, of 9,572 and 9,882 km), jumps in height 26 to 29 (30 to 34 places), lines that curl 21 to 23, waiting places on the carriageway 14 to 5, crossing ends off the kerb 11 and 11, in pieces 9 to 10.
- Worst for m on a carriageway: 507000_5449500 (236 m, e.g. 507156,5450412), 484500_5466000 (235 m, 484647,5466393), 481500_5455500 (185 m, 481664,5455959), 496500_5461500 (160 m, 497948,5462207). Not looked into.

## Known faults
- Granville Bridge, west side, south end: 47 m without a sidewalk between 489994,5457458 and 489973,5457416, where the south-west ramp joins. Still so with the decks of 25 December, 11:17. The drawn deck has no raised sidewalk for about 35 m there, and OSM's sidewalk runs 2 to 3 m outside its west edge (three cross-sections), over nothing. A matter of the drawn bridge: the deck has to be wider there and carry the sidewalk. Left open on purpose: a tie would lead 47 m along the roadway.
- Loose ends on the ramps at the north end (490528,5457990; 490539,5457956; 490499,5457923), 3 to 12 m each.
- Lanes that cut the corner of a pavement; in the places looked at the walkway is on drawn pavement. Worst for people: junction lanes 3752 and 3706 of 492000_5455500 (18.9 m each over the sidewalk at 492676,5456855) and 3189 of 489000_5457000 (tip of an island, 490212,5457067). A matter of the lanes, not of the walks.
- Bands of 0.9 m and less between poles at some corners: the drawn gaps.
- A few loops of under 1 m at ends of ways ("lines that curl", up to 1 + 0.1 % allowed).
- In the hills 40 to 90 % hung together on the Mac (pavement comes and goes there); here one tile, 89 %.
- 490500_5463000, south edge: a street runs right along the edge of the tile, 4 and 11 ways end there without going on.
- Dunsmuir Viaduct, west end (492000,5458523 and 492042,5458500): the two tiles lead the sidewalk along lines 4 m apart, so it breaks at the tile's edge.
- Drawn bridge (not walks): Granville Bridge at 490501,5457920 has a slit of about 1 m and a dip of 0.4 m in the deck, at the tile's edge.
- The date of a file decides whether a raw net is made again. A copy of the code made without keeping dates (`cp -r`) makes `ways.table()` and `painted.kept()` write their files in data/work again: use `cp -rp` for trials.

REAL: sidewalks, paths, crossings, signals, shop and main doors, stops, benches, cafe sets, pitches, playgrounds, parks. INVENTED: how many people, who stands where and does what, a door for every third home.

## Nobody on the road (26 December 2026)
Matteo saw people walking on roads. Counted against the DRAWN street (`python -m pipeline.life.walks_seen`, on what `viewer/tools/life.mjs --dump` wrote), never against the walkways' own books. The causes, and what holds now:
- Crossings are only where one may cross: on painted stripes, and square over a small street without lane lines, right beside a junction. Lines that cut slanting over a street, crossed in the middle of a block or ran over the mouth of a lane are gone.
- Nobody walks in back lanes or along a roadway. A street without a sidewalk on either side gets a way on the grass, `VERGE` (1.15 m) behind the kerb, round the corners with it; none along a motorway, across a bank or between a street and a railway close by.
- A lane that sweeps over the walkway's edge narrows it (half a bus and half a person from its middle line).
- Places to wait lie behind the kerb and out of the reach of a bus that swings round the corner (`walkers.ts`).
- Decks: people walk where `bridges/edges.py` says there is a sidewalk.
