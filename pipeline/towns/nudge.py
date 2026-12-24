"""Moves the OSM and Microsoft building outlines of the new towns onto the scan, each with its neighbours of the same source: python -m pipeline.towns.nudge [--try] [--towns by,wv]
--towns: only the outlines of these towns are measured; every other row that is in use already keeps the shape it has there, so nothing built moves when the region grows.
In the City of North Vancouver they were drawn 2 to 4 m off, in the District 0.9 m (one SHIFT for all cannot mend that). Works on the tables in data/work/vec/new if there are any (run it between extract and swap), else on those in use;
building parts, doors and names go along. City of Vancouver rows are not touched. data/work/vec/osm_moved.parquet says which outline was moved how far (id, dx, dy). A second run finds nothing left to move."""
import os, sys, geopandas as gpd, numpy as np, pandas as pd, rasterio.features as rf, shapely
from concurrent.futures import ProcessPoolExecutor
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from pipeline.common.grid import LEAF, SRC, WORK, leaves, parse
from pipeline.common.region import region, town
from pipeline.common.scan import DIR
from pipeline.overture.extract import NEW, VEC
from pipeline.towns.offset import R, REACH, heights, peak
PAD, K, NEAR = 30, int(REACH/R), 60.                                 # metres read around a leaf; steps of the slide; how far neighbours count
def leaf(job):
    """Score of every slide for every outline of a leaf: height just inside its edge minus height just outside, metres."""
    l, i, g = job; e, n = parse(l); e -= PAD; n -= PAD; S = LEAF+2*PAD; H = heights(e, n, S); out = np.full((len(g), 2*K+1, 2*K+1), np.nan, 'f4')
    for q, p in enumerate(g):
        x0, y0, x1, y1 = shapely.bounds(p); c0, r0 = int((x0-e)/R)-K-4, int((n+S-y1)/R)-K-4; w, h = int((x1-x0)/R)+2*K+9, int((y1-y0)/R)+2*K+9
        if c0 < 0 or r0 < 0 or c0+w > H.shape[1] or r0+h > H.shape[0]: continue          # bigger than the margin
        T = from_origin(e+c0*R, n+S-r0*R, R, R); burn = lambda a: rf.rasterize([a], out_shape=(h, w), transform=T).astype('f4') if not a.is_empty else np.zeros((h, w), 'f4')
        A = burn(p); inn, rim = A-burn(p.buffer(-.75)), burn(p.buffer(.75))-A
        if not inn.sum() or not rim.sum(): continue
        c = np.fft.irfft2(np.fft.rfft2(H[r0:r0+h, c0:c0+w])*np.conj(np.fft.rfft2(inn/inn.sum()-rim/rim.sum())), s=(h, w)); out[q] = np.roll(c, (K, K), (0, 1))[:2*K+1, :2*K+1]
    return i, out
def moves(g, only=None, still=None):
    """g: outlines with src; only: leaves -> index of those in the towns, metres to add, and how sure (m of height won)."""
    c = shapely.get_coordinates(shapely.centroid(g.geometry.values)); own = (g.area > 25).to_numpy() & (g.length < 900).to_numpy(); own &= True if still is None else ~still; jobs = []
    a, b = ((v//LEAF*LEAF).astype(int) for v in c.T); key = pd.Series(list(zip(a, b))); of = key.groupby(key).indices
    for s in region():
        if town(s) != 'city': jobs += [(l, i, g.geometry.values[i]) for l in leaves(s) if (only is None or l in only) and (DIR/f'{l}.npy').exists() and len(i := of.get(parse(l), np.zeros(0, int))) and len(i := i[own[i]])]
    with ProcessPoolExecutor(5) as pool: r = list(pool.map(leaf, jobs, chunksize=2))
    i = np.concatenate([a for a, _ in r]); s = np.concatenate([b for _, b in r]); k = np.isfinite(s[:, 0, 0]); i, s = i[k], s[k]
    s = np.stack([gaussian_filter(v, 1) for v in s]); w = np.sqrt(g.length.to_numpy()[i].clip(20, 400)/50).astype('f4'); src = g.src.to_numpy()[i]; best = np.zeros((len(i), 2)); gain = np.zeros(len(i))
    for v in np.unique(src):
        j = np.flatnonzero(src == v); d, q = cKDTree(c[i[j]]).query(c[i[j]], min(12, len(j)), distance_upper_bound=NEAR)
        for m, (dd, qq) in enumerate(zip(np.atleast_2d(d), np.atleast_2d(q))):
            o = np.isfinite(dd); z = j[qq[o]]; h = w[z]*np.exp(-dd[o]/25); f = np.tensordot(h/h.sum(), s[z], 1); best[j[m]] = peak(f); own_ = s[j[m]]
            y, x = (int(round(K-best[j[m]][1]/R)), int(round(K+best[j[m]][0]/R))); gain[j[m]] = own_[np.clip(y, 0, 2*K), np.clip(x, 0, 2*K)]-own_[K, K]
    return i, best, gain
def shift(geo, k, v):
    out = geo.copy(); out[k] = shapely.transform(geo[k], lambda xy: xy+np.repeat(v, shapely.get_num_coordinates(geo[k]), 0)); return out
def far(g, i, d):
    """Leaves where many outlines went as far as they could: they are looked at again from where they are now."""
    c = shapely.get_coordinates(shapely.centroid(g.geometry.values[i])); l = pd.Series([f'{int(x//LEAF*LEAF)}_{int(y//LEAF*LEAF)}' for x, y in c]); n = pd.Series(np.hypot(*d.T) > REACH-.6).groupby(l).agg(['mean', 'sum']); return set(n.index[(n['mean'] > .04) & (n['sum'] > 3)])
def doors(outlines, by, p):
    """Doors and names drawn on an outline that moved go with it."""
    n = gpd.read_parquet(p); a, b = shapely.STRtree(outlines).query_nearest(shapely.point_on_surface(n.geometry.values), max_distance=2., all_matches=False); n = n.set_geometry(gpd.GeoSeries(shift(n.geometry.values, a, by[b]), n.index, crs=n.crs))
    o = p.with_suffix('.tmp'); n.to_parquet(o, index=False); s = p.stat().st_mtime; os.utime(o, (s, s)); os.replace(o, p); print('osm_names', len(a), 'moved')
def place(geo):
    """The town of each shape, '' outside the region."""
    c = shapely.get_coordinates(shapely.centroid(geo)); return np.array([town(f'{int((x-478500)//SRC*SRC+478500)}_{int((y-5445000)//SRC*SRC+5445000)}') or '' for x, y in c])
def used(g, p):
    """g with the shapes of the table in use for the rows that are there."""
    o = gpd.read_parquet(p, columns=['id', 'geometry']); at = g.id.map(pd.Series(range(len(o)), o.id)[lambda s: ~s.index.duplicated()]); k = at.notna().to_numpy(); geo = g.geometry.values.copy(); geo[k] = o.geometry.values[at[k].astype(int)]; return g.set_geometry(gpd.GeoSeries(geo, g.index, crs=g.crs))
def keep(p):
    s = p.stat().st_mtime; g = used(gpd.read_parquet(p), VEC/p.name); o = p.with_suffix('.tmp'); g.to_parquet(o, index=False, **({} if 'names' in p.name else dict(write_covering_bbox=True))); os.utime(o, (s, s)); os.replace(o, p)
def main():
    f = NEW/'osm_buildings.parquet' if (NEW/'osm_buildings.parquet').exists() else VEC/'osm_buildings.parquet'; g = gpd.read_parquet(f); D = np.zeros((len(g), 2)); start = g.geometry.values; only = None; seen = np.zeros(len(g), bool); towns = sys.argv[sys.argv.index('--towns')+1].split(',') if '--towns' in sys.argv else []; still = None
    if towns:
        for name in ('osm_buildings', 'osm_building_parts', 'osm_names'): keep(f.with_name(name+'.parquet'))
        g = gpd.read_parquet(f); start = g.geometry.values; still = ~np.isin(place(start), towns)
    for turn in range(3):
        i, d, gain = moves(g, only, still); t = np.hypot(*d.T); go = (t > .35) & (gain > .02); D[i[go]] += d[go]; seen[i] = True; only = far(g, i, d*go[:, None]); print('turn', turn, len(i), 'measured,', go.sum(), 'moved, median', np.median(t[go]).round(2), 'm;', len(only), 'leaves to look at again', flush=True)
        g = g.set_geometry(gpd.GeoSeries(shift(start, np.flatnonzero(D.any(1)), D[D.any(1)]), g.index, crs=g.crs))
        if not only: break
    c = shapely.get_coordinates(shapely.centroid(start)); where = place(start); towns = towns or ['nv', 'ri', 'ubc', 'by', 'nw', 'wv']; src = g.src.to_numpy()
    for v in np.unique(src):                                         # sheds and very big buildings, not measured: with their neighbours
        a, b = np.flatnonzero(seen & (src == v)), np.flatnonzero(~seen & (src == v) & np.isin(where, towns))
        if len(a) and len(b): w, q = cKDTree(c[a]).query(c[b], 5, distance_upper_bound=NEAR); e = np.vstack([D[a], [np.nan]*2])[q]; e = np.nan_to_num(np.nanmedian(np.where(np.isfinite(w)[..., None], e, np.nan), 1)); D[b] = np.where(np.hypot(*e.T)[:, None] > .35, e, 0)
    t = np.hypot(*D.T); k = t > 0; where = where[k]
    for w in np.unique(where): print(w, (where == w).sum(), 'outlines moved; metres (median, 90 %, most)', np.percentile(t[k][where == w], [50, 90, 100]).round(2))
    m = pd.DataFrame(dict(id=g.id.to_numpy()[k], dx=D[k, 0].round(2), dy=D[k, 1].round(2))); m.to_parquet(WORK/'D1/nudge_try.parquet')
    if '--try' in sys.argv: return
    at = pd.Series(range(len(m)), m.id); at = at[~at.index.duplicated()]
    for name, key in (('osm_buildings', 'id'), ('osm_building_parts', 'building_id')):
        p = f.with_name(name+'.parquet'); b = gpd.read_parquet(p); j = b[key].map(at); r = np.flatnonzero(j.notna()); geo = shift(b.geometry.values, r, m[['dx', 'dy']].to_numpy()[j.iloc[r].astype(int)])
        b = b.set_geometry(gpd.GeoSeries(geo, b.index, crs=b.crs)); o = p.with_suffix('.tmp'); b.to_parquet(o, write_covering_bbox=True); s = p.stat().st_mtime; os.utime(o, (s, s)); os.replace(o, p); print(name, len(r), 'moved')
    n = f.with_name('osm_names.parquet'); n.exists() and doors(start[k], D[k], n); old = VEC/'osm_moved.parquet'; m = pd.concat([pd.read_parquet(old), m]).groupby('id', as_index=False).sum() if old.exists() and (f.parent == VEC or still is not None) else m; m.to_parquet(old, index=False)
if __name__ == '__main__': main()
