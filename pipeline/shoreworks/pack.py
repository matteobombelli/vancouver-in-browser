"""Docks, decks on piles, seawalls and moored boats -> one GLB per 500 m leaf. usage: python -m pipeline.shoreworks.pack SRC"""
import sys, json, pickle, numpy as np, shapely, geopandas as gpd
from scipy import ndimage as nd
from pipeline.common.footprints import footprints as outlines
from pipeline.common.grid import OUT, WORK, SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
from pipeline.common.landmarks import all as landmarks
from pipeline.terrain.pack import dtm, shore
from pipeline.shoreworks.shore import openwater, decks, floats, walls, scan, raster, parts, trace, at, vec, terrace, gantries
from pipeline.water.mask import masks
def rgb(r, g, b): return tuple((np.array([r, g, b])/255)**2.2*255)        # vertex colours are linear in glTF
CONCRETE, FASCIA, UNDER, PILE = rgb(166, 162, 152), rgb(128, 124, 115), rgb(48, 46, 42), rgb(62, 52, 42)
TIMBER, TIMBER_SIDE, WALL, CAP = rgb(150, 132, 108), rgb(84, 72, 58), rgb(132, 127, 116), rgb(170, 166, 156)
STEEL, BLACK, GO, STOP = rgb(128, 134, 136), rgb(26, 27, 28), rgb(60, 230, 120), rgb(240, 50, 36); GRANITE = rgb(142, 139, 132); STONE = ['Stanley Park']      # whose seawall is laid in cut granite; elsewhere it is cast. The alpha of the vertex colour tells the viewer: 1 stone face, 2 stone coping, 3 cast face, 4 cast coping, 5 a lamp, 255 plain
LOGS = [rgb(*c) for c in ((122, 98, 74), (104, 82, 62), (138, 114, 88), (90, 74, 60), (126, 112, 96))]
HULLS = [rgb(235, 236, 232), rgb(200, 204, 206), rgb(150, 156, 162)]

class Mesh:
    def __init__(s): s.P, s.N, s.C, s.M = [], [], [], []
    def tri(s, a, b, c, out, col, m=((0, 0),)*3, kind=255):
        """Corners (x, y, height); wound to face `out`."""
        n = np.cross(np.subtract(b, a), np.subtract(c, a)); l = np.linalg.norm(n)
        if l < 1e-6: return
        if np.dot(n, out) < 0: b, c = c, b; m = (m[0], m[2], m[1]); n = -n
        s.P += [a, b, c]; s.N += [n/l]*3; s.C += [(*col, kind)]*3; s.M += m
    def quad(s, a, b, c, d, out, col, m=((0, 0),)*4, kind=255): s.tri(a, b, c, out, col, m[:3], kind); s.tri(a, c, d, out, col, (m[0], m[2], m[3]), kind)
    def prim(s, name, src):
        o = np.subtract(parse(name), parse(src)); P = np.array(s.P)-[o[0], o[1], 0]; N = np.array(s.N)
        rows = np.c_[P[:, 0], P[:, 2], -P[:, 1], (N[:, [0, 2, 1]]*[1, 1, -1]*127).round(), np.array(s.C).round(), np.array(s.M, float)]
        u, I = np.unique(rows.round(3), axis=0, return_inverse=True)
        return {'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': u[:, 6:10].astype('u1'), 'TEXCOORD_0': u[:, 10:].astype('f4'), 'indices': I.ravel().astype('u4')}

def fill(m, poly, h, out, col):
    for p in parts(poly):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
            a, b, c = [(x, y, h(x, y)) for x, y in t.exterior.coords[:3]]; m.tri(a, b, c, (0, 0, out), col)

def slab(M, poly, h, thick, top, side, under=None, step=0):
    """Deck over `poly` with surface h(x, y), cut up by leaf. step: cell size for sloping decks."""
    poly = shapely.geometry.polygon.orient(poly)
    edge = [np.array(r.coords) for r in [poly.exterior, *poly.interiors]]
    for (i, j), m in M.items():
        box = shapely.box(i*LEAF, j*LEAF, (i+1)*LEAF, (j+1)*LEAF); q = poly.intersection(box)
        if q.is_empty: continue
        x0, y0, x1, y1 = q.bounds
        cells = [q.intersection(shapely.box(a, b, a+step, b+step)) for a in np.arange(x0, x1, step) for b in np.arange(y0, y1, step)] if step else [q]
        for g in cells:
            fill(m, g, h, 1, top)
            if under: fill(m, g, lambda x, y: h(x, y)-thick, -1, under)
    for ring in edge:
        for a, b in zip(ring[:-1], ring[1:]):
            n = max(1, int(np.ceil(np.linalg.norm(b-a)/step))) if step else 1
            for k in range(n):
                p, q = a+(b-a)*k/n, a+(b-a)*(k+1)/n; m = leaf(M, (p+q)/2); o = (q[1]-p[1], p[0]-q[0], 0)      # orient(): land of the slab is left of the edge
                m.quad((*p, h(*p)-thick), (*q, h(*q)-thick), (*q, h(*q)), (*p, h(*p)), o, side)

def rough(src, poly):
    """How uneven the top of a float is over 2 m, metres: the boards of a dock .03 at most, logs .07 and more."""
    x, y, z, c = scan(src); k = np.flatnonzero((c == 0) & (z > .3) & (z < 2.5)); k = k[shapely.contains_xy(poly.buffer(-.3), x[k], y[k])]; q = (x[k]//2).astype(int)*10000+(y[k]//2).astype(int); o = np.argsort(q)
    d = [np.std(z[k][i]) for i in np.split(o, np.flatnonzero(np.diff(q[o]))+1) if len(i) > 5]; return float(np.median(d)) if d else 0.
def logs(M, poly, level):
    """A log boom: rafts of logs along its length. -> how many"""
    rng = np.random.default_rng(int(poly.area)); whole = poly.buffer(3).buffer(-3); x0, y0, x1, y1 = whole.bounds; n = 0; shapely.prepare(whole)
    for cx in np.arange(x0//90*90, x1, 90):
        for cy in np.arange(y0//90*90, y1, 90):
            box = shapely.box(cx, cy, cx+90, cy+90)
            if not whole.intersects(box): continue
            r = np.array(whole.intersection(box.buffer(70)).minimum_rotated_rectangle.exterior.coords); d = np.diff(r, axis=0)[:2]; u = d[np.argmax(np.hypot(*d.T))]; u /= np.hypot(*u); v = np.array([-u[1], u[0]])
            a, b = np.meshgrid(np.arange(-70, 71, 13.), np.arange(-66, 67, 1.5)); a = (a+rng.uniform(-3, 3, (len(a), 1))+rng.uniform(-1, 1, a.shape)).ravel(); b = (b+rng.uniform(-.25, .25, b.shape)).ravel()
            c = np.array([cx+45, cy+45])+a[:, None]*u+b[:, None]*v; k = (c >= [cx, cy]).all(1) & (c < [cx+90, cy+90]).all(1) & shapely.contains_xy(whole, c[:, 0], c[:, 1]) & (rng.random(len(c)) > .06); c = c[k]
            for q, L, w, turn, tone in zip(c, rng.uniform(4.5, 6.4, len(c)), rng.uniform(.5, .74, len(c)), rng.normal(0, .025, len(c)), rng.integers(len(LOGS), size=len(c))):
                t = u+turn*v; s = np.array([-t[1], t[0]]); e, f = q-t*L, q+t*L; m = leaf(M, q); top, low = level+w*.62, level-.05; n += 1
                for side in (1, -1): m.quad((*(e+side*s*w), low), (*(f+side*s*w), low), (*f, top), (*e, top), (*(side*s), 1), LOGS[tone])
    return n

def leaf(M, p): return M[min(max(int(p[0]//LEAF), 0), 2), min(max(int(p[1]//LEAF), 0), 2)]

def box(m, cx, cy, u, pts, z0, z1, col, top=None):
    """Prism over plan points (along, across) rotated to direction u."""
    v = np.array([-u[1], u[0]]); Q = [np.array([cx, cy])+a*u+b*v for a, b in pts]; c = np.mean(Q, 0)
    for p, q in zip(Q, Q[1:]+Q[:1]): m.quad((*p, z0), (*q, z0), (*q, z1), (*p, z1), (*((p+q)/2-c), 0), col)
    for k in range(1, len(Q)-1): m.tri((*Q[0], z1), (*Q[k], z1), (*Q[k+1], z1), (0, 0, 1), top or col)

def supports(src):
    """Footprints of the bridge piers and end towers (pipeline/bridges)."""
    f = WORK/'G9'/f'{src}.pkl'; out = []
    for o in pickle.load(open(f, 'rb')) if f.exists() else []:
        out += [shapely.Point(q).buffer(r*1.2, cap_style='square') for q, r in o.get('piers', [])]
        out += [shapely.Point(o['p'][k]).buffer(max(o['width']/2, 1.6), cap_style='square') for k, end in ((0, o['ends'][0]), (-1, o['ends'][1]))
                if end == 'open' and o['cls'] in ('footway', 'path', 'cycleway', 'pedestrian') and o['z'][k]-o['gz'][k] >= 2.5]
        if o['z'].min() < 5: out.append(o['line'].buffer(o['width']/2))        # a low walkway or gangway: no boat fits under it
    return shapely.union_all(out)

def outline(p, u, length):
    """Plan shape of the boat hull() draws -> (L, W, points (along, across))"""
    L, W = [(8, 2.7), (12, 3.6), (18, 4.8)][int(np.digitize(length, [10, 15]))]; h = L/2
    return L, W, [(-h, -W/2), (L*.15, -W/2), (h, 0), (L*.15, W/2), (-h, W/2)]

def berth(found, src, docks):
    """Slide each boat off docks, supports, the shore and other boats; drop the ones with no clear spot within 6 m."""
    rng = np.random.default_rng(1); water = masks(src)[0]; hard = shapely.union_all([*docks, *[p for p, _ in decks(src)], supports(src)]).buffer(.15); shapely.prepare(hard)
    dry = raster([hard]) | ~water; taken = []; out = []
    steps = sorted([(a, b) for a in np.arange(-6, 6.1, .5) for b in np.arange(-6, 6.1, .5) if a*a+b*b <= 36], key=lambda s: (s[0]**2*2+s[1]**2))
    for p, u, length in found:
        u = u if rng.random() < .5 else -u; v = np.array([-u[1], u[0]])
        for a, b, length in [(a, b, l) for l in dict.fromkeys([length, min(length, 12.), 8.]) for a, b in steps]:     # a smaller boat where a big one won't fit
            q = p+u*a+v*b; poly = shapely.Polygon([q+u*s+v*t for s, t in outline(q, u, length)[2]])
            i = np.array(poly.exterior.coords).round().astype(int).clip(0, SRC)
            if not hard.intersects(poly) and not dry[i[:, 1], i[:, 0]].any() and not any(poly.intersects(t) for t in taken): out.append((q, u, length)); taken.append(poly); break
    return out

def boats(src, docks):
    """Tall blobs on the water beside a dock. -> [(centre, unit axis, length)]"""
    x, y, z, c = scan(src); water, _, _, level = masks(src); e0, n0 = parse(src)
    k = (c == 0) & (z > 1.15) & (z < 7); a = np.zeros((SRC+1, SRC+1), bool); a[y[k].round().astype(int).clip(0, SRC), x[k].round().astype(int).clip(0, SRC)] = True
    fp = outlines(src); fp = fp[fp.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))]
    fp = [shapely.affinity.translate(g, -e0, -n0) for g in fp.geometry]
    big = [g for g in fp if g.area > 150]                                       # small "buildings" on the water are boats
    a &= water & (nd.distance_transform_edt(water) > 1.5) & ~raster(big, 1) & ~raster([p for p, _ in decks(src)], 3)
    # a landmark's plan that lies on the water is a ferry or a tanker at its berth: what the scan sees around it are fenders and mooring posts
    ships = [shapely.affinity.translate(shapely.Polygon(c).buffer(0), -e0, -n0) for l in landmarks() for c in l.get('covers', [])]; ships = [g for g in ships if g.intersects(shapely.box(-60, -60, SRC+60, SRC+60)) and (k := raster([g])).any() and water[k].mean() > .6]
    if ships: a &= ~raster(ships, 45)
    a &= raster(docks, 14); a = nd.binary_opening(nd.binary_closing(a), np.ones((2, 2)))
    out = []
    for p in trace(a):
        if p.area < 10: continue
        r = np.array(p.minimum_rotated_rectangle.exterior.coords)[:4]; e1, e2 = r[1]-r[0], r[2]-r[1]
        L, W = sorted([(np.linalg.norm(e1), e1), (np.linalg.norm(e2), e2)], key=lambda t: -t[0]); length, width = L[0]+.3, W[0]+.3
        if not 5 <= length <= 27 or width < 1.5 or width > 16: continue
        u = L[1]/L[0]; v = np.array([-u[1], u[0]]); n = max(1, int(round(width/max(length*.36, 3.5))))     # side by side in one blob
        mid = np.array(p.minimum_rotated_rectangle.centroid.coords[0])
        out += [(mid+v*((i+.5)/n-.5)*width, u, length) for i in range(n)]
    return berth(out, src, docks)

def hull(m, p, u, length, rng):
    L, W, pts = outline(p, u, length); col = HULLS[rng.integers(3)]
    box(m, *p, u, pts, .1, .55+L*.045, col, HULLS[1])
    box(m, *p, u, [(-L*.28, -W*.3), (L*.1, -W*.3), (L*.18, 0), (L*.1, W*.3), (-L*.28, W*.3)], .55+L*.045, 1.0+L*.085, HULLS[0])

def arch(m, c, u, z, half, ground):
    """Two posts, a beam and a lane signal over each of three lanes, front and back: a green arrow over the right-hand lane, a red cross over the other side's, the middle one with the arrow one way."""
    f = np.array([u[1], -u[0]]); sq = lambda a, b: [(-a, -b), (a, -b), (a, b), (-a, b)]
    for s in (-1, 1): q = c+s*half*u; box(m, *q, u, sq(.14, .14), ground(*q)-.4, z+.12, STEEL, STEEL)
    box(m, *c, u, sq(half, .11), z-.16, z+.12, STEEL, STEEL); m.quad(*[(*(c+a*u+b*f), z-.16) for a, b in sq(half, .11)], (0, 0, -1), STEEL)
    for i in (-1, 0, 1):
        q = c+3.3*i*u; box(m, *q, u, sq(.42, .1), z-1.05, z-.2, BLACK, BLACK)
        for s in (-1, 1):
            n = f*s; right = np.array([-n[1], n[0]]); go = np.dot(u*i, right) > .5 or i == 0 and s > 0; o = q+n*.115; at_ = lambda a, b: (*(o+right*a), z-.62+b); face = (*n, 0)      # seen by those who drive against n
            if go: m.quad(at_(-.05, .28), at_(.05, .28), at_(.05, -.02), at_(-.05, -.02), face, GO, kind=5); m.tri(at_(-.2, -.02), at_(.2, -.02), at_(0, -.28), face, GO, kind=5)
            else:
                for k in (-1, 1): m.quad(at_(-.25*k-.05, .25), at_(-.25*k+.05, .25), at_(.25*k+.05, -.25), at_(.25*k-.05, -.25), face, STOP, kind=5)

def run(src):
    G = dtm(src); S = shore(src); water, _, _, level = masks(src); M = {(i, j): Mesh() for i in range(3) for j in range(3)}
    ground = lambda x, y: float(at(G, np.array([[x, y]]))[0])
    D = decks(src); F, stats = floats(src); piles = 0
    all_decks = shapely.union_all([p for p, _ in D]); wet = water | raster([all_decks])
    T, top_z, path, *_ = terrace(src); smooth = nd.gaussian_filter(G, 4); under = top_z-1.2
    def level_with(x, y, h):        # beside the terrace, and near its height, a pile deck is flush with it
        return top_z-.03 if abs(h-top_z) < 1.5 and T.distance(shapely.Point(x, y)) < 10 else h
    for poly, z in D:
        flat = z is not None; h = (lambda x, y, z=z: z) if flat else (lambda x, y: level_with(x, y, float(at(smooth, np.array([[x, y]]))[0]))); thick = 1.2
        if flat: slab(M, poly, h, thick, CONCRETE, FASCIA, UNDER)
        else:
            for p in parts(poly.difference(T)): slab(M, p, h, thick, CONCRETE, FASCIA, UNDER, step=5)
            for (i, j), m in M.items(): fill(m, poly.intersection(T).intersection(shapely.box(i*LEAF, j*LEAF, (i+1)*LEAF, (j+1)*LEAF)), lambda x, y: under, -1, UNDER)
            h = lambda x, y, h=h: under if T.buffer(1).contains(shapely.Point(x, y)) else h(x, y)-1.2; thick = 0
        ring = shapely.geometry.polygon.orient(poly).exterior
        for s in np.arange(1, ring.length, 7.):
            a, b = np.array(ring.interpolate(s-.3).coords[0]), np.array(ring.interpolate(s+.3).coords[0]); t = (b-a)/(np.linalg.norm(b-a) or 1); n = np.array([t[1], -t[0]]); p = (a+b)/2
            o = (p+3*n).round().astype(int)
            if not (0 <= o[0] <= SRC and 0 <= o[1] <= SRC and water[o[1], o[0]]): continue       # piles only where the edge is over open water
            q = p-.6*n; box(leaf(M, q), *q, t, [(-.4, -.4), (.4, -.4), (.4, .4), (-.4, .4)], -1.5, h(*q)-thick, PILE); piles += 1
    inf = vec('osm_infrastructure', src); pier = shapely.union_all(inf.geometry[inf['class'] == 'pier'].values).buffer(1); boom = 0; rafts = []
    # a float that no map has: on the Fraser always logs; elsewhere only in a field of many rafts as uneven as logs (one uneven deck alone is a barge)
    south = parse(src)[1] < 5452000; loose = [p for p, _ in F if p.area > 80 and not p.intersects(pier) and (south or not p.distance(pier) <= 40)]
    def beached(p): q = shapely.get_coordinates(shapely.segmentize(p.exterior, 1.)).round().astype(int).clip(0, SRC-1); return (S[0][q[:, 1], q[:, 0]] < 4).mean() > .25
    if not south: strips = [p for p in loose if beached(p)]; F = [f for f in F if not any(f[0] is p for p in strips)]; loose = [p for p in loose if not any(p is q for q in strips)]          # a strip of wet beach is no float
    if not south: logs_ = [p for p in loose if rough(src, p) > .05]; field = [g for g in shapely.get_parts(shapely.union_all(logs_).buffer(60)) if sum(p.area for p in logs_ if p.intersects(g)) > 2000]; loose = [p for p in loose if any(p.intersects(g) for g in field)]
    for poly, z in F:
        if any(poly is p for p in loose): boom += logs(M, poly, level); rafts.append(poly.buffer(2))
        else: slab(M, poly, lambda x, y, z=z: z, z-level+.25, TIMBER, TIMBER_SIDE)
    W, err, _ = walls(G, openwater(src), level, terrace(src)); wall_m = 0; near_deck = raster([all_decks], 2.5)
    parks = vec('city_parks_polygon_representation', src); stone = shapely.union_all(parks.geometry[parks.park_name.isin(STONE)].values).buffer(30); rim = path.buffer(.12); shapely.prepare(stone); shapely.prepare(rim); capped = 0
    for Q, N, top in W:
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; wall_m += along[-1]; cut = shapely.contains_xy(stone, Q[:, 0], Q[:, 1]); by = shapely.contains_xy(rim, Q[:, 0], Q[:, 1])
        # along a path: a coping half a metre wide that starts at the path's edge, level with it; elsewhere the old broad one that covers the bank's edge
        out = np.where(by, .5, .45); face = Q+out[:, None]*N; back = np.where(by[:, None], Q-.05*N, Q-1.5*N); z = top+np.where(by, .03, .05); bz = np.where(by, z, at(G, back)+.05)
        for k in range(len(Q)-1):
            m = leaf(M, (Q[k]+Q[k+1])/2); a, b = (*face[k], z[k]), (*face[k+1], z[k+1]); o = (*(N[k]+N[k+1]), 0); s0, s1 = along[k], along[k+1]; granite = cut[k] and cut[k+1]; capped += by[k]*(s1-s0)
            m.quad((*face[k], -1.5), (*face[k+1], -1.5), b, a, o, GRANITE if granite else WALL, ((s0, -1.5), (s1, -1.5), (s1, z[k+1]), (s0, z[k])), 1 if granite else 3)
            i = ((Q[k]+Q[k+1])/2).round().astype(int).clip(0, SRC)
            if not near_deck[i[1], i[0]]: w = np.linalg.norm(face-back, axis=1); m.quad(a, b, (*back[k+1], bz[k+1]), (*back[k], bz[k]), (0, 0, 1), GRANITE if granite else CAP, ((s0, 0), (s1, 0), (s1, w[k+1]), (s0, w[k])), 2 if granite else 4)
        for k, d in ((0, Q[0]-Q[1]), (len(Q)-1, Q[-1]-Q[-2])):      # close the ends
            leaf(M, Q[k]).quad((*face[k], -1.5), (*back[k], -1.5), (*back[k], bz[k]), (*face[k], z[k]), (*d, 0), GRANITE if cut[k] else WALL, ((0, -1.5), (.5, -1.5), (.5, bz[k]), (0, z[k])), 1 if cut[k] else 3)
    arches = gantries(src)
    for c, u, z, half in arches: arch(leaf(M, c), c, u, z, half, ground)
    B = boats(src, [p for p, _ in F]); rng = np.random.default_rng(1)
    raft = shapely.union_all(rafts)
    for p, u, length in B:
        if raft.contains(shapely.Point(p)): continue          # logs that stick out, no boat
        hull(leaf(M, p), p, u, length, rng)
    tris = 0
    def write(out):
        nonlocal tris; kids = []
        for name in leaves(src):
            e, n = np.subtract(parse(name), parse(src))//LEAF; m = M[e, n]
            if not m.P: continue
            p = m.prim(name, src); tiles.glb(out/'0'/f'{name}.glb', [p], name); o = np.array(corner(name)); tris += len(p['indices'])//3
            kids.append(tiles.within(tiles.node(p['POSITION'].min(0)+o, p['POSITION'].max(0)+o, 0, f'0/{name}.glb'), 4000))
        if not kids: return None
        lo = np.min([np.subtract(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0)
        hi = np.max([np.add(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0)
        return tiles.node(lo, hi, 1000, None, kids, 'ADD')
    tiles.publish('shoreworks', src, write)
    print(json.dumps(dict(tris=tris, decks=[(round(p.area), z if z is None else round(z, 2)) for p, z in D], floats=len(F), logs=boom, float_m2=round(sum(p.area for p, _ in F)),
                          **stats, piles=piles, gantries=len(arches), wall_m=round(float(wall_m)), beside_path_m=round(float(capped)), wall_smooth_err=round(err, 2), boats=len(B))))
if __name__ == '__main__': run(sys.argv[1])
