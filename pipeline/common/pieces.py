"""Pieces of a bridge that only the scan knows and that were taken for buildings: slabs lay across Powell Street, and blocks along the parapets of Burrard and Granville Bridge.
A piece is what lies on a road that climbs to a bridge (ramps.py), and what lies along a bridge: footprints.py looks for high flat things from 8 m beside a bridge's middle line on (`deck`), and the large ones are wider than that."""
import functools, numpy as np, pandas as pd, geopandas as gpd, shapely
from .grid import WORK
from .ramps import WIDE, load
@functools.lru_cache(1)
def bridges():
    """17 m to each side of every road bridge."""
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'level', 'is_bridge', 'is_tunnel', 'geometry']); yes = lambda c: r[c].astype(str).eq('True')
    return shapely.buffer(r.geometry[(yes('is_bridge') | (pd.to_numeric(r.level, errors='coerce').fillna(0) > 0)) & ~yes('is_tunnel') & r['class'].isin(list(WIDE))].values, 17, cap_style='flat')
def pieces(fp):
    """-> True for each row of a buildings table (source, deck, geometry) that is one."""
    out = np.zeros(len(fp), bool); scan = fp.source.eq('scan').to_numpy(); high = scan & fp.deck.fillna(False).astype(bool).to_numpy()
    if not scan.any(): return out
    g = fp.geometry.values; box = shapely.box(*fp.total_bounds); share = lambda k, area: shapely.area(shapely.intersection(np.asarray(g[k]), area))/shapely.area(np.asarray(g[k]))
    ramps = shapely.union_all([a for o in load() if (a := shapely.Polygon(o['edge']).buffer(0)).intersects(box)]); out[scan] = share(scan, ramps) > np.where(high[scan], .1, .4)
    if high.any(): near = bridges(); out[high] |= share(high, shapely.union_all(near[shapely.STRtree(near).query(box)])) > .6
    return out
