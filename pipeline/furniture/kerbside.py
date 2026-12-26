"""Parking meters, pay stations and bike racks: the things that line a kerb. Candidates for extras.items, which finds them room.

Meters. A Twin or Dual record is one post with two heads (the city lists such a post twice), a Single record one head, all at the
kerb. Where those records are sparse the same kind of post is FILLED IN every 12 m (every second 6 m space) along that kerb, to
the end of the block or 60 m from a record. A Pay Station record is one pay station (it serves the block, so no posts); Zone Only
is a pay-by-phone plate. Nothing filled in stands by a driveway, crossing, bus stop, hydrant or junction.

Bike racks. The city list has no positions, only a street address and side: the rack goes on that side of that street, abreast
of the address, 0.6 m behind the kerb and along it. OSM racks more than 10 m from a city one are added where OSM has them."""
import json, re, zlib, numpy as np, pandas as pd, geopandas as gpd, shapely
import pyarrow.parquet as pq
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK, SRC
from pipeline.streets.pack import U

PITCH, REACH = 12.0, 60.0
seeded = lambda *xs: zlib.crc32(json.dumps([round(float(x), 1) for x in xs]).encode())
bearing = lambda v: float(np.degrees(np.arctan2(v[0], v[1])) % 360)

SHORT = dict(AVENUE='AV', AVE='AV', STREET='ST', EAST='E', WEST='W', ROAD='RD', PLACE='PL', CRESCENT='CRES', DR='DRIVE', BLVD='BOULEVARD')
def street(name):
    """'West 4th Avenue', 'W 4th Av', 'W 4th' -> 'W 4TH AV', as in city_property_addresses."""
    w = str(name).upper().replace('.', '').split()
    w = [SHORT.get(a, a) if i or len(w) < 3 or a not in ('WEST',) else 'W' for i, a in enumerate(w)]
    if w and re.fullmatch(r'\d+(ST|ND|RD|TH)', w[-1]): w.append('AV')
    s = ' '.join(w)
    return {'WEST BLVD': 'WEST BOULEVARD', 'W BOULEVARD': 'WEST BOULEVARD', 'E BOULEVARD': 'EAST BOULEVARD', 'COMMERCIAL DR': 'COMMERCIAL DRIVE'}.get(s, s)

class Kerb:
    """The drawn kerb, addressed by (road line, distance along it, side)."""
    def __init__(s, t):
        s.t = t; s.g = t.roads.geometry.values; s.tree = shapely.STRtree(s.g); shapely.prepare(t.closed)
        s.names = np.array([street(n) if isinstance(n, str) else '' for n in t.roads['name']])
        s.cars = np.array([c != 'service' for c in t.roads['class']])
    def frame(s, i, a):
        l = s.g[i]; q = np.array(l.interpolate(a).coords[0])
        v = np.array(l.interpolate(min(a+3, l.length)).coords[0])-np.array(l.interpolate(max(a-3, 0)).coords[0]); v /= max(np.hypot(*v), 1e-9)
        return q, v, np.array([-v[1], v[0]])                          # point, tangent, left normal
    def at(s, p, names=None):
        """The road line beside p (of that name, if any has it): (i, distance along, side +1 left / -1 right)."""
        P = shapely.Point(p); near = s.tree.query(P, predicate='dwithin', distance=45)
        pool = [k for k in near if s.cars[k] and (names is None or s.names[k] == names)] or ([] if names else [k for k in near])
        if not pool: return None
        i = min(pool, key=lambda k: s.g[k].distance(P)); a = s.g[i].project(P); q, _, n = s.frame(i, a)
        return i, a, 1 if (p-q)@n >= 0 else -1
    def spot(s, i, a, side, back):
        """The point `back` metres behind the kerb abreast of distance a, and the direction from the road to it."""
        q, _, n = s.frame(i, a); n = n*side
        ray = shapely.intersection(shapely.LineString([q, q+n*30]), s.t.closed)
        ends = [shapely.get_coordinates(g) for g in shapely.get_parts(ray) if g.geom_type == 'LineString' and not g.is_empty]
        ends = [c for c in ends if np.hypot(*(c-q).T).min() < .5]
        if not ends: return None
        d = max(np.hypot(*(c-q).T).max() for c in ends)
        return None if d > 20 else (q+n*(d+back), n)

def clear_of(t, hydrants):
    """Where no filled-in meter may stand: driveways and lanes across the pavement, crossings, bus stops, hydrants, junctions."""
    det = t.load('osm_detail'); inf = t.load('osm_infrastructure'); roads = t.load('osm_roads')
    ways = list(t.load('city_lanes').geometry.buffer(4.0))
    ways += list(roads.geometry[roads['class'].eq('service') & roads.subclass.astype(str).isin(['driveway', 'alley', 'parking_aisle'])].buffer(3.0))
    stops = pd.concat([det.geometry[det.kind == 'highway=bus_stop'], inf.geometry[inf['class'].eq('bus_stop')]])
    ways += list(shapely.buffer(shapely.centroid(stops.values), 9.0)) + list(shapely.buffer(shapely.points(t.stops[['e', 'n']].to_numpy(float)), 9.0))
    ways += list(inf.geometry[inf['class'].eq('crossing')].buffer(4.0)) + list(shapely.buffer(hydrants, 3.5))
    g = t.major.geometry.values; tree = shapely.STRtree(t.roads.geometry.values)
    for i, k in zip(*tree.query(g, predicate='intersects')):
        other = t.roads.iloc[k]
        if other['class'] == 'service' or other['name'] == t.major['name'].iloc[i]: continue
        for c in shapely.get_coordinates(shapely.intersection(g[i], t.roads.geometry.iloc[k])):
            ways.append(shapely.Point(c).buffer(other.half+9.0, 8))
    out = U(ways); shapely.prepare(out); return out

def meters(t, kerb, add, hydrants):
    g = gpd.read_parquet(WORK/'vec/city_parking_meters.parquet')
    g = g[g.service_status.ne('Removed') & g.intersects(shapely.box(t.e0-250, t.n0-250, t.e0+SRC+250, t.n0+SRC+250))]
    g = g.assign(x=g.geometry.x.round(1), y=g.geometry.y.round(1)).sort_values(['x', 'y', 'meter_head'])
    posts = []                                                       # one per place: (xy, head)
    for (x, y), a in g.groupby(['x', 'y'], sort=True):
        h = set(a.meter_head.astype(str)); p = np.array([x, y])
        if 'Pay Station' in h: head = 'pay'
        elif h & {'Twin', 'Dual'} or (len(a) > 1 and 'Single' in h): head = 1
        elif 'Single' in h: head = 0
        else: head = 2                                               # Zone Only: a plate
        posts.append((p, head))
    if not posts: return
    hard = []                                                        # recorded meters and pay stations: nothing is filled in close by
    placed = []
    for p, head in posts:
        at = kerb.at(p); q = None
        if at is not None and (s := kerb.spot(*at, .5)) is not None and np.hypot(*(s[0]-p)) < 7: q = s
        pos = p if q is None else q[0]; face = 'away' if q is None else bearing(q[1])
        if head == 'pay': add(20, 'paystation', pos, face, 1.7, 0, reach=5)
        else: add(21, 'meter', pos, face, 1.35, head, reach=5)
        if head != 2: hard.append(pos)
        if head in (0, 1) and q is not None: placed.append((p, head, at))
    no = clear_of(t, hydrants); taken = cKDTree(np.array(hard)) if hard else None; extra = []
    for p, head, (i, a, side) in placed:
        for way in (1, -1):
            for k in range(1, int(REACH/PITCH)+1):
                b = a+way*k*PITCH
                if not 0 <= b <= kerb.g[i].length: break
                s = kerb.spot(i, b, side, .5)
                if s is None: continue
                c = s[0]
                if taken.query(c)[0] < PITCH*.75 or any(np.hypot(*(c-o)) < PITCH*.75 for o in extra) or no.contains(shapely.Point(c)): continue
                extra.append(c); add(33, 'meter', c, bearing(s[1]), 1.35, head+4, reach=1.5)

def racks(t, kerb, add):
    mine = listed(t, kerb, add) if len(t.load('city_property_addresses')) else []
    inf = t.load('osm_infrastructure'); o = inf[inf['class'].eq('bicycle_parking')]; th = t.load('towns_things'); o = pd.concat([o, th[th.kind.eq('bicycle_parking')]], ignore_index=True)
    P = shapely.get_coordinates(shapely.centroid(o.geometry.values)); known = cKDTree(np.array(mine)) if mine else None
    for p, tags in zip(P, o.source_tags):
        tg = json.loads(tags) if isinstance(tags, str) else {}
        if tg.get('indoor') == 'yes' or tg.get('level', '0') != '0' or tg.get('bicycle_parking') in ('lockers', 'shed', 'building'): continue
        if not t.mine(p[None])[0] or (known is not None and known.query(p)[0] < 10): continue
        try: cap = int(str(tg.get('capacity', 2)).split(';')[0])
        except ValueError: cap = 2
        count = int(np.clip(round(cap/2), 1, 6)); at = kerb.at(p)
        if at is None: continue
        i, d, side = at; s = kerb.spot(i, d, side, .65); near = s is not None and np.hypot(*(s[0]-p)) < 4
        q, tan, n = kerb.frame(i, d); n = n*side
        for k in range(count):
            off = (k-(count-1)/2)*2.0
            c = (s[0] if near else p)+tan*off
            add(35, 'bicycle_parking', c, bearing(s[1] if near else n), .85, rack_seed(c, False), reach=4)

def listed(t, kerb, add):
    """The City's list -> the places it was given."""
    city = pd.read_parquet(WORK/'vec/city_bike_racks.parquet', columns=['street_number', 'street_name', 'street_side', 'number_of_racks'])
    city['st'] = city.street_name.map(street)
    city = city.sort_values(['st', 'street_number']).reset_index(drop=True)
    # only the streets the rack list names, from the address table
    A = pq.read_table(WORK/'vec/city_property_addresses.parquet', columns=['civic_number', 'std_street', 'geometry'],
                      filters=[('std_street', 'in', sorted(set(city.st)))]).to_pandas()
    A['no'] = pd.to_numeric(A.civic_number.astype(str).str.extract(r'(\d+)')[0]); A = A.dropna(subset=['no']).sort_values(['std_street', 'no'])
    xy = shapely.get_coordinates(shapely.from_wkb(A.geometry.values)); A['x'] = xy[:, 0]; A['y'] = xy[:, 1]
    by = {k: v for k, v in A.groupby('std_street')}
    mine = []; lost = 0; used = {}
    for r in city.itertuples():
        a = by.get(r.st); m = re.match(r'\s*(\d+)', str(r.street_number))
        if a is None or not m: lost += 1; continue
        no = int(m[1]); gap = np.abs(a.no.to_numpy()-no)+2*(a.no.to_numpy() % 2 != no % 2)  # prefer the same side's numbers
        j = int(gap.argmin())
        if gap[j] > 30: lost += 1; continue
        p = np.array([a.x.iloc[j], a.y.iloc[j]])
        if not t.mine(p[None])[0]: continue
        at = kerb.at(p, r.st)
        if at is None: lost += 1; continue
        i, d, side = at; n = kerb.frame(i, d)[2]; want = dict(N=(0, 1), S=(0, -1), E=(1, 0), W=(-1, 0)).get(str(r.street_side)[:1].upper())
        if want is not None and abs(n@want) > .3: side = 1 if n@want > 0 else -1
        count = int(min(r.number_of_racks, 8)); key = (i, side, int(d//8)); start = used.get(key, 0); used[key] = start+count
        for k in range(count):
            s = kerb.spot(i, float(np.clip(d+(start+k-(count-1)/2)*2.0, 0, kerb.g[i].length)), side, .65)
            if s is None: continue
            mine.append(s[0]); add(34, 'bicycle_parking', s[0], bearing(s[1]), .85, rack_seed(s[0], True), reach=8)
    if lost: print(f'  bike racks: {lost} city rows could not be matched to an address (all tiles share this list)')
    return mine

def rack_seed(p, city):
    """bit 0: ring-and-post instead of U; bits 1-2: bicycles 0-2; bits 3-5: their colour; bit 6: from the city list."""
    h = seeded(*p); bikes = (2 if h//7 % 4 == 0 else 1) if h % 3 == 0 else 0
    return int(h//31 % 5 == 0) | bikes << 1 | (h//101 % 8) << 3 | int(city) << 6
