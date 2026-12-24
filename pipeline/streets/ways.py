"""What every mapped way is, how wide, and the ground it covers. The one place that decides; streets/pack.py, ground/paint.py and everything that must keep off a way read it.
usage: python -m pipeline.streets.ways SRC ...        writes data/work/ways/SRC.parquet: columns geometry (map metres, single polygons, 60 m beyond the tile), kind, half
of(src) reads that file (makes it when missing or older than its sources) -> one geometry per kind:
  road      carriageways, their real width measured from the scan (kerbs.py)      closed    the same with rounded corners
  walk      the raised ground behind the kerb = paved + boulevard + track         paved     its concrete; boulevard its grass strip; track its bike path
  apron     where a lane or driveway crosses it, at road level, concrete          low       where the kerb drops to the road: crossings, lanes, driveways
  drive     carriageway with no raised ground beside it (parks, port), also in road; curb: the low kerb along it; shoulder: loose edge where it has none
  lanes, service (loose: the unpaved ones)                                        side      sidewalks and house paths level with the ground
  path, bike, gravel, trail, board, plaza                                         steps     lines from the bottom up, `half` = half their width
  rest      street land behind the walk: grass                                     busy      where shops stand right behind the walk
  air       the paved ground of the airfield: hard, no kerbs, no trees
vectors(src) -> load, r     load(name): a vector file round the tile; r: the ways at ground level, with `kind` (KIND below) and `half`
boulevards(src), paved(src) -> polygons;   clear(src): everything a trunk, pole or fence must keep off, as one geometry."""
import hashlib, os, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from shapely import LineString, Point
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, median_filter
from pipeline.common.footprints import footprints
from pipeline.common.grid import CRS, WORK, SRC, parse
# half carriageway in metres where nothing better is known; the roads others may lean on
HALF = {'motorway': 7, 'trunk': 9.5, 'primary': 8.5, 'secondary': 7.5, 'tertiary': 6.5, 'residential': 5.5, 'unclassified': 5.5, 'living_street': 4, 'unknown': 4}
USUAL = {'trunk': 7.5, 'primary': 7, 'secondary': 6.3, 'tertiary': 5.4, 'residential': 4.4, 'unclassified': 4.4, 'living_street': 3.5, 'unknown': 3}      # what the scan finds, where it can be measured
SIDEWALK, LANE_HALF, KERB = 3.6, 3.05, .15
# kind -> usual half width. Streets, park drives and port roads are 'street': which one it is changes along them, so ways() finds out
KIND = {'street': 0, 'lane': LANE_HALF, 'service': 2.4, 'aisle': 2.9, 'driveway': 1.6, 'sidewalk': .85, 'crossing': 1.1, 'path': 1.35, 'bike': 1.5, 'gravel': 1.2, 'trail': .75, 'plaza': 1.6, 'board': 1.1, 'steps': 1.1, 'walkway': .75}
sound = lambda g: shapely.make_valid(g, method='structure', keep_collapsed=False)          # repaired, and still only areas
def safe(f, *a, g=.001):
    """Every union, difference and intersection of this file goes through here. Where outlines that almost touch break it, it is worked out again on a grid of 1 mm, and if need be with everything repaired first."""
    for go in (lambda: f(*a), lambda: f(*[shapely.set_precision(x, g) for x in a], grid_size=g)):
        try: return go()
        except shapely.errors.GEOSException: pass
    return f(*[shapely.set_precision(whole(x), g) for x in a], grid_size=g)
def whole(a):
    f = lambda x: x if x is None or x.is_valid and x.geom_type != 'GeometryCollection' else shapely.MultiPolygon(polygons(sound(x))) if len(polygons(x)) else sound(x)
    return f(a) if isinstance(a, shapely.Geometry) else np.array([f(x) for x in np.ravel(np.asarray(a, object))], object).reshape(np.shape(a))
U = lambda a: safe(shapely.union_all, np.asarray(a, object)) if len(a) else shapely.Polygon()
minus = lambda a, b: safe(shapely.difference, a, b)
meet = lambda a, b: safe(shapely.intersection, a, b)
parts = lambda g: [p for p in shapely.get_parts(shapely.get_parts(np.atleast_1d(np.asarray(g, object)))) if not p.is_empty]
polygons = lambda g: [p for p in parts(g) if p.geom_type == 'Polygon']
area = lambda g: U(polygons(g))
flag = lambda g, c: g[c].astype(str).eq('True') if c in g else pd.Series(False, g.index)
tidy = lambda g, d: g.buffer(-d, join_style='mitre').buffer(d, join_style='mitre')      # drops slivers narrower than 2 d

class Line:
    def __init__(s, g, name, cls): s.g, s.name, s.cls, s.hw, s.L = g, name, cls, HALF.get(cls, 5.5), g.length
    def at(s, d):
        d = np.clip(d, 0, s.L); xy = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(s.g, d))
        t = xy(np.minimum(d+3, s.L))-xy(np.maximum(d-3, 0)); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        return xy(d), t, np.c_[-t[:, 1], t[:, 0]]                    # point, tangent, left normal

def centre_lines(r):
    d = r[r['class'].isin(list(HALF))]; out = []
    for (name, cls), g in d.groupby([d.name.fillna(d.id), 'class']):
        m = U(g.geometry)
        out += [Line(p, name, cls) for p in parts(shapely.line_merge(m) if m.geom_type != 'LineString' else m) if p.length > 3]
    return out

def junctions(lines):
    """Where lines of different streets meet at more than 35 degrees: (point, i, j)."""
    geoms = np.array([l.g for l in lines], object); tree = shapely.STRtree(geoms); out = []
    for i, j in zip(*tree.query(geoms, predicate='dwithin', distance=1.5)):
        if i >= j or lines[i].name == lines[j].name: continue
        x = meet(lines[i].g, lines[j].g.buffer(1.5))
        for p in parts(x):
            c = p.centroid; ta = lines[i].at([lines[i].g.project(c)])[1][0]; tb = lines[j].at([lines[j].g.project(c)])[1][0]
            if abs(ta@tb) < .82: out.append((c, i, j))
    return out

# ---- what is it?
def share(g, area):
    """How much of each line lies in the area, 0..1."""
    if area.is_empty or not len(g): return np.zeros(len(g))
    shapely.prepare(area); hit = shapely.intersects(g, area); out = np.zeros(len(g)); out[hit] = shapely.length(meet(g[hit], area))/np.maximum(shapely.length(g[hit]), .1); return out

def unmapped(r, load):
    """TomTom's extra roads ('unknown'): True for those worth drawing. The rest are specks in parking lots, second copies of a mapped road, or lines through buildings."""
    u = r['class'].eq('unknown').to_numpy(); keep = np.zeros(len(r), bool)
    if not u.any(): return keep
    g = r.geometry.values; inf = load('osm_infrastructure'); lot = area(inf.geometry[inf['class'].eq('parking')].values); b = load('osm_buildings').geometry.values
    known = g[~u & ~r['class'].isin(['footway', 'steps', 'path', 'cycleway', 'pedestrian']).to_numpy()]; T = shapely.STRtree(known); x = g[u]
    double = np.array([shapely.length(meet(q, U(shapely.buffer(known[T.query(q, predicate='dwithin', distance=6)], 6))))/max(q.length, .1) for q in x])
    house = np.zeros(len(x), bool); house[shapely.STRtree(b).query(x, predicate='crosses')[0]] = True
    good = (double < .6) & ~house & (share(x, lot) < .5); idx = np.flatnonzero(u)[good]; net = U(known); shapely.prepare(net)
    ok = shapely.dwithin(g[idx], net, 3) if len(idx) else np.zeros(0, bool)
    for _ in range(4):                                               # joined to the network, directly or through another of them
        if ok.any(): ok |= shapely.dwithin(g[idx], U(g[idx[ok]]), 3)
    keep[idx[ok & (shapely.length(g[idx]) > 15)]] = True; return keep

def classify(r, load):
    """Adds kind and half."""
    c, sub, w, surf, g = r['class'], r.subclass.astype(str), pd.to_numeric(r.width, errors='coerce'), r.surface.astype(str), r.geometry.values; kind = np.full(len(r), 'walkway', object)
    lu, land, inf = load('osm_land_use'), load('osm_land'), load('osm_infrastructure')
    wood = share(g, area(land.geometry[land['class'].isin(['wood', 'forest'])].values)) > .5
    lawn = share(g, U([area(lu.geometry[lu['class'].isin(['park', 'grass', 'recreation_ground', 'golf_course', 'nature_reserve', 'cemetery', 'meadow', 'garden', 'pitch'])].values), area(load('city_parks_polygon_representation').geometry.values)])) > .5
    boards = U(shapely.buffer(inf.geometry[inf['class'].eq('boardwalk')].values, 1.5))
    foot = c.isin(['footway', 'path', 'cycleway', 'track', 'bridleway', 'pedestrian']); paved = surf.eq('paved'); loose = surf.isin(['gravel', 'unpaved', 'unknown']); bare = ~paved & ~loose & ~surf.isin(['dirt', 'paving_stones', 'metal'])
    def put(m, k): kind[np.asarray(m, bool)] = k
    put(foot & paved & (lawn | wood | ~c.eq('footway')), 'path'); put(foot & bare & lawn & ~wood, 'path'); put(foot & bare & ~lawn & c.isin(['path', 'track', 'bridleway']), 'gravel')
    put(foot & loose, 'gravel'); put(foot & (surf.eq('dirt') | surf.eq('unpaved') & wood | bare & wood), 'trail'); put(c.isin(['track', 'bridleway']) & ~paved, 'gravel')
    put(c.eq('cycleway') & ~surf.isin(['dirt', 'gravel', 'unpaved']), 'bike'); put(surf.eq('paving_stones') | c.eq('pedestrian') & ~lawn, 'plaza')
    put(foot & (surf.eq('metal') | (share(g, boards) > .6)), 'board')
    put(sub.eq('sidewalk'), 'sidewalk'); put(sub.isin(['crosswalk', 'cycle_crossing']), 'crossing'); put(c.eq('steps'), 'steps')
    put(c.eq('service'), 'service'); put(sub.eq('alley'), 'lane'); put(sub.eq('parking_aisle'), 'aisle'); put(sub.eq('driveway'), 'driveway'); put(c.isin(list(HALF)), 'street')
    half = pd.Series(kind).map(KIND).to_numpy(float); named = r.name.notna().to_numpy(); L = shapely.length(g)
    half = np.where(named & np.isin(kind, ['path', 'bike', 'gravel']), half+.35, half); half = np.where(c.eq('pedestrian'), 3, np.where(c.eq('track'), 1.6, half))
    half = np.where(named & (kind == 'trail'), .95, half)
    half = np.where(w.notna() & (w > .8), np.minimum(w/2, 12), half); return r.assign(kind=kind, half=half, loose=(loose | surf.eq('dirt')).to_numpy(), wood=wood, lawn=lawn)

def ease(c, sigma=5., most=.4):
    """Points drawn by hand sit half a metre off here and there: averages a line along itself (metres), moves nothing by more than `most`, keeps both ends."""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    if L[-1] < 12: return c
    d = np.linspace(0, L[-1], int(L[-1]/2)+1); q = np.c_[np.interp(d, L, c[:, 0]), np.interp(d, L, c[:, 1])]; v = gaussian_filter1d(q, sigma/(d[1]-d[0]), axis=0, mode='nearest')-q; n = np.hypot(*v.T)
    q = q+v*(np.minimum(1, most/np.maximum(n, 1e-9))*np.clip(np.minimum(d, L[-1]-d)/8, 0, 1))[:, None]; return shapely.get_coordinates(shapely.simplify(LineString(q), .03))

def clean(geom, tol=.15, reach=3., corner=np.radians(60)):
    """Outlines as a crew would lay them: small jogs gone, every bend a curve; corners sharper than `corner` stay corners."""
    def ring(c):
        c = c[:-1]
        if len(c) < 4: return np.r_[c, c[:1]]
        a, b = np.roll(c, 1, 0)-c, np.roll(c, -1, 0)-c; la, lb = np.maximum(np.hypot(*a.T), 1e-9), np.maximum(np.hypot(*b.T), 1e-9); a, b = a/la[:, None], b/lb[:, None]; turn = np.pi-np.arccos(np.clip((a*b).sum(1), -1, 1))
        cut = np.minimum(np.minimum(la, lb)*.5, reach)[:, None]; A, B = c+a*cut, c+b*cut; t = np.array([0, 1/3, 2/3, 1])[None, :, None]; Q = (1-t)**2*A[:, None]+2*t*(1-t)*c[:, None]+t**2*B[:, None]; k = (turn > .03) & (turn < corner)
        out = np.where(k[:, None, None], Q, c[:, None]); use = np.ones(Q.shape[:2], bool); use[~k, 1:] = False; q = out[use]; return np.r_[q, q[:1]]
    P = [p for p in polygons(shapely.simplify(area(geom), tol)) if p.area > .05]; return area(sound(np.array([shapely.Polygon(ring(np.array(p.exterior.coords)[:, :2]), [ring(np.array(i.coords)[:, :2]) for i in p.interiors if shapely.Polygon(i).area > .05]) for p in P], object))) if P else shapely.Polygon()

def bent(g, far=25, most=np.radians(55), step=4.):
    """The map gives a bend a few points; this draws it round, through every one of them. Corners sharper than `most` stay corners, long straights stay straight."""
    c = shapely.get_coordinates(g)
    if g.geom_type != 'LineString' or len(c) < 3: return g
    c = c[np.r_[True, np.hypot(*np.diff(c, axis=0).T) > .05]]; d = np.diff(c, axis=0); L = np.hypot(*d.T)
    if len(c) < 3 or L.max() < 2*step: return g
    out = [c[:1]]
    for a, b, l in zip(c[:-1], c[1:], L): out.append(np.array([a+(b-a)*far/l, b-(b-a)*far/l, b]) if l > 2.4*far else b[None])
    c = np.concatenate(out); d = np.diff(c, axis=0); L = np.hypot(*d.T); u = d/L[:, None]; bend = np.arccos(np.clip((u[1:]*u[:-1]).sum(1), -1, 1)); m = u[:-1]*L[1:, None]+u[1:]*L[:-1, None]      # the shorter side counts more
    m /= np.maximum(np.hypot(*m.T), 1e-9)[:, None]; k = (bend < most)[:, None]; T0, T1 = np.r_[u[:1], np.where(k, m, u[1:])], np.r_[np.where(k, m, u[:-1]), u[-1:]]; out = [c[:1]]
    for a, b, t0, t1, l, v in zip(c[:-1], c[1:], T0, T1, L, u):
        if l < 2*step or min(t0@v, t1@v) > .9999: out.append(b[None]); continue
        s = np.linspace(0, 1, int(np.ceil(l/step))+1)[1:, None]; out.append((2*s**3-3*s**2+1)*a+(s**3-2*s**2+s)*l*t0+(3*s**2-2*s**3)*b+(s**3-s**2)*l*t1)
    return shapely.linestrings(np.concatenate(out))

def more(r, load):
    """Trails and paths a town knows of and the map does not: those that keep more than 4 m away from every mapped way for most of their length."""
    out = []
    for name, col, kinds in (('dnv_trails', 'kind', ['trail', 'pathway']), ('ubc_routes', 'kind', ['Trail', 'Primary Pathway', 'Local Access Pathway']), ('by_trails', 'kind', ['trail', 'pathway'])):
        if not (WORK/'vec'/f'{name}.parquet').exists(): continue
        t = load(name); t = t[t[col].isin(kinds)].explode(ignore_index=True); t = t[t.length > 8]
        if not len(t): continue
        surf = t.surface.astype(str).str.lower(); hard = surf.str.contains('pav|asphalt|concrete') | surf.isin(['nan', 'none', '']) & ~t[col].str.lower().eq('trail')
        out.append(gpd.GeoDataFrame({'id': [f'{name}{i}' for i in t.index], 'class': np.where(t[col].str.lower().eq('trail'), 'path', 'footway'), 'surface': np.where(hard, 'paved', np.where(surf.str.contains('gravel'), 'gravel', 'dirt')), 'width': pd.to_numeric(t.width, errors='coerce') if 'width' in t else np.nan}, geometry=t.geometry.values, crs=r.crs))
    if not out: return r
    t = pd.concat(out, ignore_index=True); known = U(shapely.buffer(r.geometry.values, 4, quad_segs=2)) if len(r) else shapely.Polygon()
    return pd.concat([r, t[share(t.geometry.values, known) < .4]], ignore_index=True)

def survey(load):
    """What a town has measured itself, as areas: road (kerb to kerb), lane, service, loose (gravel), walk, board. Empty where there is no such survey."""
    get = lambda n: load(n) if (WORK/'vec'/f'{n}.parquet').exists() else None; S = {k: [] for k in ('road', 'lane', 'service', 'loose', 'walk', 'board')}
    d, w, b, u = (get(n) for n in ('dnv_roads', 'dnv_sidewalks', 'dnv_boardwalks', 'ubc_hard'))
    if d is not None and len(d):
        over = get('dnv_road_bridges'); d.geometry = minus(d.geometry.values, U(over.geometry.values)) if over is not None and len(over) else d.geometry
        for k, m in (('road', ~d.kind.isin(['lane', 'private', 'access'])), ('lane', d.kind.eq('lane')), ('service', d.kind.isin(['private', 'access'])), ('loose', d.material.isin(['gravel', 'dirt']))): S[k] += list(d.geometry[m])
    if w is not None: S['walk'] += list(w.geometry)
    if b is not None: S['board'] += list(b.geometry)
    if u is not None:
        for k, m in (('road', u.kind.eq('Road')), ('service', u.kind.eq('Driveway')), ('walk', u.kind.eq('Pedestrian'))): S[k] += list(u.geometry[m])
    return SimpleNamespace(**{k: area(shapely.set_precision(sound(np.array(v, object)), .001)) if v else shapely.Polygon() for k, v in S.items()})

def fit(lines, road):
    """Where the kerbs are surveyed, the line's reach left and right comes from there."""
    if road.is_empty: return
    shapely.prepare(road)
    for l in lines:
        p, _, n = l.at(l.s); ok = shapely.contains_xy(road, p[:, 0], p[:, 1])
        if ok.sum() < 2: continue
        for name, sg in (('left', 1), ('right', -1)):
            old = getattr(l, name); v = np.full(len(p), np.nan)
            for k in np.flatnonzero(ok): v[k] = max([q.length for q in parts(meet(LineString([p[k], p[k]+n[k]*sg*20]), road)) if q.distance(Point(p[k])) < .01] or [np.nan])
            good = ok & (v < np.nanmedian(np.r_[v[ok], old[ok]])+3)                # not down a side street
            if good.sum() > 1: setattr(l, name, np.where(ok, median_filter(np.interp(l.s, l.s[good], v[good]), 3, mode='nearest')-.02, old))       # a hair inside, so that no two edges run on top of each other
        l.hw = float(np.median(l.left+l.right))/2

def curve(g):
    if g.geom_type != 'LineString' or g.is_ring or len(g.coords) < 2: return bent(g)
    return shapely.linestrings(ease(shapely.get_coordinates(bent(g))))

def vectors(src, margin=60):
    e0, n0 = parse(src); m = margin; box = shapely.box(e0-m, n0-m, e0+SRC+m, n0+SRC+m)
    @lru_cache(None)
    def read(name):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = g.geometry.make_valid(); return g
    load = lambda name: read(name).copy()
    load.src = src
    r = load('osm_roads'); r = r[(pd.to_numeric(r.level, errors='coerce').fillna(0) == 0) & ~flag(r, 'is_tunnel') & ~flag(r, 'is_bridge') & ~flag(r, 'is_indoor') & (r.length > .05)].copy()
    r = r[~r['class'].eq('unknown').to_numpy() | unmapped(r, load)].copy(); r.loc[r['class'].eq('unknown'), 'class'] = 'service'
    r = more(r, load); r.geometry = [curve(g) for g in r.geometry]; r = classify(r, load)
    if (WORK/'vec/ubc_hard.parquet').exists():       # a dead end of the map that lies on what UBC has surveyed as a parking lot is the way through that lot, not a street with kerbs
        u = load('ubc_hard'); cars = r.geometry[r['class'].isin([*HALF, 'service'])].values; end = lambda g, i: (shapely.distance(cars, shapely.get_point(g, i)) < .5).sum() < 2
        for i in np.flatnonzero(r.kind.eq('street').to_numpy() & (share(r.geometry.values, U(u.geometry[u.kind.eq('Parking')].values)) > .6)):
            if end(r.geometry.iloc[i], 0) or end(r.geometry.iloc[i], -1): r.loc[r.index[i], ['class', 'kind', 'half']] = 'service', 'service', 3.          # the class too: centre_lines() goes by it
    return load, r

def parcels(load):
    """Lots of the City, and of the other towns where the City has none."""
    a = np.array(polygons(sound(load('city_property_parcel_polygons').geometry.values)), object)
    if not (WORK/'vec/parcels.parquet').exists(): return a
    b = np.array(polygons(sound(load('parcels').geometry.values)), object); known = np.zeros(len(b), bool)
    if len(a) and len(b): known[shapely.STRtree(a).query(shapely.point_on_surface(b), predicate='within')[0]] = True
    return np.r_[a, b[~known]]

# ---- how wide is it?
def rays(p, n, s, geoms, reach=16):
    """Distance from each point to the first of the geometries on its left (s = 1) or right (-1)."""
    ray = shapely.linestrings(np.stack([p+n*s*.5, p+n*s*reach], 1)) if len(p) else np.zeros(0, object); out = np.full(len(p), np.inf)
    if len(p) and len(geoms): i, j = shapely.STRtree(geoms).query(ray, predicate='intersects'); np.minimum.at(out, i, shapely.distance(shapely.points(p[i]), meet(ray[i], geoms[j])))
    return out

def beside(p, t, n, s, lines, reach=14):
    """The same, to the first line that runs along the street (within 25 degrees)."""
    seg = [shapely.get_coordinates(l) for l in lines]
    if not seg or not len(p): return np.full(len(p), np.inf)
    a = np.concatenate([c[:-1] for c in seg]); b = np.concatenate([c[1:] for c in seg]); d = b-a; L = np.linalg.norm(d, axis=1); k = L > .3; a, b, d = a[k], b[k], d[k]/L[k, None]
    ray = shapely.linestrings(np.stack([p+n*s*.5, p+n*s*reach], 1)); S = shapely.linestrings(np.stack([a, b], 1)); i, j = shapely.STRtree(S).query(ray, predicate='intersects'); m = np.abs((t[i]*d[j]).sum(1)) > .9; i, j = i[m], j[m]
    out = np.full(len(p), np.inf); np.minimum.at(out, i, shapely.distance(shapely.points(p[i]), meet(ray[i], S[j]))); return out

def scanned(src, lines, usual):
    """kerbs.edges, kept in data/work/kerbs (delete it if kerbs.py changes)."""
    from pipeline.streets.kerbs import edges, green, read
    key = hashlib.md5(b''.join(shapely.to_wkb(l.g, output_dimension=2) for l in lines)+usual.tobytes()).hexdigest(); f = WORK/'kerbs'/f'{src}.npz'
    if f.exists():
        z = dict(np.load(f))
        if str(z.pop('key')) == key: return z
    p = read(src, 60, only=(2,)); E = edges(src, lines, usual, usual+5.5, p); E['seen'], E['green'] = green(src, p); f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npz'); np.savez(t, key=key, **E); os.replace(t, f); return E

def planted(E, verge):
    """The part of the strip beside the kerb that the scan shows as grass over some 25 m; the rest is paved."""
    if verge.is_empty: return verge
    e0, n0 = E['corner']; N = len(E['seen']); T = from_origin(e0, n0, 2, 2); on = rasterize([verge], (N, N), transform=T, dtype='u1') > 0; blur = lambda a: gaussian_filter(np.where(on, a, 0).astype('f4'), 6)
    n = blur(E['seen']); v = blur(E['green'])/np.maximum(n, 1e-4); m = ((v < .24) & (n > 1e-3)).astype('u1')
    return minus(verge, U([shapely.geometry.shape(s) for s, _ in shapes(m, m > 0, transform=T)])) if m.any() else verge

def widths(src, lines, J, lots, walks, rides, oneway):
    """Gives every line stations l.s and, at each, how far the carriageway reaches left and right (l.left, l.right), whether a kerb with raised ground stands there (l.up: 2 columns) and whether it is a street between lots (l.town)."""
    usual = np.array([USUAL.get(l.cls, 4.4)*(.72 if o and l.cls in ('trunk', 'primary', 'secondary', 'tertiary') else 1) for l, o in zip(lines, oneway)]); E = scanned(src, lines, usual); first = E['first']
    P = [l.at(E['at'][a:b]) for l, a, b in zip(lines, first[:-1], first[1:])]; p, t, n = (np.concatenate([q[k] for q in P]) if P else np.zeros((0, 2)) for k in range(3)); u = usual[E['line']]
    # cells inside a junction say nothing about the street itself
    mid = np.zeros(len(p), bool)
    if J:
        c = np.array([[q.x, q.y] for q, _, _ in J])
        for a, b in ((1, 2), (2, 1)):
            for q, x in zip(c, J): s = np.s_[first[x[a]]:first[x[a]+1]]; mid[s] |= np.hypot(*(p[s]-q).T) < usual[x[b]]+6
    inside = np.zeros(len(p), bool)
    if len(lots) and len(p): inside[shapely.STRtree(lots).query(shapely.points(p), predicate='within')[0]] = True
    side = {}
    for s, k in ((1, 'l'), (-1, 'r')):
        lot = rays(p, n, s, lots); foot, ride = beside(p, t, n, s, walks), beside(p, t, n, s, rides); e, sure = E['w'+k].copy(), median_filter(E['sure'+k], 5, mode='nearest')
        guess = np.minimum(u, np.maximum(np.minimum(np.minimum(lot-2.5, foot-1.6), ride-1.9), 2.4)); e = np.where(sure < .5, guess, e)
        e = np.where(np.isfinite(foot) & (foot > 3.4), np.minimum(e, foot-1.1), e); e = np.where(np.isfinite(lot) & ~inside, np.minimum(e, np.maximum(lot-1.2, 2.2)), e)
        side[k] = e, sure, E['step'+k], lot, foot
    for i, l in enumerate(lines):
        a = np.s_[first[i]:first[i+1]]; l.s = E['at'][a]; ok = ~mid[a]; ok = ok if ok.sum() > 1 else np.ones(len(l.s), bool); up, low = [], []
        smooth = lambda v: gaussian_filter1d(median_filter(np.interp(l.s, l.s[ok], v[ok]), 7, mode='nearest'), 1.5, mode='nearest')
        l.left, l.right = smooth(side['l'][0][a]), smooth(side['r'][0][a]); lot = np.minimum(side['l'][3][a], side['r'][3][a])
        l.town = median_filter((~inside[a] & np.isfinite(lot)).astype('u1'), 9, mode='nearest') > 0
        for k in 'lr':
            e, sure, step, lot, foot = (v[a] for v in side[k]); low.append(median_filter(((step > .05) & (sure > .7)).astype('u1'), 9, mode='nearest') > 0); up.append((median_filter(((step > .055) | (sure < .5) | (lot-e < 2.2)).astype('u1'), 11, mode='nearest') > 0) & l.town | (foot < e+7))
        l.up = np.stack(up, 1) & (l.cls != 'motorway'); l.low = np.stack(low, 1) & ~l.up; l.hw = float(np.median(l.left+l.right))/2
        if l.cls == 'motorway': l.left[:] = l.right[:] = HALF['motorway'] if not getattr(l, 'link', False) else 4.5
    E['corner'] = parse(src)[0]-60, parse(src)[1]+SRC+60; return E

def ribbon(l, lo, hi, step=3.):
    """The ground from lateral distance lo(d) to hi(d) along a line (left is plus)."""
    d = np.linspace(0, l.L, max(int(l.L/step), 1)+1); p, _, n = l.at(d); a, b = p+n*np.asarray(lo(d))[:, None], p+n*np.asarray(hi(d))[:, None]; g = shapely.Polygon(np.r_[a, b[::-1]])
    return g if g.is_valid else area(shapely.make_valid(g, method='structure', keep_collapsed=False))
def runs(ok): return [q for q in np.split(np.arange(len(ok)), np.flatnonzero(np.diff(ok.astype(int)))+1) if len(q) and ok[q[0]]]
def stretch(l, ok, lo, hi, least=1):
    """ribbon(), only over the stations where ok."""
    out = []
    for q in runs(ok):
        a, b = l.s[q[0]]-5 if q[0] else 0, l.s[q[-1]]+5 if q[-1] < len(l.s)-1 else l.L
        if b-a > least: m = Line(shapely.ops.substring(l.g, a, b), l.name, l.cls); out.append(ribbon(m, lambda d: lo(d+a), lambda d: hi(d+a)))
    return out

def outlines(load):
    """Building outlines; a tile whose buildings are not built yet uses the mapped ones."""
    try: f = footprints(load.src)
    except FileNotFoundError: f = load('osm_buildings')
    return f.set_geometry(sound(f.geometry.values))

def busy(src, walk, fp):
    """Where buildings stand right behind the walk for most of the block: there it is paved from kerb to wall."""
    e0, n0 = parse(src); M, S = 60, 2; N = (SRC+2*M)//S; T = from_origin(e0-M, n0+SRC+M, S, S); g = fp.geometry[fp.geometry.area > 60].values
    if not len(g) or walk.is_empty: return shapely.Polygon()
    paint = lambda G: rasterize(G, (N, N), transform=T, dtype='u1', all_touched=True) > 0; on = paint([walk]); near = paint(shapely.buffer(g, 3.2, quad_segs=2)) & on
    front = on & (distance_transform_edt(on)*S <= 3.2)               # both edges: a wall can touch only the outer one
    v = gaussian_filter((near & front).astype('f4'), 11)/np.maximum(gaussian_filter(front.astype('f4'), 11), 1e-3); m = ((v > .24) & on).astype('u1')
    return U([shapely.geometry.shape(s) for s, k in shapes(m, m > 0, transform=T)]).buffer(2.5).buffer(-1) if m.any() else shapely.Polygon()

HARD = ('shoulder', 'taxiway', 'apron', 'runway')
def airside(src):
    """The paved ground of the airfield (pipeline/airport/field.py), also what reaches in from the tiles around."""
    e0, n0 = parse(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60); f = [WORK/'K2'/f'{e0+a*SRC}_{n0+b*SRC}_airfield.parquet' for a in (0, -1, 1) for b in (0, -1, 1)]
    a = [gpd.read_parquet(x) for x in f if x.exists()]; return area(meet(U([p for t in a for p in t.geometry[t.kind.isin(HARD)] if p.intersects(box)]), box)) if a else shapely.Polygon()

def bridgeheads(load, lines):
    """Where a street goes on over a bridge it is no dead end: -> (carriageway that runs on 3 m under the deck; the first 14 m of the deck and 7 m to each side, where no sidewalk may turn round the street's end; the last 10 m of a town street
    with 6 m to each side, where the sidewalk is paved up to the deck's own). Curved sidewalks lay across Powell and Cambie Street, and grass before East Hastings."""
    b = load('osm_roads'); b = b.geometry[(flag(b, 'is_bridge') | (pd.to_numeric(b.level, errors='coerce').fillna(0) > 0).to_numpy()) & ~flag(b, 'is_tunnel') & b['class'].isin(list(HALF)) & (b.length > 3)].values
    if not len(b) or not lines: return (shapely.Polygon(),)*3
    ends = shapely.STRtree([shapely.get_point(l.g, k) for l in lines for k in (0, -1)]); G = np.array([l.g for l in lines], object); all_ = shapely.STRtree(G); on, clear, side = [], [], []
    wide = lambda l: float(max(np.max(l.left), np.max(l.right)))
    for g in b:
        for w in (g, shapely.reverse(g)):
            own = ends.query(shapely.get_point(w, 0), predicate='dwithin', distance=1.)
            for i in own:
                l = lines[i//2]; h = float(min(l.left[-(i % 2)], l.right[-(i % 2)])); m = float(max(l.left[-(i % 2)], l.right[-(i % 2)])); part = lambda d, h: shapely.buffer(shapely.ops.substring(w, 0, d), h, cap_style='flat'); on.append(part(3, h))
                far = part(14, m+7); others = [lines[k] for k in all_.query(far.buffer(14)) if k not in own//2]      # beside another street its own sidewalk stays
                clear.append(U([part(14, h).buffer(.4, join_style='mitre'), minus(far, U([shapely.buffer(o.g, wide(o)+7) for o in others])) if others else far]))
                if l.town.any() and h > 3: back = l.g if i % 2 == 0 else shapely.reverse(l.g); side.append(shapely.buffer(shapely.ops.substring(back, 0, 10), m+6, cap_style='flat'))
    return U(on), U(clear), U(side)

def ways(load, r):
    src = load.src; W = SimpleNamespace(); K = lambda *k: r.kind.isin(k).to_numpy(); g, half = r.geometry.values, r.half.to_numpy(float); buf = lambda m, more=0: U(shapely.buffer(g[m], half[m]+more, quad_segs=4))
    lots = parcels(load)
    lines = centre_lines(r); link = r.geometry[flag(r, 'is_link')]; one = r.geometry[r.oneway != 0]; near = lambda G: shapely.STRtree(G.values)
    for a, T in (('link', near(link)), ('one', near(one))):
        for l in lines: setattr(l, a, len(T.query(l.g.interpolate(.5, normalized=True), predicate='dwithin', distance=.1)) > 0)
    # a parcel that a road runs through (more than a metre inside its edge) is a park, the port or an old lot under a viaduct: it cannot cut that road
    cl = np.array([l.g for l in lines]+list(g[K('lane')]), object); through = np.zeros(len(lots), bool)
    if len(lots) and len(cl):
        i, j = shapely.STRtree(lots).query(cl, predicate='intersects'); L = shapely.length(meet(cl[i], shapely.buffer(lots[j], -1, quad_segs=1))); through[j[L > 1]] = True
    fp = outlines(load)
    # a lot, by its map, may take the edge of a road but never its middle: only a building does that
    core = minus(U(np.concatenate([shapely.buffer(np.array([l.g for l in lines], object), 2.6, quad_segs=2), shapely.buffer(g[K('lane')], 2.2, quad_segs=2)])), U(shapely.buffer(fp.geometry.values, .3, join_style='mitre')))
    closed_lots = minus(U(lots[~through]), core); all_lots = U(lots); J = junctions(lines)
    walks, rides = g[K('sidewalk')], g[K('bike', 'path')]; E = widths(src, lines, J, lots[~through], walks, rides, [l.one for l in lines]); S = survey(load); fit(lines, U([S.road, S.service]))
    at = lambda l, v: lambda d: np.interp(d, l.s, v)
    body = np.array([U([ribbon(l, at(l, -l.right), at(l, l.left)), l.g.buffer(float(min(l.left.min(), l.right.min()))*.96, quad_segs=4)]) for l in lines], object)
    ahead, deck, beside = bridgeheads(load, lines); road = U([minus(U(body), closed_lots) if len(lines) else shapely.Polygon(), S.road, ahead])
    # corners: 5 m curves where two streets meet, and nowhere else (a median must stay open)
    c = [q for q, _, _ in J]; disc = shapely.buffer(np.array(c, object), 24, quad_segs=6) if J else np.zeros(0, object)
    pair = safe(shapely.union, meet(body[[i for _, i, _ in J]], disc), meet(body[[j for _, _, j in J]], disc)) if J else np.zeros(0, object)
    fillet = meet(shapely.buffer(shapely.buffer(pair, 5, quad_segs=4), -5, quad_segs=4), shapely.buffer(np.array(c, object), 19, quad_segs=6)) if J else pair; fillet = minus(fillet, S.road.buffer(8, quad_segs=2)) if J and not S.road.is_empty else fillet      # surveyed corners are right already
    closed = U([area(minus(U([road, *fillet]), closed_lots).buffer(.15, join_style='mitre').buffer(-.15, join_style='mitre')), road])      # also welds hairline cracks
    closed = clean(closed); road = area(meet(road, closed))
    lanes = U([minus(U(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF+1)), all_lots), minus(buf(K('lane')), closed_lots)])
    mid = lambda *k: minus(U(shapely.buffer(g[K(*k)], 1.3, quad_segs=2)), U(shapely.buffer(fp.geometry.values, .3, join_style='mitre')))
    survey_wins = lambda g, a, keep: g if a.is_empty else U([minus(g, a.buffer(3, quad_segs=2)), keep, a])          # and the middle of a mapped way stays, also where the survey stops at a sidewalk
    lanes = survey_wins(lanes, S.lane, mid('lane')); service = minus(survey_wins(buf(K('service', 'aisle', 'driveway')), S.service, mid('service', 'aisle', 'driveway')), S.road); W.loose = U([buf(K('service', 'aisle', 'driveway', 'lane') & r.loose.to_numpy()), S.loose])
    # raised ground: between the kerb and the lots beside a town street, and out to any sidewalk that runs along the road
    flat = U([x for l in lines for s, e in ((1, l.left), (-1, l.right)) for x in stretch(l, ~l.up[:, 0 if s > 0 else 1], *((at(l, e-.3), at(l, e+9)) if s > 0 else (at(l, -e-9), at(l, -e+.3))))])
    streets = load('city_public_streets'); drive = U([U(shapely.buffer(streets.geometry.values, 17)), U(shapely.buffer(np.array([l.g for l in lines if l.town.any()], object), 14))])
    walks = shapely.buffer(walks, .85, quad_segs=3)
    if not S.walk.is_empty: walks = np.array([*polygons(minus(walks, S.walk.buffer(2.5, quad_segs=2))), *polygons(S.walk)], object)
    band = closed.buffer(6.5); shapely.prepare(band); walks_near = area(meet(U(walks[shapely.intersects(walks, band)]), band)) if len(walks) else shapely.Polygon()
    fast = verge(r); raised = U([minus(meet(closed.buffer(7, quad_segs=4), drive), U([all_lots, flat, fast])), minus(meet(closed.buffer(2.2, quad_segs=3), beside), fast), area(U([closed, walks_near]).buffer(2.2, quad_segs=3).buffer(-2.2, quad_segs=3))])
    air = airside(src); raised = tidy(area(minus(minus(clean(U([raised, closed])), closed), U([*fp.geometry.values, air, deck]))), .35)          # no kerb, sidewalk or tree on the airfield
    cut = U([lanes, service]); W.apron = area(meet(raised, cut)); walk = area(tidy(minus(raised, cut), .3).simplify(.05)); shapely.prepare(walk)
    # which of it is paved
    ring = area(meet(minus(all_lots.buffer(3.35, quad_segs=3), all_lots.buffer(1.65, quad_segs=3)), walk)) if len(lots) else shapely.Polygon()     # no sidewalk on the map: it runs where the mapped ones do, 2.5 m from the lots
    known = U(walks); missing = [p for p in polygons(minus(ring, known.buffer(4.5, quad_segs=2))) if p.area > 18] if not ring.is_empty else []
    if missing and not S.road.is_empty: done = S.road.buffer(14, quad_segs=2); shapely.prepare(done); missing = [p for p in missing if not done.intersects(p)]       # surveyed: there is none
    if missing and not known.is_empty: shapely.prepare(known); missing = [p for p in missing if shapely.dwithin(p, known, 150)]
    track = area(meet(buf(K('bike')), walk)); foot = buf(K('path', 'plaza', 'walkway', 'gravel', 'board')); cross = buf(K('crossing')); W.missing = sum(p.area for p in missing)/1.7
    town = busy(src, walk, fp); paved = meet(U([known, *[meet(p.buffer(.8), ring) for p in missing], cross, foot, town, W.apron.buffer(1.2)]).buffer(.35).buffer(-.35), walk)
    verge_ = area(minus(meet(clean(tidy(area(planted(E, area(minus(minus(minus(walk, paved), beside), track)))), .4)), walk), track))
    W.road, W.closed, W.walk, W.lanes, W.service, W.boulevard, W.track, W.busy = road, closed, walk, lanes, service, verge_, track, town
    W.paved = area(minus(minus(walk, verge_), track))
    W.low = U([meet(cross, closed.buffer(.05)), W.apron])
    W.air = area(minus(air, U([closed, walk, W.apron, cut, *fp.geometry.values]))); W.rest = area(minus(drive, U([all_lots, closed, walk, W.apron, cut, air])))
    # roads without raised ground
    W.drive = area(meet(U([x for l in lines if l.cls != 'motorway' for x in stretch(l, ~l.up.any(1), at(l, -l.right), at(l, l.left), 40)]), road))
    edge = lambda which, a, b: U([x for l in lines if l.cls != 'motorway' for k, s, e in ((0, 1, l.left), (1, -1, l.right)) for x in stretch(l, which(l)[:, k], *((at(l, e+a), at(l, e+b)) if s > 0 else (at(l, -e-b), at(l, -e-a))), 12)])
    aside = U([closed, walk, W.apron, lanes, service, air, U(shapely.buffer(g[K('path', 'bike', 'gravel', 'trail', 'crossing', 'walkway', 'plaza')], 1.6, quad_segs=2))]); W.curb = area(minus(edge(lambda l: l.low, -.02, .2), aside)); W.shoulder = area(minus(edge(lambda l: ~l.up & ~l.low, -.1, .7), aside))
    hard = area(U([closed, walk, W.apron, lanes, service, air, U(fp.geometry.values)])); free = lambda x: area(minus(area(x), hard))
    W.side = free(U([known, cross, buf(K('walkway'))])); W.steps = stairs(src, r, closed); W.path, W.bike, W.gravel, W.board, W.plaza = (free(buf(K(k))) for k in ('path', 'bike', 'gravel', 'board', 'plaza')); W.trail = free(buf(K('trail')))
    if not S.walk.is_empty: near = S.walk.buffer(.6, quad_segs=2); W.path, W.gravel, W.plaza = (area(minus(x, near)) for x in (W.path, W.gravel, W.plaza))
    if not S.board.is_empty: W.board = area(minus(U([W.board, S.board]), hard))
    if not (W.path.is_empty or W.bike.is_empty):                       # walking and cycling side by side: one surface, no strip of grass between
        both = U([W.path, W.bike]); gap = [p for p in polygons(minus(both.buffer(.65, quad_segs=3).buffer(-.65, quad_segs=3), both)) if p.distance(W.path) < .02 and p.distance(W.bike) < .02]; W.path = free(minus(U([W.path, *shapely.buffer(np.array(gap, object), .03)]), W.bike))
    return W

def stairs(src, r, closed):
    """Flights that climb more than 0.35 m: (line from the bottom up, half width)."""
    m = r.kind.eq('steps').to_numpy(); g = r.geometry.values[m]; from pipeline.streets.kerbs import base; H = base(src); out = []
    for q, w in zip(g, r.half.to_numpy(float)[m]):
        if q.length < 1 or q.intersects(closed): q = area_line(minus(q, closed)) if q.length >= 1 else None
        if q is None or q.length < 1: continue
        x, y = shapely.get_coordinates(q)[[0, -1]].T; h = H(x, y); rise = float(h[1]-h[0])
        if abs(rise) > .35: out.append((q if rise > 0 else q.reverse(), float(w)))
    return out
def area_line(g): L = [p for p in parts(g) if p.geom_type == 'LineString']; return max(L, key=lambda p: p.length) if L else None

def verge(r):
    """Ground beside the motorway and its ramps: grass, no sidewalk, except where a street runs along it."""
    m = r['class'].eq('motorway'); street = r['class'].isin([k for k in HALF if k != 'motorway'])
    if not m.any(): return shapely.Polygon()
    return minus(U(shapely.buffer(r.geometry[m].values, 24)), U(shapely.buffer(r.geometry[street].values, 11)))

KINDS = 'road closed walk paved boulevard track apron low drive curb shoulder lanes service loose side path bike gravel trail board plaza rest busy air'.split()
def save(src):
    load, r = vectors(src); W = ways(load, r); e0, n0 = parse(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)
    rows = [(p, k, np.nan) for k in KINDS for p in polygons(meet(getattr(W, k), box))]+[(l, 'steps', w) for l, w in W.steps]
    f = WORK/'ways'/f'{src}.parquet'; f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.tmp')
    gpd.GeoDataFrame({'kind': [k for _, k, _ in rows], 'half': np.array([w for *_, w in rows], float)}, geometry=[g for g, *_ in rows], crs=CRS).to_parquet(t); os.replace(t, f); return W
def table(src):
    f = WORK/'ways'/f'{src}.parquet'; here = Path(__file__).parent; from_ = [here/'ways.py', here/'kerbs.py', WORK/'vec/osm_roads.parquet', WORK/'vec/parcels.parquet', WORK/'G5'/f'{src}_buildings.parquet', WORK/'K2'/f'{src}_airfield.parquet']
    if not f.exists() or any(p.exists() and p.stat().st_mtime > f.stat().st_mtime for p in from_): save(src)
    return gpd.read_parquet(f)
@lru_cache(2)
def of(src):
    t = table(src); g, k = t.geometry.values, t.kind.to_numpy(); W = SimpleNamespace(**{n: shapely.multipolygons(g[k == n]) for n in KINDS}); m = k == 'steps'; W.steps = list(zip(g[m], t.half[m])); return W
def boulevards(src): return list(shapely.get_parts(of(src).boulevard))
def paved(src): return list(shapely.get_parts(of(src).paved))
def clear(src): W = of(src); return U([W.closed, W.air, W.lanes, W.service, W.apron, W.path, W.bike, W.gravel, W.board, W.trail, W.side, minus(W.paved, W.busy), W.track, *[l.buffer(w) for l, w in W.steps]])

if __name__ == '__main__':
    import sys, time
    for s in sys.argv[1:]: t = time.time(); W = save(s); print(s, f'{time.time()-t:.1f} s,', f'{W.missing:.0f} m of sidewalk interpolated;', 'm2', {k: round(getattr(W, k).area) for k in KINDS})
