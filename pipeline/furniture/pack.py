"""Street furniture: python -m pipeline.furniture.pack SRC [SRC ...]
Each source tile becomes viewer/public/tiles/furniture/SRC.bin (records: pipeline/furniture/read.py) and its line in index.json
(the street names its blades show). Run pipeline.trees.pack SRC first, so that things keep clear of the trunks, and pipeline.furniture.towns
once for the region: outside the City what stands there comes from its tables."""
import sys, time, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import cached_property
from scipy.spatial import cKDTree
from pipeline.common.scan import read as scan_read
from pipeline.common.footprints import footprints as outlines
from pipeline.common.landmarks import low
from pipeline.common import parts
from pipeline.common.grid import SRC, parse
from pipeline.streets.pack import HALF, Ground, Lift, vectors, polygons, U
from pipeline.streets.ways import of
from pipeline.furniture import decks, extras, stops, towns
from pipeline.furniture.read import KINDS, REC, SCALE, SY, H, PAD

CAPS = {'Blue': 1, 'Green': 2, 'Yellow': 3, 'Red': 4, 'White/Blue': 5}
CYCLE = .1                                                           # kept clear beside a cycle track

class Tile:
    """The vectors and surfaces of one source tile, built by pipeline/streets so things stand on what it draws."""
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); load, r = vectors(src); W = s.ways = of(src); s.closed, s.walk = W.closed, W.walk; s.load = towns.records(load, W.closed)
        for g in (W.closed, W.walk, W.paved): shapely.prepare(g)
        a = s.load('osm_roads'); a = a[~a.is_tunnel.astype(str).eq('True') & ~a.is_under_construction.astype(str).eq('True')]
        cars = a[a['class'].isin([*HALF, 'motorway', 'service'])]; w = pd.to_numeric(cars.width, errors='coerce')
        half = np.where((w >= 4) & (w <= 30), w/2, cars['class'].map({**HALF, 'motorway': 7, 'service': 2.5}))
        cars = cars.assign(half=np.where(cars.subclass.astype(str).eq('alley'), 2.0, half)).reset_index(drop=True)
        s.roads = cars; s.major = cars[cars['class'] != 'service'].reset_index(drop=True)
        s.bridges = cars[cars.is_bridge.astype(str).eq('True')].reset_index(drop=True)
        s.high = decks.Decks(src); s.tree_ = shapely.STRtree(s.roads.geometry.values); s.deck = U([s.high.off, *shapely.buffer(s.bridges.geometry.values[~shapely.intersects(s.high.all, s.bridges.geometry.values)], 4.)])          # roadway on bridges
        s.cycle = U([W.bike, W.track]); s.paths = U([W.path, W.gravel, W.trail, W.board, W.side]); s.G = Ground(src); s.lift = Lift(W.low)
        s.lanes = U([W.lanes.buffer(-.7), W.service, W.apron])       # the outer 0.7 m of a lane is where real poles stand
        s.bays = U([W.lanes.buffer(-.7), W.service.buffer(-.7), W.apron])  # and of a bus bay, for the stop's own pole
    def on(s, xy):
        """Height of the drawn surface: the ground, or the sidewalk on it."""
        return s.G(xy)+s.lift(xy)*shapely.contains_xy(s.walk, *np.asarray(xy).T)
    @cached_property
    def stops(s):
        """The bus stops in and round the tile, at the kerb on their side of the road (pipeline/furniture/stops.py)."""
        o = stops.table(); o = o[(o.e > s.e0-40) & (o.e < s.e0+SRC+40) & (o.n > s.n0-40) & (o.n < s.n0+SRC+40)].reset_index(drop=True)
        if len(o) and len(s.roads): o[['e', 'n']] = stops.kerbside(o, extras.Road(s.roads), s.closed)
        return o
    def mine(s, xy): return (xy[:, 0] >= s.e0) & (xy[:, 0] < s.e0+SRC) & (xy[:, 1] >= s.n0) & (xy[:, 1] < s.n0+SRC)

def toward(xy, lines, tree):
    """Nearest road for each point: (index, nearest point on it, distance)."""
    if not len(lines): return np.zeros(len(xy), int), xy+[1., 0], np.full(len(xy), np.inf)
    p = shapely.points(xy); i = tree.nearest(p); sl = shapely.shortest_line(p, lines[i])
    near = shapely.get_coordinates(sl).reshape(-1, 2, 2)[:, 1]
    return i, near, np.hypot(*(near-xy).T)

def compass(d): return np.degrees(np.arctan2(d[:, 0], d[:, 1])) % 360

def legs(c, major, tree):
    """Road arms of the junction at c. Each piece: (travel direction toward c, point on the line, half width, traffic arrives, one-way)."""
    ring = shapely.LineString(shapely.get_coordinates(shapely.Point(c).buffer(18, 8).exterior)); out = []
    for k in tree.query(ring, predicate='intersects'):
        line, h, one = major.geometry.values[k], major.half.values[k], major.oneway.values[k]
        for q in shapely.get_coordinates(shapely.intersection(line, ring)):
            a = line.project(shapely.Point(q))
            v = shapely.get_coordinates(shapely.line_interpolate_point(line, [max(a-4, 0), min(a+4, line.length)])); v = v[1]-v[0]
            v = v/np.linalg.norm(v); d = v if v@(c-q) > 0 else -v
            piece = (d, q, h, one == 0 or one*(v@d) > 0, one != 0)
            same = next((l for l in out if l[0][0] @ d > 0.85), None)
            if same is None: out.append([piece])
            else: same.append(piece)
    return out

def signalled(t):
    """City signals of this tile with their legs; RRFB and pedestrian signals only face the main road."""
    s = t.load('city_traffic_signals'); tree = shapely.STRtree(t.major.geometry.values)
    xy = shapely.get_coordinates(s.geometry); m = t.mine(xy)
    for c, typ in zip(xy[m], s['type'].fillna('').astype(str).to_numpy()[m]):
        all_ = legs(c, t.major, tree); main = all_
        if all_ and (typ == 'RRFB' or typ.startswith(('Pedestrian', 'Special'))):
            top = max(p[2] for l in all_ for p in l); main = [l for l in all_ if max(p[2] for p in l) == top][:2]
        yield c, typ, main, all_

def signals(t):
    """A pole and mast arm on the far right corner for every direction traffic really arrives from."""
    out = []
    for c, typ, main, all_ in signalled(t):
        for leg in main:
            come = [p for p in leg if p[3]]
            if not come: continue                                    # one-way leading away: nothing to face
            d = come[0][0]; right = np.array([d[1], -d[0]])
            lo = min(p[1]@right-p[2] for p in come); hi = max(p[1]@right+p[2] for p in come); one = all(p[4] for p in come)
            cross = max([p[2]+(max((p[1]-c)@d, 0) if abs(l[0][0] @ d) < .35 else 0) for l in all_ if abs(l[0][0] @ d) < 0.75 for p in l], default=4)     # the far half of a divided street too
            q = come[0][1]; base = q+d*((c-q)@d)                     # abreast of the junction, on the road's own line
            pole = base+d*(cross+1.0)+right*(hi+0.8-q@right)
            stop = lo+(hi-lo)*.25 if one else (lo+hi)/2+0.7          # one-way: the arm covers the whole carriageway
            kind = 'beacon' if typ == 'RRFB' else 'signal'
            out.append(dict(e=pole[0], n=pole[1], kind=kind, heading=compass(-right[None])[0], height=3.0 if kind == 'beacon' else 6.5,
                            arm=hi+0.8-stop, re=right[0], rn=right[1]))
    d = pd.DataFrame(out, columns=['e', 'n', 'kind', 'heading', 'height', 'arm', 're', 'rn']); b = t.load('by_light_poles'); real = shapely.get_coordinates([*t.load('dnv_traffic_poles').geometry, *b.geometry[b.kind.eq('signal')]])
    if len(d) and len(real):                                         # recorded poles close by: there, the nearest pair first
        P = d[['e', 'n']].to_numpy(float); D = np.linalg.norm(P[:, None]-real[None], axis=2)
        while (D < 9).any():
            i, j = np.unravel_index(D.argmin(), D.shape); v = real[j]-P[i]; D[i] = D[:, j] = np.inf; a = d.arm[i]+v[0]*d.re[i]+v[1]*d.rn[i]
            if a > 2: d.loc[i, ['e', 'n', 'arm']] = [*real[j], a]
    return d

def items(t):
    parts = []
    def add(g, kind, height, seed=None):
        xy = shapely.get_coordinates(g.geometry); m = t.mine(xy)
        rnd = ((xy[:, 0]*73 + xy[:, 1]*151).astype(np.int64) % 256)
        parts.append(pd.DataFrame(dict(e=xy[m, 0], n=xy[m, 1], kind=kind, height=np.broadcast_to(height, len(xy))[m], seed=(rnd if seed is None else seed)[m])))
    l = t.load('city_street_lighting_poles').reindex(columns=['geometry', 'wood', 'post', 'tall', 'cx', 'cy']); wood, post = l.wood.eq(True), l.post.eq(True)
    add(l, 'lamp', np.where(wood, 8.2, np.where(post, np.fmin(l.tall.fillna(4.3), 4.9), l.tall.where(l.tall >= 5)).astype(float))); m = t.mine(shapely.get_coordinates(l.geometry)); parts[-1][['cx', 'cy']] = l[['cx', 'cy']].to_numpy(float)[m]         # on a wooden pole: pipeline.wires draws that, only the arm shows
    h = t.load('city_water_hydrants'); add(h, 'hydrant', 0.75, h.color.map(CAPS).fillna(0).to_numpy())
    o = t.load('osm_infrastructure'); o = o[o.geom_type == 'Point']
    b = t.stops; add(gpd.GeoDataFrame(geometry=gpd.points_from_xy(b.e, b.n)), 'bus_stop', 2.7); parts[-1]['way'] = b.way.to_numpy(float)[t.mine(b[['e', 'n']].to_numpy(float))]
    for cls, ht in dict(bench=0.85, waste_basket=1.0, bollard=0.9, post_box=1.2).items():
        add(o[o['class'] == cls], cls, ht)
    o = t.load('towns_things')
    for cls, ht in dict(bench=.85, waste_basket=1.).items(): add(o[o.kind == cls], cls, ht)
    d = pd.concat(parts + [signals(t)], ignore_index=True); return d[~decks.taken(d, t)].drop(columns=['cx', 'cy']).reset_index(drop=True)

def defaults(d, t):
    """Lamp height where the LiDAR says nothing: 9 m on arterials, 7.5 m elsewhere; short posts on Water Street."""
    st = t.load('city_public_streets'); d['known'] = d.height.notna(); m = (d.kind.eq('lamp') & ~d.known).to_numpy(); xy = d.loc[m, ['e', 'n']].to_numpy(float)
    if not len(xy) or not len(st): d.loc[m, 'height'] = 7.5; return
    i, _, _ = toward(xy, st.geometry.values, shapely.STRtree(st.geometry.values))
    h = np.where(st.streetuse.to_numpy()[i] == 'Residential', 7.5, 9.0)
    water = t.roads[t.roads['name'] == 'Water Street']
    if len(water): h[toward(xy, water.geometry.values, shapely.STRtree(water.geometry.values))[2] < 14] = 4.2
    d.loc[m, 'height'] = h

def lidar(d, t):
    """Measured lamp heights, and which things stand on a bridge or plaza deck (d.deck = its height, else NaN)."""
    M = SRC//4+40; cell = lambda x, y: np.clip((x-t.e0)//4+20, 1, M-2).astype(np.int32)*M+np.clip((y-t.n0)//4+20, 1, M-2).astype(np.int32)
    if not hasattr(t, 'las'):                                        # read once per tile, sorted into squares of 4 m
        f = scan_read(t.src); c = np.asarray(f.label); live = (c != 7) & (c != 8); x, y, z = (np.asarray(v)[live] for v in (f.x, f.y, f.z)); t.las = x, y, z, c[live], cell(x, y)
    xy = d[['e', 'n']].to_numpy(float); ground = t.G(xy); d['deck'] = np.nan; d['measured'] = False; own = decks.bridges_own(t, xy, d.kind.to_numpy())
    if own.any(): h = t.high.height(t.high.spot(xy[own], d.kind.to_numpy()[own])); d.loc[own, 'deck'] = h; ground[own] = np.where(np.isfinite(h), h, ground[own])          # a bridge's own things; what else lies below it stays there
    # only what lies near is indexed: a mountain tile has a hundred million returns and ten signs
    want = np.zeros(M*M, bool); q = cell(*xy.T)
    for a in (-M, 0, M):
        for b in (-1, 0, 1): want[q+a+b] = True
    x, y, pz, pc, at = t.las; near = want[at]; pts, pz, pc = np.c_[x[near], y[near]], pz[near], pc[near]; two = pc == 2; kd, k2, z2 = cKDTree(pts), cKDTree(pts[two]), pz[two]
    # off the street, a raised plaza (Canada Place, podium decks) is its own ground: the mesh there is the level below
    off = d.deck.isna() & ~own & ~shapely.contains_xy(shapely.union(shapely.union(t.walk, t.closed), t.high.all), *xy.T)
    for a, q in zip(np.flatnonzero(off), k2.query_ball_point(xy[off], 1.5)):
        if q and (up := np.median(z2[q])) > ground[a]+2.5: d.loc[a, 'deck'] = ground[a] = up
    # lamp height: top return within 1 m, unless there is canopy or wall around it
    lamp = np.flatnonzero(d.kind.eq('lamp') & ~(d.known if 'known' in d else False))
    if not len(lamp): return
    tall = (pc != 6) & (pc != 2); tk = cKDTree(pts[tall]); tz = pz[tall]
    for a, q, o in zip(lamp, tk.query_ball_point(xy[lamp], 1.2), tk.query_ball_point(xy[lamp], 3.5)):
        hag = tz[q]-ground[a]; hag = hag[(hag > 4) & (hag < 14)]
        if not len(hag): continue
        around = tz[o]-ground[a]
        if (around > 4).sum() - ((tz[q]-ground[a]) > 4).sum() > 8 or (around >= 14).any(): continue
        d.loc[a, ['height', 'measured']] = [hag.max(), True]
    d.loc[(d.kind == 'lamp') & (d.height < 5), 'kind'] = 'post'


def outward(xy, area):
    """Nearest point on the outline of `area` for every point."""
    seg = []
    for p in polygons(area):
        for ring in [p.exterior, *p.interiors]:
            c = shapely.get_coordinates(ring); seg.append(np.stack([c[:-1], c[1:]], 1))
    seg = shapely.linestrings(np.concatenate(seg)); return toward(xy, seg, shapely.STRtree(seg))[1]

def footprints(t):
    return np.concatenate([np.asarray(outlines(t.src).geometry.values, object), polygons(low(t.src))])

def clear(d, t):
    """Out of buildings, then out of carriageway, bike track and crosswalk (streets clips those to the carriageway)
    to 0.6 m behind the kerb; drop what would have to go more than 6 m (signal poles: 14 m)."""
    fp = footprints(t); xy = d[['e', 'n']].to_numpy(float).copy(); start = xy.copy()
    if len(fp):
        a, b = shapely.STRtree(fp).query(shapely.points(xy), predicate='within')
        if len(a):
            on = shapely.get_coordinates(shapely.shortest_line(shapely.points(xy[a]), shapely.boundary(fp[b]))).reshape(-1, 2, 2)[:, 1]
            v = on-xy[a]; n = np.hypot(*v.T); ok = (n > 0.02) & (n < 4); out = on+v/np.maximum(n, 1e-9)[:, None]*0.3
            ok &= t.G(out) > t.G(xy[a])-2.5                          # never off the edge of a podium deck
            xy[a[ok]] = out[ok]
    deck = d.deck.notna().to_numpy(); own = decks.bridges_own(t, start, d.kind.to_numpy()); d['fixed'] = own & deck; q = t.high.spot(start, d.kind.to_numpy()); keep = ~own | np.isfinite(q[:, 0]) & deck; k = own & keep; xy[k] = q[k]; deck = deck & ~own          # on a bridge: on its sidewalk or not at all
    for mask, road, cycle in ((~deck & ~own, t.closed, t.cycle), (deck, t.deck, shapely.Polygon())):
        near = U([road.buffer(.3, quad_segs=4), cycle.buffer(CYCLE, quad_segs=4)])
        far = U([road.buffer(.6, quad_segs=4), cycle.buffer(CYCLE+.3, quad_segs=4)])
        shapely.prepare(near); ids = np.flatnonzero(mask & shapely.contains_xy(near, *xy.T))
        if len(ids): xy[ids] = outward(xy[ids], far)
        keep[ids] = np.hypot(*(xy[ids]-start[ids]).T) <= np.where(d.kind.iloc[ids].isin(['signal', 'beacon', 'bus_stop']), 14, 6)   # a lost signal leaves an arrival unsignalled, a lost pole a stop

    d[['e', 'n']] = xy; moved = xy-start
    d['arm'] = d.arm + moved[:, 0]*d.re + moved[:, 1]*d.rn            # the arm still ends where it did
    return d[keep].reset_index(drop=True)

def finish(d, t):
    xy = d[['e', 'n']].to_numpy(float); sig = d.kind.isin(['signal', 'beacon'])
    lines = t.roads.geometry.values; near = toward(xy, lines, shapely.STRtree(lines))[1]
    d.loc[~sig, 'heading'] = compass(near-xy)[~sig]
    b = d.way-90; k = ((b-d.heading+180) % 360-180).abs() > 90; d.loc[k, 'heading'] = b[k] % 360          # a stop's pole faces the lane of its bus, not a side road nearer by
    if sig.any(): d.loc[sig, 'seed'] = np.clip(np.round(d.arm[sig].clip(3, 16)*10), 0, 255)
    d.loc[(d.deck < t.G(xy)+2.5) & ~(d.fixed & np.isfinite(t.high.height(xy, d.deck.to_numpy(float)))), 'deck'] = np.nan          # moved off its deck: it stands on the ground
    d['y'] = np.where(d.deck.notna(), level(d, t), t.on(xy))

def level(d, t):
    """Heights of what stands on a deck, where it stands now: on a bridge the drawn surface there."""
    z = d.deck.to_numpy(float); h = t.high.height(d[['e', 'n']].to_numpy(float), z); return np.where(np.abs(h-z) < 1.5, h, z)

def settle(d, t):
    """To the file's grid first, then the height there: a pole at the very edge of the sidewalk stands on the side it is drawn on. What still touches a building (a canopy over the sidewalk) goes."""
    if not len(d): return d
    w, n = t.e0-PAD, t.n0+SRC+PAD; d['e'] = w+np.round((d.e-w)/SCALE)*SCALE; d['n'] = n-np.round((n-d.n)/SCALE)*SCALE; d['y'] = np.where(d.deck.notna(), level(d, t), t.on(d[['e', 'n']].to_numpy(float)))
    k = np.flatnonzero(~d.kind.isin(extras.ATTACHED) & d.deck.isna()); F = [extras.rect(r.e, r.n, r.heading, *(np.array(extras.size(r.kind, r.height, int(r.seed)))-(.3*(r.kind in ('fence', 'handrail')), 0))) for r in d.iloc[k].itertuples()]
    return d.drop(index=k[np.unique(shapely.STRtree(footprints(t)).query(np.array(F, object), predicate='intersects')[0])]).reset_index(drop=True) if len(k) else d

def records(d, src, up=0):
    rec = np.zeros(len(d), REC)
    e0, n0 = parse(src)
    for k, v, scale in (('x', d.e.to_numpy()-(e0-PAD), SCALE), ('y', d.y.to_numpy()+10-up, SY), ('z', n0+SRC+PAD-d.n.to_numpy(), SCALE)):
        q = np.round(v.astype(float)/scale); assert not len(q) or (q.min() >= 0 and q.max() < 65536), (k, q.min(), q.max()); rec[k] = q
    rec['kind'] = d.kind.map(KINDS.index); rec['heading'] = np.round(d.heading.to_numpy(float)/360*256).astype(int) % 256
    rec['height'] = np.clip(np.round(d.height/H), 0, 255); rec['seed'] = d.seed.to_numpy(float)
    return rec

def run(src):
    start = time.time(); t = Tile(src); d = items(t) if len(t.roads) else items(t).iloc[:0]; n = len(d)     # no roads: sea or forest
    if n: defaults(d, t); lidar(d, t); d = clear(d, t); finish(d, t)
    else: d = d.assign(e=0., n=0., heading=0., deck=np.nan, measured=False, y=0., arm=np.nan, re=np.nan, rn=np.nan, seed=0, height=0.)
    d, e, names = extras.items(t, d, footprints(t), lidar, CYCLE) if len(t.roads) else (d, d, [])
    kinds = d.kind.value_counts().to_dict(); measured = int(d.measured.fillna(False).sum()) if len(d) else 0
    d = settle(pd.concat([d, e], ignore_index=True), t); n = len(d)
    if len(t.roads): d = decks.lights(d, t)
    head = dict(scale=[SCALE, SY, SCALE], pad=PAD, units=dict(kind=KINDS, height=H, heading='256 steps, compass, direction the front or arm points',
                seed='signal: arm length in 0.1 m; hydrant: cap colour 0 none ' + str(CAPS) + '; meter: 0 single 1 twin 2 plate, +4 filled in; see pipeline/furniture for the rest'))
    up = parts.up(d.y) if len(d) else 0; size = parts.publish('furniture', src, records(d, src, up) if len(d) else b'', head, dict(names=names, **parts.raised(up)))
    print(src, 'first wave', kinds, 'moved out of', n, '| lamps measured', measured, f'| {len(d)} records, {size/1024:.0f} KB, {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
