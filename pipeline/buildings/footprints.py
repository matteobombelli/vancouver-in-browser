"""The scan as rasters, and the complete footprint set of a source tile: OSM, then the town's own record (City 2015, District of North Vancouver, UBC), then found in the scan.
Each building keeps the outline that fits the scan best, moved onto it where all of it is off, squared up, and with one wall between neighbours that touch. Last, what was built or pulled down since the scan (renew.py)."""
import numpy as np, geopandas as gpd, pandas as pd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, shape
from shapely.geometry.polygon import orient
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import RAW, WORK, SRC, LEAF, parse
from pipeline.water.mask import masks
from pipeline.buildings.shape import tidy, share_walls, polys
from pipeline.buildings.renew import change
R, M = 0.5, 60
FOOT = ['footway', 'path', 'steps', 'pedestrian', 'cycleway', 'corridor']
N = int((SRC+2*M)/R)

def raster(geoms, values=None, n=N, tr=None, dtype='int32', touched=False):
    pairs = [(g, v) for g, v in zip(geoms, values if values is not None else np.ones(len(geoms))) if not g.is_empty]
    return rf.rasterize(pairs, out_shape=(n, n), transform=tr, dtype=dtype, all_touched=touched) if pairs else np.zeros((n, n), dtype)

def overhead(src):
    """The decks of bridges and guideways over the tile (common/beneath.py) on load()'s cells -> under one, under one or within 1.5 m of it, its surface there, and the ground there as it goes on below."""
    from pipeline.common.beneath import overhead
    from pipeline.common.ground import PAD, fixed
    cover, top = overhead(src); c = (np.arange(N)+.5)*R-M; w = np.ix_(np.round(SRC-c).astype(int)+PAD, np.round(c).astype(int)+PAD)
    if not cover.any(): return cover[w], cover[w], top[w], None
    d, k = ndi.distance_transform_edt(~cover, return_indices=True); return cover[w], (d <= 1.5)[w], top[tuple(k)][w], fixed(src)[0][w]

def load(src):
    """Points of the tile plus a 60 m margin where the neighbouring LiDAR exists, and per-cell rasters (row 0 = north)."""
    e0, n0 = parse(src); s = dict(src=src, x0=e0-M, y1=n0+SRC+M, tr=from_origin(e0-M, n0+SRC+M, R, R))
    box = (e0-M, n0-M, e0+SRC+M, n0+SRC+M); near = [(max(a, box[0]), max(b, box[1]), min(a+LEAF, box[2]), min(b+LEAF, box[3])) for a in range(box[0]//LEAF*LEAF, box[2], LEAF) for b in range(box[1]//LEAF*LEAF, box[3], LEAF)]
    at = lambda f: (np.clip(((s['y1']-f.y)/R).astype('i4'), 0, N-1)*N+np.clip(((f.x-s['x0'])/R).astype('i4'), 0, N-1)).astype('i4')
    g = np.full(N*N, np.inf, 'f4'); P = []
    for q in near: f = scan_read(q, 0, (2,)); np.minimum.at(g, at(f), f.z.astype('f4'))          # leaf by leaf, and only what stands on the ground is kept: all of a dense tile at once takes gigabytes
    g = g.reshape(N, N); s['bare'] = np.isfinite(g); ix = ndi.distance_transform_edt(~s['bare'], return_distances=False, return_indices=True); g = g[tuple(ix)]; del ix
    s['cover'], rim, s['deck'], low = overhead(src); g = np.where(rim & ~s['bare'], low, g).astype('f4') if rim.any() else g
    for q in near:
        f = scan_read(q, 0, (0, 1)); cell, z = at(f), f.z.astype('f4'); hag = z-g.ravel()[cell]; k = np.flatnonzero((hag > 1.8) & (hag < 260))
        P.append(((f.x[k]-s['x0']).astype('f4'), (s['y1']-f.y[k]).astype('f4'), z[k], np.asarray(f.return_number)[k], np.asarray(f.number_of_returns)[k], cell[k], hag[k]))
    P = {n: np.concatenate(v) for n, v in zip(('x', 'y', 'z', 'rn', 'nr', 'cell', 'hag'), zip(*P))}
    if rim.any(): c = P['cell']; up = P['z']-s['deck'].ravel()[c]; k = ~np.where(s['cover'].ravel()[c], up > -2.5, rim.ravel()[c] & (np.abs(up) < 2)); P = {n: v[k] for n, v in P.items()}; del c, up, k          # a deck is no roof
    high = (P['hag'] > 2) & (P['hag'] < 250); cell = P['cell'][high]
    top = np.full(N*N, -np.inf, 'f4'); np.maximum.at(top, cell, P['z'][high]); top = top.reshape(N, N)
    cnt = np.bincount(cell, minlength=N*N).reshape(N, N).astype('f4'); multi = np.bincount(cell[P['nr'][high] > 1], minlength=N*N).reshape(N, N).astype('f4'); del high, cell
    hgt = np.where(np.isfinite(top), top-g, 0).astype('f4'); s['over'] = s['cover'] & (ndi.uniform_filter((s['bare'] | (hgt > 0)).astype('f4'), 5) < .2) if rim.any() else s['cover']          # hidden by it: under a high one the scan still sees some way in from the side
    hgt = np.where(hgt > 0, hgt, ndi.grey_closing(hgt, 3))                       # fill pinholes between pulses
    mf = ndi.uniform_filter(multi, 5)/np.maximum(ndi.uniform_filter(cnt, 5), 1e-6)  # share of multi-return points around a cell
    surf = np.where(hgt > 0, hgt+g, g).astype('f8'); u = np.arange(5)-2; one = np.ones(5)/5; surf -= 50; off = ndi.uniform_filter(surf*surf, 5); off -= ndi.uniform_filter(surf, 5)**2        # variance less what a tilted plane explains
    for a, b in ((u/5, one), (one, u/5)): off -= ndi.correlate1d(ndi.correlate1d(surf, a, axis=1), b, axis=0)**2/2
    flat = (ndi.minimum_filter(hgt, 5) > 2) & (off < .2**2); s['even'] = off < .08**2; del surf, off, cnt, multi      # 2.5 m neighbourhood is a plane; `even`: as smooth as a roof
    planar = ndi.binary_dilation(flat, np.ones((3, 3)), 2) & (hgt > 2)
    veg = (hgt > 2) & ~planar & (mf > .35)
    s.update(P, g=g, hgt=hgt, mf=mf, planar=planar, veg=veg, top=top)
    w = np.zeros((N, N), bool); k = int(M/R); n = int(SRC/R)
    w[k:k+n, k:k+n] = np.repeat(np.repeat(masks(src)[0][:-1, :-1], 2, 0), 2, 1)[::-1]; s['water'] = w
    return s

def square(p, tol=.8):
    """Simplify a traced outline and snap its edges to its main direction and the perpendicular."""
    s = p.simplify(tol)
    def ring(c):
        c = np.asarray(c.coords)[:-1]; d = np.roll(c, -1, 0)-c; l = np.hypot(*d.T)
        a = np.angle((l*np.exp(4j*np.arctan2(d[:, 1], d[:, 0]))).sum())/4; rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        q = c@rot; d = np.roll(q, -1, 0)-q; horiz = np.abs(d[:, 0]) >= np.abs(d[:, 1])
        if horiz.all() or not horiz.any(): return None
        k = int(np.argmax(horiz != np.roll(horiz, 1))); q, horiz, l = np.roll(q, -k, 0), np.roll(horiz, -k), np.roll(l, -k)
        lines = []
        for run in np.split(np.arange(len(q)), np.flatnonzero(np.diff(horiz))+1):    # edges of one direction become one line
            ax = 1 if horiz[run[0]] else 0; mid = (q[run, ax]+np.roll(q, -1, 0)[run, ax])/2
            lines.append((ax, np.average(mid, weights=l[run]+1e-9)))
        v = np.array([[a_[1] if a_[0] == 0 else b[1], a_[1] if a_[0] == 1 else b[1]] for a_, b in zip(lines, lines[1:]+lines[:1])])
        return v@rot.T if len(v) >= 4 else None
    ext = ring(s.exterior)
    if ext is None: return s
    out = Polygon(ext, [h for i in s.interiors if Polygon(i).area > 20 and (h := ring(i)) is not None])
    return out if out.is_valid and .8 < out.area/max(p.area, 1) < 1.2 else s

def trace(mask, s, i0=0, j0=0):
    """Raster mask -> squared polygons."""
    tr = from_origin(s['x0']+j0*R, s['y1']-i0*R, R, R)
    return [square(shape(g)) for g, v in rf.shapes(mask.astype('uint8'), mask, transform=tr) if v]

def read(name, box):
    g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); return g[g.intersects(box)]

def blockers(box):
    """Things that stand high and flat but are not buildings: bridges, viaducts, rail."""
    r = read('osm_roads', box); r = r[r.is_bridge.fillna(False).astype(bool)]
    rail = read('osm_rail', box); rail = rail[~rail.is_tunnel.fillna(False).astype(bool)]
    inf = read('osm_infrastructure', box); inf = inf[(inf.subtype == 'bridge') & inf.geom_type.str.contains('Polygon')]
    return [*r.geometry.buffer(8), *rail.geometry.buffer(3), *inf.geometry.buffer(3)]

def evidence(geoms, s):
    """Share of each polygon's cells where the scan has something solid over 2.5 m, of those it could see; 1 for one that lies under a deck."""
    lab = raster(geoms, np.arange(1, len(geoms)+1), tr=s['tr']).ravel(); solid = ((s['hgt'] > 2.5) & ~s['veg']).ravel(); n = np.bincount(lab, minlength=len(geoms)+1); m = np.bincount(lab, ~s['over'].ravel(), len(geoms)+1)
    return np.where(m < .25*n, 1., np.bincount(lab, solid, len(geoms)+1)/np.maximum(m, 1))[1:]

def detect(s, known, box):
    """Flat, single-return things over 2.5 m and 40 m2 outside every footprint."""
    out = ~raster([g.buffer(1.5) for g in known], tr=s['tr'], dtype='uint8').astype(bool)
    block = raster(blockers(box), tr=s['tr'], dtype='uint8').astype(bool) | ndi.binary_dilation(s['water'], iterations=6)
    cand = out & ~block & ~s['veg'] & (s['hgt'] > 2.5) & (s['mf'] < .35)
    cand = ndi.binary_opening(cand, np.ones((3, 3)), 1)
    lab, _ = ndi.label(cand); found = []
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        m = lab[sl] == k
        if m.sum()*R*R < 40 or s['planar'][sl][m].mean() < .6 or s['mf'][sl][m].mean() > .2: continue
        h = s['hgt'][sl][m]
        if np.median(h) > 25 and m.sum()*R*R < 80: continue                         # crane cabs, mast tops
        m = ndi.binary_closing(np.pad(m, 2), np.ones((3, 3)))
        for p in trace(m, s, sl[0].start-2, sl[1].start-2):
            r = np.asarray(p.minimum_rotated_rectangle.exterior.coords); w, long = sorted(np.hypot(*np.diff(r[:3], axis=0).T))
            if p.area >= 40 and w >= 3.5 and not (long > 5*w and np.median(h) < 6) and p.area/p.minimum_rotated_rectangle.area > .35: found.append(p)
    return found

def doubtful(p, s, known):
    """A piece only the scan knows that is a hedge or a tree, not a building: its surface is nowhere even, and its points lie off the plane of their neighbours. In doubt it stays, and so does what runs along a mapped building: the rest of that roof. (Things on water never get here, see detect.)"""
    y0, x0 = max(int((s['y1']-p.bounds[3])/R)-1, 0), max(int((p.bounds[0]-s['x0'])/R)-1, 0); n = int(max(p.bounds[2]-p.bounds[0], p.bounds[3]-p.bounds[1])/R)+4; w = np.s_[y0:y0+n, x0:x0+n]; k = s['even'][w].shape; core = p.buffer(-1); core = core if core.area > 3 else p; box = p.area/p.minimum_rotated_rectangle.area
    m = raster([core], n=n, tr=from_origin(s['x0']+x0*R, s['y1']-y0*R, R, R), dtype='uint8')[:k[0], :k[1]] > 0
    if m.any() and s['even'][w][m].mean() >= (.03 if box > .55 else .15): return False
    beside = shapely.union_all(shapely.buffer(known.geometries[known.query(p, 'dwithin', distance=3)], 3))
    if beside.intersection(p.exterior).length > .15*p.length: return False
    x, y = s['x'], s['y']; a, b, c, d = core.bounds; k = np.flatnonzero((x > a-s['x0']) & (x < c-s['x0']) & (y > s['y1']-d) & (y < s['y1']-b) & (s['rn'] == 1) & (s['hag'] > 2)); k = k[shapely.contains_xy(core, s['x0']+x[k].astype('f8'), s['y1']-y[k].astype('f8'))]
    if len(k) < 12: return False
    P = np.stack([x[k], y[k], s['z'][k]], 1).astype('f8'); Q = P[cKDTree(P[:, :2]).query(P[:, :2], 9)[1]]; Q -= Q.mean(1, keepdims=True)
    return np.median(np.linalg.eigvalsh(np.einsum('nki,nkj->nij', Q, Q)/6)[:, 0]) > (.1 if box > .8 else .07)**2

def no_overlap(t):
    """Earlier rows win; later ones are cut around them."""
    kept, rows = [], []; tree = shapely.STRtree(t.geometry.values)
    done = {}
    for i, row in enumerate(t.itertuples(index=False)):
        g = row.geometry
        near = [p for j in tree.query(g, 'intersects') if j < i for p in done.get(j, [])]
        if near: g = shapely.make_valid(g.difference(shapely.union_all(near).buffer(.02, join_style='mitre')))
        parts = sorted((p for p in polys(g) if p.area >= (15 if near else 4)), key=lambda p: -p.area)
        done[i] = parts
        for n, p in enumerate(parts): rows.append(row._replace(geometry=p, id=row.id if not n or row.id is None else f'{row.id}#{n}'))
    return gpd.GeoDataFrame(pd.DataFrame(rows, columns=t.columns), geometry='geometry', crs=t.crs)

def tall(s, known, box):
    """Second pass for big high flat things on land that detect() passes over, e.g. a walkway above the rail yard. Ships and road decks are left alone."""
    r = read('osm_roads', box); r = r[r.is_bridge.fillna(False).astype(bool) & ~r['class'].isin(FOOT)]
    block = raster(list(r.geometry.buffer(8)), tr=s['tr'], dtype='uint8').astype(bool) | ndi.binary_dilation(s['water'], iterations=20)
    m = ndi.binary_opening((s['hgt'] > 6) & s['planar'] & ~s['veg'] & ~block & ~(raster([g.buffer(1) for g in known], tr=s['tr'], dtype='uint8') > 0), np.ones((3, 3)))
    lab, _ = ndi.label(m); found = []
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        c = lab[sl] == k
        if c.sum()*R*R >= 80 and s['mf'][sl][c].mean() < .25: found += [p for p in trace(np.pad(c, 2), s, sl[0].start-2, sl[1].start-2) if p.area >= 80]
    return found

CLASS = {'Housing': 'residential', 'Residence': 'dormitory', 'Academic': 'university', 'Parking': 'parking', 'Operations': 'industrial'}
def local(box):
    """What the towns themselves have on record, one row per outline: id, name, class, floors, height, built."""
    out = []; make = lambda g, **k: out.append(gpd.GeoDataFrame(dict(dict(name=None, floors=np.nan, height=np.nan, cls=None, built=np.nan), **k), geometry=shapely.make_valid(g.geometry.values), crs=26910)) if len(g) else None
    g = read('city_building_footprints_2015', box).explode(index_parts=False); make(g, id=['city:'+str(i) for i in g.outline_id], source='city2015')
    if (WORK/'vec/dnv_buildings.parquet').exists():
        g = read('dnv_buildings', box).explode(index_parts=False); sub = g['subtype'].fillna(''); cls = np.select([sub.isin(['detached', 'cabin', 'coach']), sub == 'duplex', sub == 'townhouse', sub.str.contains('apartment|multi family')], ['detached', 'semidetached_house', 'terrace', 'apartments'], None)
        make(g, id=['dnv:'+str(i) for i in g.uid], source='dnv', name=g['name'].values, floors=g.floors.values, built=g.built.astype(float).values, cls=cls)
    if (WORK/'vec/ubc_buildings.parquet').exists():
        g = read('ubc_buildings', box).explode(index_parts=False); g = g[g.status != 'PreConstruction']
        make(g, id=['ubc:'+str(i) for i in g.uid], source='ubc', name=g['name'].values, floors=g.floors.values, height=g.height.values, built=g.built.astype(float).values, cls=[('apartments' if 'Apt' in str(f) else 'terrace' if 'Town' in str(f) else CLASS.get(str(u).split()[0], None) if u else None) for f, u in zip(g.form, g.usage)])
    if (WORK/'vec/by_buildings.parquet').exists():         # its heights stay out: a house of the survey of 2018 may be gone in the scan
        g = read('by_buildings', box).explode(index_parts=False); make(g, id=['by:'+str(i) for i in g.uid], source='by', built=g.built.astype(float).values, cls=g.cls.values)
    return pd.concat(out, ignore_index=True) if out else gpd.GeoDataFrame(dict(id=[], name=[], floors=[], height=[], cls=[], built=[], source=[]), geometry=[], crs=26910)

SHIFTS = [(i, j) for i in range(-3, 4) for j in range(-3, 4)]          # steps of one cell, half a metre
def contrast(geoms, s):
    """How well outlines sit on what the scan has standing there, for every shift: share of high cells inside minus the share in a ring round it, of the cells it could see. -> (n, 49)"""
    if not len(geoms): return np.zeros((0, 49))
    n = len(geoms)+1; ids = np.arange(1, n); high = ((s['hgt'] > 2.2) & ~s['veg']).astype('f4').ravel(); A = raster(geoms, ids, tr=s['tr']).ravel(); B = raster(list(shapely.buffer(geoms, 1.7)), ids, tr=s['tr']).ravel(); C = raster(list(shapely.buffer(geoms, .45)), tr=s['tr'], dtype='uint8').ravel()
    B = np.where(C > 0, 0, B); out = np.zeros((n-1, 49)); m = 3*N+3; T = np.r_[0, np.cumsum(np.pad(high, m, mode='edge'), dtype='f8').astype('i4')]          # running sums: a row of cells under an outline is one difference, whatever its length
    def rows(L):
        a = np.flatnonzero(L); l = L[a]; new = np.flatnonzero(np.r_[True, (np.diff(a) != 1) | (np.diff(l) != 0)][:len(a)]); return a[new]+m, a[np.r_[new[1:], len(a)][:len(new)]-1]+m+1, l[new], np.maximum(np.bincount(l, minlength=n), 1)
    (a0, a1, la, ca), (b0, b1, lb, cb) = rows(A), rows(B); hid = 'over' in s and s['over'].any(); V = np.r_[0, np.cumsum(np.pad(~s['over'].ravel(), m, mode='edge'), dtype='i4')] if hid else None
    for k, (i, j) in enumerate(SHIFTS):
        d = i*N+j
        if hid: ca, cb = (np.maximum(np.bincount(l, V[q1+d]-V[q0+d], n), 1) for l, q0, q1 in ((la, a0, a1), (lb, b0, b1)))
        out[:, k] = (np.bincount(la, T[a1+d]-T[a0+d], n)/ca-np.bincount(lb, T[b1+d]-T[b0+d], n)/cb)[1:]
    return out

def hidden(geoms, s):
    """Share of each shape that lies under a deck."""
    if not len(geoms) or not s['over'].any(): return np.zeros(len(geoms))
    lab = raster(list(geoms), np.arange(1, len(geoms)+1), tr=s['tr']).ravel(); return (np.bincount(lab, s['over'].ravel(), len(geoms)+1)/np.maximum(np.bincount(lab, minlength=len(geoms)+1), 1))[1:]

def standing(geoms, s):
    """Square metres where the scan has something standing in each shape, less those where it has not."""
    lab = raster(list(geoms), np.arange(1, len(geoms)+1), tr=s['tr']).ravel(); return np.bincount(lab, np.where((s['hgt'] > 2.2) & ~s['veg'], 1., np.where(s['over'], 0., -1.)).ravel(), len(geoms)+1)[1:]*R*R

def refine(t, L, s):
    """Swaps in the town's own outline where that fits the scan better, moves outlines onto the scan, cleans them. Rows keep their order and identity."""
    G = t.geometry.values.copy(); src = t.source.values.astype(object); area = shapely.area(G); whole = ~t.id.astype(str).str.contains('#').values
    if len(L):
        lg = L.geometry.values; i, j = shapely.STRtree(lg).query(G, 'intersects'); I = shapely.area(shapely.intersection(G[i], lg[j])); u = I/(area[i]+shapely.area(lg[j])-I); k = (u > .45) & whole[i] & (src[i] == 'osm') & (u < .9999) & (hidden(G, s)[i] < .02); m = pd.DataFrame(dict(i=i[k], j=j[k], u=u[k])).sort_values('u').drop_duplicates('i', keep='last')
        eats = np.bincount(j, (I > .3*area[i]) & (area[i] > 25), len(lg)); m = m[(eats[m.j.values] <= 1) | (m.u.values > .85)]      # a town outline round several mapped buildings is not theirs
        a, b = contrast(G[m.i.values], s)[:, 24], contrast(lg[m.j.values], s)[:, 24]; g, l = G[m.i.values], lg[m.j.values]
        lost = standing(shapely.difference(g, l), s)-standing(shapely.difference(l, g), s); k = (b > a-.02) & (lost < np.maximum(20, .02*shapely.area(g))); i, j = m.i.values[k], m.j.values[k]; G[i] = lg[j]; src[i] = L.source.values[j]
        print('outlines from the town instead of OSM:', len(i), f'({a[k].mean() if k.any() else 0:.2f} -> {b[k].mean() if k.any() else 0:.2f} contrast with the scan)')
        for c in ('name', 'floors', 'height', 'cls', 'built'): v, w = t[c].values.astype(object), L[c].values.astype(object); q = m.i.values; new = w[m.j.values]; k = pd.isna(v[q]) & ~pd.isna(new); v[q[k]] = new[k]; t[c] = pd.to_numeric(v) if c in ('floors', 'height', 'built') else v
    far = pd.read_parquet(WORK/'vec/osm_moved.parquet').set_index('id') if (WORK/'vec/osm_moved.parquet').exists() else None          # outlines of the towns came moved onto the scan: long moves can be wrong
    if far is not None and len(G):
        m = far.reindex([str(i).split('#')[0] for i in t.id]); q = np.flatnonzero((np.hypot(m.dx, m.dy).values > 3) & (src == 'osm'))
        if len(q): back = np.array([shapely.affinity.translate(G[k], -m.dx.values[k], -m.dy.values[k]) for k in q], object); k = contrast(back, s).max(1) > contrast(G[q], s).max(1)+.08; G[q[k]] = back[k]; print('long moves undone:', int(k.sum()), 'of', len(q))
    c = contrast(G, s); fee = np.array([.035*np.hypot(i, j)*(1 if (i, j) != (0, 0) else 0)+(.05 if (i, j) != (0, 0) else 0) for i, j in SHIFTS]); k = (c-fee).argmax(1); k = np.where((shapely.area(G) < 1500) & (src != 'scan'), k, 24); d = np.array(SHIFTS)[k]*R
    G = shapely.transform(G, lambda x: x) if not len(G) else np.array([shapely.affinity.translate(g, x, -y) if x or y else g for g, (y, x) in zip(G, d)], object); print('outlines moved onto the scan:', int((d != 0).any(1).sum()), 'of', len(G), f'contrast {c[:, 24].mean():.3f} -> {c[np.arange(len(k)), k].mean():.3f}' if len(k) else '')
    G = np.array([tidy(g) if g.area > 8 else g for g in G], object); order = np.lexsort((-shapely.area(G), np.isin(src, ['osm', 'scan']))); H = share_walls(list(G[order])); out = G.copy(); out[order] = H
    A, B = shapely.area(G), shapely.area(out); k = (B < .5*A) & (2*B/np.maximum(shapely.length(out), 1) < 1.6); out[k] = Polygon()                     # the thin rest of an outline that another one covers
    t = t.assign(source=src); t['geometry'] = gpd.GeoSeries(list(out), index=t.index, crs=t.crs); return t[~t.geometry.is_empty & (t.area > 6)].reset_index(drop=True)

HALF = dict(motorway=5.5, trunk=7., primary=7., secondary=6., tertiary=5.5, residential=4.2, unclassified=4.2, living_street=3.5)          # half a carriageway
def cleared(t, box, s):
    """No building stands on a street: what the scan alone found there is a ramp or a deck and goes; a mapped building gives the street up, and if it really spans it, that part floats (`base`: metres from the ground to its underside)."""
    r = read('osm_roads', box); near = r[(r.is_bridge.fillna(False).astype(bool) | (r.level.fillna(0) > 0)) & r['class'].isin(HALF)].geometry.values; r = r[r['class'].isin(HALF) & ~r.is_bridge.fillna(False).astype(bool) & ~r.is_tunnel.fillna(False).astype(bool) & ~(r.is_link & (r['class'] == 'residential')) & (r.level.fillna(0) == 0)]
    G = t.geometry.values.copy(); i, j = shapely.STRtree(r.geometry.values).query(shapely.buffer(G, -1.5, join_style='mitre'), 'intersects'); L = shapely.length(shapely.intersection(shapely.buffer(G[i], -1.5, join_style='mitre'), r.geometry.values[j])); k = L > 5; i, j = i[k], j[k]; drop, more = [], []; decks = shapely.STRtree(near)
    for b in np.unique(i):
        g, row = G[b], t.iloc[b]; road = r.iloc[j[i == b]]; C = shapely.union_all([x.buffer(HALF[c]+.8, cap_style='flat') for x, c in zip(road.geometry, road['class'])]).intersection(g); y0, y1 = [int((s['y1']-v)/R) for v in (g.bounds[3], g.bounds[1])]; x0, x1 = [int((v-s['x0'])/R) for v in (g.bounds[0], g.bounds[2])]
        y0, x0 = max(y0, 0), max(x0, 0); n = max(y1-y0, x1-x0)+2; w = np.s_[y0:y0+n, x0:x0+n]; m = raster([C.buffer(-1)], n=n, tr=from_origin(s['x0']+x0*R, s['y1']-y0*R, R, R), dtype='uint8')[:s['hgt'][w].shape[0], :s['hgt'][w].shape[1]] > 0; h = s['hgt'][w][m]; over = (h > 4.4).mean() if len(h) else 0
        if row.source == 'scan':
            wide = 2*g.area/g.length
            if wide > 5 or over < .5 or len(decks.query(g, 'dwithin', distance=60)) or road['class'].isin(['motorway', 'trunk']).any(): drop.append(b)
            continue
        if row.base > 2: continue
        left = sorted((q for q in polys(g.difference(C).buffer(-.4, join_style='mitre').buffer(.4, join_style='mitre')) if q.area > 20), key=lambda q: -q.area)
        for q in left[1:]: more.append(row.to_dict() | dict(geometry=q))
        if over > .5: more += [row.to_dict() | dict(geometry=q, base=4.7, lid=True) for q in polys(C) if q.area > 25]
        if left: G[b] = left[0]
        else: drop.append(b)
    scan = t.source.values == 'scan'; a, c = shapely.STRtree(near).query(G, 'intersects'); drop = {*drop, *a[(shapely.length(shapely.intersection(G[a], near[c])) > 5) & scan[a]]}           # a piece of a road bridge
    r = read('osm_rail', box); up = shapely.STRtree(r[r.is_bridge.fillna(False).astype(bool) | (pd.to_numeric(r.level, errors='coerce').fillna(0) > 0)].geometry.values)
    for b in np.unique(up.query(G, 'dwithin', distance=3)[0]):                          # the SkyTrain's guideway is drawn with the bridges: only what stands beside it stays
        if scan[b]:
            rest = polys(G[b].difference(shapely.union_all(shapely.buffer(up.geometries[up.query(G[b], 'dwithin', distance=6)], 6))).buffer(-1.75, join_style='mitre').buffer(1.75, join_style='mitre')); G[b] = max(rest, key=lambda q: q.area, default=G[b])
            if not rest or G[b].area < 40: drop.add(b)
    line = shapely.union_all(shapely.buffer(r.geometry[r['class'].eq('subway') & ~(r.is_tunnel.fillna(False) | r.is_bridge.fillna(False)).astype(bool)].values, 4)); drop |= set(np.flatnonzero((t.source.values != 'osm') & (shapely.area(shapely.intersection(G, line)) > .85*np.maximum(shapely.area(G), 1))).tolist())          # a town's outline of the covered line itself, where it runs on the ground
    drop = sorted(drop)
    if len(i): print('on a street:', len(np.unique(i)), 'dropped', len(drop), 'spanning', sum('lid' in x for x in more), 'further parts', sum('lid' not in x for x in more))
    t = t.assign(lid=False); t['geometry'] = gpd.GeoSeries(list(G), index=t.index, crs=t.crs); t = t.drop(index=t.index[drop])
    return gpd.GeoDataFrame(pd.concat([t, gpd.GeoDataFrame(more, geometry='geometry', crs=t.crs)], ignore_index=True) if more else t, geometry='geometry', crs=t.crs).reset_index(drop=True)

def number(t, used):
    """Building numbers, stable: from where the building is, before anything is cleaned."""
    out = []
    for p in t.geometry.representative_point():
        k = int(p.x-480000)%100000*50000+int(p.y-5440000)
        while k in used: k += 1
        used.add(k); out.append(k)
    return np.array(out, 'int64')

def footprints(s):
    """All footprints around the tile, then the ones whose centroid is in it. -> (tile's footprints, every footprint)"""
    e0, n0 = parse(s['src']); box = shapely.box(e0-M, n0-M, e0+SRC+M, n0+SRC+M)
    o = read('osm_buildings', box); o = o[~o.is_underground.fillna(False).astype(bool)].explode(index_parts=False)
    o = gpd.GeoDataFrame(dict(id=o.id, name=o['name'], source='osm', height=o.height, floors=o.num_floors, cls=o['class'].fillna(o.subtype), base=o.min_height.fillna(o.min_floor*3.2)), geometry=shapely.make_valid(o.geometry.values), crs=o.crs)
    L = local(box); cg = L.geometry.values; tree = shapely.STRtree(o.geometry.values); a, b = tree.query(cg, 'intersects')
    over = np.bincount(a, shapely.area(shapely.intersection(cg[a], o.geometry.values[b])), len(cg))
    new = (L.built.fillna(0) > 2022).values if len(L) else np.zeros(0, bool); keep = (over <= .2*shapely.area(cg)) & ((evidence(list(cg), s) > .3) | new)
    c = L[keep].assign(base=np.nan)
    by_area = lambda t: t.iloc[np.lexsort((t.geometry.centroid.x.values, t.area.values))]
    t = pd.concat([by_area(o), by_area(c)], ignore_index=True)
    found = detect(s, list(t.geometry), box)
    extra = lambda g, deck: gpd.GeoDataFrame(dict(id=None, name=None, source='scan', height=np.nan, floors=np.nan, cls=None, base=np.nan, built=np.nan, deck=deck), index=range(len(g)), geometry=g, crs=o.crs)
    t = pd.concat([t.assign(deck=False), extra(found, False)], ignore_index=True)
    t = pd.concat([t, extra(tall(s, list(t.geometry), box), True)], ignore_index=True)
    # a mapped roof with nothing but trees in the scan is not a building
    solid = raster(list(t.geometry), np.arange(1, len(t)+1), tr=s['tr']).ravel()
    share = lambda m: np.bincount(solid, m.ravel(), len(t)+1)[1:]/np.maximum(np.bincount(solid, minlength=len(t)+1)[1:], 1)
    t = t[~((t.cls == 'roof') & (share((s['hgt'] > 2.5) & s['planar'] & ~s['veg']) < .1) & (share(s['veg']) > .25))].reset_index(drop=True)
    t = no_overlap(t)
    used = set(); t['bid'] = number(t, used); c = t.geometry.centroid; t['mine'] = (c.x >= e0) & (c.x < e0+SRC) & (c.y >= n0) & (c.y < n0+SRC)
    s['town'] = L; t = cleared(refine(t, L, s), box, s); k = t.bid.duplicated().values; t.loc[k, 'bid'] = number(t[k], used); t['lid'] = t.lid.fillna(False).astype(bool)
    known = shapely.STRtree(t.geometry.values[(t.source != 'scan').values]); t = t[np.array([r != 'scan' or not doubtful(g, s, known) for r, g in zip(t.source, t.geometry)], bool)]
    t = change(t, s, box, used)
    return t[t.mine.astype(bool)].drop(columns='mine').reset_index(drop=True), t.drop(columns='mine')
