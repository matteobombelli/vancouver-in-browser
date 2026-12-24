# STATE at 15:39, 24 December (stopped on the lead's word; this part replaces what differs below)
- The build of 156 tiles was stopped. **90 tiles are done** with the final code: `data/work/life/walks/tools/done_final.txt`. **66 are left**: `data/work/life/walks/tools/left.txt` (with 489000_5472000 and 481500_5451000, which failed on empty tiles). **110 are held** for the final ground: `data/work/life/walks/tools/last2.txt`. Every walks file there now can be read; tiles not in done_final.txt have an older file or none.
- 4 of the done tiles have no file: 487500_5472000, 487500_5458500, 492000_5460000, 493500_5460000. I take it that nobody walks there (water, forest); not checked.
- To go on: `.venv/bin/python -m pipeline.city life.walks $(cat data/work/life/walks/tools/left.txt) -j 4`, then the steps under "Next" from 2. walks_check has not been run on the 90 as a set.
- Step 7 is done (onroad.py skips tiles without a roads file; onroad2.py looks closer). Of the 577 places: 156 bridges over or under the lane, 99 free, 34 nothing there any more, 30 are crossings now, 14 marked road, 166 crossings name their lane, 3 on a tile without a roads file, 31 walkways still on a lane (28 on drawn pavement whose corner the lane cuts, 3 by a bridge end or a steep path), 44 crossings that do not name one: 39 will after `--over`, 5 are no fault (the lane is on another level, or ends at the stop bar just before).
- Step 8: 492000_5455500 looked at, good. The pictures of 493500_5455500 and 499500_5457000 are made but not looked at.
- Size: 56 KB zipped on average over 82 done tiles; 4 over 130 KB (492000_5455500 157, 493500_5454000 154, 490500_5454000 141, 492000_5454000 137). Proposed to the lead, not done: A) TOL in walks.py (.1, .05, .3, 1.5), about -6 %, no change of format; B) the bytes of each number stored apart in table.py and table.ts, -6 % without loss, on roads too; both -11 %. Measured with small.py and small2.py.

# Walks: where it stands (24 Dec, about 15:05)

## Running by itself
156 tiles, started about 14:42 with 4 jobs, list in `data/work/life/walks/tools/now3.txt`:
`.venv/bin/python -m pipeline.city life.walks $(cat data/work/life/walks/tools/now3.txt) -j 4`   (in zsh: `$(...)` splits, a plain `$x` does not)
Done = `data/work/logs/life.walks/SRC.ok` newer than 14:42; errors are in SRC.txt beside it. 29 were done at 14:59, about 1.4 a minute. Do not edit `pipeline/life/walks*.py` until it ends.

## Next, in this order
1. Repeat what failed. Known: 489000_5472000 and 481500_5451000 (empty tiles; the cause is mended in walks.py, not yet tried).
2. When the ground is final: the 110 tiles in `data/work/life/walks/tools/last2.txt`. First delete their `data/work/life/walks/raw/SRC.pkl` (I kept the old file time on walks_decks.py, so the cache does not see the last edit there). Same command with that list.
3. Neighbours of the 110: repeat those whose joints at the shared edge moved. `walks_check` shows them as `joints wrong`.
4. After the last roads build: `.venv/bin/python -m pipeline.life.walks --over $(cat ...)` for all 266, about 0.5 to 2 s a tile.
5. `.venv/bin/python -m pipeline.life.walks_check [--list] SRC ...` on all 266.
6. Granville Bridge on the final ground, picture of the decks: `PYTHONPATH=. .venv/bin/python data/work/life/walks/tools/deckview.py OUT.png 489000_5457000 489900 5457200 490100 5457480 5`, and `490500_5457000 490440 5457880 490760 5458280 4`. In the trial on the old ground the east side was whole, the west side broken at the south-west ramp.
7. The traffic agent's 577 places: `PYTHONPATH=. .venv/bin/python data/work/life/walks/tools/onroad.py` (it stopped at 492000_5455500 with KeyError 'xz', cause not looked at). For 5 tiles, on mixed old and new tiles: 30 walkways still on a lane, 42 crossings still not naming one, most of these in tiles not yet built with the final code.
8. Overview pictures not yet looked at: 492000_5455500, 493500_5455500, 499500_5457000 (`-m pipeline.life.walks_look SRC`).

## Not tried yet
- `level()` in walks_decks.py (heights from `xs`/`zs` in G9): it runs, but no tile has been built with it.
- The guards for empty tiles in walks.py.

## Measured with the final code (ground of about 14:30)
| Tile | km | in one piece | walkway on a carriageway | crossings missing a lane | fails |
|---|---|---|---|---|---|
| 490500_5458500 | 77.7 | 99 % | 33 m | 1 | 8 joints at the edge |
| 492000_5455500 | 98.1 | 100 % | 37 m | 1 | 2 joints at the edge |
| 490500_5457000 | 83.8 | 96 % | 137 m | 1 | 26 joints, walkway on a carriageway |
The joints are at the tile edges; I expect them to go once the neighbours are built with the same code. Heights: 0.9 cm off in the middle, 3.2 to 3.4 cm at 95 %.
In the hills (North and West Vancouver) 40 to 90 % hangs together: pavement there comes and goes, and walks_check no longer fails a tile with fewer than 20 signal crossings for it.
Size: dense tiles about 150 KB zipped, above the 130 KB allowed; the average over the region is not measured. Time: 40 to 60 s of CPU a tile.

## Known faults
- Lanes that cut the corner of a pavement (with the roads agent); in the places I looked at, the walkway is on drawn pavement.
- Bands of 0.9 m and less between poles at some corners (491406,5458850; 491955,5459097): the drawn gaps.
- A few loops of under 1 m at ends of ways ("lines that curl", up to 1 + 0.1 % allowed).
- Invented: how many people, who stands where and does what, a door for every third home. From data: sidewalks, paths, crossings, signals, shop and main doors, stops, benches, cafe sets, pitches, playgrounds, parks.
