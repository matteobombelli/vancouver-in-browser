"""Score the built tile against the scan. usage: python -m pipeline.buildings.check SRC   (after build)
Same test is run on the first spike's model (data/work/slice) when it is there, as "before"."""
import sys, pickle, numpy as np, geopandas as gpd, shapely
from scipy import ndimage as ndi
from rasterio.transform import from_origin
from pipeline.common.grid import WORK, SRC, parse
from pipeline.buildings.footprints import R, N, raster
from pipeline.buildings.reconstruct import score, parse_roofer

def evaluate(title, fp, roofs, s):
    res = [score(roofs.get(b, []), s, g) for b, g in zip(fp.bid, fp.geometry)]
    fp = fp.assign(med=[r[0] for r in res], err=[r[1] for r in res], cells=[r[2] for r in res], cov=[r[3] for r in res], roof=[len(roofs.get(b, [])) > 0 for b in fp.bid])
    w = fp[(fp.cells > 80)]; e = w.err.values
    print(f'\n== {title}: {len(fp)} footprints, with a roof {100*fp.roof.mean():.1f}% ({int((~fp.roof).sum())} without)')
    print(f'scored {len(w)} (>80 roof cells) | height err p50 {np.percentile(e, 50):.2f} p95 {np.percentile(e, 95):.2f} m | within 2 m {100*(e < 2).mean():.1f}% | median surface err >1 m: {int((w.med > 1).sum())}')
    tree = shapely.STRtree(fp.geometry.values); a, b = tree.query(fp.geometry.values, 'intersects'); k = a < b
    over = shapely.area(shapely.intersection(fp.geometry.values[a[k]], fp.geometry.values[b[k]])) > 1
    print('overlapping pairs (>1 m2):', int(over.sum()))
    return fp

def outside(title, geoms, s, tr):
    """Tall flat things nobody claims: cells over 6 m, planar, more than 1 m outside every footprint, in this tile."""
    m = (s['hgt'] > 6) & s['planar'] & ~s['veg'] & ~(raster([g.buffer(1) for g in geoms], tr=tr, dtype='uint8') > 0)
    k = int(60/R); inner = np.zeros_like(m); inner[k:k+3000, k:k+3000] = True; m &= inner
    lab, n = ndi.label(m); a = np.bincount(lab.ravel())[1:]*R*R
    print(f'{title}: tall planar area outside footprints {m.sum()*R*R:.0f} m2, {int((a >= 40).sum())} patches over 40 m2 ({a[a >= 40].sum():.0f} m2)')
    wet = m & ndi.binary_dilation(s['water'], iterations=6)
    print(f'{title}: of that, {wet.sum()*R*R:.0f} m2 is over water (ships, piers)')
    return lab, a

if __name__ == '__main__':
    src = sys.argv[1]; d = WORK/'G5'; s = dict(np.load(d/f'{src}_scan.npz')); s['x0'], s['y1'] = float(s['x0']), float(s['y1']); s['tr'] = from_origin(s['x0'], s['y1'], R, R)
    fp = gpd.read_parquet(d/f'{src}_buildings.parquet'); around = gpd.read_parquet(d/f'{src}_around.parquet'); e0, n0 = parse(src)
    old = WORK/'slice/rf_lo'/f'{src}.city.jsonl'
    if old.exists():
        o = gpd.read_file(WORK/'slice/fp.gpkg'); c = o.geometry.centroid; oin = o[(c.x >= e0) & (c.x < e0+SRC) & (c.y >= n0) & (c.y < n0+SRC)]
        evaluate('before (spike)', oin, {k: [f for f in v[1]['2.2'] if not f[0]] for k, v in parse_roofer(old).items()}, s)
        outside('before', o.geometry, s, s['tr'])
    r = evaluate('after', fp, pickle.load(open(d/f'{src}_roofs.pkl', 'rb')), s)
    lab, a = outside('after', around.geometry, s, s['tr'])
    print('by source', r.source.value_counts().to_dict()); print('by method', r.method.value_counts().to_dict())
    print('within 2 m by method', {k: f'{100*(g.err[g.cells > 80] < 2).mean():.0f}% of {int((g.cells > 80).sum())}' for k, g in r.groupby('method') if (g.cells > 80).any()})
    print('\n15 worst (median surface error, then height error):')
    w = r[r.cells > 80]; w = w.assign(k=np.maximum(w.med, w.err/2)).sort_values('k', ascending=False).head(15)
    for x in w.itertuples():
        c = x.geometry.centroid
        print(f'  {x.bid} E{c.x:.0f} N{c.y:.0f} {x.source}/{x.method} surf {x.med:.1f} height {x.err:.1f} m, {x.geometry.area:.0f} m2, scan top {x.roof_max-x.ground:.0f} m, {x.name or ""}')
    big = np.argsort(-a)[:5]
    for i in big:
        ii, jj = np.nonzero(lab == i+1); print(f'  unclaimed patch E{s["x0"]+jj.mean()*R:.0f} N{s["y1"]-ii.mean()*R:.0f} {a[i]:.0f} m2, {np.median(s["hgt"][ii, jj]):.0f} m up')
