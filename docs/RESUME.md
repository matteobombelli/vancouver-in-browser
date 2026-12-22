# Where the region phase stopped (22 December 2026, 15:42, at the user's word)

All agents and builds were stopped. Their changes to the shared code are committed. Their private work in `data/work/<job>/` and the built tiles in `viewer/public/tiles/` are only on this disk, not in git. The viewer type-checks, the pipeline compiles, two pictures of the live viewer showed no errors, and no temporary files were found among the tiles.

**What the live viewer shows:** new light, facades, textures, trees, landmarks and the Go-to menu everywhere. New ground only on some of eleven test tiles; most of UBC, North Vancouver and Richmond is still bare or on old files until the full rebuild.

## Before the full rebuild

| Job (agent id) | State | Still needed |
|---|---|---|
| H1 ground (a99b974f552411547) | new terrain live since 14:59; eleven test tiles in work: 484500_5455500 and 489000_5460000 had finished no step, the others 8 to 14 | finish them and look at them (word "safe"); tidal flats (English Bay, Iona, west of UBC, airport); doubled 64 m of seawall; worst places of the audit; three UBC streets |
| R1 roads (a1ce467f57ebfaf49) | shore rock, coping, slope fix live | `ways.py` is NOT final: the new UBC rules take away about 7,000 m² of roadway where Oyama Court is only about 780 m², so they catch too much. Compare with `data/work/R1/pways.py`; second and last try, else drop the rules. Then `streets.ways` for all tiles |
| B1 shapes (a4d2a556dd1f4ab5d) | split into `buildings.build` and `buildings.pack` live; crash on tiles without mapped buildings fixed | `doubtful()` in `footprints.py` (drops thickets and things on water that only the scan knows) went in at 15:42, untested in the full step: check that no real building goes missing (`data/work/B1/py/doubt.py`, `gone.py`) |
| P1 speed (acc31374f274b2032) | live edits passed | `data/work/P1/sorttest.sh` on two tiles, then the sorting live BEFORE the rebuild. `viewer/tools/publish.mjs` (gzipped copy) is written but the viewer cannot read zipped files yet: `src/core/unzip.ts` is missing, so do not publish with it |
| Y1 gardens (a5103b82733a879fa) | live, tiles under 0.7 MB | test on 486000_5454000 and 496500_5463000; cost from the air |
| I1 rooms (ae3f56adc93bb1b2b) | live; last change in `interiors/shell.ts` (windows below the floor on a slope) not looked at | test on 493500_5463000 |
| N1 all layers (aa1945aeb4d4c8385) | `follow.py` final | `data/work/N1/rehearse.sh 496500_5463000 480000_5455500` after "safe" and after both tiles' shapes; optional: lines of car park bays in `ground/paint.py` |
| K2 airport (aea04bafb97cb0806) | code and all landmark cards final | pictures of the terminal roof over the kerb, two shelters, the substations; the No. 2 Road, Dinsmore and Moray bridges |

Finished: D1 data, K1 landmarks, T1 trees, L1 light, M1 materials.

## The full rebuild, in this order

Build the shapes of ALL 159 tiles again: ten were done on 22 December after 15:36, but before `doubtful()`.

```
.venv/bin/python -m pipeline.city buildings.build -j 3
.venv/bin/python -m pipeline.follow --before
TURNS=8 .venv/bin/python -m pipeline.follow -j 8 --from airport.field,names.build
.venv/bin/python -m pipeline.follow --after
```

- Start `follow` only when the first command has ended, or tiles are built twice.
- If the third breaks off, start it again without `--from`: what is done stays.
- `echo 1 > data/work/tmp/browsers` while building: the test browsers took most of the processor. Delete the file for timings.
- Time: shapes a bit over an hour, step three 2.7 h with 8 jobs by a model (not measured), up to 7 h on a busy machine.

## After it

- Every `.check`, `streets.audit --lumps`, `node pipeline/streets/above.mjs SRC`, `walk.mjs`, `hiding.mjs` (view `houses` was at 0.016 to 0.047 %, limit 0.02 %), `pipeline.whole`.
- Known failures to look at: `furniture.check` 480000_5455500, `rooftops.check` 486000_5448000, `cars.check` on the airport tile (fix not run).
- On a quiet machine: ten views, flight, first view (38.9 MB now, limit 25), light at night (`data/work/L1b/ten2.sh 22`), facades (`data/work/M1/fresh.sh`, then `run_c8.sh`; towers may be over their 0.5 ms).
- Look at: Commercial Drive, Kitsilano, East Vancouver, Thunderbird Stadium's field, W King Edward's median, the Granville/Expo lid, the Canada Line, every layer in the new towns, by day and by night.
- `tools/mrsid/` (the user's decoder for aerial photos) was still absent.
- Credits in the HUD, PLAN.md and CONTRACTS, delete this file, commit.
