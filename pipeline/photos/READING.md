# Reading the shopfront sheets

Each sheet `data/work/photos/sheets/NNN.jpg` (its list: `NNN.json`) shows pieces of street wall, each with a number `#no`, the years of its photos (left to right in the title = top to bottom below), and in red the shops our 2026 list expects on that wall, as `metres:name`. Under each photo is a metre scale. The photos are laid flat on the wall: things in front of it (cars, trees, poles, people) are smeared; ignore them. The two pink lines are the ends of this wall in our model.

Write `data/work/photos/notes/NNN.json`: a list with one object per piece, in the sheet's order.

    {"no": 780, "ok": true, "shift": 0.5,
     "fronts": [{"from": 0, "to": 4.2, "door": 2.5, "kind": "shop", "sign": "Ninety Nine Vancouver Tattoo", "is": "Ninety Nine Tattoo", "form": "awning", "board": "#2b2b2d", "ink": "#dddddd"},
                {"from": 4.2, "to": 9.1, "door": null, "kind": "shop", "sign": "Zaccary's", "is": "Zaccary’s Pizza", "form": "awning", "board": "#1c1c1e", "ink": "#c8202a"}],
     "wall": "#b9b2a6", "matter": "stucco"}

- `ok`: false when the photo shows nothing useful (blocked, blurred, dark, plainly another place or a gap between buildings). Then leave out the rest.
- `shift`: the photos can be a metre or two off sideways. If you can see where this building really begins or ends and it is not at the pink line, say by how many metres the picture is shifted (building's real left end at 1.5 on the scale -> 1.5; at -1 -> -1). Else 0. Read all metres off the scale as printed; the program takes the shift off.
- `really`: only if the picture plainly shows the wall of another piece on the sheet (its signs are in that piece's red list, and not in this one's): that piece's number. Then `shift` and the names in `is` go by that piece. Photos can be 10 m off now and then.
- `fronts`: every separate ground-floor unit you can make out, left to right, also ones whose sign you cannot read. `from`/`to` in metres on the scale (the unit's edges: piers, party walls, change of awning or sign). Only parts you really see. Do not invent a division you cannot see; one wide shop is one front.
- `door`: metres where the middle of its entrance is; null if you cannot see it.
- `kind`: `shop` (any business), `lobby` (the entrance to flats or offices above), `garage` (a vehicle entrance), `blank` (a wall without windows or doors).
- `sign`: what the sign says, as you read it, "" if you cannot. Never a person's name from anything but a shop sign.
- `is`: the name from the red list (copied exactly) if this front is that shop. Shops change: the list is from 2026, the photos can be older. If another business is on the photo, but the list has exactly one shop left that must be in this front, write that one and add `"was": true`; when unsure, null.
- `form`: `fascia` (flat board), `letters` (letters straight on the wall), `awning`; null if there is none. `board` the main colour of the board or awning (for `letters`: the wall behind), `ink` of the letters, as #rrggbb, as they would look in plain daylight (correct for shade, night and blue or yellow casts). null when unsure or when `was`.
- `wall`: the building's own main wall colour on the street side (above the shops where you can see it, else the piers), in plain daylight; `matter`: brick, stucco, concrete, stone, wood, metal, glass or tile. null when you cannot tell.

Several photos under one number show the same wall: combine them, trusting the newer one for signs and colours.

Look at every sheet yourself, at full size; do not guess from the lists, and do not write a program that fills in the notes.

`squeezed`: true on a piece whose picture is far too narrow (a wrong camera pose): the order of the fronts and their colours count, widths and doors do not.
`strange`: true when a sign there names a shop that is not on the list: then no front of the piece is named by its order.
`see` (read from the photo of that piece), `moved`, `halved`, `stretched`: the metres are already on the wall and are not corrected again.
