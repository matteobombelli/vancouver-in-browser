"""Flat iron in the ground (manholes, drains, valve lids, junction boxes, vaults, asphalt patches).
usage: python -m pipeline.covers.pack SRC [...]   Publishes viewer/public/tiles/covers/SRC.bin; positions are steps of SCALE from parts.corner(SRC)."""
import sys, time, numpy as np, geopandas as gpd, shapely
from scipy.spatial import cKDTree
from pipeline.common import parts as layer_parts
from pipeline.common.footprints import footprints as outlines
from pipeline.common.grid import WORK, SRC, parse, world
from pipeline.streets.pack import LAY, STRIP, over, Ground, Lift, vectors, polygons, parts, drape, pits, area, MAIN, HALF, KERB, U
from pipeline.streets.ways import of
from pipeline.furniture.towns import records

SCALE = 0.002
KINDS = ['manhole', 'manhole_square', 'drain', 'valve', 'box_concrete', 'box_steel', 'vault', 'patch']
ROUND = [0, 3]
# drawn size (across, along), collar included
SIZE = {'manhole': (1.04, 1.04), 'manhole_square': (.98, .98), 'drain': (.5, .66), 'valve': (.4, .4),
        'box_concrete': (.38, .58), 'box_steel': (.38, .58), 'vault': (.66, 1.26)}
SEWER = ['Storm', 'Sanitary', 'Combined']                            # low bits of `type`; bit 7 = lies on a sidewalk
REC = np.dtype([('x', '<i4'), ('y', '<i4'), ('z', '<i4'), ('sx', 'i1'), ('sn', 'i1'), ('heading', '<u2'),
                ('kind', 'u1'), ('type', 'u1'), ('w', 'u1'), ('l', 'u1'), ('seed', 'u1')])
REACH = 3.0                                                          # a catch basin this close to a kerb belongs on it

class Surface:
    """What is drawn: the terrain mesh, and the triangles pipeline.streets lays on it: the concrete along the kerb, aprons and the sidewalk with its ramps, grass strip and cycle track."""
    def __init__(s, src, G, W):
        edge = shapely.box(G.e0, G.n0, G.e0+SRC, G.n0+SRC); s.G = G; s.layers = []; s.strip = W.walk.buffer(STRIP, quad_segs=2).intersection(W.closed); shapely.prepare(s.strip); lift = Lift(W.low); own = lambda g: area(g.intersection(edge))
        walk = [own(g) for g in (W.paved.difference(pits(src, W)), W.boulevard, W.track)]
        for geom, up, tol in [(own(W.apron), .015, .03), *[(g.difference(lift.near), KERB, .05) for g in walk], *[(g.intersection(lift.near), lift, .03) for g in walk]]:    # the later one wins
            T = drape(G, geom, tol)
            if len(T): p = T.reshape(-1, 2); s.layers.append((T, over(G, p, up).reshape(-1, 3), shapely.STRtree(shapely.polygons(T))))
    def __call__(s, xy):
        h = s.G(xy); k = shapely.contains_xy(s.strip, xy[:, 0], xy[:, 1]); h[k] = s.G.land(xy[k])+LAY
        for T, z, tree in s.layers:
            i, k = tree.query(shapely.points(xy), predicate='intersects'); a, b, c = T[k, 0], T[k, 1], T[k, 2]; p = xy[i]
            cross = lambda u, v: u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]; den = cross(b-a, c-a)
            v = cross(p-a, c-a)/den; w = cross(b-a, p-a)/den; h[i] = z[k, 0]*(1-v-w)+z[k, 1]*v+z[k, 2]*w
        return h

def compass(d): return np.degrees(np.arctan2(d[..., 0], d[..., 1])) % 360

class Tile:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); W = of(src); s.closed, s.walk = W.closed, W.walk; s.load = records(vectors(src)[0], W.closed)
        s.G = Ground(src); s.surface = Surface(src, s.G, W)
        a = s.load('osm_roads'); a = a[~a.is_tunnel.astype(str).eq('True') & ~a.is_under_construction.astype(str).eq('True')]
        a = a[a['class'].isin([*HALF, 'service'])]; s.roads = a.reset_index(drop=True)
        bridge = a[a.is_bridge.astype(str).eq('True')]
        s.deck = U(shapely.buffer(bridge.geometry.values, bridge['class'].map(HALF).fillna(3).to_numpy(float)))
        # kerb = sidewalk outline that borders the carriageway, as short segments
        seg = np.concatenate([np.stack([c[:-1], c[1:]], 1) for p in polygons(s.walk) for ring in [p.exterior, *p.interiors]
                              for c in [shapely.get_coordinates(shapely.segmentize(ring, 2.))]] or [np.zeros((0, 2, 2))])
        near = s.closed.buffer(.25, quad_segs=2); shapely.prepare(near)
        d = seg[:, 1]-seg[:, 0]; L = np.hypot(*d.T); seg = seg[(L > .05) & shapely.contains_xy(near, *seg.mean(1).T)]
        s.seg = seg; s.kerbs = shapely.linestrings(seg); s.kerbtree = shapely.STRtree(s.kerbs)
        s.edge = U([p.boundary for p in polygons(s.walk)]); s.edgetree = shapely.STRtree([shapely.LineString(c[k:k+2]) for c in map(shapely.get_coordinates, parts(s.edge)) for k in range(len(c)-1)])
        shapely.prepare(s.walk); shapely.prepare(s.closed); shapely.prepare(s.deck)
        built = (WORK/'G5'/f'{src}_buildings.parquet').exists(); fp = outlines(src).geometry.values if built else []      # not built: no buildings
        water = s.load('osm_water'); water = water[water.geom_type.str.contains('Polygon')]
        s.solid = shapely.STRtree([*polygons(fp), *polygons(water.geometry.values)])
    def mine(s, xy): return (xy[:, 0] >= s.e0) & (xy[:, 0] < s.e0+SRC) & (xy[:, 1] >= s.n0) & (xy[:, 1] < s.n0+SRC)
    def points(s, name):
        g = s.load(name); xy = shapely.get_coordinates(g.geometry); m = s.mine(xy); return xy[m], g[m]
    def kerb(s, xy):
        """For each point: distance to the nearest kerb, nearest point on it, unit tangent, unit normal towards the road."""
        if not len(s.seg): return np.full(len(xy), np.inf), xy, np.tile([1., 0], (len(xy), 1)), np.tile([0, 1.], (len(xy), 1))
        p = shapely.points(xy); i = s.kerbtree.nearest(p); q = shapely.get_coordinates(shapely.shortest_line(p, s.kerbs[i])).reshape(-1, 2, 2)[:, 1]
        t = s.seg[i, 1]-s.seg[i, 0]; t /= np.linalg.norm(t, axis=1)[:, None]; n = np.c_[-t[:, 1], t[:, 0]]
        n[shapely.contains_xy(s.walk, *(q+n*.08).T)] *= -1
        return np.hypot(*(q-xy).T), q, t, n
    def along(s, xy):
        """Compass bearing of the nearest road at each point."""
        lines = s.roads.geometry.values
        if not len(lines): return np.zeros(len(xy))
        i = shapely.STRtree(lines).nearest(shapely.points(xy))
        d = shapely.line_locate_point(lines[i], shapely.points(xy))
        a, b = (shapely.get_coordinates(shapely.line_interpolate_point(lines[i], np.maximum(d+k, 0))) for k in (-2, 2))
        return compass(b-a)

def shape(xy, kind, heading, w, l):
    if kind in ('manhole', 'valve'): return shapely.Point(xy).buffer(w/2, 8)
    a = np.radians(heading); f = np.array([np.sin(a), np.cos(a)]); r = np.array([f[1], -f[0]])
    return shapely.Polygon([xy+r*w/2*i+f*l/2*j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

def items(t):
    """Candidates in order of priority, as dicts."""
    out = []; rng = np.random.default_rng([t.e0, t.n0])
    def add(xy, kind, heading, type_=0, side=None, size=None, invented=False):
        for p, h, ty in zip(xy, np.broadcast_to(heading, len(xy)), np.broadcast_to(type_, len(xy))):
            w, l = size or SIZE[kind]; out.append(dict(xy=np.array(p), kind=kind, heading=float(h), type=int(ty), w=w, l=l, side=side, slide=None, invented=invented))
    xy, g = t.points('city_sewer_manholes')
    square = rng.random(len(xy)) < .05                                                               # which are square is invented
    types = np.array([SEWER.index(v) if v in SEWER else 0 for v in g['type']]); head = t.along(xy)
    for m, kind in ((~square, 'manhole'), (square, 'manhole_square')): add(xy[m], kind, head[m], types[m])

    xy, g = t.points('city_sewer_catch_basins'); d, q, tan, n = t.kerb(xy); on = d <= REACH; k = on | g.real.to_numpy(bool); xy, on, q, tan, n = (v[k] for v in (xy, on, q, tan, n))      # filled in only where there is a kerb
    add(np.where(on[:, None], q+n*.265, xy), 'drain', np.where(on, compass(tan), t.along(xy)))
    for it, k, tt in zip(out[len(out)-len(xy):], on, tan):
        if k: it['slide'] = tt; it['side'] = 'road'

    def boxes(name, kinds):
        xy, g = t.points(name); d, q, tan, n = t.kerb(xy); head = np.where(d < 4, compass(tan), t.along(xy))
        walk = shapely.contains_xy(t.walk, *xy.T) | (d < 1.)
        for p, h, k, w in zip(xy, head, kinds(g), walk): add([p], k, h, side='walk' if w else None)
    mat = lambda g: np.where(g.material.eq('Cast Iron'), 'box_steel', np.where(g.material.isna() & (rng.random(len(g)) < .3), 'box_steel', 'box_concrete'))
    boxes('city_street_lighting_junction_boxes', mat)
    xy, _ = t.points('city_water_control_valves'); add(xy, 'valve', 0)

    # invented: telecom vaults, about two per 100 m block of main street, mostly in the sidewalk
    main = t.roads[t.roads['class'].isin(MAIN)]
    for line, cls in zip(main.geometry, main['class']):
        for k in np.arange(rng.uniform(5, 45), line.length-3, 50):
            a, b = (shapely.get_coordinates(line.interpolate(max(k+j, 0)))[0] for j in (-2, 2))
            u = (b-a)/np.linalg.norm(b-a); n = np.array([-u[1], u[0]])*rng.choice([-1, 1]); mid = (a+b)/2
            if rng.random() < .7:                                    # walk out until on the sidewalk, then 0.6-1.8 m further
                off = next((o for o in np.arange(3, 16, .5) if shapely.contains_xy(t.walk, *(mid+n*o))), None)
                if off is None: continue
                p, side = mid+n*(off+rng.uniform(.6, 1.8)), 'walk'
            else: p, side = mid+n*rng.uniform(1, HALF[cls]-1.5), 'road'
            if t.mine(p[None])[0]: add([p], 'vault', compass(u), side=side, invented=True)
    return out

def settle(t, cand):
    """Keep a piece wholly on the road or wholly on the sidewalk, out of buildings, water and decks, clear of the others."""
    kept, grid, why = [], {}, dict(building_or_water=0, deck=0, kerb=0, overlap=0, uneven=0)
    crosses = lambda s: len(t.edgetree.query(s, predicate='intersects')) > 0
    def straddle(it, xy):
        """Where xy goes so that the footprint is clear of the sidewalk's edge, or None."""
        if not crosses(shape(xy, it['kind'], it['heading'], it['w'], it['l'])): return xy
        d, q, _, n = (v[0] for v in t.kerb(xy[None]))
        if d > 2: return None                                        # a park or lane edge of the pavement, not a kerb
        inwalk = it['side'] == 'walk' or (it['side'] is None and shapely.contains_xy(t.walk, *xy))
        for gap in (.02, .1, .2, .35):
            half = (min(it['w'], it['l']) if it['slide'] is not None or inwalk else max(it['w'], it['l']))/2
            p = q+n*(half+gap)*(-1 if inwalk else 1)
            if not crosses(shape(p, it['kind'], it['heading'], it['w'], it['l'])): return p
        return None
    def near(xy): return [s for i in (-1, 0, 1) for j in (-1, 0, 1) for s in grid.get((int(xy[0]//2)+i, int(xy[1]//2)+j), [])]
    for it in cand:
        xy = straddle(it, it['xy'])
        if xy is None: why['kerb'] += 1; continue
        # duplicates of one point in the data are one thing
        if any(o['kind'] == it['kind'] and np.hypot(*(o['source']-it['xy'])) < .15 for o in near(xy)): why['overlap'] += 1; continue
        slides = [it['slide']] if it['slide'] is not None else [np.array([1., 0]), np.array([0, 1.])]
        for off, v in [(0, slides[0])]+[(o, v) for o in (.2, -.2, .45, -.45, .7, -.7, 1.0, -1.0) for v in slides]:
            p = xy+v*off; s = shape(p, it['kind'], it['heading'], it['w'], it['l'])
            if not any(s.intersects(o['shape']) for o in near(p)) and (off == 0 or not crosses(s)): break
        else: why['overlap'] += 1; continue
        if len(t.solid.query(s.buffer(.05), predicate='intersects')) or t.G(p[None])[0] <= .5: why['building_or_water'] += 1; continue
        if t.deck.contains(shapely.Point(p)) and not t.closed.contains(shapely.Point(p)): why['deck'] += 1; continue
        it = dict(it, source=it['xy'], xy=p, shape=s); kept.append(it); grid.setdefault((int(p[0]//2), int(p[1]//2)), []).append(it)
    return kept, why

def patches(t, kept):
    """Invented: a rectangle of newer asphalt around about a quarter of the manholes in the road."""
    rng = np.random.default_rng([t.n0, t.e0]); out = []; taken = []
    for it in kept:
        if it['kind'] not in ('manhole', 'manhole_square') or shapely.contains_xy(t.walk, *it['xy']) or rng.random() > .25: continue
        w, l = rng.uniform(1.3, 2.2), rng.uniform(1.5, 3.4); a = np.radians(it['heading']); f = np.array([np.sin(a), np.cos(a)]); r = np.array([f[1], -f[0]])
        p = it['xy']+r*rng.uniform(-.5, .5)*(w-1.1)+f*rng.uniform(-.5, .5)*(l-1.1); s = shape(p, 'patch', it['heading'], w, l)
        if len(t.edgetree.query(s, predicate='intersects')) or len(t.solid.query(s, predicate='intersects')) or any(s.intersects(o) for o in taken): continue
        taken.append(s); out.append(dict(xy=p, kind='patch', heading=it['heading'], type=0, w=w, l=l, invented=True))
    return out

def samples(d, n):
    """An n x n grid over every piece's drawn footprint: (pieces, n*n, 2) points and their offsets from the centre. The outer 4 cm are
    left out: a drain lies 1.5 cm from the kerb, and within 3 cm of it the surface asked for is the sidewalk's slab, not the gutter."""
    u = np.linspace(-.5, .5, n); U_, V = (a.ravel() for a in np.meshgrid(u, u))
    a = np.radians([i['heading'] for i in d]); f = np.c_[np.sin(a), np.cos(a)]; r = np.c_[f[:, 1], -f[:, 0]]
    wl = np.array([[i['w'], i['l']] for i in d])-.08; rnd = np.isin([i['kind'] for i in d], ['manhole', 'valve'])
    U_ = np.tile(U_, (len(d), 1)); V = np.tile(V, (len(d), 1))
    k = np.where(rnd[:, None], .5/np.maximum(np.hypot(U_, V), .5), 1.); U_ *= k; V *= k       # round pieces: pull the corners in
    off = r[:, None]*(U_*wl[:, :1])[..., None]+f[:, None]*(V*wl[:, 1:])[..., None]
    return np.array([i['xy'] for i in d])[:, None]+off, off

def fit(t, d):
    """Plane through the drawn surface under each piece, lifted until nothing is buried."""
    p, off = samples(d, 13); h = t.surface(p.reshape(-1, 2)).reshape(off.shape[:2])
    A = np.concatenate([off, np.ones(off.shape[:2]+(1,))], 2); c = (np.linalg.pinv(A) @ h[..., None])[..., 0]
    slope = np.clip(np.round(c[:, :2]*200), -127, 127)/200
    res = h-(off*slope[:, None]).sum(2); y = res.max(1); flat = (np.ptp(res, axis=1) < .024) & (np.abs(c[:, :2]).max(1) < .6)
    return y, slope, flat

def publish(src, rec):
    head = dict(scale=SCALE, units=dict(kind=KINDS, sx='rise per metre east, /200', sn='rise per metre north, /200', heading='65536 = 360 deg compass, of the long side',
                type=f'bits 0-6: {SEWER}; bit 7: on a sidewalk', w='across, 0.02 m, as drawn', l='along, 0.02 m'))
    return layer_parts.publish('covers', src, rec, head)

def run(src):
    start = time.time(); e0, n0 = parse(src)
    t = Tile(src); cand = items(t) if t.walk.area+t.closed.area else []                 # sea and forest: no streets, nothing to lay
    if cand:
        kept, why = settle(t, cand); d = kept+patches(t, kept)
    else: d = []
    if d:
        y, slope, flat = fit(t, d); why['uneven'] = int((~flat).sum()); flat &= t.mine(np.array([i['xy'] for i in d]))    # pushed over the edge: left out
        d = [i for i, k in zip(d, flat) if k]; y, slope = y[flat], slope[flat]
    rec = np.zeros(len(d), REC)
    if d:
        xy = np.array([i['xy'] for i in d]); walk = shapely.contains_xy(t.walk, *xy.T)
        for k, v, o in zip('xyz', world(xy[:, 0], xy[:, 1], y), layer_parts.corner(src)): rec[k] = np.round((v-o)/SCALE)
        rec['sx'], rec['sn'] = np.round(slope*200).astype(int).T
        rec['heading'] = np.round(np.array([i['heading'] for i in d])/360*65536).astype(int) % 65536
        rec['kind'] = [KINDS.index(i['kind']) for i in d]; rec['type'] = np.array([i['type'] for i in d])+128*walk
        for k in 'wl': rec[k] = np.floor(np.array([i[k] for i in d])*50+1e-6)
        rec['seed'] = (xy[:, 0]*73+xy[:, 1]*151).astype(np.int64) % 256
    size = publish(src, rec)
    n = lambda l: {k: sum(i['kind'] == k for i in l) for k in KINDS}
    print(src, 'candidates', n(cand), '\nkept', len(d), n(d), '\ndropped', why if cand else {}, f'{size/1e3:.0f} kB in {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
