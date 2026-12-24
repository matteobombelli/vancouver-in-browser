# What is left to finish the city

Written 24 December 2026, about 15:45, when all work was stopped. Nothing is running. `PLAN.md` says what the city is, `docs/LIFE.md` how everything that moves fits together, `docs/notes/` holds each part's own detailed notes.

**This repository holds the code only.** The built tiles (`viewer/public/tiles/`, 2.3 GB) and the sources and working files (`data/`, 156 GB) are not in git. They are on Matteo's Mac, and every path below that starts with `data/` exists only there. `python` below means `.venv/bin/python`, run from the project's folder. A fresh clone does not show a city until its tiles are copied in or built again.

To look at it on that Mac: `cd viewer && npm run dev`, then http://localhost:5199. R changes the weather, M the sound.

## Where it stands

| Part | State |
|---|---|
| Ground, buildings, streets, 266 tiles | Complete, but 110 tiles are being built again for better bridge ends, and that is 25 % done. Those tiles are a mix of old and new parts until it is finished |
| Traffic lanes, signals, bus routes | Published for the first 15 of 266 tiles only (downtown and around it), in an older version. **Most of the city has no moving traffic yet** |
| Walkways for pedestrians | 90 tiles final, 66 to build, 110 waiting for the rebuilt ground |
| Cars, buses, bicycles | Drive, stop, turn and follow the timetable. Still hit people, and some buses leave their line |
| Pedestrians | Walk, wait, sit, use crossings and umbrellas |
| Trains, SeaBus, ferries, boats, aircraft | Published for the whole region (97 trains, 367 boats). Nobody gets on or off yet |
| Birds | In. Six tiles to repeat (step 9) |
| Weather | In: rain, wet streets, snow, fog, clouds |
| Sounds | In, all made in code. **Nobody has listened to them yet**, they were only measured |

## Steps, in this order

Steps 1 to 6 build on each other. Step 7 can run beside them.

### 1. Finish the ground (3 to 4 hours of computing)
```
data/work/life/lead/big.sh -j 5
```
Without `--from` it takes up what is missing (2,229 of 2,766 jobs). Progress: `.venv/bin/python data/work/life/lead/progress.py`. The 110 tiles are in `docs/notes/tiles_rebuild_110.txt`. Do not change `pipeline/` code that it uses while it runs, and start it only once.

Then:
1. `python -m pipeline.bridges.seams`, and `python -m pipeline.bridges.pack SRC` for each tile it prints. It closes 14 height steps where one bridge lies in two tiles. Tested on the numbers, not yet built.
2. `python -m pipeline.follow` with `--after` for the far trees, far ground, landmarks, far view, backdrop and place names.
3. Look at: Granville Bridge at both ends, Cambie, Willingdon, Anderson, the Commercial Drive cut, the rails in New Westminster, and Waterfront Station from the harbour.

### 2. SkyTrain stations and tracks (`docs/notes/stations.md`)
- Seven new stations are drafted, but do not match the laser scan closely enough. The measured corrections are in the notes.
- Aberdeen and Lansdowne platforms are 0.32 and 0.25 m too low. Horseshoe Bay has a fixed ferry that should go, since the real one sails now.
- Two track steps at tile borders: at 494273,5457000 the right height is 13.56 m, at 492080,5458500 about 10.3 m. Both lie inside new stations (VCC-Clark, Stadium).

### 3. Traffic lanes for all 266 tiles (`docs/notes/roads.md`)
1. `bash data/work/life/roads/run.sh first` (16 tiles). The script has never run: try it on two tiles without bridges first.
2. Look at the pictures of lanes beyond islands and of turning lanes without a light, and mend what the check shows.
3. `bash data/work/life/roads/run.sh all 5`, then publish as one set: `python -m pipeline.life.roads --publish`.
4. Anderson Street bridge: its bicycle lanes leave cars only 2.1 m for both directions together.

### 4. Lane lines on bridges (`docs/notes/deck_lines.md`)
Every wide bridge has two yellow lines down the middle and no lane lines, so cars drive on the paint. `pipeline/life/deck_lines.py` is designed but not written. `pipeline/bridges/pack.py` then has to draw its lines, and the bridge tiles are packed once more.

### 5. Walkways (`docs/notes/walks.md`)
1. `python -m pipeline.city life.walks $(cat docs/notes/tiles_walks_66.txt) -j 4`. These do not need step 1.
2. After step 1, the 110 tiles the same way. Delete their `data/work/life/walks/raw/SRC.pkl` first.
3. After step 3, `python -m pipeline.life.walks --over` for all 266, then `python -m pipeline.life.walks_check`.
4. Four dense tiles are 137 to 157 KB, over the 130 KB limit. Two ways to save 11 % together are in the notes.

### 6. Parked cars out of the lanes
`pipeline/cars/clear.py` for real, once the lanes are final.

### 7. Things that move
- **Traffic** (`docs/notes/traffic.md`): buses must go straight on from a stop in a right-turn lane (R5 at 491738,5459170, also 7, 14, 16, 20 and 22). Bicycles must give way to people at lane mouths. The check for red lights counts some right turns wrongly.
- **People hit by vehicles** (`docs/notes/walkers.md`): 81, 10 and 46 in ten minutes at three places at 17 h. 59 of the 137 are people walking into standing vehicles, about 20 of them at one lane mouth (491299,5458911).
- **Passengers** (`docs/notes/rides.md`): the code to board trains and the SeaBus is written in `data/work/life/rides/boarding.sh`, passes the type check, and has never been seen running.
- **Cost of crowds** (`docs/notes/figures.md`): 800 people took 1.9 to 3.0 ms a frame on a busy computer. The budget is 0.6 ms. A normal street with about 150 people has not been measured.
- **Weather** (`docs/notes/weather.md`): small waves close by and softer sun in fog are ready in a working copy, to be looked at and installed. Lights mirrored in False Creek at dusk are too bright. Vehicle lights show through thick fog. Fair weather may cost up to about 0.3 to 0.6 ms over open water; the last measurements were too noisy to tell.

### 8. Put the new steps into the pipeline
Add ramps, roads, walks, `--over`, clear, rides, sounds and timetable to `pipeline/follow.py`, so that a changed tile rebuilds its life too. Only while no build is running.

### 9. Check everything
- Birds again for 490500_5451000, 492000_5454000, 493500_5461500, 501000_5457000, 505500_5449500 and 480000_5463000.
- Speed on a quiet computer, against the budgets in `docs/LIFE.md`: views by day and night, a flight, a first visit, 2560x1440. Also landmarks, whose walls are drawn from both sides now.
- Look at every town by day, at night and in rain. Listen to the sounds.
- An error "computeBoundingSphere: radius is NaN" was seen once; its source is unknown.
- Then update `PLAN.md` and `docs/CREDITS.md` and commit.

## Rules that stay
- Never commit `data/`, the Mapillary token (`data/mapillary.token`) or TransLink's timetable file. TransLink's required notice stays at the top of the credits, and none of its logos or marks are used.
- Sounds and models are made in code. A new download source needs Matteo's yes first.
- Lanes, signals, stops, routes, timetable and tracks come from data. How many people and vehicles there are, who they are and what they do is invented.

## Waiting for a decision
- **Surrey and White Rock:** 192 more tiles, about 37 GB of laser scan to download. Not started.
