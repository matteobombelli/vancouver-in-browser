"""Where bicycles have a way of their own: lanes painted on the streets (S.bikes, from streets/pack.py) and the paths that streets/ways.py draws; one row a direction, joined to each other and to the streets' kerb lanes.
crossings(S): where paths cross or meet a street;   plan(S), street(S): the painted lanes along a strip;   on(c), join(c): their ways through a junction;   pieces(src): the paths;   paths(...): their ways"""
import numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from pipeline.common.grid import SRC, WORK, parse
from pipeline.life.lanes import REGION, all_chains, carriageway, tile_of
from pipeline.life.painted import kept
SPEED, OWN, SIDE, MERGE = 20, 100, .8, 8.          # km/h and riders an hour, INVENTED; m from the middle of a two-way path to its lanes; m to get from a bicycle lane into the lane beside it
def bow(x, o, r=1.2):
    """The curve from the end of lane x to the start of lane o, or None where nobody would ride like that."""
    from pipeline.life.turns import along, angle, bend, curve, ends, tidy
    p, q = x.xy[-1], o.xy[0]; t, u = ends(x.xy, 1.)[1], ends(o.xy, 1.)[0]; d = np.hypot(*(q-p))
    if d < .8: return None
    c = tidy(curve(p, t, q, u)); a, b = ends(c, 1.); return c if along(c)[-1] < 1.7*d and abs(angle(t, a)) < 14 and abs(angle(b, u)) < 14 and bend(c) > r else None
def tie(x, o, owner, r=1.2, backs=(0,), **k):
    """A way for bicycles from lane x into lane o, or None. backs: how many metres earlier a bicycle lane may end (or later begin) for a rideable curve."""
    from pipeline.life.turns import Lane, along, angle, cutline, ends
    keep = x.xy, o.xy; c = None; mine = x if x.kind == 5 and not x.next else o if o.kind == 5 and not o.fed else None
    for back in backs:
        if back:
            L = along((keep[0] if mine is x else keep[1]) if mine else keep[0])[-1]
            if mine is None or L < back+4: break
            cutline(mine, 0 if mine is x else back, L-back if mine is x else L)
        c = bow(x, o, r)
        if c is not None: break
        x.xy, o.xy = keep
    if c is None: x.xy, o.xy = keep; return
    d = angle(ends(x.xy, 1.)[1], ends(o.xy, 1.)[0]); W = Lane(key=('w', x.key, o.key), owner=owner, xy=c, kind=1, allow=8, speed=SPEED if abs(d) < 30 else 14, width=1.4, turn=0 if abs(d) < 40 else 1 if d > 0 else 2, way=(x, o), strip=o.strip, flow=20, **k); x.next.append([W.key, 3. if abs(d) < 40 else 1.]); W.next = [[o.key, 1.]]; o.allow |= 8; o.fed = True; return W
# ---- painted on the street
def plan(S, a, b):
    """S.ride: where along the strip a painted lane has room beside the cars' lanes;   S.slits: where those lanes are cut, so that bicycles get in and out."""
    S.ride, S.slits = [], set()
    for n, k in enumerate(S.bikes):
        on = np.isfinite(k['off'])
        if not on.any() or b-a < 6: continue
        off = np.interp(S.d, S.d[on], k['off'][on]); ways = (1, -1) if k['two'] else (1 if S.f and (k['side'] < 0 or not S.b) else -1,); at = [off-w*SIDE if k['two'] else off for w in ways]; paint = S.d[on]; near = np.abs(paint[np.searchsorted(paint, S.d).clip(0, len(paint)-1)]-S.d); near = np.minimum(near, np.abs(paint[(np.searchsorted(paint, S.d)-1).clip(0)]-S.d))
        gap = np.min([np.abs(o-c) for o in at for c in [*S.f, *S.b]], 0); m = np.flatnonzero((S.d >= a) & (S.d <= b)); ok = (gap[m] > 1.65) & (near[m] < 16); runs = [q for q in np.split(m, np.flatnonzero(np.diff(ok.astype(int)))+1) if len(q) and ok[q[0]-m[0]]] if len(m) else []
        if not runs: continue
        q = max(runs, key=len); u, v = float(S.d[q[0]]), float(S.d[q[-1]]); u, v = a if q[0] == m[0] else u, b if q[-1] == m[-1] else v
        if v-u < 24 and (u > a or v < b): continue
        S.slits |= {x for x in (u, v) if a+3 < x < b-3}; S.ride += [dict(way=w, off=o, u=u, v=v, n=n) for w, o in zip(ways, at)]
def street(S, a, b):
    """The planned lanes, and the ways that lead into them and out of them between junctions."""
    from pipeline.life.turns import Lane, tidy
    out = []; S.rin, S.rout = {0: [], 1: []}, {0: [], 1: []}
    for k in S.ride:
        w, u, v = k['way'], k['u'], k['v']; A, B = u+(MERGE if u > a else 0), v-(MERGE if v < b else 0); x = np.r_[A, S.d[(S.d > A+.3) & (S.d < B-.3)], B]; f = lambda y: np.interp(x, S.d, y); c = np.c_[f(S.p[:, 0]), f(S.p[:, 1])]+np.c_[f(S.n[:, 0]), f(S.n[:, 1])]*f(k['off'])[:, None]
        l = Lane(key=(S.chain, S.no, S.sub, w, 50+k['n'], 0), owner=S.tile, xy=tidy(c if w > 0 else c[::-1]), kind=5, allow=8, speed=SPEED, width=1.5, strip=S, span=(A, B), dir=w, flow=OWN); out.append(l)
        for _, _, row in [r for r in S.rows if r[0] > u-1 and r[1] < v+1]:
            for c in row[w]: c.allow &= ~8                           # with a lane of their own they keep to it
        kerb = lambda d, e: next((r[2][w][-1] for r in S.rows if abs(r[e]-d) < .01 and r[2][w]), None)
        for end, d, edge in ((1, v, b), (0, u, a)):                  # the end of the lane as S.d runs, and then its start
            leaves_ = (w > 0) == (end == 1)
            if d == edge: (S.rin if leaves_ else S.rout)[end].append(l); continue
            x, o = (l, kerb(d, 1-end)) if leaves_ else (kerb(d, end), l)
            if x is None or o is None: continue
            x.allow |= 8; W = tie(x, o, S.tile); past = kerb(d, end) if leaves_ else None
            if W: out.append(W); l.end = 3 if leaves_ else l.end
            if W and past: s = float(np.hypot(*(past.xy[-1]-past.xy[0]))); W.foes.append((past.key, 0., s, 1)); past.foes.append((W.key, s, 0., 0))
    return out
def on(c):
    """Where two stretches of the same street meet: the lanes lead on, or into the kerb lane and out of it. -> ways"""
    from pipeline.life.turns import glue
    out = []
    for a, b in (c['legs'], c['legs'][::-1]):
        free = list(b.S.rout[b.e]); backs = (4, MERGE)
        for x in a.S.rin[a.e]:
            y = min(free, key=lambda y: np.hypot(*(y.xy[0]-x.xy[-1])), default=None)
            if y is not None and np.hypot(*(y.xy[0]-x.xy[-1])) < 1.5: free.remove(y); glue(x, y); x.next.append([y.key, 1.]); y.fed = True; continue
            out += [tie(x, o, x.owner, backs=backs) for o in (b.S.outs.get(b.e) or [])[-1:]]
        for y in free: out += [tie(x, y, x.owner, backs=backs) for x in (a.S.ins.get(a.e) or [])[-1:]]
    return [w for w in out if w]
def join(c, own):
    """-> ways for bicycles from and to painted lanes; also from the kerb lane of a street that has none."""
    from pipeline.life.turns import angle, ends
    ways = []; ok = lambda L: [l for l in L[-1:] if l.allow & 8]
    for a in c['legs']:
        for x in a.S.rin[a.e] or ok(a.S.ins.get(a.e) or []):
            mine = x.kind == 5; t = ends(x.xy, 1.5)[1]; got = []
            for b in c['legs']:
                if b is a: continue
                to = b.S.rout[b.e] or (b.S.outs.get(b.e) or [])[-1:]*mine
                if not to: continue
                o = min(to, key=lambda l: np.hypot(*(l.xy[0]-x.xy[-1]))); d = angle(t, ends(o.xy, 1.5)[0])
                if abs(d) < 130: got.append((o, b, d))
            some = [g for g in got if not (g[1].w.cls == 'service' and mine)] or got; mild = [g for g in some if g[2] < 45 or g[0].kind == 5] or some          # left turns: on the lanes, or in two goes
            new = [tie(x, o, own, leg=a) for o, b, d in mild]
            if mine and not any(new): new = [tie(x, o, own, backs=(4, 8, 12), leg=a) for o, b, d in sorted(got, key=lambda g: abs(g[2]))[:1]]
            ways += [w for w in new if w]
    return ways
# ---- paths of their own
@lru_cache(1)
def net():
    from pipeline.life import ways
    here = Path(__file__); return ways.plain(kept('net', 'bikes', [here.with_name('ways.py'), WORK/'vec/osm_roads.parquet'], lambda: ways.make(bikes=True)))
@lru_cache(1)
def tree(): return shapely.STRtree(net()['geo'])
@lru_cache(1)
def twins():
    """Paths that are mapped twice: most of the way they lie on a longer one of the same level."""
    G, w = net()['geo'], net()['way']; L = shapely.length(G); out = set()
    for i in np.flatnonzero(L > 10):
        p = shapely.line_interpolate_point(G[i], np.arange(1, L[i], 2.))
        if any(L[j] > L[i] and w.bridge[i] == w.bridge[j] and (shapely.distance(p, G[j]) < 1.4).mean() > .6 for j in tree().query(G[i], predicate='dwithin', distance=1.4)): out.add(int(i))
    return out
@lru_cache(12)
def drawn(t):
    def make(): from pipeline.streets.ways import of, U; W = of(t); return U([W.bike, W.track, W.path, W.plaza, W.board, W.gravel, W.side, W.paved]).buffer(.6)
    g = kept('drawn', t, [WORK/'ways'/f'{t}.parquet'], make); shapely.prepare(g); return g
def crossings(S, reach=1.5):
    """Distances along a strip where paths cross it or end on it."""
    line = shapely.linestrings(S.p) if len(S.p) > 1 else None; out = []; w = net()['way']
    if line is None or S.w.tunnel: return out
    for i in tree().query(line, predicate='dwithin', distance=reach):
        if bool(w.bridge[i]) != bool(S.w.bridge): continue
        g = net()['geo'][i]; x = [p for p in shapely.get_parts(shapely.intersection(g, line)) if p.geom_type == 'Point']+[p for p in shapely.points(shapely.get_coordinates(g)[[0, -1]]) if shapely.distance(p, line) < reach]; out += [float(np.interp(line.project(p), np.r_[0, np.cumsum(np.hypot(*np.diff(S.p, axis=0).T))], S.d)) for p in x]
    return sorted(out)
def on_deck(q, n):
    """How far aside a path on a bridge has to run to lie on what is drawn, with 1 m to spare on both sides: the mapped line may run along the gap between two decks. 3 m at most, nothing at its ends."""
    from pipeline.life.heights import over
    from scipy.ndimage import gaussian_filter1d
    o = np.arange(-4, 4.1, .5); Z = over((q[:, None]+n[:, None]*o[None, :, None]).reshape(-1, 2)).reshape(len(q), len(o), -1); on = (Z[..., 1:] > Z[..., :1]+1.5).any(-1)
    if on[:, len(o)//2].mean() > .85: return np.zeros(len(q))        # it lies on its deck, but for a joint
    on = on[:, 2:-2] & on[:, 4:] & on[:, :-4]; o = o[2:-2]
    U = np.abs(o)*.2+np.where(on, 0, 3.); T = 4*np.abs(o[:, None]-o); cost = U[0]; B = []
    for u in U[1:]: c = cost[:, None]+T; B.append(c.argmin(0)); cost = c.min(0)+u
    k = [int(cost.argmin())]
    for b in B[::-1]: k.append(int(b[k[-1]]))
    i = np.arange(len(q)); return gaussian_filter1d(o[k[::-1]], 4., mode='nearest')*np.clip(np.minimum(i, i[::-1])/12, 0, 1)
@lru_cache(24)
def land(t): from pipeline.common.ground import Ground; return Ground(t)
def wall(q, road):
    """How many points (1 m apart) a path loses at its start because the ground jumps there: it runs against a wall, or into a tunnel, which is no part of these paths. In the whole region real steep paths rise .4 m a metre at most; what counts here is 1.2 m within one of the first 4 m, and 2 m in all. Dips further on stay: small bridges that are not mapped as such."""
    q = q[:14]; t = [tile_of(*p) for p in q]
    if len(q) < 8 or road[:5].any() or not set(t) <= set(REGION): return 0
    z = np.zeros(len(q))
    for name in set(t): k = np.array([x == name for x in t]); z[k] = land(name).land(q[k])
    dz = np.abs(np.diff(z)); j = int((dz > 1.2).argmax())
    if dz[j] <= 1.2 or j > 3: return 0
    while j < len(dz) and dz[j] > .35: j += 1
    return j+1 if abs(z[j]-z[0]) > 2 else 0
def pieces(src, around):
    """The paths near a tile as lanes, cut where they cross a street (kind 1). -> lanes, {node: (those that end there, those that begin there, the paths' ends)}"""
    from pipeline.life.turns import Lane, tidy
    from pipeline.life.ways import net as streets
    e, n = parse(src); N = net(); w = N['way']; A = around; box = shapely.box(e-A, n-A, e+SRC+A, n+SRC+A); at = {}; new = []; road_way = streets()['way']
    deg = np.bincount(np.r_[w.a, w.b], minlength=len(N['node']))
    for i in np.sort(tree().query(box, predicate='intersects')):
        g = N['geo'][i]; L = g.length
        if L < 1 or i in twins(): continue
        c0, c1 = (min(2., L*.3) if deg[v] > 2 else 0. for v in (w.a[i], w.b[i])); d = np.unique(np.r_[c0, np.arange(c0, L-c1, 1.), L-c1]); q = shapely.get_coordinates(shapely.line_interpolate_point(g, d)); v = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(d+1, L)))-shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(d-1, 0))); v /= np.maximum(np.hypot(*v.T), 1e-6)[:, None]; nr = np.c_[-v[:, 1], v[:, 0]]
        t = np.array([tile_of(*p) for p in q]); road, own = np.zeros(len(d), bool), np.zeros(len(d), bool); high = bool(w.bridge[i])
        for name in np.unique(t):
            if name in REGION: k = t == name; road[k] = shapely.contains_xy(carriageway(name), q[k]); own[k] = shapely.contains_xy(drawn(name), q[k])
        for j in all_chains().query(g, predicate='intersects'):      # drives and back lanes are no part of the carriageway
            if road_way.cls[j] == 'service' and not (road_way.bridge[j] or road_way.tunnel[j]):
                for p in shapely.get_parts(shapely.intersection(g, streets()['geo'][j])):
                    if p.geom_type == 'Point': road |= np.abs(d-g.project(p)) < 3.6
        lo = hi = 0
        if high: road[:], own[:] = False, True; q = q+nr*on_deck(q, nr)[:, None]
        else:
            lo, hi = wall(q, road), wall(q[::-1], road[::-1])
            if lo or hi: d, q, nr, road, own = (x[lo:len(x)-hi] for x in (d, q, nr, road, own))
            if len(d) < 3: continue
        own &= ~road; kind = np.where(road, 1, np.where(own, 5, 0)); cut = np.r_[0, np.flatnonzero(kind[1:] != kind[:-1])+1, len(d)]; runs = [[a, b, kind[a]] for a, b in zip(cut[:-1], cut[1:])]
        for r in runs:                                               # a few metres that are drawn as something else do not break a path; a street is crossed, not ridden along
            if r[2] == 0 and d[r[1]-1]-d[r[0]] < 25: r[2] = 5
            if r[2] == 1 and d[r[1]-1]-d[r[0]] > 32: r[2] = 0
        merged = []
        for r in runs:
            if merged and merged[-1][2] == r[2]: merged[-1][1] = r[1]
            else: merged.append(r[:])
        merged = [[a+(b-a)*k//n, a+(b-a)*(k+1)//n, t] for a, b, t in merged for n in [int(d[b-1]-d[a])//150+1] for k in range(n)]          # no row reaches further than the tiles around know
        flat = np.zeros(len(d)); H = SimpleNamespace(d=d, p=q, n=nr, lo=flat, hi=flat, guide=flat*np.nan, w=SimpleNamespace(bridge=high, tunnel=False), path=True); ways = (1, -1) if not w.one[i] else (1,); prev = {1: None, -1: None}
        for a, b, k in merged:
            b2 = min(b+1, len(d))
            m = tile_of(*q[(a+b2)//2])
            if k == 0 or d[b2-1]-d[a] < .8 or m not in REGION: prev = {1: None, -1: None}; continue          # the path ends where the city does
            for way in ways:
                x = q[a:b2]-nr[a:b2]*way*(SIDE if len(ways) > 1 else 0); l = Lane(key=('b', int(i), way, int(a)), owner=m, xy=tidy(x if way > 0 else x[::-1]), kind=5 if k == 5 else 1, allow=8, speed=SPEED if k == 5 else 14, width=1.4, dir=way, flow=OWN, strip=H); new.append(l); p = prev[way]
                if p is not None: u, z = (p, l) if way > 0 else (l, p); u.next.append([z.key, 1.]); z.fed = True
                prev[way] = l
                for e_, first in ((0, a == 0 and not lo), (1, b2 == len(d) and not hi)):
                    if first: at.setdefault(int((w.a, w.b)[e_][i]), ([], []))[(way > 0) == (e_ == 0)].append(l)
    return new, at
def paths(new, at, C, lanes):
    """Joins the paths up, leads them into the streets and off them. -> groups of ends that lie on one level"""
    from pipeline.life.turns import angle, along, ends, glue
    out = []; ok = lambda L: [x for x in (L or [])[-1:] if x.allow & 6 != 4 and x.kind != 2]
    def link(x, o, backs):
        d = angle(ends(x.xy, 1.)[1], ends(o.xy, 1.)[0])
        if np.hypot(*(o.xy[0]-x.xy[-1])) < .3 and abs(d) < 12: glue(x, o); x.next.append([o.key, 1.]); o.fed = True; return True
        W = tie(x, o, x.owner, .9, backs) if abs(d) < 135 else None
        if W: out.append(W)
        return W
    for v, (ins, outs) in sorted(at.items()):
        for x in ins:
            for o in outs:
                if o.key[1] != x.key[1]: link(x, o, (0, 1.5, 3))          # where they all but touch, a bend needs room
    J = np.array([c['at'] for c in C]).reshape(-1, 2); T = shapely.STRtree(shapely.points(J)); fed = {k for l in new for k, _ in l.next}          # where a path ends at a street: on into its lanes, and off them
    for l in [l for l in new if l.kind == 5]:
        for off in (True, False):
            if l.next if off else l.key in fed: continue
            p = l.xy[-1 if off else 0]; near = []
            for j in T.query(shapely.Point(p), predicate='dwithin', distance=32):
                for a in C[j]['legs']:
                    if bool(a.S.w.bridge) != bool(l.strip.w.bridge) and not l.strip.w.bridge: continue
                    for x in (a.S.rout[a.e] or ok(a.S.outs.get(a.e))) if off else (a.S.rin[a.e] or ok(a.S.ins.get(a.e))):
                        f = np.hypot(*((x.xy[0] if off else x.xy[-1])-p)); u = (ends(l.xy, 1.)[1], ends(x.xy, 1.)[0]) if off else (ends(x.xy, 1.)[1], ends(l.xy, 1.)[0]); d = abs(angle(*u))
                        if f < 24 and d < 125: near.append((f+d/8, len(near), x))
            n = 0
            for _, _, x in sorted(near):
                if link(*((l, x) if off else (x, l)), (0,) if n else (0, 4, 8, 12)): x.allow |= 8; n += 1
                if n == 2: break
    for w in out: w.path = False
    for l in new+out: lanes[l.key] = l
    while True:                                                      # half a crossing is none
        fed = {k for l in lanes.values() if l.allow & 8 for k, _ in l.next}; bad = {l.key for l in new+out if l.kind == 1 and (not l.next or l.key not in fed)}
        if not bad: break
        new, out = [l for l in new if l.key not in bad], [l for l in out if l.key not in bad]
        for k in bad: del lanes[k]
        for l in lanes.values():
            if l.next and l.allow & 8: l.next = [n for n in l.next if n[0] not in bad]
    for l in new:
        if not l.next: l.end = 5
    level = {}
    for v, two in at.items():
        for l in {id(l.strip): l for l in two[0]+two[1]}.values(): e = int(np.hypot(*(l.strip.p[0]-net()['node'][v])) > np.hypot(*(l.strip.p[-1]-net()['node'][v]))); level.setdefault(v, []).append(SimpleNamespace(S=l.strip, e=e, p=l.strip.p[[-e]], L=float(l.strip.d[-1])))
    return [dict(legs=x) for x in level.values() if len(x) > 1]
