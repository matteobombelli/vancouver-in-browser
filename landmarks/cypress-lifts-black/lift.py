"""Chair lifts for the two folders of Cypress Mountain: line and pylons from OpenStreetMap, arm heights and the middle of the ropes from the 2022 scan (drawn ground where the scan has none)."""
import sys, pathlib, numpy as np, geopandas as gpd, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
from pipeline.common.scan import read
GALV, DARK, SEAT, FRAME, ROPE, HOOD, HOOD2, CONC, GLASS = (150, 155, 158), (84, 88, 92), (40, 44, 50), (118, 123, 127), (70, 72, 74), (222, 224, 224), (52, 78, 112), (150, 148, 142), (52, 64, 72)
MATS = (('steel', .5, .4, None), ('plain', .75, 0, None), ('cast', .9, 0, None), ('glass', .1, .4, None))
OSM = gpd.read_parquet(ROOT/'data/work/vec/osm_infrastructure.parquet', columns=['class', 'name', 'geometry'], bbox=(484000, 5470000, 487000, 5474000))

def box(m, F, a, b, c, col, mat, bottom=True):
    """A box in the frame F(along, right, up): a, b, c = its spans."""
    P = [F(x, y, z) for z in c for x, y in ((a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1]))]; o = np.mean(P, 0)
    for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)) + (((3, 2, 1, 0),) if bottom else ()): K = [P[i] for i in q]; m.quad(*K, col, mat, np.mean(K, 0)-o)

class Lift:
    def __init__(l, m, name, gauge, seats, spacing, base, top, start=0., new=False):
        """gauge: half the distance between the two ropes. base, top: (kind, from, to) of the two stations, along the line from its mapped ends; kind 'hood' (the chairs leave the rope) or 'wheel'. new: not in the scan yet."""
        l.m, l.g, l.seats = m, gauge, seats; q = OSM[(OSM['class'] == 'chair_lift') & (OSM.name == name)].geometry.iloc[0]; c = shapely.get_coordinates(q); l.A = c[0]; l.L = float(np.hypot(*(c[-1]-c[0]))); l.d = (c[-1]-c[0])/l.L; l.n = np.array([l.d[1], -l.d[0]])
        T = OSM[(OSM['class'] == 'pylon') & (OSM.distance(q) < 4)]; S = np.sort((shapely.get_coordinates(T.geometry)-l.A)@l.d); S = S[(S > 6) & (S < l.L-5)]
        p = read(q.buffer(12).bounds); r = np.c_[p.x, p.y]-l.A; s, v = r@l.d, r@l.n; rows = []
        for a in S:
            G = ground(*l.xy(a)); k = (abs(s-a) < 2.5) & (abs(v) < 4.3) & (p.z > G+3.4) & (p.z < G+20); H, E = np.histogram(p.z[k], np.arange(G+3, G+20.5, .5)); w = [i for i in range(len(H)) if H[i] > 3 and np.ptp(v[k][(p.z[k] >= E[i]) & (p.z[k] < E[i]+.5)]) > 3.2]
            i = max(w, key=lambda i: H[i]+(H[i+1] if i+1 < len(H) else 0)) if w and not new else None; j = None if i is None else (p.z[k] > E[i]-.3) & (p.z[k] < E[i]+.8); rows.append((a, None, None) if i is None else (a, float(np.median(p.z[k][j]))-G, float((v[k][j].min()+v[k][j].max())/2)))
        ok = [r for r in rows if r[1]]; l.seen = f'{len(ok)} of {len(rows)} pylons measured'
        k = np.polyfit([r[0] for r in ok], [r[2] for r in ok], 1) if len(ok) > 3 else (0., 0.); l.c = lambda a: float(np.polyval(k, a))
        l.base, l.top = base, top; h = lambda q: 5. if q[0] == 'hood' else 3.7
        N = [(base[2], ground(*l.xy(base[2]))+h(base))]+[[a, ground(*l.xy(a))+(b or 9.)] for a, b, _ in rows]+[(l.L+top[1], ground(*l.xy(l.L+top[1]))+h(top))]
        for _ in range(12):                                                                            # pylons the scan does not know grow until a chair clears the snow everywhere
            low = [(i, t) for i in range(len(N)-1) for t in (.25, .5, .75) if l.rope(N, i, t)[1] < ground(*l.xy(l.rope(N, i, t)[0]))+6.5]
            for i, _ in low:
                for j in (i, i+1):
                    if 0 < j < len(N)-1 and rows[j-1][1] is None: N[j][1] += .8
            if not low: break
        l.N = N; l.build(rows, spacing, start)
    def xy(l, s, v=0.): return l.A+l.d*s+l.n*v
    def at(l, s, v, z): return np.array([*l.xy(s, l.c(s)+v), z])
    def rope(l, N, i, t): (a, x), (b, y) = N[i], N[i+1]; return a+(b-a)*t, x+(y-x)*t-(b-a)**2/5200*4*t*(1-t)
    def height(l, s): i = int(np.clip(np.searchsorted([n[0] for n in l.N], s)-1, 0, len(l.N)-2)); a, b = l.N[i][0], l.N[i+1][0]; return l.rope(l.N, i, (s-a)/(b-a))[1]
    def build(l, rows, spacing, start):
        m = l.m
        for i in range(len(l.N)-1):
            k = max(2, round((l.N[i+1][0]-l.N[i][0])/22)); Q = [l.rope(l.N, i, t) for t in np.linspace(0, 1, k+1)]
            for (a, x), (b, y) in zip(Q[:-1], Q[1:]):
                for v in (-l.g, l.g): m.tube(l.at(a, v, x), l.at(b, v, y), .035, .035, ROPE, 'steel', 3)
        for (a, z), (_, h, _) in zip(l.N[1:-1], rows): l.pylon(a, z)
        s0, s1 = l.N[0][0], l.N[-1][0]; n = int((s1-s0)/spacing); S = [N[0] for N in l.N[1:-1]]
        for side in (-1, 1):
            for i in range(n):
                s = s0+3+(i+start+(.5 if side > 0 else 0))*spacing
                if s < s1-3 and min(abs(s-a) for a in S) > .8: l.chair(s, side)
        l.station(l.base, 0., 1); l.station(l.top, l.L, -1)
    def pylon(l, a, z):
        m = l.m; g = ground(*l.xy(a, l.c(a))); slope = (l.height(a+4)-l.height(a-4))/8; P = lambda s, v, h: l.at(a+s, v, h); F = lambda s, v, h: l.at(a+s, v, z+h+s*slope)
        box(m, lambda s, v, h: P(s, v, h), (-.8, .8), (-.8, .8), (g-1.2, g+.35), CONC, 'cast', False); m.tube(P(0, 0, g+.3), P(0, 0, z-.25), .36, .27, GALV, 'steel', 8); box(m, F, (-.17, .17), (-l.g-.35, l.g+.35), (-.42, -.1), GALV, 'steel')
        for v in (-l.g, l.g):
            box(m, F, (-1.5, 1.5), (v-.1, v+.1), (-.3, -.06), DARK, 'steel'); box(m, F, (-1.5, 1.5), (v+(.16 if v > 0 else -.55), v+(.55 if v > 0 else -.16)), (-.36, -.32), FRAME, 'steel')          # sheaves, and the grating to reach them
            m.tube(F(0, v*.72, -.15), F(0, v*.62, 1.45), .06, .06, GALV, 'steel', 4)
        m.tube(F(0, -l.g*1.02, 1.45), F(0, l.g*1.02, 1.45), .08, .08, GALV, 'steel', 4, True); m.tube(P(-.42, 0, g+1.6), P(-.32, 0, z-.4), .04, .04, FRAME, 'steel', 3)
    def chair(l, s, side):
        """Hanger, seat, back and the bar over the lap. Uphill chairs run on the right-hand rope of the line and look uphill."""
        m = l.m; z = l.height(s); v = side*l.g; f = side; w = .27*l.seats+.06; P = lambda a, b, h: l.at(s+a*f, v+b, z+h)
        m.tube(P(0, 0, .02), P(-.32, 0, -1.0), .045, .045, FRAME, 'steel', 3); m.tube(P(-.32, 0, -1.0), P(-.32, 0, -1.55), .045, .045, FRAME, 'steel', 3); m.tube(P(-.32, -w, -1.55), P(-.32, w, -1.55), .04, .04, FRAME, 'steel', 3)
        for b in (-w, w): m.tube(P(-.32, b, -1.55), P(-.3, b, -2.55), .035, .035, FRAME, 'steel', 3); m.tube(P(-.3, b, -2.55), P(.3, b, -2.5), .035, .035, FRAME, 'steel', 3)
        up = (*(l.d*f*.2), 1); B = [P(-.3, -w, -2.52), P(-.3, w, -2.52), P(.28, w, -2.48), P(.28, -w, -2.48)]; m.quad(*B, SEAT, 'plain', up); m.quad(*[q-(0, 0, .06) for q in B], SEAT, 'plain', (0, 0, -1))
        K = [P(-.33, -w, -2.42), P(-.33, w, -2.42), P(-.42, w, -1.95), P(-.42, -w, -1.95)]; m.quad(*K, SEAT, 'plain', (*(l.d*f), .2)); m.quad(*[q-np.array((*(l.d*f*.05), 0)) for q in K], SEAT, 'plain', (*(-l.d*f), -.2))
    def station(l, st, o, inward):
        kind, a, b = st; m = l.m; lo, hi = o+a, o+b; g = min(ground(*l.xy(s, l.c(s))) for s in (lo, (lo+hi)/2, hi)); G = ground(*l.xy((lo+hi)/2, l.c((lo+hi)/2))); w = l.g+1.3; P = lambda s, v, h: l.at(s, v, G+h)
        if kind == 'hood':                                                                               # a long shell on two legs, open below, the wheel hidden inside it
            ring = lambda s, k, h0, h1: [P(s, -w*k, h0), P(s, -w*k, h1-.9), P(s, -w*k*.72, h1), P(s, w*k*.72, h1), P(s, w*k, h1-.9), P(s, w*k, h0)]; T = np.linspace(lo, hi, 7); K = [.62, .92, 1, 1, 1, .92, .74]; H = [7.0, 7.6, 7.9, 7.9, 7.9, 7.6, 7.2]
            R = [ring(s, k, 4.7, h) for s, k, h in zip(T, K, H)]; c = P((lo+hi)/2, 0, 6)
            for p, q in zip(R[:-1], R[1:]):
                for i in range(6): j = (i+1) % 6; m.quad(p[i], q[i], q[j], p[j], HOOD if i in (1, 2, 3) else HOOD2 if i != 5 else DARK, 'plain', np.mean([p[i], q[i], q[j], p[j]], 0)-(*np.mean([p[0], q[0], p[5], q[5]], 0)[:2], c[2]))
                for i, t in ((0, -1), (4, 1)): z0, z1 = 5.5, 6.4; e = (*(l.n*t*.04), 0); A, B = (p[0], q[0]) if i == 0 else (p[5], q[5]); m.quad(*[np.array((*X[:2], G+h))+e for X, h in ((A, z0), (B, z0), (B, z1), (A, z1))], GLASS, 'glass', e)
            for r, t in ((R[0], -1), (R[-1], 1)): [m.tri(r[0], r[i], r[i+1], HOOD, 'plain', (*(l.d*t), 0)) for i in range(1, 5)]
            for s in (lo+(hi-lo)*.25, lo+(hi-lo)*.72): box(m, lambda x, v, h: l.at(s+x, v, h), (-.55, .55), (-.9, .9), (g-1, G+4.8), CONC, 'cast', False)
        else:                                                                                            # a wheel on a frame between two legs, the drive's cover over it
            z = G+3.7; s = o+(a+b)/2; C = lambda q, r, h: l.at(s+r*np.cos(q), r*np.sin(q), h); T = np.linspace(0, 2*np.pi, 17); r = l.g
            for p, q in zip(T[:-1], T[1:]): m.quad(C(p, r, z-.12), C(q, r, z-.12), C(q, r, z+.12), C(p, r, z+.12), DARK, 'steel', C((p+q)/2, 1, 0)-C(0, 0, 0)); m.quad(C(p, r, z+.12), C(q, r, z+.12), C(q, r*.86, z+.12), C(p, r*.86, z+.12), DARK, 'steel', (0, 0, 1)); m.quad(C(p, r, z-.12), C(q, r, z-.12), C(q, r*.86, z-.12), C(p, r*.86, z-.12), DARK, 'steel', (0, 0, -1))
            for q in T[:-1:4]: m.tube(l.at(s, 0, z), C(q, r*.9, z), .06, .06, DARK, 'steel', 4)
            box(m, lambda x, v, h: l.at(s+x, v, h), (-.5, .5), (-.5, .5), (g-1, z-.3), GALV, 'steel', False); box(m, lambda x, v, h: l.at(s+x, v, h), (lo-s, hi-s), (-.75, .75), (z+.25, z+1.25), HOOD, 'plain'); box(m, lambda x, v, h: l.at(s+x, v, h), (lo-s-.05, hi-s+.05), (-.8, .8), (z+1.25, z+1.4), HOOD2, 'plain')
            for x in (lo+.6, hi-.6): m.tube(l.at(x, 0, g-1), l.at(x, 0, z+.3), .16, .16, GALV, 'steel', 6)
    def plans(l):
        """Where the two stations stand, for "covers": the scan alone would make buildings of them."""
        return [[[round(float(c), 1) for c in l.xy(o+s, l.c(o)+v)] for s, v in ((a-1.5, -l.g-2), (b+1.5, -l.g-2), (b+1.5, l.g+2), (a-1.5, l.g+2))] for (_, a, b), o in ((l.base, 0.), (l.top, l.L))]
