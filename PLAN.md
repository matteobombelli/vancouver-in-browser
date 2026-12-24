# Vancouver in the browser: build plan

**Goal:** Vancouver and its neighbours at true scale (1 unit = 1 metre), in a browser tab, to fly over, walk through and look into. No traffic or people yet.

## Status, 23 December 2026: the region is built, the main streets are corrected from street photos

159 tiles, about 358 km²: the City of Vancouver (84), North Vancouver (36), Richmond down to the airport (30) and UBC (9). To open it: `cd viewer && npm run dev`, then http://localhost:5199. To put it on a web host: `node viewer/tools/publish.mjs FOLDER` makes plain, zipped files that need no server settings. The sections further down are the original plan, kept as written; where they differ, this one is right.

| Measured on the M5, all layers on | Result | Budget |
|---|---|---|
| Frame, 18 views, day and night, 1600x900 | 2.6 to 6.5 ms | 10 ms |
| Same by day at 2560x1440 | 5.0 to 10.7 ms | 16 ms |
| Test flight: typical / slowest 1% / worst frame | 9.2 / 17.7 / 23 ms | 33 ms worst |
| Same on a first visit, before the browser has kept any shaders | worst 45 ms, at most one frame over 33 ms | 50 ms |
| Draw calls | 32 to 268 | 300 |
| Triangles | 0.5 to 2.1 million | 3 million |
| First view, published copy | 24.4 MB | 25 MB |
| Everything in that view there, at 50 Mbit/s | 4.8 s | 5 s |
| Whole region, published copy | 1.1 GB (1.5 GB unzipped) | - |

The first two rows keep the graphics chip busy without a pause; at the browser's own pace, where the chip slows its clock, the bench gives 6 to 8 ms. They were measured before the main streets were corrected; old and new viewer side by side on the new tiles differ by 0 to 0.5 ms.

**In it:** 223,595 buildings, 91 landmarks, 1.40 million trees, 272,000 parked cars, 273,000 pieces of street furniture, 9,600 km of streets, lanes, paths, trails and steps, about 149,000 furnished rooms behind doors and windows (122,000 in houses, the rest shops, cafés, restaurants, offices, lobbies), and fences, hedges and front gardens. Detail falls off with distance in every layer.

**Main streets, brought up to date** (4th, Broadway, 12th, 16th, Kingsway, King Edward, 41st; Alma/Dunbar, Macdonald, Arbutus, Burrard, Fir, Granville, Oak, Main, Commercial, Renfrew, Rupert, and other busy shopping streets)
- *Shops stand where they are.* Each shop now goes to the right side of the street and the right spot in the row, by house number and map position, everywhere in the region. Shops on the avenues that sat on the wrong side: 20% before, 1.1% now; on a side wall 23.5% before, 1.3% now; on the north-south streets 29.2% before, 1.9% now.
- *Street photos.* 359 strips of Mapillary photos were read: 2,035 of 14,506 shops were placed, and their sign, door and wall colours set, from a photo (`pipeline/photos/`, how to read them in `READING.md`). By street: Kingsway 43%, Oak 43%, Broadway 30%, Rupert 25%, Main 23%, Burrard 19%, Granville 18%, Renfrew 15%, Arbutus 13%, 4th 12%, 16th 11%, Alma 8%, 12th 7%, Fir 6%, 41st 5%, King Edward 5%, Commercial 4%, Dunbar and Macdonald 0%. Mapillary has no usable photos for the rest; those shops stand by house number and OpenStreetMap.
- *Newer buildings.* 2,320 sites built since the 2022 scan were found from permits and maps: 2,762 outlines added, 551 redrawn, 4,681 old ones taken away, 59 sites shown as under construction (`pipeline/buildings/renew.py`). A sample of 30: 29 confirmed. Pits the scan caught are levelled (`pits.py`).
- *Rooms.* Nothing stands in front of the glass any more (18.7% of rooms before), shelves are stocked, and a corner shop shows the same room through both windows.
- The first example, the south-west corner of 4th and Dunbar, was entered by hand: Banyen Books in one red building with its green sign.

**Real:** ground, building shapes and heights, trees, street layout, most lamps, hydrants and signals, shop and building names, from the 2022 laser scan and open records.
**Invented where nothing is recorded:** windows, wall materials, all rooms, garden planting and most fences, many doors, some parked cars and poles, rooftop details, far roofs and crowns, night lights outside the region. Totem poles and public art are simple stand-ins.
**Put right by hand or by rule, because the data was wrong:** Expo Boulevard under the BC Place terrace and six underpasses (`pipeline/common/levels.json`), river beds, streets that jumped at walls, trees and lamps on the carriageway, buildings the scan had filled with trees, cranes and stacked containers taken for trees, building pits of 2022.

**Checks:** 11.9 of 9,600 km of mapped ways are not drawn (6.4 km of it footways). 0.07% of the street surface lies under the ground. Every layer has a check a tile; tiles that pass, of 159: buildings, bridges, balconies, lamps' light, wires 159; covers and rooftops 158; interiors 153; cars and trees 151 (the other 8 have no trees); shops 148; furniture 146; gardens 141; names 136 (mostly: few house numbers on record outside the city). What fails is small: a door off its wall, a fence end over a line, a file slightly too big.

**Known weak spots**
- No aerial-photo colours: the photos need the MrSID decoder in `tools/mrsid/`, which is not installed. `pipeline/ortho/decode.py` is written but has never run.
- Up to about 1,850 houses are drawn too small, about 78 small buildings are missing and about 26 tiles have a false small block, where scan and map disagree.
- Expo Boulevard: the terrace has no columns on its north side, and the ground under the viaduct beside it is lumpy. The walls inside the North Skeena underpass are uneven.
- Long foot tunnels climb over the hill instead of going through it.
- 72 places where lane paint crosses another carriageway; a jumble of crosswalks at Grant McConachie Way and Aviation Avenue; Diggins Crossing is missing 142 m; the Stanley Park Causeway has no railing.
- Seen from 1.5 to 3 km, mixed land is up to a third too dark; grass beyond 8 km too.
- Shops without a photo can still be out of date, and stand only as well as house numbers and OpenStreetMap say: most of Dunbar, Macdonald, 41st and Commercial. Own recordings of those streets would fill the gap.
- About 1,900 newer laneway houses are left out, for want of an outline. New buildings with no floors on record have a guessed height. Curv, Brewery Creek and 1229/1277 Hornby could not be told from the records.
- Oakridge Park: the new towers stand, but the mall roof park between them is bare ground.

**Next, when wanted:** moving traffic and people; aerial-photo colours; Burnaby and the rest of Metro Vancouver, by the same scripts (`python -m pipeline.follow`).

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
