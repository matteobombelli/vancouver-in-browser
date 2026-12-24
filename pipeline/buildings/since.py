"""What the records say was built and pulled down since the laser scan of September 2022. renew.py holds that against the scan and changes the outlines.
sites(box): the City's lots (and other towns' lots with new strata titles) where something happened. The building stands if strata titles were registered after the scan, or the tax roll has buildings there worth over half of what
the permit said they would cost, assessed anew. A permit alone never makes a building, only cleared ground, and that only once the old one had its demolition permit.
drawn(box): the buildings on the maps of today, OpenStreetMap's of December 2026 and the towns' own lists (UBC, District of North Vancouver)."""
import json, re, functools, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pipeline.common.grid import WORK, CRS
from pipeline.buildings.shape import biggest
PID, OLD = 31_800_000, '2021-12'          # the first strata title registered after the scan (10 September 2022); a demolition permit younger than this cannot have led to a finished building by then
NOW, DONE, HOUSE, ROLL = 2026.95, '2026-07', '2025-07', 2025.8          # today; a demolition permit older than this has been used, a permit for a house older than this has become one; the state the tax roll describes
WORD = dict(zip('one two three four five six seven eight nine ten eleven twelve'.split(), range(1, 13))); NUM = r'(?<![\d.])(\d+|'+'|'.join(WORD)+')'
FLOORS = re.compile(NUM+r'[\s\-–]*(?:\(\d+\)[\s\-]*)?(?:above.grade )?(?:st[oa]re?y|storeys|stories|storied|level)s?\b(?! (?:of )?(?:under|below|parking|parkade|townho|p[1-9]\b))')
HOMES = re.compile(r'(\d{1,3})[\s\-]*(?:new |secured |total |market |social |strata |rental |residential |dwelling |housing |multiple |purpose.built |condo |apartment |stratified |affordable |non-market )*(?:units?|suites|dus?\b)')

@functools.lru_cache(16)
def table(name): return gpd.read_parquet(WORK/'vec'/f'{name}.parquet')
def near(name, box): g = table(name); return g.iloc[np.sort(g.sindex.query(box, predicate='intersects'))]
def text(s): return re.sub(r'\s+', ' ', s.lower())
def floors(s): v = [n for x in FLOORS.findall(text(s))+re.findall(r'\bl(?:evels? )?([1-5]\d)\b', text(s)) if (n := WORD.get(x) or int(x)) < 66]; return max(v, default=np.nan)
def homes(s): v = [int(x) for x in HOMES.findall(text(s))]; return max(v, default=0) or np.nan
def low(s):
    """One of the City's ordinary houses, by the text of its permit: 'house', 'lane' (a second small one behind it) or ''."""
    s = text(s); m = re.search(r'laneway|infill|one.?family|single.?(family|detached)|two.?family|duplex|triplex|fourplex|multiplex', s)          # what it names first is what it is for
    return 'lane' if m and m[0] in ('laneway', 'infill') else 'house' if (m or 'low density housing' in s) and not re.search(r'apartment|mixed.use|multiple dwelling building with [1-9]\d', s) else ''

def lots(box):
    """Every lot: its addresses, worth of the buildings on it (`fresh`: the roll gives no year for them) and its new strata titles. Lots one above the other (air space, strata) are one."""
    c = near('city_parcels_info', box); t = titles().reindex(c.tax_coord); g = pd.DataFrame(dict(id='c'+c.tax_coord.astype(str).values, at=(c.civic_number.astype(str)+' '+c.streetname.astype(str)).values, worth=t.worth.fillna(0).values, fresh=t.fresh.fillna(0).values, titles=t.titles.fillna(0).values, geometry=c.geometry.values))
    p = near('parcels', box); s = p['class'].eq('Building Strata').values & (p.since.fillna(0) > 2022).values; q = pd.DataFrame(dict(id='p'+p.id.astype(str).values, at='', worth=0., fresh=0., titles=np.where(s, p.units, 0).astype(float), geometry=p.geometry.values)); g = pd.concat([x for x in (g, q) if len(x)] or [g], ignore_index=True)
    G = g.geometry.values; i, j = shapely.STRtree(G).query(G, 'intersects'); a = shapely.area(G); both = shapely.area(shapely.intersection(G[i], G[j])); m = both > .9*np.maximum(a[i], a[j]); g['k'] = connected_components(coo_matrix((np.ones(m.sum()), (i[m], j[m])), (len(G), len(G))))[1]; g = g.groupby('k', sort=False).agg(id=('id', 'first'), at=('at', list), worth=('worth', 'sum'), fresh=('fresh', 'sum'), titles=('titles', 'sum'), geometry=('geometry', 'first')).reset_index(drop=True); g['fresh'] = g.fresh > .5*g.worth; return gpd.GeoDataFrame(g, geometry='geometry', crs=CRS)

@functools.lru_cache(1)
def titles():
    t = pd.read_parquet(WORK/'vec/city_property_tax_report.parquet'); new = t.year_built.isna(); pid = pd.to_numeric(t.pid.str.replace('-', ''), errors='coerce'); w = t.current_improvement_value.fillna(0)
    return pd.DataFrame(dict(k=t.land_coordinate, worth=w, fresh=w.where(new, 0), titles=(new & t.legal_type.eq('STRATA') & (pid > PID)).astype(float))).groupby('k').sum()

def permits(box, L):
    """The City's permits since 2018 for new buildings and demolition on these lots: by address where a lot has it, else by place."""
    p = table('city_issued_building_permits'); p = p[(p.issuedate > '2018') & p.typeofwork.str.contains('New Build|Demol')]; k = L['at'].explode(); k = pd.Series(k.index, index=k.values); k = k[~k.index.duplicated()]
    a = p.address.str.split(',').str[0].str.replace(r' #.*', '', regex=True).str.replace('AVENUE', 'AV').str.replace('STREET', 'ST'); lot = k.reindex(a).to_numpy(float, copy=True); G = p.geometry.values; q = np.flatnonzero(np.isnan(lot) & ~shapely.is_missing(G)); q = q[shapely.intersects(G[q], box)]
    if len(q) and len(L): i, j = shapely.STRtree(L.geometry.values).query_nearest(G[q], max_distance=6, all_matches=False); lot[q[i]] = j
    p = p.assign(lot=lot, text=p.projectdescription.fillna(''))[~np.isnan(lot)]; p = p[~p.text.str.contains('withdraw|cancelled', case=False) & ~(p.typeofwork.str.contains('Demol') & p.text.str.contains(r'retain(?:ing)? the (?:existing|front)|partial(?:ly)? demoli|corner of th|\bblocks? [a-d]\b|demolish(?:ing)?(?: to grade)?(?: the| this| an?)?(?: existing)?(?: detached)? (?:garage|accessory|shed|carport|pool|trailer)', case=False))]; p['lot'] = p.lot.astype(int); return p

def sites(box):
    """-> the lots where the records say something happened: state `new` (the building stands), `site` (the old one is gone, no new one yet) or ''; floors, homes, house (an ordinary one or a duplex), pulled (date of the last demolition permit), felled (floors of what it was for), why, geometry."""
    L = lots(box); p = permits(box, L); d = p[p.typeofwork.str.contains('Demol')]; d = d.assign(high=d.text.map(floors)).groupby('lot').agg(pulled=('issuedate', 'max'), felled=('high', 'max')); n = p[p.typeofwork.eq('New Building')]; n = n.assign(low=n.text.map(low), floors=[min(f, 3) if q == 'house' else f for f, q in zip(n.text.map(floors), n.text.map(low))], homes=n.text.map(homes)); n = n[n.low != 'lane'].assign(projectvalue=n.projectvalue.fillna(0)).sort_values('projectvalue')
    big = n[n.projectvalue >= .3*n.groupby('lot').projectvalue.transform('max')].groupby('lot').agg(value=('projectvalue', 'max'), first=('issuedate', 'min'), last=('issuedate', 'max'), low=('low', 'last'), floors=('floors', 'last'), top=('floors', 'max'), homes=('homes', 'last'), address=('address', 'last'), text=('text', 'last')); L = L.join(big).join(d); L = L.astype(dict.fromkeys(['value', 'floors', 'top', 'homes', 'felled'], float))          # an empty table has no types
    L['floors'] = L.floors.fillna(L.top); L['homes'] = L.homes.fillna(L.titles.where(L.titles > 2)); L['gone'] = (L.pulled > OLD) & (L.pulled < DONE); L['share'] = share = L.worth/L.value.where(L.value != 0, 1300*L.floors*L.area); L['house'] = L.low.eq('house') & (L.value < 8e6) & ~(L.floors > 3); need = np.ceil(L.homes*88/(.5*L.area)).clip(3, 45); L['floors'] = L.floors.fillna(need.where(L.titles > 2))
    paid = ~(L.value > 0) & L.gone & (L.pulled < '2025-03') & (L.worth > np.where(L.floors > 3, 650*L.floors, 800)*L.area)          # no permit says what it should cost: after the old one went, all that the roll finds is new
    L.loc[paid & (L.area < 900) & ~(L.titles > 3) & ~(L.floors > 3), 'house'] = True; L['floors'] = L.floors.fillna(pd.Series(np.where(L.house, 2., 3.), L.index).where(paid)); stands = paid | (L.titles > 2) | (L.value > 0) & ~L.house & (share > .55) & (L.fresh | L.pulled.notna()) | L.house & L.gone & (L['last'] < HOUSE) & (L.worth > .25*L.value)
    L['gone'] &= ~stands | L.house | (L.pulled < '2025-10'); L['state'] = np.where(stands, 'new', np.where(L.gone, 'site', '')); L['why'] = [', '.join(x for x in (f'permit {str(r.last)[:7]} for {r.value/1e6:.1f} M$' if r.value > 0 else '', f'{r.floors:.0f} floors' if r.floors > 0 else '', f'{r.homes:.0f} homes' if r.homes > 0 else '', f'demolition {r.pulled[:7]}' if isinstance(r.pulled, str) else '', f'{r.titles:.0f} new titles' if r.titles > 0 else '', f'buildings worth {r.worth/1e6:.1f} M$' if r.worth > 0 and r.value > 0 else '') if x) for r in L.itertuples()]
    return L[(L.state != '') | L.value.notna()].reset_index(drop=True)

OFFICE = ('office', 'hospital', 'university', 'school', 'college', 'commercial', 'industrial', 'public', 'civic', 'government', 'train_station', 'fire_station', 'warehouse', 'sports_centre', 'library')
def metres(floors, cls): return floors*(3.9 if cls in OFFICE else 3.)+(1.6 if floors > 3 else .6)

def drawn(box):
    """The buildings on the maps of today: OpenStreetMap's, and the towns' own with their year. `frame`: under construction; `dug`: no kind given, on a construction site; `made`: about when it was mapped."""
    o = near('osm_buildings', box); o = o[~o.is_underground.fillna(False).astype(bool) & o.min_height.isna() & o.min_floor.isna()]; G = np.array([biggest(shapely.make_valid(g)) for g in o.geometry], object); old = o.src.ne('OpenStreetMap').values
    c = gpd.GeoDataFrame(dict(id=o.id.values, name=o['name'].values, source='osm', height=o.height.values, floors=o.num_floors.values, cls=o['class'].fillna(o.subtype).values, built=np.nan, old=old, frame=False, dug=False, made=''), geometry=G, crs=CRS); c = c[~c.geometry.is_empty].reset_index(drop=True)
    n = near('osm_names', box); n = n[n.id.str[0].isin(['w', 'r']) & n.tags.str.contains('"building"') & (n.area > 20)]; i, j = shapely.STRtree(n.geometry.values).query(c.geometry.values, 'intersects'); g, h = c.geometry.values[i], n.geometry.values[j]; k = shapely.area(shapely.intersection(g, h)) > .8*np.maximum(shapely.area(g), shapely.area(h)); i, j = i[k], j[k]; told = c.index[i]
    tags = [json.loads(x) for x in n.tags.values[j]]; c.loc[i, 'frame'] = [t['building'] == 'construction' or t.get('construction') == 'yes' for t in tags]; c.loc[i, 'cls'] = [t['construction'] if t['building'] == 'construction' and t.get('construction') not in (None, 'yes') else k for t, k in zip(tags, c.cls[i])]; c.loc[i, 'made'] = [f'{2022.7+(int(x[1:])/1e6-1094)/112:.1f}' if x[0] == 'w' else '' for x in n.id.values[j]]; fl = pd.Series([pd.to_numeric(t.get('building:levels'), errors='coerce') for t in tags], i, dtype=float); c['floors'] = c.floors.fillna(fl[~fl.index.duplicated()])
    u = near('osm_land_use', box); u = u[u['class'].eq('construction')]; i = np.unique(shapely.STRtree(u.geometry.values).query(c.geometry.representative_point().values, 'within')[0]); c.loc[i, 'dug'] = c.cls[i].isna() & ~c.index.isin(told)[i]
    out = [c]
    for t, new in (('dnv', lambda g: g.built > 2022), ('ubc', lambda g: (g.built > 2022) | g.status.eq('UnderConstruction') & ~(g.built < 2022))):
        g = near(f'{t}_buildings', box); g = g[new(g).fillna(False).astype(bool)]; kind = (g.subtype.fillna('') if t == 'dnv' else g.form.fillna('')).str.lower()
        if len(g): out.append(gpd.GeoDataFrame(dict(id=[f'{t}:{x}' for x in g.uid], name=g['name'].values, source=t, height=np.nan if t == 'dnv' else g.height.astype(float).values, floors=g.floors.astype(float).values, cls=np.where(kind.str.contains('apart|apt'), 'apartments', np.where(kind.str.contains('town'), 'terrace', np.where(kind.str.contains('detached|cabin|coach'), 'detached', 'public'))), built=g.built.astype(float).fillna(2026).values, old=False, frame=False if t == 'dnv' else g.status.eq('UnderConstruction').values, dug=False, made=''), geometry=[biggest(shapely.make_valid(x)) for x in g.geometry], crs=CRS))
    g = near('by_buildings', box); g = g[g.late & g.cls.notna()]          # Burnaby: outlines drawn after its first survey; most of them the scan has too
    if len(g): out.append(gpd.GeoDataFrame(dict(id=['by:'+x for x in g.uid], name=None, source='by', height=g.height.round(1).values, floors=np.nan, cls=g.cls.values, built=2023., old=False, frame=False, dug=False, made=''), geometry=[biggest(shapely.make_valid(x)) for x in g.geometry], crs=CRS))
    return pd.concat(out, ignore_index=True)
