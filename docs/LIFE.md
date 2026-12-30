# Life: everything that moves

What the user asked for: "add busses, cars, pedestrians, bicycles, birds, etc. Fill the city with life." Before that, and still true: as faithful as possible, but also performant.
Read `docs/CONTRACTS.md` first (coordinates, layers, day and night, how to judge your work, quick commands). This page comes on top of it and wins where they differ.

**The test:** would someone who lives here believe it? Cars keep to the painted lanes, stop at the red lights that are drawn, turn without cutting the corner, wait for people on a crosswalk. Buses run the real routes, stop at the real stops and say where they go. People walk on the sidewalk, not through poles, trees or each other, and cross on the walk signal. Nobody floats, sinks, slides, pops up in view or walks into a wall. Robson at noon is full; a cul-de-sac in Dunbar has one person with a dog; at 4 am there is hardly anyone.

**Real first:** lanes, signals, stops, routes, crossings, tracks from our data. How many, how fast, who and when is invented: keep it plausible, and say so in the report. No logos, brand names or advertising. People are an ordinary mix of ages, builds, skin tones and clothes, the same mix everywhere: no caricatures, nobody recognisable, everyone fully dressed for a mild late-September day.

## How it fits together
```
pipeline/life/roads.py  -> tiles/roads/SRC.bin   lanes, turns, signals, bus routes and stops
pipeline/life/walks.py  -> tiles/walks/SRC.bin   where people walk, cross, go in, sit and stand
pipeline/life/rides.py  -> tiles/rides/          tracks and courses: SkyTrain, trains, SeaBus, ferries, small boats, seaplanes, airliners
pipeline/life/nature.py -> tiles/nature/         where birds and other animals are
viewer/src/layers-lib/life/
  table.ts    reads those files          state.ts   the layout of what the simulation hands over
  host.ts     loads tiles round the camera, runs the worker, keeps two states in textures so that the graphics chip moves things between them
  life.worker.ts, sim/world.ts           the simulation's shell; sim/traffic.ts vehicles and bicycles; sim/walkers.ts people
  vehicles/   models and materials       people/     bodies, clothes, gait
viewer/src/layers/  traffic.ts  people.ts  birds.ts  rides.ts        one layer each, so that tools can leave one out
viewer/src/core/pace.ts                  the signals' clock (same sums as the drawn lenses) and how busy each hour is
```
- **The simulation runs in a worker, 10 steps a second** (`STEP` in state.ts). Each vehicle or person has a slot that it keeps while it lives. After each step the worker hands over one array for vehicles and one for people; the host puts them into textures; the vertex shader reads the last two states and moves everything smoothly between them. So the main thread does no work per thing per frame.
- **Time** is `day.u.uDayTime` (seconds, real speed, also when the user plays the day fast). The hour only sets how many are about and what lights are on.
- **Only round the camera.** Lanes and walks load within about 1.6 km, people within 450 m, always after the view itself is complete. Nothing is listed or looped over for the whole region, except the small index files and `rides`.
- **Newcomers never appear in view close by.** They come in where the simulated area ends, round a corner, out of a door, or fade in beyond 250 m. When the camera jumps, the place is filled at once in a state that has run for a while.
- **A person on foot (the user)** is an obstacle to everyone: cars stop, people walk round.

## Files: `pipeline/life/table.py` (`write`, `read`), one per source tile

Whole-number columns are stored as differences by themselves wherever that zips smaller; both readers undo it. Rows in a sensible order (along a line, by lane) make files smaller.
Coordinates of polylines: `xz` i2 (n, 2) in steps of 0.05 m from the tile's CENTRE in world x and z (so a line may reach 880 m beyond the tile); `y` u2 in steps of 0.025 m above -50 m: the height of the surface as drawn (decks, ramps, kerbs), within 4 cm. Points where it bends or climbs, at most 25 m apart, thinned to 5 cm.
**A ref** (u4) points at a row in another tile's table: `slot << 24 | row`; slot 0 is this tile, slot k is the k-th name in the tile's note `near` (JSON list in index.json). `0xffffffff` = none.
Lists of lists: `next0` u4 (rows + 1) says where row i's part of `next` starts.

### `roads` (one row = one lane, one way, driven from its first point to its last)
| Array | Type | What |
|---|---|---|
| `first` | u4 (L+1) | first point of each lane in `xz`, `y` |
| `kind` | u1 | 0 street, 1 turn or way through a junction, 2 motorway or ramp, 3 back lane, 4 service road or car park, 5 bicycle lane or track, 6 bus only |
| `allow` | u1 | 1 cars, 2 trucks, 4 buses, 8 bicycles, added up |
| `speed` | u1 | km/h |
| `width` | u1 | dm that are free for driving here (parked cars taken off) |
| `left`, `right` | ref | the lane beside it in the same direction, if one may change to it |
| `against` | ref | the lane of oncoming traffic that shares this ground where the street is too narrow for two (parked cars on both sides): only one at a time |
| `next0`, `next`, `share` | u4, ref, u1 | where it goes on, and the share of traffic (0-255) |
| `end` | u1 | how it ends: 0 goes on, 1 signal, 2 stop sign, 3 give way, 4 all-way stop, 5 dead end, 6 edge of the data, 7 signal for people only (red for traffic when someone crosses) |
| `sig` | u1 (L, 3) | offset, axis, axes for `signal()` in core/pace.ts, exactly those of the drawn signal heads (`phase` records of the furniture layer) |
| `turn` | u1 | for kind 1: 0 straight on, 1 left, 2 right, 3 U-turn |
| `foe0`, `foe`, `foe_first` | u4, ref, u1 | other ways through the junction that cross or join this one; `foe_first` 1 = I give way to it. Two ways whose signals are on different axes have 0 on both sides, except a right turn on red that joins a lane (1). Where they cross, the simulation works out itself |
| `flow` | u1 | vehicles an hour in the busiest hour, / 10 |
| `bus` | u4 (B, 3), sorted by lane | lane, route number in the note's `routes`, ref of the lane where that route goes on |
| `stop` | u4 (S, 5), sorted by lane | lane, dm along it, 0 (free), 0 (free), dm from the lane's line to the kerb on its right there (0 = unknown). Which routes serve stop i: `stop_for0` u4 (S+1), `stop_for` u1, numbers in the note's `routes` |
| note `routes` | JSON | [{ref, to, trolley, long, night, hour}] : number, the sign on the front (TransLink's own words), on wires?, articulated?, night bus?, `hour`: 24 whole numbers, buses an hour on an ordinary weekday in each hour of the day (0 = none runs). One entry per line, direction and destination, so a short run has its own. From `vec/gtfs_lines.parquet` (`pipeline/life/timetable.py`, TransLink's timetable) |

### `walks` (one row = one stretch of walkway, walked both ways)
| Array | Type | What |
|---|---|---|
| `first` | u4 (W+1) | first point in `xz`, `y`, `band` |
| `band` | i1 (n, 2) dm | free room to the left (negative) and right of the line at each point: poles, trees, benches, bins, signs, steps, walls, planters, café tables, parked cars, with 0.25 m to spare |
| `kind` | u1 | 0 sidewalk, 1 paved path, 2 trail, 3 crossing, 4 square or mall, 5 stairs, 6 seawall, 7 beach or lawn, 8 pier or dock, 9 platform |
| `link0`, `link` | u4 (2W+1), ref | what joins at its start (row 2i) and its end (2i+1): ref with row = stretch * 2 + end |
| `crowd` | u1 | people per 100 m in the busiest hour, x 5 |
| `rhythm` | u1 | 0 walk, 1 leisure, 2 evening (core/pace.ts) |
| `guard` | u1 | crossings: 0 unmarked, 1 signal, 2 traffic gives way: marked, or a sidewalk over the mouth of a back lane, car park or driveway that has a lane in `roads` (such a piece is a crossing of its own, with `over`), 3 at a stop sign. Pieces under 2.5 m have no signal |
| `sig` | u1 (W, 3) | crossings at a signal: offset, axis, axes of the traffic BESIDE which one walks (`walk` of `signal()`) |
| `over0`, `over`, `over_at` | u4, ref into `roads`, u2 (n, 2) dm | the lanes it crosses; how far along the lane, and along the crossing |
| `door`, `door_xz`, `door_y` | u4 (D, 2), i2, u2 | doors people use: stretch, dm along it; where the threshold is |
| `spot` | u4 (P, 2) | places to stand, sit, wait, play: stretch it is reached from, dm along it |
| `spot_xz`, `spot_y` | i2 (P, 2), u2 | where, as for doors: the ground there |
| `spot_yaw` | u1 | facing: yaw as in state.ts (0 = north, counterclockwise) x 256 / 2 pi |
| `spot_act`, `spot_seat` | u1, u1 | index in `ACT` (people/kinds.ts); height of the seat in cm (0 = on one's feet or on the ground) |
| `spot_rhythm`, `spot_group` | u1, u2 | as `rhythm`; 0 = alone, the same number = one group (within the tile) |
| `spot_use` | u1 | 0 nothing special, 1 waits for a bus here (one group a stop, nearest the front door first), 2 a child's place, 3 someone at work |

Parked cars that still stand where others drive are taken away after the lanes are made: `pipeline/cars/clear.py` (about one in a hundred).

How lanes are cut (agreed between roads and traffic): a lane with `end` 1, 2, 3, 4 or 7 ends exactly AT the stop bar; the crosswalk behind it belongs to the kind-1 lanes that go on from there. On a street with `against`, only the narrow pieces carry it; where there is room for two (junction mouths, gaps between parked cars, driveways) the lane is a piece of its own without it, both lines side by side: there one waits. A turning pocket is a lane that nothing leads into, reached only through `left`/`right`, which mean "may change here" (none across a solid line). With `end` 7, `sig` is filled if the drawn head runs on the common clock.

A crossing is only what lies ON the carriageway: it starts and ends at the kerb's edge, and a sidewalk stretch leads up to each end. So whoever is on a crossing is on the road, and one waits on the last 0.3 to 2 m of the sidewalk stretch. Vehicles on or just before a crossing are in `w.cars` (traffic fills it every step), so that nobody walks through a car that stands on one or steps in front of one that can't stop. Buses and people at stops find each other by place, not by number: traffic puts the front door's position into `w.bus`, and the walkers take the stop group within 25 m of it. `w.folk` is the other way round: x, z, vx, vz of everybody on a roadway outside a crossing (shared streets and the few ways still on one; back lanes have had none since 26 December); walkers fill it, drivers stay behind them at walking pace or pass at 3 m/s with 1 m to spare. Vehicles within 15 m of somebody in `w.folk` are in `w.cars` too: the walker goes to the very edge and slows down but never stops for good, so that the two do not wait for each other.

`rides` and `nature` are laid out by their own jobs and described at the top of their files.

## The simulation (`sim/*.ts`): plain TypeScript, no DOM, no three.js, typed arrays, no garbage per step
A step takes under 4 ms with 2,500 vehicles and 1,500 people. It must also run in Node: `node viewer/tools/life.mjs` bundles it and drives it over real tiles for some simulated minutes, and counts what may never happen: overlaps, red lights run, wrong-way driving, anyone off lane or walkway, jumps over 0.6 m in a step, and jams (nobody moves for 3 minutes).

## Drawing
- Use `pose()` from host.ts (GLSL) to place a thing; put your material through `share()` last. No InstancedMesh matrices: an instance carries its slot number, plus what it needs of its own.
- **Detail by distance**, as for parked cars. Nothing smaller than 2 pixels. Moving cars must look the same as the parked ones beside them: same models, same paint.
- **Shadows:** `castShadow = false`. The movers' own shadow is drawn by `core/shade.ts`: hand your mesh to `moving(mesh)`; it is drawn into the sun's near map every frame, on top of the standing city's. Beyond it (70 m) a soft dark patch under the thing is enough.
- **Night:** headlights 3-5, tail lights 2-3, brake lights stronger, light on the road ahead; lit bus interiors and signs; people lit by street lamps through `share()`.

**Lists both sides share:** `vehicles/kinds.ts` and `people/kinds.ts` (what there is, sizes, acts, gear). The simulation writes numbers, the models draw them. Only the lead changes these lists: ask.
**The chain works** (tried with boxes): `layers/traffic.ts` as it stands shows in 25 lines how a layer reads the slots, uses `pose()`, and gives its mesh to `moving()`. An `int` attribute needs a SIGNED array. Tools: `node data/work/life/two.mjs OUT E,N,h,heading,pitch HOUR N GAP_MS ['&only=...']` takes N pictures of a place GAP_MS apart; `.venv/bin/python data/work/life/sheet.py OUT.jpg pics...` puts pictures on one sheet.

## Weather and sound: shared by all

- **Weather** is one state, `viewer/src/core/weather.ts`: `weather.now` (cloud, rain, snow, sight, wind, from, warm), `weather.wet`, `weather.lying`, uniforms `weather.u`; the worker has rain, snow, wet, warm in `Now`. `&weather=rain` in the address (clear, fair, overcast, drizzle, rain, downpour, fog, snow, changing). `fair` is the city as it looks without weather and must stay so, pixel for pixel. What each part does with it: vehicles: head and tail lights from rain .03 or sight under 1,500 m, wipers, spray behind on wet roads, longer gaps, 10 % slower; people: umbrellas, hoods and jackets, nobody on benches or the beach, quicker steps, shelter under awnings; birds: fewer gulls high up; sound: rain, wind, tyres on wet asphalt.
- **Sound** is made in code (Web Audio), never from a downloaded recording. Whatever moves and can be heard reports in `viewer/src/core/heard.ts` (one line in the layer); vehicles and people are read from their slots. No voices that imitate a real announcer.
- What is known of Vancouver's sounds: crosswalks with audible signals: "cuckoo" for crossing north-south, "chirp-chirp" for east-west (BC Ministry of Transportation TE-2011-01; two tones of about 70 ms, 0.3 s apart, again every 1.5 s, TAC), the "Canadian melody" (500 to 1,000 Hz with overtones) at the province's own newer signals, a soft locator tick from the push button. SkyTrain's doors: three rising tones, on buses too (a trademark: make three rising notes of our own, don't copy the recording). At noon the horns on the Pan Pacific at Canada Place: the first four notes of "O Canada", audible for miles. At nine in the evening the gun at Brockton Point in Stanley Park.

## Budgets (1600x900, everything on, `viewer/tools/views.mjs`): the whole frame may now take 12 ms, 330 draw calls, 3.6 M triangles, 27 MB for the first view
| | main thread + graphics | draw calls | triangles | files, zipped, a tile |
|---|---|---|---|---|
| traffic | 0.7 ms | 7 | 300,000 | 60 KB |
| people | 0.6 ms | 6 | 300,000 | 50 KB |
| rides | 0.2 ms | 4 | 100,000 | 200 KB in all |
| birds, animals | 0.15 ms | 3 | 40,000 | 5 KB |
| moving shadows | 0.3 ms | the same meshes again | | |

## Working together
Several agents share this checkout and this Mac (10 cores, 24 GB). Edit only the files your job names; anything else: the smallest hook, in your report under HOOKS, or ask the lead (SendMessage to "main"). Never run git. At most 2 processes of your own at once; one headless Chrome at a time (`turn.mjs` queues them). No downloads. Don't touch the server on port 5199. Never run `python -m pipeline.follow` (it rebuilds the region). Test pages on other files of yours with `--only`. Scratch goes to `data/work/life/<job>/`.
**Test tiles:** `490500_5458500` downtown, `492000_5455500` Mount Pleasant, `489000_5457000` Kitsilano, `490500_5457000` False Creek, `493500_5455500` Commercial Drive, `487500_5464500` Ambleside, `498000_5451000` Metrotown, `499500_5457000` Hastings in Burnaby.
Report in under 400 words: files, numbers, what is real and what invented, what is still wrong, HOOKS, the command for every tile and its time, paths of your best four pictures. Send no picture that you have not looked at.
