"""Trans Mountain's Burnaby Terminal on the south slope of Burnaby Mountain: every tank with the roof the 2022 scan shows (aluminium domes, flat cones, decks that float on the oil).
The large tanks of the expansion that had no roof yet in 2022 are drawn finished, like their neighbours of the same size.
usage: python landmarks/burnaby-mountain-terminal/build.py"""
from tanks import *
m = mesh(); T = site((504500, 5456560, 505800, 5457900)); round_ = []
for i, q, f in T:
    e, n, r = ring_of(q)
    if r < 6 or i.startswith(('b18ae3d8', 'e281c8e4')): continue                    # a hut and two ponds
    big = r > 27                                                                 # one of the expansion tanks: 58.9 m across, 19.1 m high
    if big:
        if f is None or f['share'] < .6 or f['r'] < 28.5: g = f['foot'] if f else ground(e, n); f = dict(e=e, n=n, r=29.45, foot=g, rim=g+19, edge=g+19.1, mid=g+20.2, share=1)
        elif f['edge'] < f['rim']-2: f = f | dict(r=29.45, rim=f['foot']+19, edge=f['foot']+19.1, mid=f['foot']+20.2, half=f['foot']+19.6)
    draw(m, f, sides=34 if r > 15 else None, pipe=200 if n > 5457150 else 330); round_.append(f)
    print(i[:8], round(f['e']), round(f['n']), f"r {f['r']:.1f} foot {f['foot']:.1f} high {f['rim']-f['foot']:.1f}")
round_ = discs(round_); ids = outlines_in(*round_)
card('burnaby-mountain-terminal', 'Burnaby Mountain tank farm', 505150, 5457400, 1500, ids, covers=rings(round_))
smooth(m, mats=('paint', 'cast')); m.write('burnaby-mountain-terminal', leaf(505150, 5457400))
