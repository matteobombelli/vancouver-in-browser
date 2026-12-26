# Deck lines: part of every build since 24 Dec, 22:49

`pipeline/life/deck_lines.py` makes the lines, `pipeline/bridges/pack.py` draws them. There is no build without them any more.

## Use
```
python -m pipeline.life.deck_lines --toy OUT.png              made-up bridges, checks by numbers, picture
python -m pipeline.life.deck_lines SRC [OUT.png E,N,SIZE]     what a tile would get, same checks, writes only the picture
python -m pipeline.bridges.pack SRC                           everything at once, by hand
```
`follow.py` does it in two steps, because the lines need the decks of the tiles around: `bridges.build` (`--decks`: fits the decks, writes `G9/SRC.pkl`, keeps the mesh in `data/work/bridges`, publishes nothing) after `retaining.level`; `bridges.pack` (`--lines`: draws on the kept mesh, publishes, deletes it) after `bridges.build` of the tiles around and `life.painted` of those around them.

## How
- `lines(src)` -> (points n x 3, kind, width), one entry a painted stripe, height of the drawn deck without lift, cut at the tile's edge.
- From `lanes.strips(i)`, not `network()`, which needs furniture and cars. Lines lie midway between neighbouring lanes, none where they are closer than 2.4 m.
- Joints: lanes meet half way over 12 m, 20 m where their number changes, at least 8 m per metre of shift. Who gives way is decided in `lanes.give`: a street keeps its paint, a two-way road keeps its lanes where it divides. Cars take the same way (`turns.stay`), except to and from ramps.
- Ramps: the road that goes straight on keeps its lines; edge lines and bicycle lanes stop at the mouth.
- Two one-way halves: one double yellow midway if the inner lanes are at most 9 m apart, on asphalt, not on motorways; not where a road of the same direction lies between. `lanes.rival` goes by the distance at every station, so in the wedge where a road divides each half keeps to its side.
- Dash 3 m on, about 6 off (the rest of each road is spread over the gaps), .12 wide; yellow at -.14 and +.14, .11 wide; bicycle lane green 1.6 m with a white line .86 m from its middle; motorway left edge yellow; Lions Gate one dashed yellow on each side of the middle lane. No bus lanes. White edges stay `pack.py`'s.
- Bicycles share the lane where separate lanes would leave the cars too little (Anderson Street bridge).
- Lanes under 1.9 m: no lines, the deck keeps its two yellow ones, a warning names the place. Two-way under 5.5 m: no middle line.
- Ironworkers, Pattullo and stal̕əw̓asəm draw their own decks and lines.

## Looked at
From above: both ends of Granville, Cambie and Burrard, the west end of the viaducts, Arthur Laing with its ramps. In the viewer: Cambie north by day, Granville south by day and at 21:00.
All made-up bridges pass. "Under 1 m" (a way of cars closer than that to a line) is found at 103 of the points looked at on 489000_5457000 and at 44 on 490500_5457000, mostly at ramps, where cars cross the dashes on purpose.

## Decks that were missing or dived (`decks.py`, 25 Dec)
- A ramp that leaves one of two decks side by side counted as passing under the other and was laid on the ground: Highway 91A (503774,5449406, up to 20 m too low, 98 % steep, now 5 %), Knight Street (494383,5450723, up to 6 m; 494365,5450306, .3 m).
- The search for raised roads that the map does not call bridges looked only at the longest piece of each road. Now it also looks at every piece that comes to the open end of a deck (`open_end`), down to 8 m long, and takes that deck's height for the end (`comes_up`): the last 24 m before the deck at 498927,5456099 and the 116 m ramp under the guideway at Lougheed Highway (502141,5456511). The last 20 m of that ramp are a straight line, the scan sees only the guideway there.
- Pieces wholly outside a tile are left to the neighbour: past its edge a tile knows the ground badly and finds decks that are none.
- Compared with the decks before on all tiles, on the same scene: 4 of 266 change (493500_5449500, 498000_5455500, 501000_5455500, 502500_5448000). Built since; not looked at in the viewer.
- `road_height`: a road bridge under or over another deck took the height of the wrong one where the scan sees both. Now the height is followed along the road through the scan's layers, weak layers far below the strongest count too, and past the scan's edge it goes on level. Commissioner and Stewart Street (494755,5459079): the median distance to the strongest returns was 10.6 m, now 0; steepest 11 % instead of 51. Only for roads the map calls a bridge, not for footways and rail. All 230 tiles with such decks compared: inside their own tile only 493500_5458500, 495000_5458500 (the viaduct) and 490500_5457000 change (Granville's three north ramps meet the bridge higher up; 678 m of cycleway there is now the bridge's sidewalk). Not seen in the viewer.
- `lanes.beyond` (25 Dec) lays the lanes of 13 bridge pieces anew, and the stripes with them, because they come from the same strips: 489000_5449500, 489000_5457000, 489000_5460000, 490500_5457000, 492000_5446500, 492000_5463000, 493500_5449500, 502500_5446500.

## Still wrong or not seen
- A deck has two widths at a tile's edge, because each side fits its own: 490214,5463000; 494363,5449500; 495000,5459126; 494565,5466000; 503701,5449500. The place to even it out is `seams.py`.
- Airport, 484500,5448643: a raised drive that the map does not call a bridge is found by the western tile only and ends at the edge.
- 9 m without the double yellow at Granville's south end (489938,5457306).
- Seen on 25 Dec, 04:30: Lions Gate, Oak Street, Knight Street, Highway 1 at Taylor Way; the car lanes run between the stripes. NOT seen: the rest of Highway 1.
- Arthur Laing's two main decks rise 3 to 4 m near 490186,5449980: that is `decks.py`, not the lines.
