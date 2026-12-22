"""UBC's own map (UBCGeodata/ubc-geospatial-opendata on GitHub, public domain) -> data/work/vec/ubc_*.parquet, EPSG:26910, shifted: python -m pipeline.towns.ubc
ubc_trees has the columns of city_public_trees and then crown_m, crown_base_m, conifer. Names of the people who edited the source are never kept."""
import re, geopandas as gpd, numpy as np, pandas as pd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK
from pipeline.towns.get import get
URL = 'https://raw.githubusercontent.com/UBCGeodata/ubc-geospatial-opendata/HEAD/ubcv/'
def b(d, x): return pd.to_numeric(d[x], errors='coerce')
def year(s): return pd.to_numeric(s.astype(str).str[:4], errors='coerce').astype('Int16')
def trees(d):
    s = d.TREE_STATUS.fillna(''); d = d[~s.str.contains('Removed|Missing|Dead') & (d.LIVE_TREE != 'Dead')]          # gone or dead
    t = d.TAXA.fillna('').str.replace('"', "'").str.strip().str.replace(r'\s+', ' ', regex=True); m = t.str.extract(r"^([^' ]*) ?([^']*)'?(.*?)'?$")
    sp = m[1].str.replace(r'^x (.*)', r'\1 X', regex=True).str.replace(r'\bspp?\.?$', 'SPECIES', regex=True).str.strip()
    k = d.TREE_TYPE.map({'Coniferous': True, 'C': True, 'Angiosperm': False, 'Deciduous': False, 'A': False}).mask(m[0].isin(['Metasequoia', 'Taxodium', 'Larix']), True)        # 'Evergreen' can be a holly
    return dict(asset_id=b(d, 'TREEID').fillna(0).astype('int64'), common_name=d.COMMON_NAME.str.strip().str.upper(), genus_name=m[0].str.upper().replace('', None), species_name=sp.str.upper().replace('', None),
        cultivar_name=m[2].str.upper().replace('', 'NONE'), height_m=b(d, 'THEIGHT'), diameter_cm=b(d, 'DBH'), crown_m=(b(d, 'CROWNWIDTH1')+b(d, 'CROWNWIDTH2'))/2, crown_base_m=b(d, 'HEIGHT_LIVEBASE'), conifer=k.astype('boolean'),
        hedge=s.reindex(d.index).eq('hedge')), d.geometry
def cols(**k): return lambda d: ({v: d[c] for v, c in k.items()}, d.geometry)
def buildings(d):
    return dict(uid=d.BLDG_UID, name=d.NAME, short=d.SHORTNAME, label=d.LABEL_NAME, address=d.PRIMARY_ADDRESS, usage=d.BLDG_USAGE, usage2=d.BLDG_SEC_USAGE, form=d.BLDG_FORM, floors=b(d, 'MAX_FLOORS'), height=b(d, 'BLDG_HEIGHT'),
        floor_area=b(d, 'GBA'), built=year(d.OCCU_DATE), material=d.CONSTR_TYPE, status=d.CONSTR_STATUS, area=d.NEIGHBOURHOOD), d.geometry
def bollards(d):
    d = d[d.BOL_COND2020 != 'Missing']; n = d.NOTES.fillna('').str.extract(r'^(\d+)(?!\d*mm)')[0]; return dict(kind=d.BOL_TYPE, count=pd.to_numeric(n).fillna(1).astype(int), notes=d.NOTES), d.geometry       # one point per row of bollards
def entrances(d): return dict(uid=d.BLDG_UID, kind=d.ENTRANCE_TYPE, doors=b(d, 'NUM_DOORS'), power=d.POWER_DOOR == 1, accessible=d.ACCESSIBLE.astype(str) == '1', facing=(270-b(d, 'ROT').astype(float)) % 360), d.geometry      # facing: compass bearing out of the door (83 % agree with the wall they are on)
def current(f): return lambda d: f(d[d.STATUS != 'Retired'])
LAYERS = {  # table: (file, what to keep)
    'trees': ('landscape/geojson/ubcv_campus_trees', trees),
    'buildings': ('locations/geojson/ubcv_buildings', buildings),
    'subbuildings': ('locations/geojson/ubcv_subbuildings', lambda d: cols(uid='PARENT_ID', name='NAME', label='LABEL_NAME', usage='SBLDG_USAGE', kind='SBLDG_TYPE')(d[d.CONSTR_STATUS == 'Complete'])),
    'complexes': ('locations/geojson/ubcv_complexes', cols(name='NAME', short='SHORTNAME', usage='BCOM_USAGE')),
    'entrances': ('locations/geojson/ubcv_building_entraces', entrances),
    'addresses': ('locations/geojson/ubcv_address', current(lambda d: (dict(number=b(d, 'CIVIC_NUMBER'), street=(d.STREET_NAME.fillna('')+' '+d.STREET_TYPE.fillna('')).str.strip(), unit=d.UNIT_NUMBER, site=d.SITE_NAME, uid=d.BLDG_UID, kind=d.ADDRESS_DESCRIPTOR, at=d.SITE_POINT_DESCRIPTOR, primary=d.IS_PRIMARY.astype(str) == '1'), d.geometry))),
    'poi': ('locations/geojson/ubcv_poi', current(cols(name='PLACENAME', name2='PLACENAME2', kind='SERVICE_TYPE', sub='BL_CLASS'))),
    'hard': ('landscape/geojson/ubcv_landscape_hard', cols(kind='LSHARD_TYPE', sub='LS_CLASS', name='NAME')),
    'soft': ('landscape/geojson/ubcv_landscape_soft', cols(kind='LSSOFT_TYPE', sub='LS_CLASS', name='NAME')),
    'water': ('landscape/geojson/ubcv_municipal_waterfeatures', cols(name='NAME', kind='SUB_TYPE', status='STATUS')),
    'roads': ('transportation/geojson/ubcv_roads_simple', cols(name='ROADNAME', kind='RD_CLASS')),
    'routes': ('transportation/geojson/ubcv_routes', cols(kind='ROAD_TYPE', name='NAME', oneway='ONEWAY', stairs='STAIRS', vehicles='VEHICLE_ACCESS', surface='SURFACE_TYPE', bikes='BIKE_ACCESS')),
    'bollards': ('transportation/geojson/ubcv_bollards', bollards),
    'trails': ('context/geojson/ubcv_psrp_trail', lambda d: (lambda d: (dict(name=d.LABELNAME.str.strip(), width=b(d, 'WIDTH_M').replace(0, np.nan), surface=d.SURFACEMAT.replace({'-': None, 'NA': None}), kind=d.EAMCLASS.replace('NA', None), access=d.ACCESSCLAS, use=d.TRAILUSAGE), d.geometry))(d[d.LIFECYCLES != 'Demolished'])),
    'park': ('context/geojson/ubcv_psrp', cols()), 'beach': ('context/geojson/ubcv_beach', cols()), 'coastline': ('context/geojson/ubcv_coastline', cols()), 'boundary': ('planning/geojson/ubcv_legal_boundary', cols()),
    'neighbourhoods': ('planning/geojson/ubcv_neighbourhoods', cols(name='NAME', when='OTHER')), 'landuse': ('planning/geojson/ubcv_landuse', cols(name='NAME', use='LANDUSE', when='OTHER')),
}
if __name__ == '__main__':
    for t, (f, keep) in LAYERS.items():
        raw = gpd.read_file(get(URL+f+'.geojson', 'ubc/'+f.split('/')[-1]+'.geojson')); raw = raw[raw.geometry.notna() & ~raw.geometry.is_empty].to_crs(CRS); a, g = keep(raw)
        d = gpd.GeoDataFrame(a, geometry=shapely.force_2d(g.values), crs=CRS, index=g.index).reset_index(drop=True)
        for c in d.columns.drop('geometry'):
            if pd.api.types.is_string_dtype(d[c]) or d[c].dtype == object: d[c] = d[c].where(d[c].notna() & ~d[c].astype(str).str.strip().isin(['', '<Null>', 'None', 'nan']), None)
        if d.geom_type.str.contains('Polygon').any(): d.geometry = shapely.make_valid(d.geometry.values)
        d.geometry = d.geometry.translate(*SHIFT.get('ubc', (0, 0))); d.to_parquet(WORK/f'vec/ubc_{t}.parquet', index=False); print(f'ubc_{t}', len(d), f'of {len(raw)}', d.geom_type.unique().tolist(), flush=True)
