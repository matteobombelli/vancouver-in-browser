"""Pattullo Bridge (1937): the orange steel through-arch between deck trusses on concrete river piers. Closed to traffic since the new bridge beside it opened (14 February 2026 in OpenStreetMap), still standing there;
its Surrey approach is gone, so the deck stops in the air where OpenStreetMap's outline does. Line, deck, both chords of the arch, lower chords and piers are read off the 2022 scan.  usage: python landmarks/pattullo-bridge/build.py"""
from spans import *
m = Mesh(('steel', .7, .15, None), ('weathered', .92, 0, None), ('asphalt', .95, 0, None), ('metal', .5, .4, None), ('lamp', .5, 0, (1.5, 1.2, .8)))
RUST, RUST2, GREY, WALK = (184, 102, 58), (158, 86, 52), (146, 144, 138), (168, 165, 157)
O, d = np.array((507371.66, 5450719.66)), np.array((.87855748, -.47763664)); O = O-1.4*np.array((d[1], -d[0])); END = 745.
Z = [(-10, 35.5), (10, 35.94), (30, 36.68), (50, 37.6), (170, 43.0), (290, 48.4), (310, 49.25), (330, 49.95), (349, 50.22), (370, 50.0), (390, 49.36), (410, 48.48), (430, 47.55), (530, 43.04), (630, 38.52), (750, 33.05)]
w = Way(m, [O, O+d*END], Z); H = 6.95; P = lambda s, v, z: w.at(s, v, z, True)
# ---- deck: four lanes, the walk on the downstream side outside the trusses, a pipe ledge on the other
G0, T0, A0, A1, T1, G1 = 97., 173., 281., 417.5, 522.5, 599.
w.surface(2, END, -6.1, 6.1, [(-.12, .1, YELLOW, None), (.12, .1, YELLOW, None), (-3.1, .1, WHITE, (3, 6)), (3.1, .1, WHITE, (3, 6))])
for a, b, e in ((2, G0, 8.4), (G0, G1, 9.4), (G1, END, 8.4)):
    w.strip(a, b, (6.1, 0), (6.1, .22), CONC, 'weathered', 'left'); w.strip(a, b, (6.1, .22), (e, .22), WALK, 'weathered', 'up'); w.strip(a, b, (e, -.35), (e, .22), CONC, 'weathered', 'right'); w.strip(a, b, (6.4, -.35), (e, -.35), SHADE, 'weathered', 'down'); w.rails(a, b, e-.12, 1.15, GREY, bars=2, post=3., z=.22)
w.wall(2, END, -6.35, .5, -.35, .75, CONC, 'weathered'); w.rails(2, END, -6.35, .4, GREY, bars=0, post=6., z=.75)
w.strip(2, END, (-6.6, -.35), (6.4, -.35), SHADE, 'weathered', 'down'); w.m.tube(P(G0, -7.6, 38.8), P(281, -7.6, 47), .3, .3, GREY, 'metal', 6); [w.m.tube(P(a, -7.7, w.z(a)-.9), P(b, -7.7, w.z(b)-.9), .3, .3, GREY, 'metal', 6) for a, b in zip((281, 349), (349, 417.5))]
for s, q in ((2, -1), (END, 1)): w.end(s, -6.6, 8.4, w.z(s)-1.5-w.z(s), .2, CONC, 'weathered', q); w.beam(s-q*3, (-6.0, 6.0), w.z(s), w.z(s)+.85, .6, CONC, 'weathered')         # closed: a concrete barrier across each end
# ---- girders of the approach spans
for a, b in ((2, G0), (G1, END)):
    for v in (-4.6, 0, 4.6): w.wall(a, b, v, .35, -2.5, -.35, RUST2, 'steel')
    for s in w.steps(a, b, 12)[1:-1]: w.beam(s, (-4.6, 4.6), w.z(s)-1.9, w.z(s)-1.2, .25, RUST2, 'steel')
# ---- trusses under the deck and the arch over it: lower and upper chord heights
low = lambda s: float(np.interp(s, [G0, 116, 135, 154, T0, 191, 209, 227, 245, 263, A0, 299, 349, 400, A1, 435, 452.5, 470, 487.5, 505, T1, 541.6, 560.7, 579.9, G1], [27.6, 28.4, 28.9, 29.2, 29.4, 30.6, 31.6, 32.4, 33.1, 32.7, 30.6, 0, 0, 0, 30.6, 32.6, 33.1, 32.6, 31.6, 30.6, 29.6, 30, 29.6, 29, 27.6]))
und = lambda s: w.z(s)-1.1
top = lambda s: float(np.interp(abs(s-349), [0, 11, 22, 33, 44, 55, 68.3, 78, 88, 98, 108, 118, 128], [79.7, 79.1, 77.4, 74.8, 71.2, 66.6, 60.2, 56.2, 52.9, 50.2, 48.1, 46.3, 44.6]))     # over the deck until 107 m from the middle, then its lower continuation is the truss's own chord
rib = lambda s: float(np.interp(abs(s-349), [0, 8.5, 17, 25.6, 34.1, 42.6, 51.2, 59.7, 68.3], [74.9, 74.2, 72.1, 68.9, 64.8, 59.7, 53.4, 43.5, 31.0]))
for v in (-H, H):
    for a, b, n in ((G0, T0, 4), (T0, A0, 6), (A1, T1, 6), (T1, G1, 4)):
        N = np.linspace(a, b, n+1); M = (N[:-1]+N[1:])/2; high = lambda s: max(und(s), top(s)-.5) if abs(s-349) < 118 else und(s)
        chain(m, [P(s, v, low(s)) for s in N], .38, RUST); Q = [N[0], *M, N[-1]]; chain(m, [P(s, v, und(s)) for s in Q], .34, RUST)
        for i, s in enumerate(M): m.tube(P(N[i], v, low(N[i])), P(s, v, und(s)), .24, .24, RUST2, 'steel', 4); m.tube(P(N[i+1], v, low(N[i+1])), P(s, v, und(s)), .24, .24, RUST2, 'steel', 4)
        for s in N[1:-1]: m.tube(P(s, v, low(s)), P(s, v, und(s)), .17, .17, RUST2, 'steel', 4)
    S = np.linspace(A0, A1, 17); tail = [349+q*x for q in (-1, 1) for x in (68.3, 78, 88, 98, 108, 118)]
    chain(m, [P(s, v, top(s)) for s in S], .42, RUST); chain(m, [P(s, v, rib(s)) for s in S], .42, RUST)
    for q in (0, 6): chain(m, [P(s, v, top(s)) for s in tail[q:q+6]], .36, RUST); [m.tube(P(s, v, w.z(s)), P(s, v, top(s)), .16, .16, RUST2, 'steel', 4) for s in tail[q+1:q+4]]
    for i, s in enumerate(S):                                              # posts between the chords, zigzag, and hangers down to the deck
        if top(s)-rib(s) > 1: m.tube(P(s, v, rib(s)), P(s, v, top(s)), .2, .2, RUST2, 'steel', 4)
        if i < 16: a, b = (S[i], S[i+1]) if i < 8 else (S[i+1], S[i]); m.tube(P(a, v, top(a)), P(b, v, rib(b)), .18, .18, RUST2, 'steel', 4)
        if rib(s) > w.z(s)+1: m.tube(P(s, v, w.z(s)-1), P(s, v, rib(s)), .13, .13, RUST2, 'steel', 4)
    chain(m, [P(s, v, und(s)) for s in S], .4, RUST)
# ---- bracing across: floor beams, crosses between the arch ribs, the two portals
for s in [*np.linspace(G0, T0, 9), *np.linspace(T0, A0, 13)[1:], *S[1:-1], *np.linspace(A1, T1, 13), *np.linspace(T1, G1, 9)[1:]]: w.beam(s, (-H, H), und(s)-.1, w.z(s)-.35, .35, RUST2, 'steel')
for f, lo in ((top, 58), (rib, 57)):
    K = [s for s in S if f(s) > lo]
    for a, b in zip(K[:-1], K[1:]): m.tube(P(a, -H, f(a)), P(b, H, f(b)), .13, .13, RUST2, 'steel', 3); m.tube(P(a, H, f(a)), P(b, -H, f(b)), .13, .13, RUST2, 'steel', 3)
    for s in K: m.tube(P(s, -H, f(s)), P(s, H, f(s)), .2, .2, RUST2, 'steel', 4)
for s in (A0, A1):
    for z in (54.6, 60.): w.beam(s, (-H, H), z-.35, z+.35, .5, RUST, 'steel')
    for i in range(6): x = lambda k: -H+2*H*k/6; m.tube(P(s, x(i), 54.6 if i % 2 else 60), P(s, x(i+1), 60 if i % 2 else 54.6), .13, .13, RUST2, 'steel', 4)
for a, b in ((G0, T0), (T0, A0), (A1, T1), (T1, G1)):
    N = np.linspace(a, b, 5 if b-a < 90 else 7)
    for i, j in zip(N[:-1], N[1:]): m.tube(P(i, -H, low(i)), P(j, H, low(j)), .13, .13, RUST2, 'steel', 3); m.tube(P(i, H, low(i)), P(j, -H, low(j)), .13, .13, RUST2, 'steel', 3)
    for s in N: m.tube(P(s, -H, low(s)), P(s, H, low(s)), .18, .18, RUST2, 'steel', 4)
# ---- piers: a pointed foot in the river, two shafts with a wall between them, a cap
def pier(s, head, river=True):
    if river: boat(m, w, s, 4.6, 9.2, -6, 4.8, DIM, 'weathered'); boat(m, w, s, 3.9, 8.6, 4.8, 6.1, CONC, 'weathered'); g = 6.
    else: g = min(foot(*P(s, v, 0)[:2]) for v in (-H, H))
    a = 2.3 if river else 1.1
    for v in (-H, H): w.shaft(s, v, (a, 2.3 if river else 1.), g, head-1.6, CONC, 'weathered', (a*.82, 1.9 if river else .9))
    if river: w.shaft(s, 0, (a*.55, H), g, head-9, CONC, 'weathered')
    w.shaft(s, 0, (a, H+2.4 if river else H+1.2), head-1.6, head, CONC, 'weathered', bottom=True)
for s, head in ((G0, 26.9), (T0, 28.6), (A0, 29.2), (A1, 29.2), (T1, 28.6), (G1, 26.8)): pier(s, head)
for s in (33., 64., 636., 673., 709., 741.): pier(s, w.z(s)-2.5, False)
w.beam(2.6, (-7.5, 8.6), foot(*P(6, 0, 0)[:2]), w.z(2)-1.4, 1.6, CONC, 'weathered')
# ---- lamps along the upstream kerb
L = [s for s in np.arange(18, END, 36.) if not A0-5 < s < A1+5]
for s in L: v = -6.4; m.tube(P(s, v, w.z(s)+.7), P(s, v, w.z(s)+9), .09, .06, GREY, 'metal', 5); m.tube(P(s, v, w.z(s)+9), P(s, v+2.2, w.z(s)+9.5), .05, .05, GREY, 'metal', 4); w.beam(s, (v+1.8, v+2.6), w.z(s)+9.4, w.z(s)+9.55, .3, GREY, 'metal')
print({x[0]: len(T) for x, T in zip(m.mat, m.T)})
card('pattullo-bridge', 'Pattullo Bridge', *P(END/2, 0, 0)[:2], 780, decks=spans(w, 0, END), covers=[[[round(float(x), 1) for x in P(s, v, 0)[:2]] for s, v in ((0, -10), (END, -10), (END, 10), (0, 10))]]); smooth(m); m.write('pattullo-bridge', '507500_5450500')
