"""Where people walk, cross, go in, sit and stand -> viewer/public/tiles/walks/SRC.bin (docs/LIFE.md has the format).
usage: python -m pipeline.life.walks SRC ...              after furniture, cars, wires, yards, shops, trees, names of the tile and those around it
       python -m pipeline.life.walks --over SRC ...       last, when tiles/roads is there: which lanes each crossing goes over
How: walks_net.py gives raw lines; here each is threaded through what stands about (thread), cut where nothing is free, its band measured, its height taken from the drawn meshes.
The centre of a person may be anywhere within `band`: things are 0.25 m further away, the kerb 0.35 m. `right` is right when walking from the first point to the last.
A tile's edge: ways are cut there, at gates that both tiles work out the same way (gates()). Gate k of side s (0 west, 1 east, 2 south, 3 north, counted from the south or west) is row 4k+s and starts there.
A crossing (kind 3) lies on the carriageway, whole from kerb to kerb; two only where a real median lies between, with a stretch of its own on it. Where a way runs over a back lane, a service road or the way into a car park that carries traffic (life/ways.py), that piece is a crossing of its own too (guard 2, `mouth` 1).
Arrays beyond docs/LIFE.md: `road` u1: 1 = along a roadway: none any more, where there is no pavement people walk on the grass beside the kerb; `mouth` u1: 1 = sidewalk over the mouth of a lane; `door_kind` u1: 0 shop, 1 main door of a building, 2 home (every third is there);
`over_of` u4: checksums of the roads tiles (this one, then those in `near`) from which `over` was made: if they differ from what is there, --over has to run again (walks_check says so).
REAL: sidewalks, paths, crossings, signals, doors, stops, benches, café sets, pitches. INVENTED: how busy a way is (crowd, rhythm: from shops, offices, stations, parks near by) and who stands where (walks_spots.py)."""
import json, os, sys, time, zlib, numpy as np, pandas as pd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from scipy.ndimage import maximum_filter1d, minimum_filter1d
from pipeline.common.grid import ORIGIN, OUT, SRC, WORK, parse
from pipeline.common.ground import Ground
from pipeline.common.scan import city
from pipeline.life import table
from pipeline.life.walks_ground import FINE, HERE, OFF, REACH, cast, cover, furniture, pieces, things
from pipeline.life.walks_decks import climb
from pipeline.life.walks_net import BRIDGE, CROSSING, EDGE, LAWN, PATH, PIER, PLATFORM, RAIL, SEAWALL, SIDEWALK, SQUARE, STAIRS, TRAIL, along, ends, once, raw, sea, site, sub, unit
from pipeline.streets.pack import Lift
from pipeline.streets.ways import U, area, flag, polygons
XZ, Y, LOW = .05, .025, -50                                          # units of positions and heights
BODY, KERBSIDE, STEP = .25, .35, .5                                  # half a person; how far from the kerb; stations along a way
SIDES = ((-1, 0), (1, 0), (0, -1), (0, 1))
LANE, NARROW, PASS, TALK = 2.1, 1.3, 1.6, (4, 5)                                # nobody stands nearer to the middle of a lane, of a back lane or bicycle lane; acts that need another
near = lambda src, s: '_'.join(str(v+d*SRC) for v, d in zip(parse(src), SIDES[s]))

# ---- the tile's edge
def cuts(g, axis, at):
    """Where a line crosses the edge x (axis 0) or y = at for good: not where it comes back within 30 m."""
    c = shapely.get_coordinates(g); v = c[:, axis]-at; k = np.flatnonzero((v[1:] > 0) != (v[:-1] > 0))
    if not len(k): return []
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; f = v[k]/(v[k]-v[k+1]); s = list(d[k]+f*(d[k+1]-d[k])); i = 0
    while i < len(s)-1:
        if s[i+1]-s[i] < 30: del s[i:i+2]; i = max(i-1, 0)
        else: i += 1
    return s
def clip(src):
    """The raw net inside the tile -> lines, kinds, for both ends the side of the tile where it was cut (-1: it was not). A crossing that lies across the edge belongs whole to the tile in the west or south, with the first metre of what follows."""
    n = raw(src); e0, n0 = parse(src); G, K = list(n.g), list(n.kind); C = [(-1, -1)]*len(G)
    for side, (axis, at) in enumerate(((0, e0), (0, e0+SRC), (1, n0), (1, n0+SRC))):
        inner = 1 if side % 2 == 0 else -1; out = []; arr = np.array(G, object); b = shapely.bounds(arr); lo, hi = b[:, axis], b[:, axis+2]; both = (lo < at) & (hi > at); keep = np.where(inner > 0, lo >= at, hi <= at); own = inner < 0; taken = {}
        if own or not own:                                            # crossings over the edge, and what goes on behind them
            e, u, m = ends(arr); at_node = [[] for _ in range(len(u))]
            for i, (a, z) in enumerate(e): at_node[a].append(i); at_node[z].append(i)
            for i in np.flatnonzero(both & (np.array(K) == CROSSING)):
                if not cuts(G[i], axis, at): continue
                far = [v for v in e[i] if (u[v, axis] > at)]; nxt = [j for v in far for j in at_node[v] if j != i]
                if len(far) == 1 and len(nxt) == 1 and K[nxt[0]] != CROSSING and not both[nxt[0]] and nxt[0] not in taken: taken[nxt[0]] = far[0]; both[i] = False; keep[i] = own
                elif len(far) == 1 and not nxt: both[i] = False; keep[i] = own
        for i, (g, k, c) in enumerate(zip(G, K, C)):
            if i in taken:
                L = g.length; s = min(1., L/2); first = e[i, 0] == taken[i]; a, z = (0., s) if first else (L-s, L); mine = sub(g, a, z) if own else sub(g, s, L) if first else sub(g, 0., L-s)
                cut_end = 1 if first == own else 0; c = list(c); c[cut_end] = side; out.append((mine, k, tuple(c))); continue
            if not both[i]:
                if keep[i]: out.append((g, k, c))
                continue
            s = cuts(g, axis, at); p = [0., *s, g.length]
            for j, (a, z) in enumerate(zip(p[:-1], p[1:])):
                q = shapely.get_coordinates(shapely.line_interpolate_point(g, np.linspace(a, z, 9)[1:-1]))[:, axis]
                if z-a > .05 and np.mean((q-at)*inner > 0) > .5: out.append((sub(g, a, z), k, (c[0] if j == 0 else side, c[1] if j == len(p)-2 else side)))
        G, K, C = [o[0] for o in out], [o[1] for o in out], [o[2] for o in out]
        if not G: break
    return np.array(G, object), np.array(K, int), np.array(C, int).reshape(-1, 2)
def gates(src):
    """Where ways leave the tile to the east (1) and north (3), as both tiles see it: {side: points}, how high where that is on a deck {side+4: NaN on the ground}, how high in any case {side+8}. Moved off whatever stands there."""
    raw(src); return once(HERE/'gates'/f'{src}.pkl', [HERE/'raw'/f'{src}.pkl', Path(__file__).with_name('walks_net.py')], lambda: gates_(src))
def gates_(src):
    G, K, C = clip(src); out = {}; F = free(src); D = raw(src).deck
    for side in (1, 3):
        have = near(src, side) in city(); i, j = np.nonzero(C == side) if have and len(G) else (np.zeros(0, int),)*2; p = shapely.get_coordinates(shapely.get_point(G[i], np.where(j == 0, 0, -1))) if len(i) else np.zeros((0, 2)); axis = 1 if side == 1 else 0
        o = np.lexsort([p[:, 1-axis], p[:, axis]]); p, i = p[o], i[o]; k = np.r_[True, (np.hypot(*np.diff(p, axis=0).T) > .3) | ((K[i[1:]] == BRIDGE) != (K[i[:-1]] == BRIDGE))] if len(p) else np.zeros(0, bool); p, i = p[k], i[k]; up = K[i] == BRIDGE; out[side+4] = np.array([D['z'][np.hypot(*(D['xy']-q).T).argmin()] if u else np.nan for q, u in zip(p, up)]); out[side] = np.where(up[:, None], p, F.move(p, np.isin(K[i], (EDGE,)), along=axis)) if len(p) else p; out[side+8] = np.where(up, out[side+4], Walks(src).ground(out[side])) if len(p) else np.zeros(0)
    return out

# ---- what is free
class Free:
    def __init__(s, src):
        s.site = S = site(src); g, z, k, up = things(src); g = g[~up]; s.kind = k[~up]; s.thing = g; s.thick = pieces(shapely.buffer(g, BODY+.02, quad_segs=3)); s.kerb, s.sill = (shapely.buffer(S.road, r, quad_segs=3) for r in (KERBSIDE, BODY)); s.lane = pieces([S.W.lanes, S.W.service, S.W.closed, S.W.apron, S.W.shoulder]); s.rail = shapely.buffer(S.rail, RAIL, quad_segs=3)
        s.T = {k: shapely.STRtree(getattr(s, k)) for k in ('thick', 'kerb', 'sill', 'lane', 'rail')} | {'hard': S.hard_, 'road': S.road_, 'water': S.water_}; s.hard, s.road, s.water = S.hard, S.road, S.water
    def on(s, what, p):
        out = np.zeros(len(p), bool); out[s.T[what].query(shapely.points(p), predicate='intersects')[0]] = True; return out
    def cost(s, p, soft):
        """How bad it is to stand at p. soft: True where grass is as good as pavement."""
        return 50*s.on('thick', p)+20*s.on('kerb', p)+6*~(s.on('hard', p) | soft)+30*s.on('water', p)*~s.on('hard', p)
    def move(s, p, soft, r=1.6, along=None):
        """Each point to the nearest good place; along: only in x (0) or y (1)."""
        if not len(p): return p
        a = np.arange(-r, r+.01, .2); q = np.array([(x, y) for x in a for y in a if np.hypot(x, y) <= r and (along is None or abs((x, y)[1-along]) < .01)]); P = (p[:, None]+q[None]).reshape(-1, 2); c = s.cost(P, np.repeat(np.asarray(soft, bool), len(q))).reshape(len(p), -1); lonely = c+4*np.hypot(*q.T)**2; tight = c > 15
        # a little room round it is worth a small move
        for d in ((.3, 0), (-.3, 0), (0, .3), (0, -.3)): lonely = lonely+1.5*(s.on('thick', P+d) | s.on('kerb', P+d)).reshape(len(p), -1)
        return P.reshape(len(p), -1, 2)[np.arange(len(p)), lonely.argmin(1)]
    def rows(s, p, n, road, soft, loose):
        """-> blocked, firm: for the steps OFF across each point. road: on a crossing; soft: on the grass beside a street; loose: near a crossing, where the kerb is no limit."""
        bad = cover(p, n, s.thick, s.T['thick']); kerb = cover(p, n, s.kerb, s.T['kerb']); firm = cover(p, n, s.hard, s.T['hard']); r, l = road[:, None], loose[:, None]
        if road.any(): firm[road] |= cover(p[road], n[road], s.lane, s.T['lane'])
        wet = cover(p, n, s.water, s.T['water']) & ~firm; firm[soft] = True; return bad | wet | kerb & ~r & ~l, firm

@lru_cache(2)
def free(src): return Free(src)

def stations(G):
    """All lines at STEP: points, left normals, first station of each line, distance along."""
    L = shapely.length(G); m = np.maximum(np.round(L/STEP).astype(int), 1)+1; first = np.r_[0, np.cumsum(m)]; i = np.repeat(np.arange(len(G)), m); d = (np.arange(first[-1])-first[i])*L[i]/(m[i]-1); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(G[i], np.clip(d, 0, L[i])))
    t = unit(at(d+1.)-at(d-1.)); return at(d), np.c_[-t[:, 1], t[:, 0]], first, d, i
def clearance(bad):
    """Metres to the nearest blocked step in the same row."""
    n = bad.shape[1]; a = np.full(bad.shape, 99., 'f4'); r = np.full(len(bad), 99., 'f4')
    for k in range(n): r = np.where(bad[:, k], 0, r+FINE); a[:, k] = r
    r[:] = 99.
    for k in range(n-1, -1, -1): r = np.where(bad[:, k], 0, r+FINE); a[:, k] = np.minimum(a[:, k], r)
    return a
def thread(bad, firm, first, reach=3., pin=True):
    """For each line the cheapest way across its rows: keeps clear of things, on firm ground, near the raw line, without sharp swings. -> offset (left is plus) of every station"""
    c = np.flatnonzero(np.abs(OFF) <= reach+1e-6); o = OFF[c]; C = clearance(bad)[:, c]; cost = 2.*(1-np.minimum(C, .9)/.9)**2+.05*o**2+.9*~firm[:, c]+300.*bad[:, c]; mid = len(o)//2; a, z = first[:-1], first[1:]-1
    for e in (a, z): cost[e] = np.where(np.arange(len(o)) == mid, 0, 1e6)
    m = np.diff(first); back = np.zeros((first[-1], len(o)), 'i1'); total = cost[a].copy(); order = np.argsort(-m); a, m = a[order], m[order]; total = total[order]; W = (0., .5, 2.)
    for k in range(1, m.max() if len(m) else 0):
        n = np.searchsorted(-m, -k, 'left'); T = total[:n]; best = T.copy(); arg = np.zeros(T.shape, 'i1')
        for j in (1, 2):
            for sg in (-j, j):
                v = np.full(T.shape, 1e9, 'f4'); v[:, max(-sg, 0):len(o)-max(sg, 0)] = T[:, max(sg, 0):len(o)-max(-sg, 0)]+W[j]; b = v < best; best[b] = v[b]; arg[b] = sg
        back[a[:n]+k] = arg; total[:n] = best+cost[a[:n]+k]
    pos = np.full(len(a), mid); out = np.zeros(first[-1], int); out[a+m-1] = mid
    for k in range(m.max()-1 if len(m) else 0, 0, -1): n = np.searchsorted(-m, -k, 'left'); r = a[:n]+k; pos[:n] += back[r, pos[:n]]; out[r-1] = pos[:n]
    return o[out]
def gaps(bad, col):
    """Free steps left and right of column col in each row: (right, left) in metres; -1 where col itself is blocked."""
    n = bad.shape[1]; i = np.arange(len(bad)); lo = np.where(bad, np.arange(n), -1); lo = np.maximum.accumulate(lo, 1)[i, col]; hi = np.where(bad, np.arange(n), n); hi = np.minimum.accumulate(hi[:, ::-1], 1)[:, ::-1][i, col]; on = bad[i, col]; return np.where(on, -1, (col-lo-1)*FINE), np.where(on, -1, (hi-col-1)*FINE)

def taut(P, A, B):
    """The shortest line from the first to the last of P through the gaps A (right) - B (left): it bends only where it must."""
    A, B = A.tolist(), B.tolist(); A[0] = B[0] = P[0].tolist(); A[-1] = B[-1] = P[-1].tolist(); n = len(A); turn = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]); at = R = L = A[0]; r = l = 0; out = [at]; k = 1
    while k < n:
        a, b = A[k], B[k]
        if turn(at, R, a) >= 0 or R == at:                            # the right side closes in
            if R == at or turn(at, L, a) <= 0 or L == at: R, r = a, k
            else: out.append(L); at = R = L; k = r = l; k += 1; continue
        if turn(at, L, b) <= 0 or L == at:
            if L == at or turn(at, R, b) >= 0 or R == at: L, l = b, k
            else: out.append(R); at = L = R; k = l = r; k += 1; continue
        k += 1
    if out[-1] != A[-1]: out.append(A[-1])
    if len(out) < 3 and out[0] == out[-1]: return P
    return out
def curls(G, turn=160, within=3.):
    """True for lines that cross themselves or turn by more than `turn` degrees within `within` metres."""
    out = ~shapely.is_simple(G) & (shapely.length(G) > .1)
    for k, g in enumerate(G):
        c = shapely.get_coordinates(g)
        if len(c) < 4: continue
        v = np.diff(c, axis=0); l = np.hypot(*v.T); v, l = v[l > 1e-6], l[l > 1e-6]; a = np.arctan2(v[:, 1], v[:, 0]); t = np.r_[0, np.cumsum(np.abs((np.diff(a)+np.pi) % (2*np.pi)-np.pi))]; d = np.cumsum(l)-l      # turned so far; where each piece starts
        j = np.searchsorted(d, d+within, 'right')-1; out[k] |= (t[j]-t).max() > np.radians(turn)
    return out
def uncurl(g):
    """The line without its loops: where it comes back to itself or doubles back, straight on."""
    if g.is_simple: return shapely.simplify(g, .6)
    c = shapely.get_coordinates(shapely.simplify(g, .3)); k = 0
    while k < len(c)-3:
        a = shapely.LineString(c[k:k+2]); hit = [j for j in range(k+2, len(c)-1) if a.intersects(shapely.LineString(c[j:j+2]))]
        if hit: c = np.vstack([c[:k+1], c[hit[-1]+1:]])
        k += 1
    return shapely.LineString(c)

def tidy(V):
    """Without the small hooks: a point where the way doubles back within half a metre."""
    while len(V) > 2:
        d = np.diff(V[:, :2], axis=0); l = np.hypot(*d.T); u = d/np.maximum(l, 1e-9)[:, None]; dot, m = (u[1:]*u[:-1]).sum(1), np.minimum(l[1:], l[:-1]); k = np.flatnonzero((dot < -.1) & (m < .7) | (dot < .5) & (m < .3))
        if not len(k): break
        V = np.delete(V, k[0]+1, 0)
    return V
hollow = lambda c: len(c) > 2 and np.hypot(*(c[0]-c[-1])) < .05 and abs(shapely.Polygon(c).area) < 1.2*shapely.LineString(c).length          # a ring with nothing in it: out and back

def steps(V):
    """Where a dense line jumps to another level (over .65 m within half a metre) or climbs like a wall (over 2.1 m within two): -> the pieces between, (from, to)"""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(V[:, :2], axis=0).T))]; bad = np.zeros(len(V)+1, int)
    for far, most in ((.52, .65), (2.02, 2.1)):
        j = np.maximum(np.searchsorted(d, d+far, 'right')-1, np.minimum(np.arange(len(d))+1, len(d)-1)); k = np.flatnonzero(np.abs(V[j, 2]-V[:, 2]) > np.maximum(most, (d[j]-d)*1.05)); np.add.at(bad, k, 1); np.add.at(bad, j[k], -1)
    b = np.cumsum(bad[:-1]) > 0; at = np.flatnonzero(b[:-1]); cut = np.unique(np.r_[0, at+1, len(V)])          # a cut after each station from which it jumps
    return [(x, y) for x, y in zip(cut[:-1], cut[1:]) if y-x > 1 and d[y-1]-d[x] > .6] if len(at) else [(0, len(V))]
def thin(V, tol, high=None):
    """Which rows of V (columns x, y, height, left, right) are needed. tol: line, height (or `high`, one for each row), band wider than it is, band narrower than it is."""
    n = len(V); keep = np.zeros(n, bool); keep[[0, -1]] = True; stack = [(0, n-1)]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(V[:, :2], axis=0).T))]; high = np.full(n, tol[1]) if high is None else high
    while stack:
        a, b = stack.pop()
        if b-a < 2: continue
        f = ((d[a:b+1]-d[a])/max(d[b]-d[a], 1e-9))[:, None]; e = V[a:b+1]-(V[a]+(V[b]-V[a])*f); w = np.maximum(np.hypot(e[:, 0], e[:, 1])/tol[0], np.abs(e[:, 2])/high[a:b+1]); w = np.maximum(w, np.maximum(-e[:, 3:], 0).max(1)/tol[2]); w = np.maximum(w, np.maximum(e[:, 3:], 0).max(1)/tol[3]); k = int(w.argmax())
        if w[k] <= 1:
            if d[b]-d[a] <= 25: continue
            k = int(np.searchsorted(d[a:b+1], (d[a]+d[b])/2))
        k = min(max(k, 1), b-a-1); keep[a+k] = True; stack += [(a, a+k), (a+k, b)]
    return np.flatnonzero(keep)
TOL = (.1, .05, .3, 1.5)                                            # and 0.025 in height on stairs and within KERB m of a kerb
KERB = 1.2
opened = lambda v, n: maximum_filter1d(minimum_filter1d(v, n, mode='nearest'), n-2, mode='nearest')
calm = lambda v: np.minimum(np.maximum(opened(v, 49), np.minimum(opened(v, 5), .8)), 2.2)          # a band without its short bays, but a narrow place stays short; nobody needs more than 2.5 m

class Walks:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); s.F = free(src); s.S = s.F.site; s.G = Ground(src); s.lift = Lift(s.S.W.low); s.cast = cast(src)
    def ground(s, xy, deep=.8, up=.4):
        """Height as drawn."""
        xy = np.asarray(xy, float).reshape(-1, 2); on = np.zeros(len(xy), bool); on[s.S.raised_.query(shapely.points(xy), predicate='intersects')[0]] = True; z = s.G(xy); z[on] += s.lift(xy[on]); h = s.cast.at(xy, z, up, deep); s.miss = np.isnan(h); return np.where(s.miss, z, h)
    def net(s):
        """Clip, move the joints to free ground, thread, cut, thin."""
        G, K, C = clip(s.src); F = s.F; s.gate = {}
        for side in range(4): own = side in (1, 3); g = gates(s.src if own else near(s.src, side)) if near(s.src, side) in city() else {}; s.gate[side], s.gate[side+4], s.gate[side+8] = (g.get(side+1-own+q, np.zeros((0, 2)[:2-(q > 0)])) for q in (0, 4, 8))
        e, u, m = ends(G); new = u.copy(); fixed = np.zeros(len(u), bool); s.at_gate = np.full((len(u), 2), -1); used = {k: set() for k in range(4)}; lost = []
        for i, j in np.argwhere(C >= 0):                              # a cut end goes to its gate, if both tiles know it
            v = e[i, j]; side = C[i, j]; g = s.gate[side]; d = np.hypot(*(g-u[v]).T)+9*(np.isfinite(s.gate[side+4]) != (K[i] == BRIDGE)) if len(g) else np.zeros(0)
            if len(d) and d.min() < 2.6 and int(d.argmin()) not in used[side]: k = int(d.argmin()); used[side].add(k); new[v] = g[k]; fixed[v] = True; s.at_gate[v] = side, k
        s.lost = {k: [j for j in range(len(s.gate[k])) if j not in used[k]] for k in range(4)}
        cross = K == CROSSING; at_kerb = np.zeros(len(u), bool); at_kerb[e[cross].ravel()] = True; soft = np.ones(len(u), bool); soft[e[K != EDGE].ravel()] = False
        up = np.zeros(len(u), bool); up[e[K == BRIDGE].ravel()] = True; k = ~at_kerb & ~fixed & ~up; new[k] = F.move(u[k], soft[k])
        # a crossing's end slides along the kerb, away from a pole
        k = at_kerb & ~fixed & ~up
        if k.any():
            v = np.zeros((len(u), 2)); q = shapely.get_coordinates(shapely.get_point(G[cross], [[0], [-1]])).reshape(2, -1, 2); t = unit(q[1]-q[0]); v[e[cross, 0]] = v[e[cross, 1]] = np.c_[-t[:, 1], t[:, 0]]; o = np.arange(-2, 2.01, .2); P = u[k][:, None]+v[k][:, None]*o[None, :, None]; B = np.array([r for p in polygons(s.S.W.closed) for r in (p.exterior, *p.interiors)], object); i, j = shapely.STRtree(B).query_nearest(shapely.points(P.reshape(-1, 2)), all_matches=False); Q = shapely.get_coordinates(shapely.line_interpolate_point(B[j], shapely.line_locate_point(B[j], shapely.points(P.reshape(-1, 2))))).reshape(P.shape)
            c = 30*F.on('thick', Q.reshape(-1, 2)).reshape(P.shape[:2])+2*o**2+(np.hypot(*(Q-P).transpose(2, 0, 1)) > .6)*20
            for a, z in e[~cross]:                                    # and so that the way to the sidewalk behind it is open
                for v0, v1 in ((a, z), (z, a)):
                    if at_kerb[v0] and not at_kerb[v1] and not fixed[v0]: j = np.searchsorted(np.flatnonzero(k), v0); l = shapely.linestrings(np.stack([Q[j], np.broadcast_to(new[v1], Q[j].shape)], 1)); c[j] += 12*np.isin(np.arange(len(l)), F.T['thick'].query(l, predicate='intersects')[0])
            b = c.argmin(1); new[k] = Q[np.arange(len(Q)), b]
        s.u, s.e, s.K, s.C = new, e, K, C
        # lines drawn to where their joints are now
        P, N, first, d, i = stations(G); L = shapely.length(G)[i]; r = np.minimum(L/2, 4); w0, w1 = np.clip(1-d/r, 0, 1), np.clip(1-(L-d)/r, 0, 1); smooth = lambda w: w*w*(3-2*w); mv = new-u; P = P+mv[e[i, 0]]*smooth(w0)[:, None]+mv[e[i, 1]]*smooth(w1)[:, None]
        G = np.array([shapely.LineString(P[a:b]) for a, b in zip(first[:-1], first[1:])], object); x = np.flatnonzero(cross); G[x] = shapely.linestrings(np.stack([new[e[x, 0]], new[e[x, 1]]], 1)); G = np.where(shapely.length(G) < .05, G, G)
        s.at_kerb = at_kerb; still = cross | (K == BRIDGE); raw_ = G.copy(); G = s.lay(G, np.arange(len(G)), 3.)
        for reach in (.8, .3):                                        # where it curls, closer to the raw line
            k = np.flatnonzero(curls(G) & ~still)
            if len(k): G[k] = s.lay(raw_[k], k, reach)
        k = np.flatnonzero(curls(G) & ~still); G[k] = [uncurl(g) for g in G[k]]; now = s.state(G, np.arange(len(G)))
        for _ in range(2):                                            # what is still blocked has another look, from where the line is now
            k = np.setdiff1d(np.unique(now[4][~now[5]]), np.flatnonzero(still))
            if not len(k): break
            H = s.lay(G[k], k, 1.2, False); H = np.where(curls(H), G[k], H); new_ = s.state(H, k); better = np.bincount(new_[4], ~new_[5], len(k)) < np.bincount(now[4], ~now[5], len(G))[k]; k, m = k[better], np.flatnonzero(better); G[k] = H[m]
            if not len(k): break
            cuts_ = lambda v, f: np.split(v, f[1:-1]); old, new_ = [cuts_(v, now[2]) for v in now[:2]+now[3:]], [cuts_(v, new_[2]) for v in new_[:2]+new_[3:]]
            for a, b in zip(old, new_):
                for x, y in zip(k, m): a[x] = b[y]
            n = np.array([len(v) for v in old[0]]); old[3] = [np.full(q, x) for x, q in enumerate(n)]; now = [np.concatenate(v) for v in old]; now.insert(2, np.r_[0, np.cumsum(n)]); now = tuple(now)
        s.now = now; s.mend(G); s.P, s.N, s.first, s.d, s.i, s.free, s.right, s.left = s.now
    def mend(s, G, far=6.):
        """Where a way had to be cut, its end goes across free ground to another way close by, if there is any."""
        P, _, first, d, i, free = s.now[:6]; on = np.flatnonzero(free[1:] != free[:-1]); on = on[i[on] == i[on+1]]; a = np.where(free[on], on, on+1); a = a[(d[a] > .3) & (shapely.length(G)[i[a]]-d[a] > .3)]; one = np.flatnonzero((np.bincount(s.e.ravel(), minlength=len(s.u)) == 1) & (s.at_gate[:, 0] < 0)); lone = np.r_[first[:-1][np.isin(s.e[:, 0], one)], first[1:][np.isin(s.e[:, 1], one)]-1]; lone = lone[free[lone]]; a = np.r_[a, lone]
        if not len(a): return
        ok = free & ~np.isin(s.K[i], (CROSSING, BRIDGE)); q = np.flatnonzero(ok); from scipy.spatial import cKDTree; T = cKDTree(P[q]); cut, new, used, alone = {}, [], set(), set(lone.tolist())
        for x in a:
            c = q[T.query_ball_point(P[x], 2.4 if x in alone else far)]; c = c[(i[c] != i[x])]
            if not len(c) or s.K[i[x]] in (CROSSING, BRIDGE): continue
            c = c[np.argsort(np.hypot(*(P[c]-P[x]).T))][:14]; L = shapely.linestrings(np.stack([np.repeat(P[x][None], len(c), 0), P[c]], 1)); bad = np.isin(np.arange(len(c)), s.F.T['thick'].query(L, predicate='intersects')[0]) | np.isin(np.arange(len(c)), s.S.rail_.query(L, predicate='intersects')[0]) | (s.S.on('road', L) > .3) | (s.S.on('water', L) > .3); c = c[~bad]
            if not len(c) or (int(i[x]), int(i[c[0]])) in used: continue
            c = c[0]; used |= {(int(i[x]), int(i[c])), (int(i[c]), int(i[x]))}; new.append((x, c)); [cut.setdefault(int(i[v]), set()).add(int(v)) for v in (x, c)]
        if not new: return
        node, U_, G_, K_, E_ = {}, list(s.u), [], [], []
        def at(v):                                                    # the joint at a station; a new one unless it is the line's own end
            if v not in node:
                k = i[v]
                if v == first[k]: node[v] = s.e[k, 0]
                elif v == first[k+1]-1: node[v] = s.e[k, 1]
                else: node[v] = len(U_); U_.append(P[v])
            return node[v]
        keep = np.ones(len(G), bool)
        for k, vs in cut.items():
            c = [first[k], *sorted(v for v in vs if first[k] < v < first[k+1]-1), first[k+1]-1]; keep[k] = False
            for x, y in zip(c[:-1], c[1:]): G_.append(shapely.LineString(P[x:y+1])); K_.append(s.K[k]); E_.append((at(x), at(y)))
        for x, y in new: G_.append(shapely.LineString(P[[x, y]])); K_.append(SIDEWALK); E_.append((at(x), at(y)))
        n = len(U_)-len(s.u); s.u = np.array(U_); s.at_gate = np.vstack([s.at_gate, np.full((n, 2), -1)]); s.at_kerb = np.r_[s.at_kerb, np.zeros(n, bool)]; k0 = np.flatnonzero(keep); s.K, s.e = np.r_[s.K[k0], np.array(K_, int)], np.vstack([s.e[k0], np.array(E_, int)]); G = np.concatenate([G[k0], np.array(G_, object)]); k1 = np.arange(len(k0), len(G)); new_ = s.state(G[k1], k1)
        pieces_ = [np.split(v, first[1:-1]) for v in s.now[:2]+s.now[3:]]; more = [np.split(v, new_[2][1:-1]) for v in new_[:2]+new_[3:]]; all_ = [[a[k] for k in k0]+b for a, b in zip(pieces_, more)]; n = np.array([len(v) for v in all_[0]]); all_[3] = [np.full(m, x) for x, m in enumerate(n)]; s.now = [np.concatenate(v) for v in all_]; s.now.insert(2, np.r_[0, np.cumsum(n)]); s.now = tuple(s.now); s.mended = len(new)
    def about(s, G, k):
        """Stations of the lines G (numbers k), and what is free across them. near: at a crossing's end, where the kerb is no limit."""
        P, N, first, d, i = stations(G); L = shapely.length(G)[i]; e, K = s.e[k], s.K[k]; near_ = (s.at_kerb[e[i, 0]] & (d < .7)) | (s.at_kerb[e[i, 1]] & (L-d < .7)); bad, firm = s.F.rows(P, N, K[i] == CROSSING, K[i] == EDGE, near_)
        k = np.flatnonzero(near_ & (K[i] != CROSSING)); t = np.c_[N[k, 1], -N[k, 0]]; Q = P[k]+t*(.15*((d[k] < .15) & (L[k] > .3))-.15*(((L-d)[k] < .15) & (L[k] > .3)))[:, None]; bad[k] |= cover(Q, N[k], s.F.road, s.F.T['road']) & (np.abs(OFF) > .21)          # who waits there waits on the sidewalk, however the kerb bends
        k = np.flatnonzero(near_ & (K[i] != CROSSING) & (d > .5) & (L-d > .5)); bad[k] |= cover(P[k], N[k], s.F.sill, s.F.T['sill']) & (np.abs(OFF) > .11)          # with both feet
        k = np.flatnonzero((K[i] == CROSSING) & ((d < 2.2) & s.at_kerb[e[i, 0]] | (L-d < 2.2) & s.at_kerb[e[i, 1]])); t = np.c_[N[k, 1], -N[k, 0]]; Q = P[k]+t*(.15*(d[k] < .15)-.15*((L-d)[k] < .15))[:, None]; bad[k] |= cover(Q, N[k], s.F.hard, s.F.T['hard']) & (np.abs(OFF) > .21)          # and the crossing's own area is all on the road
        k = np.flatnonzero(~np.isin(K[i], (CROSSING, BRIDGE))); k = k[s.tracks(G, P[k], np.c_[N[k, 1], -N[k, 0]], d[k], i[k])]; bad[k] |= cover(P[k], N[k], s.F.rail, s.F.T['rail'])
        return P, N, first, d, i, bad, firm, near_
    def tracks(s, G, p, t, d, i):
        """Which stations of the lines G belong to a way along a railway close by. A level crossing does not, however slanting (from 12 degrees)."""
        S = s.S; k = np.flatnonzero(along(S.rail, S.rail_, p, t, REACH+RAIL)) if len(S.rail) else np.zeros(0, int); out = np.zeros(len(p), bool); out[k] = True
        for l in np.unique(i[k]):
            for r in S.rail[S.rail_.query(G[l], predicate='crosses')]:
                for x in shapely.get_coordinates(shapely.intersection(G[l], r)):
                    x = shapely.Point(x); u = [unit(np.subtract(*shapely.get_coordinates(shapely.line_interpolate_point(q, np.clip([v+1, v-1], 0, q.length))))) for q in (G[l], r) for v in [q.project(x)]]; sin = abs(u[0][0]*u[1][1]-u[0][1]*u[1][0])
                    if sin > .2: out[(i == l) & (np.abs(d-G[l].project(x)) < min(RAIL/sin+1, 12))] = False
        return out
    def lay(s, G, k, reach, pull=True):
        """The lines G (numbers k) led past what stands about."""
        P, N, first, d, i, bad, firm, near_ = s.about(G, k); K = s.K[k]; o = thread(bad, firm, first, reach); o[np.isin(K[i], (CROSSING, BRIDGE))] = 0
        if not pull: return np.array([shapely.LineString((P+N*o[:, None])[x:y]) for x, y in zip(first[:-1], first[1:])], object)
        # as straight as the free strip allows: a string pulled tight through it, half a metre from its sides where there is room
        c = np.round((o+REACH)/FINE).astype(int); right, left = gaps(bad, c); r2, l2 = gaps(bad | ~firm, c); f = r2 >= 0; right, left = np.where(f, r2-.1, np.minimum(right, .3)), np.where(f, l2-.1, np.minimum(left, .3)); m = np.minimum(np.where(np.isin(K[i], (EDGE, TRAIL)), .7, 1.8), reach); right, left = (np.clip(v, 0, m) for v in (right, left)); c = np.minimum(.5, .35*(right+left)); a, b = P+N*(o-np.maximum(right-c, 0))[:, None], P+N*(o+np.maximum(left-c, 0))[:, None]
        return np.array([shapely.LineString(taut(P[x:y], a[x:y], b[x:y]) if y-x > 2 and q not in (CROSSING, BRIDGE) else P[x:y] if q == BRIDGE else P[[x, y-1]]) for x, y, q in zip(first[:-1], first[1:], K)], object)
    def state(s, G, k):
        """-> stations of the lines G (numbers k), whether one can stand there, and the room to the right and left"""
        P, N, first, d, i, bad, firm, near_ = s.about(G, k); K = s.K[k][i]; cross = K == CROSSING; mid = np.full(len(P), len(OFF)//2); right, left = gaps(bad, mid); firm[cross] = True; on = firm[np.arange(len(P)), mid]; R, Lf = gaps(bad | ~firm, mid); free = right >= 0
        off = np.where(near_, np.where(cross, 1.9, 1.2), .8); right, left = (np.where(on & ~near_, v-.1, np.minimum(w, off)) for v, w in ((R, right), (Lf, left))); wide = np.where(cross, 1.9, np.where(K == EDGE, .8, 4.)); right, left = (np.where(free, np.clip(np.minimum(v, wide), 0, 12), 0) for v in (right, left)); up = np.flatnonzero(K == BRIDGE)
        if len(up): j, _ = s.deck(P[up], i[up]); free[up] = True; right[up], left[up] = s.D['right'][j], s.D['left'][j]
        return P, N, first, d, i, free, right, left
    def deck(s, p, line):
        """The station of the decks that each point of deck way `line` lies at -> number, height as drawn. Of several decks over each other the one that the whole line follows."""
        from scipy.spatial import cKDTree
        if not hasattr(s, 'D'): s.D = raw(s.src).deck; s.DT = {q: (np.flatnonzero(s.D['id'] == q)) for q in np.unique(s.D['id'])}; s.DT = {q: (k, cKDTree(s.D['xy'][k])) for q, k in s.DT.items()}; s.DA = cKDTree(s.D['xy'])
        out = np.zeros(len(p), int); near_ = s.D['id'][s.DA.query(p, k=min(3, len(s.D['id'])))[1]].reshape(len(p), -1)
        for q in np.unique(line): m = line == q; own = min(np.unique(near_[m]), key=lambda t: s.DT[t][1].query(p[m])[0].mean()); k, t = s.DT[own]; out[m] = k[t.query(p[m])[1]]
        z = s.D['z'][out].astype(float); h = s.cast.at(p, z, .3, .4); return out, np.where(np.isnan(h), z, h)

    # ---- rows
    def rows(s):
        """The threaded lines cut where nothing is free, with heights, thinned and in their final order."""
        s.named(); first, nodes, part = s.first, len(s.u), []; kerb = np.zeros(nodes, bool); kerb[s.e[s.K == CROSSING].ravel()] = True
        for i in range(len(first)-1):
            a, b = first[i], first[i+1]; f = s.free[a:b].copy(); f[[0, -1]] |= b-a > 3; whole = f.all(); runs = [(0, b-a)] if whole else [(r[0], r[-1]+1) for r in np.split(np.arange(b-a), np.flatnonzero(np.diff(f.astype(int)))+1) if f[r[0]]]
            for p, q in runs:
                e = [s.e[i, 0] if p == 0 else -1, s.e[i, 1] if q == b-a else -1]
                if q-p < (2 if whole else 11 if min(e) < 0 else 3) or s.K[i] == CROSSING and np.hypot(*(s.P[a]-s.P[b-1])) < 2.5: continue
                for j in (0, 1):
                    if e[j] < 0: e[j] = nodes; nodes += 1
                k = np.s_[a+p:a+q]; P = s.P[k]; stair = s.K[i] == STAIRS or s.K[i] == BRIDGE and s.D['stairs'][s.deck(P, np.zeros(len(P), int))[0]].mean() > .5; ramp = s.K[i] == BRIDGE and s.D['cross'][s.deck(P, np.zeros(len(P), int))[0]].mean() > .5; d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; L = d[-1]; at = [e[j] < len(kerb) and kerb[e[j]] for j in (0, 1)]; c = np.arange(.05, min(1., L), .1)
                # a look every half metre, closer on stairs and at kerbs
                x = np.unique(np.round(np.r_[d, np.arange(0, L, .05) if stair else d[:0], c if at[0] else d[:0], L-c if at[1] else d[:0]], 3)); x = x if len(x) > 1 else d[[0, -1]]; f = lambda v: np.interp(x, d, v); part.append((i, e, np.c_[f(P[:, 0]), f(P[:, 1]), np.zeros(len(x)), f(calm(s.left[k])), f(calm(s.right[k]))], np.where(stair | (x < KERB*at[0]) | (x > L-KERB*at[1]), .025, TOL[1]), stair, ramp))
        V = np.concatenate([v[2] for v in part]); V[:, 2] = s.ground(V[:, :2]); s.off = s.miss; at = 0; ways = []; up = np.repeat([v[0] if s.K[v[0]] == BRIDGE else -1 for v in part], [len(v[2]) for v in part]); k = up >= 0
        if k.any(): V[k, 2] = s.deck(V[k, :2], up[k])[1]; s.off[k] = False
        base = s.G(V[:, :2]); s.jumps = 0
        for i, e, v, high, stair, ramp in part:
            v = V[at:at+len(v)]; gone = s.off[at:at+len(v)]; at += len(v)
            if gone.sum() > 2:                                       # not near the ground: a landmark's deck, perhaps
                z = climb(s.cast, v[:, :2], [0, len(v)], s.G(v[:, :2]), [False]); k = np.isfinite(z)
                if k.mean() < .6: continue
                v[:, 2] = np.interp(np.arange(len(v)), np.flatnonzero(k), z[k])
            if s.K[i] == CROSSING and np.abs(np.diff(v[:, 2])).max(initial=0) > .5: s.jumps += 1; continue          # up a wall at the kerb
            for x, y in [(0, len(v))] if s.K[i] == CROSSING else steps(v):
                q, off = v[x:y], base[at-len(v)+x:at-len(v)+y]; s.jumps += x > 0
                if s.K[i] != BRIDGE and np.abs(q[:, 2]-off).min() > 1.5: continue          # up on a roof
                t = thin(q, TOL, high[x:y] if np.ndim(high) else high); W = q[t]; W[:, 3:] = np.floor(W[:, 3:]*10+1e-6)/10; d = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
                for _ in range(3):                                    # nowhere wider than it is
                    over = np.stack([np.interp(d, d[t], W[:, c]) for c in (3, 4)], 1)-q[:, 3:]; seg = np.clip(np.searchsorted(t, np.arange(len(q)), 'right')-1, 0, len(t)-2); w = np.zeros((len(t)-1, 2)); np.maximum.at(w, seg, over)
                    if w.max() <= .11: break
                    drop = np.ceil(np.where(w > .11, w, 0)*10)/10; W[:-1, 3:] -= drop; W[1:, 3:] -= drop; W[:, 3:] = W[:, 3:].clip(0)
                W = tidy(W)
                if hollow(W[:, :2]): continue
                two = [e[0] if x == 0 else nodes, e[1] if y == len(v) else nodes+1]; nodes += 2; ways.append(SimpleNamespace(V=W, kind=STAIRS if stair else CROSSING if ramp else int(s.K[i]), ends=two, verge=s.K[i] == EDGE, up=s.K[i] == BRIDGE))
        ways = [w for w in ways if w.kind in (CROSSING, BRIDGE, STAIRS, EDGE) or w.V[:, 3:].sum(1).max() > .9 or np.median(w.V[:, 3:].sum(1)) >= .25 or np.hypot(*np.diff(w.V[:, :2], axis=0).T).sum() < 15]          # nobody walks along a strip as wide as a foot
        # one height a joint; what ends there on another level does not meet the rest
        high = {v: [(s.gate[a+8][k], v)] for v, (a, k) in enumerate(s.at_gate) if a >= 0}
        for w in sorted(ways, key=lambda w: w.kind != CROSSING):
            for j, v in enumerate(w.ends):
                z = w.V[-j, 2]; same = next((q for q in high.setdefault(v, [(z, v)]) if abs(q[0]-z) < .5), None)
                if same is None: same = z, nodes; nodes += 1; high[v].append(same); s.jumps += 1
                w.V[-j, 2], w.ends[j] = same
        s.nodes = nodes; s.ways = ways; s.joins(); s.lonely(); s.scraps(); s.merge(); s.mouths(); s.stubs(); s.order()
    def joins(s, far=2.):
        """Ends that hang loose beside another way, with nothing in between, are led on to it."""
        n = np.bincount(np.ravel([w.ends for w in s.ways]), minlength=s.nodes) if s.ways else []; line = lambda w: shapely.LineString(w.V[:, :2]); L = [line(w) for w in s.ways]; T = shapely.STRtree(L); part = {}; s.led = 0
        for w in list(s.ways):
            for j, v in enumerate(w.ends):
                if v >= len(n) or n[v] != 1 or s.at_gate_of(v) or w.kind in (CROSSING, STAIRS): continue
                p = shapely.Point(w.V[-j, :2]); best = None
                for i in T.query(p, predicate='dwithin', distance=far):
                    for o in part.get(int(i), [s.ways[i]]):
                        if o is w or o.kind in (CROSSING, STAIRS) or set(o.ends) & set(w.ends) or len(o.V) < 2: continue
                        g = line(o); x = g.project(p); d = np.r_[0, np.cumsum(np.hypot(*np.diff(o.V[:, :2], axis=0).T))]; at = np.array([np.interp(x, d, o.V[:, c]) for c in range(5)]); q = np.hypot(*(at[:2]-w.V[-j, :2]))
                        if q < (best[0] if best else far) and abs(at[2]-w.V[-j, 2]) < .5: best = q, int(i), o, x, d, at
                if best is None: continue
                q, i, o, x, d, at = best; l = shapely.LineString([p, at[:2]]) if q > .02 else None
                if l is not None and (len(s.F.T['thick'].query(l, predicate='intersects')) or len(s.S.rail_.query(l, predicate='intersects')) or s.S.on('road', np.array([l], object))[0] > .1): continue
                to, at = s.joint(o, x, d, at, part.setdefault(i, [o]))
                if to in w.ends: continue
                at[3:] = np.minimum(at[3:], .4); w.V = np.vstack([at, w.V]) if j == 0 else np.vstack([w.V, at]); w.ends[j] = to; s.led += 1
    def joint(s, o, x, d, at, part):
        """The joint of way o at x metres (d: of its points): a new one unless one of its ends is there. -> its number, the point; the other half goes to s.ways and part"""
        if x < .4 or d[-1]-x < .4: k = int(x >= .4); return o.ends[k], o.V[-k].copy()
        k = int(np.searchsorted(d, x)); to = s.nodes; s.nodes += 1; two = SimpleNamespace(**{**vars(o), 'V': np.vstack([at, o.V[k:]]), 'ends': [to, o.ends[1]]}); o.V = np.vstack([o.V[:k], at]); o.ends = [o.ends[0], to]; s.ways.append(two); part.append(two)
        for q in (o, two): q.V = q.V[np.r_[True, np.hypot(*np.diff(q.V[:, :2], axis=0).T) > 1e-6]] if len(q.V) > 2 else q.V
        return to, at
    def land(s, far=9.):
        """A crossing whose way on was cut (a pole at the corner, the bend of the kerb) gets another: straight to the nearest way that can be reached."""
        m = np.bincount(np.ravel([w.ends for w in s.ways if w.kind != CROSSING]).astype(int), minlength=s.nodes); blind_ = [(w, j) for w in s.ways if w.kind == CROSSING for j, v in enumerate(w.ends) if v >= len(m) or m[v] == 0 and not s.at_gate_of(v)]; use = [w for w in s.ways if w.kind not in (CROSSING, STAIRS) and not w.up and len(w.V) > 1]
        if not blind_ or not use: return
        line = lambda w: shapely.LineString(w.V[:, :2]); L = np.array([line(w) for w in use], object); T = shapely.STRtree(L); part, done = {}, {}
        for w, j in blind_:
            v = w.ends[j]; p = w.V[-j]
            if v in done: continue
            c = np.concatenate([np.zeros((0, 2)), *[shapely.get_coordinates(shapely.line_interpolate_point(L[i], np.arange(0, L[i].length+.5, .5))) for i in T.query(shapely.Point(p[:2]), predicate='dwithin', distance=far)]]); l = np.hypot(*(c-p[:2]).T); c = c[(l > .3) & (l < far)]; c = c[np.argsort(np.hypot(*(c-p[:2]).T))]
            if not len(c): continue
            q = shapely.linestrings(np.stack([np.broadcast_to(p[:2], c.shape), c], 1)); bad = np.isin(np.arange(len(c)), s.F.T['thick'].query(q, predicate='intersects')[0]) | np.isin(np.arange(len(c)), s.S.rail_.query(q, predicate='intersects')[0]) | (s.S.on('road', q) > .12) | (s.S.on('water', q) > .1)
            if bad.all(): continue
            c = shapely.Point(c[~bad][0]); i = int(T.query_nearest(c, all_matches=False)[0]); o = min(part.setdefault(i, [use[i]]), key=lambda o: line(o).distance(c)); x = line(o).project(c); d = np.r_[0, np.cumsum(np.hypot(*np.diff(o.V[:, :2], axis=0).T))]; at = np.array([np.interp(x, d, o.V[:, k]) for k in range(5)])
            n = int(np.ceil(np.hypot(*(at[:2]-p[:2]))))+1; t = np.linspace(0, 1, n)[:, None]; V = p*(1-t)+at*t; z = s.ground(V[:, :2]); V[1:-1, 2] = z[1:-1]; V[:, 3:] = .3
            if np.abs(np.diff(V[:, 2])).max() > .4: continue
            to, at = s.joint(o, x, d, at, part[i]); V[-1, :3] = at[:3]
            if to == v: continue
            s.ways.append(SimpleNamespace(V=V, kind=SIDEWALK, ends=[v, to], verge=False, up=False)); done[v] = True; s.landed = getattr(s, 'landed', 0)+1
    def scraps(s, least=80.):
        """Without what hangs on nothing and is shorter than `least` in all."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        if not s.ways: return
        E = np.array([w.ends for w in s.ways]); c = connected_components(coo_matrix((np.ones(len(E)), E.T), (s.nodes,)*2), False)[1]; L = np.bincount(c[E[:, 0]], [np.hypot(*np.diff(w.V[:, :2], axis=0).T).sum() for w in s.ways], c.max()+1); keep = L >= least; keep[c[np.flatnonzero(s.at_gate[:, 0] >= 0)]] = True; s.ways = [w for w, k in zip(s.ways, keep[c[E[:, 0]]]) if k]
    def named(s):
        """Which paths are seawall, and which of the map's squares are only broad paths."""
        import geopandas as gpd
        f = WORK/'ways'/f'{s.src}_levels.parquet'; G = np.array([shapely.LineString(s.P[a:b]) for a, b in zip(s.first[:-1], s.first[1:])], object); mid = shapely.line_interpolate_point(G, .5, normalized=True); W = np.add.reduceat(s.left+s.right, s.first[:-1])/np.diff(s.first); s.K[(s.K == SQUARE) & (W < 5.5)] = PATH; line = list(gpd.read_parquet(f).query("kind == 'seawall'").geometry.values) if f.exists() else []
        r = s.S.load('osm_roads'); line += list(r.geometry[r.name.astype(str).str.contains('eawall|eawalk|^Seaside', regex=True) & r['class'].isin(['footway', 'path', 'cycleway', 'pedestrian'])].values); path = np.isin(s.K, (PATH, SQUARE, TRAIL, SIDEWALK)); water = sea(s.src)
        if line and len(water): a, b = np.zeros(len(G), bool), np.zeros(len(G), bool); a[shapely.STRtree(line).query(mid, predicate='dwithin', distance=7)[0]] = True; b[shapely.STRtree(water).query(mid, predicate='dwithin', distance=45)[0]] = True; t = np.zeros(len(G), bool); t[s.S.road_.query(mid, predicate='dwithin', distance=9)[0]] = True; s.K[path & a & b & ~t] = SEAWALL
    def merge(s):
        """Two ways of one kind that meet where nothing else does are one."""
        at = {}
        for w in s.ways:
            for v in w.ends: at.setdefault(v, []).append(w)
        gone = set()
        for v, two in at.items():
            if len(two) != 2 or s.at_gate_of(v): continue
            a, b = two
            if a is b or a.kind != b.kind or a.up != b.up or a.verge != b.verge or a.kind == CROSSING: continue
            t = lambda w: unit(np.subtract(*w.V[[1, 0], :2])) if w.ends[0] == v else unit(np.subtract(*w.V[[-2, -1], :2]))
            if t(a)@t(b) > .1 or a.ends[0] == a.ends[1] or b.ends[0] == b.ends[1]: continue      # a hairpin stays two
            if a.ends[1] != v: s.turn(a)
            if b.ends[0] != v: s.turn(b)
            V = np.concatenate([a.V, b.V[1:]]); V[len(a.V)-1, 3:] = np.minimum(a.V[-1, 3:], b.V[0, 3:]); a.V = V; a.ends = [a.ends[0], b.ends[1]]; gone.add(id(b))
            if a.ends[1] in at: at[a.ends[1]] = [a if x is b else x for x in at[a.ends[1]]]
        s.ways = [w for w in s.ways if id(w) not in gone]
    def lonely(s):
        """Drops blind bits and pieces that hang on to nothing."""
        for _ in range(3):
            m = np.bincount(np.ravel([w.ends for w in s.ways]), minlength=s.nodes) if s.ways else []; gate = {v for v, (a, _) in enumerate(s.at_gate) if a >= 0}; L = [np.hypot(*np.diff(w.V[:, :2], axis=0).T).sum() for w in s.ways]
            s.ways = [w for w, l in zip(s.ways, L) if not (l < 7 and any(m[v] == 1 and v not in gate for v in w.ends)) or w.kind == CROSSING]; s.land()
            m = np.bincount(np.ravel([w.ends for w in s.ways if w.kind != CROSSING]).astype(int), minlength=s.nodes); s.ways = [w for w in s.ways if not (w.kind == CROSSING and any(m[v] == 0 and v not in gate for v in w.ends))]
    def mouths(s):
        """Where a way runs over a back lane, a service road, the way into a car park or a bicycle track, that piece is a crossing of its own: who drives gives way there."""
        from pipeline.life.ways import net
        N = net(); k = np.flatnonzero((N['way'].cls == 'service') & ~N['way'].bridge.astype(bool) & ~N['way'].tunnel.astype(bool)); g = N['geo'][k]; h = np.where(N['way'].sub[k] == 'alley', 2.4, 2.9); on = shapely.intersects(g, shapely.box(s.e0-9, s.n0-9, s.e0+SRC+9, s.n0+SRC+9)); g, h = g[on], h[on]; b = s.S.load('osm_roads'); b = b.geometry.values[b['class'].eq('cycleway') & ~flag(b, 'is_bridge') & ~flag(b, 'is_tunnel')]; g, h = np.r_[g, b], np.r_[h, np.full(len(b), 1.3)]          # and where a bicycle track cuts through
        if not len(g) or not s.ways: return
        use = [w for w in s.ways if w.kind not in (CROSSING, STAIRS) and not w.up]; G = np.array([shapely.LineString(w.V[:, :2]) for w in use], object); L = shapely.length(G); i, j = shapely.STRtree(g).query(G, predicate='intersects'); cut = {}; at = {}; full = {v for w in s.ways if w.kind == CROSSING for v in w.ends}
        for n, w in enumerate(use):
            for e, v in enumerate(w.ends): at.setdefault(v, []).append((n, e))
        way = lambda q, d: unit(np.subtract(*[q.interpolate(np.clip(d+x, 0, q.length)).coords[0] for x in (.6, -.6)]))
        for n, m in zip(i, j):
            for x in shapely.get_parts(shapely.intersection(G[n], g[m])):
                if x.geom_type != 'Point': continue
                d = G[n].project(x); a, b = way(G[n], d), way(g[m], g[m].project(x)); sin = abs(a[0]*b[1]-a[1]*b[0])
                if sin < .55: continue
                r = min(h[m]/sin+.4*abs(a@b), 4.5); cut.setdefault(n, []).append((d-r, d+r))
                for e, rest in ((0, r-d), (1, d+r-L[n])):              # the rest of it past a joint
                    if rest < .5: continue
                    for o, f in at[use[n].ends[e]]:
                        if o != n and L[o] > 2 and abs(way(G[o], .5 if not f else L[o]-.5)@a) > .8: cut.setdefault(o, []).append((0, rest) if not f else (L[o]-rest, L[o]))
        for n, list_ in cut.items():
            w = use[n]; keep = [1.2 if s.at_gate_of(v) else .6 if v in full else 0. for v in w.ends]; run = []
            for a, b in sorted(list_):
                a, b = max(a, keep[0]), min(b, L[n]-keep[1]); a = keep[0] if a-keep[0] < .6 and not keep[0] else a; b = L[n] if L[n]-b < .6 and not keep[1] else b
                if b-a < .8: continue
                if run and a < run[-1][1]+.8: run[-1][1] = max(run[-1][1], b)
                else: run.append([a, b])
            if not run: continue
            d = np.r_[0, np.cumsum(np.hypot(*np.diff(w.V[:, :2], axis=0).T))]; c = np.unique(np.round([0, *np.ravel(run), d[-1]], 3)); V, e0 = w.V, w.ends; f = lambda x: np.array([np.interp(x, d, V[:, q]) for q in range(5)]); new = []; v = e0[0]
            for a, b in zip(c[:-1], c[1:]):
                u = e0[1] if b == c[-1] else s.nodes; s.nodes += b != c[-1]; mouth = any(x-.01 <= (a+b)/2 <= y+.01 for x, y in run); new.append(SimpleNamespace(V=np.vstack([f(a), V[(d > a+.02) & (d < b-.02)], f(b)]), kind=CROSSING if mouth else w.kind, was=w.kind, ends=[v, u], verge=w.verge, up=False, mouth=mouth)); v = u
            s.ways[next(q for q, x in enumerate(s.ways) if x is w)] = new[0]; s.ways += new[1:]
    def stubs(s):
        """Every gate gets a way of its own that starts there."""
        by = {}; s.first_of = {}
        for i, w in enumerate(s.ways):
            for v in w.ends: by.setdefault(v, []).append(i)
        spot = {tuple(s.at_gate[v]): v for v in range(len(s.at_gate)) if s.at_gate[v][0] >= 0}; C, Z = np.split(np.concatenate([w.V[[0, -1], :3] for w in s.ways]), [2], 1) if s.ways else (np.zeros((0, 2)), np.zeros((0, 1))); Z = Z[:, 0]; E = np.ravel([w.ends for w in s.ways]) if s.ways else np.zeros(0, int)
        for side in range(4):
            for k, g in enumerate(s.gate[side]):
                v = spot.get((side, k)); w = [s.ways[i] for i in by.get(v, [])] if v is not None else []
                if w:
                    w = w[0]
                    if s.at_gate_of(w.ends[0]) and s.at_gate_of(w.ends[1]) and w.ends[0] != w.ends[1] or w.ends[0] == w.ends[1]:      # from gate to gate: two halves
                        i = next(i for i, x in enumerate(s.ways) if x is w); w2 = s.halve(w); e = w2.ends[0]; by[e] = [len(s.ways)-1 if x == i else x for x in by[e]] if e != w.ends[0] else by[e]; w = w if v == w.ends[0] else w2
                    if w.ends[0] != v: s.turn(w)
                else:                                                  # the neighbour has a way here that this tile lacks
                    if v is None: v = s.nodes; s.nodes += 1
                    h = s.gate[side+4][k]; deck = np.isfinite(h); h = s.gate[side+8][k]; d = np.hypot(*(C-g).T)+99*(np.abs(Z-h) > .7) if len(C) else np.zeros(0); j = int(d.argmin()) if len(d) and d.min() < 14 else -1; near_ = j >= 0 and d[j] > .3 and not len(s.F.T['thick'].query(shapely.LineString([g, C[j]]), predicate='intersects')) and s.S.on('road', np.array([shapely.LineString([g, C[j]])], object))[0] < .1; q = C[j] if near_ else g+np.array(SIDES[side])*-.2; z = [h, Z[j] if near_ else h]; w = SimpleNamespace(V=np.c_[[g, q], z, np.zeros((2, 2))], kind=SIDEWALK, up=deck, ends=[v, E[j] if near_ else s.nodes], verge=False); s.nodes += 1; s.ways.append(w)
                s.first_of[4*k+side] = w
    def at_gate_of(s, v): return v < len(s.at_gate) and s.at_gate[v][0] >= 0
    def turn(s, w): w.V = w.V[::-1, [0, 1, 2, 4, 3]]; w.ends = w.ends[::-1]
    def halve(s, w):
        """Splits a way in the middle; the second half, turned round so that it starts at the old end, is returned."""
        if len(w.V) == 2: w.V = np.insert(w.V, 1, w.V.mean(0), 0)
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(w.V[:, :2], axis=0).T))]; k = int(np.clip(np.abs(d-d[-1]/2).argmin(), 1, len(d)-2)); v = s.nodes; s.nodes += 1
        b = SimpleNamespace(V=w.V[k:].copy(), kind=w.kind, was=getattr(w, 'was', w.kind), mouth=getattr(w, 'mouth', False), up=w.up, ends=[v, w.ends[1]], verge=w.verge); w.V = w.V[:k+1].copy(); w.ends = [w.ends[0], v]; s.turn(b); s.ways.append(b); return b
    def order(s):
        n = max(s.first_of, default=-1)+1; mine = {id(w) for w in s.first_of.values()}; rest = [w for w in s.ways if id(w) not in mine]
        while n > len(s.first_of)+len(rest):                          # rows in between are needed
            long = max((w for w in s.ways if w.kind != CROSSING), key=lambda w: np.hypot(*np.diff(w.V[:, :2], axis=0).T).sum()); rest.append(s.halve(long))
        out = [s.first_of.get(i) for i in range(n)]; it = iter(s.along(rest)); s.ways = [w if w is not None else next(it) for w in out]+list(it)
        for i, w in enumerate(s.ways): w.row = i; w.g = shapely.LineString(w.V[:, :2]); w.L = w.g.length
    def along(s, rest):
        """One after the other as one would walk them, so that neighbours in the file are neighbours on the ground: differences are small there."""
        at = {}; left = {id(w): w for w in sorted(rest, key=lambda w: (w.V[0, 0]//150, w.V[0, 1]))}
        for w in left.values():
            for v in w.ends: at.setdefault(v, []).append(w)
        out, stack = [], []
        while left:
            go = None
            while stack and go is None: go = next((w for w in at[stack[-1]] if id(w) in left), None); v = stack[-1] if go is not None else stack.pop()
            if go is None: go = next(iter(left.values())); v = go.ends[0]
            if go.ends[0] != v: s.turn(go)
            del left[id(go)]; out.append(go); stack.append(go.ends[1])
        return out
    def links(s):
        at = {}
        for w in s.ways:
            for j, v in enumerate(w.ends): at.setdefault(v, []).append(w.row*2+j)
        out = []
        for w in s.ways:
            for j, v in enumerate(w.ends):
                r = [x for x in at[v] if x != w.row*2+j]
                if j == 0 and s.at_gate_of(v) or j == 0 and w.row in s.first_of:
                    side = w.row % 4; k = w.row//4
                    if s.first_of.get(w.row) is w and near(s.src, side) in s.slot: r.append(s.slot[near(s.src, side)] << 24 | (4*k+(side ^ 1))*2)
                out.append(r)
        return out

    # ---- what kind of crossing, how busy
    def signs(s):
        """guard and sig of every way."""
        from pipeline.furniture.read import records
        guard = np.zeros(len(s.ways), 'u1'); sig = np.zeros((len(s.ways), 3), 'u1'); c = [w for w in s.ways if w.kind == CROSSING and not getattr(w, 'mouth', False) and not w.up]; guard[[w.row for w in s.ways if getattr(w, 'mouth', False)]] = 2
        if not c: return guard, sig
        R = [records(q) for q in around_(s.src)]; kind, x, y, z, head, high, seed = (np.concatenate([r[i] for r in R]) for i in range(7)); ph = kind == 'phase'; Q = np.c_[x, y]; inf = s.S.load('osm_infrastructure'); tag = inf.source_tags.fillna('').astype(str)
        marked = inf['class'].eq('crossing') & (tag.str.contains('"crossing:markings": "(?:yes|zebra|lines|ladder)') | tag.str.contains('"crossing": "(?:marked|zebra|traffic_signals|uncontrolled)"') & ~tag.str.contains('"crossing:markings": "no"')); M = shapely.STRtree(inf.geometry[marked].values); stop = np.r_[Q[kind == 'stop_sign'], shapely.get_coordinates(shapely.centroid(inf.geometry[inf['class'].eq('stop')].values))]; P, a, code, off = Q[ph], (head[ph]+90) % 180, np.round(high[ph]*10).astype(int), seed[ph]
        for w in c:
            p = w.V[[0, -1], :2]; m = p.mean(0); v = p[1]-p[0]; b = np.degrees(np.arctan2(v[0], v[1])) % 180; d = np.minimum(np.hypot(*(P-p[0]).T), np.hypot(*(P-p[1]).T)) if len(P) else np.zeros(0)
            if len(d) and d.min() < 9 and w.L >= 2.5:
                k = d.argmin(); own = (off == off[k]) & (np.hypot(*(P-P[k]).T) < 70); axes = int(code[k] % 16); turn = np.abs((a[own]-b+90) % 180-90); j = turn.argmin(); axis = int(code[own][j]//16)
                if turn[j] > 45: axis = (int(code[own][turn.argmax()]//16)+1) % axes
                guard[w.row] = 1; sig[w.row] = off[k], axis, axes
            elif len(stop) and np.hypot(*(stop-m).T).min() < 9: guard[w.row] = 3
            elif len(M.query(w.g, predicate='dwithin', distance=2)): guard[w.row] = 2
        return guard, sig
    def crowd(s):
        """People per 100 m in the busiest hour, and when that is. INVENTED from what is known: shops and offices along the way, how many there are within 400 m, stations, the kind of street, parks and the shore."""
        from scipy.spatial import cKDTree
        out, rhythm = np.zeros(len(s.ways)), np.zeros(len(s.ways), 'u1'); f = [WORK/'names'/f'{q}_names.parquet' for q in around_(s.src)]; D = pd.concat([pd.read_parquet(x, columns=['x', 'y', 'kind', 'role']) for x in f if x.exists()]); shop = D[(D.role == 'shop') & ~D.kind.isin(['vacant', 'industry', 'apartment', 'auto'])]; food = shop[shop.kind.isin(['restaurant', 'bar', 'cafe'])]; work = D[D.kind.isin(['office', 'health', 'school', 'public', 'hotel', 'services', 'bank'])]
        T = {k: cKDTree(v[['x', 'y']].to_numpy(float)) if len(v) else None for k, v in (('shop', shop), ('food', food), ('work', work))}; count = lambda k, p, r: T[k].query_ball_point(p, r, return_length=True) if T[k] is not None else np.zeros(len(p))
        m = np.array([int(np.ceil(w.L/25)) or 1 for w in s.ways]); of_ = np.repeat(np.arange(len(m)), m); mid = shapely.get_coordinates(shapely.line_interpolate_point(np.array([w.g for w in s.ways], object)[of_], (np.arange(len(of_))-np.repeat(np.cumsum(m)-m, m)+.5)/m[of_], normalized=True))          # a way round a whole block passes the shops on one side of it only
        mean = lambda v: np.bincount(of_, v[:len(of_)], len(m))/m; back = np.array([q for g in s.S.r.geometry.values[s.S.r.kind.eq('lane').to_numpy()] for q in shapely.get_coordinates(shapely.line_interpolate_point(g, np.arange(10, g.length, 20)))]).reshape(-1, 2); back = back[((back >= [s.e0, s.n0]) & (back < [s.e0+SRC, s.n0+SRC])).all(1)]; mid = np.r_[mid, back]; many = count('shop', mid, 400); here = count('shop', mid, 32); eat = count('food', mid, 60); all_ = count('shop', mid, 60); office = count('work', mid, 150)
        st = s.S.load('osm_names'); st = st[st.kind.isin(['railway=station', 'public_transport=station', 'station=subway'])].geometry.centroid if len(st) else []; Q = np.r_[[(q.x, q.y) for q in stations_()]].reshape(-1, 2); near_station = np.min(np.hypot(*(mid[:, None]-Q[None]).transpose(2, 0, 1)), 1) if len(Q) else np.full(len(mid), 1e4)
        r = s.S.r; street = r[r.kind.eq('street')]; T2 = shapely.STRtree(street.geometry.values); cls = np.full(len(mid), 'none', object)
        i, j = T2.query_nearest(shapely.points(mid), max_distance=22, all_matches=False); cls[i] = street['class'].to_numpy()[j]; base = pd.Series(cls).map(dict(trunk=1.4, primary=1.6, secondary=1.4, tertiary=.8, residential=.25, unclassified=.4, living_street=.8)).fillna(.5).to_numpy()
        park = area(s.S.load('osm_land_use').query("`class` in ('park', 'recreation_ground', 'dog_park')").geometry.values); shapely.prepare(park); green = shapely.contains_xy(park, *mid.T); city_ = np.clip(many/220, .15, 2.6)
        more = .55*here*(.45+city_) + np.minimum(office, 90)*.03*city_ + np.where(many > 250, 14, 6)*np.exp(-near_station/110); own = len(of_); base, extra, green, city_, eat, all_ = (mean(np.asarray(v, float)) for v in (base, np.minimum(more, 50), green, city_, eat, all_)); green = green > .5
        for w in s.ways:
            k = w.row; b = {TRAIL: .25, SEAWALL: 7., SQUARE: 2., STAIRS: .6, PATH: .9 if green[k] else .4}.get(getattr(w, 'was', w.kind), base[k])
            if w.verge: b = min(b, .3)
            if w.up: b = 1.5 if city_[k] > .4 else .6
            out[k] = min(1.25*b+extra[k], 50); kind = getattr(w, 'was', w.kind); rhythm[k] = 1 if kind in (TRAIL, SEAWALL, LAWN) or kind == PATH and green[k] else 2 if eat[k] >= 4 and eat[k] > .5*all_[k] else 0
        # nobody walks in the back lanes; those whom shops, offices and stations would bring there are on the sidewalks round the block
        use = [w for w in s.ways if w.kind == SIDEWALK and not w.up]; T3 = shapely.STRtree([w.g for w in use]); i, j = T3.query(shapely.points(back), predicate='dwithin', distance=75) if len(use) else np.zeros((2, 0), int); L = np.array([w.L for w in use]); row = np.array([w.row for w in use], int); p = (out[row]*np.minimum(L, 60))[j]; np.add.at(out, row[j], 20*more[own:][i]*p/np.maximum(np.bincount(i, p, len(back))[i], 1e-9)/L[j]); out = np.minimum(out, 50)
        s.busy, s.shopT = out, T['shop']; return np.clip(np.round(out*5), 1, 255).astype('u1'), rhythm

    # ---- doors and places
    def reach(s, p, far, walls=('house', 'fence', 'hedge', 'wall', 'landmark')):
        """For each point the way it is reached from: the nearest with nothing built in between. -> row (-1: none), metres along it"""
        row, at = np.full(len(p), -1), np.zeros(len(p)); use = [w for w in s.ways if w.kind != CROSSING and not w.up]
        if not use or not len(p): return row, at
        if not hasattr(s, 'wall'): s.wall = pieces(s.F.thing[np.isin(s.F.kind, walls)]); s.wallT = shapely.STRtree(s.wall)
        G = np.array([w.g for w in use], object); T = shapely.STRtree(G); P = shapely.points(p); todo = np.arange(len(p)); i, j = T.query(P, predicate='dwithin', distance=far); q = shapely.shortest_line(P[i], G[j]); L = shapely.length(q); cost = L+6*s.S.on('road', q); o = np.lexsort([cost, i]); i, j, q, L = i[o], j[o], q[o], L[o]; rank = np.arange(len(i))-np.searchsorted(i, i); k = rank < 5; i, j, q = i[k], j[k], q[k]
        c = shapely.get_coordinates(q).reshape(-1, 2, 2); v = c[:, 1]-c[:, 0]; l = np.maximum(np.hypot(*v.T), 1e-6); a = c[:, 0]+v*np.minimum(.35/l, .5)[:, None]; hit = np.zeros(len(q), bool); hit[s.wallT.query(shapely.linestrings(np.stack([a, c[:, 1]], 1)), predicate='intersects')[0]] = True
        for a, b, x in zip(i[~hit], j[~hit], q[~hit]):
            if row[a] < 0: row[a] = use[b].row; at[a] = use[b].g.project(shapely.Point(x.coords[-1]))
        return row, at
    def doors(s):
        """Doors as drawn that people come out of: shops, offices, blocks of flats, schools, public buildings. Homes only where the way to the sidewalk is open."""
        from pipeline.yards.pack import doors
        d = doors(s.src); d = d[d.kind.isin(['shop', 'main', 'home']) & (d.x >= s.e0) & (d.x < s.e0+SRC) & (d.y >= s.n0) & (d.y < s.n0+SRC)].reset_index(drop=True); n = d[['nx', 'ny']].to_numpy(float); p = d[['x', 'y']].to_numpy(float); foot = p+n*(d.depth.to_numpy(float)+.45)[:, None]; row, at = s.reach(foot, 26.); k = (row >= 0) & (~d.kind.eq('home').to_numpy() | (np.arange(len(d)) % 3 == 0)); s.door = SimpleNamespace(face=np.degrees(np.arctan2(*n[k].T)) % 360, xy=foot[k], row=row[k], at=at[k], kind=np.where(d.kind[k] == 'shop', 0, np.where(d.kind[k] == 'main', 1, 2)).astype('u1')); s.door.z = s.ground(s.door.xy)
    def spots(s):
        from pipeline.life.walks_spots import Places
        P = Places(s).rows; xy = np.array([p[0] for p in P]).reshape(-1, 2); on = (xy[:, 0] >= s.e0) & (xy[:, 0] < s.e0+SRC) & (xy[:, 1] >= s.n0) & (xy[:, 1] < s.n0+SRC); f = {n: np.array([p[i] for p in P]) if len(P) else np.zeros(0) for i, n in enumerate(('face', 'act', 'seat', 'rhythm', 'group', 'use', 'want', 'rank'), 1)}
        row, at = s.reach(xy, 30.); far = row < 0; row[far], at[far] = s.reach(xy[far], 90., ('house', 'fence', 'landmark')); z = s.ground(xy) if len(xy) else np.zeros(0); k = on & (row >= 0) & ~(s.miss if len(xy) else False); s.spot = SimpleNamespace(xy=xy[k], row=row[k], at=at[k], z=z[k], **{n: v[k] for n, v in f.items()})
    def room(s, p, clear=.4):
        """True where a person fits: `clear` from everything, off the road and the railway."""
        if not hasattr(s, 'thingT'): s.thingT = shapely.STRtree(s.F.thing)
        q = shapely.points(np.asarray(p, float).reshape(-1, 2)); bad = np.zeros(len(q), bool); bad[s.thingT.query(q, predicate='dwithin', distance=clear)[0]] = True; bad[s.S.road_.query(q, predicate='dwithin', distance=clear)[0]] = True; bad[s.S.rail_.query(q, predicate='dwithin', distance=RAIL)[0]] = True; return ~bad
    def own(s, kinds):
        from pipeline.furniture.read import records
        kind, x, y, z, head, high, seed = records(s.src); k = np.isin(kind, kinds) & (x >= s.e0) & (x < s.e0+SRC) & (y >= s.n0) & (y < s.n0+SRC); return kind[k], np.c_[x, y][k], z[k], head[k], seed[k]
    def write(s):
        c = np.array([s.e0+SRC/2, s.n0+SRC/2]); xz = lambda p: np.round(np.c_[p[:, 0]-c[0], c[1]-p[:, 1]]/XZ).clip(-32768, 32767).astype('i2'); up = lambda z: np.round((np.asarray(z)-LOW)/Y).clip(0, 65535).astype('u2'); W = s.ways; V = np.concatenate([w.V for w in W]); s.slot = {}
        for side in range(4):
            if near(s.src, side) in city(): s.slot[near(s.src, side)] = len(s.slot)+1
        link = s.links(); guard, sig = s.signs(); crowd, rhythm = s.crowd()
        for w in W:                                                   # as wide as painted (3 m), wider where crowds cross; what is not painted is narrower
            if w.kind == CROSSING and not getattr(w, 'mouth', False): w.V[:, 3:] = np.minimum(w.V[:, 3:], 1.2 if guard[w.row] in (0, 3) else 1.9 if s.busy[w.row] > 14 else 1.4)
        V = np.concatenate([w.V for w in W]); s.doors(); s.spots(); D, P = s.door, s.spot; o = np.lexsort([D.at, D.row]); D = SimpleNamespace(**{k: v[o] for k, v in vars(D).items()})
        A = dict(first=np.r_[0, np.cumsum([len(w.V) for w in W])].astype('u4'), xz=xz(V), y=up(V[:, 2]), band=np.c_[-V[:, 3], V[:, 4]].__mul__(10).round().astype('i1'), kind=np.array([SIDEWALK if w.kind in (EDGE, BRIDGE) else w.kind for w in W], 'u1'), road=np.zeros(len(W), 'u1'), mouth=np.array([getattr(w, 'mouth', False) for w in W], 'u1'),
                 link0=np.r_[0, np.cumsum([len(l) for l in link])].astype('u4'), link=np.array([x for l in link for x in l], 'u4'), crowd=crowd, rhythm=rhythm, guard=guard, sig=sig, over0=np.zeros(len(W)+1, 'u4'), over=np.zeros(0, 'u4'), over_at=np.zeros((0, 2), 'u2'),
                 door=np.c_[D.row, np.round(D.at*10)].astype('u4').reshape(-1, 2), door_xz=xz(D.xy), door_y=up(D.z), door_kind=D.kind,
                 spot=np.c_[P.row, np.round(P.at*10)].astype('u4').reshape(-1, 2), spot_xz=xz(P.xy), spot_y=up(P.z), spot_yaw=np.round(-P.face*256/360).astype(int).astype('u1'), spot_act=P.act.astype('u1'), spot_seat=P.seat.astype('u1'), spot_rhythm=P.rhythm.astype('u1'), spot_group=P.group.astype('u2'), spot_use=P.use.astype('u1'))
        (HERE/'spots').mkdir(exist_ok=True); all_ = {k: v for k, v in A.items() if k[:4] == 'spot'}; f = HERE/'spots'/f'{s.src}.npz'; t = f.with_name(f'.{s.src}.{os.getpid()}.npz'); np.savez_compressed(t, band=A['band'], want=P.want.astype('u1'), rank=P.rank.astype('u1'), **all_); os.replace(t, f); A.update(taken(all_, P.want.astype(int), P.rank.astype(int), np.ones(len(P.want), bool)))
        return table.write('walks', s.src, A, dict(near=[*s.slot]))
def taken(S, want, rank, ok):
    """The places people use of all that were laid out: those that are `ok`; at a bus stop the best `want` of them, in the order they have. Nobody is left talking to himself."""
    g = S['spot_group'].astype(int); ok = ok.copy(); talk = np.isin(S['spot_act'], TALK); n = np.bincount(g[ok], minlength=g.max(initial=0)+1); ok &= ~(talk & (g > 0) & (n[g] < 2)); i = np.flatnonzero(ok & (want > 0)); i = i[np.lexsort([rank[i], g[i]])]; nth = np.arange(len(i))-np.searchsorted(g[i], g[i]); ok[i[nth >= want[i]]] = False
    return {k: v[ok] for k, v in S.items()}
def by_lanes(xy, z, G, H, K):
    """Too near the middle line of a lane at the same height: a bus is 1.3 m wide on each side and swings out."""
    p = shapely.points(xy); i, j = shapely.STRtree(G).query(p, predicate='dwithin', distance=LANE); d = shapely.distance(p[i], G[j]); k = d < np.where(np.isin(K[j], (3, 5)), NARROW, LANE); i, j = i[k], j[k]; a = shapely.line_locate_point(G[j], p[i]); bad = np.zeros(len(p), bool)
    for x, l, a in zip(i, j, a): v = shapely.get_coordinates(G[l]); bad[x] |= abs(np.interp(a, np.r_[0, np.cumsum(np.hypot(*np.diff(v, axis=0).T))], H[l])-z[x]) < 1.5
    return bad
def beside(T, G, H, K):
    """The bands without the edge that a lane alongside sweeps (a crossing over a side street lies beside the through lanes): PASS from its middle line, half a bus and half a person. Lanes that cross the way do not count, nor do ways that lie on the road itself (back lanes, road edges): there the cars look out. On a path with a bicycle lane each way one walks in the middle between the two."""
    f = T['first'].astype(int); P = T['xz']*[XZ, -XZ]; z = T['y']*Y+LOW; own = np.repeat(np.arange(len(f)-1), np.diff(f)); a = np.flatnonzero(own[1:] == own[:-1]); v = P[a+1]-P[a]; L = np.hypot(*v.T); n = np.maximum(np.ceil(L).astype(int), 1); r = np.repeat(np.arange(len(a)), n); t = (np.arange(len(r))-np.repeat(np.cumsum(n)-n, n)+.5)/n[r]; p = P[a[r]]+v[r]*t[:, None]; u = unit(v)[r]; h = z[a[r]]*(1-t)+z[a[r]+1]*t
    q = shapely.points(p); i, j = shapely.STRtree(G).query(q, predicate='dwithin', distance=PASS+2.); at = shapely.line_locate_point(G[j], q[i]); xy = lambda s: shapely.get_coordinates(shapely.line_interpolate_point(G[j], np.maximum(s, 0))); w = unit(xy(at+.5)-xy(at-.5)); o = ((xy(at)-p[i])*np.c_[u[i, 1], -u[i, 0]]).sum(1); room = np.abs(o)-np.where(np.isin(K[j], (3, 5)), PASS-.5, PASS); b = T['band'].astype(float)/10; side = (o > 0).astype(int); c = np.abs((w*u[i]).sum(1)); n = (c > .82) & (K[j] == 5) & (np.abs(o) < 2) & (T['road'][own[a[r[i]]]] == 0); n[n] = np.abs(np.array([np.interp(s, np.r_[0, np.cumsum(np.hypot(*np.diff(shapely.get_coordinates(G[l]), axis=0).T))], H[l]) for l, s in zip(j[n], at[n])])-h[i[n]]) < 1.5; lo, hi = np.full(len(P), 99.), np.full(len(P), -99.); [(np.minimum.at(lo, a[r[i[n]]]+e, o[n]), np.maximum.at(hi, a[r[i[n]]]+e, o[n])) for e in (0, 1)]; edge = np.maximum(np.abs(b[a[r[i]], side]), np.abs(b[a[r[i]]+1, side])); k = (c > .82) & (np.abs(o) > .3) & (room < edge) & (T['road'][own[a[r[i]]]] == 0); i, j, at, room, side = i[k], j[k], at[k], room[k], side[k]
    if len(i): hl = np.array([np.interp(s, np.r_[0, np.cumsum(np.hypot(*np.diff(shapely.get_coordinates(G[l]), axis=0).T))], H[l]) for l, s in zip(j, at)]); k = np.abs(hl-h[i]) < 1.5; i, room, side = i[k], np.maximum(room[k], .1), side[k]
    cap = np.full((len(P), 2), 99.); np.minimum.at(cap, (a[r[i]], side), room); np.minimum.at(cap, (a[r[i]]+1, side), room); m = np.clip((lo+hi)/2, *b.T); return np.where(((hi-lo > 1.2) & (hi-lo < 2.4))[:, None], np.c_[m-.1, m+.1], np.c_[np.maximum(b[:, 0], -cap[:, 0]), np.minimum(b[:, 1], cap[:, 1])]).__mul__(10).round().astype('i1')
def over(src):
    """Second step, from the finished `roads` tiles, written into the same file: the lanes that each crossing goes over, and the places to stand that are clear of all lanes."""
    T = dict(table.read('walks', src))
    if not T: return print(src, 'no walks')
    slots = near_(src); cross = np.flatnonzero(T['kind'] == CROSSING); e0, n0 = parse(src); G, ref, H, E_, K = [], [], [], [], []
    for q in around_(src):
        R = table.read('roads', q)
        if not R: continue
        if q != src and q not in slots: slots.append(q)
        d = np.subtract(parse(q), (e0, n0)); xy = R['xz']*[XZ, -XZ]+d; f = R['first'].astype(int); y = R['y']*Y+LOW; ok = np.flatnonzero(np.diff(f) > 1); G += [shapely.LineString(xy[f[k]:f[k+1]]) for k in ok]; H += [(y[f[k]:f[k+1]]) for k in ok]; E_ += np.isin(R['end'][ok], (1, 2, 3, 4, 7)).tolist(); K += R['kind'][ok].tolist(); ref += [(slots.index(q)+1 if q != src else 0) << 24 | int(k) for k in ok]
    f = T['first'].astype(int); P = T['xz']*[XZ, -XZ]; z = T['y']*Y+LOW; c = np.array([shapely.LineString(P[f[k]:f[k+1]]) for k in cross], object); out = []; s = HERE/'spots'/f'{src}.npz'
    if s.exists():
        S = dict(np.load(s)); T['band'] = S.pop('band'); T['band'] = beside(T, np.array(G, object), H, np.array(K)) if len(G) else T['band']; want, rank = S.pop('want').astype(int), S.pop('rank').astype(int); T.update(taken(S, want, rank, ~by_lanes(S['spot_xz']*[XZ, -XZ], S['spot_y']*Y+LOW, np.array(G, object), H, np.array(K)) if len(G) and len(want) else np.ones(len(want), bool)))
    if len(G) and len(c):
        G = np.array(G, object); i, j = shapely.STRtree(G).query(c, predicate='intersects'); x = shapely.intersection(c[i], G[j]); q, o = shapely.get_parts(x, return_index=True); k = shapely.get_type_id(q) == 0; q, i, j = q[k], i[o[k]], j[o[k]]; a, b = shapely.line_locate_point(G[j], q), shapely.line_locate_point(c[i], q)
        # and what only brushes past: a turning way beside it, a lane that starts on it; not one that waits at the stop bar before it
        met = set(zip(i.tolist(), j.tolist())); u, v = shapely.STRtree(G).query(c, predicate='dwithin', distance=.6); k = np.array([(x, y) not in met for x, y in zip(u.tolist(), v.tolist())], bool); u, v = u[k], v[k]; w = shapely.shortest_line(c[u], G[v]); s_, t_ = shapely.line_locate_point(c[u], shapely.get_point(w, 0)), shapely.line_locate_point(G[v], shapely.get_point(w, 1)); k = ~(np.array([E_[x] for x in v], bool) & (shapely.length(G[v])-t_ < .3)) & (shapely.length(G[v]) > .3); i, j, a, b = np.r_[i, u[k]], np.r_[j, v[k]], np.r_[a, t_[k]], np.r_[b, s_[k]]
        for r, l, a, b in zip(i, j, a, b):                            # not a bridge above or a road below
            v = shapely.get_coordinates(G[l]); t = np.r_[0, np.cumsum(np.hypot(*np.diff(v, axis=0).T))]
            x = slice(f[cross[r]], f[cross[r]+1]); u = np.r_[0, np.cumsum(np.hypot(*np.diff(P[x], axis=0).T))]          # both heights where they meet: a long crossing on a hill climbs by metres
            if abs(np.interp(a, t, H[l])-np.interp(b, u, z[x])) < 1.5: out.append((int(cross[r]), ref[l], round(a*10), round(b*10)))
    out = np.array(sorted(out, key=lambda v: (v[0], v[3])), int).reshape(-1, 4); T['over0'] = np.searchsorted(out[:, 0], np.arange(len(f))).astype('u4'); T['over'] = out[:, 1].astype('u4'); T['over_at'] = out[:, 2:].astype('u2'); T['over_of'] = stamps(slots, src); table.write('walks', src, T, dict(near=slots)); n = len(np.unique(out[:, 0])); print(f'{src}: {len(out)} lanes under {n} of {len(cross)} crossings', flush=True)
stamps = lambda slots, src: np.array([zlib.crc32(f.read_bytes()) if (f := OUT/'roads'/f'{q}.bin').exists() else 0 for q in (src, *slots)], 'u4')          # which builds of the roads tiles `over` was made from; walks_check looks
near_ = lambda src: list(json.loads((OUT/'walks/index.json').read_text())['tiles'].get(src, {}).get('near', []))
def around_(src): e, n = parse(src); return [f'{e+i*SRC}_{n+j*SRC}' for j in (-1, 0, 1) for i in (-1, 0, 1)]
@lru_cache(1)
def stations_():
    import geopandas as gpd
    a = list(gpd.read_parquet(WORK/'vec/city_rapid_transit_stations.parquet').geometry.centroid); b = gpd.read_parquet(WORK/'vec/osm_names.parquet'); return a+list(b.geometry[b.kind.eq('railway=station')].centroid)

def load(src):
    """The published table with everything in map metres, for the check and the pictures."""
    T = table.read('walks', src); e0, n0 = parse(src); c = np.array([e0+SRC/2, n0+SRC/2]); m = lambda q: np.c_[c[0]+q[:, 0]*XZ, c[1]-q[:, 1]*XZ]; h = lambda y: y*Y+LOW; nb = near_(src); ways = []
    if not T: return SimpleNamespace(ways=[], doors=[], spots=[], near=nb, T=T)
    xy, z, b = m(T['xz']), h(T['y'].astype(float)), T['band']/10.; f = T['first']
    for i in range(len(f)-1):
        k = np.s_[f[i]:f[i+1]]; p = xy[k]; t = np.gradient(p, axis=0) if len(p) > 1 else np.zeros_like(p); t = unit(t); g = shapely.LineString(p); ways.append(SimpleNamespace(row=i, xy=p, z=z[k], band=b[k], n=np.c_[-t[:, 1], t[:, 0]], g=g, L=g.length, kind=int(T['kind'][i]), road=bool(T['road'][i]), mouth=bool(T['mouth'][i]) if 'mouth' in T else False, guard=int(T['guard'][i]), sig=T['sig'][i], crowd=T['crowd'][i]/5, rhythm=int(T['rhythm'][i]), links=[T['link'][T['link0'][2*i+j]:T['link0'][2*i+j+1]] for j in (0, 1)]))
    on = lambda a: np.array([ways[r].g.interpolate(d/10).coords[0] for r, d in a]).reshape(-1, 2)
    D = [SimpleNamespace(xy=p, at=q, z=y, row=r, kind=k) for p, q, y, (r, _), k in zip(m(T['door_xz']), on(T['door']), h(T['door_y'].astype(float)), T['door'], T['door_kind'])]
    S = [SimpleNamespace(xy=p, at=q, z=y, row=r[0], **dict(zip(('face', 'act', 'seat', 'rhythm', 'group', 'use'), (-a[0]*360/256 % 360, *map(int, a[1:]))))) for p, q, y, r, a in zip(m(T['spot_xz']), on(T['spot']), h(T['spot_y'].astype(float)), T['spot'], zip(T['spot_yaw'].astype(float), T['spot_act'], T['spot_seat'], T['spot_rhythm'], T['spot_group'], T['spot_use']))]
    return SimpleNamespace(ways=ways, doors=D, spots=S, near=nb, T=T)

def run(src):
    t = time.time(); [gates(q) for q in (near(src, 0), near(src, 2)) if q in city()]; w = Walks(src); gates(src)          # the neighbours first (kept from their own run, if they had it), so that what stays in memory is this tile's
    if not len(clip(src)[0]): table.write('walks', src, {}); print(src, 'nobody walks here'); return
    w.net(); (HERE/'cut').mkdir(exist_ok=True); np.save(HERE/'cut'/f'{src}.npy', w.P[~w.free]); w.rows()
    if not w.ways: table.write('walks', src, {}); print(src, 'nobody walks here'); return
    size = w.write(); (OUT/'roads'/f'{src}.bin').exists() and over(src); b = (OUT/'walks'/f'{src}.bin').read_bytes(); import gzip, resource
    print(f"{src}: {len(w.ways)} ways, {sum(x.L for x in w.ways)/1e3:.1f} km, {sum(len(x.V) for x in w.ways)} points; {sum(x.kind == CROSSING for x in w.ways)} crossings, {len(w.door.xy)} doors, {len(w.spot.xy)} spots; cut {(~w.free).sum()*STEP:.0f} m, {getattr(w, 'mended', 0)+w.led} ends led on, {w.jumps} jumps cut, no drawn ground under {w.off.sum()*STEP:.0f} m; gates {[len(w.gate[k]) for k in range(4)]}, only next door {[len(v) for v in w.lost.values()]}; {size/1e3:.0f} KB, zipped {len(gzip.compress(b))/1e3:.0f}; {time.time()-t:.0f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576:.1f} GB at most", flush=True)
if __name__ == '__main__':
    for q in [a for a in sys.argv[1:] if a[:2] != '--']: (over if '--over' in sys.argv else run)(q)
