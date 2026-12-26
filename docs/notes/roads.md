# Roads: the lanes traffic drives on (state of 25 Dec, 13:30)

All 266 tiles are made, numbered and published (12:45; 490500_5455500 and 489000_5464500 again at 13:28). 32 of them, sea and mountains, have no lane. The bridge lines have a note of their own, `deck_lines.md`.

`roads_check --region` (12:57): the 137 bus lines run on lanes for 99.76 % of their way, 99.25 % of the stops are served; at 2 of 4180 stops nothing drivable is drawn within 25 m. Weakest lines: 408, 404, 229, 406, 414, N19, N24, 245, R2.

Region, published tiles, before today's rules -> now:
| | before | now |
|---|---|---|
| opposite lanes over 5 m side by side, under 1.5 m / 1.5 to 1.8 / 1.8 to 2 (`opp.py`, counts lanes) | 43 / 4 / 34 | 0 / 4 / 12 |
| lanes the same way under 2.45 m over more than 8 m (`same.py`, pairs) | 757 | 77 |
| walkway under 1.3 m from a way through a junction, ways into drives aside (`spots2.py`) | 3822 places, 12653 m | 3267 places, 11280 m |
| waiting car on a crossing, street lanes (walkways' job) | 3809 | 323 |

Of the 3267 places a sample of 400 (1383 m) was looked into: over a quarter of the metres is no fault, one lies above the other; a quarter has no carriageway drawn; over a quarter is a lane that still lies less than .6 m from the edge or off the road (486510,5453115; 494880,5462550; 493695,5462235).

## Use
```
python -m pipeline.life.roads --lanes SRC      first half: the tile's lanes, nearly all the work (follow.py: life.lanes)
python -m pipeline.life.roads --number SRC     second half: numbers and stages them, needs the first half of the tiles around (life.roads)
python -m pipeline.life.roads --publish        once, when every tile is numbered: the stage goes to the viewer (life.publish)
python -m pipeline.life.roads_check SRC ...    proof of a tile, with --all every find; --region for the whole
python -m pipeline.life.roads_look             pictures: lanes black, left orange, right blue, bicycles green
```
- First halves only when `cars.pack` is done on the tiles around and `bridges.pack` two tiles around (follow.py sees to it): a bicycle path on a bridge reads the decks along its whole length, and two tiles must come to the same line. The longest is 2527 m, two tiles are 3000 m.
- A tile whose first half was made anew needs its neighbours numbered again, or their numbers point at the wrong lanes.
- Time and memory, dense tiles, caches warm, one at a time: first half 23 to 83 s, .9 to 1.25 GB; second half .3 to 2.4 s, .24 GB. Without caches a tile takes 147 to 235 s.
- Side by side works (locks and caches held, same result as alone), but every process may still grow to 1.25 GB: look at the memory while they run, not only before each start.

## Rules added on 24 and 25 Dec
- `lanes.drive`: a lane is blocked by parked cars only, not because it is painted narrow.
- `turns.moves`: at a slow fork left and right go by where the roads lie 20 m on; no way back into the loop one has just left; no hairpin round the tip of an island.
- `turns.taper`: run-up where the mapped line has a corner, and behind a crosswalk with one lane less (not beside bicycle lanes).
- `turns.control`: a light belongs to a junction where ways cross, not to a fork near by.
- `turns.follow`: eases over onto the line of a swallowed road; the plain curve where that road would make a hook.
- `turns.connect`: a short lane nobody drives into is reached from where the lane beside it is.
- `turns.past`: lanes, drives and paths bend round lamps, benches and fences (.85 m cars, .5 m bicycles); lanes of streets stay as painted.
- `bikes.on_deck`: a path mapped along the gap between two decks moves onto a drawn one (Granville Bridge), 3 m at most.
- `bikes.wall`: a path that starts or ends at a wall or tunnel mouth stops in front of it (ground jumps over 1.2 m within one of its first 4 m, over 2 m in all, not on a road). Of the region's 3045 paths that are no bridges (425 km) this cuts three: 491379,5459659; 493963,5458880; 506637,5454933. Without a jump the steepest path climbs 30 to 40 % over 10 m, so steep paths are not touched. 58 tiles had no final ground yet and were not counted.
- `heights.agree`: a road that ends on the very edge of an abutment has the ground at the wall's foot as its last height, and pulled the bridge down to it (East Hastings 494010,5458700: up to 6.3 m under its deck). Now it takes the bridge's height there. On the 36 tiles with drawn bridges 11 bridges were more than 1 m off, now 2 (see Left); 9 mended: East Hastings, Slocan Street, two on Clark Drive, Highway 1 twice, Keith Road, Bewicke Avenue, a service road. No bridge got worse.
- `heights.path`: a road up to a bridge that the map does not call a bridge takes the deck drawn there and crosses a gap in it of 25 m at most (Willingdon Avenue 499698,5456160: it ran on the ground under its deck and then climbed 4 m through the air).
- `heights.profile`: past the region's edge there is no ground; the height there was 0, so a road leaving the region dived to sea level (Redonda Drive 243 m). Now it keeps its last height. Roads leave the region at 292 places, at 203 of them the ground is over 2 m up, at 57 over 50 m.
- `heights.tunnels`: at a tunnel's mouth a road's last points have the ground on top of the portal, and the lanes climbed up there (Highway 1 at Cassiar 497716,5458279: 8 m within 42). Now the road keeps the height it comes with, and the tunnel runs in one line from mouth to mouth, also across a tile's edge. The region has 26 tunnel ways; 45 mouths were measured, 6 were wrong and are mended: Cassiar (3), Carrie Cates Court (2), West Waterfront Road. No other strip on the 16 tiles with tunnels moved.
- `heights.path`: a crack of 6 m at most in a deck or a lid is crossed at its height, if both sides are equally high (Horseshoe Bay 480386,5467644: a ramp fell 6 m through a lid).
- `turns.aloft`: service ways that the map ties to a motorway's bridge in the middle of its span are left out. Four at Columbia Street put the Ironworkers bridge into one junction with the street 34 m below, and Highway 1 dived from 37 m to 3 (498079,5460764). Of 625 short roads beside a bridge 8 join levels no car could climb between: these four, two lids on the Sea-to-Sky Highway and Anderson Street under Granville Bridge (all three right as they are), and the service road under Left.
- `roads.there`: two tiles can count the pieces of a street differently when its far junction lies more than 250 m outside one of them. Of 14625 references across tile edges 10 led to no lane, at five places (Caithcart Road, West 57th Avenue, River Road, Kitchener Street both ways); by the viewer's code a car vanishes there. Now the lane of the same street that starts at that point is taken: 0 lost, 0 wrong.
- `bikes.py`: pieces of a path outside the region are left out (Alex Fraser Bridge); they had stopped the numbering of two tiles.
- `ways.make`: pieces under 5 cm were dropped without joining their two ends, so a road that starts 1 cm beside its node hung loose, and service roads were then left out as dead ends. Now the two ends become one node. The region had 141 such breaks: 102 pieces come back (11.6 km, mostly back lanes), none is lost, 38 streets no longer end loose (Riverbend Drive 502768,5448735; Pemberton Avenue 492187,5464664; Chilco Street 489899,5460041). Phibbs Exchange: bus lines from 77.2 to 93.5 % of their way, stops from 73.4 to 88.6 %. Tested dry on 12 tiles: only tiles with a break change. All streets got new numbers with it.
- roads_check.py: joints between car lanes may bend 20 degrees (was 15): the tightest curve a car drives turns 17 between two points. Bicycles may step .17 m at a joint, as they already may along a lane. Both make the check milder.
- `lanes.beyond`: two streets drawn side by side share the ground between them, so no lane lies on the other one's (Stewardson Way 504081,5449722; Main Street 498304,5461382). A motorway on the ground keeps its lanes and the ramp keeps off. A bridge has its real width, so it changes only where lanes really lie on each other for 100 m, a ramp for 40 m: 13 pieces in 8 tiles, among them Highway 91A (502995,5446899), Cambie Street Bridge's south ramp and Granville Bridge's south end (one southbound lane less, 490028,5457465).
- `lanes.crowded`: lanes lie at least 2.6 m apart (2.4 on short pieces). Where the road between its kerbs is too narrow for the number of lanes OpenStreetMap gives, it gets fewer; the paint still shows them.
- `turns.off_kerb`, `turns.inward`: a way through a junction keeps its middle line 1.2 m inside the drawn carriageway, by a wider curve or by moving bit by bit; a long bus gets more on the inner side. It never gets a kink at its ends or a radius under 3.5 m for that, so some corners stay short. Where no carriageway is drawn (a bus loop) it keeps off the raised pavement.
- `turns.behind`: nobody waits on a crossing, painted or only walked on: the lane ends up to 8 m further out (rule of the walkways' job, `walks_cross.py`; it reads the finished walks tiles, without them the old place counts). Not for mid-block signals.
- On six tiles, published before against now (faults of `roads_check`, 60 m from the edge): off the road 51 -> 11, kerb 50 -> 30, height 118 -> 116, kinks at joints 19 -> 25 (one of 47 degrees at 501512,5452122), curves under 3.4 m 77 -> 89.
- `turns.connect`: who may turn back the other way (over 120 degrees) is decided by the radius before `off_kerb` widens the curve. Else all cars could turn round at 490790,5456431, past a red light. In the simulation at 490000,5457200 (17 h, 10 min) red lights run went from 36 to 13.
- The walks tiles are not in `roads.sources()` on purpose: `life.over` rewrites them after the lanes, so every kept half would be stale after each publish.

## Checked: six tiles, 01:10 to 02:06
| tile | lanes | fails |
|---|---|---|
| 492000_5455500 | 5866 | none |
| 490500_5457000 | 3455 | offroad 16, height 24, next 9, step 1 |
| 490500_5458500 | 3503 | offroad 18, height 18 |
| 493500_5458500 | 2152 | offroad 12, height 20 (was 43; step 24 is gone), sharp 9, dead 15, noway 20, bus 12: most of these three by the eastern edge, where the next tile is not built; a dead end at 494601,5459050 is not explained |
| 492000_5457000 | 3372 | height 31, next 10, stops 94.6 % |
| 493500_5455500 | 5378 | height 51, step 1; dead, noway and bus only because the tiles east of it are not built |

Looked at: Hemlock (490098,5457131), Kingsway and Main, Broadway and Commercial, the forks at Howe Street, the ramp at Cambie and West 2nd, a traffic circle at 494642,5456518.

## Left
- Known, left as they are on 25 Dec: 487 lanes with a light are shorter than 6 m, stubs between two junctions, shorter than the car that waits on them. All 13 red lights run in the simulation are at one of them (489430,5456786), and 133 of the 323 cars left on a crossing stand on such stubs. Ideas, not tried: stop at the end of the lane before, or join the two junctions.
- 380 pairs of neighbouring lanes lie over 4.8 m apart, some because `crowded()` takes out the middle one of three (West Broadway 490200,5456757). A car changing lanes there is over 2.4 m from both for a moment; the simulation counts that as off its lane (34 in 10 min).
- Lanes the same way on top of each other: Highway 1 at Taylor Way (493341,5464357, 39 m), McConachie Way (486916,5448858, 43 m), 508256,5450010 (29 m), 495345,5459226 (23 m).
- A stop lies almost 20 m too far back at 493033,5456857 and 493021,5456864: `taper()` makes a small move large.
- Two cars wait for each other in an 18 m dead-end street (490083,5457272); one car once stood 13 s on the wrong side at 490796,5458245, not explained.
- Ground, not lanes: the pit at Neon Street (490666,5458098) and the torn Cambie ramp (491663,5457015), both with the lead; service drives over stepped ground (492609,5457019; 492937,5457085).
- Bicycle paths cross holes in drawn decks (Cambie 491663,5457722; 494649,5456899) and meet .6 to 1.1 m apart in height under Cambie's south end (491667,5457205).
- Off the road: Citadel Parade (491991,5458524), half of whose bridge is not drawn; Howe Street under Robson Square (491063,5458721), where no road is drawn; Cambie's slip to Expo Boulevard (491654,5458082), four lanes on a road drawn for three.
- Sharp joints: a small loop (491085,5457093); West 2nd (491553,5457050), where the outer lane has 4 m to move over beside a bicycle lane.
- The turning loop at 491630,5457546 is swallowed whole: its street simply ends.
- Kingsway at Main: a left turn passes a second stop line inside the junction.
- Walls in the middle of a path stay as they are; 34 places jump more than .8 m within a metre.
- Count over all 217 tiles with road decks, 05:12, against the drawn files and the G9 decks together (places, roads / bicycle paths): more than 1 m off everything drawn and steeper than 20 % over 10 m 43 / 29, four of the 43 the Ironworkers bridge, mended since; off but not steep, mostly holes in a deck that are crossed level, 57 / 97; steep on steep ground 227 / 23; steep and .5 to 1 m off 29 / 9.
- The largest of them come from the drawn decks or the ground, not from the lanes: the ramp to Highway 91A and two that began 8 m above their road, mended in decks.py and built since (`deck_lines.md`); the Riverview Bridge's deck (landmark) ends in the air at the region's edge (508468,5450366); Pasco Road (481373,5470758) crosses a cliff in the ground; parking ramps whose deck is not drawn to the end (489878,5463758; 489881,5463905; 490167,5463889); ferry berths at Horseshoe Bay (480252,5469245).
- Ironworkers bridge: at its north end the outer southbound lane runs beside the model's deck for 22 m (498061,5461182), 13 m up in the air. The model is too narrow there.
- Bicycle paths up in the air beside a bridge: 508337,5450312 (17 m off over 24 m), 498060,5461169 (16 m, 58 m), 494374,5450300 (11 m, 40 m), 488476,5446838 (9 m, 57 m). Causes not looked into.
- A service road at 487012,5448930 is joined 9 m below the end of a deck, so the lanes on it drop steeply.
- Bridges still off: the port ramp by Clark Drive (494365,5459007) meets the street 3 m above it, the lanes slope down over 16 m; a service road at Lougheed Highway (500353,5457004) follows the ground, no deck is drawn there.
- The 9 bridges are checked by number only, no picture; the third path of `bikes.wall` (505500_5454000) is not built.
- Bus stops inside a wide junction: Main and East 2nd reaches 45 m north, to a car park's entrance, so stop 179 lies on a way through it. Buses halt on lanes only, here before the light, 65 to 88 m early (lines 3, 8, 19, N8). That is the 94.6 % of 492000_5457000.
- NOT explained: most small height finds on back lanes.
- Highway 1 seen at Taylor Way (490210,5465005) and at 487810,5465702: the lines run on over both decks. But at Taylor Way there are three lanes each way on the road and two on the deck; our road data has no number of lanes, so which is right is not known.
- Lions Gate, Oak Street, Knight Street and Highway 1 at Taylor Way seen at 04:30, in the viewer without traffic and as a drawing of the lanes over the stripes: every lane runs between its stripes. Off the deck at most: Lions Gate .03 m, Oak .03, Taylor Way .01, Knight .04.
- Ground, not lanes: a hump of 4 m across the Stanley Park Causeway where a road passes over it (489641,5462063); the lanes cut 2.3 m into it.
- Citrus Wynd (481825,5471601): the road rises about 2 m to its tunnel's portal, just under the rule's limit.
- Phibbs Exchange (496500_5460000): the exit to the north (497920,5461441 to 497896,5461463) is not in our map, so the check still fails this tile on its bus lines.
- Seen in the viewer with traffic, 25 Dec: the Ironworkers bridge (cars on the deck, none in the air at the north end), Highway 1 at Cassiar (cars on the road; the tunnel mouth itself is hidden), the roundabout at 494310,5446902. The ramp to Highway 91A had no car on it, its deck still dived to the ground. NOT seen: the two other mended ramps (`deck_lines.md`), one behind trees, one under the guideway.
- The paint still shows the lanes that `crowded()` and `beyond()` leave out: it is made in `streets/pack.py`. Before the first of these rules cars that met on opposite lanes 1.7 m apart locked for good (Central Boulevard at Metrotown, 499413,5452781: 24 vehicles over 3 min in 10 min).
