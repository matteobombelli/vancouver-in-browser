"""Vehicles: python -m pipeline.cars.pack [SRC ...]
Real ones are fitted to the LiDAR returns 0.3-4 m above streets, lanes, surface car parks and driveways; a few are
invented at parking meters and motorcycle bays (flagged). Cars on car-park roofs come from decks.py. Each tile becomes data/work/S8/parts/SRC.npy, merged into cars.bin."""
import sys, json, time, numpy as np, pandas as pd, geopandas as gpd, shapely, laspy
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pipeline.common.grid import RAW, WORK, OUT, SRC, SLICE, parse, world
from pipeline.streets import pack as streets
from pipeline.streets.pack import HALF, U, Ground, vectors, surfaces, polygons, centre_lines, junctions, zones, cross_sections

ORIGIN, SCALE, TILT = (-7600, -10, -6800), 0.02, 0.002
KINDS = ['hatchback', 'sedan', 'suv', 'van', 'pickup', 'truck', 'bus', 'motorcycle']
#          length range   width  height of the model (viewer/src/layers/cars.ts draws these)
SIZE = dict(hatchback=((3.8, 4.5), 1.80, 1.50), sedan=((4.4, 5.1), 1.84, 1.45), suv=((4.2, 5.1), 1.92, 1.74), van=((4.6, 6.0), 2.00, 2.20),
            pickup=((5.1, 6.2), 2.00, 1.92), truck=((6.0, 10.0), 2.40, 3.20), bus=((11.0, 18.0), 2.60, 3.15), motorcycle=((2.1, 2.1), 0.80, 1.20))
COLOURS = ['white', 'silver', 'grey', 'black', 'blue', 'red', 'green', 'beige']
INVENTED, MOVING = 1, 2
REC = np.dtype([('x', '<i4'), ('y', '<i4'), ('z', '<i4'), ('heading', '<u2'), ('pitch', 'i1'), ('roll', 'i1'),
                ('kind', 'u1'), ('length', 'u1'), ('height', 'u1'), ('colour', 'u1'), ('flags', 'u1'), ('seed', 'u1')])
PARTS = WORK/'S8/parts'

def unit(v): return v/np.maximum(np.linalg.norm(v), 1e-9)
def left(d): return np.array([-d[1], d[0]])

def footprint(c, d, L, W):
    n = left(d)
    return shapely.Polygon([c+d*L/2+n*W/2, c-d*L/2+n*W/2, c-d*L/2-n*W/2, c+d*L/2-n*W/2])

class Tile:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); load, r = vectors(src); s.load = load; s.G = Ground(src)
        # the crosswalks exactly where streets paints them: note every crossing-sized rectangle it asks for
        seen, real = [], streets.across
        def spy(c, t, n, lo, hi, along, width):
            g = real(c, t, n, lo, hi, along, width)
            if width == 3 and along == 0 and hi-lo > 3: seen.append(g)
            return g
        _, closed, walk = surfaces(load, r)
        streets.across = spy
        try: streets.paint(load, r, closed, closed)
        finally: streets.across = real
        s.closed, s.walk = closed, walk
        s.cross = U(seen).intersection(closed)
        infra = load('osm_infrastructure'); infra = infra[(infra['class'] == 'parking') & infra.geom_type.str.contains('Polygon')]
        surface = infra[infra.source_tags.astype(str).str.contains('"parking": "surface"')]
        s.lots = U(surface.geometry); s.lot_list = polygons(s.lots)
        s.lanes = U(shapely.buffer(load('city_lanes').geometry.values, 3.2))
        drive = r[r['class'].eq('service') & r.subclass.astype(str).isin(['driveway', 'parking_aisle'])]
        s.drive = U(shapely.buffer(drive.geometry.values, 2.8))
        s.lines = centre_lines(r)
        J = junctions(s.lines); cross_sections(s.lines, closed, U(zones(s.lines, J))); s.junctions = [c for c, _, _ in J]
        s.lt = shapely.STRtree([l.g for l in s.lines])
        ow = r[(r.oneway != 0) & r['class'].isin(list(HALF))]
        s.ow = [g if o > 0 else g.reverse() for g, o in zip(ow.geometry, ow.oneway)]; s.owt = shapely.STRtree(s.ow)
        alley = r[r['class'].eq('service')]; s.alleys = alley.geometry.values; s.at = shapely.STRtree(s.alleys)
        fp = gpd.read_file(WORK/'slice/fp.gpkg') if src == SLICE else load('city_building_footprints_2015')
        s.fp = fp.geometry.values; s.fpt = shapely.STRtree(s.fp)
        s.region = U([closed.buffer(.4), s.lanes, s.drive, s.lots]).difference(U(shapely.buffer(s.fp, .5, quad_segs=2)))
        for g in (s.closed, s.walk, s.cross, s.lots, s.lanes, s.region): shapely.prepare(g)

    def flow(s, p, d):
        """One-way traffic at p on a street running along d: +1 with d, -1 against, 0 two-way."""
        for i in s.owt.query(shapely.Point(p), predicate='dwithin', distance=9):
            g = s.ow[i]; a = g.project(shapely.Point(p)); v = shapely.get_coordinates(g.interpolate([max(a-3, 0), min(a+3, g.length)])); v = unit(v[1]-v[0])
            if abs(v@d) > .85: return int(np.sign(v@d))
        return 0

    def road(s, p, axis=None):
        """Nearest street centre line (the one best matching `axis` near junctions): direction, offset of p from the true centre (left +), width."""
        best = None
        for i in s.lt.query(shapely.Point(p), predicate='dwithin', distance=16):
            l = s.lines[i]; a = l.g.project(shapely.Point(p)); q, t, n = l.at([a]); q, t, n = q[0], t[0], n[0]
            off = (p-q)@n - np.interp(a, l.s, l.c); W = float(np.interp(a, l.s, l.W))
            cost = max(abs(off)-W/2, 0)*3+abs(off)*.15+(0 if axis is None else (1-abs(axis@t))*8)
            if best is None or cost < best[0]: best = (cost, t, off, W, n, abs(off) <= W/2+1.5)
        return best and best[1:]

    def context(s, p):
        """(where, long axis) at p: street, lot, lane or drive."""
        if shapely.contains_xy(s.lots, *p) and not shapely.contains_xy(s.closed, *p): return 'lot'
        rd = s.road(p)
        if rd and rd[4] and shapely.contains_xy(s.closed, *p): return 'street'
        if shapely.contains_xy(s.lanes, *p): return 'lane'
        return 'drive'

    def axis(s, p, where, pca):
        """The direction cars line up with at p."""
        if where == 'street': return s.road(p, pca)[0]
        if where == 'lot':
            lot = min(s.lot_list, key=lambda q: q.distance(shapely.Point(p)))
            c = shapely.get_coordinates(lot.minimum_rotated_rectangle); a = unit(c[1]-c[0]); return a
        i = s.at.nearest(shapely.Point(p))
        g = s.alleys[i]; a = g.project(shapely.Point(p)); v = shapely.get_coordinates(g.interpolate([max(a-3, 0), min(a+3, g.length)]))
        return unit(v[1]-v[0]) if np.linalg.norm(v[1]-v[0]) > .1 else pca

def cut(u, n, lo, hi):
    """Split positions for n vehicles in a row: the thinnest slice near each even division."""
    edges = np.arange(lo, hi+.25, .25); h = np.histogram(u, edges)[0].astype(float); h = np.convolve(h, [.25, .5, .25], 'same')
    mid = (edges[:-1]+edges[1:])/2; L = hi-lo; out = []
    for k in range(1, n):
        x = lo+L*k/n; near = np.flatnonzero(np.abs(mid-x) < min(1.0, L/n*.35))
        out.append(mid[near[np.argmin(h[near]+np.abs(mid[near]-x)*.3)]] if len(near) else x)
    return out

def split(uv, h, idx, lot, out, depth=0):
    """Cut one blob (in the local frame: u along the street, v across) into single vehicles: (indices, long axis is v)."""
    if len(idx) < 10 or depth > 6: return
    u, v = uv[idx].T; lo = np.array([np.percentile(u, 2), np.percentile(v, 2)]); hi = np.array([np.percentile(u, 98), np.percentile(v, 98)]); ext = hi-lo
    tall = h[idx] > 2.35
    big = tall.mean() > .5 and 5.5 < ext.max() < 19 and 1.6 < ext.min() < 3.6 and np.std(h[idx][tall]) < .4
    if big: out.append((idx, ext[1] > ext[0])); return
    def by(a, unit_, n=None):
        n = n or max(2, int(round((ext[a]+.6)/unit_)))
        cuts = [-1e9, *cut(uv[idx, a], n, lo[a], hi[a]), 1e9]
        for x, y in zip(cuts[:-1], cuts[1:]): split(uv, h, idx[(uv[idx, a] >= x) & (uv[idx, a] < y)], lot, out, depth+1)
    if lot:                                                          # rows may run either way
        s, l = int(np.argmin(ext)), int(np.argmax(ext))
        if ext[s] > 6.2: return by(s, 5.3)
        if ext[s] > 3.3: return by(l, 2.6) if ext[l] > 3.3 else out.append((idx, s == 1))
        if ext[l] > 5.8: return by(l, 5.2)
        out.append((idx, l == 1))
    else:
        if ext[1] > 3.1: return by(1, 2.6)
        if ext[0] > 5.8: return by(0, 5.3)
        out.append((idx, False))

def detect(t):
    """Fitted vehicles from the returns: list of dicts."""
    f = laspy.read(RAW/'slice_las'/f'{t.src}.las')
    x, y, z = (np.asarray(v) for v in (f.x, f.y, f.z)); c = np.asarray(f.classification); inten = np.asarray(f.intensity)
    low = np.flatnonzero(c == 0); P = np.c_[x[low], y[low]]; h = z[low]-t.G(P)
    ok = (h > .35) & (h < 12) & (P[:, 0] >= t.e0) & (P[:, 0] < t.e0+SRC) & (P[:, 1] >= t.n0) & (P[:, 1] < t.n0+SRC)
    P, h, inten = P[ok], h[ok], inten[low][ok]
    last = (np.asarray(f.return_number) == np.asarray(f.number_of_returns))[low][ok]
    everything = cKDTree(P), P, h, np.asarray(f.number_of_returns)[low][ok] > 1, last
    # canopy overhead: there, anything above car height is leaves
    cell = ((P-[t.e0, t.n0])//1).astype(int); N = SRC+1
    above = np.zeros((N, N)); np.add.at(above, tuple(cell[(h > 4.2)].T), 1)
    canopy = above[tuple(cell.T)] >= 2
    ok = (h < 4.0) & ~(canopy & (h > 2.2)) & shapely.contains_xy(t.region, *P.T)
    P, h, inten = P[ok], h[ok], inten[ok]
    pairs = cKDTree(P).query_pairs(.85, output_type='ndarray')
    lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(P), len(P))), directed=False)[1]
    order = np.argsort(lab, kind='stable'); starts = np.flatnonzero(np.r_[True, np.diff(lab[order]) != 0])
    trees = t.load('city_public_trees'); tt = cKDTree(shapely.get_coordinates(trees.geometry)) if len(trees) else None
    cars = []; why = dict(small=0, shape=0, tree=0, foliage=0)
    for g in np.split(order, starts[1:]):                            # one loop per blob, not per point
        if len(g) < 10: continue
        q = P[g]; mid = q.mean(0); w, vec = np.linalg.eigh(np.cov((q-mid).T)); pca = vec[:, 1] if w[1] > 2.5*w[0] else None
        where = t.context(mid); a = t.axis(mid, where, pca)
        if a is None: a = vec[:, 1]
        uv = np.c_[(q-mid)@a, (q-mid)@left(a)]; pieces = []
        split(uv, h[g], np.arange(len(g)), where == 'lot', pieces)
        for idx, turned in pieces:
            car = fit(t, q[idx], h[g][idx], inten[g][idx], a, turned, uv[idx])
            if isinstance(car, str): why[car] += 1; continue
            if tt is not None and car['L'] < 4.0 and car['pts'] < 45 and tt.query(car['c'])[0] < 1.0: why['tree'] += 1; continue
            if foliage(car, *everything): why['foliage'] += 1; continue
            cars.append(car)
    return cars, why

def foliage(car, tree, P, h, multi, last):
    """Mostly split returns means leaves, unless it is a car under a tree: a crown overhead AND a flat hard surface at car height."""
    i = np.array(tree.query_ball_point(car['c'], np.hypot(car['L'], car['W'])/2), int); r = P[i]-car['c']
    i = i[(np.abs(r@car['d']) < car['L']/2) & (np.abs(r@left(car['d'])) < car['W']/2)]
    low = i[h[i] < 2.6]
    if not len(low) or multi[low].mean() <= .5: return False
    hard = i[last[i] & (h[i] >= 1.2) & (h[i] <= 2.0)]; best = hard[:0]
    for x in h[hard]:                                                # the fullest 25 cm slice
        k = hard[(h[hard] >= x) & (h[hard] < x+.25)]
        if len(k) > len(best): best = k
    flat = len(best) >= 6 and np.ptp((P[best]-car['c'])@car['d']) >= 1.2 and len(best) >= .35*(h[low] >= 1.0).sum()
    return not (flat and (h[i] >= 3).sum() >= 6)

def fit(t, q, h, inten, a, turned, uv):
    """A rotated box round one vehicle, its kind, and which way it faces."""
    if len(q) < 10: return 'small'
    if turned: a, uv = left(a), np.c_[uv[:, 1], -uv[:, 0]]
    lo = np.percentile(uv, 2, axis=0); hi = np.percentile(uv, 98, axis=0); ext = hi-lo
    c = q.mean(0); c = c+a*((lo[0]+hi[0])/2-uv[:, 0].mean())+left(a)*((lo[1]+hi[1])/2-uv[:, 1].mean())
    H = float(np.percentile(h, 96))+.04; L = float(ext[0])+.35; tall = h > 2.35
    bigv = tall.mean() > .5 and L > 5.8
    if L < 2.7 or ext[1] < .85: return 'small'
    if len(q)/max(L*(ext[1]+.3), 1) < 1.2: return 'shape'
    if H < 1.12 or (h > .85).mean() < .3: return 'shape'             # planters, kerb clutter
    if not bigv and (H > 2.75 or (h > 2.45).mean() > .15 or ext[1] > 3.2): return 'tree'
    where = t.context(c)
    u = uv[:, 0]-(lo[0]+hi[0])/2
    roof = h > min(H, 2.4)*.82; lean = np.median(u[roof]) if roof.sum() > 3 else 0.
    front = -1 if lean > .12 else 1                                  # the cabin sits behind the middle
    moving = False
    if where == 'street':
        d, off, W, n, _ = t.road(c, a)
        if abs(a@d) > .9:
            sign = t.flow(c, d) or (-1 if off > 0 else 1)            # keep right
            front = sign*(1 if a@d > 0 else -1)
    heading = a*front; u = u*front
    edge = lambda s: np.percentile(h[s], 92) if s.sum() > 2 else 0.
    tail, nose = edge(u < -L*.28), edge(u > L*.28)
    mL, mH, fixed = L, H, False
    if bigv and H > 2.6: kind = 'bus' if L >= 10.3 and where == 'street' else 'truck' if L >= 5.8 else 'van'
    elif H >= 2.05: kind = 'van'
    elif L > 6.4: return 'shape'
    elif L >= 5.0 and H > 1.7 and 0 < tail < H-.5: kind, fixed = 'pickup', True
    elif H > 1.66: kind = 'suv'
    elif L < 4.0 or tail > H-.3: kind = 'hatchback'
    else: kind = 'sedan'
    if kind == 'truck' and L < 6.0: kind = 'van'
    if where == 'street':
        d, off, W, n, _ = t.road(c, a)
        edge_d = shapely.distance(shapely.Point(c), shapely.boundary(t.closed))
        moving = bool(edge_d > 2.4 or kind == 'bus')
        if moving and abs(a@d) > .97:                                # settle into the lane
            lanes = int(np.clip(round(W/3.2), 1, 6)); centres = -W/2+W/lanes*(np.arange(lanes)+.5)
            k = centres[np.argmin(np.abs(centres-off))]
            if abs(k-off) <= .6: c = c+n*(k-off)
    (lmin, lmax), W_, H_ = SIZE[kind]
    return dict(c=c, d=heading, kind=kind, L=float(np.clip(L, lmin, lmax)), H=float(np.clip(H, H_*.9, H_*1.12)), W=W_,
                mL=mL, mH=mH, fixed=fixed or kind in ('bus', 'truck') or mH >= 2.05,
                flags=MOVING if moving else 0, pts=len(q), inten=float(np.percentile(inten, 60)), where=where)

MIX = dict(suv=.40, sedan=.25, hatchback=.20, pickup=.08, van=.07)

def settle(cars, seed):
    """Sparse returns rarely tell a sedan from a crossover: keep what length and height clearly show, deal the rest to the local mix."""
    rng = np.random.default_rng(seed); light = [c for c in cars if c['kind'] not in ('bus', 'truck')]
    want = {k: v*len(light) for k, v in MIX.items()}; doubt = []
    for c in light:
        L, H = c['mL'], c['mH']
        if not c['fixed']:
            if H >= 1.85 and L < 4.8: c['kind'] = 'suv'
            elif H < 1.4 and L >= 4.5: c['kind'] = 'sedan'
            elif H < 1.5 and L < 3.7: c['kind'] = 'hatchback'
            else: doubt.append(c); continue
        want[c['kind']] -= 1
    for i in rng.permutation(len(doubt)):
        c = doubt[i]; L, H = c['mL'], c['mH']
        may = [k for k, ok in dict(suv=H >= 1.3, sedan=L >= 3.8 and H < 1.75, hatchback=L < 4.6 and H < 1.8,
                                   pickup=L >= 4.4 and H >= 1.55, van=H >= 1.85).items() if ok] or ['suv']
        w = np.array([max(want[k], 0) for k in may])
        c['kind'] = str(rng.choice(may, p=w/w.sum())) if w.sum() else may[0]
        want[c['kind']] -= 1
    for c in light:
        (lo, hi), W, H = SIZE[c['kind']]
        c.update(L=float(np.clip(c['mL'], lo, hi)), H=float(np.clip(c['mH'], H*.9, H*1.12)), W=W)

class Placed:
    """Accepted vehicles: nothing overlaps them, a building or (mostly) a crosswalk, and all four wheels are on one surface."""
    def __init__(s, t): s.t, s.cars, s.cells, s.why = t, [], {}, dict(overlap=0, building=0, crosswalk=0, sidewalk=0, warp=0)

    def near(s, c):
        i, j = (c//20).astype(int)
        return [o for a in range(i-1, i+2) for b in range(j-1, j+2) for o in s.cells.get((a, b), [])]

    def add(s, car, count=True):
        t = s.t; d = car['d']; n = left(d); c = car['c']; reason = None
        for _ in range(6):                                           # small nudges clear a neighbour or the pavement
            box = footprint(c, d, car['L'], car['W']); push = np.zeros(2); reason = None
            for o in s.near(c):
                if box.distance(o['box']) < .08:
                    over = box.buffer(.08).intersection(o['box'])
                    if over.area > 1e-4:
                        away = c-o['c']; bx = shapely.get_coordinates(over)
                        du, dv = np.ptp(bx@d)+.05, np.ptp(bx@n)+.05
                        push = d*np.sign(away@d)*du if du/car['L'] < dv/car['W'] else n*np.sign(away@n)*dv; reason = 'overlap'; break
            if reason is None:
                for i in t.fpt.query(box, predicate='dwithin', distance=.1):
                    q = shapely.get_coordinates(shapely.shortest_line(shapely.Point(c), t.fp[i]))[1]
                    push = unit(c-q)*.35; reason = 'building'; break
            if reason is None and not shapely.contains_xy(t.lots, *c):
                on = box.intersection(t.walk)
                if on.area > .15:
                    q = shapely.get_coordinates(on.centroid)[0]
                    push = n*np.sign((c-q)@n)*min(on.area/car['L']+.1, .6); reason = 'sidewalk'
            if reason is None: break
            if np.hypot(*(c+push-car['c'])) > (1.5 if reason == 'overlap' else 1.2): break
            c = c+push
        if reason == 'sidewalk' and box.intersection(t.walk).area < .12*box.area: reason = None
        if reason is None and box.intersection(t.cross).area > (1.0 if car['flags'] & MOVING else 2.5): reason = 'crosswalk'
        if reason is None:
            stand = wheels(t, c, d, car['L'], car['W'], car['kind'])
            if stand is None: reason = 'warp'
        if reason:
            if count: s.why[reason] += 1
            return False
        car.update(c=c, box=box, z=stand[0], pitch=stand[1], roll=stand[2])
        s.cars.append(car); s.cells.setdefault(tuple((c//20).astype(int)), []).append(car)
        return True

def contacts(c, d, L, W, kind):
    n = left(d); a = 0 if kind == 'motorcycle' else W/2-.14
    return np.array([c+d*f*L*.31+n*s*a for f in (1, -1) for s in (1, -1)])

def surface(t, xy):
    """Height of what is drawn: terrain, sidewalk 15 cm above it, road fill and paint just over it."""
    return t.G(xy)+np.where(shapely.contains_xy(t.walk, *xy.T), .15, .015*shapely.contains_xy(t.closed, *xy.T))

def wheels(t, c, d, L, W, kind):
    """Height at the centre, pitch and roll of the plane through the four wheel contacts; None if they won't sit on one."""
    w = contacts(c, d, L, W, kind); g = surface(t, w)
    z = g.mean(); front, back, lft, rgt = g[:2].mean(), g[2:].mean(), g[::2].mean(), g[1::2].mean()
    pitch = np.arctan((front-back)/(.62*L)); roll = 0. if kind == 'motorcycle' else np.arctan((lft-rgt)/(W-.28))
    fitted = z+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*L+np.array([1, -1, 1, -1])*np.tan(roll)*(W/2-.14)
    if np.abs(fitted-g).max() > .035 or abs(pitch) > .25 or abs(roll) > .12: return None
    return float(z), float(pitch), float(roll)

def invent(t, placed):
    """Parked cars at metered kerb spots the scan found empty (at most half), and motorcycles in their bays."""
    closed = shapely.boundary(t.closed); shapely.prepare(closed); junction = cKDTree(shapely.get_coordinates(t.junctions)) if t.junctions else None
    def kerb(p):
        """The kerb spot beside p: (point on the kerb, unit vector into the road, travel direction)."""
        rd = t.road(p)
        if not rd: return None
        d, off, W, n, _ = rd; side = 1 if off > 0 else -1
        q = p-n*off                                                  # on the true centre line
        hit = shapely.get_coordinates(shapely.LineString([q, q+n*side*(W/2+6)]).intersection(closed))
        if not len(hit): return None
        k = hit[np.argmin(np.hypot(*(hit-q).T))]
        if not 3 < np.hypot(*(k-q)) < W/2+2.5: return None
        sign = t.flow(k, d) or -side
        return k, -n*side, d*sign
    spots = []
    m = t.load('city_parking_meters')
    for p, head in zip(shapely.get_coordinates(m.geometry), m.meter_head):
        if not (t.e0 <= p[0] < t.e0+SRC and t.n0 <= p[1] < t.n0+SRC): continue
        for off in {'Single': [0], 'Twin': [-3, 3], 'Dual': [-3, 3]}.get(head, [-6, 0, 6]):
            k = kerb(p)
            if not k: continue
            q, inward, d = k; s = q+inward*1.15+d*off
            if any(np.hypot(*(s-o)) < 5 for o in spots) or (junction and junction.query(s)[0] < 14): continue
            spots.append(s)
    empty = []
    for s in spots:
        k = kerb(s)
        if not k: continue
        d = k[2]; box = footprint(s, d, 5.6, 2.0)
        if not any(box.distance(o['box']) < .3 for o in placed.near(s)): empty.append((s, d))
    rng = np.random.default_rng([t.e0, t.n0]); n = 0
    for i in rng.permutation(len(empty)):
        if n >= len(empty)//2: break
        s, d = empty[i]; kind = str(rng.choice(['sedan', 'suv', 'hatchback', 'pickup', 'van'], p=[.25, .4, .2, .08, .07]))
        (lo, hi), W, H = SIZE[kind]
        n += placed.add(dict(c=s, d=d, kind=kind, L=float(rng.uniform(lo, min(hi, lo+.5))), H=H, W=W, flags=INVENTED, pts=0, inten=-1, where='street'), False)
    bikes = 0
    for p in shapely.get_coordinates(t.load('city_motorcycle_parking').geometry):
        if not (t.e0 <= p[0] < t.e0+SRC and t.n0 <= p[1] < t.n0+SRC): continue
        k = kerb(p)
        if not k: continue
        q, inward, d = k; (L, _), W, H = SIZE['motorcycle']
        for j in range(int(rng.integers(2, 5))):
            nose = unit(inward+d*.7)                                 # backed in, angled
            bikes += placed.add(dict(c=q+inward*.95+d*(j-1.5)*1.25, d=nose, kind='motorcycle', L=L, H=H, W=W, flags=INVENTED, pts=0, inten=-1, where='street'), False)
    return dict(meter_spots=len(spots), empty=len(empty), invented_cars=n, motorcycles=bikes)

def one_way(t, cars):
    """Nothing on a one-way street faces against it, wherever the nudges left it."""
    for c in cars:
        if c['kind'] == 'motorcycle' or not shapely.contains_xy(t.closed, *c['c']): continue
        rd = t.road(c['c'], c['d'])
        if rd and rd[4] and abs(c['d']@rd[0]) >= .88 and t.flow(c['c'], rd[0])*(c['d']@rd[0]) < 0: c['d'] = -c['d']; c['pitch'] *= -1; c['roll'] *= -1

def colours(cars, seed):
    """Canadian mix; brighter laser returns get the lighter paints."""
    rng = np.random.default_rng(seed); n = len(cars)
    bright = np.array([c['inten'] if c['inten'] >= 0 else rng.uniform(25000, 55000) for c in cars])
    rank = np.argsort(np.argsort(bright+rng.normal(0, 2500, n)))/max(n-1, 1)
    for c, r in zip(cars, rank):
        u = rng.random()
        if r < .24: c['colour'] = 'black' if u < .9 else 'blue'
        elif r < .65: c['colour'] = str(rng.choice(['grey', 'blue', 'red', 'green'], p=[.52, .24, .2, .04]))
        elif r < .75: c['colour'] = 'silver' if u < .85 else 'beige'
        else: c['colour'] = 'white' if u < .92 else 'silver'
        if c['kind'] == 'bus': c['colour'] = 'white'
        if c['kind'] in ('van', 'truck') and u < .65: c['colour'] = 'white'

def records(t, cars):
    rec = np.zeros(len(cars), REC)
    xy = np.array([c['c'] for c in cars]); z = np.array([c['z'] for c in cars])
    for k, v, o in zip('xyz', world(xy[:, 0], xy[:, 1], z), ORIGIN): rec[k] = np.round((v-o)/SCALE)
    d = np.array([c['d'] for c in cars])
    rec['heading'] = np.round((np.arctan2(d[:, 0], d[:, 1]) % (2*np.pi))/(2*np.pi)*65536).astype(int) % 65536
    for k in ('pitch', 'roll'): rec[k] = np.clip(np.round([c[k]/TILT for c in cars]), -127, 127)
    rec['kind'] = [KINDS.index(c['kind']) for c in cars]; rec['length'] = np.round([c['L']*10 for c in cars])
    rec['height'] = np.round([c['H']*20 for c in cars]); rec['colour'] = [COLOURS.index(c['colour']) for c in cars]
    rec['flags'] = [c['flags'] for c in cars]; rec['seed'] = (xy[:, 0]*73+xy[:, 1]*151).astype(np.int64) % 256
    return rec

def merge():
    rec = np.concatenate([np.load(f) for f in sorted(PARTS.glob('*.npy'))])
    d = OUT/'cars'; d.mkdir(parents=True, exist_ok=True); (d/'cars.bin').write_bytes(rec.tobytes())
    json.dump(dict(file='cars.bin', count=len(rec), stride=rec.itemsize, origin=ORIGIN, scale=SCALE,
                   fields=[[k, rec.dtype[k].str, rec.dtype.fields[k][1]] for k in rec.dtype.names],
                   units=dict(kind=KINDS, colour=COLOURS, length=0.1, height=0.05, tilt=TILT, heading='65536 per turn, compass, the front',
                              flags=dict(invented=INVENTED, moving=MOVING))), open(d/'cars.json', 'w'))
    return len(rec)

def run(src):
    start = time.time(); t = Tile(src); found, why = detect(t)
    settle(found, list(parse(src))); placed = Placed(t)
    for car in sorted(found, key=lambda c: -c['pts']): placed.add(car)
    real = len(placed.cars); extra = invent(t, placed); cars = placed.cars
    one_way(t, cars); colours(cars, list(parse(src)))
    from pipeline.cars.decks import find
    up = [dict(c) for c in find(src)[2]]                             # car-park roofs, dealt and painted on their own seed
    if up: settle(up, [*parse(src), 18]); colours(up, [*parse(src), 18])
    PARTS.mkdir(parents=True, exist_ok=True); np.save(PARTS/f'{src}.npy', records(t, cars+up))
    stats = dict(on_decks=len(up), candidates=len(found), real=real, rejected_shape=why, rejected_place=placed.why, **extra,
                 where=pd.Series([c['where'] for c in cars[:real]]).value_counts().to_dict(),
                 moving=sum(bool(c['flags'] & MOVING) for c in cars), kinds=pd.Series([c['kind'] for c in cars]).value_counts().to_dict())
    print(src, stats, f'in {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
    print('merged', merge())
