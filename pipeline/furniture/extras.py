"""Room for everything, and the second wave of standing things: recorded ones at their real positions, then a sparse seeded set
of invented ones. Called by pack.run."""
import json, re, numpy as np, pandas as pd, shapely
from pipeline.trees.read import standing as trees
from pipeline.furniture import kerbside
from pipeline.furniture.kerbside import seeded, bearing
from pipeline.furniture.read import KINDS
from pipeline.streets.pack import U, polygons

# footprint (across, deep) in metres with the front towards `heading`; 'fence', 'handrail' and 'basin' take their size from height
FOOT = {'lamp': (.5, .5), 'post': (.6, .6), 'signal': (.5, .5), 'beacon': (.4, .4), 'hydrant': (.55, .45), 'bench': (1.75, .55),
        'bus_stop': (.45, .2), 'waste_basket': (.66, .66), 'bicycle_parking': (.86, .12), 'bollard': (.2, .2), 'post_box': (.6, .55),
        'meter': (.3, .24), 'paystation': (.45, .4), 'mapstand': (.8, .18), 'drinking': (.5, .5), 'washroom': (2.4, 1.9), 'panel': (.75, .45),
        'cart': (2.0, 1.15), 'art': (1.4, 1.4), 'shelter': (3.3, 1.5), 'bench_stop': (1.75, .55), 'bin_stop': (.66, .66),
        'dock': (.6, 1.85), 'dock_post': (.45, .45), 'billboard': (4.2, .3), 'vending': (.9, .8), 'atm': (.6, .6), 'planter': (.9, .9),
        'fence': (1, .1), 'handrail': (1, .1), 'gate': (1.3, .12), 'line_bollard': (.2, .2), 'infoboard': (1.1, .15), 'basin': (3, 3),
        'newsbox': (.46, .42), 'stop_sign': (.12, .12), 'oneway_sign': (.12, .12), 'noparking_sign': (.12, .12), 'disabled_sign': (.12, .12),
        'grate': (1.0, 1.0), 'cctv': (0, 0), 'blade': (0, 0), 'phase': (0, 0), 'soffit': (.3, 1.2)}
ATTACHED = ['cctv', 'blade', 'phase', 'soffit']                                # carried by a pole that stands anyway
FIRST = KINDS[:11]                                                   # read by pipeline.furniture.pack.items; the rest are made here
assert set(FOOT) == set(KINDS)
REAL = dict(lamp='city', hydrant='city', signal='city', beacon='city', post='city', paystation='parking meters', mapstand='wayfinding/OSM map', drinking='city', washroom='city', panel='city/OSM',
            cart='city vendors', art='city public art', shelter='OSM tag', bench_stop='OSM tag', bin_stop='OSM tag', dock='OSM station',
            dock_post='OSM station', billboard='OSM', vending='OSM', atm='OSM', planter='OSM', fence='OSM', handrail='OSM', gate='OSM',
            line_bollard='OSM', infoboard='OSM', basin='OSM', disabled_sign='city', cctv='OSM', bench='OSM', bus_stop='OSM',
            waste_basket='OSM', bollard='OSM', post_box='OSM')       # meter and bicycle_parking say in their seed; the rest is invented
T = 60.0                                                             # signal cycle, s (also in check.py and layers/furniture.ts)

def size(kind, height, seed=0):
    if kind == 'meter' and seed & 3 == 1: return .52, .24
    if kind == 'bicycle_parking': return [(.7, .14), (1.75, .5), (1.75, .75)][seed >> 1 & 3]
    if kind in ('fence', 'handrail'): return height, .1
    if kind == 'basin': return 2*height, 2*height
    return FOOT[kind]

def rect(e, n, heading, w, d):
    a = np.radians(heading); f = np.array([np.sin(a), np.cos(a)])*d/2; s = np.array([np.cos(a), -np.sin(a)])*w/2; c = np.array([e, n])
    return shapely.Polygon([c+f+s, c+f-s, c-f-s, c-f+s])

def unit(v): return v/max(np.hypot(*v), 1e-9)
def right(d): return np.array([d[1], -d[0]])

class Road:
    """Nearest drawn road: the point on it and its direction."""
    def __init__(s, frame):
        s.g = frame.geometry.values; s.f = frame; s.tree = shapely.STRtree(s.g)
    def __call__(s, p):
        P = shapely.Point(p); i = s.tree.nearest(P); l = s.g[i]; a = l.project(P)
        q = np.array(l.interpolate(a).coords[0])
        v = np.array(l.interpolate(min(a+3, l.length)).coords[0])-np.array(l.interpolate(max(a-3, 0)).coords[0])
        return q, unit(v), i, a

class Place:
    """Keeps every footprint off the carriageway and lanes (0.4 m from the kerb), bike tracks, buildings and each other."""
    def __init__(s, t, fp, road, cycle_half):
        s.t = t; s.road = road
        s.kerb = {False: U([t.closed.buffer(.42, quad_segs=4), t.cycle.buffer(cycle_half, quad_segs=4), t.lanes.buffer(.05), t.paths]), True: t.deck.buffer(.42, quad_segs=4)}
        s.kerb['stop'] = U([t.closed.buffer(.42, quad_segs=4), t.cycle.buffer(cycle_half, quad_segs=4), t.bays.buffer(.05)])       # the platform of a bus loop is a path in the map
        for g in s.kerb.values(): shapely.prepare(g)
        s.fp = fp; s.fpt = shapely.STRtree(fp); s.grid = {}; s.dropped = {}
        near = trees(t.src)
        s.trees = near[t.mine(near[:, :2]), :2] if len(near) else near[:, :2]
        s.trunks = [shapely.Point(p).buffer(.35, 4) for p in s.trees]
        for g in s.trunks: s.take(g)
        shapely.prepare(t.walk)
    def cells(s, g):
        x0, y0, x1, y1 = g.bounds
        return [(i, j) for i in range(int(x0//6), int(x1//6)+1) for j in range(int(y0//6), int(y1//6)+1)]
    def take(s, g):
        for c in s.cells(g): s.grid.setdefault(c, []).append(g)
    def free(s, g, deck, skip_taken=False, clear=.12, on=None):
        if not g.is_valid or g.area == 0: return False
        if s.kerb[deck if on is None else on].intersects(g): return False
        if deck and s.t.high.near.intersects(g) and not s.t.high.room.contains(g): return False          # on a bridge: wholly on its sidewalk
        # wholly on the raised sidewalk or wholly off it, so nothing hangs over its edge
        if not deck and s.t.walk.intersects(g) != s.t.walk.contains(g): return False
        # not astride a step or ramp edge: the models reach 0.3 m below their anchor
        if not deck:
            c = shapely.get_coordinates(g); z = s.t.G(np.r_[c, c.mean(0)[None]])
            if np.ptp(z) > .28: return False
        if len(s.fpt.query(g, predicate='dwithin', distance=clear)): return False
        if skip_taken: return True
        g = g.buffer(.03, join_style='mitre')                          # positions and headings are stored rounded
        return not any(g.intersects(o) for c in s.cells(g) for o in s.grid.get(c, []))
    def find(s, p, heading, w, d, deck, reach, clear=.12):
        """The nearest free spot to p: step back from the kerb and along the street."""
        q, tan, *_ = s.road(p); n = p-q; n = n - tan*(n@tan); n = unit(n) if np.hypot(*n) > .05 else right(tan)
        back = [0, .3, .6, .9, 1.3, 1.8, 2.4, 3, 3.7, 4.5, 5.5]; along = [0, .5, -.5, 1, -1, 1.7, -1.7, 2.5, -2.5, 3.5, -3.5]
        for _, a, b in sorted((np.hypot(a, b), a, b) for a in along for b in back):
            if np.hypot(a, b) > reach: break
            c = p+tan*a+n*b
            if s.free(rect(*c, heading, w, d), deck, clear=clear): return c
        return None
    def stop(s, p, heading, w, d, reach=20.):
        """A bus stop always has its pole. No room by the rules above: on the platform itself, then the nearest free spot that is not across the road, better near the kerb (many loops lie under a drawn building)."""
        a = np.arange(-reach, reach+.1, .3); c = np.stack(np.meshgrid(a, a), -1).reshape(-1, 2); c = c[np.hypot(*c.T) <= reach]+p; q = shapely.points(c)
        bad = shapely.intersects(s.kerb['stop'], q); bad[s.fpt.query(q, predicate='dwithin', distance=.2)[0]] = True; c = c[~bad]; near = shapely.distance(shapely.points(c), s.t.closed)
        c = c[np.argsort(np.hypot(*(c-p).T)+.6*near, kind='stable')]; go = shapely.linestrings(np.stack([np.broadcast_to(p, c.shape), c], 1)); over = shapely.length(shapely.intersection(go, s.t.closed)) > 1.
        return next((q for q in [np.asarray(p), *c[~over]] if s.free(rect(*q, heading, w, d), False, on='stop')), None)

ORDER = dict(signal=0, beacon=1, lamp=2, post=2, hydrant=3, bus_stop=4, post_box=5, waste_basket=6, bench=7, bollard=8)

def settle(d, place):
    """The first-wave things, most fixed first, each moved to the nearest free spot (a signal up to 7 m, its arm following)."""
    keep = np.zeros(len(d), bool)
    for i in d.kind.map(ORDER).sort_values(kind='stable').index:
        r = d.loc[i]; p = np.array([r.e, r.n]); w, dp = FOOT[r.kind]; h = r.heading; deck = not np.isnan(r.deck)
        at = p if r.fixed or place.free(rect(*p, h, w, dp), deck) else place.find(p, h, w, dp, deck, 7 if r.kind in ('signal', 'beacon') else 4)
        if at is None and r.kind == 'bus_stop' and not deck: at = place.stop(p, h, w, dp)
        if at is None: place.dropped[r.kind] = place.dropped.get(r.kind, 0)+1; continue
        keep[i] = True; place.take(rect(*at, h, w, dp)); move = at-p
        d.loc[i, ['e', 'n']] = at
        if r.kind == 'signal': d.loc[i, 'arm'] = r.arm+move[0]*r.re+move[1]*r.rn
    return d[keep].reset_index(drop=True)

def items(t, d, fp, lidar, cycle_half):
    """d: the first-wave things (cleared, with heading and deck). fp: building footprints.
    Returns (the first wave after making room, table of the other records, street names)."""
    load = t.load; road = Road(t.roads); major = Road(t.major)
    C = []   # candidates: pri (low first), kind, e, n, face ('road', 'away', 'along', bearing), height, seed, reach
    def add(pri, kind, p, face='road', height=1.0, seed=None, reach=4.0):
        if not t.mine(np.array([p]))[0]: return
        C.append(dict(pri=pri, kind=kind, e=p[0], n=p[1], face=face, height=height, seed=seeded(*p) % 256 if seed is None else seed, reach=reach))
    xy = lambda g: shapely.get_coordinates(g.geometry.centroid)
    tags = lambda s: json.loads(s) if isinstance(s, str) else {}

    kerb = kerbside.Kerb(t)
    kerbside.meters(t, kerb, add, shapely.points(d[d.kind == 'hydrant'][['e', 'n']].to_numpy(float)))
    kerbside.racks(t, kerb, add)
    g = load('city_wayfinding_map_stands'); stands = xy(g)
    for p, o in zip(stands, pd.to_numeric(g.orientation, errors='coerce').fillna(0)): add(12, 'mapstand', p, float(o))
    for p in xy(load('city_drinking_fountains')): add(14, 'drinking', p, reach=2)
    g = load('towns_things')
    for p, k in zip(xy(g), g.kind):
        if k in ('drinking', 'panel'): add(14, k, p, reach=3)
    g = load('city_public_washrooms')
    for p, typ in zip(xy(g), g['type'].astype(str)):
        if str(typ).endswith('APT'): add(10, 'washroom', p, reach=6)
    for p in xy(load('city_street_lighting_service_panels')): add(16, 'panel', p, reach=3)
    g = load('city_food_vendors')
    for p in xy(g[g.status.astype(str).eq('open')]): add(13, 'cart', p, 'away', reach=5)
    for p in xy(load('city_disability_parking')): add(18, 'disabled_sign', p, 'along', 2.3)
    g = load('city_public_art'); g = g[g.status.eq('In place') & g['type'].isin(['Sculpture', 'Memorial or monument', 'Figurative'])]
    for p, r in zip(xy(g), g.itertuples()):
        where = f'{r.locationonsite} {r.title_of_work}'.lower(); mat = str(r.primarymaterial).lower()
        # indoor or rooftop pieces, and Indigenous carvings (a stand-in would not be respectful), are left out
        if re.search(r'lobby|interior|atrium|roof|inside|vault|floor|balcony|façade|facade|level|suspend|pole|house post|totem|syew', where): continue
        if re.search(r'vinyl|video|paint|neon|film', mat): continue
        if str(r.title_of_work).startswith(('Florentine',)): variant = 1
        elif 'bronze' in mat and (r.type != 'Sculpture' or re.search(r'nike|angel|bust|bird|bull|pod|spirit', where)): variant = 0
        elif re.search(r'granite|marble|stone|concrete', mat): variant = 1
        elif re.search(r'steel|alumin|metal|glass|copper|poly|fibre', mat): variant = 2
        else: variant = 3 if r.type != 'Sculpture' else 2
        add(9, 'art', p, seed=variant, reach=2)

    det = load('osm_detail'); inf = load('osm_infrastructure')
    poles = d[d.kind == 'bus_stop'][['e', 'n']].to_numpy(float)
    for p, tg in zip(t.stops[['e', 'n']].to_numpy(float), t.stops.tags):
        if len(poles) and (i := np.linalg.norm(poles-p, axis=1)).min() < 4: p = poles[i.argmin()]
        q, tan, *_ = road(p); out = unit(p-q); ahead = np.array([-out[1], out[0]])   # travel direction, the kerb on its right
        shelter = tg.get('shelter') == 'yes'
        if shelter: add(8, 'shelter', p-ahead*3.0+out*.7, seed=int(tg.get('bench') == 'yes'), height=2.6, reach=6)
        elif tg.get('bench') == 'yes': add(22, 'bench_stop', p-ahead*1.8+out*.6, reach=3)
        if tg.get('bin') == 'yes': add(23, 'bin_stop', p+ahead*1.3+out*.2, reach=2.5)
    rent = pd.concat([det[det.kind == 'amenity=bicycle_rental'].assign(tg=lambda a: a.tags.map(tags))])
    docks = [(p, int(str(tg.get('capacity', 16)).split(';')[0])) for p, tg in zip(xy(rent), rent.tg)]
    for p in xy(det[det.kind.isin(['man_made=street_cabinet'])]): add(17, 'panel', p, reach=3)
    for p, tg in zip(xy(det[det.kind == 'amenity=vending_machine']), det[det.kind == 'amenity=vending_machine'].tags.map(tags)):
        if tg.get('level', '0') == '0' and tg.get('indoor') != 'yes': add(17, 'vending', p, reach=2)
    for p in xy(det[det.kind == 'advertising=billboard']): add(11, 'billboard', p, 'along', 4.8, reach=3)
    for p in xy(det[det.kind == 'advertising=board']): add(19, 'infoboard', p, reach=2)

    o = inf.assign(tg=inf.source_tags.map(tags))
    cls = lambda c: o[o['class'] == c]
    for p in xy(cls('planter')): add(24, 'planter', p, 'along', reach=5)
    g = cls('atm'); g = g[~g.tg.map(lambda a: a.get('indoor') == 'yes' or a.get('level', '0') != '0').astype(bool)]
    for p in xy(g): add(17, 'atm', p, reach=1.5)
    g = cls('information')
    for p, tg in zip(xy(g), g.tg):
        if tg.get('information') == 'map' and not (np.linalg.norm(stands-p, axis=1) < 12).any(): add(15, 'mapstand', p, reach=2)
        elif tg.get('information') in ('board', 'guidepost') or tg.get('board_type'): add(19, 'infoboard', p, reach=2)
    g = cls('fountain'); g = g[g.tg.map(lambda a: a.get('level', '0') == '0').astype(bool)]
    for geom in g.geometry:
        r = float(np.clip(np.sqrt(geom.area/np.pi), 1.1, 5)) if geom.geom_type == 'Polygon' else 1.4
        add(7, 'basin', np.array(geom.centroid.coords[0]), 0.0, r, reach=1.5)
    for p in xy(cls('gate')[lambda a: a.geom_type == 'Point']): add(26, 'gate', p, 'along', reach=1)
    for c in ('fence', 'handrail', 'bollard'):
        for geom in cls(c).geometry:
            if geom.geom_type == 'Point': continue                   # point bollards are drawn already
            line = geom.exterior if geom.geom_type == 'Polygon' else geom
            step = 1.8 if c == 'bollard' else 2.0; n = max(int(round(line.length/step)), 1); L = line.length/n
            q = shapely.get_coordinates(shapely.line_interpolate_point(line, np.arange(n+1)*L))
            if c == 'bollard':
                for p in q: add(25, 'line_bollard', p, 0.0, reach=0)
            else:
                for a, b in zip(q[:-1], q[1:]): add(25, c, (a+b)/2, bearing(right(unit(b-a))), float(np.hypot(*(b-a))), reach=0)

    # ---- invented: traffic signs, newspaper boxes (seeded from position)
    for s in [*cls('stop').geometry, *load('towns_stops').geometry]:                      # OSM says where traffic stops; in the towns not everywhere
        p = np.array(s.coords[0]); q, tan, i, a = road(p); line = road.g[i]
        hit = road.tree.query(line, predicate='intersects'); ahead = []
        for k in hit:
            if k == i: continue
            for c in shapely.get_coordinates(shapely.intersection(line, road.g[k])): ahead.append(line.project(shapely.Point(c))-a)
        near = min((x for x in ahead if abs(x) > 1), key=abs, default=None)
        if near is None: continue
        v = tan*np.sign(near); one = t.roads.oneway.iloc[i]
        if one and np.sign(near) != np.sign(one): v = -v
        half = t.roads.half.iloc[i]
        add(27, 'stop_sign', q+right(v)*(half+1.0), bearing(-v), 2.3, reach=4.5)
    seen = []
    for i, line in enumerate(t.major.geometry.values):
        one = t.major.oneway.iloc[i]
        if not one: continue
        for k in major.tree.query(line, predicate='intersects'):
            if k == i or t.major.name.iloc[k] == t.major.name.iloc[i] or t.major.oneway.iloc[i] == 0: continue
            for c in shapely.get_coordinates(shapely.intersection(line, t.major.geometry.values[k])):
                if any(np.hypot(*(c-s)) < 25 for s in seen): continue
                seen.append(c); a = line.project(shapely.Point(c))
                v = np.array(line.interpolate(min(a+4, line.length)).coords[0])-np.array(line.interpolate(max(a-4, 0)).coords[0]); v = unit(v)*np.sign(one)
                off = t.major.half.iloc[k]+1.2
                # the far side of the cross street, seen by drivers on it; the arrow runs the way the one-way runs
                add(28, 'oneway_sign', c+v*off+right(v)*(t.major.half.iloc[i]+1.0), bearing(right(v)), 2.6, seed=0, reach=4)
    streets = load('city_public_streets')
    for geom in streets.geometry[streets.streetuse.eq('Arterial')]:
        for part in shapely.get_parts(geom):
            for s in np.arange(22, part.length-15, 55):
                p = np.array(part.interpolate(s).coords[0]); q, tan, i, _ = major(p)
                for side in (1, -1):
                    h = seeded(*q, side)
                    if h % 100 < 45: add(29, 'noparking_sign', q+right(tan)*side*(t.major.half.iloc[i]+.9), bearing(tan*side*-1), 2.2, reach=3)
    g = load('city_traffic_signals'); S = xy(g)
    sig = d[d.kind == 'signal']
    travel = lambda h: np.array([np.sin(np.radians(h+90)), np.cos(np.radians(h+90))])
    for r in sig.itertuples():
        h = seeded(r.e, r.n)
        if h % 100 < 22:
            v = travel(r.heading); p = np.array([r.e, r.n])
            for k in range(2 + h//100 % 2): add(31, 'newsbox', p+v*(2.0+.6*k), 'road', seed=(h//7+k*3) % 6, reach=1.5)

    # ---- the list, on decks or not
    c = pd.DataFrame(C, columns=['pri', 'kind', 'e', 'n', 'face', 'height', 'seed', 'reach']); c = c.sort_values('pri', kind='stable').reset_index(drop=True)
    dk = c[['e', 'n', 'kind', 'height']].copy(); lidar(dk, t); c['deck'] = dk.deck.notna()
    place = Place(t, fp, road, cycle_half); out = []
    d = settle(d, place)
    xy_ = d[['e', 'n']].to_numpy(float)
    d['y'] = np.where(d.deck.notna(), d.deck, t.on(xy_))
    def heading(r, p):
        q, tan, *_ = road(p)
        if isinstance(r, str): return bearing(q-p) if r == 'road' else bearing(p-q) if r == 'away' else bearing(tan)
        return r
    def put(kind, p, h, height, seed, deck): out.append(dict(e=p[0], n=p[1], kind=kind, heading=h, height=height, seed=seed, deck=deck))
    # docking stations first among the bulky things: a row along the kerb, keeping the docks that fit
    for p, cap in docks:
        if not t.mine(np.array([p]))[0]: continue
        q, tan, *_ = road(p); n = unit(p-q - tan*((p-q)@tan)); count = int(np.clip(cap*.7, 6, 20)); h = bearing(n)
        best = (0, None)
        for back in (0, .8, 1.6, 2.4, 3.2, 4.5):
            for slide in (0, 3, -3, 6, -6):
                row = [p+n*back+tan*(slide+(k-(count-1)/2)*.68) for k in range(count)]
                ok = [c_ for c_ in row if place.free(rect(*c_, h, *FOOT['dock']), False)]
                if len(ok) > best[0]: best = (len(ok), ok)
            if best[0] >= count*.8: break
        if best[0] < 4: place.dropped['dock'] = place.dropped.get('dock', 0)+1; continue
        for k, c_ in enumerate(best[1]):
            place.take(rect(*c_, h, *FOOT['dock'])); put('dock', c_, h, 1, int(seeded(*c_) % 100 < 65)+2*(seeded(*c_) % 3), False)
        end = best[1][-1]+tan*.75
        if (e := place.find(end, h, *FOOT['dock_post'], False, 2)) is not None: place.take(rect(*e, h, *FOOT['dock_post'])); put('dock_post', e, h, 1, 0, False)
    for r in c.itertuples():
        p = np.array([r.e, r.n]); h = heading(r.face, p); seed = r.seed; w, dp = size(r.kind, r.height, seed)
        clear = .05 if r.kind in ('fence', 'handrail', 'gate', 'line_bollard') else .12
        if r.reach == 0:
            if r.kind in ('fence', 'handrail'): w -= .3              # panels of one run meet end to end
            g_ = rect(*p, h, w, dp); at = p if place.free(g_, r.deck, clear=clear) else None
        else: at = place.find(p, h, w, dp, r.deck, r.reach, clear)
        if at is None and r.kind == 'bicycle_parking' and seed & 6:     # no room for the bicycles: the rack alone
            seed &= ~6; w, dp = size(r.kind, r.height, seed); at = place.find(p, h, w, dp, r.deck, r.reach, clear)
        if at is None: place.dropped[r.kind] = place.dropped.get(r.kind, 0)+1; continue
        if isinstance(r.face, str): h = heading(r.face, at)
        if not place.free(rect(*at, h, w, dp), r.deck, clear=clear): h = heading(r.face, p)
        g_ = rect(*at, h, w, dp); place.take(g_); put(r.kind, at, h, r.height, seed, r.deck)
    # tree grates, round the drawn trunks that stand in a sidewalk
    for p in place.trees:
        if not shapely.contains_xy(t.ways.paved, *p): continue       # not in the grass strip
        q, tan, *_ = road(p); h = bearing(q-p); g_ = rect(*p, h, 1, 1)
        others = [o_ for k in place.cells(g_) for o_ in place.grid.get(k, []) if g_.intersects(o_) and not any(o_ is u for u in place.trunks)]
        if not others and place.free(g_, False, skip_taken=True) and t.ways.paved.contains(g_):
            place.take(g_); put('grate', p, h, 1, 0, False)

    # ---- on the poles: signal phases, street-name blades, cameras
    # junction points within 30 m are one junction and share one clock
    lead = np.arange(len(S)); sig = d[d.kind == 'signal']                # after settle: one clock per pole that stands
    for i in range(len(S)):
        for j in range(i):
            if np.hypot(*(S[i]-S[j])) < 30: lead[lead == lead[i]] = lead[j]
    names = []; short = dict(West='W', East='E', Street='St', Avenue='Ave', Drive='Dr', Place='Pl', Boulevard='Blvd', Road='Rd')
    if len(sig):
        P = sig[['e', 'n']].to_numpy(float); own = lead[np.linalg.norm(P[:, None]-S[None], axis=2).argmin(1)]
        for j in np.unique(own):
            poles_ = sig[own == j]; axes = []; ks = []
            for h in poles_.heading:
                a = (h+90) % 180; k = next((i for i, x in enumerate(axes) if all(abs((a-y+90) % 180-90) <= 40 for y in x)), None)
                if k is None: k = len(axes); axes.append([])
                axes[k].append(a)
                ks.append(k)
            n = max(len(axes), 2); offset = seeded(*S[j]) % int(T)
            for r, k in zip(poles_.itertuples(), ks): put('phase', (r.e, r.n), r.heading, (k*16+n)*.1, offset, not np.isnan(r.deck))
            # names of the streets that meet here, on the two poles furthest apart
            near = major.tree.query(shapely.Point(S[j]).buffer(28), predicate='intersects')
            streets_ = {}
            for i in near:
                nm = t.major.name.iloc[i]
                if not isinstance(nm, str): continue
                line = major.g[i]; a = line.project(shapely.Point(S[j]))
                v = np.array(line.interpolate(min(a+6, line.length)).coords[0])-np.array(line.interpolate(max(a-6, 0)).coords[0])
                streets_.setdefault(re.sub(r'^Number (\d)', r'No. \1', ' '.join(short.get(w_, w_) for w_ in nm.split())), bearing(v))
            if len(streets_) < 2: continue
            Q = poles_[['e', 'n']].to_numpy(float); D = np.linalg.norm(Q[:, None]-Q[None], axis=2); two = {*np.unravel_index(D.argmax(), D.shape)}
            for i in two:
                r = poles_.iloc[i]
                for level, (nm, b) in enumerate(list(streets_.items())[:2]):
                    if nm not in names: names.append(nm)
                    put('blade', (r.e, r.n), b, 4.5+.3*level, names.index(nm), not np.isnan(r.deck))
    cams = det[det.kind == 'man_made=surveillance']; carry = d[d.kind.isin(['lamp', 'signal'])]; Q = carry[['e', 'n']].to_numpy(float); used = []
    for p, tg in zip(xy(cams), cams.tags.map(tags)):
        if not t.mine(np.array([p]))[0] or tg.get('camera:mount') not in ('pole', 'street_lamp', 'traffic_signals') or not len(Q): continue
        i = np.linalg.norm(Q-p, axis=1).argmin()
        if np.hypot(*(Q[i]-p)) < 10 and i not in used:
            used.append(i); put('cctv', Q[i], bearing(p-Q[i]) if np.hypot(*(Q[i]-p)) > .3 else 0.0, 5.0, 0, not np.isnan(carry.deck.iloc[i]))
    if not out: return d, pd.DataFrame(columns=['e', 'n', 'kind', 'heading', 'height', 'seed', 'deck', 'y']), names
    e = pd.DataFrame(out)
    # heights: the drawn surface, or the deck the thing was found on
    base = e[['e', 'n', 'kind', 'height']].copy(); lidar(base, t); p = e[['e', 'n']].to_numpy(float)
    e['deck'] = np.where(e.deck.astype(bool), base.deck, np.nan)
    e['y'] = np.where(e.deck.notna(), e.deck, t.on(p))
    # grates lie on a slope: the seed carries the rise along their local z, 1/200 per step about 128
    a = np.radians(e.heading.to_numpy(float)); f = np.c_[np.sin(a), np.cos(a)]
    run = np.where(e.kind.isin(['fence', 'handrail']), 1.0, .5)
    along = np.where(e.kind.isin(['fence', 'handrail']).to_numpy()[:, None], np.c_[np.cos(a), -np.sin(a)], f)
    slope = (t.G(p+along*run[:, None])-t.G(p-along*run[:, None]))/(2*run)
    m = e.kind.isin(['grate', 'fence', 'handrail'])
    e.loc[m, 'seed'] = np.clip(np.round(slope[m]*200)+128, 0, 255).astype(int)
    print('  dropped for want of room:', place.dropped)
    return d, e, names
