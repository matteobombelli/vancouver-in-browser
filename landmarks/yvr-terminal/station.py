"""What stands on the city side of the terminal: the Canada Line station under its sail roof, the glass footbridges and the two parkades. Read off the scan.
usage: .venv/bin/python landmarks/yvr-terminal/station.py   -> landmark yvr-station (its landmark.json lies in landmarks/yvr-station)"""
import sys, pathlib, numpy as np, shapely; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import build as B
from build import *; from kit import plan
(ROOT/'landmarks/yvr-station').mkdir(exist_ok=True)
P = lambda *q: [np.array([486740+x/3, 5449290-y/3]) for x, y in q]      # places on the shaded picture of the scan, three units a metre
CONC, EDGE, DIM = (166, 163, 155), (182, 180, 172), (52, 52, 53)

def parkade(m, poly, levels, cars=False, sign=None):
    """Open decks: slab edges with parapets, columns, a dark inside with lit ceilings."""
    poly = shapely.geometry.polygon.orient(max(shapely.get_parts(poly.simplify(.6)), key=lambda p: p.area)); C = np.array(poly.exterior.coords); inner = poly.buffer(-7, join_style='mitre'); g = ground(*poly.representative_point().coords[0])
    for i, z in enumerate(levels):
        last = i == len(levels)-1; up = 1.1; m.cap(poly if last else poly.difference(inner), z, (150, 148, 142) if last else (120, 118, 112), 'cast')
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly.difference(inner))): m.tri(*[(x, y, z-.5) for x, y in t.exterior.coords[:3]], (112, 110, 105), 'cast', (0, 0, -1))
        for a, b in zip(C[:-1], C[1:]):
            d = b-a; L = np.hypot(*d)
            if L < .2: continue
            d /= L; n = np.array([d[1], -d[0]]); q = lambda o, u, v, col, s=1: m.quad((*(a+n*o), u), (*(b+n*o), u), (*(b+n*o), v), (*(a+n*o), v), col, 'cast', (*(n*s), 0))
            q(0, z-.5, z+up, EDGE); q(-.2, z, z+up, EDGE, -1); m.quad((*a, z+up), (*b, z+up), (*(b-n*.2), z+up), (*(a-n*.2), z+up), EDGE, 'cast', (0, 0, 1))
    for a, b in zip(C[:-1], C[1:]):
        d = b-a; L = np.hypot(*d)
        if L < 3: continue
        d /= L; n = np.array([d[1], -d[0]])
        for t in np.arange(1, L, 9.): p = a+d*t-n*.45; m.tube((*p, g-.5), (*p, levels[-1]), .42, .42, CONC, 'cast', 4)
        for z0, z1 in zip([g, *levels[:-1]], levels):
            for t in np.arange(6, L-3, 9.): p = a+d*t-n*3.5; m.quad(*[(*(p+d*u+n*v), z1-.53) for u, v in ((-.7, -.1), (.7, -.1), (.7, .1), (-.7, .1))], (255, 248, 236), 'lamp', (0, 0, -1))
    if not inner.is_empty:
        Q = np.array(shapely.geometry.polygon.orient(max(shapely.get_parts(inner), key=lambda p: p.area)).exterior.coords)
        for a, b in zip(Q[:-1], Q[1:]): e = b-a; m.quad((*a, g-.3), (*b, g-.3), (*b, levels[-1]-.4), (*a, levels[-1]-.4), DIM, 'cast', (e[1], -e[0], 0))
    if cars: parked(m, poly, levels[-1])
def parked(m, poly, z):
    """Cars on the roof, where the scan of 2022 has them: row by row, a box and a cabin each."""
    r = np.array(shapely.minimum_rotated_rectangle(poly).exterior.coords); e = [r[1]-r[0], r[2]-r[1]]; v = min(e, key=lambda x: abs(x[0])); v = v/np.hypot(*v); u = np.array([v[1], -v[0]]); rng = np.random.default_rng(3); o = np.array(poly.centroid.coords[0]); in_ = poly.buffer(-2)
    paints = [(226, 227, 228), (40, 42, 45), (120, 124, 128), (176, 180, 184), (62, 72, 92), (110, 34, 32), (70, 74, 70)]; b = poly.bounds; X, Y = np.meshgrid(np.arange(b[0], b[2], .5), np.arange(b[1], b[3], .5)); q = np.c_[X.ravel(), Y.ravel()]; q = q[shapely.contains_xy(in_, *q.T)]; high = np.array([T[int((N1-y)/R), int((x-E0)/R)] for x, y in q]); k = (high > z+.75) & (high < z+2.6); a = (q[k]-o)@v; H_, edge = np.histogram(a, np.arange(a.min(), a.max()+1, .5)); all_ = np.histogram((q-o)@v, edge)[0]; row = H_ > .22*all_; n = 0; i = 0
    while i < len(row):
        if not row[i]: i += 1; continue
        j = i
        while j < len(row) and row[j]: j += 1
        lo, hi = edge[i], edge[j]; i = j
        for s in range(max(1, round((hi-lo)/5.2))) if hi-lo > 3 else ():
            c = lo+(hi-lo)*(s+.5)/max(1, round((hi-lo)/5.2))
            for t in np.arange(-70, 70, 2.65):
                p = o+v*c+u*t
                if not in_.contains(Point(p)) or not z+.8 < T[int((N1-p[1])/R), int((p[0]-E0)/R)] < z+2.6: continue
                col = paints[rng.integers(len(paints))]; f = lambda du, dv: p+u*du+v*dv; n += 1
                body = Polygon([f(-.88, -2.2), f(.88, -2.2), f(.88, 2.2), f(-.88, 2.2)]); boxy(m, body, z+.25, z+.85, col, 'metal'); k_ = -1 if s % 2 else 1; F_ = [f(-.8, -1.6*k_), f(.8, -1.6*k_), f(.8, .9*k_), f(-.8, .9*k_)]; G_ = [f(-.66, -1.1*k_), f(.66, -1.1*k_), f(.66, .3*k_), f(-.66, .3*k_)]
                for x in range(4): y = (x+1) % 4; mid = (F_[x]+F_[y])/2-(F_[0]+F_[2])/2; m.quad((*F_[x], z+.85), (*F_[y], z+.85), (*G_[y], z+1.42), (*G_[x], z+1.42), (30, 34, 38), 'glass', (*mid, .3))
                m.quad(*[(*g, z+1.42) for g in G_], col, 'metal', (0, 0, 1))
    print(n, 'parked cars')

def bridge(m, pts, floor, w, h, glazed=True, legs=16., roof=None):
    """A closed glass footbridge along map points, on columns."""
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.hypot(*(b-a)); f = floor if callable(floor) else (lambda p: floor); tunnel(m, a, b, f(a), f(b), w, h, PANEL, glazed); d = (b-a)/L
        for t in np.arange(legs/2, L, legs):
            p = a+d*t
            if DECK.buffer(.5).contains(Point(p)) or f(p)-ground(*p) < 2: continue
            m.tube((*p, ground(*p)-.4), (*p, f(p)-.5), .5, .5, CONC, 'cast', 10); n = np.array([d[1], -d[0]]); boxy(m, Polygon([p-n*w/2-d*.5, p+n*w/2-d*.5, p+n*w/2+d*.5, p-n*w/2+d*.5]), f(p)-.6, f(p), CONC, 'cast')

def station():
    m = Mesh(*MATS); axis = P((655, 668), (890, 711)); a, b = axis; d = (b-a)/np.hypot(*(b-a)); n = np.array([-d[1], d[0]]); L = np.hypot(*(b-a)); A = lambda t, v: a+d*t+n*v            # n points away from the parkade
    sail = Polygon(P((632, 634), (668, 629), (750, 629), (812, 633), (923, 660), (905, 690), (885, 720), (776, 703), (668, 684), (640, 652))); ribbon = Polygon(P((388, 640), (440, 613), (490, 608), (540, 611), (640, 634), (644, 655), (530, 631), (490, 630), (440, 641), (392, 662))); h = sheet(m, sail, 6, (214, 217, 218), 'metal', .9, 3, (196, 190, 176), drop=3)
    line = P((392, 652), (440, 627), (490, 619), (540, 621), (640, 645)); r = sheet(m, ribbon, 6, (208, 212, 213), 'metal', .5, 2, drop=4)
    for p, q in zip(line[:-1], line[1:]):
        tunnel(m, p, q, 14.9, 14.9, 5.6, .25, PANEL, False, False); e = (q-p)/np.hypot(*(q-p)); s_ = np.array([e[1], -e[0]]); LL = np.hypot(*(q-p))
        for s in (-1, 1): curtain(m, *((p+s_*2.7, e, s_) if s > 0 else (q-s_*2.7, -e, -s_)), 0, LL, 15.1, min(r(*p), r(*q))-.45, GREEN, FRAME, 2.6, (16.3,))
        for t in np.arange(8, LL, 15.): c = p+e*t; DECK.contains(Point(c)) or m.tube((*c, ground(*c)-.4), (*c, 14.7), .5, .5, CONC, 'cast', 10)
    box_ = lambda t0, t1, v0, v1: Polygon([A(t0, v0), A(t1, v0), A(t1, v1), A(t0, v1)])
    lower = box_(2, L-4, 2.6, 15.5); C = np.array(shapely.geometry.polygon.orient(lower).exterior.coords)                                       # ticket hall below, platform above, beside the track
    for p, q in zip(C[:-1], C[1:]): e = q-p; LL = np.hypot(*e); e /= LL; curtain(m, p, e, np.array([e[1], -e[0]]), 0, LL, ground(*p)-.3, 9.0, GREEN, FRAME, 3., (5.2,)); s_ = np.array([e[1], -e[0]]); m.quad((*p, 9), (*q, 9), (*q, 15.4), (*p, 15.4), PANEL, 'metal', (*s_, 0))
    Z = 15.81          # .81 m over the rail, halfway along; the edge follows the drawn track, 1.5 m from its centre
    well = box_(20, 28, 6.4, 8.8); boxy(m, Polygon([A(0, 1.22), A(L-2, 1.79), A(L-2, 9.8), A(0, 9.8)]).difference(well), Z-.5, Z, CONC, 'cast', (178, 175, 168), 'sidewalk'); rail(m, [(*A(t, v), Z) for t, v in ((28, 6.4), (20, 6.4), (20, 8.8), (28, 8.8))], FRAME)          # a stair down to the ticket hall
    st = lambda t, v, z=0.: (*A(t, v), Z-(28-t)*.62+z); m.quad(st(17.5, 6.6), st(28, 6.6), st(28, 8.6), st(17.5, 8.6), (178, 175, 168), 'cast', (0, 0, 1)); m.quad(st(17.5, 6.6, -.4), st(28, 6.6, -.4), st(28, 8.6, -.4), st(17.5, 8.6, -.4), CONC, 'cast', (0, 0, -1)); boxy(m, box_(13, 17.5, 5, 9.8), Z-7, Z-6.51, CONC, 'cast')
    [m.quad(st(17.5, v, -.4), st(28, v, -.4), st(28, v, 1.05), st(17.5, v, 1.05), GREEN, 'glass', (*(n*k), 0)) for v, k in ((6.55, -1), (6.6, 1), (8.6, -1), (8.65, 1))]; [m.quad((*A(20 if k else 28, 6.4), Z-.5), (*A(20 if k else 28, 8.8), Z-.5), (*A(20 if k else 28, 8.8), Z), (*A(20 if k else 28, 6.4), Z), CONC, 'cast', (*(d*(1 if k else -1)), 0)) for k in (1, 0)]
    y = Z-6.51; out = [round(float(x), 2) for x in (*A(13.65, 7.6), y, *A(12.1, 7.6))]; boxy(m, box_(12.7, 13, 5, 9.8), y, y+3, PANEL, 'metal'); q = lambda v, z: (*A(13.05, v), y+z); m.quad(q(6.4, 0), q(8.8, 0), q(8.8, 2.5), q(6.4, 2.5), (20, 22, 24), 'cast', (*d, 0)); [m.tube(a_, b_, .07, .07, FRAME, 'metal', 4) for a_, b_ in ((q(6.4, 0), q(6.4, 2.5)), (q(8.8, 0), q(8.8, 2.5)), (q(6.4, 2.5), q(8.8, 2.5)))]          # a dark door at the foot of the stair, invented: people go in and come out there ("exits" in the card)
    m.quad(*[(*A(t, v), Z+.02) for t, v in ((0, 1.32), (L-2, 1.89), (L-2, 2.49), (0, 1.92))], (214, 178, 44), 'paint', (0, 0, 1)); rail(m, [(*A(0, 15.4), 15.5), (*A(L-2, 15.4), 15.5)], FRAME); m.cap(box_(0, L-2, 9.8, 15.5), 15.4, ROOF, 'membrane')
    for t in np.arange(5, L-3, 9.5):
        for v, w in ((9.4, -5.5), (9.4, 5.)): q = A(t, v+w); q = q if sail.contains(Point(q)) else np.array(sail.exterior.interpolate(sail.exterior.project(Point(q))).coords[0]); m.tube((*A(t, v), Z), (*q, h(*q)-.9), .2, .13, WHITE, 'metal', 6)
        m.quad(*[(*A(t+u, 6+v), min(h(*A(t, 6))-1.0, 20)) for u, v in ((-1.6, -.12), (1.6, -.12), (1.6, .12), (-1.6, .12))], (255, 248, 236), 'lamp', (0, 0, -1))
    for t in np.arange(12, L-6, 18): q = A(t, 5.6); [m.quad((*(q+n*o), Z), (*(q+d*2+n*o), Z), (*(q+d*2+n*o), Z+.9), (*(q+n*o), Z+.9), (120, 126, 130), 'metal', (*(n*np.sign(o)), 0)) for o in (-.25, .25)]      # benches
    s = A(L*.45, 15.55); words(m, 'YVR AIRPORT', s, -d, n, 13.0, 1.1, (236, 238, 238)); words(m, 'CANADA LINE', A(L*.45, 15.55), -d, n, 11.2, .8, (236, 238, 238))
    # footbridges: international check-in to the station, domestic departures to the parkade and its lifts
    for p, q in (P((876, 458), (866, 640)),): bridge(m, [p, q], 9.6, 7.6, 3.3)
    node = Polygon(P((326, 900), (378, 910), (373, 937), (321, 927))); boxy(m, node, 14.9, 15.7, WHITE, 'metal', ROOF, 'membrane'); E_ = np.array(shapely.geometry.polygon.orient(node.buffer(-.6)).exterior.coords)
    for p, q in zip(E_[:-1], E_[1:]): e = (q-p)/max(np.hypot(*(q-p)), .01); np.hypot(*(q-p)) > 1 and curtain(m, p, e, np.array([e[1], -e[0]]), 0, np.hypot(*(q-p)), 9.4, 14.9, GREEN, FRAME, 2.8, (12.3,))
    bridge(m, P((374, 922), (808, 1000)), lambda p: 10.0+.5*min(max((p[0]-486865)/60, 0), 1), 5.2, 3.6)
    for c, rr in ((P((545, 958))[0], 3.2), (P((868, 1012))[0], 2.6)): boxy(m, shapely.affinity.rotate(box(c[0]-rr, c[1]-rr, c[0]+rr, c[1]+rr), -9), ground(*c)-.4, 14.6, PANEL, 'metal', ROOF, 'membrane')
    boxy(m, B.byid('06c119f2').simplify(.3), ground(487232, 5449022)-.4, 8.3, (158, 156, 150), 'cast', ROOF, 'membrane')      # the line's substation: roof height from the scan
    for k, z in (('19497b04', 5.7), ('10d34498', 5.0)):                                                  # two open shelters where people are picked up: height from the scan, posts invented
        q = B.byid(k).simplify(.5); boxy(m, q, z-.35, z, WHITE, 'metal', ROOF, 'membrane'); r = q.minimum_rotated_rectangle.exterior; c = np.array(r.coords[:3]); i = int(np.hypot(*(c[2]-c[1])) > np.hypot(*(c[1]-c[0]))); c = np.array(r.coords)[i:i+4] if i == 0 else np.array(r.coords[:4])[[1, 2, 3, 0]]
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(q)): m.tri(*[(x, y, z-.35) for x, y in t.exterior.coords[:3]], SOFFIT, 'metal', (0, 0, -1))
        a, b = (c[0]+c[3])/2, (c[1]+c[2])/2; L = np.hypot(*(b-a))
        for t in np.arange(3, L, 7.):
            p = a+(b-a)*t/L; p = p if q.contains(Point(p)) else np.array(q.intersection(LineString([p-(c[3]-c[0]), p+(c[3]-c[0])])).centroid.coords[0]); m.tube((*p, ground(*p)-.3), (*p, z-.35), .14, .14, FRAME, 'metal', 6)
    parkade(m, B.byid('ed305592'), [5.8, 9.5], True); parkade(m, B.byid('d98fb2b6'), [5.3, 8.7, 12.1, 15.5, 18.9])
    for poly, z, txt, k in ((B.byid('d98fb2b6'), 17.0, 'PARKING', 0),):
        q = shapely.geometry.polygon.orient(poly.simplify(1)); C = np.array(q.exterior.coords); i = max(range(len(C)-1), key=lambda i: np.hypot(*(C[i+1]-C[i]))*(-(C[i+1]-C[i])[1] > 0)); e = (C[i+1]-C[i])/np.hypot(*(C[i+1]-C[i])); words(m, txt, (C[i]+C[i+1])/2, e, np.array([e[1], -e[0]]), 18.55, 1.2)
    names = {n_: len(t) for n_, t in zip(m.name, m.T)}; print(names); S = [B.byid(i) for i in ('57499db7', 'ed305592', 'd98fb2b6', '19497b04', '10d34498', '06c119f2')]+[sail, ribbon]; U = shapely.union_all(S).buffer(1)
    card('yvr-station', 'YVR–Airport station', 487000, 5449000, 420, [k for k, v in OSM.items() if v.intersection(U).area > .6*v.area and k not in __import__('json').loads((ROOT/'landmarks/yvr-terminal/landmark.json').read_text())['replaces']], covers=plan(m), exits=[out]); called(m, metal='steel', ribbed='metal').write('yvr-station', TILE)
if __name__ == '__main__': station()
