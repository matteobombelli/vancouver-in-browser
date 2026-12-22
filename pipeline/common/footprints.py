"""Building outlines for every step after pipeline.buildings.build: the tile's own (without the plazas given back) and its neighbours' within 60 m."""
import functools, geopandas as gpd, pandas as pd
from .grid import WORK
@functools.lru_cache(2)
def footprints(src):
    """-> GeoDataFrame: bid, geometry, mine (False = belongs to the next tile)."""
    own = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet')[['bid', 'geometry']]; all_ = gpd.read_parquet(WORK/'G5'/f'{src}_around.parquet')
    return pd.concat([own.assign(mine=True), all_[~all_.bid.isin(own.bid)].assign(mine=False)], ignore_index=True)
