# Vancouver 1:1

Vancouver, Burnaby, and North & West Vancouver at true scale, running in your browser. Reconstructed from LiDAR scans and open data. You can fly over it or walk through it.

[Open the city](https://apps.matteob.dev/projects/vancouver-in-browser/) · [How it works](https://matteob.dev/blog/vancouver)

![Downtown Vancouver and the North Shore mountains in the viewer](docs/images/vancouver.webp)

Press F to switch between flying and walking, and G to jump to a landmark. It needs WebGL 2 and hardware acceleration.

## What's in it

- **Area:** about 600 km². Vancouver, UBC, Burnaby, New Westminster, North & West Vancouver, and Richmond down to the airport.
- **City:** 303,000 buildings, 2.9M trees, and 151 landmarks and stations modelled individually.
- **Simulation:** cars, buses, SkyTrain, the SeaBus, boats, and pedestrians. Buses follow 137 real TransLink lines.
- **Weather and time:** rain, fog, and snow, by day and night.

## Tech stack

| Area | Technology |
|---|---|
| Data pipeline | Python, NumPy, SciPy, Shapely, GeoPandas, DuckDB, PyArrow, laspy, Rasterio, scikit-image |
| Viewer | TypeScript, three.js, WebGL2, GLSL shaders, Web Workers, Vite |
| 3D formats | 3D Tiles, glTF, meshoptimizer, KTX2 textures |
| Geospatial data | LiDAR point clouds, OpenStreetMap, Overture Maps, GTFS, city open data |
| Testing | Playwright, a check script for each layer |

## How it works

- **Pipeline:** Python scripts build the region in 266 tiles of 1.5 km. The ground, roofs, and trees come from Metro Vancouver's 2022 LiDAR scan. Streets, lamps, hydrants, and shop names come from city records and OpenStreetMap.
- **Streaming:** the whole region is 1.8 GB, so the viewer only loads what's in view, low detail first. The first view is about 26 MB.
- **Rendering:** at street level, the nearest buildings hide most of the city, so anything behind them isn't drawn. It runs at 170+ FPS in 1440p on an RTX 3070.
- **Simulation:** only the area near the camera is simulated, in a Web Worker, so it doesn't slow down rendering.
- **Coding agents:** the code was written by coding agents working in parallel. Each one had its own folder, a check to pass, and limits on frame time and download size.

## What's real

The ground, building shapes and heights, trees, and street layout are real. There's no open data for walls and windows, so those are guessed from each building's age, use, and height. Room interiors, gardens, and most fences are made up, and so is the number of people and vehicles.

## Run it

The built tiles aren't in Git, so the viewer needs a full build before it shows the city. The easiest way to see it is the [live app](https://apps.matteob.dev/projects/vancouver-in-browser/).

The pipeline needs Linux or macOS, Python 3.13 or newer, [uv](https://docs.astral.sh/uv/), and Node.js. A full build downloads about 64 GB and runs overnight on one desktop PC. [Building from nothing](docs/notes/from_zero.md) lists every step.

```sh
uv sync
cd viewer
npm ci
npm run dev    # http://localhost:5199
```

To type check the viewer, run `npm run check`. To write the city as plain files for any web host, run this from the top folder:

```sh
node viewer/tools/publish.mjs OUTPUT_FOLDER
```

## Layout

| Path | What it holds |
|---|---|
| `pipeline` | Python data pipeline, one folder per layer |
| `landmarks` | One folder per landmark or station |
| `viewer/src/core` | Tile streaming, visibility, and level of detail |
| `viewer/src/layers`, `viewer/src/layers-lib` | What's drawn and simulated |
| `viewer/tools` | Benchmarks, screenshots, and publishing |
| `docs` | [Plan and measurements](docs/PLAN.md), [known faults](docs/NEXT.md), [layer contracts](docs/CONTRACTS.md), [traffic and transit](docs/LIFE.md), and notes |

## Data

Open data from Metro Vancouver, the cities of Vancouver and Burnaby, the District of North Vancouver, UBC, British Columbia, and Canada; © OpenStreetMap contributors; Overture Maps; Mapillary contributors. [Every source and licence](docs/CREDITS.md).

Route and arrival data used in this product or service is provided by permission of TransLink. TransLink assumes no responsibility for the accuracy or currency of the Data used in this product or service.

## Licence

The code is [MIT](LICENSE) licensed. The data and the third-party files in this repo keep their own licences, listed in [CREDITS.md](docs/CREDITS.md).
