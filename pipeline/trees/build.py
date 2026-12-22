"""Crowns found in the scan joined to the City and OSM tree records: one table of trees for a tile and its margin."""
import json, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import min_weight_full_bipartite_matching
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, parse
from pipeline.common.landmarks import outline
from pipeline.trees.detect import detect, vec, R, MARGIN
from pipeline.trees.kinds import kind_of

REACH, BIG = 4.0, 60          # match distance (m); trunk diameter (cm) from which split crowns are joined

def records(src):
    """City inventory and OSM tree points inside the tile and its margin."""
    e0, n0 = parse(src); e0, n0, e1, n1 = e0-MARGIN+2, n0-MARGIN+2, e0+SRC+MARGIN-2, n0+SRC+MARGIN-2
    def load(f):
        g = vec(f, shapely.box(e0, n0, e1, n1)); x, y = g.geometry.centroid.x, g.geometry.centroid.y
        return g.assign(e=x, n=y)[(x >= e0) & (x < e1) & (y >= n0) & (y < n1)]
    c = load('city_public_trees')
    c = c[~c.genus_name.isin(['STUMP', 'PLANTING', 'VACANT'])].reset_index(drop=True)
    c['kind'] = [kind_of(g, cv) for g, cv in zip(c.genus_name, c.cultivar_name)]
    o = load('osm_land')
    o = o[(o['class'] == 'tree') & (o.geom_type == 'Point')].reset_index(drop=True)
    def osm_kind(s):
        t = json.loads(s) if isinstance(s, str) else dict(s or [])
        genus = t.get('genus') or (t.get('species') or '').split(' ')[0]
        if genus: return kind_of(genus, t.get('species', '').partition("'")[2].strip("'"))
        return {'needleleaved': 1, 'broadleaved': 0}.get(t.get('leaf_type'), -1)
    o['kind'] = [osm_kind(s) for s in o.source_tags]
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
    """-> e n height radius; rec (kind from a record, else -1); src: scan | young | hidden; city; re, rn (the City's point, if matched)."""
    xy, cxy = t[['e', 'n']].to_numpy(float), c[['e', 'n']].to_numpy(float)
    ih, di = c.height_m.to_numpy(float), c.diameter_cm.to_numpy(float)
    ci, ti = assign(cxy, xy, ih, t.height.to_numpy(float))
    t['src'] = 'scan'; t['rec'] = -1; t.loc[ti, 'rec'] = c.kind.to_numpy()[ci]
    t['city'] = False; t.loc[ti, 'city'] = True; t['re'] = np.nan; t['rn'] = np.nan; t.loc[ti, ['re', 'rn']] = cxy[ci]

    # several crowns around one big recorded trunk, and no other record near them -> one crown
    matched = np.zeros(len(t), bool); matched[ti] = True
    gone = np.zeros(len(t), bool)
    big = di[ci] >= BIG
    if big.any():
        ctree, ttree = cKDTree(cxy), cKDTree(xy)
        for k, m in sorted(zip(ci[big], ti[big]), key=lambda p: -di[p[0]]):
            reach = np.clip(1.5 + 0.07*di[k], 5, 9)        # expected crown radius from trunk diameter
            parts = [q for q in ttree.query_ball_point(cxy[k], reach)
                     if not matched[q] and not gone[q]
                     and np.hypot(*(xy[q]-xy[m])) < t.radius[q]+t.radius[m]+1
                     and 0.5 < t.height[q]/t.height[m] < 1.25
                     and all(r == k for r in ctree.query_ball_point(xy[q], max(t.radius[q], REACH)))]
            if not parts: continue
            parts = [m]+parts; w = t.area.to_numpy()[parts]
            t.loc[m, ['e', 'n']] = (w[:, None]*xy[parts]).sum(0)/w.sum()
            t.loc[m, 'radius'] = max(t.radius[m], min(np.sqrt(w.sum()*R*R/np.pi), reach))
            t.loc[m, 'height'] = t.height.to_numpy()[parts].max()
            gone[parts[1:]] = True
    t = t[~gone].reset_index(drop=True)

    # OSM leaf type / species for crowns the city has nothing on
    free = np.flatnonzero(t.rec.to_numpy() < 0); o = o[o.kind >= 0]
    oi, fi = assign(o[['e', 'n']].to_numpy(float), t[['e', 'n']].to_numpy(float)[free])
    t.loc[free[fi], 'rec'] = o.kind.to_numpy()[oi]

    # recorded trees without a crown of their own
    rest = np.setdiff1d(np.arange(len(c)), ci); N = d['chm'].shape[0]
    col = np.clip(((c.e.to_numpy()[rest]-d['e0'])/R).astype(int), 0, N-1)
    row = np.clip(((d['y1']-c.n.to_numpy()[rest])/R).astype(int), 0, N-1)
    yy, xx = np.mgrid[-3:4, -3:4]; disc = xx*xx+yy*yy <= 9          # 1.5 m around the point
    top = d['chm'][np.clip(row[:, None]+yy[disc], 0, N-1), np.clip(col[:, None]+xx[disc], 0, N-1)].max(1, initial=0)
    q = t[['e', 'n']].to_numpy(float); radius = t.radius.to_numpy()
    covered = np.zeros(len(rest), bool)
    if len(q) and len(rest):
        near = cKDTree(q).query_ball_point(cxy[rest], 9)
        for a, v in enumerate(near): covered[a] = any(np.hypot(*(q[b]-cxy[rest[a]])) <= radius[b] for b in v)
    rec_h = np.nan_to_num(ih[rest], nan=3.)
    clear = top <= 2
    young = clear & (rec_h <= 5)
    hidden = ~clear & ~covered                  # something there that the detector threw out
    add = young | hidden
    k = rest[add]
    h = np.where(young[add], np.clip(rec_h[add], 1.5, 5), np.clip(np.minimum(rec_h[add], top[add]), 2, None))
    crown = np.clip(0.5 + 0.07*np.nan_to_num(di[k], nan=8.), 0.8, np.where(young[add], 2.5, 4))
    new = pd.DataFrame(dict(e=c.e.to_numpy()[k], n=c.n.to_numpy()[k], height=h, radius=np.minimum(crown, h*.6),
                            rec=c.kind.to_numpy()[k], src=np.where(young[add], 'young', 'hidden'), city=True, re=c.e.to_numpy()[k], rn=c.n.to_numpy()[k]))
    return pd.concat([t, new], ignore_index=True) if len(new) else t

def trees(src):
    t, d = detect(src)
    t = t[t.why == 'tree'].drop(columns=['why', 'row', 'col']).reset_index(drop=True)
    # tower edges and balconies look like 30-60 m poles 2 m wide hugging a building; real tall trees are wider or stand clear of walls
    if len(t) and len(d['fp']):
        near = gpd.GeoSeries.from_xy(t.e, t.n).sindex.query(d['fp'].geometry.buffer(7).values, predicate='intersects')[1]
        slim = (t.height > 20) & (t.height/t.radius > 8) & t.index.isin(near); t = t[~slim].reset_index(drop=True)
    c, o = records(src)
    t = join(t, d, c, o)
    # flagpoles, masts and lamps on a landmark's decks pass for trees; keep only recorded ones there
    if len(t):
        on = gpd.GeoSeries.from_xy(t.e, t.n).intersects(outline().buffer(5)).to_numpy() & (t.rec == -1).to_numpy(); t = t[~on].reset_index(drop=True)
    e0, n0 = parse(src)
    return t, int(((c.e >= e0) & (c.e < e0+SRC) & (c.n >= n0) & (c.n < n0+SRC)).sum())
