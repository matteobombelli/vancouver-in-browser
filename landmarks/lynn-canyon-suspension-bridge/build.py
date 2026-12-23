"""Lynn Canyon Suspension Bridge (1912), 48 m across the gorge and as much above the creek.
usage: python landmarks/lynn-canyon-suspension-bridge/build.py      (ends from the district's map, deck height from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, bar, rail, footbridge, sag, card
m = Mesh(('wood', .85, 0, None), ('metal', .45, .4, None), ('cast', .9, 0, None), ('board', .9, 0, None))
WOOD, WOOD2, STEEL, CONC = (128, 100, 72), (98, 74, 52), (138, 142, 144), (158, 155, 146)
A, B = np.array((498669.6, 5465673.2)), np.array((498710.6, 5465700.4)); ZA, ZB = 145.1, 140.6; d = (B-A)/np.hypot(*(B-A)); hd = np.degrees(np.arctan2(*d))
footbridge(m, sag((*A, ZA), (*B, ZB), 3.0, 40), 1.0, 1.25, WOOD, STEEL, 1.25, wires=3, cable=.05, mesh=.3)
for c, z, s in ((A, ZA, -1), (B, ZB, 1)):
    F = Frame(m, *c, hd)
    for v in (-1.35, 1.35):                                                                   # steel gate frames with the main cables over them, down to concrete anchors
        m.tube(F.at(s*.3, v, z-1.5), F.at(s*.3, v, z+3.3), .13, .13, STEEL, 'metal', 8); Frame(m, *F.xy(s*6.5, v*1.2), hd).box(-1, 1, -.7, .7, ground(*F.xy(s*6.5, v*1.2))-1, z+.7, CONC, 'cast'); m.tube(F.at(s*.3, v, z+3.3), F.at(s*6.2, v*1.2, z+.6), .05, .05, STEEL, 'metal', 5)
    m.tube(F.at(s*.3, -1.35, z+3.2), F.at(s*.3, 1.35, z+3.2), .1, .1, STEEL, 'metal', 8); u0, u1 = sorted((0, s*4.5)); F.box(u0, u1, -2.1, 2.1, z-.4, z, WOOD, 'wood', bottom=True); F.box(u0, u1, -2.0, 2.0, min(ground(*F.xy(s*2, 0)), z-.4)-2, z-.4, CONC, 'cast'); [F.box(u, u+.03, -2.1, 2.1, z, z+.012, WOOD2, 'wood') for u in np.arange(u0+.3, u1, .5)]
    for v in (-2.0, 2.0): rail(m, [F.at(0, v, z), F.at(s*4.5, v, z)], WOOD2, 'wood', 1.2, 1.5, 4, .05)
    rail(m, [F.at(0, -2, z), F.at(0, -.8, z)], WOOD2, 'wood', 1.2, 1.2, 4, .05); rail(m, [F.at(0, .8, z), F.at(0, 2, z)], WOOD2, 'wood', 1.2, 1.2, 4, .05)
for v in (-1.35, 1.35): P = sag((*(A+np.array([d[1], -d[0]])*v), ZA+3.3), (*(B+np.array([d[1], -d[0]])*v), ZB+3.3), 4.8, 24); [m.tube(p, q, .05, .05, STEEL, 'metal', 5) for p, q in zip(P, P[1:])]
D = sag((*A, ZA+1.25), (*B, ZB+1.25), 3.0, 24); n = np.array([d[1], -d[0]])
for v in (-1.35, 1.35): P = sag((*(A+n*v), ZA+3.3), (*(B+n*v), ZB+3.3), 4.8, 24); [m.tube(P[i], (*(D[i, :2]+n*np.sign(v)*.62), D[i, 2]), .012, .012, STEEL, 'metal', 3) for i in range(1, 24)]
card('lynn-canyon-suspension-bridge', 'Lynn Canyon Suspension Bridge', *((A+B)/2), 60, decks=[[*A, *B]]); smooth(m); m.write('lynn-canyon-suspension-bridge', '498500_5465500')
