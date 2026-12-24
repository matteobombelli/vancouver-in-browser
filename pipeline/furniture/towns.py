"""What stands along the streets of the towns, for which the City of Vancouver keeps no records: once for the whole region, so that tiles agree along their edges.
usage: python -m pipeline.furniture.towns        after a change of the OSM or dnv_* tables; about a minute -> data/work/vec/towns_<name>.parquet
Recorded things first (District of North Vancouver, Burnaby, OpenStreetMap), then the gaps are filled with what such a street usually has, at the City's own density. Tables:
  lamps      wood: the arm hangs on a power pole; post: a low post; real; geometry, or for filled ones the street's middle line `c` and the side (nx, ny): records() puts them `back` metres behind the drawn kerb
  hydrants, manholes, basins, valves, boxes          signals: one point per junction, `type` as in city_traffic_signals          stops: missing stop signs, on the side street
  poles      wooden poles along streets and lanes: line, k (order), real, and c/nx/ny as above          things: benches, bins, racks...                streets: one line per block, `hblock`, `streetuse` as in city_public_streets, zone, wired
records(load, closed) -> a load() whose City tables also hold these rows, everything filled in standing at the kerb that is drawn."""
import json, sys, time, zlib, numpy as np, pandas as pd, geopandas as gpd, shapely, shapely.ops
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from pipeline.common.grid import CRS, SRC, WORK, parse
from pipeline.common.region import region
from pipeline.names.text import street as spell
from pipeline.cars.bays import DEEP, bays
MAIN, SIDE = ['trunk', 'primary', 'secondary', 'tertiary'], ['residential', 'unclassified', 'living_street']
WIDE = {'trunk': 7.5, 'primary': 7, 'secondary': 6.3, 'tertiary': 5.4, 'residential': 4.4, 'unclassified': 4.4, 'living_street': 3.5}       # usual half carriageway, to begin with
ZONE = {'residential': 'home', 'commercial': 'shop', 'retail': 'shop', 'industrial': 'work', 'aboriginal_land': 'home', 'farmland': 'farm', 'park': 'green', 'nature_reserve': 'green', 'golf_course': 'green', 'university': 'campus'}
OF = {'city_street_lighting_poles': 'lamps', 'city_water_hydrants': 'hydrants', 'city_traffic_signals': 'signals', 'city_public_streets': 'streets', 'city_sewer_manholes': 'manholes', 'city_sewer_catch_basins': 'basins', 'city_water_control_valves': 'valves',
      'city_street_lighting_junction_boxes': 'boxes'}
dice = lambda *k: zlib.crc32(repr(k).encode())/2**32
flag = lambda g, c: g[c].astype(str).eq('True').to_numpy()
xy = lambda g: shapely.get_coordinates(shapely.centroid(np.asarray(g.geometry.values if hasattr(g, 'geometry') else g, object)))
vec = lambda n, **k: gpd.read_parquet(WORK/f'vec/{n}.parquet', **k)
LISTED = ['DNV', 'by']                                               # these towns' own lists are complete: nothing is added to them

def records(load, closed):
    """closed: the carriageways the tile draws (streets.ways)."""
    def towns(name):
        g = load(name)
        if 'cx' not in g or not len(g): return g
        at = kerbside(g, closed); m = np.isfinite(at[:, 0]); keep = m | g['cx'].isna().to_numpy()
        return g.set_geometry(gpd.GeoSeries(np.where(m, shapely.points(np.nan_to_num(at)), np.asarray(g.geometry.values, object)), g.index, crs=CRS))[keep]
    def both(name):
        if name not in OF: return towns(name) if name.startswith('towns_') else load(name)
        a, b = load(name).assign(real=True), towns(f'towns_{OF[name]}'); return pd.concat([a, b], ignore_index=True) if len(b) else a
    both.src = getattr(load, 'src', None); return both

def lane_lines(load):
    """Centre lines of all lanes: the City's own, OSM's alleys elsewhere."""
    r = load('osm_roads'); al = r.geometry[r.subclass.astype(str).eq('alley')].values; city = shapely.union_all(load('city_city_boundary').geometry.values); al = al[~shapely.contains(city, shapely.line_interpolate_point(al, .5, normalized=True))]
    return shapely.get_parts(np.concatenate([np.asarray(load('city_lanes').geometry.values, object), np.asarray(al, object)]))

def kerbside(g, closed):
    """Rows with a middle line point (cx, cy) and a side (nx, ny) -> where they stand: `back` metres behind the drawn kerb there (nan where no carriageway is drawn)."""
    c, n = g[['cx', 'cy']].to_numpy(float), g[['nx', 'ny']].to_numpy(float); out = np.full(c.shape, np.nan); hit = np.flatnonzero(np.isfinite(c[:, 0]))
    if not len(hit) or closed.is_empty: return out
    ray = shapely.linestrings(np.stack([c, c+n*26], 1)[hit]); part, i = shapely.get_parts(shapely.intersection(ray, closed), return_index=True); i = hit[i]; far = np.zeros(len(c))
    k = (shapely.get_type_id(part) == 1) & (shapely.distance(shapely.points(c[i]), part) < 2.5); e = shapely.get_coordinates(shapely.get_point(part[k], -1)); np.maximum.at(far, i[k], np.hypot(*(e-c[i[k]]).T)); m = (far > 1) & (far < 22)
    out[m] = c[m]+n[m]*(far+g['back'].to_numpy(float))[m, None]; return out

# ---------------------------------------------------------------- the streets
def area():
    """The region with a little margin, less the City itself."""
    t = shapely.union_all([shapely.box(e, n, e+SRC, n+SRC) for e, n in map(parse, region())]).buffer(100); return t.difference(vec('city_city_boundary').union_all())

def split(lines, names):
    """Merged streets cut where another street meets them -> (piece, index of its line), and the junction points."""
    tree = shapely.STRtree(lines); i, j = tree.query(lines, predicate='dwithin', distance=1.); k = (i < j) & (names[i] != names[j]); i, j = i[k], j[k]; p, m = shapely.get_parts(shapely.intersection(lines[i], shapely.buffer(lines[j], 1.)), return_index=True); p = shapely.centroid(p)
    cuts = [[] for _ in lines]; d1, d2 = shapely.line_locate_point(lines[i[m]], p), shapely.line_locate_point(lines[j[m]], p)
    for a, b, x, y in zip(i[m], j[m], d1, d2): cuts[a].append(x); cuts[b].append(y)
    out = []
    for q, (l, c) in enumerate(zip(lines, cuts)):
        c = np.unique(np.round(c, 1)); c = c[(c > 4) & (c < l.length-4)]; c = c[np.r_[True, np.diff(c) > 4]] if len(c) else c; e = [0, *c, l.length]; out += [(shapely.ops.substring(l, a, b), q) for a, b in zip(e[:-1], e[1:])]
    return out, shapely.get_coordinates(p), np.c_[i[m], j[m]]

def numbers(B):
    """A number for every block, which its covers and parked cars are drawn by. A block in the table in use keeps its own, so a new town changes nothing in the others (without the table all are numbered afresh)."""
    f = WORK/'vec/towns_streets.parquet'; old = {}
    if f.exists(): o = gpd.read_parquet(f, columns=['hblock', 'geometry']); old = dict(zip(o.geometry.to_wkb(), o.hblock.str.split(' ').str[0].astype(int)))
    n = max(old.values(), default=-1)+1; out = []
    for g in shapely.to_wkb(B.geometry.values):
        k = old.pop(g, None); out.append(n if k is None else k); n += k is None
    return out

def zones(mid):
    """What a street runs through: the smallest patch of land use round its middle; where there is none, houses tell."""
    lu = vec('osm_land_use', columns=['class', 'geometry']); lu = lu[lu['class'].isin(list(ZONE)) & lu.geom_type.str.contains('Polygon')]; i, j = shapely.STRtree(lu.geometry.values).query(mid, predicate='dwithin', distance=20)
    d = pd.DataFrame(dict(i=i, z=lu['class'].map(ZONE).to_numpy()[j], a=lu.area.to_numpy()[j])).sort_values('a').drop_duplicates('i').set_index('i').z.reindex(range(len(mid))); return d.fillna('').to_numpy(object)

def streets(T):
    """-> blocks (one row each), whole streets (merged by name), junction points with the two streets that meet."""
    r = vec('osm_roads', columns=['id', 'class', 'name', 'level', 'oneway', 'is_bridge', 'is_tunnel', 'is_link', 'is_under_construction', 'is_abandoned', 'geometry']); mid = shapely.line_interpolate_point(r.geometry.values, .5, normalized=True); shapely.prepare(T)
    r = r[r['class'].isin(MAIN+SIDE) & ~flag(r, 'is_tunnel') & ~flag(r, 'is_under_construction') & ~flag(r, 'is_abandoned') & shapely.contains(T, mid)]; link = flag(r, 'is_link'); L = []
    r = r[~link]; r = r.assign(key=r.name.fillna(r.id), one=r.oneway != 0, bridge=flag(r, 'is_bridge'))
    for (_, cls, one, bridge), g in r.groupby(['key', 'class', 'one', 'bridge']):
        name = g.name.iloc[0]
        q = [a.reverse() if o < 0 else a for a, o in zip(g.geometry, g.oneway)]; m = shapely.line_merge(shapely.union_all(q) if not one else shapely.multilinestrings(q), directed=one)
        L += [(p, name if isinstance(name, str) else '', cls, one, bridge) for p in shapely.get_parts(m) if p.length > 8]
    W = pd.DataFrame(L, columns=['geometry', 'name', 'cls', 'one', 'bridge']).sort_values(['name', 'cls'], kind='stable').reset_index(drop=True); lines = W.geometry.to_numpy(object); key = np.where(W.name.eq(''), '#'+W.index.astype(str), W.name).astype(object)
    pieces, J, who = split(lines, key); own = np.array([q for _, q in pieces]); B = W.iloc[own].reset_index(drop=True); B['geometry'] = [p for p, _ in pieces]; B['line'] = own; g = B.geometry.to_numpy(object); mid = shapely.line_interpolate_point(g, .5, normalized=True); B['zone'] = zones(mid)
    # built up? houses within 45 m for every 100 m of street
    h = vec('osm_buildings', columns=['geometry']); i, _ = shapely.STRtree(shapely.centroid(h.geometry.values)).query(g, predicate='dwithin', distance=45); L = shapely.length(g); B['built'] = np.bincount(i, minlength=len(B))/np.maximum(L, 60)*100
    B.loc[B.zone.eq('') & (B.built > 1.5), 'zone'] = 'home'; B.loc[B.zone.eq(''), 'zone'] = 'open'
    d = vec('dnv_streets'); d = d[d.town.notna()].reset_index(drop=True); i, dist = shapely.STRtree(d.geometry.values).query_nearest(mid, max_distance=60, return_distance=True, all_matches=False); B['town'] = ''; B.loc[i[0], 'town'] = d.town.to_numpy()[i[1]]
    from pipeline.common.region import town
    tile = lambda p: np.array([town(f'{int(a//SRC*SRC)}_{int(b//SRC*SRC)}') or '' for a, b in shapely.get_coordinates(p)]); own = tile(mid); own = np.where(shapely.contains(shapely.union_all(vec('by_boundary').geometry.values), mid), 'by', np.where(own == 'by', 'nw', own)); B.loc[B.town.eq(''), 'town'] = own[B.town.eq('')]; B['west'] = np.all([tile(shapely.get_point(g, i)) == 'wv' for i in (0, -1)], 0)          # the District's streets reach into West Vancouver ('DWV')
    # airport and campus say more than land use does
    apron = vec('osm_infrastructure', columns=['class', 'geometry']); apron = apron[apron['class'].isin(['runway', 'taxiway', 'apron'])]; air = shapely.union_all(apron.geometry.values); isle = B.town.eq('ri').to_numpy() & shapely.dwithin(mid, air, 900) & ~B['zone'].eq('home').to_numpy(); B.loc[isle, 'zone'] = 'airport'
    campus = vec('ubc_boundary').union_all(); B.loc[shapely.dwithin(mid, campus, 5), 'zone'] = 'campus'
    B['use'] = np.where(B.cls.isin(['trunk', 'primary', 'secondary']), 'Arterial', np.where(B.cls.eq('tertiary'), 'Collector', 'Residential')); B.loc[B.zone.isin(['airport', 'farm', 'green', 'open']) & (B.built < 1.5) | B.bridge | B.zone.eq('airport'), 'use'] = 'Rural'      # nobody parks there
    return B, W, J, who, key

class Taken:
    """Points already there; a new one must keep its distance."""
    def __init__(s, r): s.r, s.d = r, {}
    def free(s, p, r=None):
        r = r or s.r; i, j = int(p[0]//s.r), int(p[1]//s.r); return all(np.hypot(q[0]-p[0], q[1]-p[1]) >= r for a in range(i-1, i+2) for b in range(j-1, j+2) for q in s.d.get((a, b), []))
    def add(s, p): s.d.setdefault((int(p[0]//s.r), int(p[1]//s.r)), []).append(p)

def along(l, d):
    """Points on a line and the normal to its left."""
    d = np.atleast_1d(d); p = shapely.get_coordinates(shapely.line_interpolate_point(l, d)); t = shapely.get_coordinates(shapely.line_interpolate_point(l, np.minimum(d+3, l.length)))-shapely.get_coordinates(shapely.line_interpolate_point(l, np.maximum(d-3, 0))); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    return p, np.c_[-t[:, 1], t[:, 0]]
def rows(out, **k): return gpd.GeoDataFrame(pd.DataFrame(out).assign(**k), geometry='geometry', crs=CRS)
def spot(p, n, half, back=.9, **k): q = p+n*(half+back); return dict(cx=p[0], cy=p[1], nx=n[0], ny=n[1], back=back, geometry=shapely.Point(q), **k)
AT = ('cx', 'cy', 'nx', 'ny', 'back', 'geometry')

# ---------------------------------------------------------------- poles and lamps
def poles(B, W, T):
    """Wooden poles along streets. Where some are recorded on a street, the row between them is closed; where none are, only old section roads of Richmond get one, most streets of West Vancouver,
    and in Burnaby and New Westminster the longer streets without a lane behind the houses: the new quarters and the centres have their wires underground."""
    det = vec('osm_detail'); o = det[det.kind.isin(['power=pole', 'man_made=utility_pole'])]; h = vec('dnv_light_poles'); h = h[h.kind.eq('hydro')]; P = np.r_[xy(o), xy(h)]; b = vec('by_light_poles'); b = xy(b[b.kind.eq('hydro')]); P = np.r_[P, b[cKDTree(P).query(b)[0] > 6]]; P = P[shapely.contains_xy(T, *P.T)]; tree = shapely.STRtree(shapely.points(P)); out = []; wired = np.zeros(len(B), bool); used, had = Taken(24), set()
    A = lanes(T); alley = shapely.STRtree(A.geometry.values); W = pd.concat([W.assign(lane=False), A.assign(lane=True)], ignore_index=True)
    for i, l in enumerate(W.geometry):
        m = B.line.to_numpy() == i; L = l.length; cls = W.cls[i]; half = 1.9 if W.lane[i] else WIDE[cls]; near = tree.query(l, predicate='dwithin', distance=half+(3 if W.lane[i] else 5.5))
        if W.bridge[i]: continue
        at = shapely.line_locate_point(l, shapely.points(P[near])) if len(near) else np.zeros(0); c, n = along(l, at) if len(near) else (np.zeros((0, 2)), np.zeros((0, 2))); lat = ((P[near]-c)*n).sum(1); marks = []
        for s in (1, -1):                                             # recorded ones: rows on this side, with gaps of up to 170 m closed
            k = np.flatnonzero((lat*s > (1 if W.lane[i] else 2.4)) & (at > 1) & (at < L-1)); k = k[np.argsort(at[k])]; run = []
            for a, b in zip(k, [*k[1:], None]):
                run.append((at[a], near[a]))
                if b is None or at[b]-at[a] > 170:
                    if len(run) > 1: marks.append((s, run))
                    run = []
                elif at[b]-at[a] > 62: m_ = int(np.ceil((at[b]-at[a])/48)); run += [(at[a]+(at[b]-at[a])*q/m_, -1) for q in range(1, m_)]
        if W.lane[i]:
            if not marks and W.home[i] and L > 35: s = 1 if dice(round(l.centroid.x), 'side') < .5 else -1; marks.append((s, [(v, -1) for v in np.linspace(4, L-4, int(np.ceil((L-8)/39))+1)]))
        elif not marks and L > 160 and cls in MAIN+['unclassified', 'residential'] and not W.one[i]:
            z = B.zone[m].value_counts().idxmax(); t = B.town[m].value_counts().idxmax(); a, b = shapely.get_coordinates(l)[[0, -1]]; straight = np.hypot(*(b-a)) > .97*L
            old = t == 'ri' and (z in ('farm', 'open', 'work') or z == 'home' and straight and (cls in MAIN and L > 300 or L > 420)) or B.west[m].all() and z in ('home', 'open') and B.built[m].median() > 1.2 or t in ('by', 'nw') and z in ('home', 'work') and straight and L > 240 and not len(alley.query(l.interpolate(.5, normalized=True), predicate='dwithin', distance=65))
            if old and not B.centre[m].any(): s = 1 if dice(W.name[i], 'side') < .5 else -1; m_ = max(int(round((L-20)/46)), 1); marks.append((s, [(v, -1) for v in np.linspace(10, L-10, m_+1)]))
        for s, run in marks:
            key = len(out); d = np.array([v for v, _ in run]); p, n = along(l, d)
            for k, (q, u, (v, own)) in enumerate(zip(p, n, run)):
                real = own >= 0; x = P[own] if real else q+u*s*(half+.9)
                if own in had if real else not used.free(x): continue
                used.add(x); r = spot(q, u*s, half, line=key, k=k, real=real, main=cls in MAIN, lane=bool(W.lane[i]))
                if real: had.add(own); r.update(geometry=shapely.Point(x))
                if real or W.lane[i]: r.update(cx=np.nan)             # recorded: exactly there; in a lane there is no kerb
                out.append(r)
            for j in np.flatnonzero(m): e = shapely.line_locate_point(l, shapely.line_interpolate_point(B.geometry[j], .5, normalized=True)); wired[j] |= d[0]-60 < e < d[-1]+60
    B['wired'] = wired; return rows(out), P

def lanes(T):
    """OSM's alleys outside the City, joined; `home` where houses stand along them and no dense centre is near."""
    r = vec('osm_roads', columns=['subclass', 'geometry']); r = r[r.subclass.astype(str).eq('alley')]; r = r[shapely.contains(T, shapely.line_interpolate_point(r.geometry.values, .5, normalized=True))]
    g = [p for p in shapely.get_parts(shapely.line_merge(shapely.union_all(r.geometry.values))) if p.length > 12]; g = rows(dict(geometry=g)); mid = shapely.line_interpolate_point(g.geometry.values, .5, normalized=True)
    return pd.DataFrame(dict(geometry=g.geometry.to_numpy(object), name='', cls='residential', one=False, bridge=False, home=np.isin(zones(mid), ['home', '']) & ~centre(g)))

def lamps(B, T, pole):
    """Recorded lamps; then, where a lit street has none, one every so many metres: on both sides of a main street, on one side of a quiet one, on the wooden poles where it has them."""
    d = vec('dnv_light_poles'); o = vec('osm_detail'); o = o[o.kind.eq('highway=street_lamp')]; k = vec('dnv_park_lights'); k = k[k.kind.eq('park lighting')]; inside = lambda g: g[shapely.contains(T, shapely.centroid(g.geometry.values))]; b = vec('by_light_poles'); w = b.kind.eq('hydro').to_numpy(); q = pole[pole.real]; e, i = cKDTree(xy(q)).query(xy(b)); w = w & (e < 6); b.loc[w, 'geometry'] = q.geometry.to_numpy()[i[w]]; d = pd.concat([d, b], ignore_index=True); d, o, k = inside(d), inside(o), inside(k)
    known = cKDTree(xy(d)); o = o[known.query(xy(o))[0] > 6]; tags = [json.loads(t) if isinstance(t, str) else {} for t in o.tags]; low = d.style.fillna('').str.contains('post top|pedestrian|edgemont') | (d.height < 5.5)
    real = pd.concat([rows(dict(geometry=d.geometry.values), wood=d.kind.eq('hydro').to_numpy(), post=low.to_numpy() & ~d.kind.eq('hydro').to_numpy(), tall=d.height.where(d.height > 2).to_numpy()), rows(dict(geometry=shapely.centroid(o.geometry.values)), wood=[t.get('support') == 'power_pole' for t in tags], post=False),
                      rows(dict(geometry=k.geometry.values), wood=False, post=True)], ignore_index=True).assign(real=True)
    seen = Taken(60); [seen.add(p) for p in xy(real)]; out = []; L = B.geometry.map(lambda g: g.length).to_numpy(); order = np.lexsort((-L, B.cls.map((MAIN+SIDE).index)))
    pp = pole[['cx', 'cy']].to_numpy(float); pt = shapely.STRtree(shapely.points(pp)); own = np.flatnonzero((pole.real & ~pole.lane).to_numpy()); rt = shapely.STRtree(pole.geometry.values[own]); dnv = B.town.isin(LISTED).to_numpy()          # a recorded pole has no point on the middle line
    for i in order:
        b = B.iloc[i]; l = b.geometry; main = b.cls in MAIN; half = WIDE[b.cls]
        if dnv[i] or L[i] < 18 or (b.built < 1.2 and b.zone in ('green', 'farm', 'open') and not (b.cls in ('trunk', 'primary', 'secondary') and b.zone == 'open')): continue
        if b.wired and not b.cls in ('trunk', 'primary', 'secondary'):           # a lamp on every pole or every second one
            for q in sorted({*pt.query(l, predicate='dwithin', distance=1.5).tolist(), *own[rt.query(l, predicate='dwithin', distance=half+5.5)].tolist()}):
                r = pole.iloc[q]; x = np.array([r.geometry.x, r.geometry.y])
                if seen.free(x, 80 if b.west else 38): seen.add(x); out.append(dict(**{a: r[a] for a in AT}, wood=True, post=False))
            continue
        gap, both, least = (46, True, 19) if b.cls in ('trunk', 'primary', 'secondary') else (58, True, 24) if main or b.zone == 'shop' else (46, False, 34); side = 1 if dice(b['name'], 'lamps') < .5 else -1; end = min(11+half, L[i]/2)
        if b.west and not both: gap, least = 85, 60           # few lamps there
        for s in ((side, -side) if both and not b.one else (-1,) if b.one else (side,)):                 # one-way: on the right, where the kerb is
            n_ = max(int(round((L[i]-2*end)/gap)), 0); d_ = end+(np.arange(n_+1)+(.5 if s != side and n_ else 0))*((L[i]-2*end)/max(n_, 1)); d_ = d_[d_ <= L[i]-end+.1]; p, n = along(l, d_)
            for q, u in zip(p, n*s):
                x = q+u*(half+.9)
                if seen.free(x, least): seen.add(x); out.append(spot(q, u, half, wood=False, post=False))
    # car parks: a mast at the head of the bays, about every 32 m
    c, v, lot, _ = bays(vec, shapely.Polygon()); at = c+v*(DEEP/2+.1); k = (np.bincount(lot)[lot] > 30) & shapely.contains_xy(T, *at.T); at, v = at[k], v[k]; k = np.ones(len(at), bool); k[shapely.STRtree(vec('osm_buildings', columns=['geometry']).geometry.values).query(shapely.points(at), predicate='dwithin', distance=1.5)[0]] = False
    for q, u in zip(at[k], v[k]):
        if seen.free(q, 32): seen.add(q); out.append(dict(geometry=shapely.Point(q), wood=False, post=False))
    # campus: low posts along the main walks
    w = vec('ubc_routes'); w = w[w.kind.eq('Primary Pathway')]; m = shapely.line_merge(shapely.union_all(w.geometry.values))
    for l in shapely.get_parts(m):
        if l.length < 20: continue
        d_ = np.arange(min(8, l.length/2), l.length, 26); p, n = along(l, d_)
        for k_, (q, u) in enumerate(zip(p, n)):
            x = q+u*(1 if k_ % 2 else -1)*2.6
            if seen.free(x, 17): seen.add(x); out.append(dict(geometry=shapely.Point(x), wood=False, post=True))
    return pd.concat([real, rows(out, real=False)], ignore_index=True)

# ---------------------------------------------------------------- junctions
def signals(B, J, who, key, T):
    """OSM maps one signal per approach: they become one point per junction, in its middle."""
    i = vec('osm_infrastructure', columns=['class', 'source_tags', 'geometry']); i = i[i['class'].eq('traffic_signals') & i.geom_type.eq('Point')]; p = xy(i); b = xy(vec('by_signals')); p = np.r_[p, b[cKDTree(p).query(b)[0] > 45]]; p = p[shapely.contains_xy(T, *p.T)]; pairs = cKDTree(J).query_pairs(36, output_type='ndarray')
    lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(J), len(J))), directed=False)[1]; d, k = cKDTree(J).query(p); out = []
    for c in np.unique(lab[k[d < 45]]):
        near = np.unique(J[(lab == c)], axis=0); mine = p[(d < 45) & (lab[k] == c)]; near = near[cKDTree(mine).query(near)[0] < 42]; names = {key[a] for a in who[lab == c].ravel()}
        if not len(near): continue
        # approaches on one street only: the button of a crosswalk
        bear = [np.degrees(np.arctan2(*(q-near.mean(0)))) % 180 for q in mine if np.hypot(*(q-near.mean(0))) > 6]; one = len(mine) <= 2 and len(bear) > 1 and max(abs((a-bear[0]+90) % 180-90) for a in bear) < 30
        out.append(dict(geometry=shapely.Point(near.mean(0)), type='Pedestrian Actuated Signal' if one else 'Fixed Time'))
    alone = p[d >= 45]; pairs = cKDTree(alone).query_pairs(36, output_type='ndarray'); lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(alone),)*2), directed=False)[1]
    out += [dict(geometry=shapely.Point(alone[lab == c].mean(0)), type='Pedestrian Actuated Signal') for c in np.unique(lab)]; return rows(out, real=True)

def stops(B, J, who, W, key, sig, T):
    """A quiet street that meets a bigger one has a stop sign, if OSM has none and there is no signal."""
    i = vec('osm_infrastructure', columns=['class', 'geometry']); have = cKDTree(np.r_[xy(i[i['class'].isin(['stop', 'give_way'])]), xy(sig)]); out = []; big = W.cls.isin(MAIN).to_numpy()
    for c, (a, b) in zip(J, who):
        if big[a] == big[b]: continue
        small = b if big[a] else a; l = W.geometry[small]; at = l.project(shapely.Point(c)); h = WIDE[W.cls[a if big[a] else b]]+3
        for v in (at-h-2, at+h+2):
            if 1 < v < l.length-1 and not (W.one[small] and v > at):
                q = shapely.get_coordinates(l.interpolate(v))[0]
                if have.query(c)[0] > 28 and have.query(q)[0] > 14: out.append(dict(geometry=shapely.Point(q)))
    return rows(out, real=False).drop_duplicates('geometry')

# ---------------------------------------------------------------- water and iron
def hydrants(B, T):
    d = pd.concat([vec('dnv_hydrants'), vec('by_hydrants')]); i = vec('osm_infrastructure', columns=['class', 'geometry']); o = i[i['class'].eq('fire_hydrant')]; p = np.r_[xy(d), xy(o)[cKDTree(xy(d)).query(xy(o))[0] > 8]]; p = p[shapely.contains_xy(T, *p.T)]; real = rows(dict(geometry=shapely.points(p)), real=True); seen = Taken(150); [seen.add(q) for q in p]; out = []
    for b in B[~B.town.isin(LISTED) & ~B.bridge & ~(B.zone.isin(['green', 'open', 'farm']) & (B.built < 1.2))].itertuples():
        L = b.geometry.length; d_ = np.array([min(12, L/2), *np.arange(140, L-20, 145)]); p, n = along(b.geometry, d_); s = -1 if b.one else 1 if dice(b.name, 'water') < .5 else -1
        for q, u in zip(p, n*s):
            x = q+u*(WIDE[b.cls]+.9)
            if seen.free(x, 135): seen.add(x); out.append(spot(q, u, WIDE[b.cls]))
    g = pd.concat([real, rows(out, real=False)], ignore_index=True); c = xy(g); g['color'] = [('Red', 'Red', 'Yellow', 'Yellow', 'Blue', 'Green')[int(dice(round(a), round(b))*6)] for a, b in c]; return g

def iron(B, T):
    """Manholes, drains, valves and boxes: the District's and Burnaby's own (which lists no valves); elsewhere a sewer and a storm drain under every street, at the City's spacing."""
    keep = lambda g: g[shapely.contains(T, g.geometry.values)]; a, b, v, x = keep(vec('dnv_sewer_fittings')), keep(vec('dnv_storm_fittings')), keep(vec('dnv_valves')), keep(vec('dnv_light_boxes'))
    a, b = a[a.kind.eq('manhole')], b[b.kind.isin(['manhole', 'sink'])]; grate = b.lid.eq('grated') | b.kind.eq('sink'); M = [rows(dict(geometry=a.geometry.values), type='Sanitary', real=True), rows(dict(geometry=b.geometry[~grate].values), type='Storm', real=True)]
    y = keep(vec('by_manholes')); M.append(rows(dict(geometry=y.geometry.values), type=y.type.to_numpy(), real=True))
    v = v[v.kind.isin(['gate valve', 'zone valve', 'blow off valve'])]; V = [rows(dict(geometry=v.geometry.values), real=True)]; x = pd.concat([x, keep(vec('dnv_traffic_boxes'))]); X = [rows(dict(geometry=x.geometry[x.kind.eq('service panel or box')].values), material=None, real=True)]; D = [rows(dict(geometry=g), real=True) for g in (b.geometry[grate].values, keep(vec('by_basins')).geometry.values)]; X.append(rows(dict(geometry=keep(vec('by_boxes')).geometry.values), material=None, real=True)); m, w, d, j = [], [], [], []
    for i, s in enumerate(B[~B.bridge].itertuples()):
        l = s.geometry; L = l.length; half = WIDE[s.cls]; r = dice(s.hblock, 'iron')
        if L < 25 or s.zone in ('green', 'open', 'farm') and s.built < 1.2: continue
        if s.town not in LISTED:
            for off, kind, gap, start in ((.4, 'Sanitary', 78, 0), (-half*.45, 'Storm', 74, 9)):
                p, n = along(l, np.arange(start+r*6, L-8, gap)); m += [dict(geometry=shapely.Point(q+u*off), type=kind) for q, u in zip(p, n)]
            p, n = along(l, np.arange(min(16, L/2), L-6, 92)); j += [spot(q, u, half, 1.5, material=None) for q, u in zip(p, n)]
        if s.town != 'DNV': p, n = along(l, np.array([10+r*4, 11.5+r*4, L-14])[:3 if L > 60 else 1]); w += [dict(geometry=shapely.Point(q+u*half*.62)) for q, u in zip(p, n)]
        for sgn in (1, -1) if s.town != 'by' else (): p, n = along(l, np.arange(min(15, L/2)+r*5, L-8, 78)); d += [spot(q, u*sgn, half, -.26) for q, u in zip(p, n)]
    f = lambda a, b: pd.concat([*a, rows(b, real=False)], ignore_index=True); return dict(manholes=f(M, m), valves=f(V, w), basins=f(D, d), boxes=f(X, j))

def things(T):
    """Benches, bins, racks and fountains of the District of North Vancouver and Burnaby that OSM lacks, and their cabinets."""
    d, b, c = vec('dnv_park_things'), vec('dnv_litter_bins'), vec('dnv_traffic_boxes'); i = vec('osm_infrastructure', columns=['class', 'geometry']); out = []
    for kind, g, osm in (('bench', d[d.kind.str.startswith('bench')], 'bench'), ('waste_basket', b[~b.kind.eq('dog waste bin')], 'waste_basket'), ('bicycle_parking', d[d.kind.eq('bike rack')], 'bicycle_parking'), ('drinking', d[d.kind.str.contains('fountain')], 'drinking_water'), ('panel', c[c.kind.eq('controller')], None), ('drinking', vec('by_fountains'), 'drinking_water'), ('panel', vec('by_panels'), None)):
        k = cKDTree(xy(i[i['class'].eq(osm)])).query(xy(g))[0] > 6 if osm else np.ones(len(g), bool); out.append(rows(dict(geometry=g.geometry.values[k]), kind=kind))
    g = pd.concat(out, ignore_index=True); return g[shapely.contains(T, g.geometry.values)].assign(real=True)

def centre(B):
    """Dense middle of a town: where shops and offices stand close together, wires are buried."""
    n = vec('osm_names'); k = n.kind.str.startswith(('shop=', 'amenity=restaurant', 'amenity=cafe', 'amenity=bank', 'office=')).to_numpy(bool); t = cKDTree(xy(n[k])); return t.query_ball_point(xy(B), 260, return_length=True) > 25

def main():
    t = time.time(); T = area(); B, W, J, who, key = streets(T); B['centre'] = centre(B); B['hblock'] = [f'{i} {spell(n)}' if n else f'{i} UNNAMED ST' for i, n in zip(numbers(B), B.name)]; shapely.prepare(T); P, _ = poles(B, W, T); S = signals(B, J, who, key, T)
    out = dict(poles=P, lamps=lamps(B, T, P), signals=S, stops=stops(B, J, who, W, key, S, T), hydrants=hydrants(B, T), things=things(T), **iron(B, T), streets=rows(B.rename(columns=dict(use='streetuse')).drop(columns=['line', 'one', 'west'])))
    for k, g in out.items():
        f = WORK/f'vec/towns_{k}.parquet'; g = gpd.GeoDataFrame(g, geometry='geometry', crs=CRS).reset_index(drop=True); g.to_parquet(f.with_suffix('.tmp'), index=False, write_covering_bbox=True); f.with_suffix('.tmp').replace(f)
        print(f'towns_{k}', len(g), f'recorded {int(g.real.sum())}, filled {int((~g.real.astype(bool)).sum())}' if 'real' in g else '')
    b = out['streets']; print((b.assign(km=b.length/1000).pivot_table(index='zone', columns='town', values='km', aggfunc='sum')).fillna(0).round(0).to_string()); print('km with wooden poles', b[b.wired].length.groupby(b.town).sum().div(1000).round(1).to_dict()); print(f'{time.time()-t:.0f} s')
if __name__ == '__main__': main()
