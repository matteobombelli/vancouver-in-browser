# What is left

Written 25 December 2026, brought up to date on 26 December. [PLAN.md](PLAN.md) says what the city is, [LIFE.md](LIFE.md) how everything that moves fits together, `docs/notes/` holds each part's own detailed notes, `docs/notes/from_zero.md` how the whole region was built from nothing on the Windows PC.

**All 266 tiles are built with one version of the code, and everything that moves runs in all of them.** The steps of the list of 24 December are done. What follows are known faults and wishes, none of which keeps the city from being used.

**This repository holds the code only.** The built tiles (`viewer/public/tiles/`) and the sources and working files (`data/`) are not in git. They are on the Windows PC, in WSL under `~/dev/vancouver-in-browser`; the finished copy to open is `dist/` in the clone on `D:`. The tiles on Matteo's Mac are older and a mix of two versions: copy the ones from the PC there rather than going on with them.

## To open it
- Windows PC: double-click `Open Vancouver.cmd` (a small server on http://localhost:5200, no internet needed).
- For work on the code: `cd viewer && npm run dev` in WSL, then http://localhost:5199. R changes the weather, M the sound.
- **On the web: https://apps.matteob.dev/projects/vancouver-in-browser/** (Cloudflare, since 25 December 2026; the state of 26 December, with the new bridges, sounds, people and look, is up and was visited in Firefox and Edge). To put up a new state, on the PC with `dist/`: `cd viewer && npm run deploy` (once before: `npx wrangler login`), then `node viewer/tools/visit.mjs` to see that it works. How it is done: `docs/notes/web.md`.
- For another web host: `node viewer/tools/publish.mjs FOLDER` makes plain, zipped files.

## Where it stands
| Part | State |
|---|---|
| Ground, buildings, streets, bridges, gardens, parked cars, birds | All 266 tiles |
| Bridges and what lies under them | Put together from the scan, the maps and what such a road usually has (`docs/notes/bridges.md`). Of 35.3 km of sidewalk that the maps want on 47.9 km of raised road, 34.4 km are drawn; 3,029 street lights on bridges; 8 of 798 deck ends have a step of more than 30 cm to the road |
| Traffic lanes, signals, bus routes | All tiles that have streets (234); 137 bus lines: 99.7 % of their way runs on lanes without a gap, 99.2 % of the stops are served |
| Walkways | All tiles where one can walk (254); 8,474 km with 31,037 crossings, only where one may cross. 165 tiles keep every strict limit of `walks_check` (120 the day before), 90 miss at least one |
| Cars, buses, bicycles, pedestrians | Everywhere. In runs of ten minutes at 17 places at 17 h: of 1,000 people .2 are on a street outside a crossing (9.6 before 26 December), 162 people are touched by a vehicle (404), 67 vehicles stand for more than 3 minutes (144), 713 overlaps (591) |
| Trains, SeaBus, ferries, boats, aircraft | Whole region; people get on and off SkyTrain, the Canada Line, the West Coast Express at Waterfront and the SeaBus; all 80 platform sides have trains and a way out |
| Weather, day and night | In; looked at in 28 places from Horseshoe Bay to New Westminster |
| Haze, colour grading, bloom, sun shafts, motion blur | In since 26 December (`docs/notes/look.md`). `?look=off` shows the city without, the key B turns the motion blur off |
| Sounds | In, all made in code. Matteo found them far too loud; since 26 December they are 6 to 22 dB quieter and the sharp ones are gone (`docs/notes/sound.md`). **Nobody has listened to the new ones yet**, they were only measured |

## Open decisions
- **Listen to the new sounds** (M).
- **Decide on Surrey and White Rock:** 192 more tiles, about 37 GB of laser scan to download. Not started. What to settle before is under "Next" in `PLAN.md`.
- **The Mac:** speed and pictures there with the new tiles (`viewer/tools/views.mjs`, `bench.mjs`), and one look at the people (their bone shader is new).

## Known faults, the ones one notices first
Mended on the afternoon of 25 December and no longer in this list: lanes that lay on each other (Stewardson Way, Commissioner Street, Willingdon, Pacific Boulevard, Main at Kingsway), people who vanished in the open at Metrotown, Joyce, Production Way, Braid, 22nd Street and Marine Drive, Waterfront without platforms, 345 bus stops without a pole, cars that waited on crossings, the slit in Granville Bridge, cars standing with their lights on at the end of a dead-end street, pale jagged plates along the shores of ponds.

**On the road**
- Cars still touch people on foot: 162 times in 17 runs of ten minutes (404 before 26 December), most of them in Gastown (61) and New Westminster (22); vehicles overlap 713 times (591 before). Older counts and places: `docs/notes/traffic.md`.
- One junction lane runs over a paved corner at 491993,5458780; a bicycle track runs across the sidewalk at 492408,5458640; in New Westminster tracks are drawn over sidewalks.
- Red lights are run at one junction, 489440,5456800 (43 times in 30 simulated minutes, 26 before): the lane that carries the light is 3.6 m long, shorter than a car. The region has 487 lit lanes under 6 m; elsewhere it is rare.
- 371 lanes in 253 places still let the waiting car stand on a crossing (4,218 before). Of the painted stop bars 2,644 lie on a crossing and 635 beyond it: cars stop before them.
- The paint on the road still shows lanes that were taken out because there is no room for them.
- Two lanes lie on each other for 39 m on Highway 1 at Taylor Way (493339,5464357).
- Phibbs Exchange: the northern way out is missing in the map, so some bus lines have a gap there. Lonsdale Quay's bus loop is covered by a building, so nobody waits there.
- Ironworkers bridge: at its north end one lane runs beside the drawn deck for 22 m (498061,5461182). Four bicycle paths run in the air beside a bridge (`docs/notes/roads.md`).
- 4 of 4,180 bus stops have nothing drivable or no pole near them (`data/work/life/roads/stops_missing.json`).

**On foot**
- 90 of 255 tiles with walkways miss at least one of the strict limits of `walks_check`; 7.9 of 8,474 km of walkway lie in the way of a traffic lane, and there are 39 jumps in height. Worst places on the road: 504138,5464412 and 484654,5466415. In the hills the network falls into pieces (as little as 24 % in one piece near Horseshoe Bay): people walk there, but not far.
- Granville Bridge, west side: about 40 m without a sidewalk at the south end.

**Bridges**
- Taylor Way just north of Marine Drive (490195,5464000) is a deck over a dip: the laser scan has no ground there. One drives and walks on it as on any street; only from beside it one sees that it is hollow.
- A few decks still climb more steeply than anyone could: the service bridge at Capilano Lake (489386,5471519), foot bridges at 491957,5458164, 491995,5458356 and 492017,5458373.
- The outer strip of a ramp hangs 1.2 m over the road at 506200,5454484. A ramp ends 6.7 m up at the parkade wall at 506757,5449992, as it should, but the check counts it.
- 1.4 km of deck edge have no railing, 47 of 3,029 lights stand between the kerbs, 26 bridges less than 1 m high are still drawn as decks.

**Stations and water**
- Invented, because the scan sees only roofs: the Expo Line's platform at Waterfront, entrances, stairs and tunnel mouths at the stations.
- Main Street's west stair and Lougheed's east hall lead nowhere; people take the other stair. Nobody can walk the walkway from Waterfront to the SeaBus.
- The south track at Waterfront dips by 0.26 m just past the platform (491877,5459246). At YVR-Airport a car was seen half inside the station's wall (486980,5449070).
- Production Way: ground comes through the outdoor steps near 505920,5455650. Lonsdale: the terminal's ceiling near 493935,5461908 looks crumpled. On narrow stairs people pass close to the railing.
- Some of the invented boats are left out, because no free time was found for them.
- Pond shores step in cells of 2.5 m where the bank is steep.

**Drawn city**
- Tiles that pass the check of their layer, of 266 (in brackets the build on the Mac): bridges 266, lamps' light 266, balconies 266 (266), wires 265 (265), rooftops 265 (264), cars 264 (264), covers 261 (261), trees 258 (258; the other 8 have none), interiors 257 (257), pylons 265 (265), shops 250 (249), names 246 (246), gardens 243 (243), furniture 241 (240), birds 261. What fails is small: a door 6 to 80 cm off its step or wall, fence ends that meet nothing, files over their size, few lamps or doors in the hills and in industrial areas.
- The roof of Marine Drive station glows at night. Tunnel mouth at Citrus Wynd rises 2 m; lumpy ground in places; ferry berths at Horseshoe Bay are simplified.
- Shop signs drawn on Windows use Windows' fonts and differ a little from those made on the Mac. House numbers are invented and are not the ones of the Mac's build.

**Speed** (25 December, evening; `viewer/tools/perf.mjs`, 2560x1440, RTX 3070, screen at 180 a second, in real windows)
| | Firefox before | Firefox now | Edge before | Edge now |
|---|---|---|---|---|
| first visit, all there | 66 s | 14.7 s | 25 s | 6.6 s |
| next visit, all there | 58 s | 14.8 s | 14 s | 4.8 s |
| flight along the streets, frames a second | 13 | 174 | 163 | 179 |
| turning on the spot | 16 | 173 | 169 | 180 |
| flight over downtown | 143 | 178 | 180 | 180 |
- 26 December, with the new bridges and the new look: loads as before (Firefox 14.5 s, Edge 6.9 s, next visit 14.6 and 5.1 s); about .3 ms more for each frame. Flights without the limit of the screen: 1 to 2 % fewer frames a second in Firefox, 2 to 10 % in Edge. Frames a second at the pace of the screen were not measured again: the screen was asleep, and then even the old city shows only 151 in Edge and 105 to 142 in Firefox. So wake the screen before `perf.mjs`.
- A loading bar covers the first load; when it goes, all of the first view is there. On a next visit in Edge the city shows 1.2 s later than before for that (4.8 instead of 3.6 s), but complete.
- What is left of the load is nearly all Direct3D's compiler: 90 shaders, one after another in Firefox. During it the page stands still for up to 1.7 s at a time in Firefox.
- What is left of a frame: about 50 materials set up by three.js, 1 to 1.5 ms. Fewer materials would help most.
- Rules that keep it fast: `docs/CONTRACTS.md`, "Speed phase".
- The first view is 1.4 MB over its budget, and at 50 Mbit/s everything in view takes 7.5 s instead of 5 (measured before the evening's work). From this PC's own disk neither matters.

**Not looked at:** the look (haze, grading) in snow, an awning in the rain, the sea wall round the Convention Centre with people on it, a flight with cold weather, the pictures on Apple's GPU.

## Good to know before changing something
- `follow` goes by dates, not by code (`docs/notes/from_zero.md`). After a change to lanes or walkways: all tiles whose lanes changed and those around them, then `life.publish` once for the region, then `life.over`.
- `cars.clear` keeps the cars as they were in `data/work/cars/whole`, and lanes built again later go by those.
- `bridges.pack` runs twice, as `bridges.build` (`--decks`) and `bridges.pack` (`--lines`), with `bridges.seams` in between: only then do decks meet at the tiles' edges. Beyond its own edge a tile takes over the heights of its neighbour's deck, since its own fit dips where its scan ends.
- The test tools look for tiles in their own clone. `VAN_URL=http://localhost:5199/` makes them use a running server instead.

## Rules that stay
- Never commit `data/`, the Mapillary token (`data/mapillary.token`) or TransLink's timetable file. TransLink's required notice stays at the top of the credits, and none of its logos or marks are used.
- Sounds and models are made in code. A new download source needs Matteo's yes first.
- Lanes, signals, stops, routes, timetable and tracks come from data. How many people and vehicles there are, who they are and what they do is invented.
