"""SkyBridge (1990): the cable-stayed SkyTrain bridge over the Fraser, a thin concrete deck with two tracks on two towers whose legs lean out to the deck and in again above it. Line, deck, towers and piers are read off the 2022 scan;
how the cables are spaced and the depth of the deck are drawn from knowledge. The guideway beyond the end piers is pipeline/bridges'.  usage: python landmarks/skybridge/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'pattullo-bridge')); from spans import *
from scipy.interpolate import PchipInterpolator
O, D = np.array((507258.05, 5450405.1)), np.array((.93833798, -.34571931)); T0, T1, E0, E1 = 160.1, 494.5, 21., 636.                   # both towers and the end piers, metres along the line
Z = PchipInterpolator([-10, 20, 50, 80, 110, 140, 170, 200, 230, 260, 290, 320, 350, 380, 410, 440, 470, 500, 530, 560, 590, 620, 660], [40.0, 41.85, 43.75, 45.4, 46.85, 48.05, 49.1, 49.9, 50.45, 50.85, 51.05, 51.1, 51.05, 50.8, 50.4, 49.85, 49.15, 48.3, 47.2, 45.95, 44.4, 42.7, 40.4])           # floor under the rails
m = Mesh(('cast', .9, 0, None), ('steel', .5, .3, None), ('rail', .35, .8, None), ('lamp', .5, 0, (2.4, .25, .15)))
LEG, CABLE, RAIL, GREY = (198, 195, 187), (222, 222, 217), (126, 112, 100), (140, 144, 146); w = Way(m, [O, O+D*680], lambda s: float(Z(s))); B = 5.75; P = lambda s, v, z: w.at(s, v, z, True)
# ---- deck: two troughs with the tracks, walkways at the edges and between them, edge beams that take the cables
H = .52
for a, b, z, col in ((-B, -5.2, H, LEG), (-5.2, -2.5, 0, DIM), (-2.5, 1.75, H, CONC), (1.75, 4.45, 0, DIM), (4.45, B, H, LEG)): w.strip(E0, E1, (a, z), (b, z), col, 'cast', 'up')
for v, o in ((-5.2, 'right'), (-2.5, 'left'), (1.75, 'right'), (4.45, 'left')): w.strip(E0, E1, (v, 0), (v, H), SHADE, 'cast', o)
for q, o in ((-1, 'left'), (1, 'right')):
    w.strip(E0, E1, (q*B, -.75), (q*B, H), LEG, 'cast', o); w.strip(E0, E1, (q*B, -.75), (q*(B-1.3), -.75), CONC, 'cast', 'down'); w.strip(E0, E1, (q*(B-1.3), -.75), (q*(B-1.6), -.35), CONC, 'cast', 'left' if q > 0 else 'right'); w.rails(E0, E1, q*(B-.15), 1.05, GREY, 'steel', bars=1, post=5, z=H)
w.strip(E0, E1, (-B+1.6, -.35), (B-1.6, -.35), SHADE, 'cast', 'down')
for s in w.steps(E0, E1, 5.5)[1:-1]: w.beam(s, (-B+1.4, B-1.4), w.z(s)-.74, w.z(s)-.33, .35, CONC, 'cast')
for c in (-3.85, 3.1):
    for v in (-.72, .72): w.strip(E0, E1, (c+v-.04, .2), (c+v+.04, .2), (168, 166, 160), 'rail', 'up'); [w.strip(E0, E1, (c+v+q*.04, 0), (c+v+q*.04, .2), RAIL, 'rail', o) for q, o in ((-1, 'left'), (1, 'right'))]
    w.strip(E0, E1, (c-.12, .19), (c+.12, .19), (120, 122, 124), 'steel', 'up'); [w.strip(E0, E1, (c+q*.12, 0), (c+q*.12, .19), (96, 98, 100), 'steel', o) for q, o in ((-1, 'left'), (1, 'right'))]
# ---- towers: the legs' outer faces at some heights, a beam under the deck, one high up and one at the top
OUT = [(4, 6.0), (20, 7.4), (42, 9.6), (47, 9.6), (60, 8.95), (80, 7.45), (100, 5.95), (122.7, 4.25)]
def tower(T, c):
    x = 2.65; f = lambda z: float(np.interp(z, *zip(*OUT))); t = lambda z: float(np.interp(z, (4, 45, 122.7), (2.3, 2.1, 1.75)))
    for q in (-1, 1):
        for (a, u), (b, v) in zip(OUT[:-1], OUT[1:]): solid(m, [P(T+i*x, c+q*(u-(0 if j else t(a))), a) for i, j in ((-1, 0), (1, 0), (1, 1), (-1, 1))], [P(T+i*x, c+q*(v-(0 if j else t(b))), b) for i, j in ((-1, 0), (1, 0), (1, 1), (-1, 1))], LEG, 'cast', a > 40 and a < 43)
    for z0, z1, k in ((40.6, 44.4, 2.2), (89.6, 92.6, 2.0), (118.8, 122.7, 2.4)):
        g = lambda z: f(z)-t(z)+.2; solid(m, [P(T+i*k, c+j*g(z0), z0) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [P(T+i*k, c+j*g(z1), z1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], LEG, 'cast', True)
    solid(m, [P(T+i*8.2, c+j*10, -6) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [P(T+i*8.2, c+j*10, 8.6) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], DIM, 'cast')
    for q in (-1, 1):
        for side, step in ((-1 if T == T0 else 1, 9.1), (1 if T == T0 else -1, 11.3)):
            for i in range(13): z = 94.6+i*1.9; s = T+side*(22+i*step); v = q*(B-.35); m.tube(P(T+side*x, c+q*(f(z)-.9), z), P(s, v, w.z(s)+.3), .085, .085, CABLE, 'steel', 5)
    for q in (-1, 1): m.tube(P(T, c+q*3, 122.7), P(T, c+q*3, 123.9), .22, .22, (255, 90, 70), 'lamp', 6, True)
tower(T0, -.3); tower(T1, -.6)
for s in (E0, E1):
    top_ = w.z(s)-.8; g = foot(*w.at(s)[:2]); w.shaft(s, 0, (1.3, 5.6), top_-2, top_, LEG, 'cast', bottom=True); [w.shaft(s, q*3.4, (1.1, 1.2), g, top_-1.9, LEG, 'cast') for q in (-1, 1)]
    if g < 0: w.shaft(s, 0, (4.2, 7), -6, 8., DIM, 'cast')
print({x[0]: len(t) for x, t in zip(m.mat, m.T)})
card('skybridge', 'SkyBridge', *w.at((T0+T1)/2)[:2], 640, list(mapped(*(w.at(T)[:2] for T in (T0, T1)))), decks=spans(w, E0, E1), lights=[[round(float(x), 1) for x in P(T, 0, 124)] for T in (T0, T1)]); smooth(m); m.write('skybridge', '507500_5450000')
