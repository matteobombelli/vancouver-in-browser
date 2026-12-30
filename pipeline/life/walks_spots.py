"""For pipeline.life.walks: places to stand, sit, lie, wait, play and work -> rows (xy, facing in compass degrees, act, seat in cm, rhythm, group, use), what each is in LIFE.md.
REAL is where: stops, benches, café sets, lawns, beaches, playgrounds, pitches with their sport, dog parks, gardens, docks, doors. INVENTED is how many, in what groups and what they do; the hour thins them out in the simulation.
Every place keeps clear of things: 0.4 m from what stands, 0.35 m from the kerb, never in the way's own middle where that is narrow."""
import json, numpy as np, pandas as pd, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, WORK, parse
from pipeline.life.walks_ground import pieces
from pipeline.life.walks_net import BRIDGE, CROSSING, PATH, SEAWALL, SIDEWALK, SQUARE, sea as open_water, unit
from pipeline.streets.ways import U, area, minus, polygons
ACT = 'walk|run|stand|phone|talk|listen|sit|sit forward|sit on ground|lie|wave|eat|lean|play guitar|throw|kick|crouch|swing|stretch|work|push|lead dog|drink|read|dance|jump|point|hold rail|type|carry|smoke break|bend'.split('|')          # as in viewer/src/layers-lib/life/people/kinds.ts
act = ACT.index
WALK, LEISURE, EVENING = 0, 1, 2
BUS, CHILD, JOB = 1, 2, 3
SPARE = 8                                                            # waiting places laid out beyond those a stop needs
turn = lambda v: np.degrees(np.arctan2(v[..., 0], v[..., 1])) % 360              # compass degrees of a direction
ahead = lambda a: np.stack([np.sin(np.radians(a)), np.cos(np.radians(a))], -1)

class Places:
    def __init__(s, w):
        s.w, s.S = w, w.S; s.e0, s.n0 = w.e0, w.n0; s.rows, s.groups = [], 0; s.rng = np.random.default_rng(int(s.e0*7+s.n0)); s.box = shapely.box(s.e0, s.n0, s.e0+SRC, s.n0+SRC); s.used = []
        for f in (s.stops, s.benches, s.cafes, s.talk, s.view, s.doorsteps, s.busker, s.children, s.games, s.dogs, s.lawns, s.gardens, s.docks): f()
    def group(s): s.groups += 1; return s.groups
    def add(s, xy, face, what, seat=0, rhythm=WALK, group=0, use=0, want=0, rank=0): s.rows.append((np.asarray(xy, float), float(face) % 360, what if isinstance(what, int) else act(what), seat, rhythm, group, use, want, rank)); s.used.append(xy)          # want: of this group only so many are taken, by rank: the rest are spare, for places too near a lane (walks.over)
    def ring(s, c, n, r, what, rhythm=WALK, use=0, clear=.4, off=None):
        """n people round c who face each other, if there is room for all. -> done?"""
        a = (s.rng.random()*360 if off is None else off)+np.arange(n)*360/n+s.rng.uniform(-14, 14, n); p = np.asarray(c)+ahead(a)*r
        if not s.free(p, clear).all() or not s.leaves(p): return False
        g = s.group() if n > 1 else 0
        for q, b, k in zip(p, a, range(n)): s.add(q, b+180+s.rng.uniform(-12, 12), what[k % len(what)], 0, rhythm, g, use)
        return True
    def past(s, p, need=1.2):
        """Is there a strip of `need` metres left for those who walk by, to the right and to the left of each point? -> two rows of truth"""
        if not hasattr(s, 'lineT'): s.line = [w for w in s.w.ways if not w.up]; s.lineT = shapely.STRtree([w.g for w in s.line])
        p = np.asarray(p, float).reshape(-1, 2); out = np.ones((2, len(p)), bool); i, j = s.lineT.query_nearest(shapely.points(p), max_distance=4.5, all_matches=False)
        for i, j in zip(i, j):
            w = s.line[j]; V = w.V; d = np.r_[0, np.cumsum(np.hypot(*np.diff(V[:, :2], axis=0).T))]; x = w.g.project(shapely.Point(p[i])); f = lambda x, c: np.interp(x, d, V[:, c]); a, b = np.array([f(max(x-.4, 0), 0), f(max(x-.4, 0), 1)]), np.array([f(min(x+.4, d[-1]), 0), f(min(x+.4, d[-1]), 1)]); t = unit(b-a); o = (p[i]-(a+b)/2)@np.array([-t[1], t[0]]); l, r = f(x, 3), f(x, 4)
            if -r-.3 < o < l+.3: out[:, i] = o+r >= need, l-o >= need          # the band is for the middle of a person; a body takes .25 on either side
        return out
    def leaves(s, p, need=1.2): a, b = s.past(p, need); return a.all() or b.all()
    def free(s, p, clear=.4, apart=.6, wet=.5):
        p = np.asarray(p, float).reshape(-1, 2); ok = s.w.room(p, clear) & ~np.isin(np.arange(len(p)), s.S.water_.query(shapely.points(p), predicate='dwithin', distance=wet)[0])
        if s.used: ok &= cKDTree(np.array(s.used)).query(p)[0] > apart
        return ok
    def use(s, *kinds): g = s.S.load('osm_land_use'); return g[g['class'].isin(kinds) & g.geom_type.isin(['Polygon', 'MultiPolygon'])]
    def near(s, layer, p, r):
        """How many shops there are within r of each point."""
        if not hasattr(s, 'shopT'): s.shopT = s.w.shopT
        return s.shopT.query_ball_point(np.asarray(p, float).reshape(-1, 2), r, return_length=True) if s.shopT is not None else np.zeros(len(np.asarray(p).reshape(-1, 2)))
    def inside(s, p): p = np.asarray(p, float).reshape(-1, 2); return (p[:, 0] >= s.e0) & (p[:, 0] < s.e0+SRC) & (p[:, 1] >= s.n0) & (p[:, 1] < s.n0+SRC)
    def scatter(s, g, n):
        """Up to n random points in polygons."""
        g = shapely.intersection(g, s.box)
        if g.is_empty or n < 1: return np.zeros((0, 2))
        x0, y0, x1, y1 = g.bounds; k = min(int(n*(x1-x0)*(y1-y0)/max(g.area, 1)*1.4)+4, 60000); p = np.c_[s.rng.uniform(x0, x1, k), s.rng.uniform(y0, y1, k)]; shapely.prepare(g); return p[shapely.contains_xy(g, *p.T)][:n]

    # ---- on the street
    def stops(s):
        """Where people wait for the bus: behind the pole, seen from the way the bus comes, one behind the other along the kerb and in a second row; more where more routes stop."""
        import geopandas as gpd
        kind, P, z, head, seed = s.w.own(('bus_stop',)); G = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet').geometry; G = np.c_[G.x, G.y]; G = G[s.inside(G)]; G = G[cKDTree(P).query(G)[0] > 25] if len(P) else G; P = np.r_[P, G]          # the drawn poles, and TransLink's stops that have none
        R = pd.read_parquet(WORK/'vec/osm_routes.parquet', columns=['mode', 'stops']); R = R[R['mode'].isin(['bus', 'trolleybus', 'share_taxi'])]; many = pd.Series(np.concatenate(R.stops.to_numpy())).value_counts(); st = gpd.read_parquet(WORK/'vec/osm_route_stops.parquet'); st = st[st.id.isin(many.index)]; Q = np.c_[st.geometry.x, st.geometry.y]; n = many.reindex(st.id).to_numpy(); k = s.near('shop', P, 400) if len(P) else []
        for p, busy in zip(P, k):
            d = np.hypot(*(Q-p).T); routes = int(n[d < 18].sum()) if (d < 18).any() else 1; i = s.S.road_.nearest(shapely.Point(p)) if len(s.S.road) else None
            if i is None: continue
            q = shapely.get_coordinates(shapely.shortest_line(shapely.Point(p), s.S.road[i]))[-1]; v = q-p; w = np.hypot(*v)
            if w < .05 or w > 6: continue
            v = v/w; back = np.array([-v[1], v[0]]); k = np.array([(a, b) for b in np.arange(.55, 4.2, .3) for a in np.arange(.8, 14, .75)]); c = q-v*k[:, 1:]+back*k[:, :1]; most = int(min(2+routes+(busy > 40)*3+(busy > 150)*4, 14)); ok = s.free(c, apart=.3); c, k = c[ok], k[ok]; best = []
            for need, top in ((1.2, most), (.8, 2)):                  # a row along the kerb or one along the wall, whichever holds more: people can always pass
                for side in s.past(c, need) if len(c) else ():
                    m = np.flatnonzero(side); pick = []
                    if not len(m): continue
                    out = k[m, 1]-k[m, 1].min() if k[m, 1].mean() <= k[:, 1].mean() else k[m, 1].max()-k[m, 1]
                    for x in m[np.argsort(out*3+k[m, 0]*.4, kind='stable')]:
                        if len(pick) < top+SPARE and all(np.hypot(*(c[x]-c[y])) > .7 for y in pick): pick.append(x)
                    if min(len(pick), top) > min(len(best), top): best, want = pick, top
                if best: break
            g = s.group(); f = turn(v)
            for j, x in enumerate(sorted(best, key=lambda x: k[x, 0])): s.add(c[x], f+((j*37) % 70-35), 'phone' if j % 3 == 1 else 'stand', group=g, use=BUS, want=want, rank=best.index(x))          # nearest the front door first
    def benches(s):
        kind, P, z, head, seed = s.w.own(('bench', 'bench_stop'))
        for p, h in zip(P, head):
            a = np.radians(h); side = np.array([np.cos(a), -np.sin(a)]); f = ahead(h); g = s.group()
            for o in (-.42, .42): s.add(p+side*o+f*.02, h, 'sit', 45, LEISURE, g)
    def cafes(s):
        """Both chairs of every café set on the sidewalk, facing the table."""
        from pipeline.common import parts as layer
        from pipeline.shops.pack import CAFE
        r, h = layer.read('shops', s.w.src); r = r[r['kind'] == CAFE] if len(r) else r
        if not len(r): return
        a = r['yaw']*2*np.pi/65536; side = np.c_[np.cos(a), np.sin(a)]; p = np.c_[s.e0-h['pad']+r['x']/h['xz'], s.n0+SRC+h['pad']-r['z']/h['xz']]; ok = s.inside(p)
        for c, v in zip(p[ok], side[ok]):
            g = s.group()
            for o in (-.55, .55): s.add(c+v*o, turn(-v*o), 'sit', 47, EVENING, g)
    def beside(s, w, every, least):
        """Points along a way at the edge of its band, on the roomier side, where at least `least` metres are free in all. -> points, direction towards the way"""
        V = w.V; d = np.r_[0, np.cumsum(np.hypot(*np.diff(V[:, :2], axis=0).T))]
        if d[-1] < 6: return []
        n = max(int(d[-1]/every+s.rng.random()), 0); at = np.sort(s.rng.uniform(3, d[-1]-3, n)) if n else []; out = []
        for x in at:
            f = lambda c: np.interp(x, d, V[:, c]); p = np.array([f(0), f(1)]); q = np.array([np.interp(min(x+.5, d[-1]), d, V[:, 0]), np.interp(min(x+.5, d[-1]), d, V[:, 1])]); t = unit(q-p); nrm = np.array([-t[1], t[0]]); l, r = f(3), f(4)
            if l+r >= least: k = 1 if l > r else -1; out.append((p+nrm*k*max(l, r), -nrm*k, t))
        return out
    def talk(s):
        """Small groups that stop to talk before shops, on squares and at schools."""
        for w in s.w.ways:
            c = s.w.busy[w.row]
            if w.kind not in (SIDEWALK, SQUARE, PATH, SEAWALL) or w.verge or w.up or c < 2.5: continue
            for p, v, t in s.beside(w, max(1100/c, 28), 2.2):
                n = int(s.rng.choice([2, 2, 2, 3, 3, 4])); s.ring(p+v*(.1+.12*n), n, .34+.09*n, ['talk', 'listen', 'talk', 'listen'], EVENING if w.kind == SQUARE else WALK, clear=.35)
            for p, v, t in s.beside(w, max(1500/c, 40), 1.6):         # one who looks at a phone, out of the way
                if s.free(p)[0] and s.leaves(p): s.add(p, turn(v)+s.rng.uniform(-50, 50), s.rng.choice(['phone', 'stand', 'phone', 'drink']))
    def view(s):
        """At the water's edge of the seawall and of piers: looking out, hands on the rail where there is one."""
        sea = open_water(s.w.src)
        if not len(sea): return
        T = shapely.STRtree(sea); rail = s.w.F.thing[np.isin(s.w.F.kind, ('fence', 'handrail'))]; RT = shapely.STRtree(rail)
        for w in s.w.ways:
            if w.kind == CROSSING or w.verge or w.up or w.L < 12: continue
            m = w.g.interpolate(.5, normalized=True); i = T.query_nearest(m, max_distance=14, all_matches=False)
            if not len(i) or w.kind not in (SEAWALL, PATH, SQUARE): continue
            for p, v, t in s.beside(w, 75, 1.4):
                q = shapely.get_coordinates(shapely.shortest_line(shapely.Point(p), sea[T.nearest(shapely.Point(p))]))[-1]; to = unit(q-p)
                if np.hypot(*(q-p)) < .3 or np.hypot(*(q-p)) > 14: continue
                f = lambda x: np.array([np.interp(x, [0, 1], [a, b]) for a, b in zip(p, q)]); L = shapely.LineString([p, q]); hit = RT.query(L, predicate='intersects') if len(rail) else []
                if len(hit): x = min(L.project(shapely.Point(shapely.get_coordinates(shapely.intersection(L, rail[j]))[0])) for j in hit); p, a = p+to*max(x-.42, 0), 'hold rail'; c = .15; wet = .05
                else: a, c, wet = s.rng.choice(['stand', 'point', 'phone']), .4, .5
                g = s.group() if s.rng.random() < .5 else 0; side = np.array([to[1], -to[0]])
                for k in range(2 if g else 1):
                    x = p+side*.75*k
                    if s.free(x, c, wet=wet)[0] and not s.S.on('road', np.array([shapely.Point(x).buffer(.1)], object))[0]: s.add(x, turn(to)+s.rng.uniform(-15, 15), a, 0, LEISURE, g)
    def doorsteps(s):
        """Beside the doors of offices and shops: a cigarette, a call, someone who waits and leans on the wall."""
        D = s.w.door
        for k in np.flatnonzero(D.kind < 2)[::7 if len(D.kind) < 900 else 11]:
            f = ahead(D.face[k]); side = np.array([f[1], -f[0]])*s.rng.choice([-1, 1]); p = D.xy[k]-f*.12+side*1.5
            if s.free(p, .28)[0] and s.leaves(p): s.add(p, D.face[k]+s.rng.uniform(-10, 10), s.rng.choice(['phone', 'smoke break', 'stand', 'drink']), 0, WALK if D.kind[k] else EVENING)
    def busker(s):
        """One or two in the busiest places, with a few who listen."""
        for w in sorted((w for w in s.w.ways if s.w.busy[w.row] > 18 and w.kind in (SIDEWALK, SQUARE, SEAWALL) and not w.up and w.L > 15), key=lambda w: -s.w.busy[w.row])[:40]:
            if s.playing > 1: break
            for p, v, t in s.beside(w, 8, 3.2):
                c = p-v*.05; a = turn(v)+np.array([-38, 0, 38]); q = c+ahead(a)*2.1
                if s.free(np.vstack([c, q]), .3).all() and s.leaves(np.vstack([c, q]), 1.) and all(np.hypot(*(c-o)) > 250 for o in s.where):
                    g = s.group(); s.add(c, turn(v), 'play guitar', 0, EVENING, g, JOB); [s.add(x, b+180, k, 0, EVENING, g) for x, b, k in zip(q, a, ('listen', 'stand', 'listen'))]; s.playing += 1; s.where.append(c); break
    playing, where = 0, []

    # ---- parks, beaches, play
    def flat(s, p):
        """Points where the ground is no steeper than 1 in 5."""
        z = [s.w.G(p+np.array(d)) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))]; return np.hypot(z[0]-z[1], z[2]-z[3])/2 < .2
    def children(s):
        for g in s.use('playground', 'water_park').geometry.values:
            n = int(np.clip(g.area/45, 3, 12)); p = s.scatter(g.buffer(-.8), n*3); p = p[s.free(p, .45, 1.)][:n] if len(p) else p; c = shapely.get_coordinates(g.centroid)[0]
            for x in p: s.add(x, s.rng.random()*360, s.rng.choice(['crouch', 'jump', 'stand', 'throw', 'sit on ground', 'dance']), 0, LEISURE, 0, CHILD)
            e = s.scatter(minus(g.buffer(1.5), g.buffer(-.5)), 12); e = e[s.free(e, .4, 1.)][:max(n//3, 1)] if len(e) else e
            for x in e: s.add(x, turn(c-x), s.rng.choice(['stand', 'phone', 'talk']), 0, LEISURE)
    def games(s):
        """On real pitches, by their sport; not on all of them."""
        T = s.use('pitch')
        for g, tag in zip(T.geometry.values, T.source_tags):
            if s.rng.random() > .62 or not s.box.contains(g.centroid): continue
            t = json.loads(tag) if isinstance(tag, str) else {}; sport = str(t.get('sport')).split(';')[0]; r = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g))[:4]; c = r.mean(0); a, b = r[1]-r[0], r[2]-r[1]; a, b = (a, b) if np.hypot(*a) > np.hypot(*b) else (b, a); la, lb = np.hypot(*a), np.hypot(*b); u, v = a/max(la, 1e-6), b/max(lb, 1e-6); P = []
            if sport in ('tennis', 'pickleball', 'badminton', 'beachvolleyball', 'volleyball', 'table_tennis'):
                n = 4 if sport != 'tennis' or s.rng.random() < .35 else 2; k = .42 if sport == 'tennis' else .3
                for e in (-1, 1):
                    for j in range(n//2): o = 0 if n == 2 else (j-.5)*.45; P.append((c+u*e*k*la+v*(o*lb+s.rng.uniform(-.8, .8)), turn(-u*e), 'throw' if (j+(e > 0)) % 2 else 'stand'))
            elif sport == 'basketball':
                e = s.rng.choice([-1, 1]); h = c+u*e*(la/2-1.3)
                for j, q in enumerate(s.rng.permutation(6)[:s.rng.integers(3, 7)]): b_ = -75+q*30; w = -u*e; x = h+(w*np.cos(np.radians(b_))+np.array([-w[1], w[0]])*np.sin(np.radians(b_)))*s.rng.uniform(2.2, 5.5); P.append((x, turn(h-x), ('throw', 'jump', 'stand', 'stand')[j % 4]))
            elif sport in ('soccer', 'multi', 'field_hockey', 'rugby', 'lacrosse', 'american_football', 'mini_soccer', 'cricket') and la > 25:
                m = s.rng.integers(8, 17); ball = c+u*s.rng.uniform(-.25, .25)*la+v*s.rng.uniform(-.2, .2)*lb
                for j in range(m): x = c+u*s.rng.uniform(-.42, .42)*la+v*s.rng.uniform(-.42, .42)*lb if j else ball; P.append((x, turn(ball-x) if j else s.rng.random()*360, 'kick' if j < 2 else 'stand' if j % 3 else 'wave' if j == 9 else 'stand'))
            elif sport in ('baseball', 'softball') and la > 25:
                ball = c
                for j in range(9): x = c+u*s.rng.uniform(-.36, .36)*la+v*s.rng.uniform(-.36, .36)*lb; P.append((x, turn(ball-x), 'throw' if j == 0 else 'crouch' if j == 1 else 'stand'))
            elif sport in ('skateboard', 'bowls', 'boules', 'athletics', 'chess'): P = [(x, s.rng.random()*360, k) for x, k in zip(s.scatter(g.buffer(-1), 5), ('stand', 'talk', 'crouch' if sport != 'athletics' else 'stretch', 'stand', 'stretch'))]
            if not P: continue
            x = np.array([p[0] for p in P]); ok = s.free(x, .4, 1.) & shapely.contains_xy(g, *x.T)
            if ok.sum() < 2: continue
            n = s.group()
            for (q, f, k), o in zip(P, ok):
                if o: s.add(q, f, k, 0, LEISURE, n)
    def dogs(s):
        for g in s.use('dog_park').geometry.values:
            for x in s.scatter(g.buffer(-1.5), int(np.clip(g.area/400, 2, 7))):
                if s.free(x, .5, 3.)[0]: s.ring(x, int(s.rng.choice([1, 2, 2])), .5, ['throw'] if s.rng.random() < .3 else ['talk', 'listen'], LEISURE)
    def lawns(s):
        """People on the grass and on the sand: many where the town is near and the sea in sight, few in a small park far out. One group in some parks does tai chi."""
        poly = lambda g: g[g.geom_type.isin(['Polygon', 'MultiPolygon'])]; land = poly(s.S.load('osm_land')); W = s.S.W; sand = area(land.geometry[land['class'].isin(['beach', 'sand', 'shingle'])].values); parks = area(s.use('park', 'recreation_ground').geometry.values); water = shapely.STRtree(open_water(s.w.src)); room = {True: 200, False: 200}
        no = shapely.STRtree(pieces([*s.use('pitch', 'playground', 'dog_park', 'flowerbed', 'garden', 'golf_course', 'cemetery', 'bunker', 'tee', 'fairway').geometry.values, W.bike, W.lanes, W.service])); wood = shapely.STRtree(pieces(land.geometry[land['class'].isin(['wood', 'forest', 'scrub', 'wetland'])].values))
        clear = lambda p, t, d: ~np.isin(np.arange(len(p)), t.query(shapely.points(p), predicate='dwithin', distance=d)[0]) if len(t.geometries) else np.ones(len(p), bool)
        jobs = [(q, True) for q in polygons(sand)]+[(q, False) for q in polygons(minus(parks, sand))]; jobs.sort(key=lambda j: -j[0].area*j[1]-1e-3*j[0].area)
        for q, beach in jobs:
            q = shapely.intersection(q, s.box)
            if q.area < 300 or room[beach] <= 0: continue
            c = shapely.get_coordinates(shapely.point_on_surface(q)); town = min(s.near('shop', c, 900)[0]/250, 1.); by_sea = len(water.query(q, predicate='dwithin', distance=60)) > 0; one = (110 if beach else 450)/(.12+town*(1.6 if by_sea or beach else .8))
            p = s.scatter(q, int(np.clip(q.area/12, 150, 4000))); all_ = max(len(p), 1); p = p[clear(p, no, 1.2) & clear(p, s.S.hard_, 2.2) & clear(p, s.S.road_, 2.2) & (beach | clear(p, wood, 1.2))] if len(p) else p; p = p[s.flat(p)] if len(p) else p; free = q.area*len(p)/all_; n = int(min(free/one+s.rng.random(), room[beach]/2.2, 90))
            for x in p:
                if n < 1: break
                m = int(s.rng.choice([1, 1, 2, 2, 2, 3, 4])); had = len(s.rows)
                if m == 1: s.free(x, .9, 2.)[0] and s.add(x, s.rng.random()*360, s.rng.choice(['lie', 'sit on ground', 'sit on ground']), 0, LEISURE)
                elif s.free(x, 1.4, 2.5)[0]: s.ring(x, m, .55+.12*m, ['sit on ground', 'sit on ground', 'lie', 'sit on ground'] if m < 3 else ['sit on ground'], LEISURE, clear=.4)
                n -= len(s.rows) > had; room[beach] -= len(s.rows)-had
            if not beach and free > 4000 and s.rng.random() < .3:
                for x in p[::-1][:12]:
                    f = s.rng.random()*360; u, v = ahead(f), ahead(f+90); P = np.array([x+u*a*1.9+v*b*1.9 for a in (0, 1) for b in (-1, 0, 1)])
                    if s.free(P, .6, 1.).all() and clear(P, s.S.hard_, .5).all() and s.flat(P).all(): k = s.group(); [s.add(y, f, 'stretch', 0, WALK, k) for y in P]; break
    def gardens(s):
        for g in s.use('allotments', 'garden', 'plant_nursery', 'greenhouse_horticulture').itertuples():
            if g.geometry.area < 120 or s.rng.random() > (.9 if g[3] == 'allotments' else .25): continue
            for x in s.scatter(g.geometry.buffer(-.6), 1+int(g.geometry.area > 1500)):
                if s.free(x, .4, 2.)[0]: s.add(x, s.rng.random()*360, s.rng.choice(['bend', 'crouch', 'work']), 0, LEISURE, 0, JOB)
    def docks(s):
        """At work in the port, in yards and on building sites."""
        n = 0
        for g in sorted(s.use('industrial', 'construction', 'railway', 'works', 'brownfield').geometry.values, key=lambda g: -g.area):
            p = s.scatter(g.buffer(-3), int(min(g.area/3500, 8))+1); p = p[s.free(p, .8, 4.)] if len(p) else p
            for x in p:
                if n > 24: return
                n += 1
                if s.rng.random() < .35: s.ring(x, 2, .5, ['talk', 'point'], WALK, JOB)
                else: s.add(x, s.rng.random()*360, s.rng.choice(['work', 'work', 'carry', 'stand', 'phone']), 0, WALK, 0, JOB)
