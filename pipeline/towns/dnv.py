"""District of North Vancouver, GEOweb (geoweb.dnv.org/data, Open Government Licence - North Vancouver) -> data/work/vec/dnv_*.parquet, EPSG:26910, shifted.
usage: python -m pipeline.towns.dnv [table ...] | list     (list = every layer on the page with its size, rows and use -> data/work/D1/dnv_layers.txt)
dnv_trees has the columns of city_public_trees. The District only: the City of North Vancouver, the middle of the town, publishes elsewhere. Owners and the names of the people who edited the source are never fetched or kept."""
import io, re, sys, zipfile, urllib.request, geopandas as gpd, numpy as np, pandas as pd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK
from pipeline.towns.get import RAW, get
SITE = 'https://geoweb.dnv.org/Products/Data/'
num = lambda d, c: pd.to_numeric(d[c], errors='coerce').where(lambda v: v > -90)          # -99 = unknown
year = lambda d, c='AM_DATE': num(d, c).where(lambda v: v > 1800).astype('Int16')
low = lambda s: s.str.strip().str.lower().replace({'n/a': None, 'unknown': None, '<null>': None, '0': None})
KIND = lambda d: dict(kind=low(d.AM_TYPE_DE))
def T(f, **k):      # new column = source column, or a function of the whole table
    return f, lambda d: {a: b(d) if callable(b) else d[b] for a, b in k.items()}
kind, material, built = lambda d: low(d.AM_TYPE_DE), lambda d: low(d.AM_MATERIA), year
n = lambda c: lambda d: num(d, c)
yes = lambda c: lambda d: d[c].isin(['Y', 'YES', 1, '1'])
def only(f, c, *v): return lambda d: d[d[c].isin(v)]
TABLES = {  # table: (layer, columns, what it is good for)
    'buildings': (*T('BldBuilding', uid='ASSET_ID', name=lambda d: d.BLDG_NAME.where(~d.BLDG_NAME.isin(['BUILDING', 'N/A'])), use=kind, type=lambda d: low(d.BLDGTYPE), subtype=lambda d: low(d.BLDGSUBTYP), use1=lambda d: low(d.PRIMARYUSE), use2=lambda d: low(d.SECONDARYU),
                  built=built, floors=n('NUMSTORIES'), structure=lambda d: low(d.STRUCTUR00)), 'outlines with year built, storeys, kind and frame: the style and age of every house'),
    'parcels': (*T('CadParcels', plan='DBLINK', air=yes('AIR_SPACE'), lane=yes('OPENLANE'), corner=yes('CORNERLOT'), double_front=yes('DOUBLEFRON')), 'lots; knows corner lots, open lanes and lots between two streets: which side is the front'),
    'lot_lines': (*T('CadLotline', kind=lambda d: low(d.TYPE_RESOL)), "lines by kind: 'block' lines are the street side of a lot, where front fences and hedges go"),
    'trees': (*T('EnvStreetTree', asset_id=lambda d: d.ASSET_ID.str.extract(r'(\d+)')[0].astype('int64'), common_name=lambda d: d.COMMONNAME.str.strip().str.upper(), genus_name=lambda d: d.GENUS.str.strip().str.upper(), species_name=lambda d: d.SPECIES.str.strip().str.upper(),
              cultivar_name=lambda d: 'NONE', height_m=n('HEIGHT_M'), diameter_cm=n('DBH_CM'), position=lambda d: low(d.TREEPOSI00), boulevard=lambda d: low(d.BLVDDETAIL)), 'street trees with species, height and trunk, in the layout of city_public_trees'),
    'light_poles': (*T('LgtStreetLightPoles', kind=kind, style=lambda d: low(d.POLE_SUBTY), colour=lambda d: low(d.POLE_COLOU), material=lambda d: low(d.POLE_MATER), height=n('POLE_HEIGH'), shape=lambda d: low(d.POLE_SHAPE), arm=n('POLE_ARMLE'), lamp=lambda d: low(d.LAMP_TYPE), fitting=lambda d: low(d.LUMINAIR00)),
                    "street lights; kind 'hydro' = the lamp hangs on a wooden power pole, so these are power poles too"),
    'traffic_poles': (*T('LgtTrafficPoles', kind=kind, type=lambda d: low(d.POLE_TYPE), colour=lambda d: low(d.POLE_COLOU), height=n('POLE_HEIGH'), arm=n('POLE_ARMLE'), name_sign=lambda d: d.OHSIGN_TYP.eq('STREET NAME SIGN')), 'signal poles with arm length, height and colour'),
    'traffic_boxes': (*T('LgtTrafficFittings', kind=kind), 'signal controllers and service boxes on the sidewalk'), 'light_boxes': (*T('LgtStreetLightFittings', kind=kind), 'street light service boxes'),
    'hydrants': (*T('WtrHydrant', kind=kind), 'hydrants'), 'valves': (*T('WtrValve', kind=kind), 'valve covers in the road (curb stops: in the lawn)'),
    'storm_fittings': (*T('StmFitting', kind=kind, lid=lambda d: low(d.MANHOLE_LI)), 'storm manholes and catch basins: covers and gratings'), 'sewer_fittings': (*T('SanFitting', kind=kind), 'sewer manholes: covers'),
    'fences': (*T('StrFence', material=material, built=built), "the District's own fences (parks, roads), not those of houses"), 'gates': (*T('StrGate', material=material, width=n('LENGTH')), 'gates on park roads and trails'),
    'retaining_walls': (*T('StrRetainingWall', material=material, height=n('HEIGHT'), built=built), 'retaining walls with height and material'), 'stairs': (*T('StrStair', material=material, steps=n('AM_SIZE')), 'outdoor stairs: number of steps'),
    'foot_bridges': (*T('StrPedestrianBridge', kind=kind, name='BRIDGE_NAM', material=material, length=n('TOTALLENGT'), width=n('TOTALWIDTH'), rail=lambda d: low(d.PARAPETTYP)), 'foot bridges as outlines, some with their railing'),
    'road_bridges': (*T('StrVehicleBridge', kind=kind, name='BRIDGE_NAM', material=material, length=n('TOTALLENGT'), width=n('TOTALWIDTH'), rail=lambda d: low(d.PARAPETTYP)), 'road and rail bridges and overpasses as outlines'),
    'wharves': (*T('StrWharf', kind=kind), 'wharves'), 'riprap': (*T('StrRipRap', material=material), 'stone banks'), 'litter_bins': (*T('StrLitterBin', kind=kind, material=material), 'bear-proof and dog-waste bins'), 'lighthouses': (*T('StrLighthouse', kind=kind), 'lighthouses'),
    'roads': (*T('RodRoad', name='DISPLAYNAM', kind=lambda d: low(d.AM_TYPE_RE), material=material), 'the asphalt itself, as areas between the road edges: true road widths, lanes too'), 'medians': (*T('RodMedian', material=material), 'medians and islands'),
    'parking_lots': (*T('RodParkingLot', material=material), 'parking lots as areas'), 'sidewalks': (*T('RodSidewalk', material=material), 'sidewalks as areas, with material: which streets have none'),
    'streets': (*T('TrnStreets', name='DISPLAYNAM', kind=lambda d: low(d.TYPE_RESOL), lanes=n('NUMLANES'), town='COMMUNITY'), 'centre lines with number of lanes, also for the City of North Vancouver and West Vancouver'),
    'trails': (*T('TrnTrailPublic', name='TRAIL_NAME', kind=kind, use=lambda d: low(d.PRIMARY_US), surface=lambda d: low(d.AM_MATERIA), width=lambda d: num(d, 'AM_SIZE').where(lambda v: v > 0)/100), 'trails and paved paths with surface and width'),
    'bikeways': (*T('TrnBiking', kind=lambda d: low(d.LANETYPE)), 'bike lanes and paths by kind (drop proposed)'), 'kerb_rules': (*T('TrnParkingRestrictions', kind=lambda d: low(d.AM_TYPE_DE)), 'no parking, no stopping, bus zones along the kerb: where no car stands'),
    'rail': (*T('TrnRail'), 'tracks'), 'lifts': (*T('TrnTram', name='LIFT_NAME', kind=kind), 'chair lifts and gondolas'), 'towers': (*T('ElcTransmissionTower', kind=kind), 'power line towers of the North Shore'),
    'creeks': (*T('StmSurfaceChannel', name='CREEK_NAME', kind=kind, flow=lambda d: low(d.CREEK_TYPE), width=lambda d: num(d, 'WET_WIDTH').where(lambda v: v > 0), bank=lambda d: low(d.BANK_SURFA)), 'creeks and ditches as lines, some with width and bank'),
    'rivers': (*T('HydRiver', name='NAME'), 'rivers as areas'), 'lakes': (*T('HydLake', name='NAME', kind=kind), 'lakes and ponds'), 'tidal_flats': (*T('HydTidalFlat', kind=kind), 'mud flats'), 'culverts': (*T('StmCulvert', kind=kind, material=material), 'culverts: where a creek goes under a road'),
    'parks': (*T('PrkPark', name='PARK_NAME', kind=kind), 'parks by kind, natural or kept'), 'playgrounds': (*T('PrkPlayground', kind=kind, surface=material), 'playgrounds and water parks with surface'),
    'fields': (*T('PrkField', surface=kind, lit=yes('LIGHTING')), 'sports fields: grass, gravel or artificial'), 'courts': (*T('PrkSportsSurface', kind=kind, lit=yes('LIGHTING')), 'tennis, basketball and other courts'),
    'backstops': (*T('PrkParkBackstop', material=material), 'baseball backstops'), 'sport_things': (*T('PrkSportAsset', kind=kind, material=material), 'bleachers, dugouts, goal posts'), 'park_things': (*T('PrkRecreationAsset', kind=kind, material=material), 'benches, picnic tables, fountains, bike racks'),
    'park_lights': (*T('PrkParkLighting', kind=kind, material=material, height=n('AM_SIZE')), 'park and sports field lights'), 'boardwalks': (*T('PrkDecking', kind=kind, material=material, width=n('WIDTH')), 'boardwalks and decks as outlines'), 'dog_parks': (*T('PrkDogPark', name='PARK_NAME', surface=material), 'fenced dog parks'),
    'zoning': (*T('RegZoning', kind=kind), 'zoning: RS = houses, RM = apartments, CD = own plan'), 'spot_heights': (*T('ElvSpotHeights', name='NAME', elevation=n('ELEVATION')), 'summits; the scan is better'),
    'landmarks': (*T('EnvNaturalFeatures', name='NAME', kind=kind, elevation=n('ELEVATION')), 'peaks, lookouts, outcrops'),
}
# what the other layers would be good for, and why they are left out
REST = {'BldAddress': "house numbers -> dnv_addresses, on the building's outline", 'BldIntermediate': 'which building stands on which lot; the outlines say the same', 'BldBuildingChurches': 'names of churches; OpenStreetMap has them', 'CadPropertyOwners': 'NOT FETCHED: owners',
        'CadLegalDescription': 'legal texts, not fetched', 'CadBylaws': 'bylaws of lots', 'ElvContours': 'contour lines of 2013 and earlier; the 2022 scan is better, not fetched', 'Cen': 'census tables, not fetched', 'Conduit': 'buried cables, not fetched', 'RodSidewalkCenterline': 'the same as dnv_sidewalks, as lines',
        'CadMonument': 'survey marks', 'CadParcelPoint': 'one point per lot', 'CadDistrictLots': 'district lots', 'San': 'buried sewers', 'Stm': 'buried storm drains and planning areas', 'Wtr': 'buried water mains', 'Reg': 'planning and hazard areas', 'Emg': 'fire zones', 'EnvLanduse': 'park, industrial, developed: coarse land use of the region',
        'EnvDebris': 'hazard areas', 'EnvSoil': 'earthquake site classes', 'EnvSurficial': 'geology', 'Grd': 'map sheet grid', 'HydIsland': 'coast as islands; Overture has it', 'HydOcean': 'the sea; Overture has it', 'Srv': 'garbage days', 'TrnIntersection': 'crossing names', 'TrnSeaBus': 'the SeaBus line', 'Trn': 'route restrictions',
        'Elv': 'terrain grids; the 2022 scan is better, not fetched', 'Ort': 'aerial photos, not fetched'}
def read(layer):
    f = get(f'{SITE}SHP/{layer}_shp.zip', f'dnv/{layer}_shp.zip'); m = next(x for x in zipfile.ZipFile(f).namelist() if x.lower().endswith('.shp')); return gpd.read_file(f'/vsizip/{f}/{m}')
def tidy(d):
    """Empty words become None; geometry flat, valid, shifted."""
    for c in d.columns.drop('geometry'):
        if d[c].dtype == object or pd.api.types.is_string_dtype(d[c]): d[c] = d[c].where(d[c].notna() & ~d[c].astype(str).str.strip().isin(['', '<Null>', 'N/A', 'nan', 'None', 'unknown', 'UNKNOWN']), None)
    g = shapely.force_2d(d.geometry.values); d = d.set_geometry(gpd.GeoSeries(np.where(shapely.get_dimensions(g) == 2, shapely.make_valid(g), g), index=d.index, crs=CRS)); d.geometry = d.geometry.translate(*SHIFT.get('dnv', (0, 0))); return d
def convert(t):
    layer, keep, _ = TABLES[t]; raw = read(layer); raw = raw[raw.geometry.notna() & ~raw.geometry.is_empty]
    d = tidy(gpd.GeoDataFrame(keep(raw), geometry=raw.geometry.values, index=raw.index, crs=CRS)).reset_index(drop=True); d.to_parquet(WORK/f'vec/dnv_{t}.parquet', index=False); print(f'dnv_{t}', len(d), flush=True)
def addresses():
    z = zipfile.ZipFile(get(SITE+'CSV/BldAddress_csv.zip', 'dnv/BldAddress_csv.zip')); a = pd.read_csv(io.BytesIO(z.read('BldAddress/BldAddress.csv')), usecols=['UNIT', 'HOUSE', 'STREET', 'STATUS', 'ASSET_ID'], dtype=str); a = a[a.STATUS == 'ACTIVE']
    b = gpd.read_parquet(WORK/'vec/dnv_buildings.parquet')[['uid', 'geometry']]; m = a.merge(b, left_on='ASSET_ID', right_on='uid')
    d = gpd.GeoDataFrame(dict(civic_number=pd.to_numeric(m.HOUSE, errors='coerce').astype('Int64'), std_street=m.STREET, unit=m.UNIT, building=m.uid), geometry=shapely.point_on_surface(m.geometry.values), crs=CRS)
    d.to_parquet(WORK/'vec/dnv_addresses.parquet', index=False); print('dnv_addresses', len(d), f'of {len(a)} active; {len(a)-len(m)} without a building')
def layers():
    page = get('https://geoweb.dnv.org/data/', 'dnv/page.html').read_text('utf8', 'replace'); h = re.findall(r'href="../../Products/Data/([^"]*)"', page); names = sorted({re.sub(r'_[a-z]+$', '', x.split('/')[1][:-4]) for x in h}); used = {v[0]: (f'dnv_{k}', v[2]) for k, v in TABLES.items()}; out = []
    for x in names:
        f = sorted({y.split('/')[0] for y in h if re.sub(r'_[a-z]+$', '', y.split('/')[1][:-4]) == x}, key=lambda y: (y != 'SHP', y != 'CSV', y)); p = next(y for y in h if y.startswith(f[0]+'/') and re.sub(r'_[a-z]+$', '', y.split('/')[1][:-4]) == x); q = RAW/'dnv'/p.split('/')[1]; rows = '-'
        size = q.stat().st_size if q.exists() else int(urllib.request.urlopen(urllib.request.Request(SITE+p, method='HEAD', headers={'User-Agent': 'city-map-builder'}), timeout=60).headers['Content-Length'])
        if q.exists():
            z = zipfile.ZipFile(q); m = next((y for y in z.namelist() if y.lower().endswith('.dbf')), None); rows = int.from_bytes(z.open(m).read(8)[4:8], 'little') if m else sum(1 for _ in z.open(next(y for y in z.namelist() if y.endswith('.csv'))))-1
        t, why = used.get(x) or ('dnv_addresses' if x == 'BldAddress' else '', next((v for k, v in sorted(REST.items(), key=lambda i: -len(i[0])) if x.startswith(k) or len(k) > 3 and k in x), '')); out.append(f'{x:36}{size/1e6:9.2f} MB {rows:>8} rows  {"/".join(f):28} {t:22} {why}')
    (RAW/'dnv_layers.txt').write_text('Every layer on geoweb.dnv.org/data: size of the zip (shapefile where there is one), rows, formats, our table in data/work/vec, use\n'+'\n'.join(out)+'\n'); print(len(out), 'layers')
if __name__ == '__main__':
    if sys.argv[1:] == ['list']: layers()
    else:
        for t in sys.argv[1:] or TABLES: convert(t)
        if not sys.argv[1:]: addresses()
