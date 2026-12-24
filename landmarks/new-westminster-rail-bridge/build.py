"""New Westminster Rail Bridge (1904): the single-track swing bridge of dark steel trusses beside the Pattullo. From north to south a triangular truss where two tracks meet, a curved-top truss, the swing span on its round pier over a long
timber fender, five small trusses and a trestle. Line, trusses, tops and piers are read off the 2022 scan, in which the swing span stands open, along the river; here it is closed (OPEN = True turns it).  usage: python landmarks/new-westminster-rail-bridge/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'pattullo-bridge')); from spans import *
OPEN = False
m = Mesh(('steel', .75, .15, None), ('weathered', .92, 0, None), ('wood', .95, 0, None), ('rail', .35, .8, None), ('siding', .85, 0, None), ('glass', .1, .4, None), ('lamp', .5, 0, (2.2, .3, .15)))
IRON, IRON2, TIE, OLD, RAIL, PILE = (96, 86, 78), (80, 72, 66), (104, 88, 72), (146, 142, 133), (120, 100, 84), (92, 80, 68)
w = Way(m, [(507560.4, 5450688.4), (507977.5, 5450460.2), (508072.1, 5450408.7)], lambda s: 10.55, 30.); P = lambda s, v, z: w.at(s, v, z, True); W = 3.15; TOP = 10.75
def track(w, s0, s1, half=1.9, tie=2.6):
    """Open deck: ties with gaps, rails, a plank walk with a hand line on the right."""
    for s in np.arange(s0+.6, s1-.2, tie): w.strip(s, min(s+tie*.55, s1), (-half, 0), (half, 0), TIE, 'wood', 'up', 99)
    w.strip(s0, s1, (-half, -.22), (half, -.22), IRON2, 'steel', 'down')
    for v in (-.9, .9): w.wall(s0, s1, v, .3, -1.25, -.05, IRON2, 'steel')
    for v in (-.72, .72): w.wall(s0, s1, v, .08, 0, .18, RAIL, 'rail')
def truss(f, s0, s1, n, top, low=9.3, r=.24):
    """Two trusses side by side in the frame f(s, v, z) with posts, diagonals, sloping ends and bracing over the track."""
    S = np.linspace(s0, s1, n+1); I = S[1:-1]
    for v in (-W, W):
        m.tube(f(s0, v, low), f(s1, v, low), r, r, IRON, 'steel', 4); C = [f(s, v, top(s)) for s in I]; chain(m, [f(s0, v, low), *C, f(s1, v, low)], r, IRON)
        for i, s in enumerate(I):
            m.tube(f(s, v, low), f(s, v, top(s)), r*.55, r*.55, IRON2, 'steel', 4)
            if i < len(I)-1: a, b = (s, I[i+1]) if s < (s0+s1)/2-1 else (I[i+1], s); m.tube(f(a, v, top(a)), f(b, v, low), r*.5, r*.5, IRON2, 'steel', 4)
    for i, s in enumerate(I):
        m.tube(f(s, -W, top(s)), f(s, W, top(s)), r*.6, r*.6, IRON2, 'steel', 4); m.tube(f(s, -W, low), f(s, W, low), r*.7, r*.7, IRON2, 'steel', 4)
        if i < len(I)-1: b = I[i+1]; m.tube(f(s, -W, top(s)), f(b, W, top(b)), .08, .08, IRON2, 'steel', 3); m.tube(f(s, W, top(s)), f(b, -W, top(b)), .08, .08, IRON2, 'steel', 3)
    for s, q in ((I[0], -1), (I[-1], 1)):
        z = top(s)-1.5; m.tube(f(s+q*.0, -W, z), f(s, W, z), r*.6, r*.6, IRON2, 'steel', 4); K = np.linspace(-W, W, 5); [m.tube(f(s, a, z if i % 2 else top(s)), f(s, b, top(s) if i % 2 else z), .07, .07, IRON2, 'steel', 3) for i, (a, b) in enumerate(zip(K[:-1], K[1:]))]
def pier(s, along=1.9, across=4.6, head=8.2, w=w, v=0.): g = foot(*w.at(s, v)[:2]); boat(m, w, s, along, across, g, head-.8, OLD, 'weathered'); w.shaft(s, v, (along*.95, across), head-.8, head, DIM, 'weathered')
# ---- spans over the river
arch = lambda s: float(np.interp(s, [6, 18, 30, 45, 66, 80, 92, 104], [24.4, 26.4, 27.5, 28.1, 28.1, 27.4, 26, 24.2])); truss(P, -4, 115.5, 9, arch, r=.28); track(w, -14, 116.5)
for a, b in zip((230.5, 279.5, 329, 378, 427), (279, 328.5, 377.5, 426.5, 475)): truss(P, a, b, 7, lambda s: 17.8, r=.2)
track(w, 230, 583)
for s in (-6, 116.5, 230): pier(s, 2.3, 5.2)
for s in (279.3, 328.8, 377.8, 426.8, 475.3): pier(s)
for s in np.arange(487, 582, 12.):
    g = foot(*w.at(s)[:2]); w.beam(s, (-2.6, 2.6), 8.9, 9.35, .5, PILE, 'wood'); [m.tube(P(s, v*1.35, g), P(s, v, 8.95), .2, .2, PILE, 'wood', 5) for v in (-2.2, -.75, .75, 2.2)]; m.tube(P(s, -2.7, g+1.5), P(s, 2.4, 8.6), .1, .1, PILE, 'wood', 3)
# ---- the swing span on its round pier, and the fender along the river that it lies over when it is open
PIV, HALF = 173.3, 56.; c = np.array([*w.at(PIV)[:2], 0.]); F = np.array((.1669, -.986)); F = (F[0]*w.along(PIV)+F[1]*w.right(PIV)); X, Y = (F, np.array((F[1], -F[0], 0))) if OPEN else (w.along(PIV), w.right(PIV)); Q = lambda s, v, z: c+X*s+Y*v+(0, 0, z)
truss(Q, -HALF, HALF, 10, lambda s: 24.4-max(0, abs(s)-34)*.06, r=.3)
class Turn(Way): pass
t = Way(m, [Q(-HALF, 0, 0)[:2], Q(HALF, 0, 0)[:2]], lambda s: 10.55, 30.); track(t, 0, 2*HALF)
R = [(np.cos(a), np.sin(a)) for a in np.linspace(0, 2*np.pi, 17)[:-1]]; solid(m, [c+(5.4*x, 5.4*y, -6) for x, y in R], [c+(5.0*x, 5.0*y, 7.) for x, y in R], OLD, 'weathered'); solid(m, [c+(4.2*x, 4.2*y, 7.) for x, y in R], [c+(4.2*x, 4.2*y, 9.1) for x, y in R], IRON2, 'steel')
def box(f, a, b, z, col, mat): solid(m, [f(x, y, z[0]) for x, y in ((a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1]))], [f(x, y, z[1]) for x, y in ((a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1]))], col, mat, True)
box(Q, (-3.2, 3.2), (-2.6, 2.6), (24.7, 27.4), (150, 146, 134), 'siding'); box(Q, (-3.6, 3.6), (-3, 3), (27.4, 27.65), IRON2, 'steel'); [box(Q, (-3.25, 3.25), (y-.02, y+.02), (25.7, 26.8), (52, 62, 70), 'glass') for y in (-2.62, 2.62)]
L = [c+F*a+np.array((F[1], -F[0], 0))*b for a in (-59, 58) for b in (-4.7, 4.7)]
for a in np.arange(-59, 58.1, 3.):
    for b in (-4.7, 4.7): q = c+F*a+np.array((F[1], -F[0], 0))*b; m.tube(q+(0, 0, -5), q+(0, 0, 5.2), .2, .2, PILE, 'wood', 5, True)
S_ = np.array((F[1], -F[0], 0)); fb = lambda a, b, z: c+F*a+S_*b+(0, 0, z)
for y in (-4.5, 4.5): [box(fb, (-59.5, 58.5), (y-.14, y+.14), (z, z+.4), PILE, 'wood') for z in (1.0, 2.6, 4.2)]
box(fb, (-59, 58), (-4.3, 4.3), (4.35, 4.55), TIE, 'wood')
for a in (-58, 57): m.tube(fb(a, 0, 4.5), fb(a, 0, 7.4), .1, .1, IRON2, 'steel', 5); m.tube(fb(a, 0, 7.4), fb(a, 0, 7.8), .16, .16, (255, 80, 60), 'lamp', 6, True)
# ---- the triangle at the north end: its two tracks, a truss on every side, the bridge tender's cabin over the point where they meet
n1 = Way(m, [(507548.6, 5450694.9), (507534.7, 5450704.3), (507528.1, 5450710.2), (507520.6, 5450717.6), (507510.8, 5450728.6), (507505.4, 5450735.9), (507498.3, 5450748.7), (507492.2, 5450762.6), (507488.1, 5450774.4), (507485.6, 5450785.9), (507484.8, 5450797.4), (507484.5, 5450811.7), (507485.8, 5450826.2)], lambda s: 10.55-.0*s, 12.)
n2 = Way(m, [(507548.6, 5450693.4), (507533.8, 5450699.9), (507521.6, 5450703.9), (507511.9, 5450705.7), (507500.6, 5450707.5), (507485, 5450708.4), (507472.7, 5450707.4), (507453.3, 5450704.5), (507434.9, 5450698.4), (507423.2, 5450693.3), (507409.1, 5450685.3), (507394.6, 5450674.2)], lambda s: 10.55, 12.)
E1, E2 = [ground(*q.at(q.L)[:2]) for q in (n1, n2)]; n1.z = lambda s: float(np.interp(s, [0, 75, n1.L], [10.55, 10.55, E1+.25])); n2.z = lambda s: float(np.interp(s, [0, 72, n2.L], [10.55, 10.55, E2+.25])); track(n1, 0, n1.L); track(n2, 0, n2.L)
def side(a, b, n, z=24.6, low=9.3, ends=(0, 0)):
    a, b = np.array((*a, 0.)), np.array((*b, 0.)); K = np.linspace(0, 1, n+1); q = lambda t, h: a+(b-a)*t+(0, 0, h); m.tube(q(0, low), q(1, low), .25, .25, IRON, 'steel', 4); T = K[ends[0]:len(K)-ends[1]]; chain(m, [q(0, low)]*ends[0]+[q(t, z) for t in T]+[q(1, low)]*ends[1], .28, IRON)
    for t in T: m.tube(q(t, low), q(t, z), .15, .15, IRON2, 'steel', 4)
    for i in range(len(T)-1): u, v = (T[i], T[i+1]) if i % 2 else (T[i+1], T[i]); m.tube(q(u, z), q(v, low), .13, .13, IRON2, 'steel', 4)
    return [q(t, z) for t in T]
N1 = side((507556.5, 5450693.6), (507505.5, 5450740.), 8, ends=(1, 1)); N2 = side((507552.5, 5450687.), (507483.6, 5450704.2), 8, ends=(1, 1)); side((507485.5, 5450712.), (507497., 5450736.5), 3, z=17.2)
for a, b in zip(N1, N2): m.tube(a, b, .2, .2, IRON2, 'steel', 4)
for a, b, c_, e in zip(N1[:-1], N2[1:], N2[:-1], N1[1:]): m.tube(a, b, .09, .09, IRON2, 'steel', 3); m.tube(c_, e, .09, .09, IRON2, 'steel', 3)
o = np.array((507537., 5450701.6, 0)); K = lambda x, y, z: o+np.array((.8, -.6, 0))*x+np.array((-.6, -.8, 0))*y+(0, 0, z)
box(K, (-4, 4), (-3.6, 3.6), (24.8, 28.3), (164, 160, 148), 'siding'); box(K, (-4.5, 4.5), (-4.1, 4.1), (28.3, 28.6), (84, 84, 82), 'steel'); [box(K, (-3.7, 3.7), (y-.02, y+.02), (26.1, 27.6), (52, 62, 70), 'glass') for y in (-3.62, 3.62)]; [box(K, (x-.02, x+.02), (-3.3, 3.3), (26.1, 27.6), (52, 62, 70), 'glass') for x in (-4.02, 4.02)]
for e, n in ((507502, 5450737), (507486, 5450708)): g = foot(e, n); solid(m, [(e+x*2.6, n+y*2.6, g) for x, y in R[::2]], [(e+x*2.3, n+y*2.3, 8.4) for x, y in R[::2]], OLD, 'weathered')
for q, s0 in ((n1, 78), (n2, 76)):
    for s in np.arange(s0, q.L-8, 11.):
        g, z = foot(*q.at(s)[:2]), q.z(s)-1.6; q.beam(s, (-2.3, 2.3), z, z+.4, .45, PILE, 'wood'); [m.tube(q.at(s, v*1.3, g, True), q.at(s, v, z, True), .19, .19, PILE, 'wood', 5) for v in (-1.9, -.65, .65, 1.9)]
print({x[0]: len(T) for x, T in zip(m.mat, m.T)}, 'land ends', round(E1, 1), round(E2, 1))
ids = mapped((507537, 5450701.6), (507715.1, 5450609.1), least=5); print('replaces', list(ids))
card('new-westminster-rail-bridge', 'New Westminster Rail Bridge', *w.at(230)[:2], 640, list(ids), decks=spans(w, 0, 583)+spans(n1, 0, n1.L, 25)+spans(n2, 0, n2.L, 25), covers=[[[round(float(x), 1) for x in p] for p in shapely.LineString([w.at(s)[:2] for s in (-10, 480)]).buffer(7, cap_style='flat').exterior.coords], [[507560, 5450697], [507505, 5450747], [507480, 5450712], [507480, 5450700], [507556, 5450682]], [[round(float(x), 1) for x in (c+F*a+S_*b)[:2]] for a, b in ((-64, -9), (62, -9), (62, 9), (-64, 9))]]); smooth(m); m.write('new-westminster-rail-bridge', '507500_5450500')
