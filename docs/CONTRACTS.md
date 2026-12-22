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
| `data/raw/slice_las/E_N.las` | LiDAR of the slice. Classes: 2 ground, 9 water, 0 = everything else (NOT separated into buildings and trees), 7/8 ignore. About 5 points/m² |
| `data/work/slice/labelled.laz` | Same, relabelled: 6 building, 5 other things over 2 m (mostly trees), 1 low clutter |
| `data/work/slice/fp.gpkg` | Building footprints, already shifted, with `bid` |
| `data/work/slice/rf_lo/*.city.jsonl` | Rebuilt roofs from roofer, keyed by `bid` |
| `data/work/vec/<dataset>.parquet` | City and OSM vectors, EPSG:26910, ALREADY shifted (jobs D3, D4) |
| `viewer/public/tiles/<layer>/` | What the viewer loads. One folder per layer |

## Output formats
- **Streamed meshes:** GLB + 3D Tiles through `pipeline/common/tiles.py` (`glb`, `node`, `tileset`, `compress`). See `pipeline/terrain/pack.py` for a full example.
- **Points (trees, poles, hydrants...):** one little-endian `.bin` for the area plus a `.json` header giving the record layout.
- **Building mesh attributes:** `TEXCOORD_0` = metres along the wall, metres above the building's base. `_FACADE` (u8 x4) = is-wall, wall style 1-7, seed, floor height in units of 0.025 m (0 = unknown). `COLOR_0` = the real wall or roof colour (sRGB bytes) from `pipeline/style`; the shader must use it as the wall's base tint for EVERY style, glass included (it is the glass tint for styles 1 and 2).

## Viewer layers
One file `viewer/src/layers/<name>.ts` per layer, default-exporting a `LayerFactory` (`viewer/src/core/types.ts`). It's picked up automatically. Layers never import each other. Stream tiles with `streamTiles` from `core/tileset.ts`. WebGL2, three.js 0.188. Prefer `onBeforeCompile` on a standard material over a custom shader, so lights, shadows and fog keep working. Run `cd viewer && npx tsc --noEmit` before finishing.

## Landmarks
One folder per landmark, `landmarks/<slug>/`: `build.py` (pure code geometry, no downloaded models), and `landmark.json` = `{"name", "e", "n", "size" (metres across), "replaces": [Overture building ids left out of the generic tiles]}`. `build.py` writes `viewer/public/tiles/landmarks/<slug>.glb` with `glb()` from `pipeline/common/tiles.py` (tile name = the 500 m leaf that contains it, vertex colours in `COLOR_0`, several materials allowed), then runs `python -m pipeline.common.landmarks`. The LiDAR decides every height and position; your knowledge of the building decides shape and material. Limit 25,000 triangles and 300 KB. No logos, signs, artworks or lettering.

## Screenshots
`node viewer/tools/shot.mjs OUT.png --at E,N,height,heading,pitch [--only terrain,buildings,yourlayer]`

Map metres and degrees; heading 0 = north, clockwise; pitch negative = down. It prints load time, true frame cost, draw calls, triangles and any console errors. It must print `"errors":[]`. Good views of the slice:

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
