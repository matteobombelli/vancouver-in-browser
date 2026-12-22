"""Moves the OSM and Microsoft building outlines of the new towns onto the scan, each with its neighbours of the same source: python -m pipeline.towns.nudge [--try]
In the City of North Vancouver they were drawn 2 to 4 m off, in the District 0.9 m (one SHIFT for all cannot mend that). Works on data/work/vec/new/osm_buildings.parquet if there is one, else on the file in use;
building parts go along. City of Vancouver rows are not touched. data/work/vec/osm_moved.parquet says which outline was moved how far (id, dx, dy). A second run finds nothing left to move."""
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
def moves(g):
    """g: outlines with src -> index of those in the towns, metres to add, and how sure (m of height won)."""
    c = shapely.get_coordinates(shapely.centroid(g.geometry.values)); own = (g.area > 25).to_numpy() & (g.length < 900).to_numpy(); jobs = []
    a, b = ((v//LEAF*LEAF).astype(int) for v in c.T); key = pd.Series(list(zip(a, b))); of = key.groupby(key).indices
    for s in region():
        if town(s) != 'city': jobs += [(l, i, g.geometry.values[i]) for l in leaves(s) if (DIR/f'{l}.npy').exists() and len(i := of.get(parse(l), np.zeros(0, int))) and len(i := i[own[i]])]
    with ProcessPoolExecutor(2) as pool: r = list(pool.map(leaf, jobs, chunksize=2))
    i = np.concatenate([a for a, _ in r]); s = np.concatenate([b for _, b in r]); k = np.isfinite(s[:, 0, 0]); i, s = i[k], s[k]
    s = np.stack([gaussian_filter(v, 1) for v in s]); w = np.sqrt(g.length.to_numpy()[i].clip(20, 400)/50).astype('f4'); src = g.src.to_numpy()[i]; best = np.zeros((len(i), 2)); gain = np.zeros(len(i))
    for v in np.unique(src):
        j = np.flatnonzero(src == v); d, q = cKDTree(c[i[j]]).query(c[i[j]], min(12, len(j)), distance_upper_bound=NEAR)
        for m, (dd, qq) in enumerate(zip(np.atleast_2d(d), np.atleast_2d(q))):
            o = np.isfinite(dd); z = j[qq[o]]; h = w[z]*np.exp(-dd[o]/25); f = np.tensordot(h/h.sum(), s[z], 1); best[j[m]] = peak(f); own_ = s[j[m]]
            y, x = (int(round(K-best[j[m]][1]/R)), int(round(K+best[j[m]][0]/R))); gain[j[m]] = own_[np.clip(y, 0, 2*K), np.clip(x, 0, 2*K)]-own_[K, K]
    return i, best, gain
def main():
    f = NEW/'osm_buildings.parquet' if (NEW/'osm_buildings.parquet').exists() else VEC/'osm_buildings.parquet'; g = gpd.read_parquet(f); i, d, gain = moves(g); t = np.hypot(*d.T); c = shapely.get_coordinates(shapely.centroid(g.geometry.values[i]))
    where = np.array([town(f'{int((x-478500)//SRC*SRC+478500)}_{int((y-5445000)//SRC*SRC+5445000)}') for x, y in c]); go = (t > .35) & (gain > .02)
    for w in ('nv', 'ri', 'ubc'):
        k = where == w; print(w, k.sum(), 'measured,', (go & k).sum(), 'to move; metres (median, 90 %)', np.percentile(t[k], [50, 90]).round(2), 'median move', np.median(d[k], 0).round(2), 'better by', gain[go & k].mean().round(2), 'm of height; at the limit', (t[k] > REACH-.5).sum())
    if '--try' in sys.argv: return pd.DataFrame(dict(id=g.id.to_numpy()[i], dx=d[:, 0], dy=d[:, 1], gain=gain, go=go)).to_parquet(WORK/'D1/nudge_try.parquet')
    m = pd.DataFrame(dict(id=g.id.to_numpy()[i][go], dx=d[go, 0].round(2), dy=d[go, 1].round(2))); at = pd.Series(range(len(m)), m.id); at = at[~at.index.duplicated()]
    for name, key in (('osm_buildings', 'id'), ('osm_building_parts', 'building_id')):
        p = f.with_name(name+'.parquet'); b = gpd.read_parquet(p); j = b[key].map(at); k = j.notna().to_numpy(); v = m[['dx', 'dy']].to_numpy()[j[k].astype(int)]; a = b.geometry.values[k]; geo = b.geometry.values.copy()
        geo[k] = shapely.transform(a, lambda xy: xy+np.repeat(v, shapely.get_num_coordinates(a), 0)); b = b.set_geometry(gpd.GeoSeries(geo, b.index, crs=b.crs)); o = p.with_suffix('.tmp'); b.to_parquet(o, write_covering_bbox=True); s = p.stat().st_mtime; os.utime(o, (s, s)); os.replace(o, p); print(name, k.sum(), 'moved')
    m.to_parquet(VEC/'osm_moved.parquet', index=False)
if __name__ == '__main__': main()
