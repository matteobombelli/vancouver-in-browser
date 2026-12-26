"""Everything that runs on a fixed course: SkyTrain, trains, SeaBus and ferries, small boats, seaplanes, airliners. For the whole region at once.
usage: python -m pipeline.life.rides -> viewer/public/tiles/rides/all.bin (+ index.json)          check: python -m pipeline.life.rides_check
Nothing is simulated: where a thing is follows from day.u.uDayTime alone (seconds, wraps at 3600). A RUN sets off at second `start` of every `every` seconds and follows a TRIP; a trip may take longer than an hour, then several of its trains are about at once. A trip is one or more LEGS, each a COURSE (a polyline) with KNOTS (time, metres, speed) and the cubic between them. A GANG says which bodies go along together.
Arrays (table.py; the viewer half is viewer/src/layers-lib/life/rides/course.ts):
  course0 u4 (C+1), at i4 (C, 3) cm, to i2 (n, 2) cm   points of each course: its first point (world x, height, z), then steps (x, z) from point to point (the first step is 0). Trains: the rail's head. Boats: the water. Aircraft: the wheels
  fly u1 (C)                                           0 = it stays at its height (boats), 2 = the steps in height are in `up` (trains), 1 = they are in `rise`, and its metres are measured in three dimensions (aircraft)
  up i1 (n of the 2s) cm, rise i2, tilt i1 (n of the 1s, 2)    steps in height; nose up / right wing down in degrees at each point
  dark0 u4 (C+1), dark u4 (k, 2) dm                     stretches under ground, where nothing is drawn
  leg0 u2 (T+1), leg i2 (L, 2)                          legs of each trip: course, and 1 = front towards the end of the course or -1
  sign u1 (L)                                           what its fronts say on this leg: row of note `signs` + 1, 0 = nothing
  from i4 (L) dm, knot0 u4 (L+1), kt u2 ds, ks i2 dm, kv i2 cm/s    where each leg begins on its course, and its knots: tenths of a second from the start of the trip, metres as steps from knot to knot (the first is 0), speed
  trip u4 (T, 2) cs, s                                  how long it takes, every how many seconds a run repeats
  door0 u2 (T+1), door i4 (d, 3)                        doors: open from, to (cs), side (1 right, -1 left)
  run u2 (R, 6)                                         trip, start s, gang, paint, rank (0-255: runs while the hour is busier than this), rhythm (note `busy`; `hours` has the lines of TransLink's timetable)
  gang0 u2 (G+1), gang i2 (g, 2)                        body (note `kinds`), dm before the middle
  still i4 (S, 6)                                       what lies still: body, x, height, z cm, heading in degrees, paint
  edge i4 (E, 14), line, spot, exit, way i2, tail i4, go i2     platforms, who waits there, the ways out and how they go on along the street: rides_folk.py (rhythm: note `busy`)
  gate i4 (Q, 2) cm, shut0 u4 (Q+1), shut u2 (q, 2)     level crossings: where (x, z), and from second to second of the hour a train is on them, 25 s before it comes to 4 s after it is gone
"""
import time, warnings, numpy as np, geopandas as gpd, shapely
from pipeline.common.grid import ORIGIN, WORK
from pipeline.life import table
from pipeline.life.rides_air import flights
from pipeline.life.rides_clash import abreast, best, between, discs, known, meet, moments
from pipeline.life.rides_move import Timed, hermite, lean, thin
from pipeline.life.rides_folk import LINES, folk
from pipeline.life.rides_rail import commuter, courses, freight, platforms, skytrain
from pipeline.life.rides_water import LEVEL, SAIL, SIZE, anchored, ferries, leisure, moorings
from pipeline.life.rides_marina import marinas
from pipeline.life.rides_sea import Sea
CARS = dict(v_end=(17.3, 2.55), v_mid=(16.7, 2.55), iii_end=(17., 2.55), iii_mid=(16.6, 2.55), i_end=(12.1, 2.5), can_end=(20.2, 2.85), wce_loco=(17.6, 3.), wce_car=(25.6, 3.), loco=(21.8, 3.05), well=(20.6, 2.7), hopper=(17.6, 3.), tank=(17.2, 3.), box=(18.2, 3.), lumber=(22., 2.8))
FLY = dict(narrow=(37.6, 34.), wide=(62.8, 60.), prop=(32.8, 28.), float=(12.8, 15.), heli=(13., 12.))
KINDS = {**CARS, **SIZE, **FLY}; BUSY = ['bus', 'leisure', 'flights', 'always']; HOURS = {**SAIL}          # HOURS: share of a line's trains that run in each hour of the day
def train(*cars, gap=.7):
    """-> [(kind, metres before the middle)], length."""
    L = [CARS[c][0] for c in cars]; T = sum(L)+gap*(len(L)-1); x = T/2; out = []
    for c, l in zip(cars, L): out.append((c, x-l/2)); x -= l+gap
    return out, T
V, III, I, CAN = train('v_end', 'v_mid', 'v_mid', 'v_mid', 'v_end', gap=.45), train('iii_end', 'iii_mid', 'iii_mid', 'iii_end', gap=.45), train(*['i_end']*6, gap=.6), train('can_end', 'can_end', gap=.5)
def freights(rng):
    mix = lambda k, n: [str(c) for c in rng.choice(k, n)]; return dict(f1a=train('loco', *['tank']*9, *mix(['box', 'hopper'], 6), 'loco', gap=1.), f1b=train('loco', 'loco', *['well']*15, 'loco', gap=1.), f2=train('loco', 'loco', *['hopper']*20, 'loco', gap=1.), f3=train('loco', *mix(['box', 'lumber', 'tank'], 11), 'loco', gap=1.), f4=train('loco', *mix(['lumber', 'box', 'hopper'], 11), 'loco', gap=1.), w=train('wce_loco', *['wce_car']*6, gap=.8))
def ranks(n):
    """0 to 255: thinned out by rank, what is left stays evenly spread."""
    b = max(int(np.ceil(np.log2(n))), 1); r = np.array([int(f'{i:0{b}b}'[::-1], 2) for i in range(n)]); return (np.argsort(np.argsort(r))*256//n).tolist()
def settle(t, start, every, done, name, say):
    """Trains that share tracks with others: out and back each a few seconds off the timetable where they must be, the time between spent at the turn -> seconds that it sets off later."""
    def first(j, order):
        half = Timed(); half.legs, half.long, half.T = [t.legs[j]], t.long, t.legs[j][2][-1, 0]; order = list(order); known(half, done); return next((q for q, ok in zip(order, abreast(lambda q: not any(meet(half, start+q, every, *o, 30., 4.) for o in done), order)) if ok), None)
    q = first(0, sorted(range(-every//2+every//2 % 10, every//2, 10), key=lambda q: (abs(q), q))); assert q is not None, name; to = first(1, range(q, q+every, 10)); assert to is not None, name; more = to-q
    if more: t.delay(more)
    if q or more: say(f'    {name} sets off {q} s off the timetable and waits {more} s more at the turn')
    return q
def rails(say=print):
    t = time.time(); T, D = courses(); P = platforms(T, D); S = skytrain(T, P, say); rng = np.random.default_rng(3); F = freights(rng); X = freight(T, P, {k: v[1] for k, v in F.items()}); runs = []; say(f'  tracks {time.time()-t:.0f} s')
    GANGS = dict(kg=[V, I, V, III, V, I, V, V, III, I], ki=[V, V, I, V, III, I, V, I, III, V], pw=[III, I, V], bd=[I, III], mi=[III, I], yv=[CAN], br=[CAN]); done = []
    for k, t, e, at, hour in S:
        q = settle(t, at[0], e, done, k, say) if len(t.legs) > 1 else 0
        at = sorted((x+q) % e for x in at); done += [(t, x, e) for x in at]; every = sorted((x+i*e) % 3600 for x in at for i in range(3600//e)); n = len(every); HOURS[k] = [round(min(h/n, 1), 3) for h in hour.tolist()]
        for i, r in enumerate(np.argsort(np.argsort([int(f'{i:05b}'[::-1], 2) for i in range(n)]))): runs.append((k, t, every[i], GANGS[k[:2]][i % len(GANGS[k[:2]])][0], i, int(np.ceil(255*r/n)), k))
    HOURS['w'] = commuter(); on = []
    for k, e in (('f1b', 3600), ('f4', 3600), ('f3', 3600), ('f1a', 1800), ('w', 3600), ('f2', 3600)):
        s = best(X[k], e, on, 60, 40); assert s is not None, k; on.append((X[k], s, e))
        for i in range(3600//e): runs.append((k, X[k], (s+i*e) % 3600, F[k][0], i, 0, k if k == 'w' else 'always'))
    say('  starts', {r[0]: r[2] for r in runs if r[0][0] in 'fw'}); return runs, T, D
def boats(planes, say=print):
    """-> runs of everything on the water; each pleasure boat sets off when it stays clear of all the others."""
    sea = Sea(); W = lambda g: [(k, x, *KINDS[k]) for k, x in g]; runs, done, busy = [], [], {}
    for q in moorings(): sea.stamp(q)
    done += [discs(f, s, 3600, W(f.gang)) for f, at in planes if f.gang[0][0] == 'float' for s in at]
    here = lambda d: np.concatenate([[np.nanmin(P, (0, 1))-r, np.nanmax(P, (0, 1))+r] for P, r in d]).reshape(-1, 2, 2); hull = lambda d: (here(d)[:, 0].min(0), here(d)[:, 1].max(0)); done = [(hull(d), d) for d in done]; clear = lambda d: min((between(d, o) for (lo, hi), o in done if (lo < hull(d)[1]+4).all() and (hi > hull(d)[0]-4).all()), default=99.)
    for b, at in ferries(sea)+leisure(sea, np.random.default_rng(7))+marinas(say):
        big = b.busy != 'leisure' and at; starts, spare = at or [0.], []      # the timetable of the big ferries is fixed; the rest set off when they stay clear of all others
        base = [discs(b, q % b.T, b.T, W(b.gang)) for q in starts]
        tries = [0.] if big else np.arange(0, b.T/len(starts), 6. if at else 20. if hasattr(b, 'rank') else 30.)
        if hasattr(b, 'home'):          # the boats of a marina set off when the least is going on there
            t = np.arange(0, 3600, 20.); under = np.zeros(len(t), bool)
            for c, _, k in b.legs: m = (t % b.T >= k[0, 0]) & (t % b.T <= k[-1, 0]); x, v = hermite(k, np.clip(t % b.T, k[0, 0], k[-1, 0]))[:2]; under |= m & (np.abs(v) > .3) & (np.hypot(np.interp(x, c.d, c.p[:, 0])-b.home[1], np.interp(x, c.d, c.p[:, 1])-b.home[2]) < 300)
            out = busy.setdefault(b.home, np.zeros(len(t))); tries = sorted(tries, key=lambda s: -(np.roll(under, int(s/20))/(1+out)**3).sum())
        at_ = lambda s: [[(np.roll(P, int(s/2), 1), r) for P, r in x] for x in base]
        for s, room in zip(tries, abreast(lambda s: clear([q for x in at_(s) for q in x]), tries, 2)):
            spare.append((room, s))
            if room > 2.5: break
        room, s = max(spare, key=lambda q: q[0]); d = at_(s)
        if room < 1 and not big: say(f'    no free time for a {b.name} at {b.legs[0][0].p[0].round()} ({room:.1f} m): left out'); continue
        if hasattr(b, 'home'): out += np.roll(under, int(s/20))
        done += [(hull(x), x) for x in d]; i = len(runs)
        for j, q in enumerate(starts): runs.append((b.name, b, (s+q) % b.T, b.gang, b.paint+(j if b.busy == 'leisure' else 0), int(255*(b.least if b.busy != 'leisure' else getattr(b, 'rank', (i*.618034 % 1)*.7))), b.busy))
    return runs
def crossings(runs, T):
    """-> [((e, n), [(from, to)] seconds)] where a freight track crosses a street on the level."""
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet'); r = r[~r['class'].isin(['footway', 'path', 'steps', 'cycleway', 'pedestrian', 'track', 'bridleway'])] if 'class' in r else r; tree = shapely.STRtree(r.geometry.values); out = []
    for k in ('f1', 'f2', 'f3', 'f4', 'w'):
        c = T[k]; g = shapely.LineString(c.p); flat = np.abs(c.y-c.ground-.21) < .45
        for j in tree.query(g, predicate='intersects'):
            for q in shapely.get_parts(shapely.intersection(g, r.geometry.values[j])):
                if q.geom_type != 'Point' or not flat[max((i := int(np.searchsorted(c.d, g.project(q)))-3), 0):i+7].all() or any(np.hypot(q.x-a, q.y-b) < 7 for (a, b), _ in out): continue
                busy = np.zeros(3600, bool)
                for _, t, s, gang, *_ in runs:
                    for l, (d, _, _) in enumerate(t.legs):
                        h = shapely.LineString(d.p)
                        if h.distance(q) > 3: continue
                        i, x = moments(t, s, 3600, np.arange(3600)); busy |= ((i == l) & (np.abs(x-h.project(q)) < t.long/2+4)).any(0)
                if busy.any(): u = np.convolve(np.r_[busy, busy, busy], np.r_[np.zeros(25), np.ones(30)], 'same')[3600:7200] > 0; e = np.flatnonzero(np.diff(np.r_[0, u, 0])); out.append(((q.x, q.y), list(zip(e[::2], e[1::2]))))
    return out
def fewer(k):
    """Knots that are not missed by more than 50 cm; every stop stays as it is."""
    i = np.flatnonzero((k[:, 2] == 0) | (np.arange(len(k)) == 0) | (np.arange(len(k)) == len(k)-1)); k = np.concatenate([k[:1]]+[thin(k[a:b+1], .5)[1:] if b > a+1 else k[b:b+1] for a, b in zip(i[:-1], i[1:])])
    n = np.ceil(np.abs(np.diff(k[:, 1]))/2500).astype(int); t = np.concatenate([np.linspace(a, b, m+1)[1:-1] for a, b, m in zip(k[:-1, 0], k[1:, 0], n) if m > 1] or [[]])          # no stretch longer than its column holds
    return np.r_[k, np.c_[t, np.stack(hermite(k, t)[:2], 1)]][np.argsort(np.r_[k[:, 0], t], kind='stable')] if len(t) else k
def pack(runs, still, gates):
    """Runs [(name, trip, start, gang, paint, rank, busy)] -> arrays."""
    C, P, U, G = {}, {}, {}, {}; first = lambda d, k, v: d.setdefault(k, (len(d), v))[0]
    for _, t, _, g, *_ in runs:
        first(P, id(t), t); first(G, tuple(g), g)
        for c, _, _ in t.legs: first(C, id(c), c)
    signs = sorted({x for _, t, *_ in runs for x in getattr(t, 'signs', []) if x}); A = {k: [] for k in ('sign', 'to', 'up', 'rise', 'tilt', 'dark', 'leg', 'from', 'kt', 'ks', 'kv', 'door', 'gang')}; at, fly = [], []; cut = {k: [0] for k in ('course0', 'dark0', 'leg0', 'knot0', 'door0', 'gang0')}; scale = []
    for _, c in C.values():
        air = hasattr(c, 'tilt'); x = np.c_[c.p[:, 0]-ORIGIN[0], c.y, ORIGIN[1]-c.p[:, 1]]; tol = np.where(c.deep, .5, .04 if hasattr(c, 'rail') else .7); kind = 1 if air else 2 if np.ptp(c.y) > .005 else 0; i = lean(np.c_[x[:, 0], x[:, 1]*.8, x[:, 2]] if not air else np.c_[x, c.tilt*.4], tol if not air else np.where(c.y > 60, 3., .25)); q = np.round(x[i]*100).astype('i8')
        d = np.diff(q, axis=0); n = np.maximum(np.ceil(np.abs(d)/[32000, 125 if kind == 2 else 32000, 32000]).max(1).astype(int), 1); j = np.repeat(np.arange(len(d)), n); f = np.concatenate([np.arange(1, m+1)/m for m in n])[:, None]; full = np.r_[q[:1], np.round(q[j]+d[j]*f).astype('i8')]; own = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0)[:, [0, 1, 2] if air else [0, 2]], axis=1))]/100; k = np.r_[0, np.cumsum(n)]
        scale.append((c.d[i], own[k])); at.append(q[0]); fly.append(kind); to = np.r_[[[0, 0, 0]], np.diff(full, axis=0)]; A['to'].append(to[:, [0, 2]]); A['up'].append(to[:, 1] if kind == 2 else to[:0, 1]); A['rise'].append(to[:, 1] if air else to[:0, 1]); cut['course0'].append(cut['course0'][-1]+len(full))
        if air: A['tilt'].append(np.round(np.c_[np.interp(own, own[k], c.tilt[i, 0]), np.interp(own, own[k], c.tilt[i, 1])]))
        e = np.flatnonzero(np.diff(np.r_[0, c.deep, 0])); z = [(int(np.interp(c.d[a], *scale[-1])*10), int(np.interp(c.d[b-1], *scale[-1])*10)) for a, b in zip(e[::2], e[1::2]) if c.d[b-1]-c.d[a] > 30]; A['dark'] += z; cut['dark0'].append(cut['dark0'][-1]+len(z))
    trip = []
    for _, t in P.values():
        A['sign'] += [signs.index(x)+1 if x else 0 for x in getattr(t, 'signs', ['']*len(t.legs))]
        for c, face, k in t.legs:
            k = fewer(k); n = C[id(c)][0]; a, b = scale[n]; s = np.interp(k[:, 1], a, b)+np.minimum(k[:, 1]-a[0], 0)+np.maximum(k[:, 1]-a[-1], 0); A['leg'].append((n, face)); s = np.round(s*10); A['from'].append(s[0]); A['kt'].append(np.round(k[:, 0]*10)); A['ks'].append(np.diff(s, prepend=s[0])); A['kv'].append(np.round(k[:, 2]*100)); cut['knot0'].append(cut['knot0'][-1]+len(k))
        cut['leg0'].append(cut['leg0'][-1]+len(t.legs)); A['door'] += [(round(a*100), round(b*100), s) for a, b, s in t.doors]; cut['door0'].append(cut['door0'][-1]+len(t.doors)); trip.append((round(t.T*100), t.every))
    names = list(KINDS); BUSY.extend(k for k in HOURS if k not in BUSY)
    for _, g in G.values(): A['gang'] += [(names.index(k), round(x*10)) for k, x in g]; cut['gang0'].append(cut['gang0'][-1]+len(g))
    run = [(P[id(t)][0], round(s) % 3600, G[tuple(g)][0], paint, rank, BUSY.index(busy)) for _, t, s, g, paint, rank, busy in runs]; cat = lambda k, t, w=0: (np.concatenate(A[k] or [[]]) if w < 0 else np.array(A[k])).astype(t)
    out = dict(course0=np.array(cut['course0'], 'u4'), at=np.array(at, 'i4'), to=cat('to', 'i2', -1), up=cat('up', 'i1', -1), rise=cat('rise', 'i2', -1), fly=np.array(fly, 'u1'), tilt=cat('tilt', 'i1', -1), dark0=np.array(cut['dark0'], 'u4'), dark=cat('dark', 'u4'), leg0=np.array(cut['leg0'], 'u2'), leg=cat('leg', 'i2'), sign=cat('sign', 'u1'), knot0=np.array(cut['knot0'], 'u4'), **{'from': cat('from', 'i4')}, kt=cat('kt', 'u2', -1), ks=cat('ks', 'i2', -1), kv=cat('kv', 'i2', -1),
        trip=np.array(trip, 'u4'), door0=np.array(cut['door0'], 'u2'), door=cat('door', 'i4'), run=np.array(run, 'u2'), gang0=np.array(cut['gang0'], 'u2'), gang=cat('gang', 'i2'), still=np.array([(names.index(k), round((e-ORIGIN[0])*100), round(LEVEL*100), round((ORIGIN[1]-n)*100), h, p) for k, e, n, h, p in still], 'i4'))
    if gates: out |= dict(gate=np.array([(round((e-ORIGIN[0])*100), round((ORIGIN[1]-n)*100)) for (e, n), _ in gates], 'i4'), shut0=np.r_[0, np.cumsum([len(s) for _, s in gates])].astype('u4'), shut=np.array([q for _, s in gates for q in s], 'u2'))
    assert max(np.abs(np.concatenate(A['ks'])).max(), np.concatenate(A['kt']).max()/2) < 32768, 'a stretch between two knots or a trip is too long for its column'
    return out, signs
def air(F): return [(f.name, f, s, f.gang, f.paint, int(255*(i*.618034 % 1)*.8), 'flights') for f, at in F for i, s in enumerate(at)]
def save(R, B, A, gates, wait):
    out, signs = pack(R+B+A, anchored(), gates); e = wait['edge'].copy(); e[:, 6] = [BUSY.index(LINES[i]) for i in e[:, 6]]; out |= wait | dict(edge=e)
    table.write('rides', 'all', out, dict(kinds=[[k, *v] for k, v in KINDS.items()], busy=BUSY, hours={k: HOURS[k] for k in BUSY if k in HOURS}, signs=signs, level=LEVEL, runs=[r[0] for r in R+B+A])); return out
def main(say=print):
    warnings.filterwarnings('ignore'); t = time.time(); R, T, D = rails(say); wait = folk(T, D, say); say(f'  railways {time.time()-t:.0f} s'); F = flights(); A = air(F); B = boats(F, say); say(f'  water and air {time.time()-t:.0f} s'); gates = crossings(R, T); out = save(R, B, A, gates, wait)
    say(f'rides: {len(R)} trains, {len(B)} boats, {len(A)} flights an hour, {len(gates)} level crossings, {len(out["to"])} points, {sum(a.nbytes for a in out.values())/1000:.0f} KB, {time.time()-t:.0f} s'); return R+B+A, T
if __name__ == '__main__': main(lambda *a: print(*a, flush=True))
