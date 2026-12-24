"""ParcelMap BC (BC government, openmaps.gov.bc.ca) -> data/work/vec/parcels.parquet: the lots of the region outside the City of Vancouver, EPSG:26910, shifted.
usage: python -m pipeline.towns.parcels      Pages are kept in data/work/D1/parcels; delete them to ask again.
Only lots: street land ('Road') and easements, leases and air space that lie over another lot are left out.
Columns: id (PARCEL_FABRIC_POLY_ID), pid, plan, class, owner_type (Private, Local Government, Crown Provincial... never a name), municipality, since (year), units (strata lots that share this ground, 1 = not strata),
src ('ubc', 'nv', 'ri', 'by', 'nw', 'wv': the town), geometry. Read them with pipeline/common/parcels.py."""
import json, os, time, urllib.parse, geopandas as gpd, numpy as np, pandas as pd, shapely
from pipeline.common.grid import CRS, SHIFT, SRC, WORK, parse
from pipeline.common.region import region, town
from pipeline.towns.get import get
LAYER, PAGE, MARGIN, CITY = 'WHSE_CADASTRE.PMBC_PARCEL_FABRIC_POLY_SVW', 1000, 200, 'Vancouver, City of'
KEEP = dict(PARCEL_FABRIC_POLY_ID='id', PID='pid', PLAN_NUMBER='plan', PARCEL_CLASS='class', OWNER_TYPE='owner_type', MUNICIPALITY='municipality', PARCEL_START_DATE='since')
def page(src, i):
    e, n = parse(src); m = MARGIN
    q = dict(service='WFS', version='2.0.0', request='GetFeature', typeNames='pub:'+LAYER, outputFormat='json', srsName='EPSG:26910', count=PAGE, startIndex=i*PAGE, sortBy='PARCEL_FABRIC_POLY_ID',
             propertyName=','.join([*KEEP, 'SHAPE']), cql_filter=f"PARCEL_STATUS='Active' AND MUNICIPALITY<>'{CITY}' AND BBOX(SHAPE,{e-m},{n-m},{e+SRC+m},{n+SRC+m},'EPSG:26910')")
    name = f'parcels/{src}_{i}.json'; new = not (WORK/'D1'/name).exists()
    d = json.loads(get(f'https://openmaps.gov.bc.ca/geo/pub/{LAYER}/ows?'+urllib.parse.urlencode(q), name).read_bytes())
    if new: time.sleep(.5)
    return d
def lots(src):
    out, i = [], 0
    while True:
        d = page(src, i); out += d['features']; i += 1
        if i*PAGE >= d['numberMatched']: return out
NEWER = {'Burnaby': 'by', 'West Vancouver': 'wv', 'New Westminster': 'nw'}
def whose(src, m):
    if town(src) in NEWER.values(): return next((k for n, k in NEWER.items() if n in str(m)), town(src))
    return 'by' if 'Burnaby' in str(m) else town(src) if town(src) != 'city' else 'ri' if 'Richmond' in str(m) else 'ubc' if m == 'Rural' else 'nv'
if __name__ == '__main__':
    city = gpd.read_parquet(WORK/'vec/city_city_boundary.parquet').union_all(); rows = []
    for src in region():
        e, n = parse(src)
        if town(src) == 'city' and shapely.box(e, n, e+SRC, n+SRC).within(city): continue
        f = lots(src); print(src, len(f), flush=True)
        rows += [{v: p['properties'][k] for k, v in KEEP.items()} | dict(src=whose(src, p['properties']['MUNICIPALITY']), geometry=shapely.geometry.shape(p['geometry'])) for p in f if p['geometry'] and p['properties']['MUNICIPALITY'] != CITY]
    g = gpd.GeoDataFrame(rows, crs=CRS); g['id'] = g.id.astype('int64'); g = g.sort_values('id', kind='stable').drop_duplicates('id'); g['since'] = pd.to_numeric(g.since.str[:4]).astype('Int16')
    g.geometry = shapely.make_valid(shapely.force_2d(g.geometry.values)); n = len(g)
    same = shapely.to_wkb(shapely.set_precision(shapely.normalize(g.geometry.values), .05)); g['units'] = g.groupby(same).id.transform('size').astype('int32'); g = g[~pd.Series(same, g.index).duplicated()].reset_index(drop=True)      # every flat of a strata has the shape of the whole lot
    G, A = g.geometry.values, g.area.to_numpy(); soft = g['class'].isin(['Interest', 'Air Space']).to_numpy(); a, b = shapely.STRtree(G).query(G[soft], predicate='intersects'); a = np.flatnonzero(soft)[a]; k = (a != b) & (~soft[b] | (A[b] > A[a]) | (A[b] == A[a]) & (b < a)); a, b = a[k], b[k]
    g['over'] = np.bincount(a, shapely.area(shapely.intersection(G[a], G[b])), len(g)) > .5*A
    drop = g.over | g['class'].eq('Road'); print('left out:', g.over.sum(), 'that lie over another lot,', (g['class'].eq('Road') & ~g.over).sum(), 'pieces of street'); g = g[~drop].drop(columns='over')
    # ParcelMap, the District's lots and the City's lots are the same drawing to the centimetre, so each town takes the shift measured there (all others: the City's)
    d = np.array([SHIFT[{'nv': 'dnv', 'ubc': 'ubc'}.get(s, 'city')] for s in g.src]); g.geometry = shapely.transform(g.geometry.values, lambda xy: xy+np.repeat(d, shapely.get_num_coordinates(g.geometry.values), 0))
    g = g[[c for c in g if c != 'geometry']+['geometry']]; f = WORK/'vec/parcels.parquet'; g.to_parquet(f.with_suffix('.tmp'), index=False, write_covering_bbox=True); os.replace(f.with_suffix('.tmp'), f)
    print(f'{n} records, {len(g)} lots', g.src.value_counts().to_dict(), g['class'].value_counts().to_dict(), g.owner_type.value_counts().to_dict())
