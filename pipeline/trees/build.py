"""Crowns found in the scan joined to the City and OSM tree records: one table of trees for a tile and its margin."""
import json, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import min_weight_full_bipartite_matching
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.ground import bare
from pipeline.common.landmarks import outline
from pipeline.pylons.clear import not_trees
from pipeline.trees.fixed import LIST
from pipeline.trees.detect import detect, vec, widest, R, MARGIN
from pipeline.trees.kinds import kind_of
from pipeline.trees.model import dice

LISTS = 'city_public_trees', 'ubc_trees', 'dnv_trees'       # the towns' own lists, all with the same columns
REACH = 4.0                   # match distance (m)
FIR, LEAFY, UNKNOWN = -1, 0, -2      # `rec` when a record says no more than that; > 0 = the kind

def records(src):
    """The towns' inventories and OSM tree points inside the tile and its margin."""
    e0, n0 = parse(src); e0, n0, e1, n1 = e0-MARGIN+2, n0-MARGIN+2, e0+SRC+MARGIN-2, n0+SRC+MARGIN-2
    def load(f):
        g = vec(f, shapely.box(e0, n0, e1, n1)); x, y = g.geometry.centroid.x, g.geometry.centroid.y
        return g.assign(e=x, n=y)[(x >= e0) & (x < e1) & (y >= n0) & (y < n1)]
    lists = [load(f)[['e', 'n', 'genus_name', 'species_name', 'cultivar_name', 'height_m', 'diameter_cm']+(['hedge'] if f.startswith('ubc') else [])] for f in LISTS if (WORK/'vec'/f'{f}.parquet').exists()]
    c = pd.concat([g for g in lists if len(g)] or lists[:1], ignore_index=True)
    c = c[~c.genus_name.isin(['STUMP', 'PLANTING', 'VACANT']) & ~(c.hedge.fillna(False).astype(bool) if 'hedge' in c else False)].reset_index(drop=True)
    c['kind'] = np.array([kind_of(*a) for a in zip(c.genus_name, c.species_name, c.cultivar_name)], int); c.loc[c.kind == -1, 'kind'] = UNKNOWN
    o = load('osm_land')
    o = o[(o['class'] == 'tree') & (o.geom_type == 'Point')].reset_index(drop=True)
    def osm_kind(s):
        t = json.loads(s) if isinstance(s, str) else dict(s or [])
        name = (t.get('species') or t.get('genus') or t.get('taxon') or '').partition("'"); w = name[0].split(); k = kind_of(w[0] if w else '', ' '.join(w[1:]), name[2])
        return k if k > 0 else {'needleleaved': FIR, 'broadleaved': LEAFY}.get(t.get('leaf_type'), UNKNOWN)
    o['kind'] = np.array([osm_kind(s) for s in o.source_tags], int)
    return c, o

def assign(a, b, ha=None, hb=None):
    """Best one-to-one pairing of points a to points b within REACH: (index in a, index in b)."""
    if not len(a) or not len(b): return np.array([], int), np.array([], int)
    near = cKDTree(b).query_ball_point(a, REACH)
    i = np.repeat(np.arange(len(a)), [len(v) for v in near]); j = np.fromiter((k for v in near for k in v), int)
    cost = np.hypot(*(a[i]-b[j]).T) + 0.01
    if ha is not None: cost += np.nan_to_num(np.minimum(0.2*np.abs(ha[i]-hb[j]), 3))
    m, n = len(a), len(b)                              # a spare column per row = "leave unmatched", dearer than any pair
    g = csr_matrix((np.r_[cost, np.full(m, 20.)], (np.r_[i, np.arange(m)], np.r_[j, n+np.arange(m)])), (m, n+m))
    row, col = min_weight_full_bipartite_matching(g)
    return row[col < n], col[col < n]

def join(t, d, c, o):
    """-> e n height radius base; rec; dbh (cm, the City's); src: scan | young | hidden; city; re, rn (the City's point, if matched)."""
    xy, cxy = t[['e', 'n']].to_numpy(float), c[['e', 'n']].to_numpy(float)
    ih, di = c.height_m.to_numpy(float), c.diameter_cm.to_numpy(float)
    ci, ti = assign(cxy, xy, ih, t.height.to_numpy(float))
    t['src'] = 'scan'; t['rec'] = UNKNOWN; t.loc[ti, 'rec'] = c.kind.to_numpy()[ci]; t['dbh'] = np.nan; t.loc[ti, 'dbh'] = di[ci]
    t['city'] = False; t.loc[ti, 'city'] = True; t['re'] = np.nan; t['rn'] = np.nan; t.loc[ti, ['re', 'rn']] = cxy[ci]

    # OSM leaf type / species for crowns the city has nothing on
    free = np.flatnonzero(t.rec.to_numpy() == UNKNOWN); o = o[o.kind != UNKNOWN]
    oi, fi = assign(o[['e', 'n']].to_numpy(float), t[['e', 'n']].to_numpy(float)[free])
    t.loc[free[fi], 'rec'] = o.kind.to_numpy()[oi]

    # recorded trees without a crown of their own
    rest = np.setdiff1d(np.arange(len(c)), ci); N = d['chm'].shape[0]
    col = np.clip(((c.e.to_numpy()[rest]-d['e0'])/R).astype(int), 0, N-1)
    row = np.clip(((d['y1']-c.n.to_numpy()[rest])/R).astype(int), 0, N-1)
    yy, xx = np.mgrid[-3:4, -3:4]; disc = xx*xx+yy*yy <= 9          # 1.5 m around the point
    top = d['chm'][np.clip(row[:, None]+yy[disc], 0, N-1), np.clip(col[:, None]+xx[disc], 0, N-1)].max(1, initial=0)
    rec_h = np.nan_to_num(ih[rest], nan=3.); young = (top <= 2) & (rec_h <= 5)
    # under another tree's crown: only if that one's trunk is not right beside it, and then the two share the room
    q = np.r_[t[['e', 'n']].to_numpy(float), t.loc[t.city, ['re', 'rn']].to_numpy(float)]
    room = cKDTree(q).query(cxy[rest])[0] if len(q) and len(rest) else np.full(len(rest), 99.)
    hidden = (top > 2) & (room > 3.6)
    add = young | hidden; k = rest[add]
    h = np.where(young[add], np.clip(rec_h[add], 1.5, 5), np.clip(np.minimum(rec_h[add]*1.25+1, top[add]), 2, None))
    crown = np.clip(0.5 + 0.07*np.nan_to_num(di[k], nan=8.), 0.8, np.where(young[add], 2.5, np.clip(room[add]*.75, 2, 6)))
    new = pd.DataFrame(dict(e=c.e.to_numpy()[k], n=c.n.to_numpy()[k], height=h, radius=np.minimum(crown, h*.6), rec=c.kind.to_numpy()[k], dbh=di[k],
                            src=np.where(young[add], 'young', 'hidden'), city=True, re=c.e.to_numpy()[k], rn=c.n.to_numpy()[k]))
    return pd.concat([t, new], ignore_index=True) if len(new) else t

def woods(src):
    """Woodland: where trees grow as they like. One prepared shape over the tile and its margin."""
    e0, n0 = parse(src); g = vec('osm_land', shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)); g = g[g['class'].isin(['wood', 'forest']) & g.geom_type.str.contains('Polygon')]
    w = shapely.union_all(g.geometry.values) if len(g) else shapely.Polygon(); shapely.prepare(w); return w

def understorey(t, d, wood, src):
    """What the canopy hides from the scan: young hemlock and cedar, vine maple. Invented, about 45 a hectare, more in the gaps."""
    e0, n0 = parse(src)
    if wood.is_empty: return t
    S = 9.; i, j = (a.ravel() for a in np.mgrid[np.floor((e0-MARGIN)/S):(e0+SRC+MARGIN)/S, np.floor((n0-MARGIN)/S):(n0+SRC+MARGIN)/S]); x, y = i*S, j*S
    e = x+S*dice(x, y, 21); n = y+S*dice(x, y, 22); N = d['chm'].shape[0]
    k = shapely.contains_xy(wood, e, n); e, n, x, y = e[k], n[k], x[k], y[k]
    r = np.clip(((d['y1']-n)/R).astype(int), 0, N-1); c = np.clip(((e-d['e0'])/R).astype(int), 0, N-1); top = d['chm'][r, c]
    k = (top > 1) & (dice(x, y, 23) < np.where(top < 15, .5, .33)); e, n, x, y, top = e[k], n[k], x[k], y[k], top[k]
    if len(t) and len(e): k = cKDTree(t[['e', 'n']].to_numpy(float)).query(np.c_[e, n])[0] > 2.6; e, n, x, y, top = e[k], n[k], x[k], y[k], top[k]
    if not len(e): return t
    h = np.minimum(2.2+8.5*dice(x, y, 24)**1.7, np.maximum(top*.6, 2.2)); fir = dice(x, y, 25) < .55
    new = pd.DataFrame(dict(e=e, n=n, height=h, radius=np.clip(np.where(fir, .22, .36)*h*(.8+.4*dice(x, y, 26)), .7, 3), rec=np.where(fir, FIR, LEAFY), dbh=np.nan, src='under', city=False))
    return pd.concat([t, new], ignore_index=True)

def by_fixed(t): return np.min([np.hypot(t.e-e, t.n-n) for q in LIST for e, n in q['at']], 0)

def trees(src, walls=None):
    c, o = records(src)
    t, d = detect(src, c[['e', 'n']].to_numpy(float))
    t = t[t.why == 'tree'].drop(columns=['why', 'row', 'col']).reset_index(drop=True); wood = woods(src)
    near = gpd.GeoSeries.from_xy(t.e, t.n).sindex.query(d['fp'].geometry.buffer(7).values, predicate='intersects')[1] if len(t) and len(d['fp']) else []
    t = join(t, d, c, o); t['wood'] = shapely.contains_xy(wood, t.e.to_numpy(float), t.n.to_numpy(float)); mast = np.zeros(len(t), bool)
    if len(t):
        free = (t.src == 'scan') & (t.rec == UNKNOWN); ratio = t.height/t.radius
        # tower edges and balconies look like 30-60 m poles 2 m wide hugging a building; real tall trees are wider or stand clear of walls
        mast |= (free & (t.height > 20) & (ratio > 8) & t.index.isin(near)).to_numpy()
        # lamps, masts and crossings of wires: slim, with their echoes at the top or on a recorded pole
        slim = (free & ~t.wood & (t.radius < 1.7) & (t.height > 6) & (ratio > 4.5)).to_numpy(); P = poles(src)
        by = cKDTree(P).query(t[['e', 'n']].to_numpy(float))[0] < 1.5 if len(P) else np.zeros(len(t), bool)
        mast |= slim & ((t.filled < .32).to_numpy() | by) | (free & by & (t.radius < 1.3)).to_numpy()
        # container cranes, building cranes and pylons: 25-75 m tall and far slimmer than any fir that stands clear, and stretched out, cliff-steep, bare for most of their height or hardly hit by the scan
        lone = (free & ~t.wood & (t.height > 24) & (ratio > 14)).to_numpy()
        mast |= lone & ((t.height > 55) | (t.elong > 2.2) | (t.slope > 9) | (t.slope < 1.5) | (t.base > .6) | (t.points < 2.5*t.height)).to_numpy()
        # in a port terminal what stands clear of the edge is containers, yard cranes, heaps and conveyors
        yard = docks(src); mast |= free.to_numpy() & shapely.contains_xy(yard, t.e.to_numpy(float), t.n.to_numpy(float))
        # a high-voltage line's wires and towers: points in the air with nothing below them (pipeline/pylons)
        g = bare(src)(t.e.to_numpy(float), t.n.to_numpy(float)); mast |= free.to_numpy() & not_trees(src, t.e, t.n, g, g+t.height)
        # flagpoles, masts and lamps on a landmark's decks pass for trees; keep only recorded ones there
        marks, at = outline(), gpd.GeoSeries.from_xy(t.e, t.n); mast |= free.to_numpy() & np.where(t.wood | (by_fixed(t) < 40), at.intersects(marks.buffer(1)), at.intersects(marks.buffer(5))) # in a wood, and round trees that carry a walk, the forest comes right up to it
    t = understorey(t[~mast].reset_index(drop=True), d, wood, src); t['wood'] = shapely.contains_xy(wood, t.e.to_numpy(float), t.n.to_numpy(float)); t['city'] = t.city.fillna(False).astype(bool)
    if 'base' not in t: t['base'] = np.nan
    e0, n0 = parse(src)
    return t, int(((c.e >= e0) & (c.e < e0+SRC) & (c.n >= n0) & (c.n < n0+SRC)).sum()), int(mast.sum())

def docks(src):
    e0, n0 = parse(src); g = vec('osm_land_use', shapely.box(e0-MARGIN, n0-MARGIN, e0+SRC+MARGIN, n0+SRC+MARGIN)); g = g[g['class'].eq('industrial') & g.name.fillna('').str.contains('Terminal|Centerm|Vanterm')]
    y = shapely.buffer(shapely.union_all(g.geometry.values), -15) if len(g) else shapely.Polygon(); shapely.prepare(y); return y

def poles(src):
    e0, n0 = parse(src); box = shapely.box(e0-MARGIN, n0-MARGIN, e0+SRC+MARGIN, n0+SRC+MARGIN); g = vec('osm_detail', box); g = g[(g.geom_type == 'Point') & g.kind.astype(str).str.contains('pole|tower|lamp')]
    return np.vstack([shapely.get_coordinates(x.geometry.values) for x in (vec('city_street_lighting_poles', box), g)])
