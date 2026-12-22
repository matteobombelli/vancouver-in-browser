"""Cargill grain elevator below the Low Level Road: ribbed white silos, two tall work houses, the 200 m loading gallery and a ship with four deck cranes.
usage: python landmarks/cargill-grain-terminal/build.py      (silos from the map; blocks, gallery and ship from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, top, bar, gallery, mapped, card
m = Mesh(('hull', .6, .1, None), ('sheet', .6, .1, None), ('lamp', .5, 0, (1.0, .84, .56)), ('cast', .9, 0, None), ('metal', .45, .4, None), ('glass', .08, .4, None))
CONC, CONC2, WHITE, GREY, ROOF, STEEL, GLASS = (216, 212, 200), (198, 194, 183), (222, 221, 214), (170, 174, 174), (178, 180, 178), (128, 136, 142), (92, 112, 122)
C = (495760., 5461490.); HD = 77.3; F = Frame(m, *C, HD)                                         # u runs east along the row, v to the water
at = lambda x, y: (lambda q: ((q-C)@F.u, (q-C)@F.v))(np.array((495520+x/2.5, 5461600-y/2.5)))
def flutes(u0, u1, v0, v1, z, r=6.4, g=3.):
    """A block of round bins standing shoulder to shoulder, flat roof over them."""
    k = max(1, round((u1-u0)/(2*r))); r = (u1-u0)/2/k
    for v, s in ((v0+r, -1), (v1-r, 1)):
        for i in range(k):
            c = u0+r*(2*i+1); T = np.linspace(0, np.pi, 9)
            for a, b in zip(T, T[1:]): p = [(c+r*np.cos(x), v+s*r*np.sin(x)) for x in (a, b)]; n = F.u*np.cos((a+b)/2)+F.v*s*np.sin((a+b)/2); m.quad(F.at(*p[0], g-1), F.at(*p[1], g-1), F.at(*p[1], z), F.at(*p[0], z), CONC, 'cast', (*n, 0)); m.tri(F.at(*p[0], z), F.at(*p[1], z), F.at(c, v, z), GREY, 'cast', UP)
    F.box(u0, u1, v0+r, v1-r, g-1, z, CONC2, 'cast', topcol=GREY)
def block_(u0, u1, v0, v1, z0, z, col=WHITE, mat='sheet', rows=(), band=None):
    F.box(u0, u1, v0, v1, z0, z, col, mat, bottom=z0 > 5, topcol=ROOF); [F.box(u0-.05, u1+.05, v0-.05, v1+.05, h, h+1.5, GLASS, 'glass', top=False) for h in rows]
    if band: F.box(u0-.07, u1+.07, v0-.07, v1+.07, z-band, z-.4, GREY, 'sheet', top=False)
(a0, _), (a1, _) = at(120, 372), at(430, 312); v0, v1 = -14.5, 14.5; flutes(a0, a1, v0, v1, 44.6)
F.box(a0+4, a1, -3.4, 3.4, 44.6, 48.4, WHITE, 'sheet', topcol=ROOF); F.box(a0+3.96, a1, -3.44, 3.44, 46.2, 47.3, GLASS, 'glass', top=False); block_(a1, a1+13, -14, 14, 2, 61, rows=range(10, 58, 8), band=2.4)
b0, b1 = a1+13, at(692, 250)[0]; flutes(b0, b1, -14, 14, 39.4, 6.1); F.box(b0, b1, 1, 7.6, 39.4, 42.6, WHITE, 'sheet', topcol=ROOF); F.box(b1-22, b1-12, -10, -3, 39.4, 47, WHITE, 'sheet', topcol=ROOF)
c1 = at(776, 230)[0]; block_(b1, c1, -15, 15, 2, 41, CONC, 'cast', rows=(12, 20, 28)); block_(b1+4, c1-6, -8, 9, 41, 49.5, rows=(43.5,)); d1 = at(912, 215)[0]; block_(c1, d1, -15, 15, 2, 67.3, rows=range(9, 64, 7), band=3)
for u in np.arange(c1+5, d1, 6): F.box(u, u+.5, -15.2, 15.2, 3, 64, CONC2, 'cast', top=False)
F.box(c1+8, d1-8, -6, 6, 67.3, 71, GREY, 'sheet', topcol=ROOF); e0, e1 = at(975, 195)[0], at(1245, 145)[0]; block_(d1, e0, -14, 12, 2, 38, CONC, 'cast', rows=(10, 24)); flutes(e0, e1, -15.5, 15.5, 39.4, 6.8); F.box(e0, e1, -3, 3, 39.4, 42.6, WHITE, 'sheet', topcol=ROOF); u, v = at(1052, 180); F.box(u-4, u+4, v-4, v+4, 39.4, 47, WHITE, 'sheet', topcol=ROOF)
(u0, _), (u1, _) = at(662, 180), at(895, 135); F.box(u0, u1, -46, -16, 2, 12.6, WHITE, 'sheet', topcol=ROOF); F.box(u0-.05, u1+.05, -46.05, -16, 9.6, 11, (66, 108, 84), 'sheet', top=False); F.box(at(810, 150)[0], at(850, 140)[0], -40, -16, 12.6, 20, WHITE, 'sheet', topcol=ROOF)    # rail unloading shed
for u in np.linspace(a0+12, e1-10, 9): F.box(u-.5, u+.5, 15.5, 16.4, 8, 8.4, (255, 226, 170), 'lamp', bottom=True)
q = mapped((495918, 5461484), least=500)
for x in q.values(): prism(m, np.asarray(x.exterior.coords)[:-1], 2.5, 11.2, WHITE, 'sheet', topcol=ROOF)
# ---- loading gallery out over the water and along the berth, spouts down to the ship
X = lambda x, y: (495520+x/2.5, 5461600-y/2.5)
zt = [top(*X(x, y), 3) or 25 for x, y in ((845, 482), (700, 545))]; gallery(m, [(*X(800, 268), 26), (*X(843, 484), zt[0]+1)], 5, 4, WHITE, ROOF, 'sheet', STEEL, span=22); gallery(m, [(*X(845, 484), zt[0]+1), (*X(700, 545), zt[1]+1)], 5.4, 4.4, WHITE, ROOF, 'sheet', STEEL, span=22); gallery(m, [(*X(705, 543), 40), (*X(360, 685), 40)], 6.4, 7, WHITE, ROOF, 'sheet', STEEL, span=24)
T = Frame(m, *X(843, 484), 67); T.box(-5, 5, -5, 5, 2, zt[0]+4, WHITE, 'sheet', topcol=ROOF); T.box(-5.05, 5.05, -5.05, 5.05, zt[0], zt[0]+1.4, GLASS, 'glass', top=False); T = Frame(m, *X(702, 544), 67); T.box(-5, 5, -5, 5, 26, 44, WHITE, 'sheet', bottom=True, topcol=ROOF)
a, b = np.array(X(700, 545)), np.array(X(360, 685)); d = (b-a)/np.hypot(*(b-a)); n = np.array([d[1], -d[0]])
for t in np.linspace(14, np.hypot(*(b-a))-14, 6): p = a+d*t+n*3.4; c = p+n*11; bar(m, (*p, 36), (*c, 30), .5, STEEL, 'metal'); m.tube((*c, 30.4), (*c, 15), .6, .5, STEEL, 'metal', 8, True)
# ---- the ship of the day
A, B = np.array(X(296, 650)), np.array(X(712, 480)); d = (B-A)/np.hypot(*(B-A)); n = np.array([d[1], -d[0]])*15; ship(m, [tuple(A+n), tuple(A-n), tuple(B-n), tuple(B+n)], (62, 40, 40), cargo=False, bow=1, low=8)
S = Frame(m, *((A+B)/2), np.degrees(np.arctan2(*d))); L = np.hypot(*(B-A))
for x, y in ((440, 610), (497, 572), (572, 556), (630, 545)):
    e, k = X(x, y); u = (np.array((e, k))-(A+B)/2)@d; m.tube(S.at(u, 0, 9), S.at(u, 0, 21), 1.1, .9, (224, 200, 120), 'metal', 10); S.box(u-1.6, u+1.6, -1.6, 1.6, 19, 22.6, (224, 200, 120), 'metal', bottom=True)
    for o in (-.8, .8): bar(m, S.at(u+o, -1, 21), S.at(u+o*.4-2, -23, 25), .22, (224, 200, 120), 'metal')
    m.tube(S.at(u-2, -23, 25), S.at(u-2, -23, 13), .05, .05, (60, 60, 62), 'metal', 3)
rep = {i: q for i, q in mapped(inside=shapely.Polygon([F.xy(*x) for x in ((a0-12, -20), (e1+12, -20), (e1+12, 40), (a0-12, 40))])).items()} | q; card('cargill-grain-terminal', 'Cargill Grain Terminal', 495800, 5461470, 520, rep, covers=plan(m)); grime(m, ('cast',), 320, .6, .8, long=16); grime(m, ('sheet',), 80, .6); grime(m, ('hull',), 40, .7, .92); smooth(m); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand', cast='weathered'); m.write('cargill-grain-terminal', '495500_5461000')
