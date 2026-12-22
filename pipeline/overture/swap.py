"""Puts the tables in data/work/vec/new in place of those in use, all at once, after checking that nothing is lost.
usage: python -m pipeline.overture.swap [--check]
For each table: the same columns; every old row there under its id with the same values; the same shape. The sea and other big polygons are cut at the extent, so of those only the part inside the old table's extent is compared."""
import os, sys, geopandas as gpd, numpy as np, shapely
from pipeline.overture.extract import FIRST, NEW, VEC
from pipeline.common.grid import CRS

def check(name):
    if not (VEC/name).exists(): print(name, 'is new'); return True
    a, b = gpd.read_parquet(VEC/name), gpd.read_parquet(NEW/name); bad = []
    lost = set(a.columns)-set(b.columns)
    if lost: bad.append(f'columns gone: {lost}')
    key = ['id', 'start', 'end'] if 'start' in a else ['id']
    if 'subtype' in a: a, b = (d[~d.id.astype(str).str.startswith('coastline-')] for d in (a, b))           # drawn anew from the wider sea, so numbered anew
    a, b = (d.assign(**{k: d[k].round(9) for k in key[1:]}).set_index(key) for d in (a, b))
    if a.index.duplicated().any() or b.index.duplicated().any(): bad.append(f'doubles: {a.index.duplicated().sum()} old, {b.index.duplicated().sum()} new')
    gone = a.index.difference(b.index)
    if len(gone): bad.append(f'{len(gone)} rows gone, such as {list(gone[:3])}')
    a = a.loc[a.index.intersection(b.index)]; c = b.loc[a.index]
    for k in a.columns.drop('geometry').intersection(c.columns):
        x, y = a[k].to_numpy(object), c[k].to_numpy(object); n = sum(not (p == q or p != p and q != q or p is None and q is None or p is None and q != q or q is None and p != p) for p, q in zip(x, y))
        if n: bad.append(f'{n} values of {k} differ')
    g, h = a.geometry.values, c.geometry.values; d = np.flatnonzero(~shapely.equals_exact(g, h, .001))
    if len(d):
        box = gpd.GeoSeries([shapely.segmentize(shapely.box(*FIRST), .005)], crs=4326).to_crs(CRS).buffer(-5).iloc[0]
        x, y = (shapely.intersection(shapely.make_valid(v[d]), box) for v in (g, h)); out = lambda p, q: shapely.difference(p, shapely.buffer(q, .02))
        worse = shapely.length(out(x, y))+shapely.length(out(y, x)) > .1                 # a line cut at another place gets another rounding: 2 cm is the same place
        print(f'  {len(d)} shapes were cut at the old edge; inside it {worse.sum()} differ'); 
        if worse.any(): bad.append(f'{worse.sum()} shapes differ: {list(a.index[d[worse]][:3])}')
    print(f'{name}: {len(a)+len(gone)} old rows, {len(b)} new', '; '.join(bad) or 'ok', flush=True); return not bad

if __name__ == '__main__':
    names = sorted(p.name for p in NEW.glob('*.parquet'))
    fine = all([check(n) for n in names])
    if '--check' in sys.argv: sys.exit(not fine)
    if not fine and '--anyway' not in sys.argv: sys.exit('nothing swapped')
    for n in names:
        if fine and (VEC/n).exists(): os.utime(NEW/n, (t := (VEC/n).stat().st_mtime, t))          # nothing built from the old table is out of date: keep its date, or every tile is made again
        os.replace(NEW/n, VEC/n)
    print('swapped', len(names))
