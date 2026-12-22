"""City of Vancouver open data -> data/work/vec/city_*.parquet (EPSG:26910, SHIFT['city'] added).

    python -m pipeline.city_vectors.fetch <dataset id>... | all

Raw downloads are cached in data/work/D3/ (delete a file there to refetch it).
city_property_tax_report has no geometry: latest report year only, plain parquet.
city_parcels_info.parquet = one row per parcel polygon joined to the tax report:
    parcels.site_id == tax.pid without dashes   (the exact parcel, non-strata)
    parcels.tax_coord == tax.land_coordinate    (also finds strata units, which share the coordinate)
A tax row counts for a parcel if either matches. year_built = newest, zoning = commonest, values = sums."""
import json, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import geopandas as gpd, pandas as pd, shapely
from pipeline.common.grid import CRS, ORIGIN, SHIFT, SLICE, SRC, WORK, parse

API = 'https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/'
CACHE, VEC = WORK/'D3', WORK/'vec'
TAX, PERMITS, LICENCES = 'property-tax-report', 'issued-building-permits', 'business-licences'
KEEP = {  # attribute columns kept (geometry is always kept)
    'public-trees': 'asset_id common_name genus_name species_name cultivar_name height_m diameter_cm',
    'street-lighting-poles': 'block_number node_number',
    'water-hydrants': 'id code covwaterhydrantunittype color status active',
    'traffic-signals': 'type',
    'public-streets': 'hblock streetuse',
    'lanes': 'from_hundred_block std_street',
    'one-way-streets': 'hblock streetuse',
    'bikeways': 'bike_route_name street_name bikeway_type subtype status overall_direction bikeway_direction '
                'vehicle_direction speed_limit surface_type aaa_network w_n_bound_type e_s_bound_type',
    'parks-polygon-representation': 'park_name classification address',
    'property-parcel-polygons': 'civic_number streetname tax_coord site_id',
    'building-footprints-2015': 'outline_id land_coordinate',
    'railways': 'name',
    'rapid-transit-lines': 'line',
    'rapid-transit-stations': 'station',
    'local-area-boundary': 'name',
    'city-boundary': 'name',
    'right-of-way-widths': 'width',
    PERMITS: 'address typeofwork projectvalue issuedate projectdescription',
    TAX: 'pid legal_type land_coordinate zoning_district zoning_classification from_civic_number to_civic_number '
         'street_name year_built current_land_value current_improvement_value report_year',
    'sewer-catch-basins': 'label', 'sewer-manholes': 'type cover_elevation_m', 'water-control-valves': 'subsystem size',
    'street-lighting-junction-boxes': 'material', 'street-lighting-service-panels': 'service_panel_number',
    'parking-meters': 'meter_head service_status', 'motorcycle-parking': 'street block', 'disability-parking': 'type side spaces location',
    'drinking-fountains': 'name location', 'food-vendors': 'vendor_type status business_name location description',
    'wayfinding-map-stands': 'orientation installation', 'public-washrooms': 'type location', 'bike-racks': 'street_number street_name street_side number_of_racks',
    'public-art': 'registryid title_of_work type status primarymaterial locationonsite descriptionofwork',
    'storefronts-inventory': 'store_id business_name address_above_door unit year_recorded general_business_category',
    'property-addresses': 'civic_number std_street site_id', LICENCES: 'businesstradename businesstype businesssubtype unit house street',
    'zoning-districts-and-labels': 'zoning_district zoning_category', 'schools': 'school_name school_category address', 'community-centres': 'name address', 'libraries': 'name address',
    'electric-vehicle-charging-stations': 'lot_operator address', 'cultural-spaces': 'cultural_space_name type address', 'fire-halls': 'name address',
    'heritage-sites': 'building_name_specifics heritage_classification category status address listing_type municipal_designation',
}

def get(path, **q):
    return urllib.request.urlopen(f'{API}{path}?{urllib.parse.urlencode(q)}', timeout=600).read()

def download(ds):
    raw, meta = CACHE/f'{ds}.geojson', CACHE/f'{ds}.count.json'
    if raw.exists() and meta.exists(): return
    q = {}
    if ds == TAX:
        years = json.loads(get(ds+'/records', select='count(*)', group_by='report_year'))['results']
        q['where'] = f'report_year="{max(r["report_year"] for r in years)}"'
    if ds == LICENCES: q['where'] = 'folderyear="26" and status="Issued" and geom is not null and businesstradename is not null'      # trade names only: the other field holds people's names
    total = json.loads(get(ds+'/records', limit=1, **q))['total_count']
    if ds in (TAX, PERMITS, LICENCES):
        q['select'] = ','.join(KEEP[ds].split() + (['geom'] if ds != TAX else []))
    tmp = raw.with_suffix('.part')
    tmp.write_bytes(get(ds+'/exports/geojson', **q))
    tmp.rename(raw)
    meta.write_text(json.dumps({'total_count': total, **q}))
    print('downloaded', ds, f'{raw.stat().st_size/1e6:.1f} MB', flush=True)

def out(ds): return VEC/f'city_{ds.replace("-", "_")}.parquet'

def convert(ds):
    """Write the parquet and return a row of the check table."""
    fc = json.loads((CACHE/f'{ds}.geojson').read_bytes())['features']
    total = json.loads((CACHE/f'{ds}.count.json').read_text())['total_count']
    df = pd.DataFrame.from_records([f['properties'] for f in fc], columns=KEEP[ds].split())
    row = {'dataset': ds, 'rows': len(df), 'api': total, 'ok': len(df) == total}
    if ds == TAX:
        df.to_parquet(out(ds), index=False)
        return row
    geom = shapely.from_geojson([json.dumps(f['geometry']) if f['geometry'] else None for f in fc])
    g = gpd.GeoDataFrame(df, geometry=shapely.force_2d(geom), crs=4326).to_crs(CRS)
    g.geometry = g.geometry.translate(*SHIFT['city'])
    if ds == 'city-boundary':   # published as lines; store the enclosed area(s)
        lines = shapely.union_all(g.geometry.values)
        polys, cuts, dangles, bad = shapely.polygonize_full(shapely.get_parts(lines))
        assert not polys.is_empty, 'city boundary does not close'
        print(f'city-boundary: {len(polys.geoms)} polygon(s), {polys.area/1e6:.1f} km2, leftover line m: '
              f'{cuts.length+dangles.length+bad.length:.0f}')
        g = gpd.GeoDataFrame({'name': [g.name.iloc[0]]}, geometry=[shapely.union_all(polys)], crs=CRS)
    if ds == 'right-of-way-widths': g['width'] = pd.to_numeric(g['width'], errors='coerce')  # as published: feet (33, 66)
    box = shapely.box(ORIGIN[0]-20000, ORIGIN[1]-20000, ORIGIN[0]+20000, ORIGIN[1]+20000)
    stray = g.geometry.notna() & ~g.geometry.within(box)   # bad geocodes: keep the row, drop the geometry
    g.loc[stray, 'geometry'] = None
    g.to_parquet(out(ds), index=False)
    have = g.geometry[~(g.geometry.isna() | g.geometry.is_empty)]
    e, n = parse(SLICE)
    return {**row, 'out_rows': len(g), 'no_geom': len(g)-len(have), 'stray_nulled': int(stray.sum()), 'outside_40km': int((~have.within(box)).sum()),
            'in_slice': int(have.intersects(shapely.box(e, n, e+SRC, n+SRC)).sum())}

def parcels_info():
    p = gpd.read_parquet(out('property-parcel-polygons')).reset_index(drop=True)
    t = pd.read_parquet(out(TAX))
    t['site_id'] = t.pid.str.replace('-', '')
    t['year_built'] = pd.to_numeric(t.year_built, errors='coerce')
    p['row'] = p.index
    pairs = [p[['row', k]].dropna().merge(t.reset_index(), left_on=k, right_on=k2)
             for k, k2 in (('site_id', 'site_id'), ('tax_coord', 'land_coordinate'))]
    rate = {k: m.row.nunique()/len(p) for k, m in zip(('site_id=pid', 'tax_coord=land_coordinate'), pairs)}
    m = pd.concat(pairs).drop_duplicates(['row', 'index'])
    a = m.groupby('row').agg(year_built=('year_built', 'max'), tax_rows=('index', 'size'),
        land_value=('current_land_value', 'sum'), improvement_value=('current_improvement_value', 'sum'))
    for c in ('zoning_district', 'zoning_classification'):   # commonest value per parcel
        a[c] = m.dropna(subset=[c]).value_counts(['row', c]).reset_index().drop_duplicates('row').set_index('row')[c]
    p = p.join(a, on='row').drop(columns='row')
    p['year_built'] = p.year_built.astype('Int16')
    p['tax_rows'] = p.tax_rows.fillna(0).astype('int32')
    p.to_parquet(VEC/'city_parcels_info.parquet', index=False)
    print(f'parcels_info: {len(p)} parcels; matched {(p.tax_rows > 0).mean():.1%} (' +
          ', '.join(f'{k} alone {v:.1%}' for k, v in rate.items()) +
          f'); year_built {p.year_built.notna().mean():.1%}; zoning {p.zoning_district.notna().mean():.1%}; '
          f'tax rows used {m["index"].nunique()/len(t):.1%}')

def main(args):
    ids = list(KEEP) if args == ['all'] else args
    if not ids or set(ids)-set(KEEP): sys.exit(f'usage: fetch <id>... | all\nids: {" ".join(KEEP)}')
    CACHE.mkdir(parents=True, exist_ok=True); VEC.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(download, ids))
    table = pd.DataFrame([convert(d) for d in ids])
    print(table.astype(object).fillna('-').to_string(index=False))
    if {TAX, 'property-parcel-polygons'} & set(ids) and out(TAX).exists() and out('property-parcel-polygons').exists():
        parcels_info()
    assert table.ok.all(), 'row count differs from the API'

if __name__ == '__main__': main(sys.argv[1:])
