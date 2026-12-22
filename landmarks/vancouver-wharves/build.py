"""Bulk terminals west of Lions Gate's harbour side: Vancouver Wharves with the yellow sulphur pile under its conveyor, its silos and dome, two ships at the berth, and Fibreco's silos.
usage: python landmarks/vancouver-wharves/build.py      (silos from the map; conveyors, pile and ships from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, top, bar, gallery, silos, mapped, card
from pipeline.common.scan import read as scan
m = Mesh(('hull', .6, .1, None), ('sulphur', .95, 0, None), ('lamp', .5, 0, (1.0, .8, .5)), ('sheet', .6, .1, None), ('metal', .45, .4, None), ('cast', .9, 0, None), ('glass', .08, .4, None))
CONC, WHITE, GREY, BLUE, YEL = (204, 201, 192), (214, 214, 208), (164, 170, 172), (70, 104, 140), (236, 210, 44)
# ---- the sulphur: heaps as the scan has them, 5 m cells, every cell the middle height of what lies there
e0, e1, n0, n1, S = 491600, 491705, 5461772, 5461958, 5.; p = scan((e0, n0, e1, n1)); W, H = int((e1-e0)/S)+1, int((n1-n0)/S)+1; Z = np.zeros((H, W))
for i in range(H):
    for j in range(W):
        e, n = e0+j*S, n0+i*S; g = ground(e, n); q = p.z[(abs(p.x-e) < 2.6) & (abs(p.y-n) < 2.6) & (p.z < 27) & (p.z > g+.3)]; Z[i, j] = max(g-.6, np.percentile(q, 45) if len(q) > 25 else g-.6)
from scipy import ndimage as nd
Z = np.maximum(nd.gaussian_filter(Z, .55), 0); G = np.array([[ground(e0+j*S, n0+i*S) for j in range(W)] for i in range(H)]); up = Z-G; up = np.where(up < 2, 2*(up-1), up); up[G < 2.2] = -.6; up[0] = up[-1] = -.6; up[:, 0] = up[:, -1] = -.6; Z = G+np.maximum(up, -.6)      # the foot runs into the ground, no cut edge
X = lambda i, j: (e0+j*S, n0+i*S, Z[i, j]); rng = np.random.default_rng(1)
for i in range(H-1):
    for j in range(W-1):
        q = [X(i, j), X(i, j+1), X(i+1, j+1), X(i+1, j)]
        if up[i:i+2, j:j+2].max() <= 0: continue
        for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])): k = .93+.1*rng.random(); m.tri(*t, tuple(min(255, int(c*k)) for c in YEL), 'sulphur', UP)
# ---- conveyors (roof heights from the scan) and the transfer towers where they meet
G = lambda *pts, **k: gallery(m, pts, mat='sheet', **{'col': GREY, 'roof': (188, 192, 192)} | k)
def tower(e, n, r, col=GREY, head=30.):
    z = (top(e, n, 4, 80) or 20)+.6; F = Frame(m, e, n, head); F.box(-r, r, -r, r, ground(e, n)-.5 if r < 3 else z-9, z, col, 'sheet', bottom=True, topcol=(150, 154, 154)); [bar(m, F.at(u, v, ground(e, n)-.5), F.at(u, v, z-9), .25, (110, 116, 118), 'metal') for u in (-r+.3, r-.3) for v in (-r+.3, r-.3)] if r >= 3 else None
    F.box(-r-.03, r+.03, -r-.03, r+.03, z-3.4, z-2.2, (84, 104, 114), 'glass', top=False)
G((491372, 5462170), (491387, 5462018)); G((491387, 5462016), (491333, 5462006), (491325, 5462088)); G((491387, 5462016), (491512, 5461987)); G((491387, 5462016), (491510, 5461919)); G((491512, 5461987), (491543, 5461859)); G((491510, 5461919), (491633, 5461978))
G((491633, 5461978), (491657, 5461776), w=4.2, h=3.4, col=(196, 188, 120), span=24.)                              # over the pile
G((491510, 5461919), (491370, 5461944)); G((491370, 5461944), (491434, 5461905), open_=True); G((491510, 5461919), (491440, 5461896), (491376, 5461884), open_=True); G((491510, 5461919), (491543, 5461859), (491559, 5461778)); G((491543, 5461857), (491589, 5461868))
for e, n, r in ((491387, 5462016, 4), (491512, 5461987, 4), (491510, 5461919, 4.5), (491633, 5461978, 4.5), (491543, 5461857, 3.4), (491370, 5461944, 3)): tower(e, n, r)
# ship loader on the berth: a slewing boom each way, legs on the quay
z = (top(491559, 5461778, 4, 90) or 32); T = Frame(m, 491559, 5461776, 28)
for u in (-6, 6):
    for v in (-6, 6): bar(m, T.at(u, v, 2.5), T.at(u*.4, v*.4, z-3), .4, BLUE, 'metal')
for a, b in (((-6, -6), (6, 6)), ((-6, 6), (6, -6))): bar(m, T.at(*a, 3), T.at(b[0]*.55, b[1]*.55, z-8), .22, BLUE, 'metal')
T.box(-4, 4, -4, 4, z-4, z+1, BLUE, 'sheet', bottom=True, topcol=GREY)
for e, n in ((491580, 5461783), (491535, 5461761), (491590, 5461757)): gallery(m, [(491559, 5461776, z-4), (e, n, top(e, n, 3) or 22)], 2.4, 2.4, mat='sheet', leg=BLUE, open_=True, stands=False)
m.tube((491535, 5461761, 21), (491535, 5461761, 13.5), .7, .5, GREY, 'metal', 10)
# ---- silos: ten in a row with the walkway house on top, the big dome bin, Fibreco's sixteen and its six at the north end
row = silos(m, list(mapped(inside=shapely.box(491350, 5462070, 491400, 5462245)).values()), CONC); dome = silos(m, [q for q in mapped(inside=shapely.box(491400, 5462070, 491460, 5462130)).values() if q.area > 800], WHITE, (222, 222, 216), cone=.42, sides=28)
row = sorted(row, key=lambda s: s[1]); gallery(m, [(s[0]+(-1.5 if i % 2 else 1.5)*0, s[1], s[3]+4.4) for i, s in enumerate((row[0], row[-1]))], 5, 3.4, WHITE, GREY, 'sheet', stands=False)
fib = silos(m, list(mapped(inside=shapely.box(492035, 5462010, 492105, 5462150)).values()), WHITE, sides=14)
for x in sorted({round(s[0]/18) for s in fib}):
    c = sorted([s for s in fib if round(s[0]/18) == x], key=lambda s: s[1])
    if len(c) > 1: gallery(m, [(c[0][0], c[0][1]-6, 46.5), (c[-1][0], c[-1][1]+6, 46.5)], 3.6, 3, GREY, WHITE, 'sheet', stands=False)
H_ = Frame(m, 492052, 5462084, 0); H_.box(-6, 7, -8, 8, 3, 50, WHITE, 'sheet', topcol=GREY); [H_.box(-6.05, 7.05, -8.05, 8.05, z, z+1.1, (84, 104, 114), 'glass', top=False) for z in (12, 24, 36, 46)]
north = silos(m, [q for q in mapped(inside=shapely.box(492100, 5462300, 492145, 5462470)).values() if q.area > 350], CONC, (150, 164, 170), cone=.5, sides=20); north = sorted(north, key=lambda s: s[1]); gallery(m, [(north[0][0], north[0][1], north[0][3]+5), (north[-1][0], north[-1][1], north[-1][3]+5)], 3, 2.6, GREY, WHITE, 'sheet', leg=(120, 126, 128), stands=False)
G((492124, 5462366), (492112, 5462345), (492107, 5462155)); G((492062, 5462256), (492111, 5462256)); G((491994, 5462157), (492107, 5462155)); G((492107, 5462155), (492111, 5461996)); G((492050, 5461994), (491968, 5461920), w=3.4)
for e, n, r in ((492110, 5462344, 3), (492107, 5462155, 3.4)): tower(e, n, r, head=0)
F = Frame(m, 491967, 5461919, 48); [bar(m, F.at(u, v, 2), F.at(u*.6, v*.6, 17), .3, BLUE, 'metal') for u in (-3.5, 3.5) for v in (-3.5, 3.5)]; F.box(-3, 3, -3, 3, 16.5, 20.5, BLUE, 'sheet', bottom=True)
# ---- the two bulk carriers lying at the berth on the day of the scan
def berth(a, b, t0, t1, o0, o1): a, b = np.array(a), np.array(b); d = (b-a)/np.hypot(*(b-a)); n = np.array([d[1], -d[0]]); return [tuple(a+d*t+n*o) for t, o in ((t0, o0), (t0, o1), (t1, o1), (t1, o0))]
r1, r2 = berth((491050., 5462050.), (491490., 5461790.), 243, 482, -17, 14), berth((491450., 5461815.), (491700., 5461670.), 20, 244, -16, 16)
ship(m, r1, (34, 52, 84), cargo=False, bow=1, low=8); ship(m, r2, (40, 66, 60), cargo=False, bow=1, low=9)
rep = mapped(inside=shapely.box(491350, 5462070, 491460, 5462245)) | mapped(inside=shapely.box(492035, 5462010, 492105, 5462150)) | mapped(inside=shapely.box(492100, 5462300, 492145, 5462470))
card('vancouver-wharves', 'Vancouver Wharves and Fibreco', 491700, 5462050, 760, {k: v for k, v in rep.items() if v.area > 90 and not k.startswith('d68f62') and not k.startswith('42e74f')}, covers=plan(m)); grime(m, ('cast',), 260); grime(m, ('sheet',), 160, .8); grime(m, ('hull',), 60, .7, .92); smooth(m); smooth(m, 60, ('sulphur',), True); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand'); m.write('vancouver-wharves', '491500_5462000')
