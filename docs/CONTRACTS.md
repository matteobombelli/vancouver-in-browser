# Contracts for every job

Read this whole page before writing code. If your job seems to need a change here, stop and say so in your report; don't change it.

## Rules
1. **Own folder only.** Write only the paths your job lists. Never touch `pipeline/common`, `viewer/src/core`, `viewer/src/main.ts`, `docs`, or another job's files. Never run git.
2. **Scripts, not hand edits.** Output must be reproducible by one command that takes a source-tile name, so it can later run on all 84 tiles.
3. **Fast.** One tile in under 60 s and 4 GB of memory. Vectorise with numpy/shapely; no per-point Python loops. Anything longer: split it and run the parts in parallel, at most 3 processes.
4. **Finish with proof.** Run your check, take screenshots with the tool below, *look at them* with the Read tool, and fix what looks wrong. Report real numbers, and say what is still wrong.
5. **No new dependencies, downloads or web services** beyond what your job names. Never spoof a browser, get round a 403, or copy code or assets from bikenyc.
6. **Short code.** The smallest script that does the job. No frameworks, no options nobody asked for.
7. Temporary files go in `data/work/<your job id>/`. Don't start or stop servers; the viewer dev server is already on port 5199.

## Coordinates (import from `pipeline/common/grid.py`, never retype)
- **Map space:** EPSG:26910, metres. Heights exactly as in the 2022 LiDAR. Sea level is about 0.3.
- **World space (viewer):** x = east - 491000, y = height, z = 5456000 - north. So +z is SOUTH.
- **Tiles** are named by their SW corner, `E_N`. Source tiles are 1500 m; leaves are 500 m. The test slice is `490500_5458500` (downtown).
- **Every vector source is offset from the LiDAR.** After reprojecting, add `SHIFT[source]` from grid.py ('city' for City of Vancouver data, 'overture'/'osm').

## Files
| Path | What |
|---|---|
| `data/work/scan/E_N.npy` | The laser scan, one file per 500 m leaf; read it with `pipeline/common/scan.py`, never directly |
| `data/work/vec/<dataset>.parquet` | City and OSM vectors, EPSG:26910, ALREADY shifted (jobs D3, D4) |
| `viewer/public/tiles/<layer>/` | What the viewer loads. One folder per layer |

## Output formats
- **Streamed meshes:** GLB + 3D Tiles through `pipeline/common/tiles.py` (`glb`, `node`, `tileset`, `compress`). See `pipeline/terrain/pack.py` for a full example.
- **Points (trees, poles, hydrants...):** one little-endian `.bin` for the area plus a `.json` header giving the record layout.
- **Building mesh attributes:** `TEXCOORD_0` = metres along the wall, metres above the building's base. `_FACADE` (u8 x4) = is-wall, wall style 1-7, seed, floor height in units of 0.025 m (0 = unknown). `COLOR_0` = the real wall or roof colour (sRGB bytes) from `pipeline/style`; the shader must use it as the wall's base tint for EVERY style, glass included (it is the glass tint for styles 1 and 2).

## Viewer layers
One file `viewer/src/layers/<name>.ts` per layer, default-exporting a `LayerFactory` (`viewer/src/core/types.ts`). It's picked up automatically. Layers never import each other. Stream tiles with `streamTiles` from `core/tileset.ts`. WebGL2, three.js 0.188. Prefer `onBeforeCompile` on a standard material over a custom shader, so lights, shadows and fog keep working. Run `cd viewer && npx tsc --noEmit` before finishing.

## Landmarks
Streets whose level the scan gets wrong (under a terrace, a highway, a rail yard) are drawn by hand in `pipeline/common/levels.json`, which explains its own keys. After a change there, rebuild the tile from `retaining.level` on.

One folder per landmark, `landmarks/<slug>/`: `build.py` (pure code geometry, no downloaded models), and `landmark.json` = `{"name", "e", "n", "size" (metres across), "replaces": [Overture building ids left out of the generic tiles]}`, and optionally `"clear": [[e0, n0, e1, n1], ...]` (spans where pipeline/bridges sets no columns) and `"decks": [[e0, n0, e1, n1], ...]` (bridge decks the landmark draws itself) and `"over": [[[e, n], ...], ...]` (its decks where the scan took them for ground: the terrain stays 0.6 m below, nothing grows there) and `"roof": [[[e, n], ...], ...]` (roofs it draws on a building that stays generic: rooftops.pack puts nothing there) and `"lights": [[e, n, height], ...]` (lamps that pipeline/lamplight shows from afar at night). `build.py` writes `viewer/public/tiles/landmarks/<slug>.glb` with `glb()` from `pipeline/common/tiles.py` (tile name = the 500 m leaf that contains it, vertex colours in `COLOR_0`, several materials allowed), then runs `python -m pipeline.common.landmarks`. The LiDAR decides every height and position; your knowledge of the building decides shape and material. Limit 25,000 triangles and 300 KB. No logos, signs, artworks or lettering.

## Screenshots
`node viewer/tools/shot.mjs OUT.png --at E,N,height,heading,pitch [--only terrain,buildings,yourlayer]`

Map metres and degrees; heading 0 = north, clockwise; pitch negative = down. Height is above SEA LEVEL: downtown streets lie at 5 to 45 m (Burrard at Alberni: 31 m), so eye height there is ground + 1.7. It prints load time, true frame cost, draw calls, triangles and any console errors. It must print `"errors":[]`. Good views of the slice:

| View | `--at` |
|---|---|
| Harbour, looking south | `491250,5460700,520,180,-24` |
| Between the towers | `491250,5459250,90,150,-8` |
| Close to a street | `491120,5459050,45,135,-12` |
| Straight down | `491250,5459250,1300,0,-89` |

## Budget for the slice, everything on, 1600x900
16 ms or less per frame on this Mac in the harbour view (aim for 6), 300 draw calls or fewer, 25 MB or less downloaded for the first view, 3 million triangles or fewer.

## Added since the start
- `osm_roads.parquet` has `oneway`: 1 = traffic only in the line's direction, -1 = only against it, 0 = both ways. Never guess directions.
- Screenshots of the scene only: leave `hud` out with `--only`, or press H.
- Texture encoder: `isPerceptual` stays off (measured: 30% less colour drift).
- 491270,5459020 is Hornby at W Georgia. Burrard at W Georgia is about 120 m north-west of it.

## Detail phase (jobs S1...)
Goal: much more detail at the same smoothness. Real positions first; where nothing is recorded, place things where they would sensibly be, the same way every run (seed from position or id), and say in your report what is real and what is invented.

- **Shared light, `viewer/src/core/day.ts` (read it).** `day.hour` is the clock, `day.u.uDayNight` goes 0 (day) to 1 (night). Pass every standard material through `share(material)` last; `streamTiles` does it for you. That gives your shader `vDay` (world position), `lampLight()`, `mirror()`, `surf()` and light from the street lamps. Name nothing of yours `uDay...`, `vDay`, `uSurf`.
- **Shared surfaces, `viewer/src/core/surfaces.ts`.** `surf(SURF_BRICK, metres)` returns brightness (average 1), slope x, slope y, roughness. Use it for all close-up texture; add no images. It is a flat placeholder until job S1 lands; write against the interface.
- **Exposure is always 1.** Linear light levels at night: lit window 0.5-1.2, lamp head or car light 3-5, sign 1-2, ground under a lamp about 0.9 x its colour.
- **Shadows:** set `castShadow` only if the thing is over 1 m, and do `day.shadows++` when casters appear or leave.
- **Draw distance:** shrink or fade things out before they get smaller than about 2 pixels. Nothing may pop, shimmer or flicker. Use one InstancedMesh or one merged mesh per kind; copy how `layers/furniture.ts` refills by 250 m cell.
- **Budget per new layer** in the street view: 0.3 ms, 6 draw calls, 200,000 triangles, 0.7 MB of tiles, 5 ms of one-off work in any frame, unless your job says otherwise.
- **Measure with** `node viewer/tools/cost.mjs --without yourlayer` (a new layer) or `--base --only backdrop,bridges,buildings,furniture,landmarks,shoreworks,sky,streets,terrain,trees,water` (a changed one, against the frozen version on port 5198). Both take `--at` and `--hour`. Other jobs share the machine: trust `added_ms`, and repeat if it surprises you.
- **Look at day and night:** `shot.mjs ... --hour 21`. Test pages ignore live reload, but another job may have a file half-saved: use `--only` with the layers you need.
- **New data in `data/work/vec/`** (already shifted): `city_sewer_manholes`, `city_sewer_catch_basins`, `city_water_control_valves`, `city_street_lighting_junction_boxes`, `city_street_lighting_service_panels`, `city_parking_meters`, `city_motorcycle_parking`, `city_disability_parking`, `city_drinking_fountains`, `city_food_vendors`, `city_wayfinding_map_stands`, `city_public_washrooms`, `city_public_art`, `city_storefronts_inventory` (yearly; latest 2026), `osm_detail` (kind, tags as JSON: trolley_wire lines, power poles and minor lines, bus stops, cabinets).
- Street surfaces, kerbs and heights: import `Ground`, `surfaces`, `vectors` from `pipeline/streets/pack.py` as `pipeline/furniture/pack.py` does, so things stand on what is drawn.

## City phase (jobs C1...): this replaces anything above that disagrees
Goal: the same quality on all 84 tiles of Vancouver, and a design that would still work for all of Metro Vancouver (about 20 times as big). So: **nothing may be loaded, listed or looped over for the whole city at once**, in the pipeline or in the viewer, except tiny index files.

- **Every pack is `python -m pipeline.<layer>.pack SRC`**, works on any tile (only houses, only park, only sea, partly outside the city, nothing at all), and may run for 4 tiles at the same moment. It never reads another tile's output, except through `margin`/neighbour helpers named here. Run on many tiles with `python -m pipeline.city <layer>.pack SRC SRC ... -j 3`.
- **Test tiles:** `490500_5458500` downtown, `492000_5455500` Mount Pleasant, `489000_5457000` Kitsilano, `490500_5457000` False Creek and Granville Island, `492000_5457000` Olympic Village and Strathcona. Make your layer work on all five. The other 79 are built later by the lead; don't build them.
- **The scan:** `from pipeline.common.scan import read`; `p = read(src, margin=0, only=None)` gives `.x .y .z .classification .label ...` in map metres. `slice_las`, `labelled.laz` and `slice/fp.gpkg` no longer exist.
- **Buildings:** `from pipeline.common.footprints import footprints`: `bid`, `geometry`, `mine` (False = a neighbour tile's). Heights and more: `data/work/G5/SRC_buildings.parquet`.
- **Ground:** `from pipeline.common.ground import dtm, height`; `height(src)(x, y)` works up to 64 m outside the tile. Street surfaces: `Ground(src)`, `vectors(src)`, `surfaces(load, r)` in `pipeline/streets/pack.py`.
- **Whose thing is it?** A thing belongs to the tile that holds its anchor point: `e0 <= x < e0+1500`. Read inputs with a margin so that both sides of an edge agree, then keep only your own.
- **Meshes:** `tiles.publish(layer, SRC, build)`. **Points:** `parts.publish(layer, SRC, records, head, own)` writes `tiles/<layer>/SRC.bin` and joins `index.json`; positions are small integers from `parts.corner(SRC)`. In the viewer use `parts()` from `viewer/src/core/parts.ts`: it fetches tiles near the camera, spreads the work over frames and forgets far ones. Things drawn within R metres need `reach` = R + 300. Size instance buffers for a fixed maximum and drop the farthest when full; never scan the whole city to find the busiest place. Memory must stay flat on a flight across the city.
- **Trees that stand near things:** `from pipeline.trees.read import standing`; `standing(src)` -> array of x, y (map metres), crown radius, height. (Job C2 writes it; until it lands, read the old `trees.bin` yourself.)
- **The street belongs to traffic.** Nothing that stands (trees, poles, signs, meters, racks, parked cars in a travel lane) may be on the carriageway: test against `surfaces()`. The user noticed trees in roads and cars standing in traffic lanes; that is what this phase must fix.
- **Real names and places** (all already shifted): `city_storefronts_inventory`, `city_business_licences` (current trade names, address, type), `city_property_addresses` (99,705 house numbers), `osm_names` (24,644 named shops, offices, buildings, artworks and mapped doors: `kind`, `name`, `tags`), `city_zoning_districts_and_labels`, `city_schools`, `city_community_centres`, `city_libraries`, `city_fire_halls`, `city_cultural_spaces`, `city_electric_vehicle_charging_stations`, `city_bike_racks`. Never use Google Maps. Never show a private person's name.
- **Look at eye height**, 1.7 m above the pavement, as well as from the air: that is where the user finds mistakes.
- Port 5198 no longer runs; measure with `cost.mjs --without yourlayer`.

## After the city phase
- **Ranges.** 1 m of `geometricError` = 130 m of switching distance, on every screen size (`core/tileset.ts` scales it). Give every pack a range: `tiles.within(node, metres)`. Nothing may load at any distance.
- **Buildings have four levels:** full to 1.3 km, then 2.6 km, then 3.4 km; beyond that boxes, only for those over 14 m tall or 900 m2.
- **Landmarks are one `BatchedMesh`** (`viewer/src/layers/landmarks.ts`). Add it to the scene only once it holds geometry; an empty one breaks the shader.
- **Reflections** (`layers-lib/sky/city.ts`) load only what is near the camera. Never point them at a whole layer.
- **Motorways** (`class == 'motorway'`): `verge()` in `pipeline/ground/paint.py` makes grass instead of sidewalk, `highway()` in `pipeline/streets/pack.py` draws lanes and the barrier.
- **After changing `surfaces()`** rerun, in this order: streets, furniture, then wires, covers, shops and cars, then each `.check`. After `paint.py`: ground.paint, ground.pack, grass.
- **Tools:** `viewer/tools/views.mjs` (frame cost in ten heavy views, 40 s), `requests.mjs` (download per layer), `bench.mjs --only load,flight`; `python -m pipeline.whole` (is every tile there?).

## Region phase (jobs R1...): this replaces anything above that disagrees
What the user asked for: less detail far away; faster at the same look; insides of shops and buildings, as true to life as possible; UBC, North Vancouver, and Richmond down to the airport; roads that all connect and make sense, also in parks; noisy data cleaned up and gaps filled so that it looks right; trails, sidewalks and roads that look different; tidier trees; fences and gardens in front of houses; hills you can see; better textures and more detail wherever speed allows.

**The standard to aim for** is in `data/work/ref/*.png` (pictures of another person's Vancouver). Look at them: weathered real materials, strong light and shade, glass that shows a room and a reflection, real rooms behind it. Aim for that quality. Never open that site's code, and never copy its shaders, models, pictures, names or text.

**How to judge your work.** Stand at eye height (ground + 1.7 m) in at least eight places of your own choice, different neighbourhoods, day and night, plus two from the air. Ask of every picture: "would someone who lives here believe this?" List what is wrong, fix it, look again. A passing check is not enough. Send no picture you haven't looked at.

**Real first, then sensible.** Use recorded data where it exists. It is noisy: when it gives something that can't be true (a road that stops in a lawn, a trunk on a trail, a 1 m wide wall stub, a fence through a house), correct it or fill the gap with what would normally be there, the same way every run (seed from position or id). Small corrections and interpolations are wanted. Say in your report what you invented.

**Any tile, any town.** The region grows to about 170 tiles, and the new towns have no City of Vancouver records. Everything must work with only the scan, `osm_*` and parcels, and get better where city records exist. Never write a list of tiles or streets into code; `from pipeline.common.scan import city` gives the tiles.

**Speed is a feature.** Whole frame, 1600x900, everything on, in `viewer/tools/views.mjs`: 10 ms or less, 3 million triangles, 300 draw calls, 25 MB for the first view, no frame over 33 ms in the test flight. Things that add detail must exist only near the camera and vanish without a pop:

| Thing | Drawn within | Its share |
|---|---|---|
| Rooms you can enter | 60 m (seen through glass from outside), nothing loaded beyond 150 m | 0.8 ms, 10 calls, 250,000 triangles |
| Fences, hedges, garden plants, steps, low walls | 250 m, shrinking away | 0.5 ms, 6 calls, 250,000 triangles |
| Street furniture, signs, meters | 350 m | as now |
| Parked cars | 500 m, boxes beyond 120 m | as now |
| Trees | leaves near, cards beyond | no slower than now |

**Working together.** Seven agents share this checkout and this Mac (10 cores, 24 GB). Edit only the files your job names; if you need a change elsewhere, make the smallest hook you can describe and put it in your report under HOOKS, or ask the lead with SendMessage to "main". Never run git. At most 3 processes at once, one headless Chrome at a time. Timings are noisy while others work: compare with and without your change in the same run (`cost.mjs`). Build and test on the five test tiles plus the ones your job names; the lead rebuilds the rest. No downloads. Don't touch the dev server on port 5199.

**Commands must be quick.** Split long work into independent parts and run them at the same time, within the limit above. A script that checks or measures should finish in about a minute, unless a longer run is needed for a sound answer. Still run every check, as often as you normally would.

**Report** (under 400 words): what changed, files, numbers before and after, what is invented, what is still wrong, HOOKS, the exact command for the lead to rebuild every tile and its time per tile, paths of your best four pictures.

## Main streets phase (23 December 2026): this replaces anything above that disagrees
**Where a shop stands.** The City's storefront survey gives each shop the centre of its lot: use only its address, never its point. `pipeline/names/build.py` places a shop, in this order, by a street photo, by OpenStreetMap's own point, by its house number along the street. `data/work/names/SRC_walls.parquet` says for each wall whether it is a shopfront (`side` 1), the back of a building with shops (2) or another street wall (3); its (ux, uy) runs left to right as seen from the street.

**Walls know what they are.** The fourth byte of `COLOR_0` is 10 x type + age as before, + 100 on a shopfront wall, + 200 on a back wall of a building with shops (255 = unknown). `pipeline/buildings/fronts.py` is the one place that decides this and the floor lines above shops (`GROUND`, 4.2 m): shops, balconies and the viewer's `facade.ts` all follow it. Shops never get a window or a sign on a back wall.

**Street photos** (`pipeline/photos/`, Mapillary, CC BY-SA 4.0; the token is in `data/mapillary.token`, never in code, a URL or a log). Only facts read from the photos are kept, never a picture: `shops.tsv` (place, width, door, sign colours of a shop front) and `walls.tsv` (wall colour and material), both written by `seen.py`; `hand_shops.tsv` and `hand_walls.tsv` are measured by hand and win. `run.sh` does all but the reading by eye, whose rules are in `READING.md`. Two traps: a phone's position is often 5 to 15 m off for a whole run of photos (`align.py`), and a camera mounted upside down gives an upside-down pose for an upright picture (`over` in `pick.py`). Colours read from a photo go through `seen.paint`, because the viewer's film curve would make them too strong.

**Buildings newer than the scan** (September 2022): `pipeline/buildings/since.py` collects what the records say, `renew.py` holds it against the scan; in doubt the scan is right. What stood on such a site in 2022 must go too: `pits.py` draws the ground of a finished one straight from edge to edge (`pit` in `common/levels.json`; rebuild from `streets.level` on), and `trees/build.py` takes no crane or pylon for a tree (`lone`), nor what stands more than 15 m inside a port terminal (`docks`).

**Shops on a street corner have two windows.** `tiles/interiors/SRC.bin` holds the room records, then the names, then one `CORNER` record for each room with a second shop window (`pipeline/interiors/pack.py`; fields in `index.json` under `corner`, count per tile in `corners`). `room` is the room's number, `right` says in which side wall the window is; the bays run from the left as seen from that street. Pack a tile's rooms only after its names, buildings, balconies and shops: `interiors.pack` stops if the names are newer than the fronts.

**Floors inside.** `floorAt` in `core/solid.ts` gives the floor of the open room a camera is in; `fly.ts` uses it as the ground there.

**Lettering stays in front of its board.** `shops.pack` keeps places to 2.5 cm, more than the gap between letters and board: `infront()` moves each text to the nearest place that is surely in front. Anything new that lies on something else by less than 5 cm needs the same. Doors keep off spots where the ground steps up or down right at the wall (`door()`). Letters whose colour comes from a photo keep a contrast of 3 to 1 with their board (`nearest(c, on)`).

**Nothing may be drawn for the first time in flight.** The driver builds a program at its first real draw, 60 to 200 ms on a first visit. `core/warm.ts` draws one of every kind, and its shadow, while the page loads; so put a new kind of material into the scene from the start, even hidden or empty, and never put a tile's own number into the shader text (`shops.ts` had one shader for each letter height): pass it as a uniform. Test with `node viewer/tools/bench.mjs --only flight --cold`: no frame over 50 ms.

## More towns (23 December 2026): Burnaby, New Westminster, West Vancouver
**Adding a town**, in this order; every step takes the new tiles only and leaves the rest as it is:
1. Its tiles in `pipeline/common/region.json`, its scan's item number in `fetch_scan.py`; fetch and split the scan. `python -m pipeline.common.region` takes out tiles that are only sea. Where the survey left land out (the closed Capilano watershed), `python -m pipeline.common.fill_scan SRC ...` fills the hole: true ground from the 30 m heights, and invented forest copied from the nearest wooded leaf.
2. `pipeline.overture.*`, `osm_detail.ask` and `osm_detail.build` for the wider region into `data/work/vec/new/`; `python -m pipeline.towns.nudge --towns by,nw` moves only these towns' outlines onto the scan; `pipeline.overture.swap --check` names every old row that would change, then swap. Then `towns.parcels`, `towns.places`, `water.rivers`.
3. `python -m pipeline.common.cuts SRC ...` for the new tiles only: it adds the streets the scan has at a wrong level. Look at every one (`--list`), take the false ones out (`--drop E,N,...`): steep shores, streets over a tunnel, building sites.
4. The town's own records, if it publishes any, as `pipeline/towns/<town>.py` (see `by.py`), then `furniture.towns` and, after it, `names.towns`. A street block and an invented house number keep what they have in the table in use, so the old towns stay the same.
5. `python -m pipeline.follow` for the new tiles and the old ones beside them (the old ones from `streets.ways` on, or from `buildings.build` where the town's own outlines reach into them), then `--after`.
6. Street photos: `python -m pipeline.photos.list TOWN,...`, then `photos/run.sh` as before. Walls photographed before keep their photos and signs, and `photos.seen` keeps every row of a building it already has (`seen all` writes all anew).

**Heights go from -50 to 1,500 m.** A scan leaf that reaches above 605 m keeps `z` in four bytes (`TALL` in `common/scan.py`); read the scan through `read()` only. A packed format whose height is two bytes of centimetres needs an offset for its tile.

**High-voltage lines** (`pipeline/pylons`, layer `pylons`). Supports and routes from OSM, their real place, height and arms from the scan where it has them (`fit.py`), else from the neighbours on the same line (`stand.py`); wires hang between the arms' ends, across tile edges too. The street poles of `wires` stay as they were. `clear.not_trees()` keeps wires and towers from being taken for trees, `clear.feet()` keeps parked cars off the legs. Check: `python -m pipeline.pylons.check SRC ...`.

**Streets on hillsides** (`retaining/level.py`). `even()`: a carriageway lies on a plane fitted through its own middle, and its edges stray no more than 10 to 25 cm from it, whatever the scan saw of a bank inside the drawn road. `shoulder()`: the land beside it stays within some 35 cm for 3.5 m, because the near mesh has a point only every 2.5 m. `false()`: a wall at a street's edge whose top would stand over .8 m above that street is no wall. Level crossings, underpasses and decks are left alone. After a change there, compare `python -m pipeline.streets.audit` before and after (rows `lump` and `step`).

**Front doors without an address** (`names/build.py` `silent()`): homes and public buildings that no address list knows get an invented door, without a number, on the wall that faces the nearest road, drive or path; a terrace gets one every 6.5 m or so. `names/check.py` asks for a door on 85% of the buildings, not for numbers.

**Planted ground** (`ground/paint.py` `wild()`): the worldwide "forest" shape is coarse, so it counts as woodland only where Metro Vancouver's own 5 m land cover agrees. Ground that no map names takes its look from the same land cover (`seen_as()`): grass where it saw lawn, shrubs or trees, dirt where it saw bare soil, paved otherwise.

**Things over water**: no small boats within 45 m of a landmark that floats (`shoreworks/pack.py`), no walls in a lake over 2 ha (stumps on the bed of a drawn-down reservoir).

## Speed phase (25 December 2026): fast in Firefox too
Measure with `viewer/tools/perf.mjs before=URL after=URL`: the same tests in Firefox and Edge, for two versions, one after the other. Judge by Firefox: it is the slowest there is on Windows, and it hides nothing.

**What Firefox on Windows does not do.** It keeps no shaders between visits, so every visit builds all of them, one after another. It has no `KHR_parallel_shader_compile`, no `WEBGL_multi_draw` and no timer for the graphics card. Every question to the graphics card (`getQueryParameter`, `getProgramParameter`, `readPixels`, `getError`) waits for another process, .06 ms at best and as long as a shader takes at worst. A fence (`fenceSync`) is reported 1.15 s late.
- So: never ask the card anything in a frame. No occlusion queries: `core/hidden.ts` shrinks the depth of the last picture, fetches it without waiting and tests boxes in script.
- To know when the graphics process has got somewhere, use `mark()` in `core/mark.ts`: a worker asks and waits in the page's stead.
- Large work (a program, a texture, a big buffer) while the cover stands goes through `built.turn()` in `core/gate.ts`. Firefox's line to the graphics process is short: with many large things in it, the next small call stands still for up to 55 s.

**What makes a shader slow to build** (Direct3D's compiler, the same in every browser). Not its length. It is the number of variables a branch may change, times the number of branches. A chain of 25 ifs that each set 5 to 20 variables cost 2.4 s; the same as a table read costs nothing. Time grows faster than size, too: three parts that took 1.0 s alone took 1.8 s as one.
- Looks go into a table (a uniform array or a small picture) that one piece of code reads. One `gMaterial(kind)`, not one branch for each material.
- Noise comes from a small repeating picture, never from a hash worked out for each pixel.
- One program for things that differ in a number: pass the number as a uniform or an attribute. `#define` only for what must not be there at all. Two sides, one side and shadows are programs of their own in three.js.
- A picture read inside an if needs `textureGrad` or `textureLod` with slopes worked out outside.
- Budget: 150 ms for a new material on the shared light, 1 s for the largest (`ground`, `facade`). All of it now: 90 programs, about 11 s of building in a load of 14.7 s.

**What costs script time.** three.js sets up every object by itself: about 40 calls each. Meshes of one material go into a `bundle()` (`core/bundle.ts`), and lists of what is in view are made anew only when `watch()` (`core/hidden.ts`) says so, with some slack round the picture.

**Never run ahead of the card.** `ahead()` in `core/mark.ts` leaves a turn out when three pictures are still waiting to be drawn; without it a weak card in Edge stops for 40 to 130 ms now and then. Call `van.turn()` in tests of motion, `van.frame()` to draw one picture whatever happens.

**The cover** (`core/cover.ts`, `index.html`) stands until every shader is built and every file of the first view is there. Nothing is drawn behind it. A layer that builds shaders or loads files at its start needs to do nothing for that; `busy()` keeps the cover up.

## After the first visitor (26 December 2026): bridges, people, look, sound
What Matteo saw and what holds since. Details in `docs/notes/bridges.md`, `walks.md`, `look.md`, `sound.md`.
- **Under a deck the scan knows nothing.** Whoever puts something on the ground asks `common/beneath.py`: `overhead()` (is there a deck, how high), `floor()` (the ground there), `shade()` (nothing grows there). Whoever puts something on a deck asks `bridges/edges.py` where its sidewalks and kerbs lie. Never take the first height the scan gives near a bridge.
- **What a landmark owns** (`decks` in `landmark.json`) is its own deck, not what crosses it.
- **Nobody walks where one may not:** no crossing in the middle of a block, no way along a roadway or a back lane. Judge by the drawn street (`life.walks_seen`), not by the walkways' own books.
- **The last pass** (`layers-lib/sky/finish.ts`) is one program for everything that is done to the finished picture. Add to it, do not add another pass: each costs a copy of the whole picture. A material that sets its own fog keeps `vFogRay` in view space.
- **Sound stays in the background:** measure every change with `viewer/tools/hear.mjs`; a street lies at about -36 LUFS, nothing jumps out by more than a few dB, and nothing sharp comes twice within its rest (`may()` in `scene.ts`).
- **After a change of decks:** `bridges.build`, `bridges.seams`, and `bridges.build` again for the tiles it names; then `follow` until nothing is due, then `follow --after` (trains read the decks).
