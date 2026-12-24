"""Gleneagles Community Centre (2003): the long timber hall under one roof that rises from the street, bends over and comes down to the west, its northern half lower beyond the crest. Outline from OpenStreetMap, the roof's curve from the 2022 scan;
glass, ribs and walls are drawn from knowledge.  usage: python landmarks/gleneagles-community-centre/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
m = Mesh(('concrete', .9, 0, None), ('metal', .5, .2, None), ('beam', .8, 0, None), ('glass', .1, .4, None)); O, D = np.array((479831.07, 5467955.36)), np.array((.0232, -.9997)); N = np.array((D[1], -D[0])); P = lambda u, v, z: np.array([*(O+D*u+N*v), z]); G = [ground(*(O+D*u+N*v)) for u in (-26, 0, 26) for v in (-17, 17)]; LOW = min(G)-1
ROOF, SOFFIT, WALL, GLASS, POST = (150, 156, 156), (176, 132, 86), (168, 164, 154), (66, 84, 92), (164, 118, 74); HI = [(-18.6, 58.4), (-14.4, 59.5), (-9.6, 61.), (-4.8, 62.3), (0, 62.95), (2.6, 62.8), (4.8, 61.9), (9.6, 59.2), (14.4, 56.4), (18.6, 54.0)]; LO = [(-18.6, 58.4), (-14.4, 59.5), (-9.6, 61.), (-4.8, 62.1), (-2.2, 62.1)]; DN = [(-2.2, 61.6), (0, 61.1), (4.8, 59.1), (9.6, 56.3), (13.6, 53.8)]
def half(u0, u1, R, over=.9):
    """A strip of roof along u with its timber underside and edge."""
    for (a, x), (b, y) in zip(R[:-1], R[1:]):
        o = np.array([*(N*-(y-x)), b-a]); m.quad(P(u0, a, x), P(u1, a, x), P(u1, b, y), P(u0, b, y), ROOF, 'metal', o); m.quad(P(u0, a, x-.35), P(u1, a, x-.35), P(u1, b, y-.35), P(u0, b, y-.35), SOFFIT, 'beam', -o)
        for u, q in ((u0, -1), (u1, 1)): m.quad(P(u, a, x-.35), P(u, b, y-.35), P(u, b, y), P(u, a, x), POST, 'beam', (*(D*q), 0))
    for (v, z), q in ((R[0], -1), (R[-1], 1)): m.quad(P(u0, v, z-.35), P(u1, v, z-.35), P(u1, v, z), P(u0, v, z), POST, 'beam', (*(N*q), 0))
def gable(u, R, q, v0, v1):
    """An end wall up to the roof: wood below, glass above between posts."""
    f = lambda v: float(np.interp(v, *zip(*R)))-.36; K = np.linspace(v0, v1, max(2, round((v1-v0)/2.4))+1)
    for a, b in zip(K[:-1], K[1:]):
        g = ground(*P(u, (a+b)/2, 0)[:2]); s = max(g+1.2, min(f(a), f(b))-6.); m.quad(P(u, a, LOW), P(u, b, LOW), P(u, b, s), P(u, a, s), WALL, 'concrete', (*(D*q), 0)); m.quad(P(u, a, s), P(u, b, s), P(u, b, f(b)), P(u, a, f(a)), GLASS, 'glass', (*(D*q), 0)); m.tube(P(u+q*.08, a, s), P(u+q*.08, a, f(a)), .09, .09, POST, 'beam', 4)
def side(v, u0, u1, R, q):
    z = float(np.interp(v, *zip(*R)))-.36
    K = np.linspace(u0, u1, max(2, round((u1-u0)/3.))+1)
    for a, b in zip(K[:-1], K[1:]):
        g = ground(*P((a+b)/2, v, 0)[:2]); s = min(g+1., z-1.5); m.quad(P(a, v, LOW), P(b, v, LOW), P(b, v, s), P(a, v, s), WALL, 'concrete', (*(N*q), 0)); m.quad(P(a, v, s), P(b, v, s), P(b, v, z), P(a, v, z), GLASS, 'glass', (*(N*q), 0)); m.tube(P(a, v+q*.08, s), P(a, v+q*.08, z), .09, .09, POST, 'beam', 4); m.tube(P(a, v, z-1.6), P(a, v+q*1.6, float(np.interp(v+q*1.6, *zip(*R)))-.4), .08, .08, POST, 'beam', 4)
half(-27.6, 5., HI); half(5., 27.6, LO); half(5., 27.6, DN)
side(-17., -26.8, 26.8, HI, -1); side(16.8, -26.8, 5., HI, 1); side(12.6, 5., 26.8, DN, 1); gable(-26.8, HI, -1, -17, 16.8); gable(26.8, LO, 1, -17, -2.2); gable(26.8, DN, 1, -2.2, 12.6); gable(5., HI, 1, -2.2, 16.8)
ids = mapped((479831, 5467955), least=300); print(list(ids), 'ground', np.round(G, 1), {x[0]: len(t) for x, t in zip(m.mat, m.T)}); card('gleneagles-community-centre', 'Gleneagles Community Centre', 479831, 5467955, 62, list(ids)); m.write('gleneagles-community-centre', '479500_5467500')
