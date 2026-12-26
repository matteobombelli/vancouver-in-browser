# Vancouver in the browser: build plan

**Goal:** Vancouver and its neighbours at true scale (1 unit = 1 metre), in a browser tab, to fly over, walk through and look into, with traffic, people, trains, boats, birds and weather.

**The life of the city** (traffic, people, trains, boats, birds, weather, sounds) runs in the whole region since 25 December 2026. Known faults and what is left are in [NEXT.md](NEXT.md).

## Status, 25 December 2026: the whole region built anew on the Windows PC

All 266 tiles were built from newly downloaded sources with one version of the code, and everything that moves runs in all of them (`docs/notes/from_zero.md`). 25,639 files, 2.4 GB; the published copy has 1.8 GB. To open it on that PC: `Open Vancouver.cmd`.

- *Traffic:* 137 bus lines run on lanes without a gap for 99.7 % of their way.
- *On foot:* 9,882 km of ways with 42,913 crossings.
- *Trains, boats, aircraft:* 97 trains, 368 boats that move, 22 flights an hour; people get on and off at the stations and the SeaBus.
- *Checks:* every layer passes in as many tiles as before or more (the list is in `NEXT.md`). 303,508 buildings: no broken outline, none on a street.

| Measured on the Windows PC (i5-14500, RTX 3070), all layers and everything that moves on | Result | Budget |
|---|---|---|
| Frame, 18 views by day, 1600x900 | 2.9 to 6.4 ms | 10 ms |
| Same at night | 3.4 to 6.8 ms | 10 ms |
| Same by day at 2560x1440 | 4.1 to 8.0 ms | 16 ms |
| Test flight on the published files: typical / slowest 1% / worst frame | 11 / 20 / 32 ms | 33 ms worst |
| Same on a first visit, before the browser has kept any shaders | two frames of 260 to 310 ms, the others under 41 | 50 ms |
| Traffic, people, trains and birds together | 0.7 ms at Main Street, 1.1 ms downtown | - |
| First view, published copy | 26.4 MB | 25 MB |
| Something of everything in view / all of it, at 50 Mbit/s | 3.2 s / 7.5 s | 5 s |

The two slow frames of a first visit are the graphics driver building the programs for buildings that fade in and out (`core/fade.ts`, `core/warm.ts` does not reach them in time). They come once for each browser. (Gone since the evening of that day: every program is built behind the loading bar. New figures, in Firefox too: `NEXT.md`, "Speed".)

## Before that, 24 December 2026: Burnaby, New Westminster and West Vancouver are in

The figures of this section were measured on the Mac, with the tiles built there and before traffic, people, trains and boats were in.

266 tiles, about 600 km²: the City of Vancouver (84), West Vancouver (52), Burnaby (46), North Vancouver (36), Richmond down to the airport (30), New Westminster (9) and UBC (9). To open it: `cd viewer && npm run dev`, then http://localhost:5199. To put it on a web host: `node viewer/tools/publish.mjs FOLDER` makes plain, zipped files that need no server settings. The sections further down are the original plan, kept as written; where they differ, this one is right.

| Measured on the M5, all layers on | Result | Budget |
|---|---|---|
| Frame, 18 views by day, 1600x900 | 4.4 to 10.0 ms | 10 ms |
| Same at night | 4.7 to 10.5 ms (over only on Commercial Drive) | 10 ms |
| Same by day at 2560x1440 | 7.1 to 14.8 ms | 16 ms |
| Test flight: typical / slowest 1% / worst frame | 9.9 / 23 / 34 ms (one frame of three flights over 33) | 33 ms worst |
| Same on a first visit, before the browser has kept any shaders | worst 32 ms | 50 ms |
| Draw calls | 54 to 224 | 300 |
| Triangles | 0.5 to 2.2 million | 3 million |
| First view, published copy | 25.3 MB | 25 MB |
| Something of everything in view / all of it, at 50 Mbit/s | 1.5 s / 5.0 s | 5 s |
| Whole region, published copy | 1.8 GB (2.4 GB unzipped) | - |

The state before the new towns and this one, flown and loaded in turns on the same quiet machine: typical frame 9.7 and 9.9 ms, first view 25.7 and 25.3 MB, complete after 4.9 and 5.0 s. Now and then a view takes 13 to 20 ms for a while, whichever it is, and is back at its usual figure in the next run. The machine is the likely cause (the time spent in the script goes up as well), but that is not proven; the table gives the figures that came back in repeated runs.

**In it:** 303,000 buildings, 143 landmarks, 2.91 million trees, 391,000 parked cars, 395,000 pieces of street furniture, 14,000 km of streets, lanes, paths, trails and steps, 231,000 furnished rooms behind doors and windows, high-voltage lines, and fences, hedges and front gardens. Detail falls off with distance in every layer.

**New in December: three towns**
- *Burnaby, New Westminster, West Vancouver* from the same 2022 laser scan and open records, 107 tiles: Metrotown, Brentwood, SFU, Deer Lake, Burnaby Mountain and its tank farms, Horseshoe Bay with its ferries, Cypress Mountain up to the summits, the SkyTrain stations, the Fraser and Burrard Inlet bridges. 52 landmarks were modelled for them.
- *North Shore summits:* everything above 605 m was cut off flat before. It now has its real height.
- *Street photos:* 59 more strips, on the busy shopping streets that have usable photos. 2,163 shops in the region now stand and look as a photo shows them, 373 more roughly so.
- *Streets on hillsides* are even from kerb to kerb: places where the street's own edge rose or fell more than 30 cm went from 4,897 to 2,328 in the whole region.
- *Homes no address list knows* (townhouse complexes, about 6,400) have front doors, invented ones without a number.

**Main streets of Vancouver, brought up to date** (4th, Broadway, 12th, 16th, Kingsway, King Edward, 41st; Alma/Dunbar, Macdonald, Arbutus, Burrard, Fir, Granville, Oak, Main, Commercial, Renfrew, Rupert, and other busy shopping streets)
- *Shops stand where they are:* the right side of the street and the right spot in the row, by house number and map position, everywhere in the region.
- *Street photos* (`pipeline/photos/`, how to read them in `READING.md`). Share of shops placed from a photo: Kingsway 43%, Oak 43%, Broadway 30%, Rupert 25%, Main 23%, Burrard 19%, Granville 18%, Renfrew 15%, Arbutus 13%, 4th 12%, 16th 11%, Alma 8%, 12th 7%, Fir 6%, 41st 5%, King Edward 5%, Commercial 4%, Dunbar and Macdonald 0%. Mapillary has no usable photos for the rest; those shops stand by house number and OpenStreetMap.
- *Newer buildings:* 2,320 sites built since the 2022 scan, from permits and maps (`pipeline/buildings/renew.py`). A sample of 30: 29 confirmed.

**Real:** ground, building shapes and heights, trees, street layout, most lamps, hydrants and signals, shop and building names, from the 2022 laser scan and open records.
**Invented where nothing is recorded:** windows, wall materials, all rooms, garden planting and most fences, many doors, some parked cars and poles, 542 of the high-voltage supports, rooftop details, far roofs and crowns, night lights outside the region, the forest in 17 pieces of the closed Capilano watershed that the survey left out (their ground is real, from the coarser 30 m heights), the heights of a few new bridges and towers (the stal̕əw̓asəm bridge among them). Totem poles and public art are simple stand-ins.
**Put right by hand or by rule, because the data was wrong:** Expo Boulevard under the BC Place terrace and the underpasses (`pipeline/common/levels.json`), river beds, streets that jumped at walls or ran up a bank, trees and lamps on the carriageway, buildings the scan had filled with trees, cranes and stacked containers taken for trees, building pits of 2022.
**Kept though it is closed:** the Pattullo Bridge, shut to traffic since February 2026, still stands beside its successor.

**Checks:** 21 of 14,000 km of mapped ways are not drawn (8.6 km of it footways; the longest pieces lie on bridges that are landmarks and bring their own deck). Every layer has a check a tile; tiles that pass, of 266: buildings, bridges, balconies, lamps' light 266; wires, pylons 265; cars, rooftops 264; covers 261; trees 258 (the other 8 have none); interiors 257; shops 249; names 246; gardens 243; furniture 240. What fails is small: a door 20 to 60 cm off its paving, a fence drawn twice, a garden file up to 16% over its size, too few doors in port and industrial land, no manhole records on Burnaby Mountain, and few lamps in West Vancouver, which is as it should be.

**Known weak spots**
- No aerial-photo colours: the photos need the MrSID decoder in `tools/mrsid/`, which is not installed. `pipeline/ortho/decode.py` is written but has never run.
- Up to about 1,850 houses are drawn too small, about 78 small buildings are missing and about 26 tiles have a false small block, where scan and map disagree (counted before the new towns).
- West Vancouver: the District's own site refuses downloads by script, so none of its records are used. Street widths, hydrants and lamps there follow rules, and shops come from OpenStreetMap and Overture alone. A narrow lane can be drawn too wide, and its edge still tilts in places (1,419 spots over 30 cm).
- Expo Boulevard: the terrace has no columns on its north side, and the ground under the viaduct beside it is lumpy. The walls inside the North Skeena underpass are uneven.
- Long foot tunnels climb over the hill instead of going through it.
- 72 places where lane paint crosses another carriageway; a jumble of crosswalks at Grant McConachie Way and Aviation Avenue; the Stanley Park Causeway has no railing.
- Power lines: one tower on the Burnaby line has arms too low, two masts are missing, and about 88 wooden high-voltage poles stand up to 5 m from the street pole that stands for the same one.
- Seen from 1.5 to 3 km, mixed land is up to a third too dark; grass beyond 8 km too.
- Shops without a photo can still be out of date, and stand only as well as house numbers and OpenStreetMap say. Own recordings of those streets would fill the gap.
- About 1,900 newer laneway houses are left out, for want of an outline. New buildings with no floors on record have a guessed height. Curv, Brewery Creek and 1229/1277 Hornby could not be told from the records.
- Oakridge Park: the new towers stand, but the mall roof park between them is bare ground.

**Next:** Surrey and White Rock (192 tiles, about 37 GB of laser scan), once Matteo has looked at these three towns and says so; how to add a town is in `docs/CONTRACTS.md`. Three things to settle there first: ground patterns must count from the tile's corner, the mountains behind end at E 522000, and the far lamps' map is full. After that, when wanted: aerial-photo colours.

## What "1:1" will mean

| Thing | Source of truth | Faithful? |
|---|---|---|
| Ground height, shoreline | 2022 laser scan | Measured |
| Building position, height, roof shape | 2022 laser scan + mapped footprints | Measured |
| Ground and roof colour | 2024/2025 aerial photos, 7.5 cm | Measured |
| Street trees, light poles, hydrants, signals | City records | Measured position; tree species and size recorded |
| Private and forest trees | 2022 laser scan | Measured position and height; species guessed |
| Buildings finished after Sept 2022 | Permits, OSM, 2025 photos | Position good, height approximate |
| **Walls, windows, shopfronts** | No open source exists | **Inferred** from age, use and height |
| About 40 landmarks | Modelled one by one | Close likeness |

Walls are the one big gap. The NYC site has the same one: its credits say "Where the records are silent, the game guesses."

## What the NYC site does

- three.js drawing through WebGPU, with most of the work in background workers.
- A light version of the whole city loads first. Detailed tiles then stream in around you.
- Landmarks and special places are separate code modules, loaded on their own.
- At least 12.9 MB downloaded before riding. The browser's log stopped at 250 files, so the real figure is higher.

We copy the approach, not its code or assets, which carry no open licence.

## Data

| Data | Source | Size | Status |
|---|---|---|---|
| LiDAR 2022 (only ground and water are labelled; we separate buildings and trees ourselves) | Metro Vancouver open data | 17.7 GB zip, 35 GB unpacked | Scripts can fetch it. Covers 100% of the city in 84 tiles |
| Aerial photos 2025 | Metro Vancouver open data | 6.9 GB zip | Same tiles, 100% coverage. MrSID format, needs a decoder |
| Trees (184,468), light poles (58,058), hydrants (6,634), signals (966) | City open data API | Small | Works |
| Footprints 2015 (154,124), parcels, streets, lanes, permits, tax records | City open data API | Small | Works |
| Overture buildings: 161,030 in the box around the city, 99,536 with a height | Overture 2026-12-16 | Small | Works |
| OSM roads, bridges, 3,462 building parts | OpenStreetMap | Small | Buildings counted; roads not yet (server busy) |
| 1 m elevation, 2013 and 2016 | Federal elevation catalogue | Read in pieces | Works. Used as an independent check |

**Blocked:** the city's own LiDAR (denser, 49 points/m²) and photo files sit behind a bot check that refuses scripts. We won't work around it. The regional LiDAR averages about 4.5 points/m² including water, which should be enough for roof planes but not for small rooftop details. If downtown roofs look too plain, you could download a few city tiles in your own browser.

**Licences:** Open Government Licence (Vancouver and Metro Vancouver) and ODbL (OSM, Overture). All allow this use with a credits page. ODbL also means our merged building database must be offered under the same terms.

## Performance targets

| Target | Budget |
|---|---|
| Frame rate | 60 fps at 1440p on this M5; 30 fps on a 4-year-old laptop |
| First usable view | Under 5 s on 50 Mbps, 25 MB or less |
| Draw calls | 300 or fewer |
| Graphics memory | 1 GB or less |
| Longest stall while flying | 50 ms |
| Whole hosted city | Roughly 1 GB (estimate; the test tile will tell us) |

How we hit them:

1. **Standard 3D Tiles with an existing streaming library** (`3d-tiles-renderer`). It already handles level of detail, culling and caching, so nobody writes a streaming engine.
2. **One merged mesh per tile.** 150,000 buildings can't be 150,000 objects.
3. **Compressed textures that stay compressed on the graphics card** (KTX2).
4. **Windows drawn by a shader, not geometry.**
5. **Trees as instances:** flat cards far away, meshes near.
6. **Aerial photo as the ground from the air,** fading to drawn asphalt, kerbs and markings below about 150 m, where the photo would look blurry and show flattened cars.

## How the swarm works

- **One job = one folder, one output, one check command.** An agent never edits another agent's folder.
- **Agents write scripts; the Mac runs them over all 84 tiles.** No agent processes tiles by hand.
- **Up to 8 Sonnet 5.6 agents at once,** and at most 3 heavy geometry jobs, because of the 24 GB of memory.
- **I write the contracts and checks, review every result and merge.** A job isn't done until its check passes and I've looked at a screenshot.
- **Two failed attempts and the job comes back to me** to be split or rewritten.

This follows the three tips in the thread: tiny jobs, agents that build their own testers, and a small team on one mission.

## Waves (101 Sonnet jobs, plus fixes)

### Wave 0: foundations (me, no swarm)

Git repo, coordinate system (UTM zone 10N, local origin), tile format, folder rules, check scripts. Then three quick tests that could change the plan:

| Test | If it fails |
|---|---|
| Decode one aerial photo tile on this Mac | Try the city's ECW version; last resort, land-cover colours plus 10 m satellite |
| Rebuild roofs for one tile with `roofer` | Our own flat and stepped roofs from the laser scan |
| Streaming library with WebGPU | Decided: WebGL2. The WebGPU test drew nothing |

### Wave 1: data (9 jobs)

| Job | Output | Check |
|---|---|---|
| D1 | LiDAR split by tile and class | Point counts match the source |
| D2 | Photos at 30 cm, 15 cm downtown. Full 7.5 cm would be over 100 GB raw | No gaps inside the boundary |
| D3 | City point and line records | Row counts match the API |
| D4 | OSM and Overture extract | Counts within 2% of the source |
| D5 | Year built and use per parcel | 95% of parcels matched |
| D6 | One merged footprint set, one ID per building | No overlaps over 1 m² |
| D7 | List of buildings changed since Sept 2022 | Hand check of 30. Includes Sen̓áḵw, which is on Squamish Nation land and so may be missing from city permits |
| D8 | Backdrop: mountains, UBC, neighbouring cities | Ridge line matches elevation data |
| D9 | Credits and licence list | Every source listed |

### Wave 2: one perfect tile (22 jobs)

One 1.5 km downtown tile, finished end to end before anything is scaled up.

| Job | Makes | Job | Makes |
|---|---|---|---|
| G1 | Terrain mesh with detail levels | G12 | Private and forest trees |
| G2 | Shoreline and water surface | G13 | Close-up roads, kerbs, markings |
| G3 | Ground colour from photos | G14 | Poles, signals, hydrants |
| G4 | Roof shapes from LiDAR | G15 | Tile packer |
| G5 | Simple roofs where G4 fails | V1 | Fly camera |
| G6 | Roof colours | V2 | Tile streaming |
| G7 | Wall type and colour per building | V3 | Sun, sky, haze |
| G8 | Window shader | V4 | Water |
| G9 | Bridges and viaducts | V5 | Tree drawing |
| G10 | SkyTrain guideway and rail | V6 | Place names, jump-to list, credits |
| G11 | Street trees by species | V7 | Performance overlay |

**Stop point: you fly the tile and approve the look.** Nothing scales up before that.

### Wave 3: the whole city (22 jobs)

The scripts run on all 84 tiles. Then one agent per official neighbourhood (the city defines 22) flies its area, compares it with the aerial photo and files defects. It doesn't fix them.

### Wave 4: landmarks (40 jobs)

One agent, one landmark, one file, with a triangle limit.

- **Bridges and transit (7):** Lions Gate, Burrard, Granville, Cambie, Ironworkers Memorial, Fraser River bridges, SkyTrain stations
- **Waterfront (6):** Canada Place, Convention Centre West, Waterfront Station, port cranes, grain terminals, Science World
- **Downtown (13):** Harbour Centre, Marine Building, Hotel Vancouver, Art Gallery and Law Courts, Central Library, BC Place, Rogers Arena, Vancouver House, Shangri-La and Paradox, One Wall Centre, The Butterfly, Deloitte Summit, Sun Tower
- **Old town (4):** Dominion Building, Gastown, Chinatown gate and garden, Pacific Central Station
- **Around the city (10):** Granville Island, Vanier Park museums, Olympic Village, City Hall, Vancouver General Hospital, Bloedel Conservatory, Nat Bailey Stadium, PNE and Coliseum, Stanley Park landmarks, Kitsilano Pool

Totem poles and public art get simple stand-ins, because the designs belong to their artists and nations.

### Wave 5: testers and speed (8 jobs)

| Job | Mission |
|---|---|
| T1 | Robot pilot: flies the whole city looking for holes, floating buildings and stalls |
| T2 | Height auditor: compares every building with the laser scan |
| T3 | Overhead comparer: renders from above and compares with the photo |
| T4 | Seam finder: checks every tile edge |
| T5 | Skyline checker: compares known viewpoints with the elevation data |
| P1–P3 | Small team with one instruction: "make it faster" |

Small fix jobs follow until the pass marks below are met.

## Pass marks

| Measure | Pass |
|---|---|
| Terrain against laser ground points | 0.2 m typical error |
| Building height against laser scan | Half within 0.5 m, 95% within 2 m |
| Buildings missing or extra | Under 1% |
| Holes, floating buildings, visible seams | 0 on the robot's full flight |
| All performance targets | Met on a recorded flight path |

## Still unproven

- How well `roofer` works on this LiDAR. It has a Mac build, but I haven't run it.
- The MrSID decoder: it reportedly supports Apple Silicon, but I haven't checked its licence terms.
- Season and colour differences between the 2024 and 2025 photos, mostly around Stanley Park and Burrard Inlet.
- The hosted size.

## Needed from you

1. **Approval to download 24.6 GB** (LiDAR and photos) from Metro Vancouver's open data. The Mac has about 250 GB free.
2. **The MrSID decoder:** if it requires accepting a licence, that has to be you. I'll send the link and terms first.
3. **A look at the finished test tile** at the end of Wave 2.

## Detail phase (asked for after the first flight, before the whole city)

Goal: much more detail on the downtown tile at the same smoothness. Rules and budgets are in `docs/CONTRACTS.md`, "Detail phase". Everything together may add 4 ms a frame at 2560x1440 (it was 4.1 ms in the street view).

| Job | What | Positions |
|---|---|---|
| S1 | Close-up surface textures, drawn at start-up | - |
| S2 | Sky, sun, moon, shadows and reflections over 24 hours | Real sun path, 22 September |
| S3 | Street-lamp light and glow | Real lamps |
| S4 | Windows with depth, rooms behind glass, lit at night; wall materials | Real buildings, invented windows |
| S5 | Rooftop units and parapets | Laser scan; some filler |
| S6 | Manholes, storm drains, valve covers, junction boxes | City records |
| S7 | Trolley wires, utility poles and lines | Mapped routes and poles; heights from standards |
| S8 | Cars | Laser scan |
| S9 | Asphalt, sidewalk joints, kerbs, ground close up | - |
| S10 | Meters, map stands, shelters, food carts, fountains, public art | City records, OpenStreetMap |
| S11 | Shopfronts, awnings and real shop names | City storefront survey 2026 |
| S12 | Grass near the camera | Mapped parks and lawns |
| S13 | Time-of-day control | - |
| S14 | Water and far land at night; skyline in reflections | - |
| S15 | Roof surfaces | Real roof colours |
| S16 | Balconies on residential towers | Laser scan where visible; otherwise by style |
