"""Junctions: which strips (lanes.py) meet, where their lanes stop, how one drives from one into the other, who gives way, what the signals say. network(src) -> {key: Lane} of everything in and 250 m around a tile; two tiles give the same key to the same lane."""
import numpy as np, geopandas as gpd, pandas as pd, shapely
from functools import lru_cache
from pipeline.common.grid import WORK, SRC, parse
from pipeline.life.lanes import REGION, STEP, all_chains, drive, ease, give, joints, parked_near, strips, tile_of
from pipeline.life import bikes, buses
from pipeline.life.painted import painted
from pipeline.life.walks_cross import bands
from pipeline.life.ways import net, STREET, BIG
AROUND = 250
class Lane:
    __slots__ = ('key', 'owner', 'xy', 'kind', 'allow', 'speed', 'width', 'left', 'right', 'against', 'next', 'end', 'sig', 'turn', 'foes', 'flow', 'strip', 'span', 'z', 'leg', 'way', 'dir', 'n', 'path', 'bus', 'stops', 'fed')
    def __init__(s, **k):
        s.left = s.right = s.against = None; s.fed = False; s.next = []; s.end = 0; s.sig = (0, 0, 0); s.turn = 0; s.foes = []; s.flow = 0; s.z = None; s.leg = s.way = s.span = s.strip = None; s.n = 1; s.dir = 1
        for a, b in k.items(): setattr(s, a, b)
class Leg:
    """One end of a strip at a node. Everything runs outward from the node: x = metres from it."""
    def __init__(s, S, e, i):
        s.S, s.e, s.i = S, e, i; s.w = S.w; s.L = float(S.d[-1]-S.d[0]); s.x = S.d-S.d[0] if e == 0 else (S.d[-1]-S.d)[::-1]; o = slice(None, None, 1 if e == 0 else -1); s.p, s.n = S.p[o], S.n[o]*(1 if e == 0 else -1); a, b = S.kr[o], S.kl[o]; s.r, s.l = (a, b) if e == 0 else (-b, -a)
        v = s.at([min(14., s.L)])[0]-s.p[0]; s.u = v/max(np.hypot(*v), 1e-6); s.soft = s.hard = 0.; s.cut = 0.; s.fixed = False; s.into = bool(S.f if e else S.b); s.out = bool(S.b if e else S.f); s.street = S.w.cls != 'service'; s.rank = STREET.index(S.w.cls)+(S.w.link and .5) if s.street else 9; s.crossing = None
    def at(s, x, o=0.): x = np.clip(x, 0, s.L); q = np.c_[np.interp(x, s.x, s.p[:, 0]), np.interp(x, s.x, s.p[:, 1])]; return q+np.c_[np.interp(x, s.x, s.n[:, 0]), np.interp(x, s.x, s.n[:, 1])]*np.reshape(o, (-1, 1))
    @property
    def comes(s): return s.S.ins.get(s.e) or s.S.rin[s.e]          # lanes into the junction
    @property
    def body(s):
        if not hasattr(s, '_b'):
            x = np.unique(np.r_[np.arange(0, min(90, s.L), 2.), min(90, s.L)]); g = shapely.Polygon(np.r_[s.at(x, np.interp(x, s.x, s.r)), s.at(x, np.interp(x, s.x, s.l))[::-1]]); s._b = g if g.is_valid else shapely.make_valid(g); shapely.prepare(s._b)
            y = np.arange(0, min(90, s.L)+.5, .5); s._y = y; s._c = shapely.linestrings(np.stack([s.at(y, np.interp(y, s.x, s.r)+.2), s.at(y, np.interp(y, s.x, s.l)-.2)], 1))
        return s._b
    def clear(s, body, far):
        """How far out this road still lies on another one."""
        s.body; k = s._y <= far; on = shapely.intersects(body, s._c[k]); j = np.flatnonzero(on)
        if not len(j) or j[0]*.5 > 25: return 0.
        gap = np.flatnonzero(np.diff(j) > 16); return float(s._y[j[gap[0]] if len(gap) else j[-1]])+.5          # it may come near again later: that is not this junction
def angle(u, v): return float(np.degrees(np.arctan2(u[0]*v[1]-u[1]*v[0], u@v)))          # from u to v, left is plus
MIN = 6.          # shorter than this no lane is worth keeping between two junctions
def cuts(legs, inner=()):
    """Sets soft and hard of every leg against the others: hard where roads cross, soft where one leaves another at a small angle."""
    for a in legs: a.hard = a.soft = 0.; a.meets = []
    for a in legs:
        for b in [*legs, *inner]:
            if a is b or a.S is b.S: continue
            t = abs(angle(a.u, b.u)); near = a.node == b.node
            if t > 150 and near or t < 25 and not near: continue
            d = a.clear(b.body, 90. if t < 40 else 45.)
            if t < 40: a.soft = max(a.soft, d)
            else: a.hard = max(a.hard, d); a.meets.append(b)
def back(a):
    """From the edge of the crossing road to where one stops when no bar is painted. Behind the sidewalk on back lanes."""
    if a.hard <= 0: return 0.
    return 2.8 if a.street and any(b.street for b in a.meets) else 3.4 if a.street else 5.
class Find:
    def __init__(s): s.p = {}
    def __call__(s, a):
        while s.p.setdefault(a, a) != a: a = s.p[a]
        return a
    def join(s, a, b): a, b = s(a), s(b); s.p[max(a, b, key=str)] = min(a, b, key=str)
@lru_cache(24)
def signals(t):
    """What the drawn heads of a tile say: x, y of the pole, direction of the traffic they face, offset, axis, axes; and the recorded signals with their type."""
    from pipeline.furniture.read import records
    k, x, y, _, h, ht, sd = records(t); m = k == 'phase'; c = np.round(ht[m]*10).astype(int); a = np.radians(h[m]+90); P = np.c_[x[m], y[m], np.sin(a), np.cos(a), sd[m], c >> 4, c & 15]
    m = k == 'stop_sign'; a = np.radians(h[m]+180); return P, np.c_[x[m], y[m], np.sin(a), np.cos(a)]
@lru_cache(1)
def points():
    s = pd.concat([gpd.read_parquet(WORK/'vec'/f'{n}.parquet')[['type', 'geometry']] for n in ('city_traffic_signals', 'towns_signals')], ignore_index=True); i = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet', columns=['class', 'geometry']); st = np.r_[i.geometry[i['class'].eq('stop') & (i.geom_type == 'Point')].values, gpd.read_parquet(WORK/'vec/towns_stops.parquet').geometry.values]
    return shapely.get_coordinates(s.geometry.values), s['type'].fillna('').astype(str).to_numpy(), shapely.get_coordinates(st)
def near(t): e, n = parse(t); return [q for i in (-1, 0, 1) for j in (-1, 0, 1) if (q := f'{e+i*SRC}_{n+j*SRC}') in REGION]
def split(S, d):
    """Two strips from one, at distance d."""
    out = []
    for k, m in enumerate((S.d <= d, S.d >= d)):
        c = type(S)(); c.__dict__ = dict(S.__dict__); x = np.r_[S.d[m], d] if k == 0 else np.r_[d, S.d[m]]; x = np.unique(x); f = lambda a: np.interp(x, S.d, a); c.d = x; c.p, c.n = np.c_[f(S.p[:, 0]), f(S.p[:, 1])], np.c_[f(S.n[:, 0]), f(S.n[:, 1])]
        c.lo, c.hi, c.kl, c.kr, c.guide = f(S.lo), f(S.hi), f(S.kl), f(S.kr), f(S.guide); c.f, c.b = [f(a) for a in S.f], [f(a) for a in S.b]; c.bikes = [dict(b, off=f(b['off'])) for b in S.bikes]; c.sub = (*S.sub, round(d)) if k else S.sub; out.append(c)
    out[0].last, out[1].first = False, False; n = ('g', S.chain, round(d)); out[0].node1 = out[1].node0 = n; return out, n
@lru_cache(1)
def aloft():
    """Service ways that the map ties to a motorway's bridge in the middle of its span: no car gets on there (Ironworkers, 34 m above Columbia Street; the only place in the region)."""
    w = net()['way']; return {i for L in joints().values() if sum(w.bridge[j] and w.cls[j] == 'motorway' and not w.link[j] for j, _ in L) > 1 for i, _ in L if w.cls[i] == 'service'}
def gather(src):
    """-> strips round the tile, cut in two at signals between junctions."""
    e, n = parse(src); A = AROUND; box = shapely.box(e-A, n-A, e+SRC+A, n+SRC+A); L = []; N = net(); w = N['way']
    for i in np.sort(all_chains().query(box, predicate='intersects')):
        for S in strips(i) if i not in aloft() else ():
            if not (np.abs(S.p-[e+SRC/2, n+SRC/2]).max(1) < SRC/2+A).any(): continue
            S.sub = (); S.node0 = int(w.a[i]) if S.first else ('t', i, S.no); S.node1 = int(w.b[i]) if S.last else ('t', i, S.no+1); L.append(S)
    street = [len([1 for k, _ in j if w.cls[k] != 'service']) for j in (joints().get(k, ()) for k in range(len(N['node'])))] if not hasattr(net, 'deg') else net.deg; net.deg = street
    big = N['node'][np.flatnonzero(np.array(street) > 2)]; P = np.concatenate([signals(t)[0] for t in near(src)]+[np.zeros((0, 7))]); xy = points()[0]; k = np.flatnonzero((np.abs(xy-[e+SRC/2, n+SRC/2]).max(1) < SRC/2+A)); mids = set()
    for q in xy[k]:
        if not len(P) or np.hypot(*(P[:, :2]-q).T).min() > 26 or np.hypot(*(big-q).T).min() < 24: continue
        T = shapely.STRtree([shapely.LineString(S.p) if len(S.p) > 1 else shapely.Point(S.p[0]) for S in L]); j = [j for j in T.query(shapely.Point(q), predicate='dwithin', distance=9) if L[j].w.cls != 'service']
        for j in sorted(j, reverse=True):
            S = L[j]; i = np.hypot(*(S.p-q).T).argmin(); d = float(S.d[i])
            if d-S.d[0] < 12 or S.d[-1]-d < 12: continue
            (a, b), node = split(S, d); L[j:j+1] = [a, b]; mids.add(node)
    count = joints(); slits = set(); out = []
    for S in L:                                                      # and where a bicycle path crosses or meets them
        for d in bikes.crossings(S)[::-1]:
            if d-S.d[0] < (14 if len(count.get(S.node0, '---')) > 2 else 7) or S.d[-1]-d < (14 if len(count.get(S.node1, '---')) > 2 else 7): continue
            (S, b), node = split(S, d); out.append(b); slits.add(node)
        out.append(S)
    return out, P, mids, slits
@lru_cache(24)
def crosswalks(t): c = painted(t)['cross']; return np.array(c, object), shapely.STRtree(c) if len(c) else None
def crosswalk(a, lo, hi):
    """Outer edge of the painted crosswalk across a leg between lo and hi, or None."""
    c, T = crosswalks(a.S.tile)
    if T is None: return None
    q = a.at([max(lo, 0), min(hi, a.L)]); line = shapely.linestrings(q); out = None
    for k in T.query(line, predicate='intersects'):
        g = shapely.intersection(c[k], line); v = shapely.get_coordinates(g); x = np.hypot(*(v-a.at([0.])[0]).T)
        if len(x) and lo <= x.mean() <= hi: out = max(out or 0, float(x.max()))
    return out
def meet(src):
    """-> strips, clusters: list of dict(nodes, legs, inner: strips swallowed by the junction), heads P, mids."""
    L, P, mids, slits = gather(src); at = {}; F = Find(); ring = net()['ring']
    for i, S in enumerate(L):
        S.legs = Leg(S, 0, i), Leg(S, 1, i)
        for a, n in zip(S.legs, (S.node0, S.node1)): a.node = n; at.setdefault(n, []).append(a)
        if S.chain in ring: F.join(S.node0, S.node1); F.join(('ring', ring[S.chain]), S.node0)
    inner = {i for i, S in enumerate(L) if S.chain in ring}; done = {}
    for turn in range(6):
        C = {}
        for n in at: C.setdefault(F(n), []).append(n)
        for c, ns in C.items():
            legs = [a for n in ns for a in at[n] if a.i not in inner]; key = (frozenset(ns), len(legs))
            if done.get(c) == key: continue
            done[c] = key; cuts(legs, [a for n in ns for a in at[n] if a.i in inner and a.e == 0])
        joined = False
        for i, S in enumerate(L):
            if i in inner: continue
            a, b = S.legs; h = [x.hard+back(x) if x.hard else 0. for x in (a, b)]; room = a.L-sum(h); g = [max(x, y.soft) for x, y in zip(h, (a, b))]
            if h[0] and h[1] and room < MIN or max(h) and a.L < max(h)+3 or a.L < 40 and min(g) > 0 and a.L-sum(g) < MIN or a.L < 25 and a.L-sum(g) < 2:
                if F(a.node) != F(b.node): F.join(a.node, b.node)
                inner.add(i); joined = True
        if not joined: break
    out = []
    for c, ns in C.items():
        legs = [a for n in ns for a in at[n] if a.i not in inner]
        if legs: out.append(dict(nodes=ns, legs=legs, inner=[L[i] for i in sorted({a.i for n in ns for a in at[n] if a.i in inner})], mid=any(n in mids for n in ns), slit=any(n in slits for n in ns)))
    return [S for i, S in enumerate(L) if i not in inner], out, P
# ---- how one drives
def cross(u, v): return u[0]*v[1]-u[1]*v[0]
def meeting(p, t, q, u):
    """Along how much of p + t and back from q - u the two straight lines meet: (a, b)."""
    k = cross(t, u)
    if abs(k) < .09: return None
    a = cross(q-p, u)/k; return a, float((q-p-t*a)@u)
def curve(p, t, q, u, tight=1.):
    """From p, heading t, to q, heading u: straight on, a round bend, straight on; where that does not go, a smooth S. tight < 1: a smaller bend, further out."""
    m = meeting(p, t, q, u); L = np.hypot(*(q-p)); turn = np.radians(angle(t, u))
    if m and m[0] > .5 and m[1] > .5 and abs(turn) > .2:
        a, b = m; T = min(a, b)*tight; X = p+t*a; R = T/np.tan(abs(turn)/2); A, B = X-t*T, X+u*T; n = np.array([-t[1], t[0]])*np.sign(turn); c = A+n*R; k = max(int(np.ceil(abs(turn)*max(R, 1)/1.)), 4); w = np.linspace(0, turn, k+1)
        arc = c+np.c_[-n[0]*np.cos(w)+n[1]*np.sin(w), -n[0]*np.sin(w)-n[1]*np.cos(w)]*R; return np.r_[p[None], arc, q[None]] if a > T+.05 or b > T+.05 else arc
    h = L*(.36 if abs(turn) < .6 else .5); s = np.linspace(0, 1, max(int(L), 6)+1)[:, None]; return (1-s)**3*p+3*s*(1-s)**2*(p+t*h)+3*s*s*(1-s)*(q-u*h)+s**3*q
def along(c): return np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
def tidy(c):
    c = np.asarray(c, float); m = np.r_[True, np.hypot(*np.diff(c, axis=0).T) > .02]; return c[m] if m.sum() > 1 else c[[0, -1]]
def bend(c):
    """Smallest radius on the way, measured over 2.4 m."""
    s = along(c)
    if s[-1] < 3: return 99.
    x = np.arange(0, s[-1], .6); q = np.c_[np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]; v = np.diff(q, axis=0); h = np.unwrap(np.arctan2(v[:, 1], v[:, 0])); k = 4
    return float(.6*k/max(np.abs(h[k:]-h[:-k]).max(), 1e-3)) if len(h) > k else 99.
def ends(c, r=2.):
    """Heading at the start and at the end of a line."""
    s = along(c); f = lambda x: np.array([np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]); L = s[-1]; a, b = f(min(r, L))-c[0], c[-1]-f(max(L-r, 0)); return a/max(np.hypot(*a), 1e-9), b/max(np.hypot(*b), 1e-9)
SPEED = {'motorway': 90, 'trunk': 60, 'primary': 50, 'secondary': 50, 'tertiary': 50, 'residential': 40, 'unclassified': 45, 'living_street': 20, 'service': 20}
# vehicles an hour in one direction at the busiest hour, INVENTED from what such streets usually carry; the ones everybody knows as heavy get more
FLOW = {'motorway': 3200, 'trunk': 1700, 'primary': 1000, 'secondary': 650, 'tertiary': 330, 'residential': 40, 'unclassified': 120, 'living_street': 30, 'service': 20}
HEAVY = {'Granville': 1.5, 'Kingsway': 1.35, 'Hastings': 1.3, 'Knight': 1.5, '1st Avenue': 1.4, 'Marine': 1.3, 'Trans-Canada': 1.4, 'Lions Gate': 1.3, 'Broadway': 1.2, 'Georgia': 1.3, 'Oak Street': 1.3, 'Cambie': 1.2, 'Boundary': 1.3, 'Lougheed': 1.3, 'Willingdon': 1.2}
def flow(w): return FLOW[w.cls]*(.45 if w.link else 1)*(1.35 if w.one and w.cls in ('primary', 'secondary', 'tertiary') else 1)*next((f for n, f in HEAVY.items() if n in w['name']), 1)
def allow(w):
    if w['sub'] == 'bus': return 4
    return 1+(4 if w['sub'] != 'alley' else 0)+(2 if w.cls not in ('residential', 'living_street') else 0)+(8 if w.cls not in ('motorway', 'trunk') else 0)
def build(S, a, b, mouth):
    """Rows for one strip between the distances a and b. -> pieces in the order of S.d, with their lanes"""
    bikes.plan(S, a, b); P = [dict(p, a=u, b=v) for p in drive(S, a, b, mouth) for x in [sorted({p['a'], p['b'], *(x for x in S.slits if p['a']+1 < x < p['b']-1)})] for u, v in zip(x[:-1], x[1:])]; S.slits = {x for p in P for x in (p['a'], p['b'])}; out = []; owner = S.tile; w = S.w; total = {1: max(len(S.f), 1), -1: max(len(S.b), 1)}
    for j, p in enumerate(P):
        row = {}
        for way, lanes in ((1, p['f']), (-1, p['b_'])):
            x = np.r_[p['a'], S.d[(S.d > p['a']+.3) & (S.d < p['b']-.3)], p['b']]; q = np.c_[np.interp(x, S.d, S.p[:, 0]), np.interp(x, S.d, S.p[:, 1])]; n = np.c_[np.interp(x, S.d, S.n[:, 0]), np.interp(x, S.d, S.n[:, 1])]; got = []
            for k, o, width in lanes:
                c = q+n*np.interp(x, S.d, o)[:, None]; c = c if way > 0 else c[::-1]
                l = Lane(key=(S.chain, S.no, S.sub, way, k, j), owner=owner, xy=tidy(c), kind=S.kind, allow=allow(w), speed=SPEED[w.cls]-(20 if w.link and w.cls in ('motorway', 'trunk') else 0), width=width, strip=S, span=(p['a'], p['b']), dir=way, n=total[way], flow=flow(w)/total[way]); got.append(l)
            for u, v in zip(got[:-1], got[1:]): u.right, v.left = v.key, u.key
            row[way] = got
        if p['shared']:
            for u, v in zip(row[1], row[-1]): u.against, v.against = v.key, u.key
        out.append((p['a'], p['b'], row))
    for way in (1, -1):                                              # one piece leads on to the next
        R = [r[way] for _, _, r in out if r[way]][::way]
        for u, v in zip(R[:-1], R[1:]):
            for l in u:
                m = next((x for x in v if x.key[4] == l.key[4]), None)
                if m is not None: glue(l, m); l.next.append([m.key, 1.]); m.fed = True
    S.rows = out; S.ins = {e: ([r[way] for _, _, r in out if r[way]] or [[]])[-1 if way > 0 else 0] for e, way in ((1, 1), (0, -1))}; S.outs = {e: ([r[way] for _, _, r in out if r[way]] or [[]])[0 if way > 0 else -1] for e, way in ((0, 1), (1, -1))}
    return [l for _, _, r in out for x in r.values() for l in x]+bikes.street(S, a, b)
def shift(l, v, at_end, reach):
    """Moves the end (or start) of a lane by v, less and less over `reach` metres."""
    s = along(l.xy); s = s[-1]-s if at_end else s; x = np.unique(np.r_[along(l.xy), np.linspace(0, min(reach, s.max()), 6) if not at_end else s.max()-np.linspace(0, min(reach, s.max()), 6)]); t = along(l.xy); c = np.c_[np.interp(x, t, l.xy[:, 0]), np.interp(x, t, l.xy[:, 1])]; y = x[-1]-x if at_end else x
    l.xy = tidy(c+ease(np.clip(1-y/reach, 0, 1))[:, None]*v)
def glue(a, b, reach=12.):
    d = b.xy[0]-a.xy[-1]
    if np.hypot(*d) < .02: b.xy[0] = a.xy[-1]; return
    La, Lb = along(a.xy)[-1], along(b.xy)[-1]; shift(a, d/2, True, min(reach, La)); shift(b, -d/2, False, min(reach, Lb)); b.xy[0] = a.xy[-1]
# ---- from one road into another
def paths(c):
    """Which nodes of a junction one can drive to from which, and the swallowed strips on the way: {node: {node: [(strip, with its line?)]}}."""
    go = {}
    for S in c['inner']:
        if S.f: go.setdefault(S.node0, []).append((S.node1, S, True))
        if S.b: go.setdefault(S.node1, []).append((S.node0, S, False))
    out = {}
    for n in c['nodes']:
        out[n] = {n: []}; todo = [n]
        while todo:
            u = todo.pop(0)
            for v, S, f in go.get(u, []):
                if v not in out[n]: out[n][v] = out[n][u]+[(S, f)]; todo.append(v)
    return out
def ground(c):
    """All that is road in a junction."""
    if 'road' not in c: c['road'] = shapely.union_all([a.body for a in c['legs']]+[a.body for S in c['inner'] for a in S.legs]).buffer(1.2); shapely.prepare(c['road'])
    return c['road']
def follow(p, t, q, u, via):
    """A way that keeps to the lanes of swallowed strips: round a roundabout, through a slip lane."""
    from scipy.ndimage import gaussian_filter1d
    pts = []
    side = lambda S, f, x: float((x-S.p[(i := np.hypot(*(S.p-x).T).argmin())])@S.n[i])*(1 if f else -1)
    a, b = side(*via[0], p), side(*via[-1], q)
    for k, (S, f) in enumerate(via): o = S.f if f else S.b; want = a+(b-a)*(k+.5)/len(via); o = min(o, key=lambda o: abs(float(np.mean(o))*(1 if f else -1)-want)); c = S.p+S.n*o[:, None]; pts.append(c if f else c[::-1])
    c = np.concatenate(pts); s = along(c); move = 0
    for x, w, back in ((p, t, 0), (q, u, 1)):                        # beside the line of the swallowed road, and going its way: over onto it bit by bit, 8 m for every metre
        i = min(int(np.hypot(*(c-x).T).argmin()), len(c)-2); v = (c[i+1]-c[i])/max(np.hypot(*(c[i+1]-c[i])), 1e-6); d = np.array([-v[1], v[0]])*cross(v, x-c[i]); r = min(8*np.hypot(*d), s[-1]*.45)
        if r > 6 and np.hypot(*d) < 6 and abs((x-c[i])@v) < 25 and abs(angle(w, v)) < 30: move = move+d*ease(np.clip(1-np.maximum((s[i]-s) if back else (s-s[i]), 0)/r, 0, 1))[:, None]
    c = c+move; c = c[((c-p)@t > 3) & ((q-c)@u > 3) & (np.hypot(*(c-p).T) > 3) & (np.hypot(*(c-q).T) > 3)]; k = np.arange(8, 0, -1)[:, None]*1.; c = tidy(np.r_[p-t*k, p[None], c, q[None], q+u*k[::-1]]); s = along(c); x = np.arange(0, s[-1]+.5, .5).clip(max=s[-1]); c = np.c_[np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]
    c = gaussian_filter1d(c, 6, axis=0, mode='nearest'); i, j = np.hypot(*(c-p).T).argmin(), np.hypot(*(c-q).T).argmin()
    if j <= i+2: return curve(p, t, q, u)
    c = c[i:j+1]; s = along(c)[:, None]; L = s[-1]; return tidy(c+(p-c[0])*ease(np.clip(1-s/6, 0, 1))+(q-c[-1])*ease(np.clip(1-(L-s)/6, 0, 1)))
def stay(p, q, u, v, k):
    """Straight on from p to q where a road only divides, or two run into one: along its own lane u as far as the node and from there along v, which lead over into each other as the lines on a bridge do (deck_lines.join; k: u's share of the step). A plain bend would cut across the lanes beside it. None if that gives no good way."""
    def part(c, x, last):                                            # the lane from x on (last: as far as x), its cut end drawn onto x
        g = shapely.LineString(c); d = g.project(shapely.Point(x)); L = g.length; a, b = (0, d) if last else (d, L)
        if b-a < 2: return x[None]
        s = np.r_[np.arange(a, b-.5, 1.), b]; w = shapely.get_coordinates(shapely.line_interpolate_point(g, s)); far = (b-s if last else s-a)[:, None]; return w+(x-w[-1 if last else 0])*ease(np.clip(1-far/min(12., b-a), 0, 1))
    A, B = part(u, p, False), part(v, q, True); d = B[0]-A[-1]; la, lb = along(A)[-1], along(B)[-1]
    if la+lb < 6: return None
    r = max(20., 8*np.hypot(*d)); ra, rb = min(r, la), min(r, lb); k = k if (rb if k == 0 else ra if k == 1 else min(ra, rb)) > .7*r else ra/(ra+rb); A = A+d*k*ease(np.clip(1-(la-along(A))/max(ra, .1), 0, 1))[:, None]; B = B-d*(1-k)*ease(np.clip(1-along(B)/max(rb, .1), 0, 1))[:, None]
    c = tidy(np.r_[A, B[1:]]); s = along(c); x = np.r_[np.arange(0, s[-1]-.5, 1.), s[-1]]; c = np.c_[np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]
    from scipy.ndimage import gaussian_filter1d
    c[1:-1] = gaussian_filter1d(c, 2., axis=0, mode='nearest')[1:-1]; return c if len(c) > 5 and bend(c) > 15 else None
def lane(l):
    """The whole line of a lane, from node to node, as it is driven."""
    S = l.strip; o = S.f if l.dir > 0 else S.b; k = l.key[4]; return None if l.kind == 5 or k >= len(o) else (S.p+S.n*np.asarray(o[k])[:, None])[::l.dir]
@lru_cache(24)
def pavement(t, what='walk'): from pipeline.streets.ways import of; g = shapely.get_parts(getattr(of(t), what)); return g, shapely.STRtree(g)
def kerbs(box, what='walk'):
    """The raised pavement inside a box, traffic islands with it; or the carriageway (what='road')."""
    e0, n0, e1, n1 = box; out = []
    for t in {tile_of(x, y) for x in (e0, e1) for y in (n0, n1)} & set(REGION): g, T = pavement(t, what); out += list(shapely.clip_by_rect(g[T.query(shapely.box(*box))], *box))
    g = shapely.union_all([x for x in out if not x.is_empty]) if out else shapely.MultiPolygon(); shapely.prepare(g); return g
def low(x, o): return not {x.kind, o.kind} & {3, 4} and not x.strip.w.bridge and not o.strip.w.bridge          # on a bridge the pavement lies below, and a drive leads over it
def berth(path, K):
    """How near a way comes to the raised pavement, its two ends aside."""
    g = shapely.LineString(path); return 9. if g.length < 4 or K.is_empty else float(shapely.distance(shapely.line_interpolate_point(g, np.arange(1.5, g.length-1.4, .6)), K).min())
KERB = 1.2          # so far inside the drawn carriageway runs the middle of a way through a junction
def verge(box):
    """What is no carriageway inside a box, and the carriageway."""
    R = kerbs(box, 'road'); G = (shapely.box(*box)-R).buffer(-.05).buffer(.05, join_style='mitre'); shapely.prepare(G); return G, R
def lack(path, G, R):
    """How far a way comes nearer to the edge of the carriageway than that or leaves it, summed over its length; its two ends aside."""
    g = shapely.LineString(path)
    if g.length < 4 or G.is_empty or R.is_empty: return 0.
    P = shapely.line_interpolate_point(g, np.arange(1.5, g.length-1.4, .5)); return float(np.clip(KERB-shapely.distance(P, G)+shapely.distance(P, R), 0, None).sum())
def inward(path, G, R, more=(0, 0.)):
    """The same way, moved bit by bit onto the carriageway until it is far enough from its edge; its ends stay, and a gentle way stays gentle. more: (1 to the left, -1 to the right; so much further where it moves that way)."""
    from scipy.ndimage import gaussian_filter1d
    s = along(path); r = bend(path); least = min(max(r-.3, min(r, 3.5)-.01), np.clip(.25*r, 3.7, 8)); best = lack(path, G, R), path; x = np.linspace(0, s[-1], int(s[-1]/.5)+2); c = np.c_[np.interp(x, s, path[:, 0]), np.interp(x, s, path[:, 1])]; hold = ease(np.clip(np.minimum(x, x[-1]-x)/3.5, 0, 1))[:, None]
    near_ = lambda P, g: shapely.get_coordinates(shapely.shortest_line(P, g)).reshape(-1, 2, 2)[:, 1]
    for _ in range(80):
        P = shapely.points(c); v = c-near_(P, G); d = np.hypot(*v.T); out = d < .02
        if out.any(): v[out] = near_(P[out], R)-c[out]; d[out] = -np.hypot(*v[out].T)
        t = np.gradient(c, axis=0); n = np.c_[-t[:, 1], t[:, 0]]/np.maximum(np.hypot(*t.T), 1e-6)[:, None]; w = np.sign((v*n).sum(1)); w = w*np.clip(KERB+.08+np.where(w == more[0], more[1], 0)-d, 0, 1.5)
        if np.abs(w).max() < .03: break
        c = c+n*(gaussian_filter1d(w, np.clip(s[-1]/6, 3, 10))*.9)[:, None]*hold; c = np.where(hold > .02, gaussian_filter1d(c, 1.5, axis=0, mode='nearest'), c); z = tidy(c); l = lack(z, G, R)
        if l < best[0]-.05 or more[1] and l < best[0]+.05:
            if min(a@b for a, b in zip(ends(path, .5), ends(z, 1.))) > .955 and bend(z) > least: best = l, z          # no kink where it leaves the lane
    return best[1]
def off_kerb(path, p, t, q, u, G, R, bus=False):
    """The same way, but as wide as it takes to keep the wheels off the corner; never on less than 4 m. bus: more room on the inner side, where the rear wheels cut in."""
    if G.is_empty or R.is_empty: return path
    turn = angle(t, u); inner = min(18/bend(path), 1.5) if bus and abs(turn) > 30 else 0.; W = [(lack(path, G, R), path)]
    if along(path)[-1] < 4 or W[0][0] < .05 and not inner: return path
    for f in (.85, .72, .6, .5, .4, .32):
        c = curve(p, t, q, u, f)
        if W[-1][0] < .05 or bend(c) < 4: break
        W.append((lack(c, G, R), c))
    if W[-1][0] < .05 and not inner: return W[-1][1]
    for l, c in sorted(W[1:], key=lambda x: x[0])[:2]+W[:1]: c = inward(c, G, R, (-np.sign(turn), inner)); W.append((lack(c, G, R)-(.02 if inner else 0), c))
    best = min(W, key=lambda x: x[0]); return best[1] if best[0] < W[0][0]-.3 or inner and best[0] < W[0][0]+.05 else path
def dodge(path, t):
    """The same way, but round the cars that are parked at the corner."""
    B, T = parked_near(t); k = [] if T is None else T.query(shapely.LineString(path), predicate='dwithin', distance=1.0)
    if not len(k): return path
    mid = B[k].mean(1); return push(path, shapely.union_all(shapely.polygons(B[k])), 1.05, lambda c: (c[:, None]-mid[None])[np.arange(len(c)), np.hypot(*(c[:, None]-mid[None]).transpose(2, 0, 1)).argmin(1)])
def push(path, G, need, out):
    """The same way, moved aside until it is `need` metres from G; its ends stay. out: which way to go from points that lie inside G."""
    from scipy.ndimage import gaussian_filter1d
    s = along(path)
    if s[-1] < 4: return path
    x = np.linspace(0, s[-1], int(s[-1]/.5)+2); c = np.c_[np.interp(x, s, path[:, 0]), np.interp(x, s, path[:, 1])]; hold = np.minimum(ease(np.clip(np.minimum(x, x[-1]-x)/2.5, 0, 1)), 1)[:, None]
    for _ in range(14):
        P = shapely.points(c); d = shapely.distance(P, G); m = d < need
        if not m.any(): break
        near_ = shapely.get_coordinates(shapely.shortest_line(P, G)).reshape(-1, 2, 2); v = c-near_[:, 1]; inside = d < .02
        if inside.any(): v[inside] = out(c[inside])
        t_ = np.gradient(c, axis=0); n = np.c_[-t_[:, 1], t_[:, 0]]/np.maximum(np.hypot(*t_.T), 1e-6)[:, None]; w = np.sign((v*n).sum(1))*np.where(m, need-d, 0); c = c+n*(gaussian_filter1d(w, 3)*1.3)[:, None]*hold
    c[1:-1] = gaussian_filter1d(c, 1.5, axis=0, mode='nearest')[1:-1]; c = tidy(c); turned = min(u@v for u, v in zip(ends(path), ends(c))); return c if turned > .97 and bend(c) > min(3.7, bend(path)-.3) else path
def past(L, t):
    """Lanes bend round what stands in their way: lamps at the edge of a back lane, benches and fences beside a path. Bicycles keep .5 m from it, cars .85. Their ends stay, and so do the lanes of streets, which lie where they are painted."""
    from pipeline.furniture.read import records
    from pipeline.life.heights import lay
    F = [np.c_[x, y, z][~np.isin(k, ['phase', 'signal', 'panel', 'blade', 'beacon'])] for k, x, y, z, *_ in map(records, near(t))]; F = np.concatenate(F); T = shapely.STRtree(shapely.points(F[:, :2])); other = {l.key: l for l in L}
    for l in L:
        if l.kind in (0, 2, 6): continue
        need = .5 if l.allow == 8 else .85; k = T.query(shapely.LineString(l.xy), predicate='dwithin', distance=need-.02)
        if not len(k): continue
        P = lay(l); k = k[np.abs(F[k, 2]-P[np.hypot(*(P[None, :, :2]-F[k, None, :2]).transpose(2, 0, 1)).argmin(1), 2]) < 1.2]; v = l.xy[-1]-l.xy[0]
        if not len(k): continue
        c = push(l.xy, shapely.multipoints(F[k, :2]), need, lambda c: np.tile([v[1], -v[0]], (len(c), 1))); o = other.get((*l.key[:2], -l.key[2], *l.key[3:])) if l.key[0] == 'b' else None
        if o is None or shapely.distance(shapely.LineString(c), shapely.LineString(o.xy)) > 1.17: l.z = None; l.xy = np.r_[l.xy[:1], c[1:-1], l.xy[-1:]]          # who comes the other way needs room too
def blocked(ways, t):
    B, T = parked_near(t); g = [shapely.LineString(w.xy) for w in ways]
    if T is None: return [False]*len(g)
    out = np.zeros(len(g), bool); out[T.query(g, predicate='dwithin', distance=.55)[0]] = True; return out
def moves(c, a, to):
    """Where traffic from leg a may go: [(leg, 0 straight on | 1 left | 2 right, angle)]."""
    out = []; t = ends(a.S.ins[a.e][0].xy, 4)[1]
    for b in c['legs']:
        if b is a or b.S is a.S and b.node == a.node or not b.S.outs.get(b.e): continue
        u = ends(b.S.outs[b.e][0].xy, 4)[0]; d = angle(t, u)
        if (id(a), id(b)) in c.get('bus', ()): out.append((b, d)); continue          # a bus goes there every day
        if b.node not in to[a.node] or abs(d) > 152 or abs(d) > 125 and a.w['name'] and a.w['name'] == b.w['name']: continue
        out.append((b, d))
    out = [x for x in out if x[0].S is not a.S] or out               # not once more round the loop one has just left
    if not out: return []
    good = lambda b, d: abs(d)-25*(a.w['name'] != '' and a.w['name'] == b.w['name'])-8*(a.w.cls == b.w.cls)+12*(b.w.link and not a.w.link)+30*(b.w.cls == 'service' and a.w.cls != 'service'); s = min(out, key=lambda m: good(*m)); ahead = s if abs(s[1]) < (62 if a.w['name'] and a.w['name'] == s[0].w['name'] else 48) else None
    return [(b, 0 if ahead and b is ahead[0] else 1 if (beside(b, ahead[0]) if ahead and b.node == ahead[0].node and abs(d-ahead[1]) < 25 else d-(ahead[1] if ahead else 0)) > 0 else 2, d) for b, d in out]
def beside(b, g):
    """On which side of leg g leg b leaves (left: more than 0), by where the two lie 20 m on: at a slow fork the directions at the node don't tell."""
    q = b.at([min(20., b.L)], 0)[0]; x = np.arange(0, min(40., g.L)+.1, 1.); p = g.at(x, 0); j = max(int(np.hypot(*(p-q).T).argmin()), 1); return cross(p[j]-p[j-1], q-p[j])
def pair(ins, outs, h):
    """Lanes straight on: {(number of the lane in, number of the lane out)}, by how they lie abreast."""
    n, m = len(ins), len(outs); nr = np.array([-h[1], h[0]]); y, z = [l.xy[-1]@nr for l in ins], [l.xy[0]@nr for l in outs]
    if n <= m:
        s = min(range(m-n+1), key=lambda s: sum(abs(y[k]-z[k+s]) for k in range(n))); got = {(k, k+s) for k in range(n)}; return got | {(0, j) for j in range(s) if abs(y[0]-z[j]) < 7} | {(n-1, j) for j in range(s+n, m) if abs(y[-1]-z[j]) < 7}, set()
    s = min(range(n-m+1), key=lambda s: sum(abs(y[k+s]-z[k]) for k in range(m))); return {(k+s, k) for k in range(m)}, {(k, 0) for k in range(s)} | {(k, m-1) for k in range(s+m, n)}
def connect(c):
    """The ways through a junction."""
    to = paths(c); ways = []; own = tile_of(*c['at']); ring = any(S.chain in net()['ring'] for S in c['inner'])
    for a in c['legs']:
        ins = a.S.ins.get(a.e) or []
        if not ins: continue
        M = moves(c, a, to); n = len(ins); round_ = lambda b, k: (lambda x, o: (g := curve(x.xy[-1], ends(x.xy, 1.2)[1], o.xy[0], ends(o.xy, 1.2)[0])) is not None and bend(g) > 3.4 and ground(c).buffer(.6).contains(shapely.LineString(g)))(ins[0 if k == 1 else -1], b.S.outs[b.e][0 if k == 1 else -1])
        if any(k == 0 for _, k, _ in M): M = [(b, k, d) for b, k, d in M if k == 0 or abs(d) < 100 or (id(a), id(b)) in c.get('bus', ()) or round_(b, k)]          # nearly back again round the tip of an island, or across it: no lane is kept for that
        L, G, R = ([m for m in M if m[1] == k] for k in (1, 0, 2)); go = {}
        def put(i, l, m, w=1.): go.setdefault(i, []).append((l, m, w))
        for m in G:
            outs = m[0].S.outs[m[0].e]; h = ends(ins[0].xy, 4)[1]+ends(outs[0].xy, 4)[0]; h /= np.hypot(*h); main, extra = pair(ins, outs, h)
            for i, j in sorted(main): put(i, outs[j], m)
            for i, j in sorted(extra):
                if not (i == 0 and L or i == n-1 and R): put(i, outs[j], m)
        if G or n == 1 or not (L and R):
            one = len(L)+len(R) == 1 and not G
            for m in L:
                outs = m[0].S.outs[m[0].e]
                for i in range(n if one else 1): put(i, outs[min(i, len(outs)-1)], m)
            for m in R:
                outs = m[0].S.outs[m[0].e]
                for i in range(n) if one else [n-1]: put(i, outs[max(len(outs)-(n-i), 0)], m)
        else:
            h = (n+1)//2
            for m in L:
                outs = m[0].S.outs[m[0].e]
                for i in range(h): put(i, outs[min(i, len(outs)-1)], m)
            for m in R:
                outs = m[0].S.outs[m[0].e]
                for i in range(min(h, n-1), n): put(i, outs[max(len(outs)-(n-i), 0)], m)
        for i, l in sorted(go.items()):
            x = ins[i]; done = []
            for o, (b, k, d), _ in l:
                p, q = x.xy[-1], o.xy[0]; t, u = ends(x.xy, 1.2)[1], ends(o.xy, 1.2)[0]; path = curve(p, t, q, u); via = to[a.node].get(b.node)
                if via and (ring or not ground(c).contains(shapely.LineString(path)) or any(S.w.link for S, _ in via) and max(shapely.distance(shapely.LineString(path), shapely.points(S.p[len(S.p)//2])) for S, _ in via) > 3): y = follow(p, t, q, u, via); path = y if ring or bend(y) > min(2., bend(path)-.5) else path          # the swallowed road may run past the corner and back
                tight = bend(path) if abs(angle(t, u)) > 120 else np.inf          # nobody turns round there only because off_kerb found a wider curve (490790,5456431: a way back past a red light)
                if low(x, o):
                    if 'kerbs' not in c: h = np.array([a_.p[0] for a_ in c['legs']]+[l_.xy[-1] for a_ in c['legs'] for l_ in a_.S.ins.get(a_.e) or []]); h = (*(h.min(0)-12), *(h.max(0)+12)); c['kerbs'], c['verge'] = kerbs(h), verge(h); c['paved'] = c['kerbs'], shapely.box(*h)-c['kerbs']
                    path = off_kerb(path, p, t, q, u, *c['verge' if shapely.distance(shapely.points([p, q]), c['verge'][1]).max() < .5 else 'paved'], (id(a), id(b)) in c.get('bus', ()))          # not drawn as carriageway there (a bus loop, the region's border): off the raised pavement at least
                keep = not (k or via or a.hard or b.hard) and a.w.link == b.w.link and np.hypot(*(q-p)) > 10 and (y := lane(x)) is not None and (z := lane(o)) is not None and (y := stay(p, q, y, z, give(x.strip, o.strip))) is not None          # not to or from a ramp: its line begins in the middle of the road
                if keep: path = y
                path = dodge(path, own if own in REGION else x.owner); r = 99. if keep else min(bend(path), tight); done.append((r, o, k, path, b))
            best = max(r for r, *_ in done); short = [m for m in done if along(m[3])[-1] < 34 or x.kind != 4 and m[4].street] or done          # nobody turns into a drive across half a big junction
            for r, o, k, path, b in done:
                hard = r < 3.4 and best > r+.5 or all(b is not m[4] for m in short) or abs(d) > 152
                if hard and (id(a), id(b)) not in c.get('bus', ()): c.setdefault('sharp', []).append(r); continue          # no car gets round there, and there is another way
                f = (flow(b.w)/max(len(b.S.outs[b.e]), 1))**.6*(3, .6, .8)[k]*(.5 if b.w.cls == 'service' else 1); v = 3.6*np.sqrt(2.2*r); W = Lane(key=('w', x.key, o.key), owner=own if own in REGION else x.owner, xy=tidy(path), kind=1, allow=4 if hard else x.allow & o.allow or 4, speed=int(np.clip(v, 10, max(x.speed, o.speed) if k else min(x.speed, o.speed))), width=min(x.width, o.width, 3.5), turn=k, leg=a, way=(x, o), strip=b); x.next.append([W.key, f]); W.next = [[o.key, 1.]]; ways.append(W)
    stuck = blocked(ways, own if own in REGION else ways[0].owner) if ways else []; K = c.get('kerbs')
    for W in [w for w, b in zip(ways, stuck) if b or K is not None and low(*w.way) and berth(w.xy, K) < .3]:          # cars parked in the mouth of a lane, a raised island in the way: whoever has another way does not go there
        i, o = W.way
        if (id(W.leg), id(W.strip)) in c.get('bus', ()): continue
        if any(w is not W and w.way[0] is i for w in ways) and any(w is not W and w.way[1] is o for w in ways): ways.remove(W); i.next = [n for n in i.next if n[0] != W.key]
    fed = {id(w.way[1]) for w in ways}
    for b in c['legs']:                                              # a short lane that nobody would ever drive into: from where the lane beside it is reached
        outs = b.S.outs.get(b.e) or []
        for j, o in enumerate(outs):
            if id(o) in fed or o.kind != 0 or along(o.xy)[-1] > 60: continue
            for w in [w for i in (j+1, j-1) if 0 <= i < len(outs) for w in ways if w.way[1] is outs[i]]:
                x = w.way[0]; path = dodge(curve(x.xy[-1], ends(x.xy, 1.2)[1], o.xy[0], ends(o.xy, 1.2)[0]), own if own in REGION else x.owner)
                if bend(path) < 4 or not x.allow & o.allow or not ground(c).contains(shapely.LineString(path)): continue
                W = Lane(key=('w', x.key, o.key), owner=w.owner, xy=tidy(path), kind=1, allow=x.allow & o.allow, speed=w.speed, width=min(x.width, o.width, 3.5), turn=w.turn, leg=w.leg, way=(x, o), strip=b); x.next.append([W.key, next(f for k, f in x.next if k == w.key)]); W.next = [[o.key, 1.]]; ways.append(W); break
    for W in ways: W.flow = W.way[0].flow*next(f for k, f in W.way[0].next if k == W.key)/sum(f for _, f in W.way[0].next)
    c['ways'] = ways; return ways
TOUCH = 2.1          # two paths closer than this: the cars on them would hit each other
def conflicts(ways):
    """[(i, j, metres along i, metres along j, do they end in the same lane?)] for ways that cross or join."""
    out = []; n = len(ways)
    if n < 2: return out
    P = []; X = []
    for w in ways: s = along(w.xy); x = np.r_[np.arange(0, s[-1], .7), s[-1]]; X.append(x); P.append(np.c_[np.interp(x, s, w.xy[:, 0]), np.interp(x, s, w.xy[:, 1])])
    g = shapely.linestrings(np.concatenate(P), indices=np.repeat(np.arange(n), [len(p) for p in P])); I, J = shapely.STRtree(g).query(g, predicate='dwithin', distance=TOUCH)
    for i, j in zip(I, J):
        if i >= j or ways[i].way[0] is ways[j].way[0]: continue
        same = ways[i].way[1] is ways[j].way[1]; D = np.hypot(*(P[i][:, None]-P[j][None]).transpose(2, 0, 1)); m = D < TOUCH; a, b = X[i], X[j]
        if not m.any(): continue
        if not same and ways[i].leg is ways[j].leg and D.min() > min(1.95, np.hypot(*(P[i][0]-P[j][0]))-.3): continue          # side by side out of the same road
        k = None
        if not same and shapely.crosses(g[i], g[j]):
            q = shapely.get_coordinates(shapely.intersection(g[i], g[j])); 
            if len(q): k = float(shapely.line_locate_point(g[i], shapely.Point(q[0]))), float(shapely.line_locate_point(g[j], shapely.Point(q[0])))
        out.append((i, j, *(k or (float(a[m.any(1).argmax()]), float(b[m.any(0).argmax()]))), same))
    return out
def cutline(l, a, b): s = along(l.xy); x = np.r_[a, s[(s > a+.05) & (s < b-.05)], b]; l.xy = tidy(np.c_[np.interp(x, s, l.xy[:, 0]), np.interp(x, s, l.xy[:, 1])])
def clear(c, rides=()):
    """No lane lies across the way of others before its stop bar or behind the junction: such lanes end earlier or begin later. rides: where bicycle paths cross. -> anything changed?"""
    W = [*c['ways'], *rides]; changed = False; first = len(c['ways'])
    if len(W) < 2: return False
    T = shapely.STRtree([shapely.LineString(w.xy) for w in W]); done = []
    for a in c['legs']:
        for side, lanes in ((0, (a.S.ins.get(a.e) or [])+a.S.rin[a.e]), (1, (a.S.outs.get(a.e) or [])+a.S.rout[a.e])):
            for l in lanes:
                L = float(along(l.xy)[-1]); g = shapely.LineString(l.xy); x = np.arange(0, min(L, 40), .5); x = x if side else L-x; P = shapely.line_interpolate_point(g, x); hit = 0.
                for j in T.query(g, predicate='dwithin', distance=1.5):
                    w = W[j]
                    if w.leg is a and side == 0 or w.strip is a and side or j >= first and (l.strip.w.bridge or l.strip.w.tunnel): continue
                    m = shapely.dwithin(P if j < first else P[:36], T.geometries[j], 1.5)
                    if m.any(): hit = max(hit, .5*np.flatnonzero(m).max()+1.6)
                if hit > (2.6 if not rides else 1.7) and L-hit > 3: done.append((l, side, hit, L))
    for l, side, hit, L in done: cutline(l, hit if side else 0, L if side else L-hit); changed = True
    if changed:
        for a in c['legs']:
            for l in a.S.ins.get(a.e) or []: l.next = []
        c.pop('sharp', None)
    return changed
def control(c, P):
    """What each road into a junction is told: a.head (offset, axis, axes) of the drawn signal, a.say (how its lanes end), a.prio (2 main road, 1 gives way, 0 stops, -1 comes out of a lane or drive)."""
    legs = [a for a in c['legs'] if a.comes]; xy, typ, stops = points(); signs = P[1]; P = P[0]; hull = shapely.convex_hull(shapely.multipoints(np.concatenate([a.comes[k].xy[-1:] for a in legs for k in (0, -1)]+[a.p[:1] for a in c['legs']]))) if legs else None
    for a in legs: a.head = None; a.say = 0; a.prio = 2; a.to = ends(a.comes[0].xy, 5)[1]; a.pos = np.mean([l.xy[-1] for l in a.comes], 0)
    c['signal'] = False
    if not legs or joint(c): return
    H = P[(np.abs(P[:, :2]-c['at']).max(1) < 90)]; H = H[shapely.distance(shapely.points(H[:, :2]), hull) < 13] if len(H) else H; k = np.flatnonzero(np.abs(xy-c['at']).max(1) < 90); k = k[shapely.distance(shapely.points(xy[k]), hull) < 16] if len(k) else k; people = len(k) > 0 and all(typ[i].startswith(('Pedestrian', 'Special')) for i in k); real = len(H) and any(a.street for a in legs) and (c['mid'] or max(a.hard for a in c['legs']) > 0)          # where a road only divides nobody crosses anybody: the light near by is the next junction's
    if real:
        for a in legs:
            v = H[:, :2]-a.pos; x, y = v@a.to, v@np.array([-a.to[1], a.to[0]]); m = np.flatnonzero((H[:, 2:4]@a.to > .82) & (x > -4) & (x < 80) & (np.abs(y) < 32))
            if len(m) and a.street: h = H[m[np.argmin(x[m]+np.abs(y[m])*.5)]]; a.head = tuple(int(v) for v in h[4:7])
        for a in legs:
            if a.head or not a.street: continue
            o = np.abs(H[:, 2:4]@a.to); i = o.argmax(); h = H[i]; ax = {int(v) for v in H[:, 5]}
            if o[i] > .77: a.head = tuple(int(v) for v in h[4:7])          # its own head found no room: that of the traffic coming the other way
            elif not people: a.head = (int(H[0, 4]), next((k for k in range(int(H[0, 6])) if k not in ax), (int(H[0, 5])+1) % int(H[0, 6])), int(H[0, 6]))
        for a in legs:                                               # a slip road past the island, no stop bar painted: not part of the signal, it gives way
            if a.S.w.link and a.S.w.one and not any(w == (1 if a.e else -1) and abs(q-a.S.d[-1 if a.e else 0]) < 30 for q, w in a.S.bars): a.head, a.say, a.prio = None, 3, 1; continue
            if a.head: a.say = 7 if people else 1
            else: a.prio = -1 if not a.street else 0; a.say = 3 if not a.street else 2
        c['signal'] = True; return
    c['signal'] = False
    for a in legs:
        v = signs[:, :2]-a.pos; r = np.array([a.to[1], -a.to[0]]); half = max(float(np.interp(a.cut, a.x, a.l)-np.interp(a.cut, a.x, a.r)), 4); m = (signs[:, 2:4]@a.to > .7) & (np.abs(v@a.to) < 14) & (v@r > 0) & (v@r < half+4) if len(signs) else np.zeros(0, bool); x = stops[np.abs(stops-a.pos).max(1) < 30]; w = x-a.p[0]; o = -a.to; f = (w@o > 0) & (w@o < a.cut+16) & (np.abs(w@r) < 2.5); a.stop = bool(m.any() or f.any())
    street = [a for a in c['legs'] if a.street]; best = min((a.rank for a in street), default=9); main = [a for a in street if a.rank <= best+.01]; many = len({id(a) for a in legs if a.street})
    straight = [(a, b) for i, a in enumerate(street) for b in street[i+1:] if abs(angle(a.u, b.u)) > 148]
    def through(a, only): return any((a is x or a is y) and (x in only and y in only) for x, y in straight)
    for a in legs:
        if not a.street: a.prio, a.say = -1, 3; continue
        if a.stop: a.prio, a.say = 0, 2; continue
        if len(street) <= 2 or many < 2 and all(b is a or not b.street for b in legs): a.prio, a.say = 2, 0; continue
        if any(getattr(b, 'stop', False) for b in legs if b is not a) and (a in main or through(a, street)): a.prio, a.say = 2, 0
        elif len(main) < len(street): a.prio, a.say = (2, 0) if a in main else (1, 3)
        elif len(street) == 3 and straight: a.prio, a.say = (2, 0) if through(a, street) else (1, 3)
        else: a.prio, a.say = 1, 3
    s = [a for a in legs if a.street]
    if len(s) > 2 and all(a.stop for a in s): [setattr(a, 'say', 4) for a in s]
def yields(c, u, v, at, bt, same):
    """Does u give way to v, and v to u?"""
    a, b = u.leg, v.leg; ring = any(S.chain in net()['ring'] for S in c['inner']); opp = angle(a.to, b.to); facing = abs(opp) > 135
    if 5 in (u.way[0].kind, v.way[0].kind) and a is b: return (u.way[0].kind != 5 or u.turn == 1, v.way[0].kind != 5 or v.turn == 1) if (u.way[0].kind == 5) != (v.way[0].kind == 5) else (False, True)          # who turns lets the bicycle beside him go first
    if a is b: i = [l.key for l in a.S.ins[a.e]]; return (i.index(u.way[0].key) > i.index(v.way[0].key),)*1+(i.index(v.way[0].key) > i.index(u.way[0].key),)          # out of the same road: who keeps left goes first
    if c['signal'] and a.head and b.head:
        if a.head[::2] != b.head[::2]: return (at > bt, bt >= at)          # two clocks at one wide junction: who has come further goes first
        if a.head != b.head: return (u.turn == 2 and same and v.turn != 2, v.turn == 2 and same and u.turn != 2)          # right on red gives way, else the lights decide
        if facing: r = {0: 2, 2: 1, 1: 0}; return (r[u.turn] < r[v.turn], r[v.turn] < r[u.turn])
        return (a.cut > b.cut, b.cut >= a.cut)
    if a.prio != b.prio and not (ring and a.prio > -1 and b.prio > -1):
        lo = (a.prio < b.prio, b.prio < a.prio); return lo
    if ring: return (at < bt, bt <= at)
    if facing and u.turn != v.turn: r = {0: 2, 2: 1, 1: 0}; return (r[u.turn] < r[v.turn], r[v.turn] < r[u.turn])
    if abs(opp) < 40: k = (a.rank, -len(a.S.ins[a.e]), a.w.link, -cross(b.to, b.pos-a.pos)); m = (b.rank, -len(b.S.ins[b.e]), b.w.link, -cross(a.to, a.pos-b.pos)); return (k > m, not k > m)          # one road joins another
    return (opp > 0, not opp > 0)                                    # the right goes first
def network(src):
    S, C, P = meet(src); P = P, np.concatenate([signals(t)[1] for t in near(src)]+[np.zeros((0, 4))]); lanes = {}
    for c in C:
        c['at'] = np.mean([net()['node'][n] if isinstance(n, (int, np.integer)) else next(a for a in [*c['legs'], *(x for s in c['inner'] for x in s.legs)] if a.node == n).p[0] for n in sorted(c['nodes'], key=str)], 0)
        for a in c['legs']: a.c = c; a.cut = place(a, c)
    buses.ask(S)
    for s in S: fit(s)
    for turn in range(2):
        for c in C: roomier(c)
        for s in S: fit(s)
    lay = lambda s: setattr(s, 'L', build(s, s.d[0]+s.legs[0].cut, s.d[-1]-s.legs[1].cut, tuple(len(a.c['legs']) > 1 and not joint(a.c) for a in s.legs)))
    for s in S: lay(s)
    gaps = [c for c in C if joint(c) and not smooth_joint(c)]        # another number of lanes from here on: a stretch to change over
    for c in gaps:
        c['gap'] = True
        for a in c['legs']: a.cut = min(20., a.L*.3)
    new = {id(a.S): a.S for c in gaps for a in c['legs']}
    for c in C: new.update((id(a.S), a.S) for a in taper(c))
    for s in new.values(): fit(s); lay(s)
    for s in S:
        for l in s.L: lanes[l.key] = l
    ride, at_ = bikes.pieces(src, AROUND); cross_ = [l for l in ride if l.kind == 1 and not l.strip.w.bridge]; T = shapely.STRtree([shapely.linestrings(l.xy) for l in cross_])
    for c in C:
        control(c, P)
        if len(c['legs']) == 1:
            a = c['legs'][0]; real = isinstance(a.node, (int, np.integer))
            for l in a.S.ins.get(a.e) or []: l.end = 5 if real else 6
            continue
        if joint(c) and not c.get('gap'):
            for a, b in (c['legs'], c['legs'][::-1]):
                for x, y in zip(a.S.ins.get(a.e) or [], b.S.outs.get(b.e) or []): glue(x, y); x.next.append([y.key, 1.]); y.fed = True
            for w in bikes.on(c): lanes[w.key] = w
            for a in c['legs']:
                for l in a.S.rin[a.e]: l.end = 0 if l.next else 5
            continue
        W = connect(c)
        for _ in range(2):
            if clear(c, [cross_[k] for k in T.query(shapely.Point(c['at']), predicate='dwithin', distance=45)]): W = connect(c)
            else: break
        W += bikes.join(c, tile_of(*c['at']))
        for i, j, at, bt, same in conflicts(W): u, v = W[i], W[j]; p, q = yields(c, u, v, at, bt, same); u.foes.append((v.key, at, bt, int(p))); v.foes.append((u.key, bt, at, int(q)))
        for a in c['legs']:
            for l in [*(a.S.ins.get(a.e) or []), *a.S.rin[a.e]]:
                mine = [w for w in W if w.way[0] is l]; l.end = a.say if a.say in (1, 7) or any(f[3] for w in mine for f in w.foes) or a.say in (2, 4) and mine else 0; l.sig = a.head if a.say in (1, 7) else (0, 0, 0)
                if not mine: l.end = 5
        for w in W: lanes[w.key] = w
    C += bikes.paths(ride, at_, C, lanes); buses.ride(S, lanes)
    return lanes, S, C
def touch(lanes, src):
    """What meets what outside the junctions' own books: bicycle paths, a way that brushes another junction's, mouths of back lanes. A bicycle waits for cars, a way through a junction for the lane it touches."""
    from pipeline.life.heights import lay
    if not any(l.owner == src for l in lanes.values()): return                      # open sea
    L = list(lanes.values()); g = np.array([shapely.linestrings(l.xy) for l in L]); T = shapely.STRtree(g); own = np.array([i for i, l in enumerate(L) if l.owner == src]); before = {}; order = {l.key: i for i, l in enumerate(sorted(L, key=lambda l: str(l.key)))}
    for l in L:
        for k, _ in l.next: before.setdefault(k, []).append(l.key)
    def kin(l): on = [k for k, _ in l.next]; back = before.get(l.key, []); return {l.left, l.right, l.against, *on, *back, *(f[0] for f in l.foes), *(lanes[k].against for k in on+back), *(k for m in on for k in [*before.get(m, []), *(n for n, _ in lanes[m].next)]), *(k for m in back for k in [*(n for n, _ in lanes[m].next), *before.get(m, [])])}
    near = lambda i, q: (float(g[i].project(shapely.Point(q))), lay(L[i])); a, b = T.query(g[own], predicate='dwithin', distance=2.); seen = {}; tip = lambda i, s: s < 1.6 or s > g[i].length-1.6
    for i, j in zip(own[a].tolist(), b.tolist()):
        x, y = L[i], L[j]
        if i == j or x.kind == y.kind == 5 and x.strip is y.strip: continue
        if i not in seen: seen[i] = kin(x)
        if y.key in seen[i]: continue
        q = shapely.get_coordinates(shapely.shortest_line(g[i], g[j])); far = float(np.hypot(*(q[1]-q[0]))); rides = (x.allow == 8)+(y.allow == 8)
        if far > (2., 1.25, 1.2)[rides]: continue
        (u, P), (v, Q) = near(i, q[0]), near(j, q[1])
        if far > (1.5, 1.2, .8)[rides] and tip(i, u) and tip(j, v): continue          # they only begin or end beside each other, as at every mouth
        if abs(P[np.hypot(*(P[:, :2]-q[0]).T).argmin(), 2]-Q[np.hypot(*(Q[:, :2]-q[1]).T).argmin(), 2]) > 2.5: continue
        if 1 not in (x.kind, y.kind):                                # side by side is no meeting
            f = lambda k, s: shapely.get_coordinates(shapely.line_interpolate_point(g[k], [max(s-1, 0), s+1])); s, t = np.diff(f(i, u), axis=0)[0], np.diff(f(j, v), axis=0)[0]
            if rides and far > .6 and abs(cross(s, t)) < .5*np.hypot(*s)*np.hypot(*t): continue
        wait = lambda l: (l.allow == 8)*4+(l.kind == 1)*2; p = (wait(x), order[x.key]) > (wait(y), order[y.key]); x.foes.append((y.key, u, v, int(p)))
        if p and x.allow == 8:
            for k in before.get(x.key, []):
                if lanes[k].kind == 5 and lanes[k].end == 0: lanes[k].end = 3
def taper(c):
    """Where a road divides or two run into one, its lanes need a stretch to get from here to there: 5 m for every metre sideways, 5 m for every 10 degrees. -> legs whose lanes now begin or end further out"""
    if joint(c) or len(c['legs']) < 2: return []
    more = {}; mid = c['mid'] or c['slit']
    for a in c['legs']:
        ins = a.S.ins.get(a.e) or []
        for b in c['legs']:
            outs = b.S.outs.get(b.e) or []
            if a is b or not ins or not outs: continue
            t, u = ends(ins[0].xy, 4)[1], ends(outs[0].xy, 4)[0]
            if abs(angle(t, u)) > 45: continue
            h = (t+u)/np.hypot(*(t+u)); turn = abs(angle(a.p[0]-a.at([6.])[0], b.at([6.])[0]-b.p[0])) if a.node == b.node else 0
            for x in (a, b):
                if not mid and x.hard == 0 and 8 < turn < 45 and x.cut < turn/2: more[id(x)] = max(more.get(id(x), 0), turn/2-x.cut)          # the mapped line has a corner there: nobody turns on the spot
            if mid:                                                  # behind a crosswalk one lane less: who has to move over gets the room beyond it. Not where a bicycle lane would begin further out with it
                for i, j in pair(ins, outs, h)[1] if not b.S.bikes else (): v = outs[j].xy[0]-ins[i].xy[-1]; more[id(b)] = max(more.get(id(b), 0), min(5*abs(cross(h, v))+2, 34)-v@h)
                continue
            for i, j in pair(ins, outs, h)[0]:
                v = outs[j].xy[0]-ins[i].xy[-1]; need = min(5*abs(cross(h, v))+2, 34)-v@h; free_ = [x for x in (a, b) if x.hard == 0 or x is b]
                if need > 1:
                    for x in free_: more[id(x)] = max(more.get(id(x), 0), need/len(free_))
    out = [x for x in c['legs'] if id(x) in more]
    for x in out: x.cut += min(more[id(x)], x.L*.35)
    return out
def joint(c): return len(c['legs']) == 2 and not c['mid'] and not c['slit'] and not c['inner'] and max(a.hard for a in c['legs']) == 0
def smooth_joint(c):
    a, b = c['legs']
    for x, y in ((a, b), (b, a)):
        i, o = x.S.ins.get(x.e) or [], y.S.outs.get(y.e) or []
        if len(i) != len(o) or any(np.hypot(*(l.xy[-1]-m.xy[0])) > 1.3 or abs(angle(ends(l.xy, 1.)[1], ends(m.xy, 1.)[0])) > 10 for l, m in zip(i, o)): return False
    return True
FREE, BODY = .8, 4.          # from a lane's end to the crossing in front of it: a car's front stands .5 to 1.3 m before its lane's end (traffic.ts). So much of the lane before its end is under a standing car
@lru_cache(24)
def crossings(tile): c = [*painted(tile)['cross'], *bands(tile)]; return np.array(c, object), shapely.STRtree(c) if len(c) else None
def behind(a, x):
    """Where the lanes into the junction end so that nobody waits on a crossing, painted or only walked on: x, or up to 8 m further out. Measured along each lane, as wide as a car."""
    S = a.S; o = [-v[-1] for v in S.f] if a.e else [v[0] for v in S.b]; d = np.arange(max(a.hard-3, 0), min(x+16, a.L), .2); run = []
    if len(d) < 2 or not o: return x
    q = [a.at(d, v+s) for v in o for s in (-.8, 0, .8)]; l = [shapely.LineString(p) for p in q]
    for tile in {tile_of(*p) for v in q for p in v[[0, -1]]} & set(REGION):          # at a tile's edge the crossing may be the neighbour's
        c, T = crossings(tile)
        for k in set(T.query(l, predicate='intersects')[1].tolist()) if T is not None else ():
            on = d[np.any([shapely.contains_xy(c[k], *p.T) for p in q], 0)]
            if len(on): run.append((on[0], on[-1]))
    far, body = x+8-FREE, BODY
    for lo, hi in sorted(run):
        if lo < x+body and x-.3 < hi < far: x = hi+FREE; body = 1.5          # one more behind it only if the front would stand on that
    return x
def place(a, c):
    """How far from the node the lanes of a leg end: at bar(), and behind the crossings where the street has to wait at a junction of streets."""
    x = bar(a, c); return x if not (a.hard and a.into) or c['mid'] or c['slit'] and len(c['legs']) == 2 or len(c['legs']) == 1 or joint(c) else behind(a, x)
def bar(a, c):
    """At the painted stop bar, else before the painted crosswalk, else where a bar would be."""
    if len(c['legs']) == 1: return 0.
    if c['mid']: x = crosswalk(a, 0, 6); a.fixed = x is not None; return (x or 1.5)+.8
    if c['slit'] and len(c['legs']) == 2: return max((crosswalk(a, 0, 6) or 0)+.8, 2.9)
    if joint(c): return 0.
    d = a.hard+back(a) if a.hard else 0.; a.fixed = False
    if a.hard and a.into:
        way = 1 if a.e else -1; b = [x for x, w in ((a.S.d[-1]-q if a.e else q-a.S.d[0], w) for q, w in a.S.bars) if w == way and max(a.hard-12, 2) <= x <= a.hard+14]
        if b: a.fixed = True; x = min(b, key=lambda x: abs(x-a.hard-3)); a.hard = min(a.hard, x); return x+.2          # what is painted counts, also where another road's edge lies further out
        x = crosswalk(a, a.hard-1, a.hard+10)
        if x: return max(x+.6, d if not a.street else 0)
    elif a.hard and (x := crosswalk(a, a.hard-1, a.hard+10)): return x+.4
    return max(d, min(a.soft+1., 90.) if a.soft else 0)
def fit(S):
    """Both ends of a strip have to fit on it."""
    a, b = S.legs; room = a.L-MIN*.6
    if a.cut+b.cut > room:
        h = [min(x.hard+(2.6 if x.hard else 0), x.cut) for x in (a, b)]; more = [a.cut-h[0], b.cut-h[1]]; k = np.clip((room-sum(h))/max(sum(more), 1e-6), 0, 1); a.cut, b.cut = h[0]+more[0]*k, h[1]+more[1]*k
        if a.cut+b.cut > a.L-1.5: k = max(a.L-1.5, .3)/(a.cut+b.cut); a.cut *= k; b.cut *= k
def roomier(c):
    """Stops further back where a car could not get round the corner on 5 m."""
    if joint(c) or c['mid'] or c['slit'] or len(c['legs']) < 2: return
    for a in c['legs']:
        if not a.into: continue
        for b in c['legs']:
            if b is a or not b.out or a.w.link and b.w.link: continue
            t, u = -a.u, b.u; d = angle(t, u)
            if not 40 < abs(d) < 140: continue
            e = lambda x: (float(np.interp(x.cut, x.x, x.r)), float(np.interp(x.cut, x.x, x.l))); (ar, al), (br, bl) = e(a), e(b); two = lambda x: bool(x.S.f and x.S.b)
            if d < 0: o, i = max((ar+al)/2+1.5, al-2.4) if two(a) else al-1.9, min((br+bl)/2-1.5, br+2.4) if two(b) else br+1.9          # right turn: kerb lane to kerb lane
            else: o, i = (ar+al)/2+1.6 if two(a) else ar+1.9, (br+bl)/2-1.6 if two(b) else bl-1.9
            p, q = a.at([a.cut], o)[0], b.at([b.cut], i)[0]; m = meeting(p, t, q, u); need = 5.4*np.tan(np.radians(abs(d))/2)
            if not m: continue
            if m[0] < need and not a.fixed: a.cut += min(need-m[0], 7)
            if m[1] < need and not b.fixed: b.cut += min(need-m[1], 7)
