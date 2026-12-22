# Vancouver in the browser: build plan

**Goal:** the City of Vancouver at true scale (1 unit = 1 metre), in a browser tab, with a free-fly camera. No bike, traffic or people yet.

## Status, 22 December 2026: the whole city is built

All 84 tiles are done, with 54 landmarks. To open it: `cd viewer && npm run dev`, then http://localhost:5199. The sections further down are the original plan, kept as written; where they differ, this one is right.

| Measured on the M5, whole city loaded | Result | Budget |
|---|---|---|
| Frame time, ten heavy views, 1600x900 | 8.5 to 11.1 ms | 16 ms |
| Same at 2560x1440 (before the highway fix) | 13.3 to 14.1 ms | 16 ms |
| Test flight: typical / slowest 1% / worst frame | 11.2 / 17.1 / 22.3 ms | 50 ms worst |
| Draw calls | 173 to 276 | 300 |
| Triangles | 2.0 to 4.4 million | 3 million: **over** in 7 of 10 views |
| First view | 46 MB, 8 s at 50 Mbit/s | 25 MB, 5 s: **over** |
| Whole city on disk | 912 MB | about 1 GB |

**Real:** ground, building shapes and heights, trees, lamps, hydrants, signals, meters, drains, street layout, and 11,653 shop signs and 2,908 building names from open records.
**Invented where nothing is recorded:** window layouts and wall materials, many doors, some parked cars and utility poles, rooftop details, the logs in the Fraser booms, highway barriers and lane counts. Totem poles and public art are simple stand-ins.

**Known weak spots**
- No aerial-photo colours: the photos need the MrSID decoder in `tools/mrsid/`. `pipeline/ortho/decode.py` is written but has never run.
- Some shop names are out of date or odd ("626 626 Creative Lab"), because the public records are.
- North Shore, Burnaby and Richmond are plain backdrop.
- Small check failures left in: 14 lane poles slightly on the paving, one step touching a sidewalk, one door off its wall, one rooftop unit over an edge.
- Steep banks show a ragged edge where a sidewalk runs along their foot (Myrtle Street at Highway 1).

**Next, when wanted:** moving traffic and people; a lighter first load (buildings are 20 of the 46 MB, ground 8); Metro Vancouver, where far buildings should become instanced boxes (about 22 bytes each).

**Area:** everything inside the city boundary (about 15 × 13 km). UBC, Burnaby, Richmond and the North Shore mountains are low-detail backdrop, because the skyline looks wrong without them.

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
