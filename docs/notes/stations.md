# Stations and rail steps: where it stands (24 December, stopped on the user's word)
Nothing is installed; nothing outside `data/work/life/stations/` was changed. Run the scripts from that folder with `../../../../.venv/bin/python -W ignore`.

## In data/work/life/stations/
- `build.py`: copy of `landmarks/skytrain-stations/build.py` with the seven new stations and `expo(low=)`. It builds in memory, but is NOT ready to install: the seven are still the rides agent's drafts and do not follow the scan closely enough.
- `chk.py SLUG` -> `pic/chk_SLUG.png` (scan and model from above, along, four cuts); `tab.py` heights of the scan as a table (REACH=125 for more length); `outl.py` mapped outlines in the station's frame; `make.py` keeps all output in this folder (its writing of a model was never tried).
- `b1.py`: today's `decks.py` on tiles -> `dk_SRC.pkl`, 'now' and 'new' (with the stations' own decks). All ten tiles asked for are done (`b1.log`); the results were NOT read yet.

## What the drafts get wrong (measured, not mended)
- Stadium: third track (v -13.5) and its side platform with roof (v -21 to -15) are missing; hoops stand every 10 m from t -53 to 17, v -21 to 2.4; the outline that it replaces goes on to t 91 (houses at 23 to 27 m), the draft ends at 48.
- Main Street: roof goes from t -50 to 87, v -12.5 to 2.2, at 15.7 to 16.4 m; the draft's is shorter and narrower.
- Commercial, Expo: covered ways at t -69 to -38 are missing (outlines 1bc4e42b, 9db4d5cb); hoops every 10 m from t -36. Millennium: roofs folded in a V, hall 36.6 to 38.1 m, lower roof 30.8 to 32.2 m.
- 29th Avenue: hoops at t -9.5, 0.5, 10.5, 20.5; hall t -41.5 to -18 at 94.7 m with two wings at 93.3; east house and bridge at t 43 to 61 missing (outline 7eaebae0).
- VCC-Clark: right roof is an arch along the track (19.1, 21.0, 18.7 m); the hall on the left is oblique and slopes. Marine Drive: a second, see-through roof over the tracks, 1 m above the others, t -55 to 12.
- Cards: "decks" takes out everything 20 m to either side. At Commercial Millennium that would remove the freight track and part of the Expo viaduct, at VCC-Clark the freight track. Way out: short lines ACROSS the track, only as wide as the station. Stations already built lose freight track the same way (Sapperton 493 m, Rupert 173 m, Renfrew 142 m).

## The rail steps
- 494273,5457000 is inside VCC-Clark: the scan has the track bed at about 13.6 m. 13.56 is right, 7.28 is the ground below. The rides agent's `d4b.log` shows today's `decks.py` lifting that track (6.9 to 13.8 at 494234,5457010); not confirmed by me.
- 492080,5458500 is inside Stadium: the bed is at about 10.3 m by the scan. 13.63 is the roof of a standing train; 10.94 is also about 0.6 too high (cause not found).
- The G9 files compared are from 03:43 to 04:19, older than `decks.py` (13:33). Both places lie where the new stations draw the track themselves.
- 507000,5455379 and the level-0 subway at 504636 to 505003: not looked at.

## Next
1. Read `dk_*.pkl` at the border points (all ten tiles are done). 2. Rewrite the seven after the numbers above, look at `chk_*.png` again. 3. Not begun: Canada Line platforms (rail + 0.81, edge 1.4 m), Horseshoe Bay without the big ship. 4. After the lead's word: install, build the stations, `bridges.pack` on their tiles, build the stations once more (their ends take the decks' heights), `seams.py`.
