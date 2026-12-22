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
vectors(src) -> load, r     load(name): a vector file round the tile; r: the ways at ground level, with `kind` (KIND below) and `half`
boulevards(src), paved(src) -> polygons;   clear(src): everything a trunk, pole or fence must keep off, as one geometry."""
import hashlib, os, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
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
U = lambda a: shapely.union_all(np.asarray(a, object)) if len(a) else shapely.Polygon()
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
        x = lines[i].g.intersection(lines[j].g.buffer(1.5))
        for p in parts(x):
            c = p.centroid; ta = lines[i].at([lines[i].g.project(c)])[1][0]; tb = lines[j].at([lines[j].g.project(c)])[1][0]
            if abs(ta@tb) < .82: out.append((c, i, j))
    return out

# ---- what is it?
def share(g, area):
    """How much of each line lies in the area, 0..1."""
    if area.is_empty or not len(g): return np.zeros(len(g))
    shapely.prepare(area); hit = shapely.intersects(g, area); out = np.zeros(len(g)); out[hit] = shapely.length(shapely.intersection(g[hit], area))/np.maximum(shapely.length(g[hit]), .1); return out

def unmapped(r, load):
    """TomTom's extra roads ('unknown'): True for those worth drawing. The rest are specks in parking lots, second copies of a mapped road, or lines through buildings."""
    u = r['class'].eq('unknown').to_numpy(); keep = np.zeros(len(r), bool)
    if not u.any(): return keep
    g = r.geometry.values; inf = load('osm_infrastructure'); lot = area(inf.geometry[inf['class'].eq('parking')].values); b = load('osm_buildings').geometry.values
    known = g[~u & ~r['class'].isin(['footway', 'steps', 'path', 'cycleway', 'pedestrian']).to_numpy()]; T = shapely.STRtree(known); x = g[u]
    double = np.array([shapely.length(q.intersection(U(shapely.buffer(known[T.query(q, predicate='dwithin', distance=6)], 6))))/max(q.length, .1) for q in x])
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

def curve(g, far=25, most=np.radians(55), step=4.):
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

def vectors(src):
    e0, n0 = parse(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)
    @lru_cache(None)
    def read(name):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = g.geometry.make_valid(); return g
    load = lambda name: read(name).copy()
    load.src = src
    r = load('osm_roads'); r = r[(pd.to_numeric(r.level, errors='coerce').fillna(0) == 0) & ~flag(r, 'is_tunnel') & ~flag(r, 'is_bridge') & ~flag(r, 'is_indoor') & (r.length > .05)].copy()
    r = r[~r['class'].eq('unknown').to_numpy() | unmapped(r, load)].copy(); r.loc[r['class'].eq('unknown'), 'class'] = 'service'
    r.geometry = [curve(g) for g in r.geometry]; return load, classify(r, load)

def parcels(load):
    """Lots of the City, and of the other towns where the City has none."""
    a = np.array(polygons(load('city_property_parcel_polygons').geometry.values), object)
    if not (WORK/'vec/parcels.parquet').exists(): return a
    b = np.array(polygons(load('parcels').geometry.values), object); known = np.zeros(len(b), bool)
    if len(a) and len(b): known[shapely.STRtree(a).query(shapely.point_on_surface(b), predicate='within')[0]] = True
    return np.r_[a, b[~known]]

# ---- how wide is it?
def rays(p, n, s, geoms, reach=16):
    """Distance from each point to the first of the geometries on its left (s = 1) or right (-1)."""
    ray = shapely.linestrings(np.stack([p+n*s*.5, p+n*s*reach], 1)) if len(p) else np.zeros(0, object); out = np.full(len(p), np.inf)
    if len(p) and len(geoms): i, j = shapely.STRtree(geoms).query(ray, predicate='intersects'); np.minimum.at(out, i, shapely.distance(shapely.points(p[i]), shapely.intersection(ray[i], geoms[j])))
    return out

def beside(p, t, n, s, lines, reach=14):
    """The same, to the first line that runs along the street (within 25 degrees)."""
    seg = [shapely.get_coordinates(l) for l in lines]
    if not seg or not len(p): return np.full(len(p), np.inf)
    a = np.concatenate([c[:-1] for c in seg]); b = np.concatenate([c[1:] for c in seg]); d = b-a; L = np.linalg.norm(d, axis=1); k = L > .3; a, b, d = a[k], b[k], d[k]/L[k, None]
    ray = shapely.linestrings(np.stack([p+n*s*.5, p+n*s*reach], 1)); S = shapely.linestrings(np.stack([a, b], 1)); i, j = shapely.STRtree(S).query(ray, predicate='intersects'); m = np.abs((t[i]*d[j]).sum(1)) > .9; i, j = i[m], j[m]
    out = np.full(len(p), np.inf); np.minimum.at(out, i, shapely.distance(shapely.points(p[i]), shapely.intersection(ray[i], S[j]))); return out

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
    return verge.difference(U([shapely.geometry.shape(s) for s, _ in shapes(m, m > 0, transform=T)])) if m.any() else verge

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

def busy(src, walk):
    """Where buildings stand right behind the walk for most of the block: there it is paved from kerb to wall."""
    e0, n0 = parse(src); M, S = 60, 2; N = (SRC+2*M)//S; T = from_origin(e0-M, n0+SRC+M, S, S); fp = footprints(src); g = fp.geometry[fp.geometry.area > 60].values
    if not len(g) or walk.is_empty: return shapely.Polygon()
    paint = lambda G: rasterize(G, (N, N), transform=T, dtype='u1', all_touched=True) > 0; on = paint([walk]); near = paint(shapely.buffer(g, 3.2, quad_segs=2)) & on
    front = on & (distance_transform_edt(on)*S <= 3.2)               # both edges: a wall can touch only the outer one
    v = gaussian_filter((near & front).astype('f4'), 11)/np.maximum(gaussian_filter(front.astype('f4'), 11), 1e-3); m = ((v > .24) & on).astype('u1')
    return U([shapely.geometry.shape(s) for s, k in shapes(m, m > 0, transform=T)]).buffer(2.5).buffer(-1) if m.any() else shapely.Polygon()

def ways(load, r):
    src = load.src; W = SimpleNamespace(); K = lambda *k: r.kind.isin(k).to_numpy(); g, half = r.geometry.values, r.half.to_numpy(float); buf = lambda m, more=0: U(shapely.buffer(g[m], half[m]+more, quad_segs=4))
    lots = parcels(load)
    lines = centre_lines(r); link = r.geometry[flag(r, 'is_link')]; one = r.geometry[r.oneway != 0]; near = lambda G: shapely.STRtree(G.values)
    for a, T in (('link', near(link)), ('one', near(one))):
        for l in lines: setattr(l, a, len(T.query(l.g.interpolate(.5, normalized=True), predicate='dwithin', distance=.1)) > 0)
    # a parcel that a road runs through is a park, the port or a new development, not a private lot: it cannot cut that road
    cl = np.array([l.g for l in lines]+list(g[K('lane')]), object); through = np.zeros(len(lots), bool)
    if len(lots) and len(cl):
        i, j = shapely.STRtree(lots).query(cl, predicate='intersects'); L = shapely.length(shapely.intersection(cl[i], lots[j])); through[j[L > 8]] = True
    closed_lots = U(lots[~through]); all_lots = U(lots); J = junctions(lines)
    walks, rides = g[K('sidewalk')], g[K('bike', 'path')]; E = widths(src, lines, J, lots[~through], walks, rides, [l.one for l in lines])
    at = lambda l, v: lambda d: np.interp(d, l.s, v)
    body = np.array([U([ribbon(l, at(l, -l.right), at(l, l.left)), l.g.buffer(float(min(l.left.min(), l.right.min()))*.96, quad_segs=4)]) for l in lines], object)
    road = U(body).difference(closed_lots) if len(lines) else shapely.Polygon()
    # corners: 5 m curves where two streets meet, and nowhere else (a median must stay open)
    c = [q for q, _, _ in J]; disc = shapely.buffer(np.array(c, object), 24, quad_segs=6) if J else np.zeros(0, object)
    pair = shapely.union(shapely.intersection(body[[i for _, i, _ in J]], disc), shapely.intersection(body[[j for _, _, j in J]], disc)) if J else np.zeros(0, object)
    fillet = shapely.intersection(shapely.buffer(shapely.buffer(pair, 5, quad_segs=4), -5, quad_segs=4), shapely.buffer(np.array(c, object), 19, quad_segs=6)) if J else pair
    closed = area(U([road, *fillet]).difference(closed_lots).buffer(.15, join_style='mitre').buffer(-.15, join_style='mitre')).union(road)      # also welds hairline cracks
    lanes = U([U(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF+1)).difference(all_lots), buf(K('lane')).difference(closed_lots)])
    service = buf(K('service', 'aisle', 'driveway')); W.loose = buf(K('service', 'aisle', 'driveway', 'lane') & r.loose.to_numpy())
    # raised ground: between the kerb and the lots beside a town street, and out to any sidewalk that runs along the road
    flat = U([x for l in lines for s, e in ((1, l.left), (-1, l.right)) for x in stretch(l, ~l.up[:, 0 if s > 0 else 1], *((at(l, e-.3), at(l, e+9)) if s > 0 else (at(l, -e-9), at(l, -e+.3))))])
    streets = load('city_public_streets'); drive = U([U(shapely.buffer(streets.geometry.values, 17)), U(shapely.buffer(np.array([l.g for l in lines if l.town.any()], object), 14))])
    walks = shapely.buffer(walks, .85, quad_segs=3); band = closed.buffer(6.5); shapely.prepare(band); walks_near = area(U(walks[shapely.intersects(walks, band)]).intersection(band)) if len(walks) else shapely.Polygon()
    fast = verge(r); raised = U([closed.buffer(7, quad_segs=4).intersection(drive).difference(U([all_lots, flat, fast])), area(U([closed, walks_near]).buffer(2.2, quad_segs=3).buffer(-2.2, quad_segs=3))])
    fp = footprints(src); raised = tidy(area(raised.difference(closed).difference(U(fp.geometry.values))), .35)
    cut = U([lanes, service]); W.apron = area(raised.intersection(cut)); walk = area(tidy(raised.difference(cut), .3).simplify(.05)); shapely.prepare(walk)
    # which of it is paved
    ring = area(all_lots.buffer(3.35, quad_segs=3).difference(all_lots.buffer(1.65, quad_segs=3)).intersection(walk)) if len(lots) else shapely.Polygon()     # no sidewalk on the map: it runs where the mapped ones do, 2.5 m from the lots
    known = U(walks); missing = [p for p in polygons(ring.difference(known.buffer(4.5, quad_segs=2))) if p.area > 18] if not ring.is_empty else []
    if missing and not known.is_empty: shapely.prepare(known); missing = [p for p in missing if shapely.dwithin(p, known, 150)]
    track = area(buf(K('bike')).intersection(walk)); foot = buf(K('path', 'plaza', 'walkway', 'gravel', 'board')); cross = buf(K('crossing')); W.missing = sum(p.area for p in missing)/1.7
    town = busy(src, walk); paved = U([known, *[p.buffer(.8).intersection(ring) for p in missing], cross, foot, town, W.apron.buffer(1.2)]).buffer(.35).buffer(-.35).intersection(walk)
    verge_ = area(tidy(area(planted(E, area(walk.difference(paved).difference(track)))), .4).simplify(.08).intersection(walk).difference(track))
    W.road, W.closed, W.walk, W.lanes, W.service, W.boulevard, W.track, W.busy = road, closed, walk, lanes, service, verge_, track, town
    W.paved = area(walk.difference(verge_).difference(track))
    W.low = U([cross.intersection(closed.buffer(.05)), W.apron])
    W.rest = area(drive.difference(U([all_lots, closed, walk, W.apron, cut])))
    # roads without raised ground
    W.drive = area(U([x for l in lines if l.cls != 'motorway' for x in stretch(l, ~l.up.any(1), at(l, -l.right), at(l, l.left), 40)]).intersection(road))
    edge = lambda which, a, b: U([x for l in lines if l.cls != 'motorway' for k, s, e in ((0, 1, l.left), (1, -1, l.right)) for x in stretch(l, which(l)[:, k], *((at(l, e+a), at(l, e+b)) if s > 0 else (at(l, -e-b), at(l, -e-a))), 12)])
    aside = U([closed, walk, W.apron, lanes, service, U(shapely.buffer(g[K('path', 'bike', 'gravel', 'trail', 'crossing', 'walkway', 'plaza')], 1.6, quad_segs=2))]); W.curb = area(edge(lambda l: l.low, -.02, .2).difference(aside)); W.shoulder = area(edge(lambda l: ~l.up & ~l.low, -.1, .7).difference(aside))
    hard = U([closed, walk, W.apron, lanes, service, U(fp.geometry.values)]); free = lambda x: area(x.difference(hard))
    W.side = free(U([known, cross, buf(K('walkway'))])); W.steps = stairs(src, r, closed); W.path, W.bike, W.gravel, W.board, W.plaza = (free(buf(K(k))) for k in ('path', 'bike', 'gravel', 'board', 'plaza')); W.trail = free(buf(K('trail')))
    if not (W.path.is_empty or W.bike.is_empty):                       # walking and cycling side by side: one surface, no strip of grass between
        both = U([W.path, W.bike]); gap = [p for p in polygons(both.buffer(.65, quad_segs=3).buffer(-.65, quad_segs=3).difference(both)) if p.distance(W.path) < .02 and p.distance(W.bike) < .02]; W.path = free(U([W.path, *shapely.buffer(np.array(gap, object), .03)]).difference(W.bike))
    return W

def stairs(src, r, closed):
    """Flights that climb more than 0.35 m: (line from the bottom up, half width)."""
    m = r.kind.eq('steps').to_numpy(); g = r.geometry.values[m]; from pipeline.streets.kerbs import base; H = base(src); out = []
    for q, w in zip(g, r.half.to_numpy(float)[m]):
        if q.length < 1 or q.intersects(closed): q = area_line(q.difference(closed)) if q.length >= 1 else None
        if q is None or q.length < 1: continue
        x, y = shapely.get_coordinates(q)[[0, -1]].T; h = H(x, y); rise = float(h[1]-h[0])
        if abs(rise) > .35: out.append((q if rise > 0 else q.reverse(), float(w)))
    return out
def area_line(g): L = [p for p in parts(g) if p.geom_type == 'LineString']; return max(L, key=lambda p: p.length) if L else None

def verge(r):
    """Ground beside the motorway and its ramps: grass, no sidewalk, except where a street runs along it."""
    m = r['class'].eq('motorway'); street = r['class'].isin([k for k in HALF if k != 'motorway'])
    if not m.any(): return shapely.Polygon()
    return U(shapely.buffer(r.geometry[m].values, 24)).difference(U(shapely.buffer(r.geometry[street].values, 11)))

KINDS = 'road closed walk paved boulevard track apron low drive curb shoulder lanes service loose side path bike gravel trail board plaza rest busy'.split()
def save(src):
    load, r = vectors(src); W = ways(load, r); e0, n0 = parse(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)
    rows = [(p, k, np.nan) for k in KINDS for p in polygons(shapely.intersection(getattr(W, k), box))]+[(l, 'steps', w) for l, w in W.steps]
    f = WORK/'ways'/f'{src}.parquet'; f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.tmp')
    gpd.GeoDataFrame({'kind': [k for _, k, _ in rows], 'half': np.array([w for *_, w in rows], float)}, geometry=[g for g, *_ in rows], crs=CRS).to_parquet(t); os.replace(t, f); return W
def table(src):
    f = WORK/'ways'/f'{src}.parquet'; here = Path(__file__).parent; from_ = [here/'ways.py', here/'kerbs.py', WORK/'vec/osm_roads.parquet', WORK/'vec/parcels.parquet', WORK/'G5'/f'{src}_buildings.parquet']
    if not f.exists() or any(p.exists() and p.stat().st_mtime > f.stat().st_mtime for p in from_): save(src)
    return gpd.read_parquet(f)
@lru_cache(2)
def of(src):
    t = table(src); g, k = t.geometry.values, t.kind.to_numpy(); W = SimpleNamespace(**{n: shapely.multipolygons(g[k == n]) for n in KINDS}); m = k == 'steps'; W.steps = list(zip(g[m], t.half[m])); return W
def boulevards(src): return list(shapely.get_parts(of(src).boulevard))
def paved(src): return list(shapely.get_parts(of(src).paved))
def clear(src): W = of(src); return U([W.closed, W.lanes, W.service, W.apron, W.path, W.bike, W.gravel, W.board, W.trail, W.side, W.paved.difference(W.busy), W.track, *[l.buffer(w) for l, w in W.steps]])

if __name__ == '__main__':
    import sys, time
    for s in sys.argv[1:]: t = time.time(); W = save(s); print(s, f'{time.time()-t:.1f} s,', f'{W.missing:.0f} m of sidewalk interpolated;', 'm2', {k: round(getattr(W, k).area) for k in KINDS})
