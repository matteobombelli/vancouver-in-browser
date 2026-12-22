"""Whole-city variant of pipeline.check.bins: python -m pipeline.furniture.check"""
import json, numpy as np, geopandas as gpd, shapely
from pipeline.common.grid import WORK, OUT, ORIGIN, SRC, parse
from pipeline.furniture.pack import roads, surfaces, toward
h = json.loads((OUT/'furniture/furniture.json').read_text()); b = (OUT/'furniture'/h['file']).read_bytes()
assert len(b) == h['count']*h['stride']
d = np.frombuffer(b, np.dtype({'names': [f[0] for f in h['fields']], 'formats': [f[1] for f in h['fields']], 'offsets': [f[2] for f in h['fields']], 'itemsize': h['stride']}))
x, y, z = (h['origin'][i]+h['scale']*d[k].astype(float) for i, k in enumerate('xyz'))
e, n = x+ORIGIN[0], ORIGIN[1]-z
inside = np.zeros(len(d), bool)
for name, _ in surfaces():
    e0, n0 = parse(name); inside |= (e >= e0-1) & (e <= e0+SRC+1) & (n >= n0-1) & (n <= n0+SRC+1)
print('count', len(d), 'KB', len(b)//1024, 'on a LiDAR tile %.1f%%' % (100*inside.mean()), 'y %.1f..%.1f' % (y.min(), y.max()))
assert inside.mean() > .99
print({k: int((d['kind'] == i).sum()) for i, k in enumerate(h['units']['kind'])})
fp = gpd.read_file(WORK/'slice/fp.gpkg').geometry.values; r = roads(); r = r[r['class'] != 'service'].reset_index(drop=True)
pole = np.isin(d['kind'], [0, 1, 2, 3]); xy = np.c_[e, n][pole]
a, _ = shapely.STRtree(fp).query(shapely.points(xy), predicate='dwithin', distance=1.5)
within = shapely.STRtree(fp).query(shapely.points(xy), predicate="within")[0]
lines, half = r.geometry.values, r.half.to_numpy(); p = shapely.points(xy)
i, j = shapely.STRtree(lines).query(p, predicate='dwithin', distance=10)
deep = np.unique(i[half[j]-shapely.distance(p[i], lines[j]) > 2])
print('poles', len(xy), 'within 1.5 m of a building %.1f%%' % (100*len(np.unique(a))/len(xy)), 'inside one %.1f%%' % (100*len(np.unique(within))/len(xy)),
      '>2 m inside a carriageway %.1f%%' % (100*len(deep)/len(xy)))
