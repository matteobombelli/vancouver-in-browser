"""Street, trail, park and neighbourhood names of the whole region, for the HUD: viewer/public/tiles/places/places.bin
   python -m pipeline.places.build        once, after a change of the vector tables; half a minute

Layout: u32 header length, header JSON {names, trails, areas, parks, lineWords, junctions} (space-padded to even), then int16:
lines as [name, n, x,z * n], then junctions as [x, z, nameA, nameB]. x,z are world metres. names[trails:] are footpaths, bike paths and trails.
areas and parks are [name, ring of x,z]; the first one that holds a point counts, and parks come before areas.
Neighbourhoods: Vancouver's local areas, the District of North Vancouver's and UBC's own maps. The City of North Vancouver, Richmond and West Vancouver publish
none as open data: there every spot belongs to the nearest of the places in SEEDS, so the borders between those are a guess."""
import json, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
from ..common.grid import WORK, OUT, ORIGIN, CRS, SRC, parse
from ..common.region import region

SUFFIX = {'AV': 'Ave'}
SHORT = {'Street': 'St', 'Avenue': 'Ave', 'West': 'W', 'East': 'E', 'North': 'N', 'South': 'S', 'Northwest': 'NW', 'Southwest': 'SW', 'Southeast': 'SE'}      # as Vancouver's own names are written
SEEDS = {'CNV': {'Lower Lonsdale': (494350, 5462150), 'Central Lonsdale': (494745, 5463350), 'Westview': (493510, 5464050), 'Hamilton': (493250, 5463350), 'Mahon': (494050, 5463300), 'Grand Boulevard': (495700, 5463250), 'Cedar Village': (496350, 5463400),
                 'Tempe': (495700, 5464250), 'Moodyville': (495700, 5461700), 'Cloverley': (496250, 5462250), 'Harbourside': (493200, 5462350)},
         'DWV': {'Park Royal': (490250, 5463750), 'Ambleside': (488900, 5463700), 'Cedardale': (490300, 5464700), 'British Properties': (490300, 5466200)},
         'CR': {'City Centre': (490030, 5446900), 'Brighouse': (490000, 5446000), 'Aberdeen': (490100, 5447800), 'Capstan': (490400, 5448450), 'Bridgeport': (491500, 5448800), 'Oval Village': (489050, 5446850), 'Thompson': (487300, 5446000), 'Seafair': (487300, 5444600),
                'Blundell': (488900, 5444900), 'Broadmoor': (490500, 5443900), 'McLennan': (491700, 5445700), 'West Cambie': (492300, 5447700), 'East Cambie': (494000, 5447600), 'Shellmont': (492800, 5443700), 'East Richmond': (495500, 5446000)}}
JOINED = {'VALLEY CENTRE': 'Lynn Valley', 'CENTRAL LYNN': 'Lynn Valley', 'KIRKSTONE': 'Lynn Valley', 'HIGHLANDS': 'Edgemont', 'LYNNMOUR NORTH': 'Lynnmour', 'LYNNMOUR SOUTH': 'Lynnmour', 'RIVERSIDE EAST': 'Riverside', 'RIVERSIDE WEST': 'Riverside',      # as people call them
          'UPPER WEST LYNN': 'West Lynn', 'LOWER WEST LYNN': 'West Lynn', 'WEST LYNN TERRACE': 'West Lynn', 'NORWOOD QUEENS': 'Norwood Queens', 'Wesbrook Place': 'Wesbrook Village', 'Acadia Future': 'Acadia', 'Acadia East': 'Acadia'}
vec = lambda n, **k: gpd.read_parquet(WORK/f'vec/{n}.parquet', **k)
flat = lambda g: shapely.union_all(g.geometry.values if hasattr(g, 'geometry') else g)

def pretty(s):
    def word(w):
        if w in ('N', 'S', 'E', 'W', 'NE', 'NW', 'SE', 'SW'): return w
        if re.match(r'\d', w): return w.lower()
        if w.startswith('MC') and len(w) > 2: return 'Mc' + w[2:].capitalize()
        return SUFFIX.get(w, '-'.join(map(str.capitalize, w.split('-'))))
    return ' '.join(map(word, s.split()))

def road(s):
    """OSM's 'East 2nd Street' and 'Number 3 Road' as the City would write them."""
    w = re.sub(r'\s*\((NB|SB|EB|WB|HOV|Bus)[^)]*\)', '', re.sub(r'^Number (\d+) Road', r'No. \1 Road', s)).split()
    return ' '.join(SHORT.get(x, x) if i in (0, len(w)-1) and not (i == 0 and len(w) < 3) else x for i, x in enumerate(w))

PATHLIKE = re.compile(r"\b(Trails?|Walk(way)?|Path(way)?|Seawall|Greenway|Seaside|Mall|Loop|Link|Bridge|Parkway|Promenade|Pier|Plaza|Boardwalk|Steps|Bikeway|Cycleway)\b", re.I)
def trail(s):
    """A path's plain name; '' for one that says nothing here (a bike lane named after its street, a mountain bikers' joke)."""
    s = re.sub(r'\s*\([^)]*\)', '', re.sub(r'^(NB|SB|EB|WB) ', '', s)).split(' | ')[0]; s = re.sub(r'\s+-\s+[ -~]*$', '', s)      # a second name in another language stays
    if re.search(r'^Seawall|Park Seawall', s): return 'Seawall'
    if s == 'Seaside': return 'Seaside Greenway'
    if not PATHLIKE.search(s) or re.search(r'Parking|Access|Bike Route$|\b(St|Street|Ave|Avenue)\b', s): return ''
    return re.sub(r'\s+(Bike Path|Multi-use Pathway|Bikeway|Cycleway)$', '', s)

def xz(g):
    c = shapely.get_coordinates(g)
    return np.round(np.c_[c[:, 0] - ORIGIN[0], ORIGIN[1] - c[:, 1]]).astype(int)

def merged(names, geoms, tolerance):
    """Name -> its lines, joined and simplified."""
    d = gpd.GeoDataFrame({'name': names}, geometry=geoms, crs=CRS); d = d[d.name.ne('')].explode(index_parts=False)
    return {n: [p for p in shapely.get_parts(shapely.simplify(shapely.line_merge(shapely.multilinestrings(g.geometry.values)), tolerance)) if p.length > 1] for n, g in d.groupby('name')}

def ways(box):
    st = vec('city_public_streets').explode(index_parts=False); n = st.hblock.str.replace(r'^\d+(-\d+)?\s+', '', regex=True).str.strip(); ok = ~n.isin(['UNNAMED ST', 'ST', '']); st, n = st[ok], n[ok].map(pretty)
    r = vec('osm_roads', columns=['class', 'subclass', 'name', 'is_tunnel', 'geometry']); r = r[r.name.notna() & r.intersects(box)]; walk = r['class'].isin(['footway', 'path', 'cycleway', 'pedestrian', 'track', 'steps', 'bridleway'])
    s = r[~walk & ~r.subclass.isin(['parking_aisle', 'driveway']) & ~r.name.str.contains(r'Parking|Traf|Access|Gate|Exchange|Bus Loop|Ramp', regex=True)]; mid = shapely.line_interpolate_point(s.geometry.values, .5, normalized=True)
    s = s[~shapely.dwithin(mid, flat(st), 22)]                         # what Vancouver's own list has goes by that
    t = r[walk]; both = t[t.name.map(road).isin(s.name.map(road))]; line = flat(s[s.name.isin(both.name)]); both = both[~shapely.dwithin(both.geometry.centroid.values, line, 22)]      # a street that goes on for people on foot only
    streets = merged([*n, *s.name.map(road), *both.name.map(road)], [*st.geometry, *s.geometry, *both.geometry], 2); trails = {k: v for k, v in merged(t.name.map(trail), t.geometry, 4).items() if k not in streets and sum(p.length for p in v) > 60}
    return streets, trails

def polygons(g): return [p for p in shapely.get_parts(g) if p.geom_type == 'Polygon']
def rings(items, tolerance, least):
    """[(name, geometry)] -> [[name, flat ring]], without holes."""
    return [[n, xz(shapely.simplify(p.exterior, tolerance)).ravel().tolist()] for n, g in items for p in polygons(g) if p.area > least]

def parks(box):
    """Parks, gardens, golf courses and beaches by name, small ones first; what lies inside a bigger park goes by the bigger one's name."""
    c = vec('city_parks_polygon_representation').rename(columns={'park_name': 'name'}); c = c[~c.name.str.contains(r'Site|Street End|\?|@', regex=True)]
    u = vec('osm_land_use', columns=['class', 'name', 'geometry']); u = u[u['class'].isin(['park', 'nature_reserve', 'golf_course', 'garden', 'recreation_ground', 'cemetery'])]; b = vec('osm_land', columns=['class', 'name', 'geometry']); b = b[b['class'].eq('beach')]; d = vec('dnv_parks')
    d = d[~d.name.fillna('GREENBELT').str.contains('GREENBELT|STRIP|WHARF')].assign(name=lambda a: a.name.fillna('').str.split('/').str[0].str.strip().map(pretty)); kept = []; out = []
    for g in (c, u, b, d):                                           # the first source that knows a park names it
        g = g[g.name.notna() & g.geom_type.str.contains('Polygon') & g.intersects(box) & (g.area > 2500)].copy(); g.geometry = g.geometry.make_valid(); g = g.iloc[np.argsort(-g.area.to_numpy())]
        for n, p in zip(g.name.str.replace(r'\s*\([^)]*\)', '', regex=True), g.geometry):
            if re.search(r'(Trail|Greenway|Lonsdale)$', n): continue      # a path's name, or none
            if any(q.intersects(p) and q.intersection(p).area > .4*p.area for q in kept): continue
            kept.append(p); out.append((n, p))
    return [(n, shapely.buffer(p, 6, quad_segs=1)) for n, p in sorted(out, key=lambda a: a[1].area)]

def areas(box):
    """Neighbourhoods, those with a map of their own first; the rest of the land of a town by the nearest seed."""
    from ..towns.dnv import read
    out = [(r['name'], r.geometry) for _, r in vec('city_local_area_boundary').iterrows()]; b = read('RegBoundaryMetroVan').to_crs(CRS); town = {k: flat(g).buffer(0) for k, g in b.groupby('JURISDICTN')}
    n = read('RegNeighbourhood').to_crs(CRS); n = n[~n.NBDY_NAME_.str.contains('NON-RESIDENTIAL|INDIAN ARM')]; out += [(JOINED.get(k, pretty(k.upper())), flat(g)) for k, g in n.groupby('NBDY_NAME_')]
    u = vec('ubc_neighbourhoods'); out += [(JOINED.get(k, k), flat(g)) for k, g in u.groupby('name')]; out += [('UBC', vec('ubc_boundary').union_all()), ('University Endowment Lands', town['EAA'].difference(flat(vec('ubc_boundary'))))]
    isle = vec('osm_land', columns=['class', 'name', 'geometry']); isle = isle[isle.name.isin(['Sea Island', 'Mitchell Island', 'Iona Island', 'Granville Island']) & isle.geom_type.str.contains('Polygon')]
    air = vec('osm_infrastructure', columns=['class', 'geometry']); air = air[air['class'].isin(['runway', 'taxiway', 'apron', 'terminal'])]; sea = flat(isle[isle.name.eq('Sea Island')]); air = shapely.buffer(flat(air.geometry.buffer(160, quad_segs=2)), -60).intersection(sea); home = shapely.Point(489080, 5448900).buffer(420)
    out = [('Granville Island', flat(isle[isle.name.eq('Granville Island')])), ('Burkeville', home), ('Vancouver Airport', air.difference(home)), *[(k, flat(g)) for k, g in isle.groupby('name') if k != 'Granville Island'], *out]
    for k, seeds in SEEDS.items():
        cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(list(seeds.values())), extend_to=town[k].envelope.buffer(3000)))
        out += [(name, shapely.intersection(next(c for c in cells if c.contains(shapely.Point(p))), town[k])) for name, p in seeds.items()]
    return [(n, g.intersection(box)) for n, g in [*out, ('Burnaby', town['CB'])]]

def main():
    box = flat([shapely.box(e-200, n-200, e+SRC+200, n+SRC+200) for e, n in map(parse, region())])
    streets, trails = ways(box); names = [*sorted(streets), *sorted(trails)]; idx = {n: i for i, n in enumerate(names)}; L = [(idx[n], p) for d in (streets, trails) for n, v in d.items() for p in v]; lines = []
    for i, line in L:
        p = xz(line); p = p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]
        if len(p) > 1: lines += [i, len(p), *p.ravel().tolist()]
    # junctions: where two differently named ways meet; one per pair per 40 m (dual carriageways)
    ids, geom = np.array([i for i, _ in L]), np.array([p for _, p in L], object)
    a, b = shapely.STRtree(geom).query(geom, predicate='dwithin', distance=4)
    keep = ids[a] < ids[b]; a, b = a[keep], b[keep]
    seen, junctions = {}, []
    for i, j, at in zip(ids[a].tolist(), ids[b].tolist(), shapely.intersection(geom[a], shapely.buffer(geom[b], 4, quad_segs=2))):
        near = seen.setdefault((i, j), [])
        for x, z in xz(shapely.centroid(shapely.get_parts(at))).tolist():
            if all(abs(x - u) + abs(z - v) > 40 for u, v in near): near.append((x, z)); junctions += [x, z, i, j]
    A, P = rings(areas(box), 8, 2e4), rings(parks(box), 5, 2e3)
    head = json.dumps(dict(names=names, trails=len(streets), areas=A, parks=P, lineWords=len(lines), junctions=len(junctions) // 4), separators=(',', ':'), ensure_ascii=False).encode()
    head += b' ' * (len(head) % 2)
    body = np.array(lines + junctions)
    assert np.abs(body).max() < 32768
    out = OUT/'places'; out.mkdir(parents=True, exist_ok=True)
    data = len(head).to_bytes(4, 'little') + head + body.astype('<i2').tobytes(); new = out/'places.bin.new'
    new.write_bytes(data); new.replace(out/'places.bin')
    print(f'{len(streets)} streets, {len(trails)} trails, {len(junctions)//4} junctions, {len({a for a, _ in A})} neighbourhoods, {len({a for a, _ in P})} parks, {len(data)/1000:.0f} KB')

if __name__ == '__main__': main()
