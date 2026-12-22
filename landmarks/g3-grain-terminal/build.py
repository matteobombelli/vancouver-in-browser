"""G3 grain terminal: forty-eight silos, the 78 m head house, the long high conveyors over the rail loop and the ship loader on its berth.
usage: python landmarks/g3-grain-terminal/build.py      (silos from the map; heights, conveyors and loader from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, top, bar, gallery, silos, mapped, card
m = Mesh(('sheet', .6, .1, None), ('cast', .9, 0, None), ('lamp', .5, 0, (1.0, .84, .56)), ('metal', .45, .4, None), ('glass', .08, .4, None))
CONC, WHITE, GREY, ROOF, STEEL, DARK = (206, 203, 194), (220, 221, 217), (170, 176, 178), (192, 195, 194), (132, 140, 146), (62, 68, 74)
P = [q for q in mapped(inside=shapely.box(496700, 5461165, 496802, 5461365)).values() if 120 < q.area < 200]
s = np.array([(q.centroid.x, q.centroid.y) for q in P]); o = s.mean(0); w, v = np.linalg.eigh(np.cov(s.T)); d = v[:, 1]*(1 if v[1, 1] > 0 else -1); n = np.array([d[1], -d[0]]); u, t = (s-o)@d, (s-o)@n; Z = 47.2
for q in P:
    c = q.centroid; r = (q.area/np.pi)**.5; g = ground(c.x, c.y); m.tube((c.x, c.y, g-1), (c.x, c.y, Z), r, r, CONC, 'cast', 18); m.cap(shapely.Point(c.x, c.y).buffer(r, 5), Z, GREY, 'cast')
F = Frame(m, *o, np.degrees(np.arctan2(*d))); U0, U1 = u.min(), u.max(); lanes = [t[t < 0].mean(), t[t > 0].mean()]
for x in lanes:                                                                                 # conveyor houses along the tops
    F.box(U0-3, U1+4, x-2.6, x+2.6, Z, 52.2, WHITE, 'sheet', topcol=ROOF); F.box(U0-3.03, U1+4.03, x-2.63, x+2.63, 49.6, 50.6, (92, 112, 122), 'glass', top=False); [F.box(k, k+.4, x-2.7, x+2.7, Z, 52.3, GREY, 'sheet') for k in np.arange(U0, U1, 12)]
e, k = 496772, 5461265; T = Frame(m, e, k, np.degrees(np.arctan2(*d))); T.box(-6, 6, -20, 8, 52.2, 58.6, WHITE, 'sheet', bottom=True, topcol=ROOF); T.box(-5, 5, -5, 6, 58.6, 66.4, WHITE, 'sheet', topcol=ROOF); T.box(-5.04, 5.04, -5.04, 6.04, 63, 64.2, (92, 112, 122), 'glass', top=False)
# ---- head house: a tall ribbed block with a taller half and an outside stair
H = Frame(m, 496801, 5461392, 17)
for u0, u1, v0, v1, z in ((-12, 13, -19, 0, 66), (-12, 13, 0, 19, 78)):
    H.box(u0, u1, v0, v1, 3, z, WHITE, 'sheet', topcol=ROOF); H.box(u0-.05, u1+.05, v0-.05, v1+.05, z-2.6, z-1, (40, 96, 82), 'sheet', top=False)
    for h in np.arange(12, z-5, 9): H.box(u0-.05, u0, v0+2, v1-2, h, h+1.6, (92, 112, 122), 'glass'); H.box(u1, u1+.05, v0+2, v1-2, h, h+1.6, (92, 112, 122), 'glass')
    [H.box(u0-.12, u1+.12, x, x+.25, 4, z-2.6, GREY, 'sheet', top=False) for x in np.arange(v0+3, v1-1, 4)]
H.box(-9, 9, 19, 25, 3, 34, GREY, 'sheet', topcol=ROOF); H.box(-20, -12, -14, 12, 3, 16, WHITE, 'sheet', topcol=ROOF); H.box(13, 21, -16, 14, 3, 14, WHITE, 'sheet', topcol=ROOF); H.box(-20.4, -20, -6, 4, 3.5, 9, DARK, 'metal'); H.box(-20.9, -20, -1.4, -.6, 10, 10.4, (255, 226, 170), 'lamp', bottom=True)
for z in np.arange(6, 76, 4.): a, b = ((13.4, 15.4), (15.8, 18.4))[int(z/4) % 2], None; H.box(13, 15.6, 14.4, 18.8, z, z+.15, STEEL, 'metal', bottom=True); bar(m, H.at(14.3, 14.6 if int(z/4) % 2 else 18.6, z), H.at(14.3, 18.6 if int(z/4) % 2 else 14.6, z+4), .22, STEEL, 'metal')
for v_ in (14.4, 18.8): bar(m, H.at(15.6, v_, 3), H.at(15.6, v_, 78), .16, STEEL, 'metal')
X = lambda x, y: (496680+x*.4, 5461440-y*.4)
G = lambda *p, **q: gallery(m, p, **{'w': 4.2, 'h': 3.4, 'col': GREY, 'roof': ROOF, 'mat': 'sheet', 'leg': STEEL, 'span': 42.} | q)
G((*X(218, 448), 63), (*X(697, 310), top(*X(697, 310), 4))); G((*X(697, 310), top(*X(697, 310), 4)), (*X(945, 240), 14), w=6); G((*X(970, 240), 58), (*X(638, 532), top(*X(638, 532), 4))); G((*X(638, 532), top(*X(638, 532), 4)), (*X(335, 820), 13))
G((*X(268, 462), 27), (*X(228, 632), 26)); G((*X(330, 820), 13), (*X(205, 785), 11)); G((*X(205, 785), 11), (*X(268, 462), 24)); G((*X(212, 640), 8), (*X(135, 945), 24), w=5); G((*X(135, 945), 26), (496701, 5460950, 47), w=5); G((496701, 5460950, 47), (496691, 5460908, 53), w=9, h=6)
G((*X(268, 440), 15), (*X(290, 175), 26), w=5)
for p, r, z in ((X(697, 310), 8, None), (X(966, 236), 8, 62), (X(638, 532), 8, None), (X(135, 945), 8, None), (X(268, 462), 6, None), (X(230, 632), 7, None), (X(330, 820), 8, None)):
    z = z or top(*p, 4, 80)+.5; T = Frame(m, *p, 45 if r == 8 else 12); g = ground(*p); T.box(-r, r, -r, r, max(g-.5, z-11), z, WHITE, 'sheet', bottom=True, topcol=ROOF); T.box(-r-.04, r+.04, -r-.04, r+.04, z-3.6, z-2.3, (92, 112, 122), 'glass', top=False); T.box(-r-.5, -r, -.6, .6, z-5.5, z-5, (255, 226, 170), 'lamp', bottom=True)
    if z-11 > g:
        for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1)): bar(m, T.at(a*(r-.6), b*(r-.6), g-.5), T.at(a*(r-.6), b*(r-.6), z-11), .45, STEEL, 'metal'); bar(m, T.at(a*(r-.6), b*(r-.6), g), T.at(-b*(r-.6), a*(r-.6), (g+z-11)/2), .2, STEEL, 'metal'); bar(m, T.at(-b*(r-.6), a*(r-.6), (g+z-11)/2), T.at(a*(r-.6), b*(r-.6), z-11), .2, STEEL, 'metal')
# ---- the ship loader: a 170 m truss bridge along the berth on three towers in the water, spouts hanging from it
A, B = np.array((496603., 5460946.)), np.array((496789., 5460860.)); e = (B-A)/np.hypot(*(B-A)); L = Frame(m, *((A+B)/2), np.degrees(np.arctan2(*e))); h = np.hypot(*(B-A))/2
for v_ in (-2.6, 2.6):
    for z in (31, 39): bar(m, L.at(-h, v_, z), L.at(h, v_, z), .32, WHITE, 'metal')
    k = 26
    for i in range(k): a, b = -h+2*h*i/k, -h+2*h*(i+1)/k; bar(m, L.at(a, v_, 31 if i % 2 else 39), L.at(b, v_, 39 if i % 2 else 31), .18, WHITE, 'metal'); bar(m, L.at(b, v_, 31), L.at(b, v_, 39), .14, WHITE, 'metal')
L.box(-h, h, -2.2, 2.2, 31.2, 34.6, GREY, 'sheet', bottom=True, topcol=ROOF)
for a in (-h+26, -2, h-30):
    L.box(a-6, a+6, -7, 7, -3, 4.6, CONC, 'cast')
    for x in (-4.5, 4.5):
        for v_ in (-5.5, 5.5): bar(m, L.at(a+x, v_, 4.6), L.at(a+x*.5, v_*.5, 31), .5, WHITE, 'metal')
        bar(m, L.at(a+x, -5.5, 5), L.at(a+x*.6, 3.4, 24), .2, WHITE, 'metal'); bar(m, L.at(a+x, 5.5, 5), L.at(a+x*.6, -3.4, 24), .2, WHITE, 'metal')
for a in (-h+52, -h+84, h-68, h-36): L.box(a-2, a+2, 2.6, 6, 30, 36, (40, 96, 82), 'sheet', bottom=True); bar(m, L.at(a, 4, 34), L.at(a, 16, 28), .5, WHITE, 'metal'); m.tube(L.at(a, 16, 28.4), L.at(a, 16, 14), .7, .5, STEEL, 'metal', 8, True)
rep = {i: q for i, q in mapped(inside=shapely.box(496700, 5461165, 496802, 5461365)).items() if 100 < q.area < 200} | mapped((496803, 5461383)); card('g3-grain-terminal', 'G3 Terminal Vancouver', 496800, 5461200, 600, rep, covers=plan(m)); grime(m, ('cast',), 200, .25); grime(m, ('sheet',), 80, .3); smooth(m); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand'); m.write('g3-grain-terminal', '496500_5461000')
