"""Lots, wherever a tile is: the City's in the city, ParcelMap BC's elsewhere.   from pipeline.common.parcels import parcels; p = parcels(src, margin=60)"""
import geopandas as gpd, pandas as pd, shapely
from .grid import CRS, SRC, WORK, parse
def parcels(src, margin=0):
    """-> GeoDataFrame, the lots that touch the tile with `margin` metres around it: id (text, stable), src ('city', 'ubc', 'nv', 'ri', 'by', 'nw', 'wv'), class, units (homes that share the lot, where known), built (year, where known), geometry (EPSG:26910, on the scan).
    class: the City's zoning group, or ParcelMap's 'Subdivision', 'Building Strata', 'Park'... No street land."""
    e, n = parse(src); b = (e-margin, n-margin, e+SRC+margin, n+SRC+margin); box = shapely.box(*b)
    c = gpd.read_parquet(WORK/'vec/city_parcels_info.parquet'); c = c.iloc[c.sindex.query(box, predicate='intersects')]
    c = gpd.GeoDataFrame(dict(id='c'+c.site_id.fillna(c.tax_coord).fillna(''), src='city', **{'class': c.zoning_classification}, units=c.tax_rows.clip(lower=1), built=c.year_built.astype('Int16')), geometry=c.geometry, crs=CRS)
    p = gpd.read_parquet(WORK/'vec/parcels.parquet', bbox=b); p = p[p.intersects(box)]
    p = gpd.GeoDataFrame(dict(id='p'+p.id.astype(str), src=p.src, **{'class': p['class']}, units=p.units, built=pd.array([None]*len(p), 'Int16')), geometry=p.geometry, crs=CRS)
    for f in [f for t, f in (('nv', 'dnv'), ('by', 'by')) if (p.src == t).any()]:         # the District of North Vancouver knows the year of its buildings; Burnaby, for a few, between which surveys they came
        d = gpd.read_parquet(WORK/f'vec/{f}_buildings.parquet', columns=['built', 'geometry']).dropna(subset='built'); d = d.iloc[d.sindex.query(box.buffer(200), predicate='intersects')]
        j = shapely.STRtree(p.geometry.values).query(shapely.point_on_surface(d.geometry.values), predicate='within'); y = pd.Series(d.built.to_numpy()[j[0]], dtype='Int16').groupby(j[1]).max()
        p.iloc[y.index, p.columns.get_loc('built')] = y.to_numpy()
    n = c.groupby('id').cumcount(); c['id'] += ('-'+(n+1).astype(str)).where(n > 0, '')          # one lot in several pieces
    return pd.concat([d for d in (c, p) if len(d)] or [c], ignore_index=True).set_crs(CRS, allow_override=True)
