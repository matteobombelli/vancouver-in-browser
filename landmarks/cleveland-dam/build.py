"""Cleveland Dam (1954) at Capilano Lake: the curved concrete crest with its road, the steep spillway between two walls with a row of teeth at its foot, the drum gate under the road and the intake tower on the lake side.
Every line and height is read off the 2022 scan (the lake stood at 139.8 m); stains, lamps and the inside of the gate opening are drawn from knowledge.  usage: python landmarks/cleveland-dam/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'pattullo-bridge')); from spans import *
m = Mesh(('asphalt', .95, 0, None), ('weathered', .92, 0, None), ('steel', .6, .3, None), ('metal', .45, .5, None), ('lamp', .5, 0, (1.5, 1.3, .95)))
FACE, STAIN, PALE, GATE, POLE = (172, 169, 160), (146, 142, 133), (190, 187, 178), (74, 84, 84), (120, 126, 128)
w = Way(m, [(491868, 5467534.4), (491875.5, 5467533.2), (491893.6, 5467530.5), (491911.4, 5467527.1), (491930.6, 5467521.6), (491949.3, 5467514.9), (491963.4, 5467509.8), (491987.7, 5467499.9), (492005.3, 5467490.4), (492026.5, 5467477.7), (492046.8, 5467464.6)], lambda s: 149.12, 6.); B = 4.15; END = w.L
O, D = np.array((491948.1, 5467510.45)), np.array((-.337, -.9415)); D = D/np.hypot(*D); N = np.array((D[1], -D[0])); Q = lambda t, v, z: np.array([*(O+D*t+N*v), z]); V0, V1 = -11.2, 12.2; UPN = np.array([*D, .7]); s0, s1 = sorted(w.line.project(shapely.Point(O+N*v)) for v in (V0-2, V1+2))   # the spillway: t down it, v to the right looking down
# ---- crest: road, kerbs, parapets, the wall below them on both sides
w.surface(0, END, -B, B, [(-3.6, .1, WHITE, None), (3.6, .1, WHITE, None)])
for q in (-1, 1): w.wall(3, END-3, q*(B+.17), .34, -.4, 1.28, PALE, 'weathered'); w.strip(3, END-3, (q*(B+.4), -.5), (q*(B+.4), 0.), PALE, 'weathered', 'right' if q > 0 else 'left'); w.strip(3, END-3, (q*B, 0), (q*(B+.4), 0), PALE, 'weathered', 'up')
rows = [(4.55, 149.), (4.75, 139.4), (8., 133.9), (11.2, 129.4), (13.2, 125.5)]
for a, b in ((8, s0), (s1, END-8)):
    for (v, z), (u, y) in zip(rows[:-1], rows[1:]): w.strip(a, b, (v, z-149.12), (u, y-149.12), FACE if y > 130 else STAIN, 'weathered', 'right')
w.strip(8, END-8, (-4.55, -.1), (-4.75, -11), FACE, 'weathered', 'left'); w.strip(8, END-8, (-4.75, -11), (-6.5, -22), STAIN, 'weathered', 'left')
# ---- spillway
CH = [(.6, 137.3), (2, 135.7), (4, 132.6), (8, 126.5), (12, 120.3), (16, 114.2), (20, 108), (24, 101.9), (28, 95.9), (31, 91.), (33, 88.2), (35, 86.1), (38, 84.1), (41, 83.05), (45, 82.6), (49.6, 82.6)]
WL = [(-1.5, 149), (1, 147.6), (3, 146.8), (6, 144), (8, 140.7), (12, 134), (18, 124), (24, 113.6), (30, 104.8), (34, 97.5), (37, 92.6), (40, 90.6), (43, 89.9), (50.4, 89.9)]; wall = lambda t: float(np.interp(t, *zip(*WL))); bed = lambda t: float(np.interp(t, *zip(*CH)))
E = np.linspace(V0, V1, 12); tone = [(150, 147, 138), (166, 163, 154), (142, 138, 128), (174, 171, 163), (158, 154, 145), (136, 133, 124), (170, 167, 158), (148, 144, 134), (178, 175, 167), (152, 148, 139), (164, 160, 150)]
for (a, x), (b, y) in zip(CH[:-1], CH[1:]):
    for u, v, c in zip(E[:-1], E[1:], tone): m.quad(Q(a, u, x), Q(a, v, x), Q(b, v, y), Q(b, u, y), c, 'weathered', (*(D*.8), .6))
for i in range(6):                                                                                           # teeth at the lip
    c = V0+(i+.5)*(V1-V0)/6; P = [Q(t, v, z) for t, z in ((45.2, 82.55), (49.6, 82.55)) for v in (c-1.05, c+1.05)]; R = [Q(49.6, v, 83.75) for v in (c-1.05, c+1.05)]
    m.quad(P[0], P[1], R[1], R[0], PALE, 'weathered', UP); m.quad(P[2], P[3], R[1], R[0], STAIN, 'weathered', (*D, 0)); m.tri(P[0], P[2], R[0], FACE, 'weathered', (*-N, 0)); m.tri(P[1], P[3], R[1], FACE, 'weathered', (*N, 0))
AP = [(49.6, 82.6), (49.9, 71.6), (52.5, 67.6), (56, 62.2), (58.6, 58.9), (63, 58.2)]
for (a, x), (b, y) in zip(AP[:-1], AP[1:]): m.quad(Q(a, V0-2, x), Q(a, V1+2, x), Q(b, V1-3*(a > 49.7)-2, y), Q(b, V0-1.4, y), STAIN, 'weathered', (*D, .4))
T = [t for t, _ in WL]
for q, v in ((-1, V0), (1, V1)):
    for a, b in zip(T[:-1], T[1:]):
        m.quad(Q(a, v, bed(a)-.6), Q(b, v, bed(b)-.6), Q(b, v, wall(b)), Q(a, v, wall(a)), FACE, 'weathered', (*(-N*q), 0)); o = v+q*2.; low = lambda t: wall(t)-float(np.interp(t, (0, 20, 36, 50), (20, 13, 16, 26)))
        m.quad(Q(a, o, low(a)), Q(b, o, low(b)), Q(b, o, wall(b)), Q(a, o, wall(a)), STAIN, 'weathered', (*(N*q), 0)); m.quad(Q(a, v, wall(a)), Q(b, v, wall(b)), Q(b, o, wall(b)), Q(a, o, wall(a)), PALE, 'weathered', (*(D*.3), 1))
        m.tube(Q(a, v+q*.3, wall(a)+1.05), Q(b, v+q*.3, wall(b)+1.05), .035, .035, POLE, 'metal', 3); m.tube(Q(a, v+q*.3, wall(a)), Q(a, v+q*.3, wall(a)+1.05), .035, .035, POLE, 'metal', 3)
    m.quad(Q(50.4, v, 66), Q(50.4, v+q*2, 66), Q(50.4, v+q*2, 89.9), Q(50.4, v, 89.9), FACE, 'weathered', (*D, 0)); m.quad(Q(49.6, v, 66), Q(50.4, v, 66), Q(50.4, v, 89.9), Q(49.6, v, 89.9), FACE, 'weathered', (*(-N*q), 0))
# under the road: the opening, the drum gate in it, dark behind
for v, u in zip(E[:-1], E[1:]):
    m.quad(Q(.55, v, 142.2), Q(.55, u, 142.2), Q(.6, u, 137.2), Q(.6, v, 137.2), GATE, 'steel', (*D, 0)); m.quad(Q(-3.4, v, 142.3), Q(-3.4, u, 142.3), Q(.55, u, 142.2), Q(.55, v, 142.2), GATE, 'steel', UP); m.quad(Q(-3.4, v, 142.3), Q(-3.4, u, 142.3), Q(-3.4, u, 147.4), Q(-3.4, v, 147.4), (44, 46, 46), 'weathered', (*D, 0))
m.quad(Q(-3.4, V0, 147.4), Q(-3.4, V1, 147.4), Q(.9, V1, 147.4), Q(.9, V0, 147.4), SHADE, 'weathered', DOWN); m.quad(Q(.62, V0, 147.4), Q(.62, V1, 147.4), Q(.62, V1, 149.1), Q(.62, V0, 149.1), FACE, 'weathered', (*D, 0))
for q, v in ((1, V0), (-1, V1)): m.quad(Q(-3.4, v, 136), Q(.6, v, 136), Q(.6, v, 147.4), Q(-3.4, v, 147.4), STAIN, 'weathered', (*(N*q), 0))
# ---- intake tower
C = np.array([(491973.0, 5467510.3), (491963.3, 5467514.0), (491965.1, 5467518.9), (491974.8, 5467515.2)]); cc = C.mean(0); ring_ = lambda k, z: [np.array([*(cc+(p-cc)*k), z]) for p in C]
solid(m, ring_(1., 118), ring_(1., 152.7), FACE, 'weathered'); solid(m, ring_(1.05, 152.7), ring_(1.05, 153.05), PALE, 'weathered', True)
u = (C[1]-C[0])/np.hypot(*(C[1]-C[0])); o = np.array([-u[1], u[0]]); o = o*np.sign(o@(cc-C[0])); F = lambda a, b, z: np.array([*(C[0]+u*a+o*b), z]); k = [F(a, -.04, z) for a, z in ((1.5, 149.2), (2.6, 149.2), (2.6, 151.4), (1.5, 151.4))]; m.quad(*k, GATE, 'steel', (*-o, 0))
for a in (4.4, 6.2, 8.): m.quad(*[F(a+x, -.04, z) for x, z in ((0, 150.5), (1.1, 150.5), (1.1, 151.6), (0, 151.6))], (60, 70, 76), 'steel', (*-o, 0))
# ---- lamps on the lake-side parapet
for s in np.arange(16, END-10, 27.):
    a, b = w.at(s, -B-.17, 1.28), w.at(s, -B-.17, 6.2); m.tube(a, b, .08, .06, POLE, 'metal', 5); e = w.at(s, -B+1.2, 6.45); m.tube(b, e, .05, .05, POLE, 'metal', 4); f = lambda x, y, z: e+w.along(s)*x+w.right(s)*y+(0, 0, z); m.quad(f(-.15, -.4, -.05), f(.15, -.4, -.05), f(.15, .3, -.05), f(-.15, .3, -.05), (255, 236, 206), 'lamp', DOWN)
print({x[0]: len(t) for x, t in zip(m.mat, m.T)}, 'length', round(END))
poly = lambda P: [[round(float(x), 1) for x in p[:2]] for p in P]; crest = [w.at(s, -5) for s in np.linspace(6, END-6, 12)]+[w.at(s, 11.5) for s in (END-30, s1)]+[Q(8, V0-2, 0), Q(49, V0-2, 0), Q(62, V0+1, 0), Q(60, V1-6, 0), Q(49, V1+2, 0), Q(8, V1+2, 0)]+[w.at(s, 11.5) for s in (s0, 24)]
card('cleveland-dam', 'Cleveland Dam', *Q(10, 0, 0)[:2], 200, over=[poly(crest)]); smooth(m); m.write('cleveland-dam', '491500_5467500')
