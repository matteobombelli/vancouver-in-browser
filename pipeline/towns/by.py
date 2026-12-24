"""City of Burnaby open data (gis.burnaby.ca, Open Government Licence - Burnaby) -> data/work/vec/by_*.parquet, EPSG:26910, shifted.
usage: python -m pipeline.towns.by [table ...]      Pages are kept in data/work/D1/by; delete them to ask again.
Only what the pipeline uses, in the columns of the matching city_* or dnv_* table. Names of people are never fetched or kept: no licence holder, no licence of a home business, a rented house or a tradesman, no trade name that is
somebody's own name, no name of a heritage house. The pages of the licences are deleted once read."""
import json, re, sys, time, urllib.parse, geopandas as gpd, numpy as np, pandas as pd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK
from pipeline.names.text import clean, licence_kind, personal, street
from pipeline.towns.get import RAW, get
SITE, PAGE = 'https://gis.burnaby.ca/arcgis/rest/services/OpenData/OpenData{}/MapServer/{}/', 2000
low = lambda s: s.str.strip().str.lower().replace('', None)
num = lambda s: pd.to_numeric(s, errors='coerce').astype(float)

def read(layer, fields='', where='1=1'):
    """All rows of a layer, e.g. '5/2', as Burnaby has them. Stops if a page is short of rows: the licences are emptied and filled again every evening."""
    a, b = layer.split('/'); ask = lambda **k: SITE.format(a, b)+'query?'+urllib.parse.urlencode(dict(where=where, f='json') | k); files = []
    n = json.loads(get(ask(returnCountOnly='true'), f'by/{a}_{b}_count.json').read_text())['count']
    for i in range(max(-(-n//PAGE), 1)):
        f = f'by/{a}_{b}_{i}.json'; new = not (RAW/f).exists(); files.append(get(ask(outFields=','.join(['OBJECTID', *fields.split()]), outSR=CRS, orderByFields='OBJECTID', resultOffset=i*PAGE, resultRecordCount=PAGE), f)); time.sleep(.3*new)
    d = pd.concat([gpd.read_file(f) for f in files], ignore_index=True)
    if len(d) != n: [f.unlink() for f in [*files, RAW/f'by/{a}_{b}_count.json']]; sys.exit(f'{layer}: {len(d)} rows of {n}; ask again later')
    return d[d.geometry.notna() & ~d.geometry.is_empty].set_crs(CRS, allow_override=True).reset_index(drop=True)
def save(table, d, /, **cols):
    """New columns only; geometry flat, valid, shifted."""
    s = SHIFT['by']; g = shapely.force_2d(d.geometry.values); g = np.where(shapely.get_dimensions(g) == 2, shapely.make_valid(g), g); out = gpd.GeoDataFrame(cols, geometry=shapely.transform(g, lambda x: x+s), index=d.index, crs=CRS)
    out.to_parquet(WORK/f'vec/by_{table}.parquet', index=False, write_covering_bbox=True); print(f'by_{table}', len(out), flush=True); return out

WORDS = dict(AV='AVENUE', BV='BOULEVARD', CI='CIRCLE', CL='CLOSE', CR='CRESCENT', CRK='CREEK', CT='COURT', DR='DRIVE', DV='DIVERSION', GR='GROVE', GT='GATE', HY='HIGHWAY', INL='INLET', LN='LANE', MS='MEWS', PK='PARK', PL='PLACE', PR='PROMENADE', PY='PARKWAY', RD='ROAD', RI='RISE', ST='STREET', TE='TERRACE', WK='WALK', WY='WAY', XG='CROSSING', CIR='CIRCLE', CROSS='CROSSING', PKY='PARKWAY', PROM='PROMENADE', TERR='TERRACE')
NTH = {w: f"{i}{'th' if i in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}".upper() for i, w in enumerate('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH _ ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH TWENTY-FIRST'.split(), 1)}
def spell(s):
    """'GILMORE AV N', 'TWELFTH AV' -> 'N GILMORE AV', '12TH AV': as pipeline.names.text.street spells what OpenStreetMap has. (Tenth Avenue is written out there.)"""
    w = [NTH.get(x, x) for x in str(s or '').upper().split()]
    if len(w) > 2 and w[-1] == 'N': w = ['NORTH', *w[:-1]]
    return street(' '.join([*w[:-1], WORDS.get(w[-1], w[-1])] if len(w) > 1 else w))

def buildings():
    """Outlines with use, class and height. `height`: top of the roof over the ground (within 0.4 m of the scan for half of them). `late`: drawn after the City's first survey, which had measured every building there was: together with bare ground in
    the scan, a building of 2023 or later. `built`: no year is on record, only between which surveys a building came: 2016 (between the first and 2018) or 2022 (after 2018); the heritage list's houses are the oldest, 1915."""
    d = read('4/18', 'BUILDING_USE HEIGHT HEIGHT_2018 NOTES'); d = d[d.area > 6].reset_index(drop=True); a, h, use, note = d.area, num(d.HEIGHT_2018), low(d.BUILDING_USE).fillna(''), d.NOTES.fillna(''); h = h.where(h > 1.5); d['OBJECTID'] = d.OBJECTID.astype(str)
    z = read('1/8', 'ZONECODE'); i, j = shapely.STRtree(z.geometry.values).query(shapely.point_on_surface(d.geometry.values), predicate='within'); one = pd.Series(np.isin(z.ZONECODE.values[j], ['R1', 'A1']), i).groupby(level=0).any().reindex(d.index, fill_value=False)
    home = use.str.contains('resid'); shed = (a < 62) | (a < 95) & (h <= 4.5); r = np.array([sorted(np.hypot(*np.diff(shapely.get_coordinates(g)[:3], axis=0).T)) for g in shapely.minimum_rotated_rectangle(d.geometry.values)]); row = r[:, 1] > 1.7*r[:, 0]
    cls = np.select([home & shed, home & one & (a < 450) & ~(h > 13.5), home & ~one & ~(h > 13) & (a > 130) & (a < 1100) & row, home & ~one & ~(h > 9.5) & (a < 230), home, use.eq('agriculture'), use.str.contains('industrial'), use.str.contains('commercial'), use.eq('public school'), use.eq('emergency'), shed, use.str.contains('public|institution|civic|recreation')],
                    ['garage', 'detached', 'terrace', 'detached', 'apartments', 'shed', 'industrial', 'commercial', 'school', 'fire_station', 'shed', 'public'], None)
    late = d.HEIGHT.isna() & ~note.str.contains('2020|2021|McElh'); old = read('1/2', 'STATUS BYLAW_HIST'); old = old[~old.STATUS.eq('DEMOLISHED') & old.BYLAW_HIST.str.contains('HOUSE|RESID|COTTAGE|MANSION')]; k = np.zeros(len(d), bool); k[shapely.STRtree(d.geometry.values).query_nearest(old.geometry.values, max_distance=8, all_matches=False)[1]] = True
    built = np.select([k & ~home.eq(False), late & num(d.HEIGHT_2018).isna(), d.HEIGHT.isna() & (h > 0) & ~note.str.contains('McElh')], [1915, 2022, 2016], -1); keep = ~use.eq('parking lot')
    save('buildings', d[keep], uid=d.OBJECTID[keep], use=use[keep], cls=pd.Series(cls, d.index)[keep], height=h[keep], late=late[keep], built=pd.Series(built, d.index).where(lambda v: v > 0).astype('Int16')[keep])

def addresses():
    """The City writes a number on each lot; here it stands in the building it means: the one under the number, or the biggest on that lot. The street is the lot's.
    A lot with a mall or a row of offices has more numbers than that: those come from the licences of the businesses there, which say where they are (run `licences` first)."""
    p = read('4/2', 'ADDRESS'); c = read('4/7', 'ST_NMBR ST_NAME ST_TYPE ST_SFX'); b = read('4/18', 'BUILDING_USE HEIGHT HEIGHT_2018 NOTES'); b = b[b.area > 6].reset_index(drop=True); c['st'] = [spell(' '.join(x for x in v if isinstance(x, str))) for v in zip(c.ST_NAME, c.ST_TYPE, c.ST_SFX)]; c = c[c.st.ne('')].reset_index(drop=True)
    G, L = shapely.make_valid(b.geometry.values), shapely.make_valid(c.geometry.values); A = shapely.area(G); n = lambda s: pd.to_numeric(s.astype(str).str.extract(r'^(\d+)')[0]); i, j = shapely.STRtree(L).query(p.geometry.values, predicate='within')
    d = pd.DataFrame(dict(num=n(p.ADDRESS).to_numpy()[i], lot=j, geometry=p.geometry.values[i])).drop_duplicates(['num', 'lot']); have = set(d.lot); d = pd.concat([d, pd.DataFrame(dict(num=n(c.ST_NMBR), lot=c.index, geometry=shapely.point_on_surface(L)))[lambda t: ~t.lot.isin(have)]]).dropna(subset='num').reset_index(drop=True)
    i, j = shapely.STRtree(G).query(L); a = shapely.area(shapely.intersection(L[i], G[j])); k = a > .5*A[j]; t = pd.DataFrame(dict(lot=i[k], b=j[k], a=a[k])).sort_values('a').drop_duplicates('lot', keep='last').set_index('lot').b; big = t.reindex(d.lot).to_numpy()
    own = np.full(len(d), np.nan); i, j = shapely.STRtree(G).query(d.geometry.values, predicate='within'); own[i] = j; size = lambda q: np.where(np.isnan(q), 0, A[np.nan_to_num(q).astype(int)]); use = np.where((size(own) > 95) | (size(own) >= .6*size(big)) & (size(own) > 0), own, big); k = ~np.isnan(use); w = use[k].astype(int); at = np.where(w == own[k], d.geometry.values[k], shapely.point_on_surface(G[w]))
    d = gpd.GeoDataFrame(dict(num=d.num.to_numpy()[k].astype('int64'), st=c.st.to_numpy()[d.lot[k]], b=w), geometry=at, crs=CRS); s = SHIFT['by']; l = gpd.read_parquet(WORK/'vec/by_licences.parquet'); l = gpd.GeoDataFrame(dict(num=n(l.house), st=l.street), geometry=l.translate(-s[0], -s[1])).dropna(subset='num').drop_duplicates(['num', 'st'])
    l = l[~pd.MultiIndex.from_frame(l[['num', 'st']]).isin(pd.MultiIndex.from_frame(d[['num', 'st']]))].reset_index(drop=True); i, j = shapely.STRtree(G[A > 60]).query_nearest(l.geometry.values, max_distance=12, all_matches=False); l = l.iloc[i].assign(b=np.flatnonzero(A > 60)[j]); g = l.geometry.values; l = l.set_geometry(np.where(shapely.within(g, G[l.b]), g, shapely.point_on_surface(G[l.b])), crs=CRS)
    print(f'   {(~k).sum()} of {len(k)} numbers are on lots without a building; {len(l)} more from the licences'); d = pd.concat([d, l.astype({'num': 'int64'})], ignore_index=True); save('addresses', d, civic_number=d.num, std_street=d.st, unit=None, building=b.OBJECTID.astype(str).to_numpy()[d.b])

PRIVATE = ['HOME-BASED', 'HOUSE RENTAL', 'SHORT TERM', 'MISCELLANEOUS RES', 'CONTRACTOR', 'INTER-MUNICIPAL', 'MOBILE', 'PASSENGER', 'PEDDLER']          # never fetched: people at home, or on the road
# the types that mean a place of business -> the City of Vancouver's word for it, which pipeline.names.text knows
TYPES = {'RESTAURANT - TAKE OUT': 'Limited Service Food Establishment', 'RESTAURANT': 'Restaurant', 'LIQUOR ESTABLISHMENT - BEER & WINE STORE': 'Liquor Retail Store', 'LIQUOR ESTABLISHMENT': 'Liquor Establishment', 'BEER & WINE MAKING': 'Retail Dealer', 'RETAIL TRADER - FOOD': 'Retail Dealer - Food', 'RETAIL TRADER': 'Retail Dealer',
         'RETAIL SALE, RENTAL': 'Rental Services', 'CANNABIS': 'Retail Dealer - Cannabis', 'SECOND HAND DEALER': 'Retail Dealer - Used Goods', 'PAWNBROKER': 'Retail Dealer - Used Goods', 'NURSERY': 'Retail Dealer', 'LUMBER YARD': 'Retail Dealer', 'PERSONAL SERVICE ESTABLISHMENT': 'Beauty Services', 'TAILOR': 'General Repair and Maintenance', 'SHOE REPAIRER': 'General Repair and Maintenance',
         'LAUNDR': 'Laundry Services', 'HEALTH SERVICES - LABORATORY': 'Laboratory Services', 'HEALTH SERVICES': 'Health Care Professionals and Services', 'VETERINARIAN': 'Animal Services', 'ANIMAL SERVICES': 'Animal Services', 'BANK': 'Financial Institution', 'CREDIT UNION': 'Financial Institution', 'FINANCIAL SERVICES': 'Financial Services', 'OFFICE - GENERAL': 'Consulting and Management Services',
         'OFFICE - ACCOUNTANT': 'Financial Services', 'OFFICE - ENGINEER': 'Consulting and Management Services', 'OFFICE - ARCHITECT': 'Consulting and Management Services', 'OFFICE - BARRISTER': 'Legal Services', 'REAL ESTATE OR INSURANCE OFFICE': 'Real Estate Services', 'TRAVEL AGENT': 'Tourism Services', 'COMPUTER SERVICES': 'Information Communication Technology', 'RESEARCH/DEVELOPMENT': 'Information Communication Technology',
         'AUTO REPAIR SHOP': 'Vehicle Repair Detailing and Washing Services', 'AUTO BODY REPAIR': 'Vehicle Repair Detailing and Washing Services', 'CAR WASH': 'Vehicle Repair Detailing and Washing Services', 'CAR DEALER': 'Vehicle Dealer', 'CAR/TRUCK RENTAL': 'Vehicle Dealer', 'GAS SERVICE STATION': 'Gas Station', 'HOTEL': 'Hotel or Motel', 'EXERCISE STUDIO': 'Fitness Centre',
         'THEATRE': 'Theatre', 'BOWLING ALLEY': 'Entertainment Facility', 'ARCADE': 'Entertainment Facility', 'POOL HALL': 'Entertainment Facility', 'PRIVATE SCHOOL': 'Private School or College', 'PERSONAL CARE FACILITY - (DAYCARE': 'Private School or College', 'NOT FOR PROFIT': 'Association or Society', 'PRINTER': 'Printing Imaging and Photo Services', 'PHOTOGRAPHER - STUDIO': 'Photography Production and Rehearsal Studio',
         'TV, RADIO': 'Photography Production and Rehearsal Studio', 'MANUFACTURER': 'Non-Food Manufacturer Assembler and Processor', 'WHOLESALER': 'Wholesale Dealer - Non-Food', 'WAREHOUSE': 'Warehouse Operator - Non-Food', 'APARTMENT - PER DWELLING UNIT': 'Long-term Rental'}
HOUSE = re.compile(r'\b(Court|Manor|Apartments?|Apts|Towers?|Place|Villa|Lodge|Arms|Gardens|Terrace|Mansions?|Hall)\b')          # flats with a name of their own; any other name is the owner's
def licences():
    d = read('1/17', 'TRADE_NAME LICENCE_TYPE_NAME UNIT HOUSE STREET', "LICENCE_STATUS='APPROVED' AND "+' AND '.join(f"LICENCE_TYPE_NAME NOT LIKE '{t}%'" for t in PRIVATE)); n = [len(d)]
    d['what'] = [next((v for k, v in TYPES.items() if t.startswith(k)), None) for t in d.LICENCE_TYPE_NAME]; d = d[d.what.notna() & ~d.STREET.fillna('').str.contains('NON RESIDENT|UNKNOWN')]; n.append(len(d)); name = d.TRADE_NAME.map(clean)
    own = [personal(c, licence_kind(t)[2] if t != 'Long-term Rental' else False) or bool(re.match(r"[\w’\-]+, [\w .’\-]+$", c)) or t == 'Long-term Rental' and not HOUSE.search(c) for c, t in zip(name, d.what)]; d = d[name.ne('') & ~np.array(own, bool)].drop_duplicates(['TRADE_NAME', 'what', 'HOUSE', 'STREET', 'UNIT']).reset_index(drop=True); n.append(len(d))
    save('licences', d, businesstradename=d.TRADE_NAME.str.strip(), businesstype=d.what, businesssubtype=d.LICENCE_TYPE_NAME.str.capitalize(), unit=low(d.UNIT).str.upper(), house=d.HOUSE, street=d.STREET.map(spell)); print('   places of business, with a name that is nobody\'s own:', n); [f.unlink() for f in (RAW/'by').glob('1_17_*.json')]

HANGS, LOW = ['LSPP', 'OH', 'OHS', 'LSOH', 'LSOHS'], ['LSPD']
def poles():
    d = read('5/2', 'UNITTYPE OWN'); d = d[~d.OWN.isin(['VAN', 'COQ'])].reset_index(drop=True)          # Vancouver's own lamps along Boundary Road are in its list
    save('light_poles', d, kind=np.where(d.UNITTYPE.isin(HANGS), 'hydro', np.where(d.UNITTYPE.eq('LSTS'), 'signal', 'standard')), style=np.where(d.UNITTYPE.isin(LOW), 'pedestrian', None), height=np.nan)
def iron():
    d = read('5/1', 'SERVSTAT'); save('signals', d[d.SERVSTAT.eq('I')]); save('boxes', read('5/21')); save('panels', read('5/19')); a, b = read('2/5'), read('2/4'); d = pd.concat([a.assign(kind='public'), b.assign(kind='private')], ignore_index=True); save('hydrants', d, kind=d.kind); save('basins', read('2/19'))
    d = pd.concat([read(l, 'FCODE').assign(what=t) for l, t in (('2/9', 'Sanitary'), ('2/17', 'Storm'), ('2/13', 'Combined'))], ignore_index=True); d = d[num(d.FCODE).isin([34, 41])]; save('manholes', d, type=d.what); d = read('2/1', 'TYPE'); save('fountains', d[d.TYPE.isin(['DF', 'DDF', 'BF'])])          # 34 sanitary, 41 storm: the others are caps, outfalls, joints
def land():
    d = read('5/8', 'STREETNAMEC STREETCLASS_desc NOLANES SURFWID SERVSTAT'); d = d[d.SERVSTAT.fillna('I').eq('I')]; w, n = num(d.SURFWID), num(d.NOLANES); save('streets', d, name=d.STREETNAMEC.map(spell), kind=low(d.STREETCLASS_desc), lanes=n.where(n > 0), width=w.where(w > 3))
    d = read('5/14', 'PATHNAME TRAILCLASS SURFACE MATERIAL WIDTH SERVSTAT'); d = d[~d.SERVSTAT.eq('DRMV') & ~d.TRAILCLASS.fillna('').str.contains('Bridge')]; s = d.SURFACE.fillna(d.MATERIAL).fillna('').str[0]; save('trails', d, name=d.PATHNAME, kind=np.where(d.TRAILCLASS.isin(['Trail', 'Park Trail']), 'trail', 'pathway'), surface=s.map(dict(A='asphalt', C='concrete', P='paving stones', G='gravel')), width=num(d.WIDTH))
    d = read('5/15', 'TYPE'); d = d[d.TYPE.notna()]; save('bikeways', d, bikeway_type=np.where(d.TYPE.isin(['BIKE LANE', 'SHOULDER BIKE LANE']), 'Painted Lanes', 'Shared'), status='Active'); d = read('1/8', 'ZONECODE'); save('zoning', d, kind=d.ZONECODE.str.strip().str.upper())
    d = read('1/6', 'NAME CLASSIFICATION'); save('parks', d, name=d.NAME, kind=d.CLASSIFICATION.map(dict(MAJ='major', DIS='district', NEI='neighbourhood', GC='golf course'))); d = read('1/1', 'PLACETYPE FCODE DESCRIPTION'); save('places', d, name=d.DESCRIPTION.str.strip(), kind=num(d.FCODE).astype('Int64')); d = read('3/4'); save('creeks', d, width=np.nan); save('boundary', read('3/12'))
ALL = dict(buildings=buildings, licences=licences, addresses=addresses, poles=poles, iron=iron, land=land)
if __name__ == '__main__':
    for t in sys.argv[1:] or ALL: ALL[t]()
