"""The airport's own layer: aircraft, vehicles, masts and lights as points; paint, light piers and fences as small meshes.
usage: python -m pipeline.airport.pack SRC      (first: field SRC, and once planes and models)
-> tiles/planes/SRC.bin (what stands), tiles/airlights/SRC.bin, tiles/airfield/ (GLB per 500 m leaf: 'paint' and 'soft' lie on the ground, 'solid' stands)"""
import sys, numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely import LineString, Point, Polygon
from scipy.ndimage import label, find_objects, binary_closing
from pipeline.common import parts, tiles
from pipeline.common.scan import read
from pipeline.common.ground import height
from pipeline.common.grid import WORK, SRC, LEAF, OUT, parse, leaves, world
from pipeline.airport.field import RUNWAYS, TAXI, osm, paint, holds, zone
from pipeline.airport.models import NAMES, LENGTH
from pipeline.airport.planes import KIND
REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('head', '<u2'), ('long', 'u1'), ('wide', 'u1'), ('kind', 'u1'), ('look', 'u1')])
LAMP = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('kind', 'u1'), ('head', 'u1')])
LIGHTS = 'edge centre threshold taxi green approach amber flood papi red'.split(); U, V = 40, 200       # units per metre: flat, up
CROWD = dict(zip('narrow wide prop jet light float'.split(), (((0, 34), (1, 24), (2, 20), (3, 8), (4, 7), (5, 7)), ((0, 20), (4, 14), (6, 14), (7, 14), (8, 14), (9, 12), (5, 12)), ((0, 40), (1, 40), (3, 20)), ((10, 60), (11, 40)), ((10, 40), (11, 30), (12, 30)), ((13, 60), (12, 40)))))   # look -> share
def seeded(x, y, k=0): return np.random.default_rng([int(x*10) % 2**31, int(y*10) % 2**31, k])

def silhouettes(P):
    out = []
    for p in P.itertuples():
        L, S = KIND[p.kind][:2]; L, S = L*p.long, S*p.wide; t = np.radians(p.heading); d = np.array([np.sin(t), np.cos(t)]); n = np.array([d[1], -d[0]]); c = np.array([p.x, p.y])
        out += [LineString([c-d*L/2, c+d*L/2]).buffer(KIND[p.kind][2]+1.6), Polygon([c+d*L*.24, c-d*L*.1+n*(S/2+1), c-d*L*.18+n*(S/2+1), c-d*L*.12, c-d*L*.18-n*(S/2+1), c-d*L*.1-n*(S/2+1)])]
    return shapely.union_all(out) if out else Polygon()
def standing(src, P):
    """Vehicles and carts between the gates, and floodlight masts: every small thing the scan saw on an apron. -> [(kind, x, y, heading, long, wide)]"""
    e0, n0 = parse(src); lines, aprons, field, houses = osm(); box = shapely.box(e0, n0, e0+SRC, n0+SRC); near = shapely.union_all(shapely.buffer(aprons, 22)).intersection(box)
    if near.is_empty: return []
    out = []; S = silhouettes(P); R = .5; M = int(SRC/R); free = near.difference(houses.buffer(1.2)).difference(S).difference(shapely.union_all([r.rect(0, r.L, -r.half, r.half) for r in RUNWAYS])); shapely.prepare(free)
    p = read(src); G = height(src); g = np.zeros(len(p.x)); step = 400000
    for a in range(0, len(g), step): g[a:a+step] = G(p.x[a:a+step], p.y[a:a+step])
    h = p.z-g; tall = h > 13; q = np.c_[p.x[tall], p.y[tall], h[tall]]; inside = shapely.contains_xy(near.difference(houses.buffer(4)), q[:, 0], q[:, 1]) if len(q) else np.zeros(0, bool); q = q[inside]
    while len(q):                                        # masts: a few returns, high up, close together
        c = q[q[:, 2].argmax()]; k = np.hypot(q[:, 0]-c[0], q[:, 1]-c[1]) < 6; b = q[k]
        if np.ptp(b[:, :2], 0).max() < 6 and 13 < c[2] < 45: w = b[b[:, 2] > c[2]-2]; m = w[:, :2].mean(0); v = w[:, :2]-m; d = np.linalg.svd(v, full_matrices=False)[2][0] if len(w) > 2 else np.array([1, 0]); out.append(('mast', *m, np.degrees(np.arctan2(-d[1], d[0])) % 360, c[2]/20.35, 1.))
        q = q[~(np.hypot(q[:, 0]-c[0], q[:, 1]-c[1]) < 14)]
    k = (h > .8) & (h < 5.2); x, y, z = p.x[k], p.y[k], h[k]; k = shapely.contains_xy(free, x, y); x, y, z = x[k], y[k], z[k]
    if not len(x): return out
    i, j = ((y-n0)/R).astype(int).clip(0, M-1), ((x-e0)/R).astype(int).clip(0, M-1); H = np.zeros((M, M), 'f4'); np.maximum.at(H, (i, j), z); lab, _ = label(binary_closing(H > 0, np.ones((2, 2)))|(H > 0), np.ones((3, 3)))
    for n, sl in enumerate(find_objects(lab), 1):
        m = lab[sl] == n; a = m.sum()*R*R
        if a < 1.5 or a > 900: continue
        ii, jj = np.nonzero(m); pts = np.c_[e0+(jj+sl[1].start+.5)*R, n0+(ii+sl[0].start+.5)*R]; top = np.percentile(H[sl][m], 90); rect = shapely.minimum_rotated_rectangle(shapely.multipoints(pts).buffer(.25))
        if rect.geom_type != 'Polygon': continue
        c = np.array(rect.exterior.coords); s1, s2 = c[1]-c[0], c[2]-c[1]; l1, l2 = np.hypot(*s1), np.hypot(*s2); d, L, W = (s1/l1, l1, l2) if l1 > l2 else (s2/l2, l2, l1); mid = np.array(rect.centroid.coords[0]); rng = seeded(*mid); u = rng.random(); hd = np.degrees(np.arctan2(d[0], d[1]))+180*(rng.random() < .5); full = a/max(L*W, .1)
        put = lambda k, c=mid, hd=hd, l=1., w=1.: out.append((k, c[0], c[1], hd % 360, l, w))
        if L < 14 and W < 3.9:
            if L < 2: put('cart' if u < .6 else 'tug')
            elif top > 2.2 and 5.2 < L < 7.2 and full > .7: put('container')
            elif L < 4.4: put('pallet' if W > 1.9 and top > 1.3 else ('tug' if u < .5 else 'cart'))
            elif L < 6.6: put('van' if top > 1.7 and W > 1.4 else 'loader' if u < .5 else 'tug')
            elif L < 9: put('catering' if top > 2.9 else 'loader' if top < 2.6 and u < .7 else 'stairs')
            else: put('fueler' if top < 3.4 else 'bus')
        elif full > .28:                                # a park of carts, containers or trucks: rows of them
            n2 = np.array([-d[1], d[0]]); kind = 'container' if top > 2.2 else 'pallet' if u < .4 else 'cart'; pl, pw = {'container': (6.8, 3.1), 'pallet': (4.2, 3.3), 'cart': (4.1, 2.3)}[kind]; Q = pts-mid; cell = np.floor(np.c_[Q@d/pl, Q@n2/pw]).astype(int); cells, cnt = np.unique(cell, axis=0, return_counts=True)
            for (a_, b_), c_ in zip(cells, cnt):
                if c_*R*R > .42*pl*pw: put(kind, mid+d*(a_+.5)*pl+n2*(b_+.5)*pw, np.degrees(np.arctan2(d[0], d[1])))
    return out
DOCKED = [(487742, 5447138, 268), (487724, 5447131, 262), (487706, 5447137, 274), (487688, 5447130, 268), (487592, 5447150, 185), (487570, 5447152, 355)]     # invented: float planes at the seaplane docks
SOCKS = [(0, 470, -75), (0, 2960, 78), (1, 520, 90), (1, 2600, -88), (2, 560, 82)]                             # windsocks: runway, metres along it, metres beside it (invented places, as the rules ask)

def things(src):
    e0, n0 = parse(src); own = lambda x, y: e0 <= x < e0+SRC and n0 <= y < n0+SRC; P = pd.read_parquet(WORK/'K2/planes.parquet'); near = P[(P.x > e0-60) & (P.x < e0+SRC+60) & (P.y > n0-60) & (P.y < n0+SRC+60)]; G = height(src); rows = []
    for p in near.itertuples():
        if not own(p.x, p.y): continue
        w, s = zip(*CROWD[p.kind]); rows.append((p.kind, p.x, p.y, p.heading, p.long, p.wide, int(seeded(p.x, p.y).choice(w, p=np.array(s)/sum(s))), None))
    rows += [(k, x, y, h, l, w, int(seeded(x, y, 1).integers(0, 14)), None) for k, x, y, h, l, w in standing(src, near) if own(x, y)]
    rows += [('float', x, y, h, 1., 1., 13 if x % 4 else 12, .05) for x, y, h in DOCKED if own(x, y)]
    for r, u, v in SOCKS: x, y = RUNWAYS[r].at(u, v); rows += [('windsock', x, y, 100, 1., 1., 0, None)] if own(x, y) else []
    A = np.zeros(len(rows), REC); xw, _, zw = parts.corner(src)
    if len(rows):
        X = np.array([r[1:3] for r in rows]); g = np.maximum(G(X[:, 0], X[:, 1]), .45); g = np.array([z if r[7] is None else r[7] for z, r in zip(g, rows)])
        A['x'], A['z'], A['y'] = ((X[:, 0]-e0)*U).round().clip(0, 65535), ((n0+SRC-X[:, 1])*U).round().clip(0, 65535), ((g+10)*V).round(); A['head'] = np.round(np.array([r[3] for r in rows])/360*65536).astype(int) % 65536
        A['long'], A['wide'] = [np.round(np.array([r[k] for r in rows])*100).clip(1, 255) for k in (4, 5)]; A['kind'], A['look'] = [NAMES.index(r[0]) for r in rows], [r[6] for r in rows]
    return A
def lights(src):
    """Runway, taxiway and approach lights: [(kind, e, n, height over ground or None = height above the sea, heading)]"""
    e0, n0 = parse(src); lines = osm()[0]; L = []; add = lambda k, pts, up=.35, hd=0: L.extend((k, x, y, up, hd) for x, y in np.atleast_2d(pts))
    for r, R in enumerate(RUNWAYS):
        t0, t1 = R.thr; hd = np.degrees(np.arctan2(R.t[0], R.t[1])) % 360
        for s in (-1, 1): add('edge', R.at(np.arange(t0, t1+1, 60), s*(R.half+.5)))
        if r < 2: add('centre', R.at(np.arange(t0+15, t1, 15), .6), .05)
        for T, d, h in ((t0, 1, hd), (t1, -1, hd+180)):
            add('threshold', R.at(T-d*1.5, np.arange(-30, 30.1, 3)), .3, h % 360)
            for k in range(4): add('papi', R.at(T+d*330, d*(R.half+14+k*8)), .6, h % 360)
            if r > 1: continue
            for u in np.arange(30, 901, 30):
                for s in (-1, 1): add('centre', R.at(T+d*u, s*np.array([9.5, 11, 12.5])), .05)
            for u in np.arange(30, 721, 30):             # approach: a bar of five every 30 m, a wide one at 300 m; on land and on the piers at the height of the runway
                q = R.at(T-d*u, np.arange(-2, 2.1, 1)); add('approach', q, ('sea', 5.6 if r == 1 and d > 0 else 4.4) if R.at(T-d*u, 0)[0] < 485180 else 1.2, h % 360)
                if u == 300: add('approach', R.at(T-d*u, np.r_[np.arange(-15, -3, 1.5), np.arange(4.5, 15.1, 1.5)]), 1.2 if R.at(T-d*u, 0)[0] > 485180 else ('sea', 5.6 if r else 4.4), h % 360)
                if u < 300: [add('threshold', R.at(T-d*u, s*np.array([10, 11.5, 13])), .5, (h+180) % 360) for s in (-1, 1) if R.at(T-d*u, 0)[0] > 485180]
    runs = shapely.union_all([r.rect(-5, r.L+5, -31, 31) for r in RUNWAYS]); ap = shapely.union_all(osm()[1]).buffer(5); core = shapely.union_all(shapely.buffer(lines, TAXI+1.2)).buffer(16).buffer(-16); edge = shapely.get_parts(core.boundary.difference(runs.buffer(2)).difference(ap))
    for g in edge:
        if g.length > 20: add('taxi', shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(8, g.length, 28))), .3)
    for l in lines: add('green', shapely.get_coordinates(shapely.line_interpolate_point(l, np.arange(7, l.length, 22))), .04)
    for c, t in holds(): n = np.array([-t[1], t[0]]); add('amber', [c+n*(TAXI+3), c-n*(TAXI+3)], .7); add('red', c+n*np.arange(-10, 10.1, 3)[:, None]+t*.3, .05)
    L = [l for l in L if e0 <= l[1] < e0+SRC and n0 <= l[2] < n0+SRC]
    A = np.zeros(len(L), LAMP)
    if L:
        X = np.array([l[1:3] for l in L]); g = np.maximum(height(src)(X[:, 0], X[:, 1]), .45); y = np.array([l[3][1] if isinstance(l[3], tuple) else z+l[3] for z, l in zip(g, L)]); A['x'], A['z'], A['y'] = ((X[:, 0]-e0)*U).round().clip(0, 65535), ((n0+SRC-X[:, 1])*U).round().clip(0, 65535), ((y+10)*V).round()
        A['kind'] = [LIGHTS.index(l[0]) for l in L]; A['head'] = [round(l[4]/360*256) % 256 for l in L]
    return A

# ---------------- meshes
WHITE, YELLOW, STEEL, ORANGE, WOOD, CONCRETE, BLACK = (226, 226, 220), (222, 168, 32), (138, 143, 146), (206, 84, 32), (104, 92, 78), (158, 155, 148), (24, 24, 25)
class Tris:
    def __init__(s): s.P, s.C = [], []
    def add(s, T, col, a=255):
        """T: (n, 3, 3) map coordinates."""
        T = np.asarray(T, float).reshape(-1, 3, 3)
        if len(T): s.P.append(T); s.C.append(np.broadcast_to(np.asarray(a).reshape(-1, 1) if np.ndim(a) == 1 else np.full((1, 1), a), (len(T)*3, 1)) if np.ndim(a) == 1 else np.full((len(T)*3, 1), a)); s.C[-1] = np.c_[np.tile(255*(np.array(col)/255.)**2.2, (len(T)*3, 1)), s.C[-1]]
    def quad(s, a, b, c, d, col, both=False): T = [(a, b, c), (a, c, d)]; s.add(T, col); both and s.add([(c, b, a), (d, c, a)], col)
    def box(s, c, t, hu, hv, z0, z1, col):
        t = np.asarray(t, float); n = np.array([-t[1], t[0]]); Q = [np.asarray(c)[:2]+t*a*hu+n*b*hv for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; at = lambda q, z: (*q, z)
        for p, q in zip(Q, Q[1:]+Q[:1]): s.quad(at(p, z0), at(q, z0), at(q, z1), at(p, z1), col)
        s.quad(*[at(q, z1) for q in Q], col); s.quad(*[at(q, z0) for q in Q[::-1]], col)
    def bar(s, a, b, r, col):
        """A slanting square bar."""
        a, b = np.asarray(a, float), np.asarray(b, float); w = b-a; w /= max(np.linalg.norm(w), 1e-9); x = np.cross(w, (0, 0, 1) if abs(w[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x); D = [x*r, y*r, -x*r, -y*r]
        for p, q in zip(D, D[1:]+D[:1]): s.quad(a+p, b+p, b+q, a+q, col)
    def prim(s, name, box, flat=False):
        if not s.P: return None
        P, C = np.concatenate(s.P), np.concatenate(s.C); c = P.mean(1); e0, n0 = parse(name); k = (c[:, 0] >= e0) & (c[:, 0] < e0+LEAF) & (c[:, 1] >= n0) & (c[:, 1] < n0+LEAF)
        if not k.any(): return None
        P, C = P[k], C.reshape(-1, 3, 4)[k]; f = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0]); f /= np.maximum(np.linalg.norm(f, axis=1), 1e-9)[:, None]
        if flat: P = np.where((f[:, 2] < 0)[:, None, None], P[:, ::-1], P); f = np.tile((0., 0, 1), (len(P), 1))
        box.append((P.min((0, 1)), P.max((0, 1)))); W = np.c_[P[..., 0].ravel()-e0, P[..., 2].ravel(), n0-P[..., 1].ravel()]; N = np.repeat(np.c_[f[:, 0], f[:, 2], -f[:, 1]]*127, 3, 0).round()
        u, I = np.unique(np.c_[W.round(3), N, C.reshape(-1, 4).round()], axis=0, return_inverse=True); return {'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': u[:, 6:].astype('u1'), 'indices': I.ravel().astype('u4')}
def lay(H, polys, up, size=10.):
    """Polygons cut into pieces of at most `size` and laid on the ground -> triangles."""
    out = []; polys = np.array([p for g in polys for p in shapely.get_parts(g) if p.geom_type == 'Polygon' and p.area > .01], object)
    if not len(polys): return np.zeros((0, 3, 3))
    b = shapely.bounds(polys); lo = np.floor(b[:, :2]/size).astype(int); n = np.floor(b[:, 2:]/size).astype(int)-lo+1; c = n.prod(1); i = np.repeat(np.arange(len(polys)), c); k = np.arange(c.sum())-np.repeat(np.cumsum(c)-c, c); cell = (lo[i]+np.c_[k % n[i, 0], k//n[i, 0]])*size
    P = shapely.intersection(polys[i], shapely.box(cell[:, 0], cell[:, 1], cell[:, 0]+size, cell[:, 1]+size)); P = shapely.get_parts(P); P = P[(shapely.get_type_id(P) == 3) & (shapely.area(P) > .004)]; T = shapely.get_parts(shapely.constrained_delaunay_triangles(P)); X = shapely.get_coordinates(T).reshape(-1, 4, 2)[:, :3]
    return np.concatenate([X, (np.maximum(H(X[..., 0].ravel(), X[..., 1].ravel()), .45)+up).reshape(-1, 3, 1)], 2)
def ground_paint(src, H):
    e0, n0 = parse(src); q = shapely.box(e0, n0, e0+SRC, n0+SRC); M, S = Tris(), Tris(); P = pd.read_parquet(WORK/'K2/planes.parquet')
    for g, col in zip(paint(), (WHITE, YELLOW)):
        G = np.array([p for g_ in g for p in shapely.get_parts(g_)], object); G = shapely.intersection(G[shapely.intersects(G, q)], q); w = np.minimum(2*shapely.area(G)/np.maximum(shapely.length(G), .01), 2.5)     # how wide a stroke is: it fades when that is less than a pixel
        for lo, hi, a in ((0, .13, 10), (.13, .25, 18), (.25, .5, 32), (.5, .95, 80), (.95, 9, 250)): M.add(lay(H, G[(w >= lo) & (w < hi)], .03), col, a)
    for p in P[~P.kind.isin(['float', 'light'])].itertuples():             # lead-in line under each aircraft, and the red line vehicles keep behind
        L, Sp = KIND[p.kind][:2]; t = np.radians(p.heading); d = np.array([np.sin(t), np.cos(t)]); n = np.array([d[1], -d[0]]); c = np.array([p.x, p.y]); a = LineString([c-d*(L/2+14), c+d*L*.42])
        if not a.intersects(q) or not any(x.buffer(4).contains(Point(c)) for x in osm()[1]): continue
        M.add(lay(H, [a.buffer(.12, cap_style='flat'), LineString([c+d*L*.42-n*1.2, c+d*L*.42+n*1.2]).buffer(.15, cap_style='flat')], .035), YELLOW, 24); w, l = Sp/2+4, L/2+4
        M.add(lay(H, [LineString([c+d*l*.55-n*w, c+d*l-n*5, c+d*l+n*5, c+d*l*.55+n*w, c-d*l*.8+n*w]).buffer(.1, cap_style='flat', join_style='mitre'), LineString([c+d*l*.55-n*w, c-d*l*.8-n*w]).buffer(.1, cap_style='flat')], .034), (186, 44, 36), 20)
    # rubber where wheels touch down, heaviest 300 to 700 m past each threshold
    for r, (R, both) in enumerate(zip(RUNWAYS, ((1, .8), (.8, 1), (.35, .35)))):
        for (T, d), s in zip(((R.thr[0], 1), (R.thr[1], -1)), both):
            u = np.arange(40, 1501, 20.); f = np.interp(u, [40, 260, 420, 700, 1100, 1500], [0, .75, 1, .8, .35, 0])*s
            for v0, v1, a0, a1 in ((-11, -7.5, 0, .55), (-7.5, -3.5, .55, .62), (-3.5, 0, .62, .34), (0, 3.5, .34, .62), (3.5, 7.5, .62, .55), (7.5, 11, .55, 0)):
                a, b, c, e = R.at(T+d*u[:-1], v0), R.at(T+d*u[1:], v0), R.at(T+d*u[1:], v1), R.at(T+d*u[:-1], v1); A = np.stack([f[:-1]*a0, f[1:]*a0, f[1:]*a1, f[:-1]*a1], 1)*255; X = np.stack([a, b, c, e], 1); k = (X[:, :, 0].mean(1) > e0-5) & (X[:, :, 0].mean(1) < e0+SRC+5) & (X[:, :, 1].mean(1) > n0-5) & (X[:, :, 1].mean(1) < n0+SRC+5); X, A = X[k], A[k]
                if len(X): z = H(X[..., 0].ravel(), X[..., 1].ravel()).reshape(-1, 4)+.02; X = np.concatenate([X, z[..., None]], 2); S.P.append(np.concatenate([X[:, [0, 1, 2]], X[:, [0, 2, 3]]])); S.C.append(np.c_[np.zeros((len(X)*6, 3))+2, np.concatenate([A[:, [0, 1, 2]], A[:, [0, 2, 3]]]).ravel()])
    return M, S
def solid(src, H):
    """Light piers and masts of the approaches, localizer aerials, blast fences, engine test pen, perimeter fence."""
    S = Tris(); e0, n0 = parse(src); g = lambda x, y: float(np.maximum(H([x], [y])[0], .45)); own = shapely.box(e0-40, n0-40, e0+SRC+40, n0+SRC+40)
    for r, R in enumerate(RUNWAYS[:2]):
        for T, d in ((R.thr[0], 1), (R.thr[1], -1)):
            for u in np.arange(30, 721, 30):
                c = R.at(T-d*u, 0)
                if not own.contains(Point(c)): continue
                sea = c[0] < 485180; top = (5.6 if r else 4.4)-.25 if sea else g(*c)+1.0; w = 15.5 if u == 300 else 2.4
                if not (0 <= T-d*u <= R.L): S.box(c, R.t, .06, w, top-.08, top, ORANGE); [S.box(R.at(T-d*u, v), R.t, .05, .05, top-1.2 if sea else g(*c)-.2, top, ORANGE) for v in np.arange(-w+.4, w, 3)]
    if own.intersects(shapely.box(484500, 5450250, 485200, 5450480)):          # the pier west of 08L, as scanned: walkway, piles, side arms
        A = np.array([(484642, 5450418), (485003, 5450356), (485056, 5450362), (485147, 5450345)], float); z = 4.6
        for a, b in zip(A[:-1], A[1:]):
            L = np.hypot(*(b-a)); t = (b-a)/L; S.box((a+b)/2, t, L/2, 1.6, z-.45, z, WOOD); n = np.array([-t[1], t[0]])
            for s in (-1, 1): S.box((a+b)/2+n*s*1.5, t, L/2, .04, z+1.0, z+1.08, STEEL); S.box((a+b)/2+n*s*1.5, t, L/2, .03, z+.5, z+.56, STEEL)
            for u in np.arange(0, L, 7.5):
                for s in (-1, 1): S.box(a+t*u+n*s*1.3, t, .2, .2, -4, z-.4, WOOD); S.box(a+t*u+n*s*1.5, t, .04, .04, z, z+1.08, STEEL)
        S.box((484647, 5450413), R.t, 8, 6, z-.45, z, WOOD); [S.box((484647+a, 5450413+b), R.t, .25, .25, -4, z-.4, WOOD) for a in (-6, 0, 6) for b in (-4, 4)]
        for u in np.arange(210, 721, 30):
            c = R.at(R.thr[0]-u, 0); k = np.argmin(np.hypot(*(np.linspace(A[0], A[1], 400)-c).T)) if c[0] < 485003 else None; e = np.linspace(A[0], A[1], 400)[k] if k is not None else np.array([c[0]+1.5, 5450362-(c[0]-485056)*.187 if c[0] > 485056 else 5450358]); m = R.at(R.thr[0]-u, -16 if u == 300 else -3)
            v = m-e; l = np.hypot(*v)
            if l > 3: S.box((e+m)/2, v/l, l/2, .9, z-.35, z, WOOD); [S.box(e+v*f, v/l, .18, .18, -4, z-.3, WOOD) for f in (.5, .97)]
    for (x, y), (x2, y2), h in (((485180, 5450341), (485173, 5450302), 2.6), ((484510, 5448693), (484502, 5448651), 3.), ((488774, 5447942), (488767, 5447903), 3.), ((489034, 5449667), (489024, 5449615), 3.)):       # localizer aerials
        a, b = np.array([x, y], float), np.array([x2, y2], float); t = (b-a)/np.hypot(*(b-a)); L = np.hypot(*(b-a))
        if own.contains(Point((a+b)/2)):
            z = max(g(*((a+b)/2)), 1.2); S.box((a+b)/2, t, L/2, .08, z+h-.6, z+h-.45, ORANGE)
            for u in np.linspace(0, L, 14): c = a+t*u; S.box(c, t, .06, .06, z-.3, z+h, ORANGE); S.box(c, t, .05, 1.3, z+h-.1, z+h, (225, 225, 220)); [S.box(c+np.array([-t[1], t[0]])*w, t, .5, .03, z+h-.06, z+h-.02, (225, 225, 220)) for w in (-1.1, -.5, .1, .7, 1.25)]
    walls = [([(487352, 5447544), (487357, 5447601)], 12), ([(487357, 5447601), (487394, 5447603), (487431, 5447600)], 11), ([(487352, 5447544), (487388, 5447537), (487425, 5447533)], 13), ([(484893, 5448893), (484931, 5448886), (484941, 5448894), (484955, 5448879), (484992, 5448872)], 4.)]     # engine test pen; blast fence of the run-up area
    for line, h in walls:
        if not own.contains(Point(line[0])): continue
        for a, b in zip(line[:-1], line[1:]):
            a, b = np.array(a, float), np.array(b, float); t = (b-a)/np.hypot(*(b-a)); L = np.hypot(*(b-a)); z = g(*((a+b)/2)); S.box((a+b)/2, t, L/2, .35, z-.5, z+h, (196, 199, 200) if h > 5 else STEEL); n = np.array([-t[1], t[0]])
            for u in np.arange(2, L, 6): S.box(a+t*u, t, .15, .75, z-.5, z+h+.3, STEEL)
    # perimeter fence: posts, wires and three strands on top, along the edge of the airfield
    F = osm()[2].exterior.simplify(1).intersection(own.buffer(-40)); mesh = Tris()
    for l in shapely.get_parts(shapely.line_merge(F) if F.geom_type != 'LineString' else F):
        d = np.arange(0, l.length, 3.); X = shapely.get_coordinates(shapely.line_interpolate_point(l, d)); 
        if len(X) < 2: continue
        Z = np.maximum(H(X[:, 0], X[:, 1]), .45)
        for a, b, za, zb in zip(X[:-1], X[1:], Z[:-1], Z[1:]):
            if max(za, zb) < .6 or abs(za-zb) > 1.5: continue
            t = (b-a)/max(np.hypot(*(b-a)), .01); S.box(a, t, .035, .035, za-.2, za+2.75, STEEL)
            for up in (2.4, 2.72): S.quad((*a, za+up), (*b, zb+up), (*b, zb+up+.035), (*a, za+up+.035), STEEL, True)
            mesh.quad((*a, za), (*b, zb), (*b, zb+2.4), (*a, za+2.4), STEEL, True)
    return S, mesh
def field_tiles(src):
    H = height(src)
    def build(tmp):
        M, soft = ground_paint(src, H); S, wire = solid(src, H); nodes = []
        for l in leaves(src):
            box, prims, names = [], [], []
            for nm, t, fl in (('paint', M, True), ('soft', soft, True), ('solid', S, False), ('wire', wire, False)):
                q = t.prim(l, box, fl)
                if q: prims.append({**q, 'material': len(names)}); names.append(nm)
            if not prims: continue
            tiles.glb(tmp/f'0/{l}.glb', prims, l, names); lo, hi = np.min([b[0] for b in box], 0), np.max([b[1] for b in box], 0); a, b = world(*lo), world(*hi); nodes.append(tiles.within(tiles.node(np.minimum(a, b), np.maximum(a, b), 0, f'0/{l}.glb'), 7000))
        if not nodes: return None
        c = np.array([n['boundingVolume']['box'] for n in nodes]); lo, hi = (c[:, :3]-c[:, [3, 7, 11]]).min(0), (c[:, :3]+c[:, [3, 7, 11]]).max(0); return tiles.node(lo, hi, 7000/130, None, nodes, 'ADD')
    return tiles.publish('airfield', src, build)
if __name__ == '__main__':
    src = sys.argv[1]; e0, n0 = parse(src); here = shapely.box(e0, n0, e0+SRC, n0+SRC).buffer(700).intersects(osm()[2])
    A, L = (things(src), lights(src)) if here else (np.zeros(0, REC), np.zeros(0, LAMP))
    a = parts.publish('planes', src, A, {'unit': U, 'up': V, 'kinds': NAMES}); b = parts.publish('airlights', src, L, {'unit': U, 'up': V, 'kinds': LIGHTS}); c = field_tiles(src) if here else 0
    print(src, len(A), 'things', {NAMES[k]: int(n) for k, n in zip(*np.unique(A['kind'], return_counts=True))}, len(L), 'lights;', a, b, c, 'bytes')
