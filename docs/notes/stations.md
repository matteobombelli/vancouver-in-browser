# Stations and rail steps: where it stands (25 December, 10:30)
All stations are written on the finished region and installed, with their ways out; the viewer's table of rides was made with them. Waterfront has platforms for the Expo Line and the West Coast Express, seven are new SkyTrain stations, the Canada Line's platforms are corrected, Horseshoe Bay is without the big ship, `decks.py` lays the tracks.

## To run again, in this order (all of it has run)
1. `bridges.build` and `bridges.pack` for the region with the present `decks.py`.
2. `.venv/bin/python landmarks/skytrain-stations/build.py` (28 stations, about 15 s each): `meet()` takes the heights of the track's ends from `data/work/G9`.
3. `.venv/bin/python -m pipeline.bridges.seams`, and `pipeline.bridges.pack` for the tiles that it prints.
4. Tiles whose houses, trees, streets or ground were made before the cards existed: 490500_5458500, 492000_5457000, 492000_5458500, 493500_5455500, 493500_5457000, 495000_5455500. With older tiles, generic houses stand inside Stadium and VCC-Clark. Then `node viewer/tools/far.mjs`.

## Waterfront (`landmarks/waterfront-platforms/build.py`, 7,276 triangles)
- Invented, because the scan sees only roofs there: the Expo Line's platform, its stairs, all columns, the fronts of the concourse, the doors, and the underside and sides of the walkway to the SeaBus. The card says so too.
- From the scan: all roofs and their heights, the West Coast Express platform and its V-shaped roof, where its two stairs run, the tracks, edges and slope of the walkway.
- Expo: an island platform between the two tracks, 82 m long (t -56 to 26 in the frame of the script), top 6.12 m, edge 1.5 m from each track. It ends where the eastbound track bends towards the other one. About 40 m of it lie under Granville Square, behind dark mouths in the wall.
- West Coast Express: 152 m, top 0.60 m over the rail (the scan has it at about 0.3), edge 1.6 m from the track. The track ends 35 m west of the frame's origin.
- Two stairs with escalators from each platform go up to one concourse at 13.2 m; from there a dark door leads into the old station and one to the walkway.
- The walkway runs on seven pairs of columns, at least 2.5 m from the middle of any track, underside 10.2 m or higher. It ends at the house with the stairs to the terminal (47d7a615, tile 492000_5458500), which is still a generic building. NOBODY CAN WALK THERE: the walkways of `walks.py` lie only on the street below.
- Three generic blocks went for it in 490500_5458500 (753 -> 750 drawn): the concourse cf362dbc, a flat roof west of it, and the scan's house 596219283, which was the walkway drawn down to the ground across the track.

## The stations
- `landmarks/skytrain-stations/build.py`: Stadium 18,044 triangles, Main Street 7,016, Commercial 18,638, Commercial Millennium 5,372, 29th Avenue 10,486, VCC-Clark 7,308, Marine Drive 6,474. Built after the scan and the mapped outlines, and compared with the scan by eye, from above and in cuts; no table of the differences was kept.
- Invented: benches, lamps, glass and its posts, colours, and the beams that hold Marine Drive's four small panes.
- A train's box runs through all of them without touching anything. The ends fit the final decks, worked out in memory, to about 0.15 m.
- Heights: bed = concrete between the rails, rail = bed + 0.19, platform = rail + 0.81.
- Cards: `across=` lays the "decks" lines across the track, only as wide as the station. Freight track lost: Sapperton 493 -> 120 m (what is left lies under its own overpass), Rupert 173 -> 0, Renfrew 142 -> 0.

## Ways out (25 December)
- Every platform that is drawn has now a way out that people can walk: a stair through a hole in the platform, or a doorway. Changed for it: 19 of the 28 SkyTrain stations, the seven Canada Line stations of `canada-line-stations/build.py` and YVR's (`yvr-terminal/station.py`). `landmarks/writeall.py` runs all three builders.
- Parts in `landmarks/skytrain.py`: `platform(holes=)` with the end where the stair comes up left open ('a' or 'b'); `down()` draws stair, escalator and the glass round them and gives back what `hall(wells=)` needs to cut its roof; `door()` is a dark doorway and writes its place into the card under `exits`, where `pipeline/life/rides_folk.py` finds it; `sides(ends=)` leaves an end of the platform without a screen. The Canada Line's builder has the same: `plat(wells=, gaps=)`, `door()`.
- Three things shut the old stairs: they came up at the closed end of their hole, a lid or roof lay across them, or a roof post stood in their mouth. Keep 1.2 m free in front of a stair's head, and no post in it.
- From the scan or the map: the halls, the stairs that were there already and the places of most holes. Invented: that a hole's open end is where it is, the stairs of the Canada Line's stations, of Main Street, Commercial (Expo) and VCC-Clark inside their halls, and all doorways (New Westminster into the shopping centre, Edmonds into the ticket house, Templeton and Sea Island Centre into their halls).
- Since 25 December, 10:00, every way goes on to a walkway of the street or ends at a dark door, measured with `rides_folk.folk` on the installed models. `skytrain.py` has for it `wall()`, a glass wall with openings, and `hall(floor=, doors=)`: a floor slab and openings to the street. Nothing about openings stands in the cards. They have to lie within 40 m of the platform, or the search does not see them (Metrotown's lie beside the foot of the stairs for that reason).
- Changed for it: Joyce (both halls), Production Way (both stairs moved off column heads: 1.7 m of headroom was too little), Braid, 22nd Street and Nanaimo (stairs 1.9 m wide, a level floor, steps outside where the ground is lower), Burquitlam (1.9 m), Metrotown (columns at 65 and -65 moved, whose heads had shut the stairs; the halls have floors), Stadium (both ends open, a floor in the east passage), Bridgeport (a small house with a dark door on the mezzanine). All openings, floors and that house are invented.
- The same day, a second round for the stations where the rides agent still found closed ends. Openings to the street beside the foot of the stairs, with a level floor inside and steps outside where the ground is lower: Commercial (Expo), Main Street (east), Patterson, Royal Oak, Holdom, Sperling, Lake City Way, Lougheed (west hall), Rupert, Renfrew, Gilmore (from its upper lobby to the outside stairs) and 29th Avenue (both wings). Dark doors (`exits`) where the way ends at a wall: Commercial (Millennium, the end of the glass bridge to the Expo Line), Brentwood (both ends of the ticket hall), Edmonds (the north end of the bridge), Sapperton (a lift tower at the end of the footbridge, which goes on to the hospital in reality but is not drawn there) and YVR (the foot of the stair). All of these openings, floors, steps, doors and the tower are invented.
- Faults found on the way: Brentwood's and Gilmore's stairs ran through glass walls, Commercial's Millennium stair ended .3 m before the floor, Sapperton's hall shut off its own footbridge, Lansdowne's stairs began above the ground (`pair()` in the Canada Line script now takes the ground at their foot).
- In `skytrain.py`: a door in `hall()` is (side, middle[, floor[, width]]), with a floor but no width it gets steps outside (`stoop()`); `wing()` and `slope()` take `doors` too.
- Not good yet: Main Street's west stair and Lougheed's east hall lead nowhere; people take the other stair.
- Stadium had none until 25 December, 6:26: a hole 3 m long lay before the west stair, and only a strip of 0.5 m led to the east one. Now the platform is whole, the west stair begins at t = -34 and comes up under the glass vault onto a landing, with more than 2 m free under the square. Since 8:02 both stairs are 1.9 m wide (1.5 and 1.6 before), so that two abreast keep clear of the rails; how wide they really are was not measured. `far.mjs` has not run since: the coarse copy of the station still has the narrower ones, which cannot be told apart from afar.
- Seen in the viewer as installed, with trains and people: Stadium, Metrotown, Main Street, Commercial (both), Bridgeport. Before that with the new files put in the page's way: Rupert, Patterson, VCC-Clark, New Westminster, Edmonds, Templeton, Joyce, Brentwood, Sea Island Centre. The others were only walked through by the program.

## Canada Line
- Platforms, old -> new: Aberdeen 9.75 -> 10.06, Lansdowne 9.6 -> 9.88, Capstan 10.2 -> 11.04, Brighouse 9.4 -> 9.32, Bridgeport 13.6 -> 15.13, Templeton 3.3 -> 3.08, YVR 15.5 -> 15.81; Sea Island Centre stays at 3.3.
- The edge is 1.5 m from the track's centre, not 1.4: the drawn cars are 2.85 m wide and would cut a 1.4 m edge by 2.5 cm.
- Templeton draws its own rails for 44 m that the map has as a tunnel. Sea Island Centre's hall stood on the tracks and is narrower now.

## Tracks (`pipeline/bridges/decks.py`)
- SkyTrain tracks took the raised walk beside them for the track, up to about 0.57 m too high; now the bed below is used. A road deck that leaps up by more than 2.5 m and comes back within 60 m goes straight on (ramp over the Arthur Laing Bridge). What passes under a longer bridge is no longer pulled down where the scan shows it above.
- Both rail steps (494273,5457000 and 492080,5458500) lie inside the stations' own decks: bed 13.07 and 13.72 m at VCC-Clark, 9.91 and 10.55 m at Stadium. No rail step of 0.1 m or more at the tile borders worked out.
- East of Stadium both Expo tracks dip under the two viaducts and were up to 1.1 m too high there. `BEDS` in `decks.py` holds their heights, read off the scan: now within about 0.1 m of it. No other deck of 492000_5457000 moves.
- Tried in memory on the stations' tiles and on 489000_5449500, 490500_5457000, 493500_5449500 and 498000_5458500 only.

## The ground at Stadium (`pipeline/common/levels.json`, five places)
- The scan has ground only at the edges of the station, so slopes had grown over 24 to 32 m of each track and a pit under the entrance house. Now the open ground under the platforms lies at 4 to 5 m, the tracks' own bed at 9.75 m from the viaduct to the tunnel, and house and street on whole ground at 18.7 to 19.2 m.
- The tunnel begins 59 m west of the station's middle, as mapped, at an upright wall with dark mouths (the mouths are part of the station's model, their shape is invented). The stairs beside the house are open to the sky, as scanned.
- The ground of 492000_5458500 is built. 490500_5458500 needs `streets.level` and `retaining.level` too: the pit and the stairs reach over the border.
- Under the street beside the platforms the scan has open space at 4 m; it is drawn solid there, so that the street stays whole.

## Still wrong
- Horseshoe Bay: the Nanaimo ferry still does not sail; why, and what to change, stands in `rides.md`.
- The coarse copies (`mid/`, `far.glb`) of all stations changed on 25 December after 9:30 are old until `node viewer/tools/far.mjs` runs.
- The level-0 subway at 504636 to 505003 was not looked at.
- On finished tiles, with trains, only the five named above were looked at.

## Pictures
The viewer keeps the camera inside the built area, so for places outside it leave the layer `fly` out (`?only=landmarks,bridges,terrain,streets,sky,water,trees`). When viewer code changes, the page loads itself again and stands at its first view: check the camera's place after every picture.
