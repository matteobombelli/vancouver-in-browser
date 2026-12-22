# Where the region phase stopped (22 December 2026, usage limit reached)

Twelve jobs were stopped in the middle; everything they wrote is committed. The viewer type-checks and the pipeline compiles. Each job can go on from its private folder in `data/work/<job>/`.

**Do not build finished tiles yet:** the new ground (H1) and the new building shapes (B1) are not live. `pipeline/terrain/pack.py` is still the old, proven version.

| Job | Done | Next |
|---|---|---|
| H1 ground | road cuts, raw-ground margins of 132 tiles, docks, R1/bridges patches in | pictures of hilly streets; its walls within 3 m of `shoreworks.shore.walls()` left out; `streets.audit --lumps` before/after; then `terrain_pack_new.py` + terrain.ts live; tidal flats; UBC lumps |
| R1 roads | ways robust, lump check, seawall owned by shoreworks | `python -m pipeline.city streets.ways --missing` (70 of 159 markers); shore rock (WebGL errors to explain); audit prints ten worst |
| B1 buildings | floating top floors fixed in the private copy (267 of 1179 -> 0) | publish build + check.py; every tile built on 22 December needs a rebuild |
| N1 all layers | `pipeline.follow` ran 50 of 50 jobs on 2 tiles, 926 s | memory guard (25 % free), drains missing (463 -> 225), cars/covers checks, sheets |
| P1 speed | far levels, furniture, wires, cars live | why Commercial Drive costs twice the rest; first view < 25 MB; test flight |
| L1 light | shadow edges fixed in the private copy | go live, ten views by day and night, hiding.mjs |
| M1 materials | shaders live | shop goods, side walls, streaks, shimmer, final timing |
| T1 trees | new-town tiles pass | true leaf size near by, crowns above walks, less yellow, forest cost |
| I1 rooms | live on test tiles | six notes, viewer audit, cost, Lonsdale and Brighouse |
| Y1 gardens | live on ten tiles | cost from the air (was +1.6 to 2.1 ms, budget 0.5), tiles < 0.7 MB, lone gates, towns, denser UBC beds |
| K1 landmarks | 23 for UBC and North Shore, "covers" key | test on 490500_5461500, retakes, Go-to list |
| K2 airport | terminal, planes, Canada Line in work | markings, triangles, Richmond landmarks |

## The full rebuild, in this order

```
.venv/bin/python -m pipeline.city buildings.build -j 3
.venv/bin/python -m pipeline.follow --before
TURNS=8 .venv/bin/python -m pipeline.follow -j 8 --from airport.field,names.build
.venv/bin/python -m pipeline.follow --after
```

If the third one breaks off, start it again without `--from`: what is done stays. Then every `.check`, `streets.audit --lumps`, `above.mjs`, `walk.mjs`, `hiding.mjs`, `pipeline.whole`, timing on a quiet machine, a tour by day and night, credits, commit.
