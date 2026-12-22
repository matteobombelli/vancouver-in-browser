"""The scan as rasters, and the complete footprint set of a source tile: OSM, then City 2015, then found in the scan."""
import numpy as np, laspy, geopandas as gpd, pandas as pd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from shapely.geometry import Polygon, shape
from shapely.geometry.polygon import orient
from pipeline.common.grid import RAW, WORK, SRC, parse
from pipeline.water.mask import masks
R, M = 0.5, 60
FOOT = ['footway', 'path', 'steps', 'pedestrian', 'cycleway', 'corridor']
N = int((SRC+2*M)/R)

def raster(geoms, values=None, n=N, tr=None, dtype='int32'):
    pairs = [(g, v) for g, v in zip(geoms, values if values is not None else np.ones(len(geoms))) if not g.is_empty]
    return rf.rasterize(pairs, out_shape=(n, n), transform=tr, dtype=dtype) if pairs else np.zeros((n, n), dtype)

def load(src):
    """Points of the tile plus a 60 m margin where the neighbouring LiDAR exists, and per-cell rasters (row 0 = north)."""
    e0, n0 = parse(src); s = dict(src=src, x0=e0-M, y1=n0+SRC+M, tr=from_origin(e0-M, n0+SRC+M, R, R)); parts = []
    for de in (-SRC, 0, SRC):
        for dn in (-SRC, 0, SRC):
            p = RAW/'slice_las'/f'{e0+de}_{n0+dn}.las'
            if not p.exists(): continue
            f = laspy.read(p); x, y = np.asarray(f.x), np.asarray(f.y)
            k = (x >= e0-M) & (x < e0+SRC+M) & (y > n0-M) & (y <= n0+SRC+M) & ~np.isin(f.classification, (7, 8))
            parts.append((x[k], y[k], np.asarray(f.z)[k], np.asarray(f.classification)[k], np.asarray(f.return_number)[k], np.asarray(f.number_of_returns)[k]))
    x, y, z, c, rn, nr = (np.concatenate(a) for a in zip(*parts))
    cell = np.clip(((s['y1']-y)/R).astype(int), 0, N-1)*N+np.clip(((x-s['x0'])/R).astype(int), 0, N-1)
    g = np.full(N*N, np.inf, 'f4'); np.minimum.at(g, cell[c == 2], z[c == 2]); g = g.reshape(N, N)
    ix = ndi.distance_transform_edt(~np.isfinite(g), return_distances=False, return_indices=True); g = g[tuple(ix)]
    hag = z-g.ravel()[cell]; high = (c < 2) & (hag > 2) & (hag < 250)
    top = np.full(N*N, -np.inf, 'f4'); np.maximum.at(top, cell[high], z[high]); top = top.reshape(N, N)
    cnt = np.bincount(cell[high], minlength=N*N).reshape(N, N).astype('f4'); multi = np.bincount(cell[high & (nr > 1)], minlength=N*N).reshape(N, N).astype('f4')
    hgt = np.where(np.isfinite(top), top-g, 0).astype('f4')
    hgt = np.where(hgt > 0, hgt, ndi.grey_closing(hgt, 3))                       # fill pinholes between pulses
    mf = ndi.uniform_filter(multi, 5)/np.maximum(ndi.uniform_filter(cnt, 5), 1e-6)  # share of multi-return points around a cell
    surf = np.where(hgt > 0, hgt+g, g).astype('f8'); u = np.arange(5)-2; one = np.ones(5)/5; surf -= 50
    mean = ndi.uniform_filter(surf, 5); var = ndi.uniform_filter(surf*surf, 5)-mean**2
    sx = ndi.correlate1d(ndi.correlate1d(surf, u/5, axis=1), one, axis=0); sy = ndi.correlate1d(ndi.correlate1d(surf, u/5, axis=0), one, axis=1)
    flat = (ndi.minimum_filter(hgt, 5) > 2) & (var-(sx**2+sy**2)/2 < .2**2)      # 2.5 m neighbourhood is a plane
    planar = ndi.binary_dilation(flat, np.ones((3, 3)), 2) & (hgt > 2)
    veg = (hgt > 2) & ~planar & (mf > .35)
    s.update(x=x, y=y, z=z, c=c, rn=rn, nr=nr, cell=cell, hag=hag, g=g, hgt=hgt, mf=mf, planar=planar, veg=veg, top=top)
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

def polys(g):
    """Every polygon inside any geometry."""
    return [q for p in getattr(g, 'geoms', [g]) for q in (polys(p) if hasattr(p, 'geoms') else [p]) if q.geom_type == 'Polygon' and not q.is_empty]

def read(name, box):
    g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); return g[g.intersects(box)]

def blockers(box):
    """Things that stand high and flat but are not buildings: bridges, viaducts, rail."""
    r = read('osm_roads', box); r = r[r.is_bridge.fillna(False).astype(bool)]
    rail = read('osm_rail', box); rail = rail[~rail.is_tunnel.fillna(False).astype(bool)]
    inf = read('osm_infrastructure', box); inf = inf[(inf.subtype == 'bridge') & inf.geom_type.str.contains('Polygon')]
    return [*r.geometry.buffer(8), *rail.geometry.buffer(3), *inf.geometry.buffer(3)]

def evidence(geoms, s):
    """Share of each polygon's cells where the scan has something solid over 2.5 m."""
    lab = raster(geoms, np.arange(1, len(geoms)+1), tr=s['tr']).ravel(); solid = ((s['hgt'] > 2.5) & ~s['veg']).ravel()
    return (np.bincount(lab, solid, len(geoms)+1)/np.maximum(np.bincount(lab, minlength=len(geoms)+1), 1))[1:]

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

def footprints(s):
    """All footprints around the tile, then the ones whose centroid is in it. -> (tile's footprints, every footprint)"""
    e0, n0 = parse(s['src']); box = shapely.box(e0-M, n0-M, e0+SRC+M, n0+SRC+M)
    o = read('osm_buildings', box); o = o[~o.is_underground.fillna(False).astype(bool)].explode(index_parts=False)
    o = gpd.GeoDataFrame(dict(id=o.id, name=o['name'], source='osm', height=o.height, floors=o.num_floors, cls=o['class'].fillna(o.subtype), base=o.min_height.fillna(o.min_floor*3.2)), geometry=shapely.make_valid(o.geometry.values), crs=o.crs)
    c = read('city_building_footprints_2015', box).explode(index_parts=False)
    cg = shapely.make_valid(c.geometry.values); tree = shapely.STRtree(o.geometry.values); a, b = tree.query(cg, 'intersects')
    over = np.bincount(a, shapely.area(shapely.intersection(cg[a], o.geometry.values[b])), len(cg))
    keep = (over <= .2*shapely.area(cg)) & (evidence(list(cg), s) > .3)
    c = gpd.GeoDataFrame(dict(id=['city:'+str(i) for i in c.outline_id[keep]], name=None, source='city2015', height=np.nan, floors=np.nan, cls=None, base=np.nan), geometry=cg[keep], crs=o.crs)
    by_area = lambda t: t.iloc[np.lexsort((t.geometry.centroid.x.values, t.area.values))]
    t = pd.concat([by_area(o), by_area(c)], ignore_index=True)
    found = detect(s, list(t.geometry), box)
    extra = lambda g, deck: gpd.GeoDataFrame(dict(id=None, name=None, source='scan', height=np.nan, floors=np.nan, cls=None, base=np.nan, deck=deck), index=range(len(g)), geometry=g, crs=o.crs)
    t = pd.concat([t.assign(deck=False), extra(found, False)], ignore_index=True)
    t = pd.concat([t, extra(tall(s, list(t.geometry), box), True)], ignore_index=True)
    # a mapped roof with nothing but trees in the scan is not a building
    solid = raster(list(t.geometry), np.arange(1, len(t)+1), tr=s['tr']).ravel()
    share = lambda m: np.bincount(solid, m.ravel(), len(t)+1)[1:]/np.maximum(np.bincount(solid, minlength=len(t)+1)[1:], 1)
    t = t[~((t.cls == 'roof') & (share((s['hgt'] > 2.5) & s['planar'] & ~s['veg']) < .1) & (share(s['veg']) > .25))].reset_index(drop=True)
    t = no_overlap(t)
    used, bid = set(), []
    for p in t.geometry.representative_point():                                     # stable: from where the building is
        k = int(p.x-480000)*50000+int(p.y-5440000)
        while k in used: k += 1
        used.add(k); bid.append(k)
    t['bid'] = np.array(bid, 'int64')
    c = t.geometry.centroid
    return t[(c.x >= e0) & (c.x < e0+SRC) & (c.y >= n0) & (c.y < n0+SRC)].reset_index(drop=True), t
