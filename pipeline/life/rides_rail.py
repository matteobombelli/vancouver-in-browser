"""The railways: SkyTrain (Expo, Millennium, Canada Line), West Coast Express and freight, as trips for pipeline/life/rides.py.
Real: tracks, rails, stations, which way each track is run; from TransLink's timetable of a weekday (pipeline/life/timetable.py): the pattern of departures between 8 and 9 h, the minutes from stop to stop, how many trains in each hour of the day, the destinations.
Invented: the seconds within a minute, the freight trains' errands, the crossover north of Braid (none is mapped) and that the West Coast Express goes straight back, one train an hour."""
import numpy as np, geopandas as gpd, shapely, shapely.ops
from pipeline.common.grid import WORK
from pipeline.life.rides_cast import lines_of, world
from pipeline.life.rides_move import Timed, go, hermite
from pipeline.life.rides_track import Track, drawn, net, region, way
WRONG = [(506285, 5449785, 170, 17.5)]          # rails drawn on the roof over New Westminster station: (e, n, radius, those above this height don't count)
STILL = dict(ca=43, cb=76, cc=74, cd=75, ea=132, eb=137, ec=133, ed=139, ma=226, mb=227)      # rows in osm_routes
def join(*parts):
    out = parts[0]
    for q in parts[1:]:
        k = np.hypot(*(out-q[0]).T).argmin(); assert np.hypot(*(out[k]-q[0])) < 1, 'parts do not meet'; out = np.r_[out[:k], q]
    return out
def cut(c, a=None, b=None):
    """The part of a line between the points nearest to a and b."""
    g = shapely.LineString(c); f = lambda p, d: d if p is None else g.project(shapely.Point(p)); return shapely.get_coordinates(shapely.ops.substring(g, f(a, 0), f(b, g.length)))
def clip(c, R): g = shapely.intersection(shapely.LineString(c), R); return shapely.get_coordinates(max(shapely.get_parts(g), key=lambda q: q.length))
def courses():
    """-> {name: Track}, the triangles they were laid on."""
    o = gpd.read_parquet(WORK/'vec/osm_routes.parquet').geometry; r = gpd.read_parquet(WORK/'vec/osm_rail.parquet'); R = region(); S, G = net(r.geometry[r['class'].eq('subway')].values), net(r.geometry[r['class'].eq('standard_gauge')].values)
    L = {k: lines_of(o[i]) for k, i in STILL.items()}; tail = (492047, 5459149); clark = (493989, 5457086); far = (505090, 5455740)
    for k in ('ea', 'ec'): L[k] = join(L[k], way(S, L[k][-1], tail))                                      # Waterfront: on into the tail track, back out to the other platform
    for k in ('eb', 'ed'): L[k] = join(way(S, tail, L[k][0]), L[k])
    L['ma'] = join(L['ma'], way(S, (494345, 5456987), clark)); L['mb'] = join(way(S, L['ma'][-1], (494345, 5456983)), cut(L['mb'], (494345, 5456983)))    # VCC-Clark: the crossover behind the station
    b, a = shapely.LineString(L['ed']), shapely.LineString(L['ec']); on = lambda g, s: shapely.get_coordinates(g.interpolate(s)); q = b.project(shapely.Point(508536, 5453390))+150          # Braid: trains go on past the crossover and come back on the other track
    u = np.linspace(0, 1, 26); e = 3*u**2-2*u**3; one = np.concatenate([on(b, q+60-60*g) for g in u]); two = np.concatenate([on(a, a.project(shapely.Point(p))) for p in one]); over = one*(1-e)[:, None]+two*e[:, None]; L['bd'] = np.r_[shapely.get_coordinates(shapely.ops.substring(b, q+190, q+61)), over, cut(L['ec'], over[-1])[1:]]
    west = way(S, L['ed'][-1], (504900, 5455739)); L['ed'] = join(L['ed'], west); L['ec'] = join(way(S, west[-1], L['ec'][0]), L['ec'])               # Production Way: the crossover 750 m west of it
    L |= {'f1': way(G, (495482, 5461480), (505914, 5446851)), 'f2': way(G, (509378, 5459799), (493511, 5459071)), 'f3': way(G, (508854, 5451105), (502300, 5449280)), 'f4': way(G, (493396, 5457762), (505914, 5446851)), 'w': lines_of(o[140])}
    L = {k: clip(c, R) for k, c in L.items()}; dug = shapely.union_all(r.geometry[r.is_tunnel.astype(bool)].buffer(1.5).values); shapely.prepare(dug); D, H = drawn(L.values())
    return {k: Track(c, D, H, dug, .1 if k[0] in 'cem' else .04, wrong=WRONG) for k, c in L.items()}, D
def platforms(T, D):
    """{line: [(name, metres where the middle of the platform is, side with the doors: 1 right, -1 left)]}, as the platforms are drawn."""
    st = gpd.read_parquet(WORK/'vec/osm_route_stops.parquet').set_index('id'); o = gpd.read_parquet(WORK/'vec/osm_routes.parquet'); keep = D.of('landmarks', 'bridges'); out = {}; rails = shapely.MultiLineString([T[k].p for k in STILL]); shapely.prepare(rails)
    for k, i in {**STILL, 'w': 140}.items():
        c = T[k]; L = shapely.LineString(c.p); out[k] = []
        for j in o.stops[i]:
            if j not in st.index or L.distance(g := st.geometry[j]) > 8: continue
            s = min(L.project(g), c.d[-1]-92) if k == 'w' else L.project(g)          # the West Coast Express is 177 m long, and its last stop is mapped where the track ends
            u = np.arange(max(s-70, 1), min(s+70, c.d[-1]-1), 1.); at = lambda u: np.c_[np.interp(u, c.d, c.p[:, 0]), np.interp(u, c.d, c.p[:, 1])]; t = at(u+.5)-at(u-.5); t /= np.hypot(*t.T)[:, None]; y = np.interp(u, c.d, c.y); best = (24, s, 0)
            for side in (-1, 1):
                x = world(at(u)+np.c_[t[:, 1], -t[:, 0]]*side*2.6); q, f, h = D.pairs(x[:, 0], x[:, 1]); walk = shapely.dwithin(rails, shapely.points(at(u)+np.c_[t[:, 1], -t[:, 0]]*side*4.9), 1); w = keep[f] & (abs(h-y[q]-.82) < .32) & ~walk[q]; v = np.unique(q[w])          # no platform: the raised walk between two tracks
                if len(v) < 25: continue
                b = max(np.split(v, np.flatnonzero(np.diff(v) > 6)+1), key=len)
                if len(b) > best[0] and abs(u[b].mean()-s) < 45: best = (len(b), u[b].mean(), side)
            out[k].append([st.name[j], *best[1:]])
    for a, b in (('ea', 'eb'), ('ec', 'ed'), ('ma', 'mb'), ('ca', 'cb'), ('cc', 'cd')):          # nothing found: as across the platform, else on the right
        side = {}
        for k in (a, b): side |= {n: v for n, _, v in out[k] if v}
        for k in (a, b): out[k] = [(n, s, v or side.get(n, 1)) for n, s, v in out[k]]
    return out
class Plan:
    """What TransLink's timetable says about the line that runs along a course: the stops on it (metres), `at` (seconds from the first stop), `starts` (seconds after midnight), `hour` (trips in each hour), `to`."""
    lines = None
    def __init__(s, c, to=None):
        if Plan.lines is None: g = gpd.read_parquet(WORK/'vec/gtfs_lines.parquet'); g = g[g['mode'].isin(['train', 'west coast express']) & (g.starts.map(len) > 4)]; q = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet').set_index('id').geometry; Plan.lines = [(r, shapely.points([(q[x].x, q[x].y) for x in r.stops])) for r in g.itertuples()]
        L = shapely.LineString(c.p); best = None
        for r, p in Plan.lines:
            if to and r.to != to: continue
            d = shapely.line_locate_point(L, p); near = (shapely.distance(L, p) < 60) & (d > 1) & (d < L.length-1); k = np.flatnonzero(near)
            if len(k) > 1 and (np.diff(d[k]) > 0).all() and (best is None or (len(k), len(k) == len(p), len(r.starts)) > best[0]): best = ((len(k), len(k) == len(p), len(r.starts)), r, d[k], np.array(r.at)[k])
        _, r, s.s, s.at = best; s.starts, s.hour, s.to = np.array(r.starts), np.array(r.hour), r.to; s.row = r
    def when(s, q): i = abs(s.s-q).argmin(); return float(s.at[i]) if abs(s.s[i]-q) < 90 else None
    def phase(s, every):
        """The seconds of a cycle of `every` s at which trains leave the first stop in the busy hour."""
        x = s.starts[(s.starts > 7.5*3600) & (s.starts < 9*3600)] % every; v, n = np.unique(x, return_counts=True); m = max(int(round(((s.starts >= 8*3600) & (s.starts < 9*3600)).sum()*every/3600)), 1); return sorted(v[np.argsort(-n, kind='stable')[:m]].tolist())
class Trip(Timed):
    """Something that goes somewhere: legs [(course, 1 or -1, knots)] one after the other, doors [(from, to, side)] in seconds, signs: what its front says on each leg."""
    def __init__(s, long): s.long, s.legs, s.doors, s.signs, s.left, s.T = long, [], [], [], {}, 0.
    def leg(s, c, here, there, stops=(), wait=0., sign='', **o):
        """stops: [(metres, seconds, side)] or, to keep a timetable, [(metres, seconds, side, seconds by the timetable, name)]."""
        if len(stops) and len(stops[0]) > 3: o['limit'] = pace(c, stops, s.long, o.get('top', 22.2)); o['top'] = 24.; o.setdefault('side', 1.35)
        k = go(c.p, c.d, here, there, [(q[0], q[1]) for q in stops], long=s.long, **o); k[:, 0] += s.T
        for q, w, side, *more in stops:
            i = np.flatnonzero((abs(k[:, 1]-q) < .02) & (k[:, 2] == 0))
            if side: s.doors.append((k[i[0], 0]+2, k[i[-1], 0]-3, side))
            if more: s.left[c.name, more[1]] = (k[i[-1], 0], more[0])          # when it leaves, and when it should, counted from the first stop of the line
        if wait: k = np.r_[k, [[k[-1, 0]+wait, k[-1, 1], 0]]]
        s.legs.append((c, 1 if there > here else -1, k)); s.signs.append(sign); s.T = k[-1, 0]; return s
    def delay(s, more):
        """Waits longer at the first stop of the way back."""
        k = s.legs[1][2]; i = int(np.flatnonzero((k[1:, 2] == 0) & (k[:-1, 2] == 0) & (abs(np.diff(k[:, 1])) < .02))[0])+1; t = k[i, 0]; k[i:, 0] += more; s.doors = [(a+more*(a > t), b+more*(b > t-9), v) for a, b, v in s.doors]; s.T += more
def pace(c, stops, long, top):
    """-> the speed limit along the course with which a train leaves every stop when the timetable says so (its minutes are whole ones; what one stretch cannot make up the next one does)."""
    v, late = np.full(len(stops)-1, top), 0.
    for i, (a, b) in enumerate(zip(stops, stops[1:])):
        if a[3] is None or b[3] is None: continue
        want = b[3]-a[3]-b[1]-late; run = lambda u: go(c.p, c.d, a[0], b[0], top=u, long=long, side=1.35)[-1, 0]; lo, hi = 7., 24.
        for _ in range(9): m = (lo+hi)/2; lo, hi = (m, hi) if run(m) > want else (lo, m)
        v[i] = hi; late = run(hi)-want
    at = np.array([q[0] for q in stops]); return lambda s: np.r_[top, v, top][np.searchsorted(at, s)]
def here(c, p): return float(shapely.LineString(c.p).project(shapely.Point(p)))
def skytrain(T, P, say=print):
    """The errands of the three lines -> [(name, Trip, seconds between two trains, [start seconds in that cycle], trains in each hour of the day)]. A train comes from and goes to a tunnel, or where the region ends."""
    out = []; far = lambda c, s: (np.interp(s, c.d, c.p[:, 0]), np.interp(s, c.d, c.p[:, 1])); spot = lambda k, n: next(s for m, s, _ in P[k] if m.startswith(n))
    P = {**P, 'bd': [(n, here(T['bd'], far(T['ec'], s)), v) for n, s, v in P['ec'] if s > spot('ec', 'Braid')-1]}
    for k, c in T.items(): c.name = k
    stops = lambda k, p, a, b: [(s, 25., v, p.when(s), n) for n, s, v in P[k] if a < s < b]; shift = lambda t, k: float(np.median([w-l for (c, _), (l, w) in t.left.items() if c == k and w is not None]))
    def way_(name, k, a, b, every, long, **o): p = Plan(T[k]); t = Trip(long); t.leg(T[k], a, b, stops(k, p, a, b), sign=p.to, **o); x = shift(t, k); out.append((name, t, every, [(q+x) % every for q in p.phase(every)], p.hour))
    def errand(name, k, a, turn, back, end, every, long, to=None, v0=12., v1=12.):
        """Out along course k to `turn`, and back along the course `back`; at the first stop there it waits until its time has come."""
        p, q = Plan(T[k], to), Plan(T[back]); c, e = T[k], T[back]; t = Trip(long); S = stops(k, p, a, turn+1); last = S.pop() if abs(S[-1][0]-turn) < 1 else None; begin = p.phase(every)[0]
        t.leg(c, a, turn, S, 0. if last else 8., p.to, v0=v0); x = begin+shift(t, k); s = here(e, far(c, turn)); B = stops(back, q, s-1, end); (f, _, side, at, n), *rest = B; run = go(e.p, e.d, s, f, long=long)[-1, 0] if f > s+2 else 0.; dwell = (q.phase(every)[0]+at-x-t.T-run) % every; dwell = 25. if dwell > every-45 else max(dwell, 25.)          # late by less than a minute
        if run: t.leg(e, s, end, [(f, dwell, side, at, n), *rest], sign=q.to, v1=v1)
        else: t.legs[-1] = (c, 1, np.r_[t.legs[-1][2], [[t.T+dwell, turn, 0.]]]); t.doors.append((t.T+2, t.T+dwell-3, last[2])); t.T += dwell; t.leg(e, s, end, rest, sign=q.to, v1=v1)
        out.append((name, t, every, [x % every], p.hour)); say(f'    {name}: {p.to}, waits {dwell:.0f} s, back to {q.to}; {t.T:.0f} s in all, one every {every} s')
    E, M, C = 85., 68., 41.; way_('kg', 'eb', spot('eb', 'Granville')+230, T['eb'].d[-1]+E/2, 720, E, v0=12., v1=15.); way_('ki', 'ea', -E/2, spot('ea', 'Granville')-230, 720, E, v0=15., v1=12.)          # in the tunnel west of Stadium nobody sees them
    errand('pw', 'ed', spot('ed', 'Granville')+230, here(T['ed'], (505167, 5455739))+E/2+12, 'ec', spot('ec', 'Granville')-230, 720, E, 'Production Way-University')
    errand('bd', 'ed', spot('ed', 'Granville')+230, here(T['ed'], T['bd'].p[0])-1, 'bd', spot('bd', 'Granville')-230, 720, E, 'Braid')
    # Waterfront: every train of the timetable comes out of the tunnel, on the two sides of the platform in turn, and goes back into it; that it is not the one seen at Stadium shows nowhere. Which side a train takes is invented
    go_ = sorted((q, k, i) for k, i in (('kg', Plan(T['eb'])), ('pw', Plan(T['ed'], 'Production Way-University')), ('bd', Plan(T['ed'], 'Braid'))) for q in i.phase(720)) if any(n == 'Waterfront' and v for n, _, v in P['ea']) else []
    for j, (c, x) in enumerate((('ea', -250), ('eb', 250))):
        mine = go_[j::2]; s, side = next((s, v) for n, s, v in P[c] if n == 'Waterfront'); wait = float(np.clip(min((b[0]-a[0]-1) % 720+1 for a, b in zip(mine, mine[1:]+mine[:1]))-80, 25, 100)) if mine else 0.
        for k in sorted({k for _, k, _ in mine}): q, p = [q for q, n, _ in mine if n == k], next(i for _, n, i in mine if n == k); t = Trip(E); t.leg(T[c], s+x, s, wait=wait, sign='Waterfront', v0=10.); t.doors.append((t.T-wait+2, t.T-3, side if x < 0 else -side)); off = t.T; t.leg(T[c], s, s+x, sign=p.to, v1=10.); out.append((k+'ab'[j], t, 720, [(v-off) % 720 for v in q], p.hour*len(q)/len(p.phase(720)))); say(f'    {k+"ab"[j]}: {len(q)} trains to {p.to} wait {wait:.0f} s at Waterfront')
    errand('mi', 'ma', -M/2, here(T['ma'], (494166, 5457031))+M/2+10, 'mb', T['mb'].d[-1]+M/2, 180, M, v0=15., v1=15.)
    for n, a, b in (('yv', 'ca', 'cb'), ('br', 'cd', 'cc')): errand(n, a, P[a][0][1]+150, P[a][-1][1], b, P[b][-1][1]-150, 360, C)
    return out
def commuter():
    """The hours in which a West Coast Express train is under way in the drawn city: 1, else 0."""
    out = np.zeros(24)
    for r, _ in Plan.lines:
        if r.mode != 'west coast express': continue
        end = 'Waterfront' in r.to
        for s in r.starts: a = s+r.at[-1]-1500 if end else s; out[[int(x//3600 % 24) for x in (a, a+1500)]] = 1
    return out.astype(int).tolist()
def freight(T, P, long):
    """The other trains. `long`: length of each -> {name: Trip}."""
    out = {}; c = T['f1']; hole = [c.d[c.deep].min(), c.d[c.deep].max()]; deep = c.d[c.deep]; k = np.flatnonzero(np.diff(deep) > 60); a, b = max(zip(np.r_[deep[0], deep[k+1]], np.r_[deep[k], deep[-1]]), key=lambda q: q[1]-q[0]); m = (a+b)/2; print(f'    Thornton tunnel {a:.0f} to {b:.0f} m of f1')
    slow = dict(top=11., a=.25, side=.6); L = long['f1a']; t = Trip(L); t.leg(c, min(m, a+L/2+30), L/2+20, wait=240., v0=8., **slow); t.leg(c, L/2+20, min(m, a+L/2+30), v1=8., **slow); out['f1a'] = t
    L = long['f1b']; t = Trip(L); s = max(m, b-L/2-30); t.leg(c, c.d[-1]+L/2, s, wait=60., v0=8., **slow); t.leg(c, s, c.d[-1]+L/2, v1=8., **slow); out['f1b'] = t
    for n in ('f2', 'f3'): c = T[n]; L = long[n]; t = Trip(L); t.leg(c, -L/2, c.d[-1]-L/2-25, wait=180., v0=8., **slow); t.leg(c, c.d[-1]-L/2-25, -L/2, v1=8., **slow); out[n] = t
    c = T['f4']; f = shapely.LineString(T['f1'].p); near = shapely.distance(shapely.points(c.p), f) < 8; x = c.d[np.flatnonzero(near)[0]]; L = long['f4']; t = Trip(L); t.leg(c, L/2+20, x-L/2-60, wait=150., **slow); t.leg(c, x-L/2-60, L/2+20, wait=300., **slow); out['f4'] = t
    c = T['w']; L = long['w']; t = Trip(L); s = min(P['w'][-1][1], c.d[-1]-L/2-1); t.leg(c, -L/2, s, [(q, 40., v or 1) for _, q, v in P['w'][:-1] if q > 100], 240., v0=15., top=19., a=.5, sign='Waterfront'); t.doors.append((t.T-236, t.T-6, P['w'][-1][2] or 1)); t.leg(c, s, -L/2, v1=15., top=19., a=.5, sign='Mission'); out['w'] = t
    return out
