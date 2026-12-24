"""Building outlines for every step after pipeline.buildings.build: the tile's own (without the plazas given back) and its neighbours' within 60 m. Pieces of bridges that were taken for buildings (pieces.py) are left out."""
import functools, geopandas as gpd, pandas as pd
from .grid import SRC, WORK, parse
from .pieces import pieces
@functools.lru_cache(2)
def footprints(src):
    """-> GeoDataFrame: bid, geometry, mine (False = belongs to the next tile)."""
    e, n = parse(src); out = set(); near = [f'{e+i*SRC}_{n+j*SRC}' for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for s in near:
        if (f := WORK/'G5'/f'{s}_buildings.parquet').exists(): g = gpd.read_parquet(f, columns=['bid', 'source', 'deck', 'geometry']); out |= set(g.bid[pieces(g)])
    own, all_ = (gpd.read_parquet(WORK/'G5'/f'{src}_{k}.parquet')[['bid', 'geometry']] for k in ('buildings', 'around')); own, all_ = (g[~g.bid.isin(out)] for g in (own, all_[~all_.bid.isin(own.bid)]))
    return pd.concat([own.assign(mine=True), all_.assign(mine=False)], ignore_index=True)
