"""Where one drives along a road: strips(i) cuts chain i of ways.net() into Strips, one for each tile it runs through, with the lanes as streets/pack.py paints them there (painted.py), or as wide as the bridge deck, the back lane or the tunnel is.
All distances d run along the map's own line of the chain, so that two tiles agree on them; offsets are metres to the left of the strip's line p."""
import pickle, numpy as np, geopandas as gpd, pandas as pd, shapely
from copy import copy
from functools import lru_cache
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.region import region
from pipeline.life.painted import painted
from pipeline.life.ways import Way, net, STREET, BIG
from pipeline.streets.ways import USUAL, LANE_HALF, Line, curve
FOOT = ('footway', 'path', 'cycleway', 'pedestrian', 'rail'); STEP = 2.
KIND = {'motorway': 2, 'alley': 3, 'service': 4, 'bus': 6}
REGION = set(region())
def tile_of(x, y): return f'{int(x//SRC)*SRC}_{int(y//SRC)*SRC}'
@lru_cache(1)
def roads(): return gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['id', 'name', 'class', 'subclass', 'width', 'geometry'])
from pipeline.bridges.edges import road as kerbs
def middle(deck):
    """The drawn height along the middle of a deck; where two decks meet it is not the planned one. Older files know only that."""
    return np.array([np.interp(0, deck['xs'], c) for c in np.asarray(deck['zs']).T]) if 'xs' in deck else deck['z']
@lru_cache(24)
def decks(t):
    """Road decks of a tile as bridges/pack.py drew them, in map metres."""
    f = WORK/'G9'/f'{t}.pkl'
    if not f.exists(): return [], None
    o = parse(t); D = [d for d in pickle.loads(f.read_bytes()) if d['cls'] not in FOOT and not d['enclosed']]
    for d in D: d['g'] = shapely.transform(d['line'], lambda c: c+o); d['m'] = d['p']+o
    return D, shapely.STRtree([d['g'] for d in D]) if D else None
@lru_cache(24)
def index(t): L = painted(t)['lines']; return L, shapely.STRtree([l['g'] for l in L]) if L else None
@lru_cache(4096)
def smooth(row): r = roads(); return curve(r.geometry.iloc[row])
class Strip: pass
def runs(chain):
    """[(from, to, tile)] along the chain. A piece under 40 m goes to its neighbour, so nobody's lanes end right behind a junction."""
    g = net()['geo'][chain]; L = g.length; d = np.linspace(0, L, max(int(L/4), 2)+1); m = shapely.get_coordinates(shapely.line_interpolate_point(g, (d[1:]+d[:-1])/2)); t = np.array([tile_of(*q) for q in m]); cut = np.flatnonzero(t[1:] != t[:-1])+1
    R = [[d[a], d[b], t[a]] for a, b in zip(np.r_[0, cut], np.r_[cut, len(t)])]
    while len(R) > 1:
        k = min(range(len(R)), key=lambda i: R[i][1]-R[i][0])
        if R[k][1]-R[k][0] >= 40: break
        j = k-1 if k == len(R)-1 or k and R[k-1][1]-R[k-1][0] >= R[k+1][1]-R[k+1][0] else k+1; R[j] = [min(R[j][0], R[k][0]), max(R[j][1], R[k][1]), R[j][2]]; del R[k]
        i = 1
        while i < len(R):
            if R[i][2] == R[i-1][2]: R[i-1][1] = R[i][1]; del R[i]
            else: i += 1
    return R
def find(t, row, q):
    """The painted line that a part of the map's road `row` became: number, or None."""
    L, T = index(t); r = roads().iloc[row]; name = r['name'] if isinstance(r['name'], str) else r['id']; best = None
    if T is None: return None
    for i in T.query(shapely.Point(q), predicate='dwithin', distance=1.6):
        l = L[i]
        if l['cls'] != r['class'] or l['cls'] != 'motorway' and l['name'] != name: continue
        d = l['g'].distance(shapely.Point(q))
        if best is None or d < best[0]: best = d, i
    return best and best[1]
def even(lo, hi, n): return [hi-(hi-lo)*(k+.5)/n for k in range(n)]          # left to right
def lanes_of(l, ld, sg, one):
    """(forward, backward) lane centres of a painted line, each left to right as its own drivers see it; None where nothing is painted."""
    at = [np.interp(ld, l['s'], a)*sg for a in l['at']]
    if not at: return None
    if one: return sorted(at, key=lambda a: -a.mean()), []
    m = np.median(np.mean(at, 0)); right = sorted([a for a in at if np.median(a) < m-.4], key=lambda a: -a.mean()); left = sorted([a for a in at if np.median(a) > m+.4], key=lambda a: a.mean()); mid = [a for a in at if abs(np.median(a)-m) <= .4]
    return right, mid+left          # three lanes: the middle one changes direction by the hour on Lions Gate; here it leads into the city (against the map's line or not: see strips)
@lru_cache(1)
def joints():
    w = net()['way']; out = {}
    for i, (a, b) in enumerate(zip(w.a, w.b)): out.setdefault(a, []).append((i, 0)); out.setdefault(b, []).append((i, 1))
    return out
def usual(i, forward):
    """How many lanes the painted street has that leads up to a bridge or tunnel, or on from it, in the same direction: [counts]."""
    N = net(); w = N['way']; out = []
    for e in (0, 1):
        seen, j, f = {i}, i, e
        for _ in range(8):          # a bridge may be several chains
            node = w.b[j] if f else w.a[j]; go = [(k, g) for k, g in joints()[node] if k not in seen and w.cls[k] == w.cls[i] and w.one[k] == w.one[i] and (w.name[k] == w.name[i] or len(joints()[node]) == 2)]
            if len(go) != 1: break
            k, g = go[0]; seen.add(k); c = shapely.get_coordinates(shapely.line_interpolate_point(N['geo'][k], [.5], normalized=True))[0]; row = part_at(k, .5*N['geo'][k].length); t = tile_of(*c)
            if not (w.bridge[k] or w.tunnel[k]) and t in REGION and (m := find(t, row, c)) is not None and index(t)[0][m]['at']:
                l = index(t)[0][m]; n = len(l['at']); out.append(n if w.one[i] else (n+1)//2); break
            j, f = k, 1-g
    return out
def part_at(i, d):
    N = net(); s = 0
    for k, _ in N['chain'][i]:
        s += N['line'][k].length
        if d <= s: break
    return int(N['row'][k])
def strips(i, alone=False):
    """The Strips of chain i. alone: before they make room for the roads beside them."""
    N = net(); w = Way(i); g = N['geo'][i]; ends = np.cumsum([0]+[N['line'][k].length for k, _ in N['chain'][i]]); rows = [int(N['row'][k]) for k, _ in N['chain'][i]]; out = []
    for no, (d0, d1, t) in enumerate(R := runs(i)):
        if t not in REGION: continue
        s = np.unique(np.round(np.r_[np.arange(d0, d1, STEP), d1], 3))
        if len(s) > 2 and s[-1]-s[-2] < .5: s = np.delete(s, -2)
        q = shapely.get_coordinates(shapely.line_interpolate_point(g, s)); u = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(s+2, g.length)))-shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(s-2, 0))); part = np.clip(np.searchsorted(ends, s, 'right')-1, 0, len(rows)-1)
        S = Strip(); S.chain, S.no, S.tile, S.d, S.w, S.first, S.last = i, no, t, s, w, no == 0, no == len(R)-1; n = len(s); p, nr = np.zeros((n, 2)), np.zeros((n, 2)); lo, hi, kl, kr = (np.zeros(n) for _ in range(4)); sets, S.bars, S.drawn, S.quiet, S.guide, S.bikes, S.rides, S.rin, S.rout = [], [], True, True, np.full(n, np.nan), [], [], {0: [], 1: []}, {0: [], 1: []}
        for k in range(len(rows)):
            m = np.flatnonzero(part == k)
            if not len(m): continue
            c = q[m[len(m)//2]]; l = find(t, rows[k], c) if not (w.bridge or w.tunnel) and w.cls != 'service' else None; deck = None
            if l is not None:
                no_, l = l, index(t)[0][l]; Q = Line(l['g'], None, l['cls']); ld = shapely.line_locate_point(l['g'], shapely.points(q[m]))
                if len(m) > 1 and abs(abs(ld[-1]-ld[0])-(s[m[-1]]-s[m[0]])) > 3+.1*(s[m[-1]]-s[m[0]]): l = None          # a line that comes back to itself
            if l is not None:
                P, T, M = Q.at(ld); sg = np.sign((T*u[m]).sum(1).sum()) or 1; f = lambda a: np.interp(ld, l['s'], a)*sg; a, b = f(l['lo']), f(l['hi']); lo[m], hi[m] = np.minimum(a, b), np.maximum(a, b); a, b = f(l['c']-l['W']/2), f(l['c']+l['W']/2); kr[m], kl[m] = np.minimum(a, b), np.maximum(a, b)
                p[m], nr[m] = P, M*sg; sets.append((m, lanes_of(l, ld, sg, w.one))); S.quiet = l['quiet']
                for off, two in l['bike']:
                    o = f(off); side = 1 if np.nanmedian(o-f(l['c'])) > 0 else -1; k_ = next((x for x in S.bikes if x['side'] == side), None)
                    if not np.isfinite(o).any(): continue
                    if k_ is None: S.bikes.append(k_ := dict(side=side, off=np.full(n, np.nan), two=two))
                    k_['off'][m] = o
                for li, d, way in painted(t)['bars']:
                    if li == no_ and min(ld[0], ld[-1])-1 <= d <= max(ld[0], ld[-1])+1: x = np.argsort(ld); S.bars.append((float(np.interp(d, ld[x], s[m][x])), int(way*sg)))
                continue
            G = smooth(rows[k]) if w.cls != 'motorway' or w.bridge or w.tunnel else roads().geometry.iloc[rows[k]]; Q = Line(G, None, w.cls); P, T, M = Q.at(shapely.line_locate_point(G, shapely.points(q[m]))); sg = np.sign((T*u[m]).sum(1).sum()) or 1; M = M*sg
            width = roads().width.iloc[rows[k]]; h = (LANE_HALF if w['sub'] == 'alley' else np.clip(width/2, 1.5, 6) if width == width and width > 0 else 2.4) if w.cls == 'service' else {'motorway': 5.5}.get(w.cls, USUAL.get(w.cls, 4.4)) if not w.link else 2.5
            lo[m], hi[m], kr[m], kl[m] = -h, h, -h, h; D, T_ = decks(t) if w.bridge or w.cls != 'service' else ([], None)
            if T_ is not None and w.bridge:
                best = min(((D[j]['g'].distance(shapely.Point(c)), j) for j in T_.query(shapely.Point(c), predicate='dwithin', distance=1.6)), default=None); deck = best and D[best[1]]
            if deck:
                x = shapely.line_locate_point(deck['g'], shapely.points(q[m])); y = np.c_[np.interp(x, deck['d'], deck['m'][:, 0]), np.interp(x, deck['d'], deck['m'][:, 1])]; S.guide[m] = np.interp(x, deck['d'], middle(deck)); off = ((y-P)*M).sum(1); L, K = (np.interp(x, deck['d'], v) for v in kerbs(deck)); j = np.searchsorted(deck['d'], x).clip(0, len(deck['d'])-1); L, K = (L, K) if (deck['n'][j]*M).sum() > 0 else (K, L); S.kerbed = 'side' in deck; mid = (L-K)/2; e = np.maximum((L+K)/2-.25, 1.7); lo[m], hi[m], kr[m], kl[m] = off+mid-e, off+mid+e, off-K, off+L
            S.drawn = False if not deck and w.cls != 'service' else S.drawn; p[m], nr[m] = P, M; sets.append((m, None))
        S.p, S.n, S.lo, S.hi, S.kl, S.kr = p, nr, lo, hi, kl, kr; S.f, S.b = arrange(S, sets, i)
        if w.cls != 'service' and not (w.bridge or w.tunnel):
            within(S)
            if w.one: apart(S); fork(S)
        if w.cls != 'service' and not w.tunnel and not alone: beyond(S); crowded(S)
        S.kind = KIND.get(w['sub'] if w['sub'] in ('alley', 'bus') else w.cls, 0); out.append(S)
    return out
def arrange(S, sets, i):
    """Lane centres over the whole strip. Parts with the same number of painted lanes keep them; the others are divided evenly like the longest part."""
    w = S.w; n = len(S.d); best = max(sets, key=lambda x: (x[1] is not None, len(x[0]))); W = float(np.median(S.hi-S.lo))
    if best[1] is not None: nf, nb = len(best[1][0]), len(best[1][1])
    elif w.cls == 'service': nf, nb = 1, 0 if w.one else 1
    elif S.w.bridge or S.w.tunnel:
        if w.one: rival(S)
        W = float(np.median(S.hi-S.lo)); bike = bikeway(S)
        ride = [o for i in tree().query(shapely.linestrings(S.p) if len(S.p) > 1 else shapely.Point(S.p[0]), predicate='dwithin', distance=14) if paths()['way'].bridge[i] and (o := beside(S, paths()['geo'][i])) is not None]
        for o in ride if not getattr(S, 'kerbed', False) else ():                                               # a path on the same deck: the lanes stay off it
            if np.median(o-(S.lo+S.hi)/2) > 0: S.hi = np.minimum(S.hi, o-1.9)
            else: S.lo = np.maximum(S.lo, o+1.9)
        if ride or W-2.1*len(bike) < 2.7*(1 if w.one else 2): bike = []          # no room for a lane of their own: bicycles share the cars' lane
        S.rides = ride
        for e in bike:
            S.bikes.append(dict(side=e, off=S.hi-.95 if e > 0 else S.lo+.95, two=False))
            if e > 0: S.hi = S.hi-2.1
            else: S.lo = S.lo+2.1
        W = float(np.median(S.hi-S.lo)); like = [c for c in usual(i, True) if 2.8 <= (W if w.one else W/2)/c <= 5.5]; V = W if w.one else W/2; k = like[0] if like else max(1, min(int(round(V/3.5)), int(V/2.8))); nf, nb = (k, 0) if w.one else (k, k)
        if not w.one and w.cls == 'trunk' and 9 < W < 13.5: nf, nb = 1, 2          # Lions Gate
    else: nf, nb = (1, 0) if w.one else (1, 1)
    if nf+nb == 0: nf = 1
    if w.one: f, b = even(S.lo, S.hi, nf), []
    elif nf == nb: mid = (S.lo+S.hi)/2; f, b = even(S.lo, mid, nf), [2*mid-a for a in even(S.lo, mid, nf)]
    else: a = even(S.lo, S.hi, nf+nb); f, b = a[nb:], a[:nb][::-1]
    if best[1] is None and w.cls != 'service' and not w.one and nf == nb == 1 and not (w.bridge or w.tunnel): m = (S.lo+S.hi)/2; e = np.minimum((S.hi-S.lo)/4, 1.7); f, b = [m-e], [m+e]
    for m, o in sets:
        if o is not None and (len(o[0]), len(o[1])) == (nf, nb):
            for a, v in zip([*f, *b], [*o[0], *o[1]]): a[m] = v
    return f, b
@lru_cache(24)
def carriageway(t): from pipeline.streets.ways import of; g = of(t).road; shapely.prepare(g); return g
def within(S):
    """Near corners the measured width may reach further than the carriageway that is drawn: the lanes move in."""
    G = carriageway(S.tile); lo, hi = S.lo.copy(), S.hi.copy(); on = lambda o: shapely.contains_xy(G, S.p+S.n*o[:, None])
    for v, way in ((lo, 1), (hi, -1)):
        m = ~on(v+way*.25)
        for _ in range(12):
            if not m.any(): break
            v[m] += way*.25; m &= ~on(v+way*.25)
        v[m] = (S.lo if way > 0 else S.hi)[m]                       # no road there at all: a place that is drawn otherwise
    m = (hi-lo > 2.5) & ((lo > S.lo) | (hi < S.hi))
    if not m.any(): return
    k = np.where(m, (hi-lo)/np.maximum(S.hi-S.lo, .1), 1); move = lambda a: np.where(m, lo+(a-S.lo)*k, a); S.f, S.b = [calm(move(a), S.d) for a in S.f], [calm(move(a), S.d) for a in S.b]; S.lo, S.hi, S.kr, S.kl = np.where(m, lo, S.lo), np.where(m, hi, S.hi), np.where(m, np.maximum(lo, S.kr), S.kr), np.where(m, np.minimum(hi, S.kl), S.kl)
def crowded(S):
    """Lanes lie 2.6 m apart, 2.4 on a short piece: a car is 1.9 m wide, a bus 2.6. Where more are painted than the road has room for, those stay, from the kerb on, that are far enough from each other: so one still drives between the lines. One lane each way may come nearer, drive() lets them take turns."""
    tight = lambda a, b: np.median(np.abs(a-b)) < 2.6 or np.percentile(np.abs(a-b), 10) < 2.4
    def keep(L):
        out = L[-1:]
        for o in L[-2::-1]: out = out if tight(o, out[0]) else [o]+out
        return out
    was = len(S.f), len(S.b); S.f, S.b = keep(S.f), keep(S.b)
    while S.f and S.b and len(S.f)+len(S.b) > 2 and np.percentile(S.b[0]-S.f[0], 25) < 2.1: S.f, S.b = (S.f[1:], S.b) if len(S.f) >= len(S.b) else (S.f, S.b[1:])
    if (len(S.f), len(S.b)) == (1, 0) != was: S.f = [(S.lo+S.hi)/2]
def facing(S, r, least, ok):
    """How far to the left of S the next one-way road runs that comes the other way, at each station; 99 where none does within r metres. ok(chain): does it count?"""
    N = net(); w = N['way']; t = np.c_[S.n[:, 1], -S.n[:, 0]]; far = np.full(len(S.d), 99.)
    for j in all_chains().query(shapely.linestrings(S.p) if len(S.p) > 1 else shapely.Point(S.p[0]), predicate='dwithin', distance=r):
        if j == S.chain or not w.one[j] or not ok(j): continue
        g = N['geo'][j]; q = shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(0, g.length+.5, 1.))); v = np.gradient(q, axis=0) if len(q) > 1 else q*0; k = ((q > S.p.min(0)-r) & (q < S.p.max(0)+r)).all(1); q, v = q[k], v[k]
        if len(q): D = q[None]-S.p[:, None]; x = (D*t[:, None]).sum(2); y = (D*S.n[:, None]).sum(2); far = np.minimum(far, np.where((np.abs(x) < 1.) & (y > least) & (y < r) & ((v[None]*t[:, None]).sum(2) < -.75*np.hypot(*v.T)), y, 99).min(1))
    return far
def apart(S):
    """Where the two one-way halves of a street run together, the measured width of each is that of the whole street: each keeps to its side of the middle."""
    w = net()['way']; far = facing(S, 18, -.6, lambda j: w.cls[j] != 'service'); lim = np.maximum(far/2-.2, S.lo+1.6); m = S.hi > lim+.15
    if not m.any(): return
    W = np.where(m, lim, S.hi)-S.lo; n = max(min(len(S.f), int(np.percentile(W[m], 25)/2.75)), 1); new = np.where(m, lim, S.hi); full = even(S.lo, new, n)
    S.f = full if n != len(S.f) else [np.where(m, a, b) for a, b in zip(full, S.f)]; S.f = [calm(a, S.d) for a in S.f]; S.hi = new; S.kl = np.minimum(S.kl, np.where(m, lim, S.kl))
def beyond(S, r=18.):
    """The same for any two streets beside each other (Stewardson Way and Sixth Avenue 504081,5449722): where a lane of S lies on the other one's ground, all of S keeps to its side of the line between them, which is nearer to the narrower street. A motorway's width is not measured on the ground, so there it keeps its lanes and the ramp keeps off them; on a bridge the deck may take in the ramp's. But a drawn bridge has its real width: it changes only where its outer lane runs within 2.1 m of one of the other road's for 100 m (Highway 91A 502995,5446899), a ramp for 40 m; at a short fork it stays as it is painted (Granville Bridge 489974,5457393)."""
    N = net(); w = N['way']; i = S.chain; u = np.c_[S.n[:, 1], -S.n[:, 0]]; half = lambda j: 2.5 if w.link[j] else {'motorway': 5.5}.get(w.cls[j], USUAL.get(w.cls[j], 4.4)); L, R = np.full(len(S.d), 99.), np.full(len(S.d), -99.); big = lambda j: w.cls[j] == 'motorway' and not w.link[j] and not w.bridge[j]
    if len(S.d) < 3: return
    rest = []
    for j in all_chains().query(shapely.linestrings(S.p), predicate='dwithin', distance=r):
        if w.cls[j] == 'service' or w.tunnel[j] or big(i) and w.link[j]: continue
        g = N['geo'][j]; x = np.arange(0, g.length+.5, 1.).clip(max=g.length); q = shapely.get_coordinates(shapely.line_interpolate_point(g, x)); v = np.gradient(q, axis=0) if len(q) > 1 else q*0; D = q[None]-S.p[:, None]; a = (D*u[:, None]).sum(2); y = (D*S.n[:, None]).sum(2)
        ok = (np.abs(a) < 1.) & (np.abs(y) < r) & (np.abs(y) > (4.5 if {w.a[i], w.b[i]} & {w.a[j], w.b[j]} else 3)) & (np.abs((v[None]*u[:, None]).sum(2)) > .85*np.hypot(*v.T))          # where they part they share the ground: turns.cuts begins the lanes behind that
        for node, start in ((w.a[i], True), (w.b[i], False)):          # they part there: only from where they no longer touch, else their lanes would begin before that (Main Street 498304,5461382)
            if j == i or node not in (w.a[j], w.b[j]): continue
            m = np.flatnonzero(((np.abs(a) < 1.) & (np.abs(y) <= 4.5)).any(1)); m = m[m < len(ok)/2] if start and w.b[i] in (w.a[j], w.b[j]) else m[m >= len(ok)/2] if not start and w.a[i] in (w.a[j], w.b[j]) else m
            if len(m): ok[slice(0, m[-1]+1) if start else slice(m[0], None)] = False
        if j == i: ok &= np.abs(x-S.d[:, None]) > 30          # a loop that comes back beside itself
        if w.bridge[j] != w.bridge[i]: b = i if w.bridge[i] else j; ok &= (np.minimum(*(np.hypot(*(S.p-N['node'][c[b]]).T) for c in (w.a, w.b))) < 40)[:, None]          # level with each other only at the bridge's ends
        k = np.where(ok, np.abs(y), 99).argmin(1); m = ok[np.arange(len(k)), k]; y = y[np.arange(len(k)), k]; e = np.abs(y)-4.8 if big(j) else np.abs(y)*half(i)/(half(i)+half(j))-.2; L, R = np.where(m & (y > 0), np.minimum(L, e), L), np.where(m & (y < 0), np.maximum(R, -e), R)
        if S.w.bridge and m.any() and j != i: rest += [shapely.linestrings(T.p+T.n*o[:, None]) for T in strips(j, True) for o in T.f+T.b if len(T.d) > 1]
    at = S.b[::-1]+S.f; over, under = at[0] > L-.9, at[-1] < R+.9
    if S.w.bridge: k = np.gradient(S.d); rest = shapely.union_all(rest); over, under = (o if k[o & (shapely.distance(shapely.points(S.p+S.n*q[:, None]), rest) < 2.1)].sum() >= (40 if S.w.link else 100) else o & False for o, q in ((over, at[0]), (under, at[-1])))
    if max(over.sum(), under.sum()) < 3: return
    reach = lambda lim: (lim[None]+.12*np.abs(S.d-S.d[:, None])).min(1); L, R = reach(L) if over.sum() > 2 else S.hi, -reach(-R) if under.sum() > 2 else S.lo; hi, lo = np.minimum(S.hi, L), np.maximum(S.lo, R); m = (hi < S.hi-.15) | (lo > S.lo+.15); nf, nb = len(S.f), len(S.b)
    if not m.any(): return
    left = S.b and over.sum() >= under.sum()          # with as many lanes each way, the one on the other road's side is lost
    while nf+nb > (2 if S.b else 1) and np.percentile((hi-lo)[m], 25)/(nf+nb) < (2.4 if S.w.bridge else 2.6): nf, nb = (nf, nb-1) if nb > nf or nb == nf and left else (nf-1, nb)
    least = 2.6*(nf+nb)-.8; lo = np.where(hi-lo < least, np.minimum(np.maximum(hi-least, S.lo), lo), lo); hi = np.where(hi-lo < least, np.minimum(lo+least, S.hi), hi)          # not on top of each other either, where the two roads come together
    a = even(lo, hi, nf+nb); same = (nf, nb) == (len(S.f), len(S.b)); put = lambda new, old: [calm(np.where(m, x, y) if same else x, S.d) for x, y in zip(new, old)]; S.f, S.b = put(a[nb:], S.f), put(a[:nb][::-1], S.b); S.lo, S.hi, S.kr, S.kl = lo, hi, np.maximum(S.kr, lo), np.minimum(S.kl, hi)
def fork(S):
    """Where a one-way road leaves another or joins it, the measured width takes in both: a lane that lies beyond the island, on the other one, is a lane of that road."""
    N = net(); w = N['way']; i = S.chain; u = np.c_[S.n[:, 1], -S.n[:, 0]]
    if len(S.f) < 2 or len(S.d) < 3: return
    for j in all_chains().query(shapely.linestrings(S.p), predicate='dwithin', distance=14):
        if j == i or not w.one[j] or w.bridge[j] or w.tunnel[j] or w.cls[j] == 'service' or not (w.a[i] == w.a[j] or w.b[i] == w.b[j]): continue
        g = N['geo'][j]; x = np.arange(0, g.length+.5, 1.).clip(max=g.length); q = shapely.get_coordinates(shapely.line_interpolate_point(g, x)); v = np.gradient(q, axis=0) if len(q) > 1 else q*0; D = q[None]-S.p[:, None]; a = (D*u[:, None]).sum(2); y = (D*S.n[:, None]).sum(2); ok = (np.abs(a) < 1.) & (np.abs(y) < 14) & ((v[None]*u[:, None]).sum(2) > .7*np.hypot(*v.T)); k = np.where(ok, np.abs(y), 99).argmin(1); m = ok[np.arange(len(k)), k]; y = y[np.arange(len(k)), k]; m &= np.abs(y) > 4
        if m.sum() < 2: continue
        off = lambda o: (np.abs(o-y) < np.abs(o)) & m & (shapely.length(shapely.difference(shapely.linestrings(np.stack([S.p, S.p+S.n*o[:, None]], 1)), carriageway(S.tile))) > .3); keep = [o for o in S.f if off(o).sum() < 2]
        if 0 < len(keep) < len(S.f):
            S.f = keep; e = np.where(m, y/2, np.nan)
            if np.nanmedian(e) > 0: S.hi = np.where(m, np.minimum(S.hi, np.maximum(e, keep[0]+1.4)), S.hi)
            else: S.lo = np.where(m, np.maximum(S.lo, np.minimum(e, keep[-1]-1.4)), S.lo)
def rival(S):
    """On a pair of one-way bridges the scan often gives both the width of the whole deck: each keeps to its own side of the middle between them, as far as they run side by side."""
    w = net()['way']; far = facing(S, 26, .5, lambda j: w.bridge[j] or w.cls[j] == 'motorway'); S.hi = np.maximum(np.minimum(S.hi, far/2-.5), S.lo+1.6); S.kl = np.minimum(S.kl, np.maximum(far/2, S.hi))
def beside(S, g):
    """How far to the left of a strip a line runs, at each station, or None if it does not run along it on the same deck."""
    x = np.arange(0, g.length+1, 2.).clip(max=g.length); q = shapely.get_coordinates(shapely.line_interpolate_point(g, x)); k = np.hypot(*(S.p[:, None]-q[None]).transpose(2, 0, 1)).argmin(1); v = q[k]-S.p; along_ = np.abs((v*np.c_[S.n[:, 1], -S.n[:, 0]]).sum(1)) < 1.5; o = (v*S.n).sum(1); ok = along_ & (o > S.lo-1.5) & (o < S.hi+1.5)
    return np.interp(S.d, S.d[ok], o[ok]) if ok.mean() > .5 else None
def paths(): from pipeline.life.bikes import net as n; return n()
def tree(): from pipeline.life.bikes import tree as t; return t()
@lru_cache(1)
def all_chains(): return shapely.STRtree(net()['geo'])
@lru_cache(1)
def bikeways():
    """Lanes on the roadway itself: not those raised (R), beside the road (OSS, OSB) or for both directions on one side: these are paths, and mapped as such."""
    g = pd.concat([gpd.read_parquet(WORK/'vec'/f'{n}.parquet') for n in ('city_bikeways', 'by_bikeways')]); g = g[g.status.eq('Active') & g.bikeway_type.isin(['Protected Bike Lanes', 'Painted Lanes']) & ~g.subtype.isin(['R', 'OSS', 'OSB']) & ~g.bikeway_direction.eq('Bidirectional')]; return shapely.STRtree(g.geometry.values)
def bikeway(S):
    """Sides (1 left, -1 right) of a bridge that a bicycle lane takes, where one runs along it and the map has no path of its own for it."""
    P = shapely.points(S.p); along = lambda T, r, ok=lambda i: True: any((shapely.distance(T.geometries[i], P) < r).mean() > .6 for i in T.query(P[len(P)//2], predicate='dwithin', distance=r) if ok(i))
    return [] if not along(bikeways(), 13) or along(tree(), 14, lambda i: paths()['way'].bridge[i]) else [-1] if S.w.one else [-1, 1]

# ---- what is parked there
@lru_cache(24)
def parked(t, now=False):
    """Parked cars of a tile as boxes (n, 4, 2), map metres. Lanes always see those too that cars.clear has taken away for them since: without them more ways are free, and the lanes would be numbered otherwise than the neighbours were told. now: only those still there."""
    from pipeline.common import parts
    from pipeline.cars.pack import SIZE, KINDS, SCALE, OFF
    c, _ = parts.read('cars', t); f, k = parts.OUT/f'cars/{t}.bin', WORK/f'cars/whole/{t}.bin'
    if not now and f.exists() and k.exists() and k.stat().st_mtime_ns == f.stat().st_mtime_ns: c = np.fromfile(k, c.dtype)
    e0, n0 = parse(t); a = (c['hp'] & 8191)/8192*2*np.pi; xy = np.c_[e0+c['x']*SCALE-OFF, n0+SRC+OFF-c['z']*SCALE]; d = np.c_[np.sin(a), np.cos(a)]*(c['length']*.05)[:, None]; W = np.array([SIZE[k][1]/2 for k in KINDS])[c['kc'] & 7]; n = np.c_[-np.cos(a), np.sin(a)]*W[:, None]
    B = np.stack([xy+d+n, xy-d+n, xy-d-n, xy+d-n], 1); return B[(c['hp'] >> 13) != 4]          # not those on the roofs of car parks
@lru_cache(24)
def parked_near(t, now=False):
    e, n = parse(t); B = np.concatenate([parked(q, now) for i in (-1, 0, 1) for j in (-1, 0, 1) if (q := f'{e+i*SRC}_{n+j*SRC}') in REGION]+[np.zeros((0, 4, 2))]); m = B.mean(1); B = B[(np.abs(m-[e+SRC/2, n+SRC/2]) < SRC/2+60).all(1)]; return B, shapely.STRtree(shapely.polygons(B)) if len(B) else None
CAR, ROOM = 1.05, 5.4          # half a car and a hand's breadth; what two directions need to pass each other
def free(S, a, b):
    """How far one can drive to the left (L) and right (R) of the line between parked cars, at each station."""
    L, R = S.hi.copy(), S.lo.copy(); B, T = parked_near(S.tile)
    if T is None or S.w.bridge or S.w.tunnel or S.w.cls == 'motorway' or len(S.d) < 2: return L, R
    k = np.unique(T.query(shapely.linestrings(S.p), predicate='dwithin', distance=float(max(S.hi.max(), -S.lo.min()))+.2)); mid = (S.lo+S.hi)/2
    for box in B[k]:
        i = np.hypot(*(S.p[None]-box[:, None]).transpose(2, 0, 1)).argmin(1); u = np.c_[S.n[i, 1], -S.n[i, 0]]; v = box-S.p[i]; x, y = S.d[i]+(v*u).sum(1), (v*S.n[i]).sum(1)
        if x.max() < a or x.min() > b or y.min() > S.hi[i].max() or y.max() < S.lo[i].min(): continue
        m = (S.d > x.min()-2*STEP) & (S.d < x.max()+2*STEP)
        if y.mean() > mid[i].mean(): L[m] = np.minimum(L[m], y.min())
        else: R[m] = np.maximum(R[m], y.max())
    return L, R
def grow(m, d, r):
    """m, and r metres before and behind."""
    if not m.any(): return m
    e = d[m]; j = np.searchsorted(e, d).clip(0, len(e)-1); return np.minimum(np.abs(e[j]-d), np.abs(e[np.maximum(j-1, 0)]-d)) <= r
def spans(m): return [(q[0], q[-1]) for q in np.split(np.arange(len(m)), np.flatnonzero(np.diff(m.astype(int)))+1) if m[q[0]]]
ease = lambda x: x*x*(3-2*x)
def give(a, b):
    """Where strip a goes on as b and their lanes do not meet: a's share of the step. A street's lanes stay where its paint is, those of a two-way road where it divides into two halves."""
    f, g = (2 if not S.w.bridge else 1 if S.f and S.b else 0 for S in (a, b)); return .5 if f == g else float(g > f)
def drive(S, a, b, mouth=(True, True)):
    """The lanes between distances a and b (stop bar to stop bar): list of pieces, each dict(a, b, f, b: lanes from left to right as their drivers see them [(number, offsets at S.d, width)], shared: both directions on the same ground).
    The offsets hold at all stations; a piece uses those between its a and b."""
    d, L, R = S.d, *free(S, S.d[0], S.d[-1]);          # cars at the mouths count too: a lane they block ends before
    mid = (S.lo+S.hi)/2; on = (d >= a) & (d <= b); on = on if on.any() else np.arange(len(d)) == np.abs(d-(a+b)/2).argmin()
    if len(S.f) == 1 and len(S.b) == 1:
        F = L-R; tight = F < ROOM; c = (L+R)/2; f0, b0 = np.maximum(S.f[0], R+np.minimum(1.4, F/2)), np.minimum(S.b[0], L-np.minimum(1.4, F/2)); k = ~tight & (b0-f0 < 2.4); f0, b0 = np.where(tight, np.minimum(f0, c), np.where(k, R+F/4, f0)), np.where(tight, np.maximum(b0, c), np.where(k, L-F/4, b0)); f, b_ = calm(f0, d, 1), calm(b0, d, -1); near = (d < a+8) & mouth[0] | (d > b-8) & mouth[1]
        roomy = near & (F >= 4.9); hard = grow((tight | (b_-f < 2.1)) & on & ~roomy, d, 4.) & ~roomy & on; at = np.flatnonzero(on)
        for i, j in spans(~hard & on):                               # a gap has to hold a car that waits
            if d[j]-d[i] < 7 and i > at[0] and j < at[-1]: hard[i:j+1] = True
        f, b_ = np.where(hard, f, np.minimum(f, (f+b_)/2-1.05)), np.where(hard, b_, np.maximum(b_, (f+b_)/2+1.05)); f, b_ = calm(f, d), calm(b_, d); out, x = [], a
        hard |= grow((b_-f < 1.95) & on, d, 1.)&on                   # rounding the corners off may have brought them together again
        for i, j in spans(~hard & on):
            if d[j]-d[i] < 7 and i > at[0] and j < at[-1]: hard[i:j+1] = True
        from scipy.ndimage import gaussian_filter1d, minimum_filter1d
        for _ in range(2):                                           # beside each other at the mouth of a narrow stretch both keep closer to the parked cars
            more = calm(np.where(grow(~hard & on, d, STEP), np.clip(2.12-(b_-f), 0, .6)/2, 0), d, 1); room = lambda x: gaussian_filter1d(np.minimum(more, minimum_filter1d(np.clip(x-CAR, 0, None), 5, mode='nearest')), 1, mode='nearest'); f, b_ = f-room(f-R), b_+room(L-b_)
        gap = b_-f                                                   # who waits at the mouth stands 2.1 m beside who comes out: the shared piece begins as much earlier, 15 m at most, and only where a car still has room to wait
        for i, j in spans(hard):
            for e, step in ((i, -1), (j, 1)):
                k = e+step
                while at[0] <= k <= at[-1] and not hard[k] and gap[k]+gap[k-step] < 4.2 and abs(d[k]-d[e]) <= 15: k += step
                if at[0] <= k <= at[-1] and abs(d[k]-d[e]) <= 15 and abs(d[k]-d[at[0 if step < 0 else -1]]) >= 7: hard[min(e, k-step):max(e, k-step)+1] = True
        for i, j in spans(~hard & on):
            if d[j]-d[i] < 7 and i > at[0] and j < at[-1]: hard[i:j+1] = True
        def piece(A, B, sh): m = (d >= A) & (d <= B); out.append(dict(a=A, b=B, f=[(0, f, wide(f, R, L if sh else (f+b_)/2, m))], b_=[(0, b_, wide(b_, R if sh else (f+b_)/2, L, m))], shared=sh))
        for i, j in spans(hard):
            A, B = max(a, d[i]-STEP/2) if i > at[0] else a, min(b, d[j]+STEP/2) if j < at[-1] else b
            if A > x: piece(x, A, False)
            piece(A, B, True); x = B
        if x < b or not out: piece(x, b, False)
        return out
    # more lanes than one: a lane with cars parked in it is no lane there; behind the last of them it is a pocket for those who turn
    sides, inner = [], {}
    for lanes, way in ((S.f, 1), (S.b, -1)):
        n = len(lanes)
        if not n: sides.append(None); continue
        order = np.array(lanes)*way; Rr, Ll = (R, L) if way > 0 else (-L, -R); one = not S.b or not S.f; edge = [(order[k]+order[k+1])/2 for k in range(n-1)]          # everything as the drivers see it: left is plus
        def sides_(Rr, Ll): return [Ll if k == 0 and one else np.minimum(order[0]*2-edge[0], Ll) if k == 0 and n > 1 else np.minimum((mid*way) if k == 0 else edge[k-1], Ll) for k in range(n)], [Rr if k == n-1 else np.maximum(edge[k], Rr) for k in range(n)]
        (left, right), empty = sides_(Rr, Ll), sides_(*((S.lo, S.hi) if way > 0 else (-S.hi, -S.lo)))
        go = d if way > 0 else -d; A, B = (a, b) if way > 0 else (-b, -a); start = np.full(n, A)
        for k in range(n):
            room = left[k]-right[k]; bad = (room < 2.35) & (room < empty[0][k]-empty[1][k]-.2)          # a lane that is painted that narrow is still one
            if bad.any(): start[k] = go[bad].max()+9
        full = start <= A; ok = full | (start <= B-20)
        if not full.any(): k = int(np.argmax([np.min((l-r)[on]) for l, r in zip(left, right)])); full[k] = ok[k] = True; start[k] = A
        # between lanes that go all the way no gap: the kerb side only
        x = np.sort(np.unique(np.r_[A, start[ok & ~full], B])); put = [np.clip(order[k], np.minimum(right[k]+CAR, (left[k]+right[k])/2), np.maximum(left[k]-CAR, (left[k]+right[k])/2)) for k in range(n)]
        put = [calm(o, d) for o in put]; P = []; inner[way] = put[0]*way
        for u, v in zip(x[:-1], x[1:]): P.append((u, v, [(k, put[k]*way, wide(put[k], right[k], left[k], (go >= u) & (go <= v))) for k in range(n) if ok[k] and start[k] <= u]))
        sides.append(P)
    if len(inner) == 2 and ((inner[-1]-inner[1] < 1.85) & on).sum() > 2:          # parked cars push the only lane of one direction over against the other's (Angus Drive 489184,5451079): one lane each way between them, in turns where that is too narrow
        T = copy(S); e = np.minimum((S.hi-S.lo)/4, 1.7); T.f, T.b = [mid-e], [mid+e]; return drive(T, a, b, mouth)
    out = []
    for P, way in zip(sides, (1, -1)):
        for u, v, lanes in P or []: out.append(dict(a=u if way > 0 else -v, b=v if way > 0 else -u, f=lanes if way > 0 else [], b_=lanes if way < 0 else [], shared=False))
    return sorted(out, key=lambda p: p['a'])
def wide(o, r, l, m): v = 2*np.minimum(l-o, o-r)[m]; return float(np.clip(np.percentile(v, 10) if len(v) else 3, 1.5, 6))
def calm(o, d, side=0):
    """The way a driver goes round what stands there: out of the way in good time (side 1: to the left of what is asked, -1: to the right), corners rounded."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    if len(o) < 4: return np.full(len(o), (o*side).max()*side) if side else o
    if not side: return gaussian_filter1d(o, 1.8, mode='nearest')
    o = o*side; k = maximum_filter1d(o, 7, mode='nearest')
    return gaussian_filter1d(k, 1.8, mode='nearest')*side
