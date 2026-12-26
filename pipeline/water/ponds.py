"""Lakes, ponds, basins and swimming pools of a source tile, with their water levels (the sea is one plane in viewer/src/layers/water.ts)."""
import numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from pipeline.common.grid import WORK, SRC, LEAF, parse
from pipeline.common.ground import height
from pipeline.common.scan import read
from pipeline.water.rivers import shapes
LAKE = ['lake', 'lagoon', 'pond', 'water', 'basin', 'reflecting_pool', 'wastewater', 'sewage', 'fountain', 'reservoir']
def within(p, only):
    """Height and class of the scan's points in a polygon, read piece by piece: a lake can be five kilometres long."""
    a, b, c, d = p.bounds; q = p.buffer(-.5); shapely.prepare(q); Z, C = [np.zeros(0)], [np.zeros(0, 'u1')]
    for e in range(int(a//LEAF)*LEAF, int(np.ceil(c)), LEAF):
        for n in range(int(b//LEAF)*LEAF, int(np.ceil(d)), LEAF):
            if q.intersects(shapely.box(e, n, e+LEAF, n+LEAF)): f = read((max(a, e), max(b, n), min(c, e+LEAF), min(d, n+LEAF)), 0, only); k = shapely.contains_xy(q, f.x, f.y); Z.append(f.z[k]); C.append(f.classification[k])
    return np.concatenate(Z), np.concatenate(C)
@lru_cache(2)
def ponds(src):
    """-> [(polygon in map metres, level, is a swimming pool)], those that touch the tile."""
    e0, n0 = parse(src); g = gpd.read_parquet(WORK/'vec/osm_water.parquet'); g = g[g['class'].isin([*LAKE, 'swimming_pool']) & g.geom_type.isin(['Polygon', 'MultiPolygon']) & g.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))]
    H = height(src); out = []; taken = []; U = shapes(src); g = g[shapely.area(shapely.intersection(shapely.make_valid(g.geometry.values), U)) < .5*g.area.values] if U is not None else g      # a pool in a river has the river's surface
    for r in g.assign(a=g.area).sort_values('a', ascending=False).itertuples():
        pool = g.at[r.Index, 'class'] == 'swimming_pool'
        for p in shapely.get_parts(shapely.make_valid(r.geometry)):
            if p.geom_type != 'Polygon' or p.area < (12 if pool else 60) or any(p.representative_point().within(q) for q in taken): continue
            z, cls = within(p, None if g.at[r.Index, 'class'] == 'reservoir' else (2, 9)); wet, dry = z[cls == 9], z[cls == 2]
            if g.at[r.Index, 'class'] == 'reservoir' and len(wet) < .05*len(z): continue      # a tank for drinking water has a roof, or grass, on it
            c = shapely.get_coordinates(shapely.segmentize(p.exterior, 5)); rim = H(*c.T)
            level = np.median(wet) if len(wet) > 40 else np.percentile(dry, 25) if len(dry) > 40 else np.percentile(rim, 10)-.1
            if pool: level = max(np.percentile(rim, 80), level)+.03
            elif level < .45 or level > np.percentile(rim, 60)+.5: continue       # at sea level it is the sea's; above its banks it isn't water
            taken.append(p); out.append((p, float(level), pool))
    return out
