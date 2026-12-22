"""The Canada Line's North Arm bridge: a slim concrete box girder on two single pylons with a fan of cables down its middle, the foot and cycle path hung under its west edge.
Line, deck heights, width and pylons are read off the scan; girder depth, piers and the level of the path are drawn from knowledge.  usage: .venv/bin/python landmarks/north-arm-bridge/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
from pipeline.common.scan import read
# west track, north to south; along it the distance d
LINE = shapely.LineString([(491448.1, 5450430.5), (491442.5, 5450308.0), (491439.0, 5450222.8), (491438.7, 5450196.5), (491436.3, 5450147.4), (491417.9, 5449887.1), (491409.3, 5449755.8), (491405.3, 5449726.1), (491401.6, 5449709.9), (491397.5, 5449696.2), (491390.9, 5449679.1), (491383.0, 5449662.4), (491373.1, 5449645.8)])
PYLON = ((LINE.project(shapely.Point(491428.2, 5450030)), 47.0), (LINE.project(shapely.Point(491415.9, 5449851)), 45.0)); D0, D1 = PYLON[0][0]-160, PYLON[1][0]+139+25
CONC, DIM, CABLE, RAIL = (186, 184, 176), (150, 148, 141), (216, 214, 204), (120, 96, 78)
def at(d, v, z=None):
    q = np.array(LINE.interpolate(d).coords[0]); t = np.array(LINE.interpolate(d+3).coords[0])-np.array(LINE.interpolate(d-3).coords[0]); t /= np.hypot(*t); n = np.array([t[1], -t[0]]); q = q+n*v; return (*q,) if z is None else (*q, z)
S = np.arange(D0, D1+.1, 6.); Z = []
for d in S:
    q, c = np.array(at(d, 0)), np.array(at(d, 1)); n = c-q; t = np.array([-n[1], n[0]]); p = read((*(q-12), *(q+12))); r = np.c_[p.x, p.y]-q; k = (abs(r@t) < 3) & (abs(r@n+2) < 4.5) & (p.z > 9); Z.append(np.median(p.z[k]))
from scipy.ndimage import gaussian_filter1d; Z = gaussian_filter1d(np.array(Z), 2, mode='nearest'); deck = lambda d: float(np.interp(d, S, Z))
MID, W = -2.05, 5.7; m = Mesh(('cast', .9, 0, None), ('steel', .5, .4, None), ('lamp', .5, 0, (1.4, 1.2, .9)), ('sidewalk', .92, 0, None)); up = lambda d: deck(d)-.25
band = lambda d0, d1, a, b, col, mat, out: m.quad(at(d0, a[0], a[1](d0)), at(d1, a[0], a[1](d1)), at(d1, b[0], b[1](d1)), at(d0, b[0], b[1](d0)), col, mat, out)
depth = lambda d: 2.7+1.5*max(0, 1-min(abs(d-p[0]) for p in PYLON)/32)
for a, b in zip(S[:-1], S[1:]):
    n = np.array(at(a, 1))-np.array(at(a, 0)); h = lambda off: (lambda d: up(d)+off); low = lambda d: up(d)-depth(d); band(a, b, (MID-W, h(0)), (MID+W, h(0)), CONC, 'cast', (0, 0, 1))
    for s in (-1, 1):
        o = (*(n*s), 0); band(a, b, (MID+s*W, h(-.35)), (MID+s*W, h(1.0)), CONC, 'cast', o); band(a, b, (MID+s*(W-.25), h(0)), (MID+s*(W-.25), h(1.0)), DIM, 'cast', (*(-n*s), 0)); band(a, b, (MID+s*(W-.25), h(1.0)), (MID+s*W, h(1.0)), CONC, 'cast', (0, 0, 1))
        band(a, b, (MID+s*W, h(-.35)), (MID+s*3.1, h(-.75)), DIM, 'cast', (0, 0, -1)); band(a, b, (MID+s*3.1, h(-.75)), (MID+s*2.6, low), DIM, 'cast', o)
        for v in (-.72, .72): c = (0 if s > 0 else -3.95)+v; m.tube(at(a, c, up(a)+.3), at(b, c, up(b)+.3), .07, .07, RAIL, 'steel', 4)
        c = 0 if s > 0 else -3.95; band(a, b, (c-1.2, h(.12)), (c+1.2, h(.12)), DIM, 'cast', (0, 0, 1)); [band(a, b, (c+e*1.2, h(0)), (c+e*1.2, h(.12)), DIM, 'cast', (*(n*e), 0)) for e in (-1, 1)]
    band(a, b, (MID-2.6, low), (MID+2.6, low), DIM, 'cast', (0, 0, -1))
    p = lambda d: up(d)-3.4; q = lambda e: (lambda d: p(d)+e)                        # the path, on brackets from the girder
    band(a, b, (MID+2.9, q(0)), (MID+6.1, q(0)), (178, 175, 168), 'sidewalk', (0, 0, 1)); band(a, b, (MID+2.9, q(-.3)), (MID+6.1, q(-.3)), DIM, 'cast', (0, 0, -1)); band(a, b, (MID+6.1, q(-.3)), (MID+6.1, q(0)), CONC, 'cast', (*n, 0))
    for z in (.35, .7, 1.05, 1.4): m.tube(at(a, MID+6.05, p(a)+z), at(b, MID+6.05, p(b)+z), .025, .025, (150, 154, 156), 'steel', 4)
    m.tube(at(a, MID+6.05, p(a)), at(a, MID+6.05, p(a)+1.42), .04, .04, (150, 154, 156), 'steel', 4); m.tube(at(a, MID+6.0, p(a)-.2), at(a, MID+5.4, up(a)-.4), .06, .06, (150, 154, 156), 'steel', 4)
    m.quad(*[at(a+x, MID+y, up(a)-.62) for x, y in ((2.4, 4.4), (3.6, 4.4), (3.6, 4.6), (2.4, 4.6))], (255, 236, 206), 'lamp', (0, 0, -1))
def shaft(d, v0, v1, u, z0, z1, u1=None, col=CONC):
    """An upright block round the line, `u` metres half along it at the foot and u1 at the top."""
    u1 = u if u1 is None else u1; F = [(-1, v0), (1, v0), (1, v1), (-1, v1)]; lo = [at(d+a*u, v, z0) for a, v in F]; hi = [at(d+a*u1, v, z1) for a, v in F]; c = np.mean(lo+hi, 0)
    for i in range(4): j = (i+1) % 4; m.quad(lo[i], lo[j], hi[j], hi[i], col, 'cast', (np.array(lo[i])+lo[j])/2-c)
    m.quad(*hi, col, 'cast', (0, 0, 1))
for d, top_ in PYLON:
    b = up(d)-depth(d); shaft(d, MID-3., MID+3., 2.2, -4, b+.3, 2.6); shaft(d, MID-6.5, MID+6.5, 6.5, -4, 1.6, 6.5, DIM); shaft(d, MID-1., MID+1., 1.8, up(d), top_-12, 2.2); shaft(d, MID-1., MID+1., 2.2, top_-12, top_, 3.4)
    for s in (-1, 1):
        for i in range(12):
            e = 15+i*3.75; x = d+s*e; z = top_-1.2-(11-i)*1.12; m.tube(at(d+s*(2.2+1.2*max(0, (z-top_+12)/12)), MID, z), at(x, MID, up(x)+.5), .1, .1, CABLE, 'steel', 5); shaft(x, MID-.3, MID+.3, .5, up(x), up(x)+.6, .3)
for d in (PYLON[0][0]-139, PYLON[1][0]+139): shaft(d, MID-2.6, MID+2.6, 1.1, -4, up(d)-depth(d)+.2)
a, b, c = at(D0, MID), at(LINE.project(shapely.Point(491417, 5449870)), MID), at(D1, MID); K = [at(d, MID) for d in np.linspace(D0, D1, 9)]
card('north-arm-bridge', 'North Arm Bridge (Canada Line)', *map(float, at((PYLON[0][0]+PYLON[1][0])/2, MID)), 480, decks=[[round(float(v), 1) for v in (*p, *q)] for p, q in zip(K[:-1], K[1:])]); m.write('north-arm-bridge', '490500_5449500')
