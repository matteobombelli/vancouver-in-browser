"""Parked vehicles: python -m pipeline.cars.pack SRC [SRC ...]
Real ones are fitted to the LiDAR returns 0.3-4 m above streets, lanes, surface car parks and driveways. Nothing stands in traffic:
a car seen at a kerb is snapped to it and aligned; one seen in a travel lane (or anywhere nobody may park) goes to a free kerb space
nearby or is dropped. Kerb spaces, lane garage pads, driveways and the bays of car parks (bays.py) that the scan found empty are filled to a
plausible share (flag INVENTED), seeded from position. Run it after pipeline.yards.pack, which draws the driveways, and pipeline.ground.paint, which knows what is paved. Cars on car-park roofs come from decks.py. Output: parts.publish('cars', ...), one small record per vehicle."""
import sys, json, time, zlib, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.ndimage import maximum_filter
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pipeline.common.scan import read as scan_read
from pipeline.common.footprints import footprints as outlines
from pipeline.common.landmarks import low
from pipeline.common.ground import height, padded, PAD as GPAD
from pipeline.common import parts
from pipeline.common.grid import WORK, OUT, SRC, parse
from pipeline.streets import pack as streets
from pipeline.streets.pack import HALF, U, Ground, Lift, vectors, polygons, centre_lines, junctions, zones, cross_sections
from pipeline.streets.ways import LANE_HALF, of
from pipeline.ground.paint import C
from PIL import Image
from pipeline.furniture.towns import lane_lines, records as with_towns
from pipeline.cars.bays import DEEP, WIDE, bays, lots, share
from pipeline.pylons.clear import feet
from pipeline.trees.read import standing

KINDS = ['hatchback', 'sedan', 'suv', 'van', 'pickup', 'truck', 'bus', 'motorcycle']
#          length range   width  height of the model (viewer/src/layers/cars.ts draws these)
SIZE = dict(hatchback=((3.8, 4.5), 1.80, 1.50), sedan=((4.4, 5.1), 1.84, 1.45), suv=((4.2, 5.1), 1.92, 1.74), van=((4.6, 6.0), 2.00, 2.20),
            pickup=((5.1, 6.2), 2.00, 1.92), truck=((6.0, 10.0), 2.40, 3.20), bus=((11.0, 18.0), 2.60, 3.15), motorcycle=((2.1, 2.1), 0.80, 1.20))
COLOURS = ['white', 'silver', 'grey', 'black', 'blue', 'red', 'green', 'beige']
PLACES = ['kerb', 'lot', 'lane', 'drive', 'deck']
INVENTED = 1
MIX = dict(suv=.40, sedan=.25, hatchback=.20, pickup=.08, van=.07)
PAD = 14                    # placed this far into the neighbours so two tiles agree along their edge; only our own are written
GAP = .12                   # kerb to car
BAND = 2.55                 # kerb lane: nearer the kerb than this is parking, further is travel
PITCH = 6.2                 # metres of kerb per space
RESIDENTIAL = {'R1', 'R3', 'R4', 'R5', 'RT', 'RM', 'RA', 'RR', 'FSD'}
SCALE, YSCALE, OFF, ROLL, TILT = .025, .01, 40, .0171, .002
REC = np.dtype([('x', '<u2'), ('z', '<u2'), ('y', '<u2'), ('hp', '<u2'), ('pitch', 'i1'), ('kc', 'u1'), ('length', 'u1'), ('rh', 'u1')])
FULL = {'': .45/.88, 'CNV': .4, 'ubc': .3, 'DNV': .2, 'DWV': .2, 'nv': .2, 'ri': .2, 'by': .35, 'nw': .35, 'wv': .2}      # how much of a quiet street's kerb is taken; in the suburbs cars stand on driveways
CANON = np.array([.917, .399])   # which way along a kerb counts up (bearing 66: far from both street grids and their normals)
EMPTY = shapely.Polygon()
HARD = 'lot asphalt lane plaza deck drive apron pier gravel white yellow'.split()      # classes of pipeline.ground.paint that cars stand on
GRID = np.array([[u, v] for u in np.linspace(0, 1, 9) for v in np.linspace(0, 1, 5)])

def unit(v): return v/np.maximum(np.linalg.norm(v), 1e-9)
def left(d): return np.array([-d[1], d[0]])
def union(g): return U(g) if len(g) else EMPTY

def footprint(c, d, L, W):
    n = left(d)
    return shapely.Polygon([c+d*L/2+n*W/2, c-d*L/2+n*W/2, c-d*L/2-n*W/2, c+d*L/2-n*W/2])

def dice(*key):
    """Three numbers in [0, 1) that depend on the key only."""
    return np.random.default_rng([int(k) & 0xffffffff for k in key]).random(3)

class Tile:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); load, r = vectors(src); W = of(src); closed, walk = s.closed, s.walk = W.closed, W.walk; load = s.load = with_towns(load, closed); s.G = Ground(src); s.far = height(src); s.lift = Lift(W.low); s.apron = W.apron
        # the crosswalks exactly where streets paints them: note every crossing-sized rectangle it asks for
        seen, real = [], streets.across
        def spy(c, t, n, lo, hi, along, width):
            g = real(c, t, n, lo, hi, along, width)
            if width == 3 and along == 0 and hi-lo > 3: seen.append(g)
            return g
        streets.across = spy
        try: marks = streets.paint(load, r, closed, closed)[0] if len(r) else dict(green=EMPTY)
        finally: streets.across = real
        s.cross = union(seen).intersection(closed)
        infra = load('osm_infrastructure'); s.lots = union(list(lots(load)[0])); s.lot_list = polygons(s.lots)
        s.bays = bays(load, U([closed, walk])); s.lane_lines = lane_lines(load); s.lanes = W.lanes; service = r[r['class'].eq('service')]
        f = WORK/f'yards/{src}_ground.parquet'; y = gpd.read_parquet(f) if f.exists() else None; s.drives = [] if y is None else [p for g in y.geometry[y.kind.eq('drive')] for p in polygons(g)]
        s.drive = U([W.service, *s.drives])
        s.hard = U([closed, W.lanes, W.apron, W.drive, W.plaza, s.drive, *lots(load)[0]]).buffer(.05); shapely.prepare(s.hard)      # where a car may stand off the street, as the map has it
        f, *old = WORK/f'G3/class/{src}.png', WORK/f'ways/{src}.parquet', f; s.painted = np.isin(np.asarray(Image.open(f)), [C[k] for k in HARD]) if f.exists() and f.stat().st_mtime > max(o.stat().st_mtime for o in old if o.exists()) else None
        s.lines = centre_lines(r)
        J = junctions(s.lines); Z = zones(s.lines, J); cross_sections(s.lines, closed, union(Z))
        s.J = J; s.jt = cKDTree(shapely.get_coordinates([c for c, _, _ in J])) if J else None
        s.jbox = union(zones(s.lines, J))
        s.arm = [(shapely.intersection(s.lines[i].g, c.buffer(30)), shapely.intersection(s.lines[j].g, c.buffer(30))) for c, i, j in J]
        s.lt = shapely.STRtree([l.g for l in s.lines])
        ow = r[(r.oneway != 0) & r['class'].isin(list(HALF))]
        s.ow = [g if o > 0 else g.reverse() for g, o in zip(ow.geometry, ow.oneway)]; s.owt = shapely.STRtree(s.ow)
        s.alleys = service.geometry.values; s.at = shapely.STRtree(s.alleys)
        s.fp = np.concatenate([np.asarray(outlines(src).geometry.values, object), polygons(low(src))]); s.fpt = shapely.STRtree(s.fp)
        region = union([closed.buffer(.4), s.lanes, s.drive, s.lots])
        s.region = region.difference(union(shapely.buffer(s.fp, .5, quad_segs=2)))
        water = load('osm_water'); water = water[water.geom_type.str.contains('Polygon')]
        s.water = union(water.geometry.values)
        bridge = load('osm_roads'); bridge = bridge[bridge.is_bridge.astype(str).eq('True') & bridge['class'].isin([*HALF, 'motorway', 'service'])]
        room, piers = below(src); s.bridge = U([union(shapely.buffer(bridge.geometry.values, 7)).difference(room), piers])
        # --- where nobody parks at the kerb
        st = load('city_public_streets'); s.st = st.geometry.values; s.stt = shapely.STRtree(s.st)
        s.use = st.streetuse.to_numpy(); s.block = st.hblock.astype(str).to_numpy(); town = st.reindex(columns=['town']).town; s.full = dict(zip(s.block, town.map(FULL).fillna(FULL[''])))
        m = load('city_parking_meters').geometry.values; s.meters = shapely.get_coordinates(m); s.mt = cKDTree(s.meters) if len(m) else None
        mouths = []
        for g, w in [*((g, 3.0) for g in s.lane_lines), *((g, 3.0 if sub == 'alley' else 2.2) for g, sub in zip(service.geometry.values, service.subclass.astype(str)) if sub in ('alley', 'driveway', 'parking_aisle'))]:
            for p in shapely.get_parts(g):                           # carried 9 m past both ends, to reach the kerb
                c = shapely.get_coordinates(p)
                if len(c) < 2: continue
                on = shapely.contains_xy(closed, *c[[0, -1]].T)         # an end already on the street needs no help (nor reach the far kerb)
                c = np.vstack([c[0]+unit(c[0]-c[1])*(0 if on[0] else 9), c, c[-1]+unit(c[-1]-c[-2])*(0 if on[1] else 9)]); mouths.append(shapely.LineString(c).buffer(w, cap_style='flat'))
        hyd = shapely.get_coordinates(load('city_water_hydrants').geometry.values)
        gates = infra[(infra['class'] == 'parking_entrance') & (infra.geom_type == 'Point')].geometry.values
        green = marks['green'].buffer(.2) if not marks['green'].is_empty else EMPTY
        cyc = union(shapely.buffer(r.geometry[r['class'].eq('cycleway')].values, 1.3))
        kerb_at = s.on_kerb
        rule = load('dnv_kerb_rules'); rule = rule[rule.kind.isin(['no parking', 'no stopping', 'bus zone', 'loading zone', 'commercial loading zone'])]
        s.no = dict(crosswalk=s.cross.buffer(1.), mouth=union(mouths+list(shapely.buffer(gates, 3.5))), hydrant=union([shapely.Point(kerb_at(p)).buffer(5.) for p in hyd]),
                    bike=union([green, cyc]), rule=union(shapely.buffer(rule.geometry.values, 2.2, cap_style='flat')), water=s.water)
        from pipeline.furniture.stops import table                   # OSM's stops and TransLink's, as furniture.pack puts them up
        od = load('osm_detail'); b = table(); b = b[(np.abs(b.e-s.e0-750) < 800) & (np.abs(b.n-s.n0-750) < 800)]
        zonesb = []
        for p, way, real in zip(b[['e', 'n']].to_numpy(float), b.way, b.real):       # 30 m before the stop, 6 m after, on its side of the street
            rd = s.road(p)
            if not rd: continue
            d, off, W, n, _ = rd; sign = s.flow(p, d) or (-1 if off > 0 else 1); side = 1 if off > 0 else -1; along = np.array([np.sin(np.radians(way)), np.cos(np.radians(way))]) @ d
            if not real and abs(along) > .5: sign = 1 if along > 0 else -1; side = -sign             # TransLink's points can lie across the street: the kerb on the right of the bus
            k = p-n*off+n*side*W/2; u = d*sign; inw = -n*side
            zonesb.append(shapely.Polygon([k-u*30-inw*1.5, k+u*6-inw*1.5, k+u*6+inw*3.5, k-u*30+inw*3.5]))
        s.no['bus'] = union(zonesb)
        s.keep = union(list(s.no.values()))
        s.travel = closed.buffer(-BAND, quad_segs=4); s.step = shapely.boundary(walk); shapely.prepare(s.step)
        trees = standing(src)[:, :2]
        if not len(trees) and (OUT/'trees/trees.bin').exists():      # the old single file, until trees are per tile
            h = json.loads((OUT/'trees/trees.json').read_text()); a = np.fromfile(OUT/'trees/trees.bin', np.dtype([(k, t) for k, t, _ in h['fields']]))
            o, k = h['origin'], h['scale']; trees = np.c_[491000+o[0]+k*a['x'], 5456000-o[2]-k*a['z']]
        poles = [shapely.get_coordinates(load('city_street_lighting_poles').geometry.values), shapely.get_coordinates(od[od.kind.isin(['power=pole', 'man_made=utility_pole'])].geometry.centroid.values)]
        obs = np.vstack([trees, *poles, feet(src)]); s.obs = obs[(np.abs(obs-[s.e0+750, s.n0+750]) < 850).all(1)]
        s.obst = shapely.STRtree(shapely.points(s.obs))
        for g in (s.closed, s.walk, s.cross, s.lots, s.lanes, s.region, s.keep, s.travel, s.water, s.bridge, s.jbox): shapely.prepare(g)

    def paved(s, box):
        """Does a car (its footprint) stand wholly on ground made for cars? pipeline.ground.paint knows best, it also sees what no map has; 2 of 45 points may be off, its pixels are 0.25 m.
        Beyond the tile, and where the picture is missing or older than the roads, the map has to do."""
        a, b, _, d = shapely.get_coordinates(box)[:4]; q = a+GRID[:, :1]*(b-a)+GRID[:, 1:]*(d-a); i, j = np.floor([s.n0+SRC-q[:, 1], q[:, 0]-s.e0]*np.array(4)).astype(int)
        if s.painted is None or min(i.min(), j.min()) < 0 or max(i.max(), j.max()) >= len(s.painted): return bool(s.hard.contains(box))
        return s.painted[i, j].sum() >= 43

    def ground(s, xy):
        """What the terrain draws under xy, also a little outside the tile."""
        z = s.G(xy); o = (xy[:, 0] < s.e0) | (xy[:, 0] > s.e0+SRC) | (xy[:, 1] < s.n0) | (xy[:, 1] > s.n0+SRC)
        if o.any(): z[o] = np.maximum(s.far(xy[o, 0], xy[o, 1]), .45)
        return z

    def on_kerb(s, p):
        """The point of the carriageway's edge nearest to p."""
        if s.closed.is_empty: return p
        if not hasattr(s, 'edge'): s.edge = cKDTree(shapely.get_coordinates(shapely.segmentize(shapely.boundary(s.closed), .5)))
        d, i = s.edge.query(p); return s.edge.data[i] if d < 8 else p

    def street(s, p):
        """(use, block) of the city street nearest p."""
        i = s.stt.query_nearest(shapely.Point(p), max_distance=18)
        return (s.use[i[0]], s.block[i[0]]) if len(i) else (None, None)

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
        if not len(s.alleys): return pca if pca is not None else np.array([1., 0.])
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
    f = scan_read(t.src, PAD, only=(0,))                             # what the survey left unnamed; the ground and the plants are most of the points
    x, y, z = (np.asarray(v) for v in (f.x, f.y, f.z)); inten = np.asarray(f.intensity)
    # what is far above all ground near it (towers: two returns in three downtown) goes first, and the rest a million at a time: asking for the ground under nine million points at once took 4 GB and 40 s
    g = maximum_filter(padded(t.src), 9); i, j = (np.clip(np.round(v), 0, len(g)-1).astype(int) for v in (y-t.n0+GPAD, x-t.e0+GPAD)); low = np.flatnonzero(z < g[i, j]+15); del i, j
    P = np.c_[x[low], y[low]]; h = z[low]-np.concatenate([np.zeros(0), *(t.ground(P[k:k+10**6]) for k in range(0, len(P), 10**6))])
    ok = (h > .35) & (h < 12) & (P[:, 0] >= t.e0-PAD) & (P[:, 0] < t.e0+SRC+PAD) & (P[:, 1] >= t.n0-PAD) & (P[:, 1] < t.n0+SRC+PAD)
    P, h, inten = P[ok], h[ok], inten[low][ok]
    last = (np.asarray(f.return_number) == np.asarray(f.number_of_returns))[low][ok]
    everything = cKDTree(P), P, h, np.asarray(f.number_of_returns)[low][ok] > 1, last
    # canopy overhead: there, anything above car height is leaves
    cell = ((P-[t.e0-PAD, t.n0-PAD])//1).astype(int); N = SRC+2*PAD+1
    above = np.zeros((N, N)); np.add.at(above, tuple(cell[(h > 4.2)].T), 1)
    canopy = above[tuple(cell.T)] >= 2
    ok = (h < 4.0) & ~(canopy & (h > 2.2)) & shapely.contains_xy(t.region, *P.T)
    P, h, inten = P[ok], h[ok], inten[ok]
    pairs = cKDTree(P).query_pairs(.85, output_type='ndarray')
    lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(P), len(P))), directed=False)[1]
    order = np.argsort(lab, kind='stable'); starts = np.flatnonzero(np.r_[True, np.diff(lab[order]) != 0])
    trees = np.concatenate([shapely.get_coordinates(t.load(n).geometry.centroid) for n in ('city_public_trees', 'dnv_trees', 'ubc_trees')]); tt = cKDTree(trees) if len(trees) else None
    cars = []; why = dict(small=0, shape=0, tree=0, foliage=0)
    if not len(P): return cars, why, everything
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
    return cars, why, everything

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
    (lmin, lmax), W_, H_ = SIZE[kind]
    return dict(c=c, d=heading, kind=kind, L=float(np.clip(L, lmin, lmax)), H=float(np.clip(H, H_*.9, H_*1.12)), W=W_,
                mL=mL, mH=mH, fixed=fixed or kind in ('bus', 'truck') or mH >= 2.05,
                flags=0, pts=len(q), inten=float(np.percentile(inten, 60)))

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
    """Accepted vehicles; no two footprints come nearer than `gap`."""
    def __init__(s, t): s.t, s.cars, s.cells = t, [], {}
    def near(s, c):
        i, j = (c//20).astype(int)
        return [o for a in range(i-1, i+2) for b in range(j-1, j+2) for o in s.cells.get((a, b), [])]
    def free(s, box, c, gap): return all(box.distance(o['box']) >= gap for o in s.near(c))

    def take(s, car, c, d, place, gap, pitch_sign=1):
        """Stand the car at c facing d if nothing is there and its wheels sit on the ground. True if taken."""
        # a seen car stays on its own side of the tile edge, so the neighbour (which finds it too) reasons the same way
        if 'seen' in car and mine(s.t, c) != mine(s.t, car['seen']): return False
        box = footprint(c, d, car['L'], car['W'])
        if not s.free(box, c, gap): return False
        stand = wheels(s.t, c, d, car['L'], car['W'], car['kind'])
        if stand is None: return False
        car.update(c=c, d=d, box=box, place=place, z=stand[0], pitch=stand[1], roll=stand[2])
        s.cars.append(car); s.cells.setdefault(tuple((c//20).astype(int)), []).append(car)
        return True

def contacts(c, d, L, W, kind):
    n = left(d); a = 0 if kind == 'motorcycle' else W/2-.14
    return np.array([c+d*f*L*.31+n*s*a for f in (1, -1) for s in (1, -1)])

def surface(t, xy):
    """Height of what is drawn: terrain, sidewalk 15 cm above it, road fill and paint just over it."""
    return t.ground(xy)+np.where(shapely.contains_xy(t.walk, *xy.T), t.lift(xy), .015*shapely.contains_xy(t.closed, *xy.T))

def wheels(t, c, d, L, W, kind):
    """Height at the centre, pitch and roll of the plane through the four wheel contacts; None if they won't sit on one."""
    w = contacts(c, d, L, W, kind); g = surface(t, w)
    z = g.mean(); front, back, lft, rgt = g[:2].mean(), g[2:].mean(), g[::2].mean(), g[1::2].mean()
    pitch = np.arctan((front-back)/(.62*L)); roll = 0. if kind == 'motorcycle' else np.arctan((lft-rgt)/(W-.28))
    fitted = z+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*L+np.array([1, -1, 1, -1])*np.tan(roll)*(W/2-.14)
    if np.abs(fitted-g).max() > .035 or abs(pitch) > .25 or abs(roll) > .11: return None
    return float(z), float(pitch), float(roll)

class Kerb:
    """The edge of the carriageway as rings of points 0.5 m apart, the road on their left."""
    def __init__(s, t):
        s.t = t; s.rings = []
        lo = np.array([t.e0-PAD-8, t.n0-PAD-8]); hi = np.array([t.e0+SRC+PAD+8, t.n0+SRC+PAD+8])
        for p in polygons(shapely.orient_polygons(t.closed)) if not t.closed.is_empty else []:
            for ring in [p.exterior, *p.interiors]:
                if ring.length < 12: continue
                c = shapely.get_coordinates(shapely.segmentize(ring.simplify(.05), .5))[:-1]
                s.rings.append((c, (c > lo).all(1) & (c < hi).all(1)))
        pts = [c[k] for c, k in s.rings]
        s.ref = np.array([(r, i) for r, (c, k) in enumerate(s.rings) for i in np.flatnonzero(k)], int).reshape(-1, 2)
        s.tree = cKDTree(np.vstack(pts)) if len(s.ref) else None

    def fit(s, r, i, L, W, slide=0.):
        """A car of L x W against the kerb beside point i of ring r (slid along it): (centre, along, into the road), None where the kerb bends."""
        c = s.rings[r][0]; k = int(np.ceil(L/2/.5)); seg = c[np.arange(i-k, i+k+1) % len(c)]
        if np.abs(np.diff(seg, axis=0)).sum(1).max() > 1.2: return None
        u = unit(seg[-1]-seg[0]); n = left(u); h = (seg-c[i % len(c)])@n
        if np.ptp(h) > .2: return None
        return c[i % len(c)]+u*(slide if u@CANON >= 0 else -slide)+n*(h.max()+GAP+W/2), u, n

    def spot(s, r, i, L, W, slide=0.):
        """As fit(), only where parking is allowed: dict(c, d, key, use, metered)."""
        t = s.t; f = s.fit(r, i, L, W, slide)
        if f is None: return None
        c, u, n = f
        rd = t.road(c, u)
        if not rd: return None
        d, off, width, _, onroad = rd
        if not onroad or abs(u@d) < .92 or width < 5. or abs(off) < width/2-W/2-1.4: return None
        sign = t.flow(c, d) or (-1 if off > 0 else 1)                 # keep right
        heading = u if u@d*sign > 0 else -u
        box = footprint(c, u, L, W); small = footprint(c, u, L-.3, W-.3)
        if not t.closed.contains(small) or t.travel.intersects(small) or t.keep.intersects(box): return None
        if len(t.fpt.query(box, predicate='dwithin', distance=.15)) or len(t.obst.query(box, predicate='dwithin', distance=.35)): return None
        if t.jt is not None:                                          # 6 m clear of a crossing street's kerb
            for j in t.jt.query_ball_point(c, 34):
                _, a, b = t.J[j]; la, lb = t.lines[a], t.lines[b]
                mine = 0 if abs(la.at([la.g.project(shapely.Point(c))])[1][0]@u) > abs(lb.at([lb.g.project(shapely.Point(c))])[1][0]@u) else 1
                other, arm = (lb, t.arm[j][1]) if mine == 0 else (la, t.arm[j][0])
                if box.distance(arm) < other.hw+6: return None
        use, block = t.street(c)
        if use not in ('Residential', 'Collector', 'Arterial', 'Secondary Arterial'): return None
        cu = u if u@CANON > 0 else -u; side = int(n@left(cu) > 0)
        key = (zlib.crc32(block.encode()), side); full = t.full[block]
        if width < 7.4 and int(dice(key[0], 7)[0]*2) != side: return None   # narrow: one side only
        metered = bool(t.mt is not None and t.mt.query(c)[0] < W/2+GAP+4.5)
        return dict(c=c, d=heading, u=u, n=n, key=key, use=use, metered=metered, at=(r, i, slide), full=full)

    def anchors(s):
        """One point of kerb per PITCH metres, where two tiles agree on it."""
        for r, (c, inside) in enumerate(s.rings):
            u = np.roll(c, -3, 0)-np.roll(c, 3, 0); u /= np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]
            u *= np.where(u@CANON >= 0, 1, -1)[:, None]
            q = (c*u).sum(1)/PITCH+.5; step = np.roll(c, -1, 0)-c
            hit = (np.floor((np.roll(c, -1, 0)*u).sum(1)/PITCH+.5) != np.floor(q)) & inside & (np.abs(step).sum(1) < 1.2)
            for i in np.flatnonzero(hit):          # exactly on the mark, wherever this ring's points happen to fall
                a = c[i]@u[i]/PITCH+.5; b = c[(i+1) % len(c)]@u[i]/PITCH+.5
                yield r, int(i), float((max(np.floor(a), np.floor(b))-a)*PITCH)

def pick(key, motor=False):
    """An ordinary car from the local mix, dealt by `key`."""
    a, b, c = dice(*key)
    kind = list(MIX)[int(np.searchsorted(np.cumsum(list(MIX.values())), a*.999))]
    (lo, hi), W, H = SIZE[kind]
    return dict(kind=kind, L=float(lo+b*min(hi-lo, .55)), H=H, W=W, flags=INVENTED, pts=0, inten=-1)

def park(t, found, placed):
    """Kerb parking: the cars seen there first, then those seen where nobody may park, then the spaces the scan found empty."""
    kerb = Kerb(t); stats = dict(seen_at_kerb=0, snapped=0, seen_in_lane=0, moved=0, dropped=0)
    slots = []
    for r, i, slide in kerb.anchors():
        q = kerb.spot(r, i, 4.8, 1.92, slide)
        if q: slots.append(q)
    at = cKDTree([q['c'] for q in slots]) if slots else None
    metered = {q['key'] for q in slots if q['metered']}
    arterial = lambda q: q['use'].endswith('Arterial')

    curb, lane, off = [], [], []
    for car in found:
        c = car['c']
        road = not t.closed.is_empty and shapely.distance(shapely.Point(c), t.closed) < .7 and not (shapely.contains_xy(t.lots, *c) and not shapely.contains_xy(t.closed, *c))
        if not road: off.append(car); continue
        if car['kind'] == 'bus': stats['dropped'] += 1; continue      # at a stop or driving
        k = None
        if kerb.tree is not None:
            d, j = kerb.tree.query(c)
            if d <= 3.0: k = kerb.ref[j]
        (curb if k is not None else lane).append((car, k))

    # which arterial block-sides the scan saw a row of parked cars on
    seen = {}
    spots = []
    for car, (r, i) in curb:
        q = None
        for shift in (0, 1, -1, 2, -2, 4, -4, 6, -6):
            q = kerb.spot(int(r), int(i)+shift, car['L'], car['W'])
            if q: break
        spots.append(q)
        if q: seen[q['key']] = seen.get(q['key'], 0)+1
    allowed = lambda q: not arterial(q) or q['key'] in metered or q['metered'] or seen.get(q['key'], 0) >= 3
    for (car, (r, i)), q in sorted(zip(curb, spots), key=lambda x: -x[0][0]['pts']):
        stats['seen_at_kerb'] += 1
        ok = False
        if q and allowed(q):
            for shift in (0, 1, -1, 2, -2, 3, -3, 4, -4, 6, -6):
                p = kerb.spot(q['at'][0], q['at'][1]+shift, car['L'], car['W'], q['at'][2])
                if p and allowed(p) and placed.take(car, p['c'], p['d'], 'kerb', .35):
                    car['key'] = p['key']; ok = True; stats['snapped'] += 1; break
        if not ok: lane.append((car, None))
    # seen in a travel lane or somewhere illegal: the nearest free space, if one is close
    stats['seen_in_lane'] = len(lane)
    for car, _ in sorted(lane, key=lambda x: -x[0]['pts']):
        ok = False
        if at is not None:
            d, j = at.query(car['c'], 8, distance_upper_bound=30)
            for k in j[np.isfinite(d)]:
                q = slots[k]
                if not allowed(q): continue
                p = kerb.spot(q['at'][0], q['at'][1], car['L'], car['W'], q['at'][2])
                if p and placed.take(car, p['c'], p['d'], 'kerb', .6):
                    car['key'] = p['key']; ok = True; break
        stats['moved' if ok else 'dropped'] += 1

    # --- fill the rest
    sides = {}
    for q in slots: sides.setdefault(q['key'], []).append(q)
    real = {}
    for car in placed.cars:
        if car.get('key'): real[car['key']] = real.get(car['key'], 0)+1
    for key, qs in sides.items():
        meter = key in metered
        if meter: part = .65
        elif arterial(qs[0]) or dice(key[0], key[1], 11)[0] < .12: continue
        else: part = qs[0]['full']
        empty = []
        for q in qs:
            box = footprint(q['c'], q['u'], 5.0, 1.92)
            if placed.free(box, q['c'], .5): empty.append(q)
        if not empty: continue
        chance = np.clip((part*len(qs)-real.get(key, 0))/len(empty), 0, 1)
        for q in empty:
            k = np.round(q['c']/2).astype(int)
            if dice(k[0], k[1], 3)[0] >= chance: continue
            car = pick((k[0], k[1], 5))
            p = kerb.spot(q['at'][0], q['at'][1], car['L'], car['W'], q['at'][2])
            if p: placed.take(car, p['c'], p['d'], 'kerb', .5)
    return kerb, stats

def motorcycles(t, kerb, placed):
    """A few, angled, in the city's motorcycle bays."""
    if kerb.tree is None: return
    (L, _), W, H = SIZE['motorcycle']
    for p in shapely.get_coordinates(t.load('city_motorcycle_parking').geometry.values):
        d, j = kerb.tree.query(p)
        if d > 9: continue
        r, i = kerb.ref[j]; key = np.round(p).astype(int); n = 2+int(dice(*key, 13)[0]*3)
        for m in range(n):
            f = kerb.fit(int(r), int(i)+int(round((m-(n-1)/2)*2.6)), 1.4, 1.6)
            if f is None: continue
            c, u, inward = f; rd = t.road(c, u)
            if not rd: continue
            sign = t.flow(c, rd[0]) or (-1 if rd[1] > 0 else 1); along = u if u@rd[0]*sign > 0 else -u
            nose = unit(inward+along*.7); c = c+inward*.1; box = footprint(c, nose, L, W)
            if not t.closed.contains(box) or t.travel.intersects(box.buffer(-.2)) or t.keep.intersects(box) or len(t.obst.query(box, predicate='dwithin', distance=.3)): continue
            placed.take(dict(kind='motorcycle', L=L, H=H, W=W, flags=INVENTED, pts=0, inten=-1), c, nose, 'kerb', .15)

def below(src):
    """-> where a deck is high enough to park under, and the ground its piers take up (as bridges.pack has them; without that file none)."""
    from rasterio.features import shapes
    from rasterio.transform import from_origin
    from pipeline.common.beneath import THICK, overhead
    e0, n0 = parse(src); cover, top = overhead(src); m = np.flipud(cover & (top-padded(src)-THICK > 2.6)); room = union([shapely.geometry.shape(g) for g, _ in shapes(m.astype('u1'), m, transform=from_origin(e0-GPAD-.5, n0+SRC+GPAD+.5, 1, 1))]) if m.any() else EMPTY
    f = WORK/'G9'/f'{src}.pkl'; D = pickle.load(open(f, 'rb')) if f.exists() else []; return room, union([shapely.Point(*(np.asarray(p[0])+[e0, n0])).buffer(p[1]+.7) for d in D for p in d['piers']])

def blocked(t, box):
    """Off the street: not on the carriageway, a crosswalk or the sidewalk, not on a lawn, in a building, the sea, a tree or under a bridge."""
    small = box.buffer(-.15, join_style='mitre')
    return not t.paved(box) or t.closed.intersects(small) or t.step.intersects(box.buffer(.05)) or (not t.lots.contains(small) and t.walk.intersects(small)) or t.water.intersects(box) or t.bridge.intersects(box) \
        or len(t.fpt.query(box, predicate='dwithin', distance=.15)) > 0 or len(t.obst.query(box, predicate='dwithin', distance=.3)) > 0

def beside_lane(t, tree, p):
    """The city lane nearest p: (foot on its centre line, direction, signed offset left)."""
    i = tree.query_nearest(shapely.Point(p), max_distance=7)
    if not len(i): return None
    g = t.lane_lines[i[0]]; a = g.project(shapely.Point(p))
    v = shapely.get_coordinates(shapely.line_interpolate_point(g, [max(a-3, 0), min(a+3, g.length)])); v = unit(v[1]-v[0])
    q = shapely.get_coordinates(g.interpolate(a))[0]
    return q, v, float((p-q)@left(v))

def off_street(t, found, placed):
    """Lots, lanes and driveways: where the scan saw them. In a lane they stand tight against one edge."""
    tree = shapely.STRtree(t.lane_lines); at, nose = t.bays[:2]; near = cKDTree(at) if len(at) else None; n = np.c_[-nose[:, 1], nose[:, 0]]; B = shapely.STRtree(shapely.polygons(np.stack([at+nose*a*DEEP/2+n*b*WIDE/2 for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))], 1))) if len(at) else None
    for car in sorted(found, key=lambda c: -c['pts']):
        c, d, L, W = car['c'], car['d'], car['L'], car['W']
        if shapely.contains_xy(t.lots, *c):                          # between the lines streets.pack paints: the nearest free bay up to 3 m away; else as seen, if that is in nobody's bay
            i = [i for i in sorted(near.query_ball_point(c, 3.), key=lambda i: np.hypot(*(at[i]-c)))] if near and L < 6.4 else []
            tries = [('lot', at[i], nose[i] if d@nose[i] >= 0 else -nose[i]) for i in i]+[('lot', c+s, d) for s in nudges(d) if B is None or L >= 6.4 or not len(B.query(footprint(c+s, d, L, W).buffer(-.1), predicate='intersects'))]
        else:
            b = beside_lane(t, tree, c)
            if b and abs(b[2]) < LANE_HALF+.3:
                q, v, off = b; u = v if v@d >= 0 else -v; side = 1 if off >= 0 else -1; edge = lambda way, less=0: q+left(v)*way*(LANE_HALF-less-W/2-.05)
                tries = [('lane', edge(side, less)+v*s, u) for less in (0, .5, 1) for s in (0, .8, -.8, 1.6, -1.6, 3, -3)]      # the towns' lanes are often narrower
                tries += [('lane', edge(-side)+v*s, u) for s in (0, 1.5, -1.5)]
            else: tries = [('drive', c+s, d) for s in nudges(d)]
        for place, p, u in tries:
            if blocked(t, footprint(p, u, L, W)): continue
            if placed.take(car, p, u, place, .15): break

def nudges(d):
    n = left(d); return [np.zeros(2), *(a*s for s in (.35, .7, 1.1, 1.5) for a in (d, -d, n, -n))]

def pads(t, placed, returns):
    """Garage pads and driveways off the lanes of residential blocks: a car on about one in four of those the scan saw open."""
    if not len(t.lane_lines): return
    z = t.load('city_zoning_districts_and_labels'); u = t.load('osm_land_use'); u = u[u['class'].eq('residential')]; home = union(z[z.zoning_category.isin(RESIDENTIAL)].geometry.values).union(union(u.geometry.values).difference(union(t.load('city_city_boundary').geometry.values))); shapely.prepare(home)
    tree, P, h = returns[:3]
    for g in t.lane_lines:
        if g.length < 12: continue
        c = shapely.get_coordinates(shapely.segmentize(g, .5)); u = unit(c[-1]-c[0]); u = u if u@CANON >= 0 else -u
        q = np.floor((c@u)/10.)
        for i in np.flatnonzero(np.diff(q) != 0):
            p = c[i]
            if not (t.e0-PAD <= p[0] < t.e0+SRC+PAD and t.n0-PAD <= p[1] < t.n0+SRC+PAD): continue
            v = unit(c[i+1]-c[max(i-1, 0)])
            for side in (1, -1):
                k = np.round(p).astype(int); roll = dice(k[0], k[1], side+2, 17)
                if roll[0] >= .25: continue
                car = pick((k[0], k[1], side+2, 19)); n = left(v)*side; car['L'] = min(car['L'], 4.9)
                mid = p+n*(LANE_HALF+car['L']/2+.25); nose = n if roll[1] < .6 else -n
                box = footprint(mid, nose, car['L'], car['W'])
                if not shapely.contains_xy(home, *mid) or blocked(t, box): continue
                if stands(returns, mid, nose, car): continue          # a shed, a fence, a hedge
                placed.take(car, mid, nose, 'drive', .3)

def stands(returns, mid, nose, car):
    """Whether the scan saw something there."""
    tree, P, h = returns[:3]; near = tree.query_ball_point(mid, 3.2)
    if not len(near): return False
    r = P[near]-mid; inside = (np.abs(r@nose) < car['L']/2) & (np.abs(r@left(nose)) < car['W']/2); return ((h[near] > .5) & (h[near] < 2.6) & inside).sum() > 2

def driveways(t, placed, returns):
    """House driveways as pipeline.yards draws them: a car on about every second one, at the garage end, sometimes two abreast."""
    for g in t.drives:
        if not 13 < g.area < 260: continue
        c = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g)); a, b = c[1]-c[0], c[2]-c[1]; a, b = (a, b) if np.hypot(*a) >= np.hypot(*b) else (b, a); L, wide, u = np.hypot(*a), np.hypot(*b), unit(a)
        if L < 4.6 or wide < 2.2: continue
        m = shapely.get_coordinates(g.centroid)[0]; k = np.round(m).astype(int); roll = dice(k[0], k[1], 29); u = u if shapely.distance(shapely.Point(m+u*L/2), t.closed) >= shapely.distance(shapely.Point(m-u*L/2), t.closed) else -u
        for i, off in enumerate((-wide/4, wide/4) if g.area/L > 4.8 else (0.,)):
            if roll[i] >= .42: continue
            car = pick((k[0], k[1], 31+i)); nose = u if dice(k[0], k[1], 37+i)[0] < .8 else -u
            for back in (.4, 1.2, 2.2, 3.4):
                mid = m+u*(L/2-back-car['L']/2)+left(u)*off; box = footprint(mid, nose, car['L'], car['W'])
                if g.buffer(.35).contains(box) and not blocked(t, box) and not stands(returns, mid, nose, car) and placed.take(car, mid, nose, 'drive', .3): break

def fill_lots(t, placed, returns):
    """Free bays of open car parks, to the share such a car park usually has; cars the scan saw count."""
    c, v, lot, tags = t.bays
    if not len(c): return
    k = (np.abs(c-[t.e0+SRC/2, t.n0+SRC/2]) < SRC/2+PAD).all(1); real = shapely.points(np.reshape([o['c'] for o in placed.cars if o['place'] == 'lot'], (-1, 2))); G = lots(t.load)[0]
    for j in np.unique(lot[k]):
        n = (lot == j).sum(); here = k & (lot == j); part = here.sum()/n; have = shapely.contains(G[j], real).sum() if len(real) else 0; want = share(tags[j], n, dice(*np.round(c[lot == j][0]).astype(int), 41)[0])*n*part-have
        free = [i for i in np.flatnonzero(here) if placed.free(footprint(c[i], v[i], 4.9, 1.95), c[i], .3)]
        for i in free:
            q = np.round(c[i]*2).astype(int); roll = dice(q[0], q[1], 43)
            if roll[0] >= want/max(len(free), 1): continue
            car = pick((q[0], q[1], 47)); nose = v[i] if roll[1] < .7 else -v[i]; mid = c[i]+v[i]*(roll[2]-.5)*.4
            if not blocked(t, footprint(mid, nose, car['L'], car['W'])) and not stands(returns, mid, nose, car): placed.take(car, mid, nose, 'lot', .3)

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

def mine(t, c): return t.e0 <= c[0] < t.e0+SRC and t.n0 <= c[1] < t.n0+SRC

def records(src, cars, up=0):
    rec = np.zeros(len(cars), REC)
    if not len(cars): return rec
    xy = np.array([c['c'] for c in cars]); z = np.array([c['z'] for c in cars]); e0, n0 = parse(src)
    rec['x'] = np.round((xy[:, 0]-e0+OFF)/SCALE); rec['z'] = np.round((n0+SRC-xy[:, 1]+OFF)/SCALE); rec['y'] = np.round((z-up-parts.corner(src)[1])/YSCALE)
    d = np.array([c['d'] for c in cars])
    heading = np.round((np.arctan2(d[:, 0], d[:, 1]) % (2*np.pi))/(2*np.pi)*8192).astype(int) % 8192
    rec['hp'] = heading | np.array([PLACES.index(c['place']) for c in cars]) << 13
    rec['pitch'] = np.clip(np.round([c['pitch']/TILT for c in cars]), -127, 127)
    rec['kc'] = [KINDS.index(c['kind']) | COLOURS.index(c['colour']) << 3 | (c['flags'] & INVENTED) << 6 for c in cars]
    rec['length'] = np.round([c['L']*10 for c in cars])
    roll = np.clip(np.round([c['roll']/ROLL for c in cars]), -7, 7).astype(int)
    tall = np.clip(np.round([(c['H']/SIZE[c['kind']][2]-.9)/.22*15 for c in cars]), 0, 15).astype(int)
    rec['rh'] = (roll & 15) << 4 | tall
    return rec

HEAD = dict(scale=SCALE, yscale=YSCALE, off=OFF, units=dict(kind=KINDS, colour=COLOURS, place=PLACES, length=.1, tilt=TILT, roll=ROLL, height=[.9, .22/15],
            layout='hp: heading of the front, 8192 a turn, compass | place << 13; kc: kind | colour << 3 | invented << 6; rh: roll (signed) << 4 | height step'))

def run(src):
    start = time.time(); t = Tile(src); found, why, returns = detect(t)
    settle(found, list(parse(src))); placed = Placed(t)
    road = [c for c in found if not t.closed.is_empty and shapely.distance(shapely.Point(c['c']), t.closed) < .7 and not (shapely.contains_xy(t.lots, *c['c']) and not shapely.contains_xy(t.closed, *c['c']))]
    ids = {id(c) for c in road}
    for c in found: c['seen'] = c['c']
    off_street(t, [c for c in found if id(c) not in ids], placed)
    kerb, stats = park(t, road, placed)
    motorcycles(t, kerb, placed)
    pads(t, placed, returns); driveways(t, placed, returns); fill_lots(t, placed, returns)
    cars = [c for c in placed.cars if mine(t, c['c'])]
    colours(cars, list(parse(src)))
    up = []; del returns
    if len(pd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet', columns=['bid'])):
        from pipeline.cars.decks import find
        up = [dict(c, place='deck', flags=0) for c in find(src)[2]]    # car-park roofs, dealt and painted on their own seed
    if up: settle(up, [*parse(src), 18]); colours(up, [*parse(src), 18])
    cars += up
    k = parts.up([c['z'] for c in cars]); size = parts.publish('cars', src, records(src, cars, k), HEAD, parts.raised(k))
    from pipeline.cars.check import clean; print('taken out at the end', clean(src, t))
    where = pd.Series([f"{c['place']}_{'invented' if c['flags'] & INVENTED else 'real'}" for c in cars], dtype=object).value_counts().to_dict()
    print(src, dict(vehicles=len(cars), candidates=len(found), **stats, rejected_shape=why, where=where), f'{size/1e3:.0f} KB in {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
