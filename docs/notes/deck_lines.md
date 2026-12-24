# Deck lines: where it stands (24 Dec, stopped about 15:40 on the user's word)

pipeline/life/deck_lines.py does NOT exist yet: only read, explored and designed, no line of it written. No other file changed, no process of mine left. Nothing measured.

## Scratch, in data/work/life/deck_lines
explore.py SRC... (decks and bridge strips of a tile; output for the two test tiles in explore.txt), plan.py E,N,SIZE OUT.png [PAINT.pkl] (plan picture: decks, street paint, lanes, my paint), netdump.py SRC... (lanes of turns.network() near decks -> net_SRC.pkl; net_489000_5457000.pkl is there, 490500_5457000 was stopped before it was written).
gn0.png, gs0.png, cs0.png: both ends of Granville Bridge and the south end of Cambie Bridge, decks and street paint only, no lanes, no lines of mine.

## Design (untested)
- Return (points n x 3, kind, width), one entry per painted stripe: each dash and each of the two yellow lines by itself. Height = drawn surface, without lift.
- From strips(i), not network(): that needs furniture and cars, which are built after bridges. drive() loads the parked cars also on bridges, so take S.f, S.b, S.lo, S.hi directly.
- Lines = boundaries between neighbouring lanes. Joints: pair the lanes by position, move each side's lines half way (all the way where a street's paint is fixed) over 12 m, 20 m where the number of lanes changes.
- Ramp mouths: cut edges inside the body of another strip on the same level; inner lines only of the road that goes straight on. Two one-way halves side by side (Cambie): one double yellow midway between their inner lanes.
- As on streets: dash 3 m on, 6 off, .12 wide; yellow at -.14 and +.14, .11 wide; bicycle lane green 1.6 m with a white line .86 m from its middle; motorway left edge yellow; Lions Gate one dashed yellow on each side of the middle lane. No bus lanes.
- Heights: triangles from p, n, xs, zs of the decks, the highest of those near the strip's guide (heights.Cast does that).
- The caller needs G9/SRC.pkl written before it calls lines(src); bridges/pack.py writes it at the end of run().

## Seen on the way, in lanes.py (not changed)
Anderson Street bridge (chain 5693): bicycle lanes on both sides leave the cars 2.1 m for both directions together (lanes at -.5 and +.5).

## Next
Write deck_lines.py, run netdump.py, compare with network() lanes (centres under 1 m from a line; yellow between lanes of one direction), pictures of the three places.
