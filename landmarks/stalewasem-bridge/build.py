"""stal̕əw̓asəm (Riverview) Bridge, opened in 2026: a cable-stayed deck on one H-shaped concrete tower in the river, with a path on either side, a ramp to Columbia Street and one to Highway 17.
Lines of lanes, ramps and paths are OpenStreetMap's; the 2022 scan has only the feet of the tower and of the north pier. ESTIMATED: height of the tower, all heights of the deck, cables, girders and the other piers.  usage: python landmarks/stalewasem-bridge/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'pattullo-bridge')); from spans import *
from scipy.interpolate import PchipInterpolator
A, D = np.array((507440.1, 5450799.1)), np.array((757.8, -394.9)); D = D/np.hypot(*D); N = np.array((D[1], -D[0])); X = lambda a, b: A+D*a+N*b                 # plan: a metres south-east of the north end, b to the right
TOWER, NORTH, TOP, HALF = 449.5, 117.5, 165., 18.3                                                  # where the scan has their feet; height over the sea and half the distance between the legs
STEEL, CABLE, LEG, FENCE = (122, 128, 132), (226, 226, 222), (196, 193, 185), (128, 133, 136)
m = Mesh(('asphalt', .95, 0, None), ('cast', .9, 0, None), ('sidewalk', .92, 0, None), ('steel', .5, .3, None), ('metal', .45, .5, None), ('lamp', .5, 0, (1.5, 1.35, 1.05)))
def way(ab, za, end=None):
    """A line through (a, b) with heights at some of its points: [(index or a metre mark, z)]."""
    P = [X(*q) for q in ab]; w = Way(m, P, lambda s: 0.); s = [w.S0[i] for i, _ in za]; f = PchipInterpolator(s, [z for _, z in za]); w.z = lambda t: float(f(np.clip(t, s[0], s[-1]))); w.S = lambda a, b=None: float(w.line.project(shapely.Point(X(a, np.interp(a, *zip(*ab)) if b is None else b)))); return w
AX = [(-75.5, -3.4), (-17, -4.6), (60, -5.4), (117.5, -5.6), (330, -5.6), (449.5, -5.6), (590, -5.6), (720, -5.6), (854, -6.), (897, -8.4), (934, -12.9), (960, -18.2), (986, -25.8), (1010, -34.4), (1031, -43.6), (1085, -71), (1136, -97.5)]
w = way(AX, [(0, 36.), (2, 42.), (3, 44.6), (4, 50.6), (5, 49.6), (6, 43.6), (8, 30.4), (13, 21.6), (16, 13.4)]); T, NP, X0, X1 = w.S(TOWER), w.S(NORTH), w.S(60), w.S(935)
L = lambda s: float(np.interp(s, [X0, w.S(131)], [8.7, 0])); R = lambda s: float(np.interp(s, [0, w.S(78), w.S(850), X1], [4.4, 0, 0, 8.4])); B = 10.6           # how far the ramps push the paths out
def trough(w, s0, s1, lo, hi, left, right, half=4.2, depth=2.5, lines=(), girders=True):
    """A deck between the barriers lo(s) and hi(s) with a path outside them on the sides that have one."""
    f = lambda g, dv=0., z=0.: (lambda s: (g(s)+dv, z)); n = (lo(s0)+hi(s0))/2; a, b = -half, half
    w.surface(s0, s1, a, b, lines); w.strip(s0, s1, f(lo), (a, 0), ROAD, 'asphalt', 'up'); w.strip(s0, s1, (b, 0), f(hi), ROAD, 'asphalt', 'up'); E = []
    for g, q, on in ((lo, -1, left), (hi, 1, right)):
        o, i = ('left', 'right') if q < 0 else ('right', 'left'); w.strip(s0, s1, f(g), f(g, q*.12, .85), CONC, 'cast', i); w.strip(s0, s1, f(g, q*.12, .85), f(g, q*.36, .85), CONC, 'cast', 'up'); e = q*(4.6 if on else .42); w.strip(s0, s1, f(g, q*.36, -.35 if not on else .1), f(g, q*.36, .85), CONC, 'cast', o)
        if on:
            w.strip(s0, s1, f(g, q*.36, .1), f(g, q*4.4, .1), (160, 158, 152), 'sidewalk', 'up'); w.strip(s0, s1, f(g, q*4.4, .1), f(g, q*4.4, .32), CONC, 'cast', i); w.strip(s0, s1, f(g, q*4.4, .32), f(g, q*4.6, .32), CONC, 'cast', 'up'); w.strip(s0, s1, f(g, q*4.6, -.35), f(g, q*4.6, .32), CONC, 'cast', o)
            S = w.steps(s0, s1); [m.tube(w.at(x, g(x)+q*4.5, z), w.at(y, g(y)+q*4.5, z), .03, .03, FENCE, 'metal', 3) for x, y in zip(S[:-1], S[1:]) for z in (.8, 1.45)]; [m.tube(w.at(x, g(x)+q*4.5, .3), w.at(x, g(x)+q*4.5, 1.45), .035, .035, FENCE, 'metal', 3) for x in w.steps(s0, s1, 6)]
        E.append(f(g, e, -.35))
    w.strip(s0, s1, E[0], E[1], SHADE, 'cast', 'down')
    if girders:
        for x, y in zip(*(lambda S: (S[:-1], S[1:]))(w.steps(s0, s1, 20))):
            c = lambda s, t: E[0](s)[0]*(1-t)+E[1](s)[0]*t; k = 5 if E[1](x)[0]-E[0](x)[0] > 16 else 2 if E[1](x)[0]-E[0](x)[0] < 7 else 3
            for t in np.linspace(.1, .9, k):
                for q in (-1, 1): m.quad(w.at(x, c(x, t)+q*.2, -depth), w.at(y, c(y, t)+q*.2, -depth), w.at(y, c(y, t)+q*.2, -.2), w.at(x, c(x, t)+q*.2, -.2), STEEL, 'steel', w.right(x)*q)
                m.quad(w.at(x, c(x, t)-.4, -depth), w.at(y, c(y, t)-.4, -depth), w.at(y, c(y, t)+.4, -depth), w.at(x, c(x, t)+.4, -depth), STEEL, 'steel', DOWN)
    return E
LINES = [(-8.3, .12, WHITE, None), (-4.8, .12, WHITE, (3, 9)), (-1.2, .12, YELLOW, None), (1.2, .12, YELLOW, None), (4.8, .12, WHITE, (3, 9)), (8.3, .12, WHITE, None)]
# ---- the main line in pieces: with both paths, and without the one that has gone off on a ramp
C0, C1 = NP-6, w.S(762); lo, hi = lambda s: -B-L(s), lambda s: B+R(s); flat = (lambda s: -B, lambda s: B); end = w.L
trough(w, 0, X0, flat[0], hi, False, True, lines=LINES, half=8.6); trough(w, X0, C0, lo, hi, True, True, lines=LINES, half=8.6); trough(w, C0, C1, lo, hi, True, True, lines=LINES, half=8.6, girders=False); trough(w, C1, X1, lo, hi, True, True, lines=LINES, half=8.6); trough(w, X1, end, lo, flat[1], True, False, lines=LINES, half=8.6)
w.wall(0, end, 0, .5, 0, .85, CONC, 'cast')
for v in (-15.4, 15.4): w.wall(C0, C1, v, .5, -2.3, -.2, STEEL, 'steel', 20); w.strip(C0, C1, (v-.45, -2.3), (v+.45, -2.3), STEEL, 'steel', 'down', 20)          # edge girders that the cables hold
for s in w.steps(C0, C1, 9.5): m.quad(w.at(s, -15.4, -1.9), w.at(s, 15.4, -1.9), w.at(s, 15.4, -.35), w.at(s, -15.4, -.35), STEEL, 'steel', w.along(s)); m.quad(w.at(s+.3, -15.4, -1.9), w.at(s+.3, 15.4, -1.9), w.at(s+.3, 15.4, -.35), w.at(s+.3, -15.4, -.35), STEEL, 'steel', -w.along(s)); m.quad(w.at(s, -15.4, -1.9), w.at(s+.3, -15.4, -1.9), w.at(s+.3, 15.4, -1.9), w.at(s, 15.4, -1.9), STEEL, 'steel', DOWN)
# ---- tower: two upright legs, a beam under the deck and one high up, on a cap in the river
g = w.z(T)
def leg(q, z0, z1, a0, b0, a1, b1):
    R8 = [(-1, -.72), (-.8, -1), (.8, -1), (1, -.72), (1, .72), (.8, 1), (-.8, 1), (-1, .72)]; solid(m, [w.at(T+x*a0, q*HALF+y*b0, z0, True) for x, y in R8], [w.at(T+x*a1, q*HALF+y*b1, z1, True) for x, y in R8], LEG, 'cast')
for q in (-1, 1): leg(q, 5.5, g-7, 4.6, 2.75, 4.2, 2.6); leg(q, g-7, 112, 4.2, 2.6, 3.6, 2.35); leg(q, 112, TOP, 3.6, 2.35, 3.2, 2.2)
for z0, z1, x in ((g-7.5, g-3., 3.4), (112, 118.5, 2.7)): P = [w.at(T+a*x, b*(HALF-2.2), z, True) for z in (z0, z1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; solid(m, P[:4], P[4:], LEG, 'cast', bottom=True)
boat(m, w, T, 11, 26, -6, 5.5, DIM, 'cast')
for q in (-1, 1):
    for i in range(20):
        z = 158.5-(19-i)*2.05
        for side, step in ((-1, (T-NP-22)/19), (1, (C1-T-26)/19)): x = T+side*(20+i*step); v = q*15.75; m.tube(w.at(T+side*3.3, q*(HALF-.4), z, True), w.at(x, v, .4), .11, .11, CABLE, 'steel', 5); m.tube(w.at(x, v, -.4), w.at(x-side*2.2*(x-T)*side/(z-w.z(x)), v+q*.05, 2.0), .17, .17, FENCE, 'steel', 5)
# ---- ramps and the paths that leave the deck
G = lambda a, b: ground(*X(a, b))
n1 = way([(60, -21.0), (32, -24.1), (4, -27.2), (-3.6, -29.5), (-9.6, -32.3), (-16.2, -37.2), (-21.5, -42.2), (-28.2, -49.4)], [(0, w.z(X0)), (2, w.z(X0)-3.4), (7, G(-29, -50)+.05)])
s1 = way([(935, 2.), (954, 2.5), (985, 2.1), (1002, 1.2), (1018, 1.6), (1033, 3.9), (1054.6, 11.5), (1071.7, 22), (1090, 36.8), (1098.8, 49.3), (1104.1, 62.7), (1110.4, 77.9), (1112.3, 95.3), (1112.4, 110.2), (1108.2, 165.4), (1104.5, 191.4), (1088.2, 271.9)], [(0, w.z(X1)), (4, w.z(X1)-3.9), (13, 11.8), (16, G(1088, 273)+.05)]); s1.nodes = 9; n1.nodes = 7
RL = [(-1.9, .12, YELLOW, None), (2.0, .12, WHITE, None)]; SP = s1.S(1016)
trough(n1, 0, n1.L, lambda s: -3.6, lambda s: 3.6, False, True, half=2.6, depth=1.9, lines=RL)
trough(s1, 0, SP, lambda s: -3.7, lambda s: 3.7, False, True, half=2.6, depth=1.9, lines=RL); trough(s1, SP, s1.L, lambda s: -3.7, lambda s: 3.7, False, False, half=2.6, depth=1.9, lines=RL)
zp = s1.z(SP)+.1; p2 = way([(1016, 7.8), (1026, 9.2), (1040, 13.6), (1054, 20.5), (1066, 30), (1068, 38), (1060, 43), (1046, 42), (1030, 37), (1017, 28), (1010, 14), (1010, -2), (1016, -14), (1031, -27), (1060, -42), (1101, -63.3), (1136, -81.5)], [(0, zp), (5, zp-3.6), (11, zp-8.4), (16, 8.2)]); p2.nodes = 6
def path(p, s0=0.):
    p.strip(s0, p.L, (-1.9, 0), (1.9, 0), (160, 158, 152), 'sidewalk', 'up'); p.strip(s0, p.L, (-2.1, -.7), (2.1, -.7), SHADE, 'cast', 'down')
    for q in (-1, 1): p.wall(s0, p.L, q*2., .2, -.7, .2, CONC, 'cast'); p.rails(s0, p.L, q*2., 1.3, FENCE, bars=1, post=5, z=.15)
path(p2)
# ---- piers and ends
def pier(w, s, half, col=CONC, thick=1.1, depth=2.5, c=0., river=False):
    top_ = w.z(s)-depth; q = w.at(s, c); w.shaft(s, c, (thick+.2, half), top_-1.8, top_, col, 'cast', (thick+.2, half+.5), bottom=True)
    for v in ((c,) if half < 4 else (c-half*.62, c+half*.62)): w.shaft(s, v, (thick, 1.1), -6 if river else foot(*w.at(s, v)[:2]), top_-1.6, col, 'cast')
    if river: boat(m, w, s, 6, half+2, -6, 4.5, DIM, 'cast')
pier(w, NP, 14.5, thick=1.7, river=True); pier(w, w.S(52), 11.5); pier(w, w.S(-14), 12)
for a in (590, 668, 742, 815, 884): pier(w, w.S(a), 14 if a < 850 else 13, thick=1.4)
for a in (948, 1016, 1104): pier(w, w.S(a), 11, c=-1.8)
for a in (30, -6): pier(n1, n1.S(a), 3.2, depth=1.9, thick=.9, c=1.5)
for s in np.arange(30, s1.L-62, 42.): pier(s1, float(s), 3., depth=1.9, thick=.9, c=2. if s < SP else 0.)
for s in np.arange(22, p2.L-3, 27.): h = p2.z(s)-.7; p2.shaft(float(s), 0, (.45, .45), foot(*p2.at(s)[:2]), h, CONC, 'cast', bottom=False)
w.beam(.6, (-B-.4, B+R(0)+4.6), foot(*w.at(3, 0)[:2])-1, w.z(0)-.35, 1.2, CONC, 'cast'); w.beam(end-.6, (-B-4.6, B+.4), 0, w.z(end)-.35, 1.2, CONC, 'cast')
for q in (-1, 1): [m.quad(s1.at(s, q*3.9, foot(*s1.at(s)[:2]), True), s1.at(t, q*3.9, foot(*s1.at(t)[:2]), True), s1.at(t, q*3.9, -.3), s1.at(s, q*3.9, -.3), CONC, 'cast', s1.right(s)*q) for s, t in zip(*(lambda S: (S[:-1], S[1:]))(s1.steps(s1.L-62, s1.L, 8)))]          # the last stretch lies on a bank between walls
s1.beam(s1.L-62, (-3.9, 3.9), foot(*s1.at(s1.L-62)[:2]), s1.z(s1.L-62)-.3, .6, CONC, 'cast')
# ---- lamps on the median
Q = [s for s in np.arange(16, end-6, 38.) if abs(s-T) > 8]
for s in Q:
    m.tube(w.at(s, 0, .8), w.at(s, 0, 9.6), .1, .07, FENCE, 'metal', 5)
    for q in (-1, 1): m.tube(w.at(s, 0, 9.5), w.at(s, q*2.2, 9.9), .05, .05, FENCE, 'metal', 3); v = (q*1.7, q*2.7); m.quad(*[w.at(s+a, b, 9.84) for a, b in ((-.16, v[0]), (.16, v[0]), (.16, v[1]), (-.16, v[1]))], (255, 244, 224), 'lamp', DOWN); m.quad(*[w.at(s+a, b, 9.94) for a, b in ((-.18, v[0]), (.18, v[0]), (.18, v[1]), (-.18, v[1]))], FENCE, 'metal', UP)
print({x[0]: len(T_) for x, T_ in zip(m.mat, m.T)}, 'deck', [round(w.z(w.S(a)), 1) for a in (-70, 0, 117, 330, 449, 590, 700, 854, 960, 1060, 1130)], 'length', round(w.L))
if __name__ == '__main__':
    near = [i for i, q in mapped(inside=shapely.LineString([X(TOWER, -40), X(TOWER, 30)]).buffer(16)).items()]; print('replaces', near)
    ring = shapely.LineString([w.at(s)[:2] for s in np.linspace(w.S(40), end, 40)]).buffer(21, cap_style='flat').simplify(.5)
    card('stalewasem-bridge', 'stal̕əw̓asəm (Riverview) Bridge', *w.at(T)[:2], 1250, near, decks=spans(w, 0, end)+spans(n1, 0, n1.L, 30)+spans(s1, 0, s1.L, 40)+spans(p2, 0, p2.L, 25), covers=[[[round(x, 1), round(y, 1)] for x, y in ring.exterior.coords]], lights=[[*map(lambda x: round(float(x), 1), w.at(T, q*HALF, TOP+1, True))] for q in (-1, 1)])
    smooth(m); m.write('stalewasem-bridge', '507500_5450500')
