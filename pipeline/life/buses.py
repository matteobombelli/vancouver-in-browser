"""Bus routes on the lanes of roads.py. Real: where they run, the direction, the stops, how many an hour (TransLink's timetable of one weekday, timetable.py), which are trolleybuses (OpenStreetMap). INVENTED: which are run with articulated buses (what is generally known of these routes).
routes() -> [dict(ref, to, way: 0 or 1, trolley, long, night, run: [(chain, with its line?) ...] unbroken pieces of the way, stops: {id: (x, y)}, trips: [(chains, 24 counts)] )], once for the region. The ways of one line to one place that part from each other have a row each; they are one entry in the tile's note
moves(src, S): what the routes ask of each junction, before its ways are made;   ride(...): puts them on the lanes"""
import heapq, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from pathlib import Path
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.region import region
from pipeline.life.painted import kept
from pipeline.life.ways import net, on_route
LONG = {'99', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', '3', '8', '20', '49', '145', '351', '555', '620'}
STEP, WIDE = 12., 24.
def timetable():
    """TransLink's bus lines that touch the region, without school buses."""
    t = gpd.read_parquet(WORK/'vec/gtfs_lines.parquet'); t = t[t['mode'].eq('bus') & ~t.ref.str.match(r'8\d\d$')]; box = land(); return t[shapely.length(shapely.intersection(t.geometry.values, box)) > 200].reset_index(drop=True)
@lru_cache(1)
def land(): b = shapely.union_all([shapely.box(e, n, e+SRC, n+SRC) for e, n in map(parse, region())]); shapely.prepare(b); return b
def make():
    t = timetable(); s = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet'); at = dict(zip(s.id, shapely.get_coordinates(s.geometry.values).tolist())); N = net(); w = N['way']; G = N['geo']; T = shapely.STRtree(G); L = shapely.length(G); start = {}; box = land()
    for i, (u, v, o) in enumerate(zip(w.a, w.b, w.one)):
        start.setdefault(u, []).append((i, True))
        if not o: start.setdefault(v, []).append((i, False))
    end = lambda c, f: w.b[c] if f else w.a[c]; begin = lambda c, f: w.a[c] if f else w.b[c]; soft = (w.cls == 'service') & (w.sub != 'bus')
    @lru_cache(None)
    def after(c, f, far=170.):
        """What one can drive to from the end of a chain without turning round: {(chain, with its line?): (metres until there, the chains between)}"""
        todo = [(0., 0, end(c, f), (), (c, f))]; out = {}; seen = set(); no = 0
        while todo:
            d, _, n, way, last = heapq.heappop(todo)
            for m in start.get(n, []):
                if m == (last[0], not last[1]) or m in out: continue
                out[m] = d, way; no += 1
                if d+L[m[0]] < far: heapq.heappush(todo, (d+L[m[0]], no, end(*m), way+(m,), m))
        return out
    def members(ref):
        """The chains OpenStreetMap's relations of this line run on."""
        g = R[R.ref.str.upper() == ref.upper()].geometry.values
        if not len(g): return set()
        q = shapely.STRtree(shapely.get_parts(g)); k = np.unique(T.query(shapely.get_parts(g), predicate='dwithin', distance=.7)[1]); ok = np.ones(len(k), bool)
        for x in (.3, .5, .7): m = np.zeros(len(k), bool); m[q.query(shapely.line_interpolate_point(G[k], x, normalized=True), predicate='dwithin', distance=.7)[0]] = True; ok &= m
        return set(k[ok].tolist())
    def match(g, own):
        """The chains along a drawn way: at every 12 m the ones near it, and through them the way that jumps least and lies closest."""
        d = np.arange(0, g.length, STEP); p = shapely.line_interpolate_point(g, d); q = shapely.get_coordinates(p); u = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(d+6, g.length)))-shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(d-6, 0))); u /= np.maximum(np.hypot(*u.T), 1e-6)[:, None]
        i, j = T.query(p, predicate='dwithin', distance=WIDE); x = shapely.line_locate_point(G[j], p[i]); off = shapely.distance(G[j], p[i]); v = shapely.get_coordinates(shapely.line_interpolate_point(G[j], np.minimum(x+3, L[j])))-shapely.get_coordinates(shapely.line_interpolate_point(G[j], np.maximum(x-3, 0))); v /= np.maximum(np.hypot(*v.T), 1e-6)[:, None]; c = (v*u[i]).sum(1)
        at_ = [[] for _ in d]
        for a, b, y, o, k in zip(i.tolist(), j.tolist(), x.tolist(), off.tolist(), c.tolist()):
            if abs(k) < .25 or k < 0 and w.one[b]: continue
            at_[a].append(((b, k > 0), y if k > 0 else L[b]-y, (o/6)**2+4*(1-abs(k))+(0 if b in own else 1.5)+(4 if soft[b] and b not in own else 0)))
        runs, last, tail = [], None, []
        def close():
            if not tail: return
            k = min(range(len(tail[-1])), key=lambda k: tail[-1][k][2]); seq = []
            for row in tail[::-1]: m, _, _, before, between = row[k]; seq.append(m); seq += between[::-1]; k = before
            seq = seq[::-1]; runs.append([m for a, m in enumerate(seq) if not a or seq[a-1] != m]); tail.clear()
        for a, new in enumerate(at_):
            if not new: continue
            if tail and (a-last)*STEP < 150:
                want, row = (a-last)*STEP, []
                for m, y, cost in new:
                    best = None
                    for k, (o, z, sum_, *_) in enumerate(tail[-1]):
                        if o == m and y > z-5: gap, way = y-z, ()
                        else:
                            r = after(*o).get(m)
                            if r is None: continue
                            gap, way = L[o[0]]-z+r[0]+y, r[1]
                        e = sum_+abs(gap-want)/4+(.4 if o != m else 0)
                        if gap < 3*want+60 and (best is None or e < best[0]): best = e, k, way
                    if best: row.append((m, y, best[0]+cost, best[1], best[2]))
                if row: tail.append(row); last = a; continue
                close()
            elif tail: close()
            tail.append([(m, y, cost, 0, ()) for m, y, cost in new]); last = a
        close(); return runs
    size = lambda x: sum(L[c] for c, _ in x)
    def join(runs):
        """Short holes are closed over the nearest streets; what is left of a few metres goes."""
        out = []
        for x in runs:
            for cut in range(3) if out else ():                      # a wrong start or end of a piece may be in the way
                r = next(((a, b, m) for a in range(min(cut+1, len(out[-1]))) for b in range(min(cut+1, len(x))) if (m := reach(out[-1][-1-a], x[b])) is not None), None)
                if r: a, b, m = r; out[-1] = out[-1][:len(out[-1])-a]+list(m)+x[b:]; break
            else: out.append(x)
        return [x for x in out if size(x) > 60]
    def reach(a, b): return () if a == b else (r[1] if (r := after(*a, 420.).get(b)) else None)
    R = on_route(); wire = set(R[R['mode'].eq('trolleybus')].ref); own = {r: members(r) for r in t.ref.unique()}; keep = {}; out = []
    trips = t.groupby(['ref', 'way', 'to']).starts.transform(lambda x: x.map(len).sum())
    for q in t[trips >= 4].assign(m=t.geometry.length).sort_values(['ref', 'way', 'to', 'm'], ascending=[True, True, True, False], kind='stable').itertuples():
        run = [x for g in shapely.get_parts(shapely.intersection(q.geometry, shapely.buffer(box, 300))) if g.geom_type == 'LineString' for x in match(g, own[q.ref])]; run = join(run); steps = {p for x in run for p in zip(x[:-1], x[1:])} | {(x[0], None) for x in run}; have = keep.setdefault((q.ref, q.way, q.to), [])
        stops = {k: at[k] for k in q.stops if k in at}; part = frozenset(c for x in run for c, _ in x), np.array(q.hour)
        for o, S in have:
            if all(p in S or p[1] is None and any(p[0] in x for x in o['run']) for p in steps): o['stops'].update(stops); o['trips'].append(part); break
        else: o = dict(ref=q.ref, to=q.to, way=q.way, trolley=q.ref in wire, long=q.ref in LONG, night=bool(q.night), run=run, stops=stops, trips=[part]); have.append((o, steps)); out.append(o)
    return out
@lru_cache(1)
def routes(): here = Path(__file__); return kept('routes', 'region', [here, here.with_name('ways.py'), WORK/'vec/gtfs_lines.parquet', WORK/'vec/gtfs_stops.parquet', WORK/'vec/osm_routes.parquet', WORK/'vec/osm_roads.parquet'], make)
@lru_cache(1)
def where():
    """chain -> [(route, run, place in the run)]"""
    out = {}
    for r, o in enumerate(routes()):
        for k, x in enumerate(o['run']):
            for i, (c, f) in enumerate(x): out.setdefault(c, []).append((r, k, i))
    return out
@lru_cache(64)
def drawn(t):
    """The poles and shelters of bus stops that stand in the tile."""
    from pipeline.furniture.read import records
    k, x, y, *_ = records(t); u = np.isin(k, ['bus_stop', 'shelter']); return np.c_[x, y][u]
def at_pole(p, D, far=25.):
    """Where buses halt for TransLink's stop p: at the pole or shelter that is drawn there, or at p."""
    d = np.hypot(*(D-p).T) if len(D) else np.array([99.]); return D[d.argmin()] if d.min() < far else np.asarray(p, float)
def rides(S):
    """[(route, [(strip, with its line?) ...])]: the parts of the routes that run over these strips without a break."""
    of = {}
    for s in S: of.setdefault(s.chain, []).append(s)
    for v in of.values(): v.sort(key=lambda s: s.d[0])
    R, W = routes(), where(); parts = {(r, k) for c in of for r, k, _ in W.get(c, [])}; out = []
    for r, k in sorted(parts):
        now = []
        for c, f in R[r]['run'][k]:
            for s in of.get(c, [])[::1 if f else -1]:
                if now and (a := now[-1][0].legs[1 if now[-1][1] else 0]).c is not (b := s.legs[0 if f else 1]).c: out.append((r, now)); now = []
                now.append((s, f))
        if now: out.append((r, now))
    return [(r, x) for r, x in out if x]
def ask(S):
    """Which junctions must have a way from which leg to which: noted in c['bus'] as {(leg, leg)}."""
    for r, x in rides(S):
        for (a, f), (b, g) in zip(x[:-1], x[1:]): p, q = a.legs[1 if f else 0], b.legs[0 if g else 1]; p.c.setdefault('bus', set()).add((id(p), id(q)))
def ride(S, lanes):
    """lane.bus = {route: key of the lane where it goes on, or None}; lane.stops = [(metres along, metres to the kerb, route)]"""
    for l in lanes.values(): l.bus, l.stops = {}, []
    lost = []; R = routes(); D = np.concatenate([np.zeros((0, 2)), *(drawn(t) for t in sorted({s.tile for s in S}))])
    for r, x in rides(S):
        way = lambda s, f: [row[1 if f else -1] for _, _, row in s.rows if row[1 if f else -1]][::1 if f else -1]; cur = None; on = []
        for i, (s, f) in enumerate(x):
            P = way(s, f)
            if not P: cur = None; lost.append((r, s)); continue
            if cur is None or cur not in P[0]: cur = P[0][-1]
            go = None
            if i+1 < len(x):
                t, g = x[i+1]; Q = way(t, g); first = {l.key: l for l in Q[0]} if Q else {}
                for l in P[-1][::-1]:                                # the kerb lane if it leads there
                    m = [(l, lanes[k], lanes[lanes[k].next[0][0]]) if lanes[k].kind == 1 and lanes[k].next else (l, None, lanes[k]) for k, _ in l.next if k in lanes]; m = [y for y in m if y[2].key in first]
                    if m: go = max(m, key=lambda y: y[2].key[4]); break
                if go is None: lost.append((r, s))
            for j, row in enumerate(P):
                last = j == len(P)-1; aim = (go[0] if go else row[-1]) if last else row[-1]
                if cur not in row: cur = row[-1]
                a, b = row.index(cur), row.index(aim)
                for k in range(a, b, 1 if b > a else -1): row[k].bus[r] = row[k+(1 if b > a else -1)].key; on.append(row[k])
                cur = aim; on.append(cur)
                if not last: nxt = next((l for l in P[j+1] if l.key[4] == cur.key[4]), P[j+1][-1]); cur.bus[r] = nxt.key; cur = nxt
            if go: l, w, o = go; l.bus[r] = w.key if w else o.key; cur = o; (w.bus.__setitem__(r, o.key), on.append(w)) if w else None
            else: cur.bus.setdefault(r, None); cur = None
        for l in on: l.allow |= 4
        # its stops: on the lane it drives on there, on the right-hand side
        near = [l for l in dict.fromkeys(on) if l.kind != 1]; st = np.array(list(R[r]['stops'].values()), float).reshape(-1, 2)
        if not near or not len(st): continue
        T = shapely.STRtree([shapely.LineString(l.xy) for l in near]); a, b = T.query(shapely.points(st), predicate='dwithin', distance=25); best = {}
        for p, k in zip(a.tolist(), b.tolist()):
            l, g = near[k], T.geometries[k]; o = g.project(shapely.Point(st[p])); q, e = np.array(g.interpolate(o).coords[0]), np.array(g.interpolate(min(o+1, g.length)).coords[0])-np.array(g.interpolate(max(o-1, 0)).coords[0]); v = st[p]-q; far = np.hypot(*v)+(0 if e[0]*v[1]-e[1]*v[0] < 0 else 12)
            if p not in best or far < best[p][0]: best[p] = far, l, g
        for p, (far, l, g) in best.items():
            q = at_pole(st[p], D); m = g.project(shapely.Point(q)); x = np.array(g.interpolate(m).coords[0]); e = np.array(g.interpolate(min(m+1, g.length)).coords[0])-np.array(g.interpolate(max(m-1, 0)).coords[0]); v = q-x
            if e[0]*v[1]-e[1]*v[0] > 0: m = g.project(shapely.Point(st[p]))          # that one stands across the street
            m = float(np.clip(m, min(8, g.length/2), max(g.length-1, g.length/2))); x = np.array(g.interpolate(m).coords[0]); s = l.strip; j = int(np.hypot(*(s.p-x).T).argmin()); o = float((x-s.p[j])@s.n[j]); l.stops.append((m, max(o-s.kr[j] if l.dir > 0 else s.kl[j]-o, .5), r))
    return lost
def columns(L, ref):
    """bus, stop, stop_for0, stop_for and the routes of a tile's lanes: one a line, direction and destination, with the buses an hour that come through the tile."""
    R = routes(); name = lambda r: (R[r]['ref'], R[r]['way'], R[r]['to']); on = {}
    for l in L:
        for r in l.bus: on.setdefault(r, set()).add(l.strip.chain) if l.kind != 1 else on.setdefault(r, set())
        for *_, r in l.stops: on.setdefault(r, set())
    much = {r: sum((h for c, h in R[r]['trips'] if c & on[r]), np.zeros(24, int)) for r in on}; used = sorted({name(r) for r in on}); no = {k: i for i, k in enumerate(used)}; assert len(used) < 256; bus, stop, who = [], [], []
    for i, l in enumerate(L):
        rows = [(i, no[name(r)], ref(k)) for r, k in sorted(l.bus.items(), key=lambda x: (-much[x[0]].sum(), x[0]))]; bus += sorted(dict.fromkeys(rows), key=lambda x: x[1]); at = []          # where the ways of a line part, the busier one comes first
        for d, k, r in sorted(l.stops):
            if at and d-at[-1][0] < 4: at[-1][2].add(no[name(r)])
            else: at.append([d, k, {no[name(r)]}])
        for d, k, w in at: stop.append((i, round(d*10), 0, 0, round(k*10))); who.append(sorted(w))
    first = {name(r): R[r] for r in sorted(on, reverse=True)}; hour = {k: sum(much[r] for r in on if name(r) == k).tolist() for k in used}
    return dict(bus=np.array(bus, 'u4').reshape(-1, 3), stop=np.array(stop, 'u4').reshape(-1, 5), stop_for0=np.cumsum([0]+[len(w) for w in who]).astype('u4'), stop_for=np.array([r for w in who for r in w], 'u1')), [{**{q: first[k][q] for q in ('ref', 'to', 'trolley', 'long', 'night')}, 'hour': hour[k]} for k in used]
if __name__ == '__main__':
    import time; t = time.time(); R = routes(); print(len(R), 'ways of', len({r['ref'] for r in R}), 'lines', f'{time.time()-t:.0f} s')
    for r in R: print(r['ref'], '|', r['to'], '|', 'broken' if len(r['run']) > 1 else '', [len(x) for x in r['run']], len(r['stops']), 'stops', sum(h for _, h in r['trips']).tolist(), 'articulated' if r['long'] else '')
