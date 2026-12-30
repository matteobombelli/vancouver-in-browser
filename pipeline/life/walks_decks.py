"""For pipeline.life.walks: ways up on bridges, footbridges, ramps and the decks of landmarks. The drawn meshes say where one can walk there.
decks(src) -> Decks: lines (metres of the map), whether they are stairs, and their stations every metre or closer: xy, height, room left and right for a person's centre
climb(...)  -> heights along lines that pass over or under others: the level that hangs together"""
import pickle, numpy as np, pandas as pd, shapely
from types import SimpleNamespace
from scipy.spatial import cKDTree
from pipeline.bridges.edges import runs, walks
from pipeline.common.footprints import footprints
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.ground import Ground
from pipeline.life.walks_ground import OFF, REACH, cast as drawn, maps, things
from pipeline.streets.ways import U, flag, of, parts
FOOT = ('footway', 'path', 'pedestrian', 'steps', 'cycleway')
STEP = .75                                                            # two ends of one sidewalk at a joint may differ this much in height: the drawn decks dip there
HEAD = 1.9                                                           # what one needs over one's head
unit = lambda v: v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
lines_of = lambda g: [p for p in parts(g) if p.geom_type == 'LineString' and p.length > .02]

def levels(cast, xy):
    """Heights at which one could stand at each point -> point number, height; sorted. Of layers closer than 0.35 m the top one; none with something else over it at less than HEAD."""
    i, z = cast.hits(xy); o = np.lexsort([z, i]); i, z = i[o], z[o]
    if not len(i): return i, z
    up = np.r_[np.where(i[1:] == i[:-1], z[1:]-z[:-1], 99), 99]; k = up > .35; i, z = i[k], z[k]; up = np.r_[np.where(i[1:] == i[:-1], z[1:]-z[:-1], 99), 99]; k = up > HEAD; return i[k], z[k]
def climb(cast, P, first, ground, high):
    """One height for each station of lines P[first[k]:first[k+1]]: no jumps, near the ground, or where `high` (per line) on top of what is there. NaN where nothing is drawn."""
    i, z = levels(cast, P); at = np.searchsorted(i, np.arange(len(P)+1)); out = np.full(len(P), np.nan); step = np.r_[0, np.hypot(*np.diff(P, axis=0).T)] if len(P) else np.zeros(0)
    for a, b, top in zip(first[:-1], first[1:], high):
        cost = back = last = None; keep = []; far = 0.
        for s in range(a, b):
            c = z[at[s]:at[s+1]]; far += step[s] if s > a else 0
            if not len(c): continue
            own = -.01*np.minimum(c-ground[s], 25) if top else .02*np.abs(c-ground[s])
            if s-a < 2 or b-1-s < 2: own = own+.3*np.abs(c-ground[s])
            if cost is None: cost, back = own, None
            else: d = np.abs(c[:, None]-last[None]); t = np.where(d > max(.7*far, .22), 4+8*d, .3*d)+cost[None]; back = t.argmin(1); cost = t.min(1)+own
            keep.append((s, back)); last = c; far = 0.
        if not keep: continue
        k = int(cost.argmin())
        for s, back in keep[::-1]:
            out[s] = z[at[s]+k]
            if back is not None: k = int(back[k])
    return out
def dense(g, step=1.):
    n = max(int(np.ceil(g.length/step)), 1)+1; return shapely.get_coordinates(shapely.line_interpolate_point(g, np.linspace(0, g.length, n)))
def sides(P): t = unit(np.gradient(P, axis=0)); return np.c_[-t[:, 1], t[:, 0]]

def level(o, x):
    """How high a deck is x metres left of its middle: where decks join they are not level from side to side."""
    if o.get('xs') is None: return o['z']
    xs, zs = np.asarray(o['xs']), np.asarray(o['zs'])
    if np.ndim(x): return np.array([np.interp(v, xs, z) for v, z in zip(x, zs.T)])          # another x at every station
    i = int(np.clip(np.searchsorted(xs, x)-1, 0, len(xs)-2)); w = np.clip((x-xs[i])/max(xs[i+1]-xs[i], 1e-6), 0, 1); return zs[i]*(1-w)+zs[i+1]*w
def built(src):
    """built_, with the heights outside the tile from the tile that draws them: each fits a deck to its own cut of the scan, and its fit runs wild behind the edge."""
    out, over = built_(src); e0, n0 = parse(src); box = shapely.box(e0, n0, e0+SRC, n0+SRC); new = []; more = {}; what = lambda kind: 'strip' if type(kind) is int else bool(kind)
    for i, j in ((i, j) for j in (-1, 0, 1) for i in (-1, 0, 1) if i or j) if any(not box.contains(shapely.LineString(o[0])) for o in out) else ():
        q = f'{e0+i*SRC}_{n0+j*SRC}'; b = shapely.box(e0+i*SRC, n0+j*SRC, e0+i*SRC+SRC, n0+j*SRC+SRC)
        for p, z, _, kind in built_(q)[0]: P = dense(shapely.LineString(p), .5); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; h = np.interp(np.linspace(0, d[-1], len(P)), d, z); k = shapely.contains_xy(b, *P.T); more.setdefault(what(kind), []).append(np.c_[P, h][k])
    more = {k: np.concatenate(v) for k, v in more.items()}
    for p, z, half, kind in out:
        A = more.get(what(kind), np.zeros((0, 3))); off = ~shapely.contains_xy(box, *p.T)
        if off.any() and len(A): far, j = cKDTree(A[:, :2]).query(p); z = np.where(off & (far < 1.5), A[j, 2], z)
        new.append((p, z, half, kind))
    return new, over
def built_(src):
    """Decks that pipeline.bridges drew: the middle of footbridges, the raised strip on each side of a road's, where bridges/edges.py found one. -> [(xy, z, half the room, stairs; for a strip -1 or 1, the side it is on)], what they cover"""
    f = WORK/'G9'/f'{src}.pkl'; out, over = [], []; c = np.array(parse(src)); road = of(src).closed; shapely.prepare(road)
    flat = lambda q: shapely.contains_xy(road, *q.T) & (z-o['gz'] < 1.2)          # a bridge of the map that is not there, or its line led on along the street: nobody walks on that
    for o in pickle.load(open(f, 'rb')) if f.exists() else []:
        hw = o['width']/2; p, n, z = o['p']+c, o['n'], o['z']
        if o['cls'] == 'rail' or o['enclosed']: continue
        over.append(shapely.LineString(p).buffer(hw+3))
        if o['cls'] in FOOT:
            h = level(o, 0.); low = flat(p); out += [(p[a:b+1], h[a:b+1], hw-.5, o['cls'] == 'steps') for a, b in runs(~low) if not low.any() or b-a > 1 and (z-o['gz'])[a:b+1].max() > 1.2]; continue
        if 'side' in o:
            for k, x, half, on in walks(o):
                for a, b in runs(on & ~flat(p+n*x[:, None])):
                    if b-a > 1: r = slice(a, b+1); out.append(((p+n*x[:, None])[r], (level(o, x)+.15)[r], np.minimum(half, 1.6)[r], k))
            continue
        if hw <= 4.5 or not o['marked']: continue
        if (z-o['gz']).max() > 1: out += [(p+n*k*(hw-1.2), level(o, k*(hw-1.2))+.15, .6, k) for k in (1, -1)]
    return out, over
def carried(src, cast, G, over):
    """The map's foot bridges that others drew (landmarks): each led along the raised strip or the free middle that the meshes show there. -> [(xy, z, right, left, stairs)]"""
    load, _ = maps(src); r = load('osm_roads'); r = r[flag(r, 'is_bridge') & r['class'].isin(FOOT) & ~flag(r, 'is_indoor') & ~flag(r, 'is_covered')]; r = r[~r.subclass.astype(str).eq('cycle_crossing')]; out = []
    if not len(r): return out
    known = U(over); road = of(src).closed; shapely.prepare(road); g = r.geometry.values; k = shapely.length(shapely.intersection(g, known)) < .6*shapely.length(g); r, g = r[k], g[k]; HT = shapely.STRtree(footprints(src).geometry.values)
    for stairs in (False, True):
        for q in lines_of(shapely.line_merge(U(g[(r['class'] == 'steps').to_numpy() == stairs]))) if len(g) else []:
            if q.length < 2: continue
            P = dense(q, .25 if stairs else 1.); z = climb(cast, P, [0, len(P)], G(P), [True])
            if np.isnan(z).mean() > .5: continue
            z = pd.Series(z).interpolate(limit_direction='both').to_numpy(); N = sides(P); o, right, left = strip(cast, P, N, z, stairs); ok = right+left > .3; right, left = np.minimum(right, 2.2), np.minimum(left, 2.2); inn = np.zeros(len(P), bool); inn[HT.query(shapely.points(P), predicate='intersects')[0]] = True; ok &= ~(inn & (z-G(P) < .9)); ok &= ~(shapely.contains_xy(road, *P.T) & (z-G(P) < 1.8))          # the bridge itself is not drawn: that is the street under it
            for run in np.split(np.arange(len(P)), np.flatnonzero(np.diff(ok.astype(int)))+1):
                if ok[run[0]] and len(run) > 3: Q = (P+N*o[:, None])[run]; h = cast.at(Q, z[run], .3, .3); out.append((Q, np.where(np.isnan(h), z[run], h), right[run], left[run], stairs))
    return out
def strip(cast, P, N, z, stairs, reach=5., fine=.2):
    """Where across a deck one walks: -> offset of the middle (left is plus), room to the right and left of it."""
    from pipeline.life.walks import gaps, thread
    c = np.arange(-reach, reach+.01, fine); m = len(c); Q = (P[:, None]+N[:, None]*c[None, :, None]).reshape(-1, 2); i, h = levels(cast, Q); d = np.abs(h-np.repeat(z, m)[i]); H = np.full(len(Q), np.nan); o = np.argsort(-d); k = d[o] < .5; H[i[o][k]] = h[o][k]; H = H.reshape(-1, m)
    jump = np.diff(H, axis=1); wall = np.isnan(jump) | (np.abs(jump) > .08); road = np.zeros(H.shape, bool)
    for s in range(len(H)):                                           # the low side of a kerb is the carriageway
        cut = np.flatnonzero(wall[s])+1; seg = np.split(np.arange(m), cut)
        for a, b in zip(seg[:-1], seg[1:]):
            e = H[s, b[0]]-H[s, a[-1]]
            if .08 < e < .3 and len(b) > 4: road[s, a] = True
            if -.3 < e < -.08 and len(a) > 4: road[s, b] = True
    bad = np.isnan(H) | road; edge = np.zeros(H.shape, bool); edge[:, 1:] |= wall; edge[:, :-1] |= wall; bad |= edge if not stairs else np.isnan(H)
    j = np.clip(np.round((OFF+reach)/fine).astype(int), 0, m-1); B = bad[:, j] | (np.abs(OFF) > reach)[None]; first = np.array([0, len(P)]); off = middle(thread_free(B)); col = np.clip(np.round((off+REACH)/.1).astype(int), 0, len(OFF)-1); right, left = gaps(B, col); return off, np.where(right < 0, 0, np.maximum(right-.2, 0)), np.where(right < 0, 0, np.maximum(left-.2, 0))
def thread_free(B, reach=4.5):
    """The cheapest way along the rows of B from any step to any: middle of what is free, near 0."""
    c = np.flatnonzero(np.abs(OFF) <= reach+1e-6); o = OFF[c]; a = np.full(B.shape, 99.)
    r = np.full(len(B), 9.)
    for k in range(B.shape[1]): r = np.where(B[:, k], 0, r+.1); a[:, k] = r
    r = np.full(len(B), 9.)
    for k in range(B.shape[1]-1, -1, -1): r = np.where(B[:, k], 0, r+.1); a[:, k] = np.minimum(a[:, k], r)
    cost = 3*(1-np.minimum(a[:, c], .9)/.9)**2+.03*np.abs(o)+20*B[:, c]; T = cost[0]; back = []
    for s in range(1, len(B)):
        opt = [np.pad(T, 4, constant_values=1e9)[4+j:4+j+len(T)]+.15*abs(j)**1.5 for j in range(-4, 5)]; k = np.argmin(opt, 0); back.append(k-4); T = np.min(opt, 0)+cost[s]
    k = int(T.argmin()); out = [k]
    for b in back[::-1]: k = int(np.clip(k+b[k], 0, len(c)-1)); out.append(k)
    return o[out[::-1]]
def middle(v, n=7):
    """Smoothed along the way."""
    if len(v) < 4: return v
    p = np.pad(v, n//2, mode='edge'); return np.convolve(p, np.ones(n)/n, 'valid')

def decks(src, cast=None):
    G = Ground(src); cast = cast or drawn(src); e0, n0 = parse(src); a, over = built(src); L = []
    for p, z, half, stairs in a:
        side = 0 if isinstance(stairs, (bool, np.bool_)) else stairs; stairs = not side and bool(stairs); q = shapely.LineString(p); P = dense(q, .25 if stairs else 1.); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; at = np.linspace(0, q.length, len(P)); h = np.interp(at, d, z); half = np.interp(at, d, np.broadcast_to(half, len(d))); c = cast.at(P, h, .3, .4); run = [np.arange(len(P))]
        if side:                                                      # only where the strip is really drawn above the roadway beside it, not where another deck joins or lies outside it
            low = cast.at(P-sides(P)*side*(half+.7)[:, None], h, .2, .6); ok = (c-low > .07) & ~((h-G(P) > 1.5) & ~np.isnan(cast.at(P+sides(P)*side*(half+2.4)[:, None], h, .5, .5))); ok = ~np.isnan(c) & (pd.Series(ok).rolling(5, center=True, min_periods=1).median().to_numpy() > .5); run = [r for r in np.split(run[0], np.flatnonzero(np.diff(ok.astype(int)))+1) if ok[r[0]] and len(r) > 5]
        L += [(P[r], np.where(np.isnan(c), h, c)[r], half[r], half[r], stairs, bool(side)) for r in run]
    L += carried(src, cast, G, over); own = [o for o in L if not o[4] and not (len(o) > 5 and o[5])]; L = [q for o in L for q in (alone(o, own) if len(o) > 5 and o[5] else [o])]; g, z, kind, up = things(src); g, z = g[up], z[up]; T = shapely.STRtree(g); out = []; box = shapely.box(e0-40, n0-40, e0+SRC+40, n0+SRC+40)
    L = [q for o in L for q in ([(*o[:5], False)] if o[4] or len(o) > 5 and o[5] else over_lanes(o[:5], src))]          # a road's own strip runs beside its lanes
    for P, h, right, left, stairs, cross in L:                        # lamps and signs that stand up there
        q = shapely.LineString(P)
        if not q.intersects(box): continue
        N = sides(P); right, left = right.copy(), left.copy(); mv = np.zeros(len(P))
        for j in T.query(q, predicate='dwithin', distance=3.):
            c = shapely.get_coordinates(g[j]); s = q.project(shapely.centroid(g[j])); d = np.linspace(0, q.length, len(P)); w = np.interp(s, d, np.arange(len(P))); k = int(round(w))
            if not np.isnan(z[j]) and abs(z[j]-h[k]) > 1.2: continue
            x = (c-P[k])@N[k]; lo, hi = x.min()-.27, x.max()+.27; near_ = np.abs(d-s) < 1.6
            if hi < -right[k] or lo > left[k]: continue
            if left[k]-hi > right[k]+lo: right[near_] = np.minimum(right[near_], -hi); mv = np.maximum(mv, np.where(np.abs(d-s) < 1.6, max(hi+.05, 0), 0))
            else: left[near_] = np.minimum(left[near_], lo); mv = np.minimum(mv, np.where(np.abs(d-s) < 1.6, min(lo-.05, 0), 0))
        P = P+N*mv[:, None]; right, left = np.maximum(right+mv, 0), np.maximum(left-mv, 0); out.append(SimpleNamespace(xy=P, z=h, right=right, left=left, stairs=stairs, cross=cross))
    return out+ties(out, cast, G)
def alone(o, own, near=2.4):
    """A road deck's raised strip without the stretches where the map has a way of its own on it: there it leads over to that way."""
    if not own: return [o]
    P, h = o[:2]; A, Z = np.concatenate([q[0] for q in own]), np.concatenate([q[1] for q in own]); far, j = cKDTree(A).query(P); on = (far < near) & (np.abs(Z[j]-h) < .5); runs = lambda: np.split(np.arange(len(P)), np.flatnonzero(np.diff(on.astype(int)))+1); out = []
    for r in runs(): on[r] &= len(r) > 5                              # one that only crosses it
    for r in runs():
        if on[r[0]] or len(r) < 4: continue
        k = np.r_[r[:1]-1 if r[0] else r[:0], r, r[-1:]+1 if r[-1] < len(P)-1 else r[:0]]; to = on[k]; out.append((np.where(to[:, None], A[j[k]], P[k]), np.where(to, Z[j[k]], h[k]), *(np.where(to, .4, v[k]) for v in o[2:4]), *o[4:]))
    return out
def over_lanes(o, src):
    """A way along a deck, cut where it goes over the carriageway of another: (..., cross); what runs along in it is left out."""
    P, h, right, left, stairs = o; f = WORK/'G9'/f'{src}.pkl'; c = np.array(parse(src)); on = np.zeros(len(P), bool)
    for d in pickle.load(open(f, 'rb')) if f.exists() else []:
        if d['cls'] in FOOT or d['cls'] == 'rail' or d['enclosed'] or d['width'] < 6 or not d['marked']: continue
        l = shapely.LineString(d['p']+c); k = np.flatnonzero(shapely.dwithin(shapely.points(P), l, d['width']/2-(1.9 if d['width'] > 9 else .3)))
        v = shapely.get_coordinates(shapely.line_interpolate_point(l, np.minimum(shapely.line_locate_point(l, shapely.points(P[k]))+1, l.length)))-shapely.get_coordinates(shapely.line_interpolate_point(l, np.maximum(shapely.line_locate_point(l, shapely.points(P[k]))-1, 0))); k = k[np.abs((unit(v)*unit(np.gradient(P, axis=0))[k]).sum(1)) < .8]
        if len(k): on[k[np.abs(np.interp(shapely.line_locate_point(l, shapely.points(P[k])), np.r_[0, np.cumsum(np.hypot(*np.diff(d['p'], axis=0).T))], d['z'])-h[k]) < .8]] = True
    out = []
    for r in np.split(np.arange(len(P)), np.flatnonzero(np.diff(on.astype(int)))+1):
        k = np.arange(max(r[0]-on[r[0]], 0), min(r[-1]+1+on[r[0]], len(P))) if on[r[0]] else r
        if len(k) < 2 or on[r[0]] and shapely.LineString(P[k]).length > 26: continue
        w = np.full(len(k), 1.2) if on[r[0]] else None; out.append((P[k], h[k], right[k] if w is None else w, left[k] if w is None else w, stairs, bool(on[r[0]])))
    return out
def ties(D, cast, G, near=6., far=24.):
    """Where a deck's sidewalk ends at a ramp: across the ramp to the sidewalk on its other side, if nothing stands between; round the end of a parapet with a small bend."""
    if len(D) < 2: return []
    def way(a, B, za, zb):                                            # to the first of the points B that one can walk to -> its number, line, heights
        L = [(k, dense(shapely.LineString([a, (a+b)/2+np.array([a[1]-b[1], b[0]-a[0]])/max(np.hypot(*(b-a)), 1e-9)*bend, b]), .2), z) for k, (b, z) in enumerate(zip(B, zb)) for bend in (0., 1.2, -1.2, 2.4, -2.4)]
        P = np.concatenate([p for _, p, _ in L]); z = np.concatenate([np.linspace(za, e, len(p)) for _, p, e in L]); low, top = cast.at(P, z, .35, .5), cast.at(P, z+1.2, .3, 1.7); at = np.r_[0, np.cumsum([len(p) for _, p, _ in L])]; k = np.flatnonzero(~np.logical_or.reduceat(np.isnan(low) | (top-low > .5), at[:-1]))
        return (L[k[0]][0], L[k[0]][1], low[at[k[0]]:at[k[0]+1]]) if len(k) else None
    E = np.array([(*o.xy[-j], o.z[-j], i) for i, o in enumerate(D) for j in (0, 1)]); A = np.concatenate([np.c_[o.xy, o.z, np.full(len(o.z), i)] for i, o in enumerate(D) if not o.cross and not o.stairs]); out = []
    for e in E:
        d = np.hypot(*(E[:, :2]-e[:2]).T); d[(E[:, 3] == e[3]) | (np.abs(E[:, 2]-e[2]) > STEP)] = 99
        if d.min() < near or D[int(e[3])].stairs or e[2]-G(e[None, :2])[0] < 1.5: continue
        d = np.hypot(*(A[:, :2]-e[:2]).T); d[(A[:, 3] == e[3]) | (np.abs(A[:, 2]-e[2]) > 1.2) | (d < near)] = 99
        c = np.argsort(d)[:60:3]; c = c[d[c] <= far]
        if not len(c) or not (q := way(e[:2], A[c, :2], e[2], A[c, 2])): continue
        k = c[q[0]]
        if any(np.hypot(*(o.xy[0]-A[k, :2])) < .5 and np.hypot(*(o.xy[-1]-e[:2])) < .5 for o in out): continue          # made from its other end already
        P, z = (v[::5] for v in q[1:]); P = np.vstack([P, A[k, :2]]); z = np.r_[z, A[k, 2]]; w = np.full(len(P), 1.2); out.append(SimpleNamespace(xy=P, z=z, right=w, left=w.copy(), stairs=False, cross=True))
    return out
def attach(site, g, kind, D):
    """The deck ways joined to each other and, where they come down, to the ways on the ground. -> lines, kinds; more stations go into D"""
    from pipeline.life.walks_net import BRIDGE, SIDEWALK, heal
    if not D: return g, kind
    G = Ground(site.src); E = np.array([(*o.xy[-j], o.z[-j], i, j) for i, o in enumerate(D) for j in (0, 1)]); low = np.abs(E[:, 2]-G(E[:, :2])) < .7; d = np.hypot(*(E[:, None, :2]-E[None, :, :2]).transpose(2, 0, 1)); d[(E[:, None, 3] == E[None, :, 3]) | (np.abs(E[:, None, 2]-E[None, :, 2]) > STEP)] = 99; new, K, extra = [], [], []; done = set(); m = d.min(1); near = (d < 6) & (d <= np.minimum(m[:, None], m[None])+1.2); a = np.flatnonzero(~near.any(1) & (m < 6)); near[a, d[a].argmin(1)] = near[d[a].argmin(1), a] = True          # an end whose nearest is joined already goes to it too
    for a in range(len(E)):
        for b in np.flatnonzero(near[a]):
            if b <= a: continue
            i, j, k, l = *E[a, 3:].astype(int), *E[b, 3:].astype(int); done |= {a, b}
            if d[a, b] < .5: D[k].xy[-l] = D[i].xy[-j]; E[b, :2] = E[a, :2]; continue
            P = dense(shapely.LineString([D[i].xy[-j], D[k].xy[-l]])); extra.append(SimpleNamespace(xy=P, z=np.linspace(E[a, 2], E[b, 2], len(P)), right=np.full(len(P), .4), left=np.full(len(P), .4), stairs=False, cross=False))
    D += extra; T = shapely.STRtree(g) if len(g) else None
    for a in np.flatnonzero(low):
        i, j = E[a, 3:].astype(int); p = D[i].xy[-j]; best = None
        for k in T.query(shapely.Point(p), predicate='dwithin', distance=14.) if T is not None else []:
            if kind[k] == 3: continue
            q = shapely.shortest_line(shapely.Point(p), g[k]); arr = np.array([q], object); c = q.length+(99 if site.on('house', arr)[0] > .1 or site.on('road', arr)[0] > .25 else 0)
            if best is None or c < best[0]: best = c, q
        if best is not None and best[0] < (6 if a in done else 16) and best[1].length > .03: new.append(best[1]); K.append(SIDEWALK)
        elif best is not None and best[1].length <= .03: D[i].xy[-j] = shapely.get_coordinates(best[1])[1]
    L = [shapely.LineString(o.xy) for o in D]; return heal(np.array([*g, *new, *L], object), np.array([*kind, *K, *[BRIDGE]*len(L)]))
if __name__ == '__main__':
    import sys, time
    for s in sys.argv[1:]:
        t = time.time(); D = decks(s); G = Ground(s); print(s, len(D), f'{time.time()-t:.1f} s')
        for o in D: print('  ', o.xy[0].round().tolist(), o.xy[-1].round().tolist(), f'{shapely.LineString(o.xy).length:.0f} m, over ground at the ends {o.z[0]-G(o.xy[:1])[0]:.2f} {o.z[-1]-G(o.xy[-1:])[0]:.2f}, at most {np.nanmax(o.z-G(o.xy)):.1f}; room {np.median(o.right+o.left):.1f}', 'stairs' if o.stairs else '')
