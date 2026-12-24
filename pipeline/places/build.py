"""Street, trail, park and neighbourhood names of the whole region, for the HUD: viewer/public/tiles/places/<E>_<N>.bin, one file per 6 km block, and index.json, the list of them
   python -m pipeline.places.build        once, after a change of the vector tables or of the region; a minute

Layout: u32 header length, header JSON {at, names, trails, areas, parks, towns, lineWords, junctions} (space-padded to even), then int16:
lines as [name, n, x,z * n], then junctions as [x, z, nameA, nameB]. x,z are metres from `at`, the block's middle in the world. names[trails:] are footpaths, bike paths and trails.
A block also has what lies up to MARGIN outside it, so that one file is enough for any spot in it.
areas, parks and towns are [name, ring of x,z]; the first one that holds a point counts, parks come before areas, and a town's own name is for spots far from any area.
Neighbourhoods: Vancouver's local areas, the District of North Vancouver's and UBC's own maps. The City of North Vancouver and Richmond publish none as open data: there every spot belongs to
the nearest of the places in SEEDS, so the borders between those are a guess. Every other town: the neighbourhoods OpenStreetMap has an outline of (by way of Overture's divisions), and up to FAR
around a name that OpenStreetMap has only a point for, the nearest one; those borders are a guess too (all of West Vancouver)."""
import json, re
import numpy as np, pandas as pd, geopandas as gpd, shapely
from ..common.grid import WORK, OUT, ORIGIN, CRS, SHIFT, SRC, parse
from ..common.tiles import BLOCK
from ..common.region import region

MARGIN, FAR = 650, 1500      # the viewer looks up to 600 m around for an area, 250 m for a cross street
SUFFIX = {'AV': 'Ave'}
SHORT = {'Street': 'St', 'Avenue': 'Ave', 'West': 'W', 'East': 'E', 'North': 'N', 'South': 'S', 'Northwest': 'NW', 'Southwest': 'SW', 'Southeast': 'SE'}      # as Vancouver's own names are written
SEEDS = {'CNV': {'Lower Lonsdale': (494350, 5462150), 'Central Lonsdale': (494745, 5463350), 'Westview': (493510, 5464050), 'Hamilton': (493250, 5463350), 'Mahon': (494050, 5463300), 'Grand Boulevard': (495700, 5463250), 'Cedar Village': (496350, 5463400),
                 'Tempe': (495700, 5464250), 'Moodyville': (495700, 5461700), 'Cloverley': (496250, 5462250), 'Harbourside': (493200, 5462350)},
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

def divisions():
    """OpenStreetMap's towns and neighbourhoods as Overture has them, outlines and points; fetched when the table is not there or does not reach as far as the region."""
    f = WORK/'vec/osm_divisions.parquet'; w = [f(v) for f, v in zip((min, min, max, max), zip(*[(e-3000, n-3000, e+SRC+3000, n+SRC+3000) for e, n in map(parse, region())]))]
    if f.exists() and (d := gpd.read_parquet(f)).attrs.get('box') == w: return d
    from ..overture.extract import BASE, connect
    x0, y0, x1, y1 = gpd.GeoSeries([shapely.box(*w)], crs=CRS).to_crs(4326).total_bounds; c = connect()
    d = pd.concat([c.sql(f"select names.primary as name,subtype,st_aswkb(geometry) g from read_parquet('{BASE}divisions/type={t}/*') where country='CA' and bbox.xmin<{x1} and bbox.xmax>{x0} and bbox.ymin<{y1} and bbox.ymax>{y0} order by id").to_arrow_table().to_pandas()
                   for t in ('division', 'division_area')], ignore_index=True)
    d = gpd.GeoDataFrame(d[['name', 'subtype']], geometry=gpd.GeoSeries.from_wkb(d.g.map(bytes)), crs=4326).to_crs(CRS); d.geometry = d.geometry.translate(*SHIFT['osm']).make_valid(); d.attrs['box'] = w; d.to_parquet(f); return d

def towns(box, used):
    """The towns without a map of neighbourhoods of their own: [(name, geometry)] of their neighbourhoods, and of all towns. A name that is in `used` gets its town's name after it."""
    d = divisions(); point = d.geom_type.eq('Point'); town = {n: flat(g) for n, g in d[d.subtype.eq('locality') & ~point].groupby('name') if n not in ('Electoral Area A', 'University Endowment Lands')}; d = d[d.subtype.isin(['neighborhood', 'macrohood'])].sort_values('subtype', ascending=False, kind='stable'); out = []
    for t, g in town.items():
        if t in ('Vancouver', 'North Vancouver', 'District of North Vancouver', 'Richmond') or not g.intersects(box): continue
        name = lambda n: f'{n}, {t}' if n in used else n; o = d[~d.geom_type.eq('Point') & shapely.within(d.geometry.representative_point().values, g)]; out += [(name(n), p) for n, p in zip(o.name, o.geometry)]
        p = d[d.geom_type.eq('Point') & d.within(g) & ~d.name.isin(o.name) & ~d.intersects(flat(o))]; cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(p.geometry.values), extend_to=g.envelope)) if len(p) > 1 else [g.envelope]
        out += [(name(n), shapely.intersection_all([next(c for c in cells if c.intersects(q)), q.buffer(FAR), g])) for n, q in zip(p.name, p.geometry)]
    return out, list(town.items())

def areas(box):
    """Neighbourhoods, those with a map of their own first; the rest of the land of a town by the nearest seed. And the towns."""
    from ..towns.dnv import read
    out = [(r['name'], r.geometry) for _, r in vec('city_local_area_boundary').iterrows()]; b = read('RegBoundaryMetroVan').to_crs(CRS); town = {k: flat(g).buffer(0) for k, g in b.groupby('JURISDICTN')}
    n = read('RegNeighbourhood').to_crs(CRS); n = n[~n.NBDY_NAME_.str.contains('NON-RESIDENTIAL|INDIAN ARM')]; out += [(JOINED.get(k, pretty(k.upper())), flat(g)) for k, g in n.groupby('NBDY_NAME_')]
    u = vec('ubc_neighbourhoods'); out += [(JOINED.get(k, k), flat(g)) for k, g in u.groupby('name')]; ubc = flat(vec('ubc_boundary')); out += [('UBC', vec('ubc_boundary').union_all()), ('University Endowment Lands', shapely.union_all([p for p in shapely.get_parts(town['EAA']) if p.intersects(ubc)]).difference(ubc))]      # the same area takes in the mountains behind the North Shore
    isle = vec('osm_land', columns=['class', 'name', 'geometry']); isle = isle[isle.name.isin(['Sea Island', 'Mitchell Island', 'Iona Island', 'Granville Island']) & isle.geom_type.str.contains('Polygon')]
    air = vec('osm_infrastructure', columns=['class', 'geometry']); air = air[air['class'].isin(['runway', 'taxiway', 'apron', 'terminal'])]; sea = flat(isle[isle.name.eq('Sea Island')]); air = shapely.buffer(flat(air.geometry.buffer(160, quad_segs=2)), -60).intersection(sea); home = shapely.Point(489080, 5448900).buffer(420)
    out = [('Granville Island', flat(isle[isle.name.eq('Granville Island')])), ('Burkeville', home), ('Vancouver Airport', air.difference(home)), *[(k, flat(g)) for k, g in isle.groupby('name') if k != 'Granville Island'], *out]
    for k, seeds in SEEDS.items():
        cells = shapely.get_parts(shapely.voronoi_polygons(shapely.multipoints(list(seeds.values())), extend_to=town[k].envelope.buffer(3000)))
        out += [(name, shapely.intersection(next(c for c in cells if c.contains(shapely.Point(p))), town[k])) for name, p in seeds.items()]
    more, all_ = towns(box, {n for n, _ in out}); land = flat(b); more = [(n, g.intersection(land)) for n, g in more]; return [[(n, g.intersection(box)) for n, g in o] for o in ([*out, *more], all_)]

def write(at, L, junctions, streets, A, P, T):
    """One block's file. L: [(name, line)], junctions: [(x, z, name, name)], the other three: [(name, ring)]."""
    names = sorted({n for n, _ in L}, key=lambda n: (n not in streets, n)); idx = {n: i for i, n in enumerate(names)}; lines = []
    for n, p in L: p = p - at; p = p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]; lines += [idx[n], len(p), *p.ravel().tolist()] if len(p) > 1 else []
    J = [v for x, z, a, b in junctions if a in idx and b in idx for v in (x-at[0], z-at[1], idx[a], idx[b])]; ring = lambda R: [[n, (xz(p)-at).ravel().tolist()] for n, p in R]
    head = json.dumps(dict(at=at, names=names, trails=sum(n in streets for n in names), areas=ring(A), parks=ring(P), towns=ring(T), lineWords=len(lines), junctions=len(J)//4), separators=(',', ':'), ensure_ascii=False).encode()
    head += b' ' * (len(head) % 2); body = np.array(lines + J, int); assert np.abs(body).max(initial=0) < 32768; return len(head).to_bytes(4, 'little') + head + body.astype('<i2').tobytes()

def main():
    S = [parse(s) for s in region()]; box = flat([shapely.box(e-200, n-200, e+SRC+200, n+SRC+200) for e, n in S])
    streets, trails = ways(box); L = [(n, p) for d in (streets, trails) for n, v in d.items() for p in v]
    # junctions: where two differently named ways meet; one per pair per 40 m (dual carriageways)
    ids, geom = np.array([n for n, _ in L], object), np.array([p for _, p in L], object)
    a, b = shapely.STRtree(geom).query(geom, predicate='dwithin', distance=4)
    keep = ids[a] < ids[b]; a, b = a[keep], b[keep]
    seen, junctions = {}, []
    for i, j, at in zip(ids[a].tolist(), ids[b].tolist(), shapely.intersection(geom[a], shapely.buffer(geom[b], 4, quad_segs=2))):
        near = seen.setdefault((i, j), [])
        for x, z in xz(shapely.centroid(shapely.get_parts(at))).tolist():
            if all(abs(x - u) + abs(z - v) > 40 for u, v in near): near.append((x, z)); junctions.append((x, z, i, j))
    A, T = areas(box); A, T, P = ([(n, shapely.Polygon(shapely.simplify(p.exterior, t))) for n, g in o for p in polygons(g) if p.area > least] for o, t, least in ((A, 8, 2e4), (T, 25, 2e4), (parks(box), 5, 2e3)))
    out = OUT/'places'; out.mkdir(parents=True, exist_ok=True); blocks = sorted({f'{e//BLOCK*BLOCK}_{n//BLOCK*BLOCK}' for e, n in S}); size = 0
    def put(name, data): t = out/f'.{name}.new'; t.write_bytes(data); t.replace(out/name); return len(data)
    def cut(o, w): return [(n, q) for n, p in o if p.intersects(w) for q in polygons(shapely.intersection(shapely.make_valid(p), w)) if q.area > 1]
    for k in blocks:
        e, n = parse(k); w = shapely.box(e-MARGIN, n-MARGIN, e+BLOCK+MARGIN, n+BLOCK+MARGIN); at = [e+BLOCK//2-ORIGIN[0], ORIGIN[1]-n-BLOCK//2]; r = BLOCK//2+MARGIN
        size += put(f'{k}.bin', write(at, [(m, xz(q)) for m, p in L if p.intersects(w) for q in shapely.get_parts(shapely.intersection(p, w)) if q.geom_type == 'LineString'], [j for j in junctions if abs(j[0]-at[0]) < r and abs(j[1]-at[1]) < r], streets, *(cut(o, w) for o in (A, P, T))))
    put('index.json', json.dumps(blocks, separators=(',', ':')).encode())
    for f in out.glob('*.bin'):
        if f.stem not in blocks: f.unlink()      # also places.bin, which was one file for all
    print(f'{len(streets)} streets, {len(trails)} trails, {len(junctions)} junctions, {len({a for a, _ in A})} neighbourhoods, {len({a for a, _ in P})} parks, {len(blocks)} files, {size/1000:.0f} KB')

if __name__ == '__main__': main()
