"""Vancouver International Airport: the terminal with its piers, boarding bridges, control tower and hotel, the station, footbridges and the two parkades.
Outlines from the map, roofs, steps, skylights and bridges from the 2022 scan. Facades are made up from what kind of wall each edge is.
usage (from the repo root): .venv/bin/python landmarks/yvr-terminal/build.py [slug]"""
import sys, pathlib, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from kit import Mesh, ground, rail, card, lathe, plan, called, ROOT
from shapely import Polygon, LineString, Point, box
from scipy import ndimage as nd
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from pipeline.common.scan import read
E0, N0, E1, N1, R = 486440, 5448620, 487420, 5449660, .5; TILE = '486000_5448000'
MATS = [('glass', .12, .35, None), ('metal', .42, .4, None), ('cast', .9, 0, None), ('membrane', .92, 0, None), ('grass', 1, 0, None), ('lamp', .5, 0, (1.3, 1.2, 1.0)), ('asphalt', .95, 0, None), ('sidewalk', .92, 0, None), ('paint', .8, 0, None), ('ribbed', .55, .1, None), ('hall', .12, .35, (.2, .165, .11)), ('line', .12, .35, (.42, .36, .25))]; RIBS, HALL, LINE = 9, 10, 11      # the second metal is profiled sheet; two glasses of public halls lit all night: the hall, and brighter under its ceiling
GLASS, GREEN, FRAME, WHITE, PANEL, SOFFIT, CAST, DARK, ROOF, LOWROOF, DOOR = (52, 64, 72), (66, 84, 90), (186, 190, 192), (222, 224, 223), (176, 183, 187), (200, 200, 195), (158, 157, 152), (44, 47, 50), (172, 174, 172), (146, 149, 148), (92, 98, 102)

def surface():
    """Top of everything, every half metre."""
    W, H = int((E1-E0)/R), int((N1-N0)/R); p = read((E0, N0, E1, N1)); i = np.clip(((N1-p.y)/R).astype(int), 0, H-1); j = np.clip(((p.x-E0)/R).astype(int), 0, W-1); T = np.full((H, W), np.nan); o = np.argsort(p.z); T[i[o], j[o]] = p.z[o]
    return nd.median_filter(T[tuple(nd.distance_transform_edt(np.isnan(T), return_distances=False, return_indices=True))], 5)
T = surface(); H, W = T.shape; AF = from_origin(E0, N1, R, R)
def top(x, y, r=1.0, how=np.median): j, i, k = int((x-E0)/R), int((N1-y)/R), int(r/R); return float(how(T[i-k:i+k+1, j-k:j+k+1]))
def mask(g): return rasterize([g], (H, W), transform=AF).astype(bool)
def osm():
    out = {}
    for t in ('buildings', 'building_parts'): g = gpd.read_parquet(ROOT/f'data/work/vec/osm_{t}.parquet', columns=['id', 'geometry']); g = g.cx[E0:E1, N0:N1]; out |= dict(zip(g.id, shapely.force_2d(g.geometry.values)))
    return out
OSM = osm(); byid = lambda s: next(v for k, v in OSM.items() if k.startswith(s))

def terraces(outline, least=14):
    """Level pieces of the roof that together fill the outline: [(polygon, height)]."""
    M = mask(outline); g = nd.maximum_filter(T, 3)-nd.minimum_filter(T, 3); flat = (g < 1.0) & M; lab, n = nd.label(flat); size = np.bincount(lab.ravel(), minlength=n+1)*R*R; keep = size > least; keep[0] = False; lab[~keep[lab]] = 0
    L = lab[tuple(nd.distance_transform_edt(lab == 0, return_distances=False, return_indices=True))]; ids = np.unique(L[M]); hz = {k: np.median(T[(L == k) & flat]) for k in ids if k}; par = {k: k for k in hz}; L = np.where(nd.binary_dilation(M, iterations=5), L, 0)
    def find(k):
        while par[k] != k: k = par[k]
        return k
    for a, b in ((L[:, 1:], L[:, :-1]), (L[1:], L[:-1])):
        k = (a != b) & (a > 0) & (b > 0)
        for x, y in np.unique(np.sort(np.c_[a[k], b[k]], 1), axis=0):
            if x in hz and y in hz and abs(hz[x]-hz[y]) < .6: par[find(x)] = find(y)
    root = np.zeros(L.max()+1, int)
    for k in hz: root[k] = find(k)
    L = root[L]; hz = {k: float(np.median(T[(L == k) & flat])) for k in np.unique(L) if k}; P, K = [], []
    for s, v in shapes(L.astype('i4'), L > 0, 4, AF): P.append(shapely.geometry.shape(s)); K.append(int(v))
    out = []
    for p, k in zip(shapely.coverage_simplify(np.array(P, object), 1.5), K):
        for q in shapely.get_parts(shapely.make_valid(p).intersection(outline)):
            if q.geom_type == 'Polygon' and q.area > 6: out.append((q.simplify(.25), hz[k]))
    return out

def curtain(m, a, d, n, t0, t1, z0, z1, glass, bar, bay=3.6, rows=(), wide=.12, deep=.2, out=0., hall=True):
    """A glass wall with uprights of a V section and flat cross bars: few triangles, still deep when seen along the wall."""
    A = lambda t, o, z: (*(a+d*t+n*o), z); N = (*n, 0); c = z0+(z1-z0)*.72; k = max(1, int(round((t1-t0)/bay)))
    for u, v, k_ in ((z0, c, HALL), (c, z1, LINE)) if hall else ((z0, z1, 'glass'),): m.quad(A(t0, out, u), A(t1, out, u), A(t1, out, v), A(t0, out, v), glass, k_, N)
    for t in np.linspace(t0+wide/2, t1-wide/2, k+1):
        for s in (-1, 1): m.quad(A(t+s*wide/2, out, z0), A(t, out+deep, z0), A(t, out+deep, z1), A(t+s*wide/2, out, z1), bar, 'metal', (*(d*s+n*.3), 0))
    for z in rows: m.quad(A(t0, out+.06, z-.05), A(t1, out+.06, z-.05), A(t1, out+.06, z+.05), A(t0, out+.06, z+.05), bar, 'metal', N)
# plain letters out of strokes: height 1, width .62
FONT = {k: [np.array(l.split(), float).reshape(-1, 2) for l in v.split('|')] for k, v in {'A': '0 0 .32 1 .64 0|.11 .33 .53 .33', 'C': '.62 .82 .47 1 .15 1 0 .82 0 .18 .15 0 .47 0 .62 .18', 'D': '0 0 0 1 .4 1 .62 .78 .62 .22 .4 0 0 0', 'E': '.58 1 0 1 0 0 .58 0|0 .52 .5 .52', 'G': '.62 .82 .47 1 .15 1 0 .82 0 .18 .15 0 .47 0 .62 .18 .62 .48 .36 .48', 'I': '.1 0 .1 1', 'K': '0 0 0 1|.6 1 0 .42|.2 .6 .62 0', 'L': '0 1 0 0 .55 0', 'N': '0 0 0 1 .62 0 .62 1', 'O': '.15 0 0 .18 0 .82 .15 1 .47 1 .62 .82 .62 .18 .47 0 .15 0', 'P': '0 0 0 1 .45 1 .6 .88 .6 .62 .45 .5 0 .5', 'R': '0 0 0 1 .45 1 .6 .88 .6 .62 .45 .5 0 .5|.34 .5 .62 0', 'S': '.6 .84 .45 1 .15 1 0 .86 0 .64 .12 .54 .48 .46 .6 .36 .6 .14 .45 0 .15 0 0 .16', 'T': '0 1 .64 1|.32 1 .32 0', 'U': '0 1 0 .2 .15 0 .47 0 .62 .2 .62 1', 'V': '0 1 .32 0 .64 1', 'Y': '0 1 .32 .5 .64 1|.32 .5 .32 0', '.': '.05 0 .05 .1'}.items()}
def wide(text, size): return sum(.45 if c == ' ' else .4 if c in 'I.' else .84 for c in text)*size
def words(m, text, at, d, n, z, size, col=(240, 240, 236), mat='lamp', out=.14):      # off the wall by more than two steps of 6 cm, the grain of so long a model's file, or parts of the letters sink into it
    """Capital letters centred on a wall point `at` (map), reading along d, facing n."""
    x = -wide(text, size)/2+.1*size; w = .085*size; d = np.array([-n[1], n[0]]);      # whatever way the wall runs, it reads from left to right
    P = lambda u, v: (*(at+d*u+n*out), z+v)
    for c in text:
        for l in FONT.get(c, ()):
            for p, q in zip(l[:-1], l[1:]): t = (q-p)/np.hypot(*(q-p)); o = np.array([-t[1], t[0]])*w; p, q = p*size-t*w*.8, q*size+t*w*.8; m.quad(*[P(x+u, v) for u, v in (p-o, q-o, q+o, p+o)], col, mat, (*n, 0))
        x += (.45 if c == ' ' else .4 if c in 'I.' else .84)*size

# where cars and people arrive: glass from floor to roof there
LAND = Polygon([(486846, 5448868), (486866, 5449087), (487010, 5449141), (487262, 5449092), (487330, 5449080), (487330, 5448868)]).buffer(1)
def eaves(z): return 1.3 if z > 16 else .5
def facade(m, a, d, n, L, foot, z, low, rng):
    """One stretch of wall from foot to z. low: it stands on the ground."""
    N = (*n, 0); A = lambda t, h, o=0.: (*(a+d*t+n*o), h); mid = a+d*L/2; land = LAND.contains(Point(mid+n*5)); band = 1.0 if z-foot > 3 else .5
    def flat(t0, t1, z0, z1, col, mat, o=0.): m.quad(A(t0, z0, o), A(t1, z0, o), A(t1, z1, o), A(t0, z1, o), col, mat, N)
    if z-foot < 2.6 or L < 1.2: flat(0, L, foot, z, PANEL, 'metal'); return
    if not low: h = min(foot+.9, z-1.6); flat(0, L, foot, h, PANEL, 'metal'); curtain(m, a, d, n, 0, L, h, z-band, GLASS, FRAME, 5, hall=False); flat(0, L, z-band, z, WHITE, 'metal'); return
    g = foot+.6
    if land and z > 13:
        curtain(m, a, d, n, 0, L, foot, 7.6, GREEN, FRAME, 4., (g+2.6,)); flat(0, L, 7.6, 9.9, PANEL, 'metal', .02); curtain(m, a, d, n, 0, L, 9.9, z-band, GREEN, FRAME, 4., (12.4,)); flat(0, L, z-band, z, WHITE, 'metal'); m.quad(A(.2, z-.08, .5), A(L-.2, z-.08, .5), A(L-.2, z-.08, .62), A(.2, z-.08, .62), (255, 246, 230), 'lamp', (0, 0, -1)); return
    base = g+(4.9 if z > 11 else 1.2 if z < 7 else 3.6); flat(0, L, foot, base, CAST, 'cast')
    if z > 9:
        for k in range(int(L//8)):
            u = rng.random(); t = (k+.5)*L/(L//8)
            if u < .55: w, h = (2.1, 4.2) if u < .3 else (.6, 2.2); flat(t-w, t+w, g, g+h, DOOR if u < .42 else DARK, 'metal', .06)
            elif u < .8: flat(t-1.4, t+1.4, g+2.2, g+3.3, DARK, 'glass', .05)
    if z > 11.5: flat(0, L, base, base+.35, WHITE, 'metal', .12); m.quad(A(0, base+.35, 0), A(L, base+.35, 0), A(L, base+.35, .12), A(0, base+.35, .12), WHITE, 'metal', (0, 0, 1))
    if z-band-base > 1.2: curtain(m, a, d, n, 0, L, base+.3, z-band, GLASS, FRAME, 6, ((base+z)/2+.5,) if z-base > 6 else ())
    flat(0, L, z-band, z, WHITE, 'metal')

def shell(m, parts, rng):
    """Roofs with an edge that stands out, and walls below, set back from it."""
    S = [p for p, _ in parts]; tree = shapely.STRtree(S)
    for i, (poly, z) in enumerate(parts):
        ov = eaves(z); q = shapely.geometry.polygon.orient(poly); col = ROOF if z > 14 else LOWROOF; m.cap(q, z, col, 'membrane'); inner = shapely.union_all([S[k] for k in tree.query(q.buffer(.1), predicate='intersects') if k == i or parts[k][1] >= z-.4]).buffer(.02, join_style='mitre').buffer(-ov, join_style='mitre').intersection(q)
        def beside(p, own=i): return max((parts[k][1] for k in tree.query(Point(p), predicate='intersects') if k != own), default=None)
        for r in (q.exterior, *q.interiors):                            # white edge of the roof, and its underside
            C = np.array(r.coords)
            for a, b in zip(C[:-1], C[1:]):
                e = b-a; L = np.hypot(*e)
                if L < .05: continue
                n = np.array([e[1], -e[0]])/L; nb = beside((a+b)/2+n*.8)
                if nb is None or nb < z-.4: m.quad((*a, z-.75), (*b, z-.75), (*b, z+.12), (*a, z+.12), WHITE, 'metal', (*n, 0))
        for p in shapely.get_parts(q.difference(inner)):
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)): m.tri(*[(x, y, z-.75) for x, y in t.exterior.coords[:3]], SOFFIT, 'metal', (0, 0, -1))
        for g in shapely.get_parts(inner):
            if g.geom_type != 'Polygon' or g.is_empty: continue
            g = shapely.geometry.polygon.orient(g.simplify(.3))
            for r in (g.exterior, *g.interiors):
                C = np.array(r.coords)
                for a, b in zip(C[:-1], C[1:]):
                    d = b-a; L = np.hypot(*d)
                    if L < .3: continue
                    d /= L; n = np.array([d[1], -d[0]]); seen = [beside(a+d*min(t, L*.98)+n*(ov+.8)) for t in np.arange(.5, max(L, .9), 1.)]; s = 0
                    for t in range(1, len(seen)+1):
                        if t < len(seen) and seen[t] == seen[s]: continue
                        l0, l1, f, s = L*s/len(seen), L*t/len(seen), seen[s], t; p = a+d*l0
                        if f is not None and f > z-.4: continue
                        facade(m, p, d, n, l1-l0, f if f is not None else ground(*(p+n*2))-.6, z-.7, f is None, rng)
def boxy(m, rect, z0, z1, col, mat, lid=None, lidmat=None):
    C = np.array(shapely.geometry.polygon.orient(rect).exterior.coords)
    for a, b in zip(C[:-1], C[1:]): e = b-a; m.quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), col, mat, (e[1], -e[0], 0))
    m.cap(rect, z1, lid or col, lidmat or mat)
def rooftop(m, parts):
    """Skylights and machines on the roofs, from what stands above each level piece."""
    for poly, z in parts:
        if poly.area < 60: continue
        lab, n = nd.label(mask(poly.buffer(-1)) & (T > z+.55) & (T < z+9))
        for k, sl in enumerate(nd.find_objects(lab), 1):
            q = lab[sl] == k; a = q.sum()*R*R
            if a < 3 or a > 900: continue
            i, j = np.nonzero(q); X = np.c_[E0+(j+sl[1].start+.5)*R, N1-(i+sl[0].start+.5)*R]; r = shapely.minimum_rotated_rectangle(shapely.multipoints(X).buffer(.25))
            if r.geom_type != 'Polygon' or r.area > 2.2*a: continue
            c = np.array(r.exterior.coords)[:4]; e1, e2 = c[1]-c[0], c[2]-c[1]; l1, l2 = np.hypot(*e1), np.hypot(*e2)
            if l1 < l2: c = np.roll(c, -1, 0); e1, e2, l1, l2 = e2, -e1, l2, l1
            t = float(np.percentile(T[sl][q], 80))
            if l1 > 1.7*l2 and 2.5 < l2 < 8 and 6 < l1 < 24 and t < z+3.2:           # a ridged skylight
                k_ = z+.35; o = (c[1]+c[2])/2, (c[3]+c[0])/2; p, q_ = o[1]+(o[0]-o[1])*.04, o[0]-(o[0]-o[1])*.04; boxy(m, r, z, k_, WHITE, 'metal'); up = max(t+.3, k_+.8); n0 = np.array([e1[1], -e1[0]]); A = lambda x, h: (*x, h)
                m.quad(A(c[0], k_), A(c[1], k_), A(q_, up), A(p, up), GREEN, 'glass', (0, 0, 1)); m.quad(A(c[2], k_), A(c[3], k_), A(p, up), A(q_, up), GREEN, 'glass', (0, 0, 1)); m.tri(A(c[0], k_), A(c[3], k_), A(p, up), GREEN, 'glass', (*-e1, .1)); m.tri(A(c[1], k_), A(c[2], k_), A(q_, up), GREEN, 'glass', (*e1, .1))
                for u in np.linspace(.06, .94, max(2, int(l1/2.2))):
                    f = o[1]+(o[0]-o[1])*u
                    for s in (0, 1): g = c[0]+e1*u if s == 0 else c[3]+e1*u; w = e1/l1*.05; m.quad(A(g-w, k_+.05), A(g+w, k_+.05), A(f+w, up+.05), A(f-w, up+.05), FRAME, 'metal', (0, 0, 1))
            else: boxy(m, r, z, t, PANEL if a > 25 else (168, 172, 174), 'metal', ROOF if a > 25 else None, 'membrane' if a > 25 else None)
def sheet(m, poly, step, col, mat, thick=.35, smooth=2., under=SOFFIT, lift=0., drop=4.):
    """A curved roof: the scan's surface over `poly`, with an underside and an edge."""
    good = mask(poly.buffer(-.8)); good &= T > np.median(T[good])-drop; Z = T[tuple(nd.distance_transform_edt(~good, return_distances=False, return_indices=True))]; S = nd.gaussian_filter(Z, smooth/R/2); h = lambda x, y: float(S[int((N1-y)/R), int((x-E0)/R)])+lift
    b = poly.bounds; q = shapely.segmentize(poly, step); cells = [box(x, y, x+step, y+step) for x in np.arange(b[0], b[2], step) for y in np.arange(b[1], b[3], step)]
    for c in shapely.get_parts(shapely.intersection(q, cells)):
        if c.geom_type != 'Polygon' or c.area < .02: continue
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(c)): X = [(x, y, h(x, y)) for x, y in t.exterior.coords[:3]]; m.tri(*X, col, mat, (0, 0, 1)); m.tri(*[(x, y, z-thick) for x, y, z in X], under, 'metal', (0, 0, -1))
    C = np.array(shapely.geometry.polygon.orient(q).exterior.coords)
    for a, c in zip(C[:-1], C[1:]): za, zc, e = h(*a), h(*c), c-a; m.quad((*a, za-thick), (*c, zc-thick), (*c, zc), (*a, za), WHITE, 'metal', (e[1], -e[0], 0))
    return h

# ---------------- boarding bridges, traced on the scan (x to the right, y down, .5232 m a unit, from the north-west corner of the area)
FIXED = [[(393, 80), (400, 38)], [(541, 106), (551, 62)], [(712, 136), (718, 98)], [(855, 184), (884, 143)], [(277, 170), (270, 220)], [(424, 196), (395, 232)], [(615, 230), (613, 262)], [(1058, 768), (1023, 752), (1010, 852)], [(922, 882), (911, 842)], [(777, 932), (768, 892), (768, 910), (728, 925)], [(88, 848), (60, 962)], [(522, 1450), (508, 1412)]]
MOVING = [[(400, 38), (355, 37)], [(399, 52), (350, 57)], [(551, 62), (503, 57)], [(550, 75), (503, 78)], [(718, 98), (668, 98)], [(717, 110), (670, 115)], [(884, 143), (833, 122)], [(868, 165), (806, 113)], [(930, 248), (978, 188), (970, 150)], [(1047, 316), (1062, 262), (1060, 225)], [(279, 195), (317, 207)], [(270, 220), (318, 226)], [(410, 213), (452, 238)], [(395, 232), (470, 258)], [(613, 252), (660, 271)], [(613, 262), (680, 300)],
          [(790, 264), (752, 305), (757, 362)], [(892, 358), (858, 397), (873, 441)], [(980, 480), (965, 490), (990, 540)], [(1104, 538), (1080, 562), (1068, 552)], [(1200, 430), (1210, 380), (1165, 328)], [(1382, 452), (1362, 392), (1323, 360)], [(1543, 390), (1527, 342), (1480, 320)], [(1668, 310), (1658, 288), (1603, 255)], [(1710, 322), (1728, 297), (1724, 262)], [(1753, 352), (1768, 325), (1783, 265)], [(1758, 377), (1795, 360), (1828, 328)], [(1756, 425), (1813, 428)], [(1755, 450), (1785, 460), (1813, 485)], [(1746, 465), (1770, 490), (1787, 528)], [(1660, 494), (1712, 520)],
          [(1583, 490), (1597, 530), (1645, 553)], [(1503, 520), (1517, 567), (1568, 578)], [(1403, 556), (1415, 598), (1490, 607)], [(1343, 580), (1358, 630), (1398, 640)], [(1283, 602), (1303, 650), (1350, 688)], [(1022, 770), (982, 780)], [(1019, 788), (998, 802)], [(911, 842), (888, 868), (845, 840)], [(888, 868), (858, 872)], [(728, 920), (682, 905)], [(728, 926), (682, 930)], [(143, 757), (130, 693)], [(125, 752), (82, 700)], [(110, 757), (45, 745)], [(78, 762), (28, 812)], [(66, 843), (12, 885)], [(60, 955), (6, 965)], [(62, 968), (4, 1020)],
          [(213, 797), (222, 715)], [(403, 806), (375, 770), (333, 762)], [(440, 810), (455, 765)], [(491, 888), (515, 847)], [(438, 946), (420, 970), (418, 985)], [(515, 1020), (490, 1047), (470, 1035)], [(570, 1063), (543, 1095), (517, 1162)], [(1755, 832), (1748, 783)], [(1697, 832), (1700, 815), (1678, 795)], [(1654, 836), (1620, 817)], [(468, 1472), (466, 1440), (445, 1407)], [(258, 1482), (225, 1432)], [(377, 1484), (355, 1435)], [(245, 1520), (185, 1527)], [(260, 1540), (222, 1563)], [(273, 1568), (285, 1630)], [(342, 1583), (363, 1614)], [(441, 1548), (425, 1580), (463, 1595)],
          [(557, 1536), (545, 1560), (557, 1610)], [(613, 1558), (607, 1597), (637, 1637)], [(683, 1570), (707, 1595), (712, 1650)], [(748, 1568), (757, 1595), (762, 1637)], [(870, 1608), (852, 1632), (885, 1692)]]
AT = lambda p: np.array([E0+p[0]*.52323, N1-p[1]*.52323])
def tunnel(m, a, b, za, zb, w, h, sides, glazed, ends=True):
    """A closed corridor from a to b; za, zb = floors."""
    d = b-a; L = np.hypot(*d); d = d/L; n = np.array([d[1], -d[0]]); P = lambda p, z, s, up: (*(p+n*s*w/2), z+up); f = min(.42, .42*h)
    m.quad(P(a, za, -1, h), P(b, zb, -1, h), P(b, zb, 1, h), P(a, za, 1, h), (204, 206, 205), 'membrane', (0, 0, 1)); m.quad(P(a, za, -1, 0), P(b, zb, -1, 0), P(b, zb, 1, 0), P(a, za, 1, 0), (120, 124, 126), 'metal', (0, 0, -1))
    for s in (-1, 1):
        q = lambda u0, u1, col, mat, o=0.: m.quad(*[(*(np.array(p[:2])+n*s*o), p[2]) for p in (P(a, za, s, u0), P(b, zb, s, u0), P(b, zb, s, u1), P(a, za, s, u1))], col, mat, (*(n*s), 0))
        if glazed: q(0, .7, sides, 'metal'); q(.7, h-.35, GLASS, HALL); q(h-.35, h, sides, 'metal'); [m.quad(*[(*(np.array(P(a+d*t, za+(zb-za)*t/L, s, u)[:2])+n*s*.04), P(a+d*t, za+(zb-za)*t/L, s, u)[2]) for t, u in ((t0-.06, .7), (t0+.06, .7), (t0+.06, h-.35), (t0-.06, h-.35))], FRAME, 'metal', (*(n*s), 0)) for t0 in np.arange(2, L, 4.6)]
        else:
            q(0, h, sides, RIBS); q(h-.3, h, FRAME, 'metal', .06); q(0, .3, FRAME, 'metal', .06)
    if ends:
        for p, z, o in ((a, za, -d), (b, zb, d)): m.quad(P(p, z, -1, 0), P(p, z, 1, 0), P(p, z, 1, h), P(p, z, -1, h), DARK, 'metal', (*o, 0))
def bridges(m):
    for l in FIXED:
        q = [AT(p) for p in l]
        for a, b in zip(q[:-1], q[1:]):
            z = max(top(*((a+b)/2), 1.5), 8.6)
            tunnel(m, a, b, z-3.2, z-3.2, 3.4, 3.2, PANEL, True); L = np.hypot(*(b-a))
            for t in np.arange(5, L, 16): p = a+(b-a)*t/L; m.tube((*p, ground(*p)-.3), (*p, z-3.2), .38, .38, CAST, 'cast', 6)
        m.tube((*q[-1], ground(*q[-1])-.3), (*q[-1], z-3.3), .5, .5, CAST, 'cast', 6); m.tube((*q[-1], z-3.4), (*q[-1], z+.15), 2.6, 2.6, PANEL, 'metal', 10, True)
    for l in MOVING:
        q = [AT(p) for p in l]; zs = [np.clip(top(*(p+(o-p)*min(2.5/np.hypot(*(o-p)), .4)), .75, np.max), 7.2, 11.2) for p, o in zip(q, [*q[1:], q[-2]])]
        if len(q) == 3: L0 = np.hypot(*(q[1]-q[0])); tunnel(m, q[0], q[1], zs[0]-3, zs[1]-3, 3., 2.9, PANEL, True, False)
        a, b, za, zb = q[-2], q[-1], zs[-2]-3, zs[-1]-3.1; g = ground(*a); d = (b-a)/np.hypot(*(b-a)); L = np.hypot(*(b-a)); n = np.array([d[1], -d[0]])
        m.tube((*a, g-.3), (*a, za), .45, .45, CAST, 'cast', 6); m.tube((*a, za-.15), (*a, za+3.15), 2.05, 2.05, WHITE, 'metal', 8, True)
        z = lambda t: za+(zb-za)*t/L; k = .52*L; tunnel(m, a+d*1.6, a+d*(k+1), z(1.6)+.12, z(k+1)+.12, 2.7, 2.6, (206, 209, 210), False); tunnel(m, a+d*k, b-d*1.4, z(k), z(L-1.4), 3.1, 2.95, (214, 217, 217), False)
        c = b-d*3.2; zc = z(L-3.2); gc = ground(*c)                                                        # wheels under the outer part; the cab at its end
        for s in (-1, 1): m.tube((*(c-d*3+n*s*1.35), gc+.7), (*(c-d*3+n*s*1.35), zc+2.4), .16, .16, (120, 125, 128), 'metal', 4); m.tube((*(c-d*3+n*s*.6-d*0), gc+.5), (*(c-d*3+n*s*1.1), gc+.5), .5, .5, (34, 35, 37), 'cast', 7, True)
        m.tube((*(c-d*3-n*1.5), gc+.75), (*(c-d*3+n*1.5), gc+.75), .2, .2, (120, 125, 128), 'metal', 4); m.tube((*(b-d*.9), zb-.15), (*(b-d*.9), zb+3.0), 1.95, 1.95, WHITE, 'metal', 8, True); m.quad(*[(*(b+d*1.02+n*s), h) for s, h in ((-1.3, zb), (1.3, zb), (1.3, zb+2.6), (-1.3, zb+2.6))], DARK, 'metal', (*d, 0))

def tower(m, c=(487010.1, 5449140.3), z0=17., N=36):
    c = np.array(c); t = np.arange(N+1)*2*np.pi/N; D = np.c_[np.cos(t), np.sin(t)]
    drum = lambda r0, r1, h0, h1, col, mat='metal': lathe(m, c, [(r0, h0), (r1, h1)], col, mat, N)
    disc = lambda r0, r1, h, col, mat='membrane', up=1: lathe(m, c, [(r1, h), (r0, h)] if up > 0 else [(r0, h), (r1, h)], col, mat, N)
    drum(7.35, 7.35, z0, 57.5, (214, 214, 208), 'cast')
    for a, b in list(zip(D[:-1], D[1:]))[::9]:                                                             # four slots of windows up the shaft
        o = (a+b)/2; s = np.array([-o[1], o[0]])
        for h in np.arange(z0+4, 56, 3.4): m.quad(*[(*(c+o*7.42+s*u), v) for u, v in ((-.7, h), (.7, h), (.7, h+2), (-.7, h+2))], GLASS, 'glass', (*o, 0))
    for h in np.arange(z0+3.4, 57, 13.6): drum(7.38, 7.38, h, h+.12, (150, 150, 146), 'cast')
    drum(7.35, 8.3, 57.5, 59.4, WHITE); disc(6.6, 9.0, 59.4, SOFFIT, 'metal', -1); drum(9.0, 9.0, 59.4, 59.8, WHITE); disc(6.6, 9.0, 59.8, ROOF)
    drum(7.7, 7.7, 59.8, 61.6, WHITE); drum(7.6, 8.25, 61.6, 65.6, (52, 74, 78), 'glass'); disc(7.2, 8.9, 65.6, SOFFIT, 'metal', -1); drum(8.9, 8.7, 65.6, 66.6, WHITE); disc(5.6, 8.7, 66.6, ROOF); drum(5.6, 5.4, 66.6, 68.6, PANEL); disc(0, 5.4, 68.6, ROOF)
    for a in D[:-1]: m.tube((*(c+a*7.66), 61.6), (*(c+a*8.31), 65.6), .06, .06, WHITE, 'metal', 4)
    for k, a in enumerate(D[:-1]): b = D[k+1]; m.tube((*(c+a*8.9), 60.9), (*(c+b*8.9), 60.9), .035, .035, FRAME, 'metal', 3); k % 2 or m.tube((*(c+a*8.9), 59.8), (*(c+a*8.9), 60.9), .03, .03, FRAME, 'metal', 3)
    for x, y, h in ((0, 0, 75), (2.6, 1, 72.5), (-2.2, 1.8, 72), (-1, -2.8, 71.5), (2, -2.4, 71)): m.tube((*(c+(x, y)), 68.6), (*(c+(x, y)), h), .09, .04, WHITE, 'metal', 5)
def hotel(m, poly, z0, z1=46.6):
    """The hotel over the check-in hall: rooms behind strips of blue-green glass between pale panels."""
    q = shapely.geometry.polygon.orient(poly); C = np.array(q.exterior.coords); m.cap(q, z1+1.6, ROOF, 'membrane'); fl = 3.05; n_ = int((z1-z0-1)/fl)
    for a, b in zip(C[:-1], C[1:]):
        d = b-a; L = np.hypot(*d)
        if L < .2: continue
        d /= L; n = np.array([d[1], -d[0]]); A = lambda t, h, o=0.: (*(a+d*t+n*o), h); F = lambda t0, t1, h0, h1, col, mat, o=0.: m.quad(A(t0, h0, o), A(t1, h0, o), A(t1, h1, o), A(t0, h1, o), col, mat, (*n, 0)); F(0, L, z0-2, z0+.6, PANEL, 'metal'); k = max(1, round(L/4.1)); w = L/k
        for f in range(n_): h = z0+.6+f*fl; F(0, L, h, h+.75, (198, 205, 203), 'metal', .06); m.quad(A(0, h+.75, 0), A(L, h+.75, 0), A(L, h+.75, .06), A(0, h+.75, .06), WHITE, 'metal', (0, 0, 1)); F(0, L, h+.75, h+fl, (60, 86, 92), 'glass')
        h = z0+.6+n_*fl; F(0, L, h, z1+1.6, WHITE, 'metal', .06)
        if L > 3:
            for i in range(k+1): t = min(max(i*w, .22), L-.22); F(t-.22, t+.22, z0+.6, h, (206, 211, 209), 'metal', .1); [m.quad(A(t+s*.22, z0+.6, 0), A(t+s*.22, h, 0), A(t+s*.22, h, .1), A(t+s*.22, z0+.6, .1), PANEL, 'metal', (*(d*s), 0)) for s in (-1, 1)]
            for i in range(k): t = (i+.5)*w; F(t-.04, t+.04, z0+.6, h, FRAME, 'metal', .03)
    for x in (.18, .5, .82): c = q.centroid.coords[0]; m.tube((*np.array(c), z1+1.6), (*np.array(c), z1+1.7), .1, .1, FRAME, 'metal', 3)
    boxy(m, q.buffer(-4.5), z1+1.6, z1+3.4, PANEL, 'metal', ROOF, 'membrane')

# ---------------- the raised road for departures: outer and inner edge, read off the scan (a third of a metre a unit from 486820, 5449160)
OUTER = [(1345, 253), (1172, 221), (1000, 180), (850, 152), (700, 131), (620, 130), (540, 138), (440, 163), (360, 188), (300, 215), (240, 250), (200, 292), (170, 345), (152, 420), (135, 515), (120, 605), (105, 690), (110, 725), (130, 765), (190, 830), (276, 905)]
INNER = [(1372, 205), (1315, 180), (1100, 140), (760, 85), (650, 65), (540, 65), (470, 92), (270, 172), (160, 208), (165, 262), (112, 300), (112, 360), (82, 520), (42, 720), (45, 772), (125, 845), (268, 958)]
ROAD = lambda q: [(486820+x/3, 5449160-y/3) for x, y in q]
DECK = Polygon(ROAD(OUTER)+ROAD(INNER)[::-1]); MID = [((a[0]+b[0])/2, (a[1]+b[1])/2) for a, b in zip([LineString(ROAD(OUTER)).interpolate(f, True).coords[0] for f in np.linspace(0, 1, 30)], [LineString(ROAD(INNER)).interpolate(f, True).coords[0] for f in np.linspace(0, 1, 30)])]
OVER = []
def departures(m, F, mall):
    """Deck with a kerb along the terminal, lanes, a parapet, columns; doors with a small canopy and plain words over them."""
    D = shapely.union_all([DECK, *[byid(k).minimum_rotated_rectangle.buffer(1.6, join_style='mitre') for k in KERB]]).buffer(.2).buffer(-.2).difference(F.buffer(-1.6)); D = max(shapely.get_parts(D), key=lambda p: p.area); front = F.buffer(-1.3); walk = D.intersection(front.buffer(7.6)); road = D.difference(walk)
    good = mask(D.buffer(-1)); good &= (T > 5) & (T < 9.9); Z = nd.gaussian_filter(nd.median_filter(T[tuple(nd.distance_transform_edt(~good, return_distances=False, return_indices=True))], 9), 7); h = lambda x, y: float(Z[int((N1-y)/R), int((x-E0)/R)])
    b = D.bounds; q = np.array([(x, y) for x in np.arange(b[0], b[2], 2) for y in np.arange(b[1], b[3], 2) if D.contains(Point(x, y))]); q = q[[ground(*p) > h(*p)-1 for p in q]]          # where the scan took the deck for ground
    OVER.extend(shapely.get_parts(shapely.union_all(shapely.box(*(q-1.05).T, *(q+1.05).T)).buffer(1).buffer(-.6).simplify(.5).intersection(D)))
    def lay(g, up, col, mat, step=9., face=1):
        b = g.bounds; g = shapely.segmentize(g, step)
        for c in shapely.get_parts(shapely.intersection(g, [box(x, y, x+step, y+step) for x in np.arange(b[0], b[2], step) for y in np.arange(b[1], b[3], step)])):
            for q in shapely.get_parts(c):
                if q.geom_type == 'Polygon' and q.area > .02: [m.tri(*[(x, y, h(x, y)+up) for x, y in t.exterior.coords[:3]], col, mat, (0, 0, face)) for t in shapely.get_parts(shapely.constrained_delaunay_triangles(q))]
    def side(line, lo, hi, col, mat, n_sign=1, shift=0.):
        C = np.array(shapely.segmentize(line, 9.).coords)
        for a, b in zip(C[:-1], C[1:]): d = b-a; n = np.array([d[1], -d[0]])/max(np.hypot(*d), 1e-6)*n_sign; a, b = a+n*shift, b+n*shift; m.quad((*a, h(*a)+lo), (*b, h(*b)+lo), (*b, h(*b)+hi), (*a, h(*a)+hi), col, mat, (*n, 0))
    lay(road, 0, (92, 93, 95), 'asphalt'); lay(walk, .15, (178, 175, 168), 'sidewalk'); lay(D, -1.15, (128, 125, 118), 'cast', 40., -1)
    edge = LineString(ROAD(OUTER)); 
    for s, o, lo, hi in ((-1, 0, -1.15, 1.05), (1, .28, 0, 1.05)): side(edge if s > 0 else edge, lo, hi, (188, 185, 176), 'cast', 1 if s > 0 else -1, o if s > 0 else 0)
    inner = edge.buffer(.28, single_sided=False).intersection(D); lay(inner, 1.05, (196, 193, 184), 'cast')
    for q in shapely.get_parts(shapely.intersection(shapely.boundary(front.buffer(7.6)), D.buffer(-.4))): side(q, 0, .15, (150, 148, 142), 'cast') if q.geom_type == 'LineString' else None; side(q, 0, .15, (150, 148, 142), 'cast', -1) if q.geom_type == 'LineString' else None
    for off, dash in ((11.2, True), (14.7, True), (7.9, False), (18.2, False)):
        for l in shapely.get_parts(shapely.intersection(shapely.boundary(front.buffer(off)), D.buffer(-1.4))):
            if l.geom_type != 'LineString' or l.length < 6: continue
            for t in np.arange(1, l.length-3, 9 if dash else 14): lay(shapely.ops.substring(l, t, t+(3 if dash else 14.02)).buffer(.06, cap_style='flat'), .02, (232, 232, 226) if off > 8 else (222, 176, 44), 'paint', 20)
    C = LineString(MID)
    for t in np.arange(8, C.length-6, 13.):                                                           # two columns and a cross beam
        p = np.array(C.interpolate(t).coords[0]); q = np.array(C.interpolate(t+1).coords[0]); d = (q-p)/np.hypot(*(q-p)); n = np.array([d[1], -d[0]])
        if h(*p)-ground(*p) < 3 or not D.contains(Point(p)): continue
        for s in (-1, 1): m.tube((*(p+n*s*4.6), ground(*(p+n*s*4.6))-.4), (*(p+n*s*4.6), h(*p)-1.1), .5, .5, (150, 147, 139), 'cast', 8)
        r = shapely.LineString([p-n*7, p+n*7]).buffer(.6, cap_style='flat'); boxy(m, r, h(*p)-1.75, h(*p)-1.1, (150, 147, 139), 'cast')
    # doors: every so often along the front, on the straight stretches
    for (x0, y0), (x1, y1), texts in (((486888, 5449097.5), (486998, 5449137.5), ('CANADA', 'INTERNATIONAL', 'DEPARTURES', 'INTERNATIONAL')), ((487046, 5449133), (487164, 5449111.5), ('INTERNATIONAL', 'DEPARTURES', 'INTERNATIONAL', 'DEPARTURES')), ((487188, 5449106), (487250, 5449095.5), ('U.S. DEPARTURES', 'U.S. DEPARTURES')), ((486859, 5449040), (486843, 5448935), ('CANADA', 'DEPARTURES', 'CANADA', 'DEPARTURES'))):
        a, b = np.array([x0, y0]), np.array([x1, y1]); d = (b-a)/np.hypot(*(b-a)); n = np.array([d[1], -d[0]]); n = n if D.contains(Point((a+b)/2+n*8)) else -n; read_ = d if np.cross([*d, 0], [0, 0, 1])@[*n, 0] > 0 else -d
        for k, txt in enumerate(texts):
            p = a+(b-a)*(k+.5)/len(texts); r = LineString([p-n*9, p+n*9]).intersection(front.boundary)
            if r.is_empty: continue
            p = np.array(min(shapely.get_parts(r), key=lambda g: g.distance(Point(p+n*2))).coords[0]); z = h(*(p+n*2))+.15; A = lambda t, o, u: (*(p+d*t+n*o), z+u)
            for s in (-1, 1): m.quad(A(s*2.6, 0, 0), A(s*2.6, 1.6, 0), A(s*2.6, 1.6, 3.1), A(s*2.6, 0, 3.1), GREEN, 'glass', (*(d*s), 0)); m.quad(A(s*.03, 1.62, .05), A(s*2.5, 1.62, .05), A(s*2.5, 1.62, 2.7), A(s*.03, 1.62, 2.7), (38, 46, 50), 'glass', (*n, 0))
            for t in (-2.6, -1.3, 0, 1.3, 2.6): m.quad(A(t-.06, 1.66, 0), A(t+.06, 1.66, 0), A(t+.06, 1.66, 2.8), A(t-.06, 1.66, 2.8), FRAME, 'metal', (*n, 0))
            w = max(4.2, wide(txt, .62)/2+.6)
            for u, o in ((3.1, -1), (3.95, 1)): m.quad(A(-w, 0, u), A(w, 0, u), A(w, 3.4, u), A(-w, 3.4, u), SOFFIT if o < 0 else ROOF, 'metal', (0, 0, o))
            m.quad(A(-w, 3.4, 3.1), A(w, 3.4, 3.1), A(w, 3.4, 3.95), A(-w, 3.4, 3.95), (40, 46, 52), 'metal', (*n, 0)); [m.quad(A(s*w, 0, 3.1), A(s*w, 3.4, 3.1), A(s*w, 3.4, 3.95), A(s*w, 0, 3.95), (40, 46, 52), 'metal', (*(d*s), 0)) for s in (-1, 1)]; words(m, txt, p+n*3.4, read_, n, z+3.22, .6)
            m.quad(A(-w+.5, 1.2, 3.08), A(w-.5, 1.2, 3.08), A(w-.5, 1.5, 3.08), A(-w+.5, 1.5, 3.08), (255, 244, 224), 'lamp', (0, 0, -1))

def stands():
    """Plans of the aprons without the real buildings on them, in pieces without holes: what the scan shows there and the map does not is aircraft, bridges and vehicles."""
    g = gpd.read_parquet(ROOT/'data/work/vec/osm_infrastructure.parquet', columns=['class', 'geometry']); g = g[g['class'].isin(['apron', 'taxiway']) & g.geom_type.isin(['Polygon', 'MultiPolygon'])].cx[484000:489500, 5447000:5451000]; q = shapely.union_all(shapely.force_2d(g.geometry.make_valid().values)).buffer(9).buffer(-1); b = q.bounds
    h = gpd.read_parquet(ROOT/'data/work/vec/osm_buildings.parquet', columns=['geometry']).cx[b[0]:b[2], b[1]:b[3]]; q = q.difference(shapely.union_all(shapely.force_2d(h.geometry.make_valid().values)).buffer(1.5, join_style='mitre')).simplify(.8); out = []
    def cut(p, s):
        for c in shapely.get_parts(shapely.intersection(p, [box(x, y, x+s, y+s) for x in np.arange(p.bounds[0], p.bounds[2], s) for y in np.arange(p.bounds[1], p.bounds[3], s)])):
            for r in shapely.get_parts(c):
                if r.geom_type != 'Polygon' or r.area < 12: continue
                if r.interiors and s > 10: cut(r, s/2)
                elif not r.interiors: out.append([[round(x, 1), round(y, 1)] for x, y in r.exterior.coords[:-1]])
    cut(q, 160.); return out

KERB = {'be1d813e': 18.7, 'f634bd00': 18.7, '82592a55': 22.7}
def terminal():
    rng = np.random.default_rng(7); m = Mesh(*MATS); F = shapely.union_all([byid('c06dce74'), byid('81e52e20')]).buffer(.3); F = F.buffer(-2.9).buffer(3.1, join_style='mitre').intersection(F); F = shapely.union_all([p for p in shapely.get_parts(F) if p.area > 60])
    ring = lambda x, y, a, b, turn, k=40: shapely.affinity.rotate(shapely.affinity.scale(Point(x, y).buffer(1, quad_segs=k//4), a, b), turn)
    parts = terraces(F); hot = max((p for p in parts if p[1] > 40), key=lambda p: p[0].area); H_ = hot[0].minimum_rotated_rectangle; parts = [(p, z) if z < 40 else (p, 18.7) for p, z in parts]
    hall = ring(486975.5, 5449450.5, 45.3, 45.3, 0); lens = ring(486852, 5449077, 20, 8.6, 14); isle = [(p, z) for p, z in parts if p.contains(Point(486722, 5449575)) or p.contains(Point(486750, 5449590))]
    garden = ring(486750.6, 5449579.6, 6.2, 8.4, 30, 20); parts = [(p.difference(garden), z) if z > 21 and p.intersects(garden) else (p, z) for p, z in parts]; parts = [(g, z) for p, z in parts for g in shapely.get_parts(p) if g.geom_type == 'Polygon']
    shell(m, parts, rng); rooftop(m, parts); m.cap(garden, 7.2, (74, 104, 52), 'grass')
    for sgn, turn in ((1, 0), (-1, 180)):                                                                 # the round hall: two shells that climb past each other
        half = hall.buffer(1.0).intersection(shapely.affinity.rotate(box(486900, 5449450.5, 487060, 5449540), turn-14, (486975.5, 5449450.5))); sheet(m, half, 7, WHITE, 'metal', .8, 3)
    sheet(m, lens, 4, (208, 212, 212), 'metal', .7, 2)
    bridges(m); tower(m); hotel(m, H_.buffer(-.4), 19.4); departures(m, F, None)
    for k, z in KERB.items():                                                                             # the roof reaches out over the kerb: heights from the scan
        q = byid(k).minimum_rotated_rectangle; boxy(m, q, z-.9, z, ROOF, 'metal'); c = np.array(q.exterior.coords[:4]); m.quad(*[(*p, z-.9) for p in c], SOFFIT, 'metal', (0, 0, -1))
        if np.hypot(*(c[1]-c[0])) > np.hypot(*(c[2]-c[1])): c = np.roll(c, -1, 0)                         # a line of light under it
        i, j = (c[0]+c[1])/2, (c[2]+c[3])/2; w = (c[1]-c[0])*.03; m.quad(*[(*p, z-.93) for p in (i-w, i+w, j+w, j-w)], (255, 244, 224), 'lamp', (0, 0, -1))
    drawn = shapely.union_all([shapely.Polygon(c).buffer(.1) for c in plan(m)]+[F.buffer(1)])      # with the canopies and gangways that the map lists on their own
    print({n: len(t) for n, t in zip(m.name, m.T)}); card('yvr-terminal', 'YVR Airport terminal', 486960, 5449230, 900, [k for k, v in OSM.items() if v.intersection(drawn).area > .5*v.area or k[:8] in (*KERB, '5678b035')], decks=[[round(v, 1) for v in (*a, *b)] for a, b in zip(MID[:-1], MID[1:])], covers=stands(), over=[np.round(p.exterior.coords, 1).tolist() for p in OVER if p.geom_type == 'Polygon' and p.area > 20]); called(m, metal='steel', ribbed='metal').write('yvr-terminal', TILE)

if __name__ == '__main__': terminal()
