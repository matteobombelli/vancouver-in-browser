# Building everything from nothing (24 December 2026, on the Windows PC)
All sources are still there, nearly all in the versions used before. No account or token is needed: about 64 GB, 61 of them the laser scan; it took 16 minutes. Everything runs in WSL (the pipeline needs Unix), in a clone on WSL's own disk; `data/raw` may be a link to another disk.

## Order
`T` = the tiles of a town from `pipeline/common/region.json`.
1. Side by side: `city_vectors.fetch all`; `overture.extract all`; `backdrop.fetch`; `towns.by`, `towns.dnv`, `towns.ubc`, `towns.landcover`; `materials.fetch` (surfaces and leaves, new). One after the other, for the server's sake: `osm_detail.fetch`, `.names`, `.routes`. After `city_vectors`: `towns.parcels` (it needs the city's boundary).
2. Scan: `common.fetch_scan nv T`, `by T` (Burnaby **and** New Westminster), `ri T`, `wv T`. City and UBC: the whole file (ArcGIS item `ebadc167ec38483ab6407f55b90b3415`, 17,734,797,946 bytes) to `data/raw/lidar2022/lidar2022.zip`, then `common.scan T`. `landmarks/convention-centre-west` also reads the raw tile `490500_5458500.las` in `data/raw/slice_las`.
3. Timetable: https://gtfs-static.translink.ca/gtfs/History/2026-12-24/google_transit.zip to `data/raw/translink_gtfs_20261224/` (terms: `docs/CREDITS.md`), then `life.timetable`.
4. `towns.nudge` (without `--towns`; 93,053 outlines moved, 1 to 2 m), `overture.swap`, `towns.places`; then `common.fill_scan` for nv and wv (it reads the swapped water map); then `common.ground.raw` for all tiles (kept in `data/work/dtm`), `water.rivers`, and `common.cuts` for all tiles at once. **Look at every find of `cuts`** (below) before anything stands on that ground.
5. `cd viewer && npm ci`; `materials.bake`, `trees.atlas`, `yards.leaves`.
6. `furniture.towns`, `names.towns`, `airport.planes`, `airport.models`, `places.build`; `landmarks/writeall.py` and `viewer/tools/triangles.mjs` **before** the tiles, for trees, cars and furniture read the landmarks; `common.ramps` and `buildings.build` on the six tiles named in `trees/model.py`, then `trees.model`.
7. `follow --first T` without `cars.pack ground.pack ground.paint grass.pack airport.pack life.nature life.roads life.publish life.walks life.over cars.clear` (a `--no-` for each). `T` = about 25 sample tiles from all towns, so that these come first.
8. `bridges.seams`; delete `data/work/logs/bridges.build/SRC.ok` of the tiles it prints. `ground.paint` on the sample tiles, then `ground.paint --scale`: one brightness for the whole region, or the edges of the tiles show. It is a median, so a sample is enough and the region is painted only once. Then delete `logs/ground.paint/*.ok`.
9. `follow` with everything. `life.publish` runs once for the whole region, and only if the lanes of all 266 tiles are there; if some failed, mend them and start `follow` again. Then `follow --after`; its far trees, far ground and sounds can run beside `landmarks/writeall.py`, the rides come last (they read the stations).
10. The checks: `life.roads_check --region`, `life.walks_check`, `life.rides_check`, `pipeline.whole`. Then the pictures (`viewer/tools/tour.mjs`).

On this PC the first tiles took from 20:00 to midnight, all 266 tiles from 00:15 to about 06:30, with stops for repairs.

Afterwards, with everything built (25 December, 20 threads):
- Lanes, roads, walkways and what hangs on them again for all 266 tiles (`life.lanes` to `life.over`, `cars.clear`; 1,479 jobs): 33 minutes.
- `life.rides`: 21 minutes, most of it the free times of 368 boats, on all threads. `life.rides_check`: 8 minutes. `life.roads_check --region`: 1 minute. `life.walks_check` over the region: about 20 minutes. `pipeline.whole`: 1 minute.
- The checks of the layers (`pipeline.LAYER.check SRC`), one process a tile: start them with `xargs -P 14` or `pipeline.city LAYER.check -j 14`; one layer after the other with `-j 3` takes hours.

## How much at a time (Linux)
- `follow` starts jobs by memory: the table `GB` says what a step takes at most, and after five tiles it goes by what it has seen. These files in `data/work/logs` are read all the time: `follow.workers` (jobs at most; 0 lets the running ones end), `follow.load`, `follow.spare` (GB to keep free; below 0 it takes more risk), `follow.hold` (names of steps that must not start yet, for a mend that is still being tested).
- On this PC (32 GB, 24 of them for WSL, 20 threads) 8 to 12 jobs run side by side in the big steps, 18 in the small ones.
- **Watch the memory of Windows, not only WSL's.** WSL's file cache counts there too. With test browsers beside it Windows had 1 GB left, and every step took three to four times as long, with nothing in WSL to show for it. Remedy: drop the cache now and then (`echo 1 > /proc/sys/vm/drop_caches` as root) and allow one test browser at a time (`data/work/tmp/browsers` = 1).
- Memory of a dense tile after this night's changes, all with identical output: `terrain.pack` 6.6 -> 1.0 GB, `cars.pack` 4.6 -> 2.6, `yards.pack` 4.1 -> 2.0, `bridges.pack` 4.0 -> 1.6, `ground.paint` 3.4 -> 1.7, `rooftops.pack` 3.2 -> 2.0.
- `follow` goes by dates, not by code: after a change in `pipeline/`, delete the `.ok` files of that step for the tiles it concerns.
- Runs of your own beside it: `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`, else each takes all threads, the load rises and `follow` starts nothing. The usual causes: a tree of shapely points (use `cKDTree`), `np.isin` on a big picture of bytes, and all columns of a table for every pixel at once.

## The finds of `cuts`
45 stretches. 32 were kept: streets under a bridge or a bank, and streets over a culvert where the scan saw the creek. 13 were taken out: four on steep shores or in woods (486818,5466436; 479427,5469474; 480339,5466204; and 480328,5467625, which would close the mouth of the tunnel at Horseshoe Bay: look at that lane), three in building pits (Choy Yuen Crescent 491373,5453078 and 491329,5453081, Metro Way 500337,5452605), and six at Broadway's subway stations, where the find began inside the pit and led a ramp down into it. Those pits, 9 and 17 m deep, are now four places in `common/levels.json`, set to the plane of the half of the street that was whole.

All finds, before any was taken out, are in `data/work/dtm/cuts_all_found.bak`.

## Good to know
- **Overture keeps a release for about two months**, and `overture/extract.py` names 2026-12-16. The tables as they came are kept in `data/raw/overture_20261216`: 143 landmarks name the buildings they replace by their Overture ids.
- **Only the Mac has:** `data/work/dtm/cuts.npy` as it was cleaned there; the helper scripts under `data/work/life`; the photo work under `data/work/photos` (its results are in the repo). `data/work/H1/*_walls.parquet`, which `yards/pack.py` reads if it is there, has no writer any more.
- **Invented house numbers** in the towns are new, since `names.towns` had no older table to keep to.
- **Lettering.** `shops/atlas.py` knew the Mac's fonts only and fell back to one plain font elsewhere without a word. It now takes the likeness of each from Windows (`/mnt/c/Windows/Fonts`), so signs built here look a little different: Brush Script for SignPainter, Bahnschrift for DIN, Bodoni for Didot, Tw Cen for Futura, Lucida Fax for American Typewriter, Comic Sans for Chalkboard, Arial for Helvetica; Georgia, Times, Rockwell, Gill Sans and Arial Rounded are the same faces.
- Folders that no code made on an empty disk stopped `backdrop.fetch` and `names.build`; both make their own now.
