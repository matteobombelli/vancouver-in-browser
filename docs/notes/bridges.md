# Bridges and what lies under them (26 December 2026)

The laser scan flies over the city: a bridge hides the street below it, and of the bridge itself it shows the top, not the edges of the lanes, not the railings, and lamps only as thin sticks. So everything here is put together from three sources, in this order: what the scan does show, what the maps of the towns and OpenStreetMap say, and only then what such a road usually has.

## Under a deck: `pipeline/common/beneath.py`
- `overhead(src)`: where there is a deck over the ground, and how high. The map says where to look, the scan how wide and how high.
- `floor(src)`: the ground there. Streets and paths go straight on from one side to the other, level across; the rest is stretched over the hole like a skin. Ground that reaches up to the deck is its abutment and ends upright.
- `shade(src)`: where neither rain nor light comes in. No lawn, no trees, no grass there: paving, bare earth or gravel instead.
- Who asks it: ground height, ground paint, grass, trees, parked cars, rooftops, buildings. A building of the map that lies partly under a deck keeps its whole outline and never reaches through the deck.
- Measure with `python -m pipeline.streets.beneath [SRC ...]`.

## The deck: `pipeline/bridges/`
- `edges.py`: how far a deck reaches to each side and where its sidewalks and kerbs lie. The scan first (kerbs and edges show to a few centimetres), then the map's paths, else what the sidewalks at both ends of the bridge say. A motorway or a ramp gets a sidewalk only where the map has a path.
- `posts.py`: street lights the scan sees standing on a deck. `furniture/decks.py` makes whole rows of them, at the row's own spacing; a bridge without any gets what such a road usually has. A pole too tall for the deck above it becomes lower or turns into a lamp on the deck's underside.
- The ends (`land()` in `edges.py`): a deck runs on to firm ground, becomes as wide as the street over its last metres, leans the way the street leans, and its sidewalk goes on into the street's or narrows to nothing.
- What a deck may join (`fit()` in `decks.py`): a road never goes over into a track, and no end climbs to a deck that the scan sees far above or below it a few metres further in. Two ramps at Bridgeport ran up into the Canada Line that way. A guideway overhead is no height for the road under it either.
- Two bridges of one class that cross on two levels go straight on (`straight_on()`); before, the crossing hung them together at one height. What crosses a bridge that a landmark draws itself stays (`owned()`): the Expo Line had a hole of 40 m at the new Pattullo Bridge.
- A street bridge under 40 m that the scan puts far above the street at both its ends lies as high as that street (Montizambert Wynd, where the scan saw the railway above it).
- A public street of more than 140 m that the map calls raised but not a bridge lies on the ground (`grounded()` in `overture/extract.py`): Uplands Way, Chippendale Road, Panorama Drive, Montroyal Boulevard.
- Decks that lie on the ground all along because the scan "saw" one are dropped (Taylor Way), and so are the rails of tracks that are gone (Arbutus Greenway): the ballast under those too (`ground/paint.py`).
- Order: `bridges.build` (`--decks`), then furniture, lamplight, cars and lanes, which hang on the decks. `follow.py` knows.

## Measure
- `python -m pipeline.bridges.dressed SRC ... --places`: sidewalks, railings, lights on and under decks.
- `python -m pipeline.bridges.ends SRC ... --places`: steps between deck and street, ground through the deck, kerbs in lanes. It leaves out the worst tenth of the width.

Region on 26 December 2026, 47.9 km of raised road deck: sidewalks 34.4 of 35.3 km wanted, 1.4 km of edge without a railing, 3,029 lights (47 between the kerbs, 20 with no deck under their foot, 20 through the deck above), 80 m of 5.5 km of street below without light. 798 ends: 172 with a step over 5 cm, 8 over 30 cm, 3 over 1 m; ground through the deck 366 m2; 161 m of kerb in front of a lane. Under the decks, 98.4 ha: 2.4 % with plants where neither rain nor light comes; of 58 houses under decks 3 gone, 7 cut, 8 too high.

## Invented
Where neither the scan nor a map says anything: the height of the ground in the middle of a wide viaduct, the spacing of lamps on bridges without any, the last metres of a deck's end (taper and lean), the lamps on undersides.
