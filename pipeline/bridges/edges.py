"""How far a road deck reaches to each side, and where its sidewalks lie: from the scan, which shows kerbs and edges to a few centimetres, then from the paths of the map, else carried over from the sidewalks at the ends of the bridge.
sides(S, D)    gives every road deck o['side'] = {1: left, -1: right}, each with arrays over the deck's stations, metres from its middle (o['p']), always positive:
  out     the outer face of the deck          kerb    the kerb of the sidewalk, nan where there is none (and then a barrier stands at the edge)
  foot    may people walk there?              open    another deck goes on there at the same height: no edge, no sidewalk
  seam    (not on all) the middle of the barrier between the two halves of a road, which end there
and drops footbridges that are only the sidewalk of a road deck. walks(o) and road(o) are for others: where people and cars belong on a deck."""
import numpy as np, geopandas as gpd, pandas as pd, shapely
from functools import lru_cache
from scipy.ndimage import grey_opening, median_filter, uniform_filter1d
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, WORK, parse
BIN, REACH, WALL = .25, 24., .3          # of the cross profile; the parapet's thickness
WALK, LEAST, MOST = 1.8, .9, 5.          # m: a sidewalk where nobody knows its width; the narrowest and widest raised strip believed
FOOT = ['footway', 'path', 'cycleway', 'pedestrian']
NOBODY = ('motorway', 'trunk', 'link')   # nobody walks beside these unless the map has a path there: a barrier at the edge, no sidewalk
B = np.arange(-REACH, REACH, BIN)+BIN/2

def runs(ok):
    """[(first, last)] of the stretches where ok is true."""
    e = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int))); return list(zip(e[::2], e[1::2]-1))
def bridge(a, ok, most=1e9):
    """The values of a where ok, and between them: straight over gaps, the last one on past the ends; nan where the next good one is more than `most` stations away."""
    k = np.flatnonzero(ok)
    if not len(k): return np.full(len(a), np.nan)
    i = np.arange(len(a)); out = np.interp(i, k, a[k]); far = np.abs(i[:, None]-k[None]).min(1) if most < len(a) else np.zeros(len(a)); return np.where(far > most, np.nan, out)

def around(S, D):
    """The returns of the scan near decks: a tenth of all of them."""
    near = np.zeros((190, 190), bool); q = (np.concatenate([o['p'] for o in D])/10).astype(int)+20 if D else np.zeros((0, 2), int); a = np.arange(-4, 5); I, J = np.meshgrid(a, a); near[np.clip(q[:, :1]+I.ravel(), 0, 189), np.clip(q[:, 1:]+J.ravel(), 0, 189)] = True
    return S.P[near[np.clip((S.P[:, 0]/10).astype(int)+20, 0, 189), np.clip((S.P[:, 1]/10).astype(int)+20, 0, 189)]]

def profile(P, o):
    """-> height of the scan over the deck's middle, seen as share of the stations, share of returns at parapet height: each (stations, bins across), taken over 17 stations (34 m)"""
    p, n, t, z = o['p'], o['n'], o['t'], o['z']; m, q = len(p), len(B); lo, hi = p.min(0)-REACH, p.max(0)+REACH; H = np.full((m, q), np.nan); W = np.zeros((m, q))
    P = P[((P[:, :2] > lo) & (P[:, :2] < hi)).all(1) & (P[:, 2] > z.min()-1) & (P[:, 2] < z.max()+2)]
    if len(P):
        d, k = cKDTree(p).query(P[:, :2], distance_upper_bound=REACH); g = np.isfinite(d); P, k = P[g], k[g]; v = P[:, :2]-p[k]; x, u, h = (v*n[k]).sum(1), (v*t[k]).sum(1), P[:, 2]-z[k]; g = (np.abs(u) < 1.2) & (np.abs(x) < REACH) & (h > -.6) & (h < 1.6); key = k[g]*q+((x[g]+REACH)/BIN).astype(int); h = h[g]
        W = np.bincount(key[h > .6], minlength=m*q).reshape(m, q) > 0; key, h = key[h < .6], h[h < .6]; i = np.lexsort((h, key)); key, h = key[i], h[i]; a = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]) if len(key) else np.zeros(0, int); c = np.diff(np.r_[a, len(key)]); H.flat[key[a]] = h[a+c//2]
    r = 8; pad = np.pad(H, ((r, r), (0, 0)), constant_values=np.nan); win = np.lib.stride_tricks.sliding_window_view(pad, 2*r+1, axis=0); have = np.isfinite(win); n_ = have.sum(2); s = np.sort(np.where(have, win, 9.), axis=2); mid = np.take_along_axis(s, np.maximum(n_//2, 0)[..., None], 2)[..., 0]
    flat = (np.abs(win-mid[..., None]) < .2).sum(2) > .6*n_; room = uniform_filter1d(np.ones(m), 2*r+1, mode='constant')*(2*r+1); on = (n_ > .3*room[:, None]) & flat; return np.where(on, mid, np.nan), on, uniform_filter1d(W.astype(float), 2*r+1, axis=0, mode='nearest')

def limits(o, D):
    """How far another road deck at the same height lets this one reach on its left and right: half way to its middle, else inf. What begins or ends right here less than 2.4 m aside does not lie beside it: it is the same road going on."""
    p, n, z = o['p'], o['n'], o['z']; out = {1: np.full(len(p), np.inf), -1: np.full(len(p), np.inf)}
    for q in D:
        if q is o or q['cls'] in (*FOOT, 'rail') or q['enclosed'] or q['line'].distance(o['line']) > REACH: continue
        k = np.hypot(*(p[:, None]-q['p'][None]).transpose(2, 0, 1)); j = k.argmin(1); v = q['p'][j]-p; x = (v*n).sum(1); ok = (np.abs((v*o['t']).sum(1)) < 3) & (np.abs(q['z'][j]-z) < 1.2) & (np.abs(x) < REACH) & (np.abs((q['t'][j]*o['t']).sum(1)) > .5)
        for s in (1, -1): m = ok & (x*s > np.where((j > 0) & (j < len(q['p'])-1), .3, 2.4)); out[s][m] = np.minimum(out[s][m], np.abs(x[m])/2)
    return out

def scanned(o, H, on, wall, lim, s):
    """One side of a deck as the scan shows it: -> outer face, kerb, nan where it does not tell."""
    m = len(o['p']); col = np.flatnonzero(B*s > 0); col = col[np.argsort(np.abs(B[col]))]; x = np.abs(B[col]); h, c, w = H[:, col], on[:, col], wall[:, col]; out, kerb = np.full(m, np.nan), np.full(m, np.nan); full = c | (w > .3)
    for k in range(m):
        if o['z'][k]-o['gz'][k] < 2 or c[k, :8].mean() < .5: continue
        v = np.flatnonzero(full[k]); v = v[x[v] < lim[k]+.5]; gap = np.flatnonzero(np.diff(v) > 5); e = v[gap[0]] if len(gap) else v[-1]
        if x[e] > min(lim[k]-1, x[-1]-.6): continue                  # it runs on into the next deck
        out[k] = x[e]+BIN/2; a = h[k, :e+1]; good = np.isfinite(a)
        if good.sum() < 8: continue
        a = np.interp(np.arange(e+1), np.flatnonzero(good), a[good]); c_ = np.r_[0, np.cumsum(a)]; j = np.arange(e+1); f = np.where(j > 2, (c_[np.maximum(j-1, 0)]-c_[np.maximum(j-4, 0)])/np.maximum(np.minimum(j-1, 3), 1), 9.); up = np.where(j < e-2, (c_[np.minimum(j+4, e+1)]-c_[j+1])/3, -9.); step = up-f; i = int(step.argmax()) if e > 8 else 0          # the kerb: over .5 m the ground rises by 8 to 40 cm and stays up
        while i and x[i] > 2 and .08 < step[i] < .45:
            if np.median(a[i+1:max(e-1, i+3)])-f[i] > .07 and LEAST < x[e]-x[i] < MOST: kerb[k] = x[i]; break
            step[max(i-3, 0):] = -9; i = int(step.argmax())          # a barrier: look nearer to the middle
        if np.isnan(kerb[k]) and e > 16:                             # a path on the level of the road, behind a low divider: the innermost one with 1.2 to 6.5 m of path
            b = np.array([a[max(q-1, 0):q+2].max()-max(np.median(a[max(q-6, 0):max(q-2, 1)]), np.median(a[q+3:q+7])) if 8 < q < e-7 else 0 for q in range(e+1)]); q = np.flatnonzero((b > .07) & (x[:e+1] > 2.8) & (x[e]-x[:e+1] > 1.2) & (x[e]-x[:e+1] < 6.5))
            if len(q): kerb[k] = x[q[0]]+.25
    return out, kerb

def parted(on, wall, lim, s):
    """The barrier between the two halves of a road: metres from a deck's middle to it on side s, at every station, nan where the scan shows none. The lines of the map are up to 5 m beside the real ones."""
    m = len(lim); best = np.full(m, np.nan); x = B*s; side = lambda a, u, v: uniform_filter1d(a.astype(float), v-u, axis=1, origin=0, mode='constant')
    flat = side(on, 0, 8); l, r = np.roll(flat, 8, 1), np.roll(flat, -8, 1); w = np.where((l > .6) & (r > .6), wall, 0)
    for k in np.flatnonzero(np.isfinite(lim)):
        z = np.flatnonzero((x > -2.5) & (x < 2*lim[k]+2.5) & (w[k] > .3))
        if len(z): best[k] = x[z[w[k, z].argmax()]]
    ok = np.isfinite(best)
    if ok.sum() < 8: return np.full(m, np.nan)
    mid = median_filter(bridge(best, ok), 31, mode='nearest'); good = uniform_filter1d((ok & (np.abs(best-mid) < .6)).astype(float), 31, mode='nearest') > .45; return np.where(good & np.isfinite(lim), mid, np.nan)

@lru_cache(1)
def paths():
    """All ways on foot of the map, and which of them run on bridges."""
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'subclass', 'level', 'is_bridge', 'is_tunnel', 'geometry']); r = r[r['class'].isin(FOOT) & ~r.is_tunnel.astype(str).eq('True') & ~r.subclass.astype(str).isin(['crosswalk', 'cycle_crossing'])]
    return np.asarray(r.geometry.values, object), (r.is_bridge.astype(str).eq('True') | (pd.to_numeric(r.level, errors='coerce').fillna(0) > 0)).to_numpy(), r['class'].to_numpy(), shapely.STRtree(r.geometry.values)

def mapped(o, c, g, reach):
    """Where lines g run along a deck: -> {side: metres from its middle to the farthest and to the nearest of them at each station, nan where there is none}"""
    p, n, t = o['p']+c, o['n'], o['t']; out = {s: (np.full(len(p), np.nan), np.full(len(p), np.nan)) for s in (1, -1)}
    seg = [shapely.get_coordinates(l) for l in g]
    if not seg: return out
    a, b = np.concatenate([v[:-1] for v in seg]), np.concatenate([v[1:] for v in seg]); d = b-a; L = np.hypot(*d.T); k = L > .2; a, b, d = a[k], b[k], d[k]/L[k, None]; T = shapely.STRtree(shapely.linestrings(np.stack([a, b], 1)))
    for s in (1, -1):
        i, j = T.query(shapely.linestrings(np.stack([p+n*s*1., p+n*s*reach], 1)), predicate='intersects'); k = np.abs((t[i]*d[j]).sum(1)) > .85; i, j = i[k], j[k]; w = a[j]-p[i]; x = np.abs((w[:, 0]*d[j, 1]-w[:, 1]*d[j, 0])/(n[i, 0]*d[j, 1]-n[i, 1]*d[j, 0])); far, near = out[s]; np.fmax.at(far, i, x); np.fmin.at(near, i, x)
    return out

def arrives(o, c, s):
    """Do sidewalks come up to this side of the bridge at both ends? The map's, 3 to 40 m beyond each end."""
    g, up, _, T = paths(); half = o['width']/2
    for e in (0, -1):
        q, u = o['p'][e]+c, o['t'][e]*(1 if e else -1); a = q+u*np.array([4., 14., 26., 40.])[:, None]; r = shapely.linestrings(np.stack([a+o['n'][e]*s*2.5, a+o['n'][e]*s*(half+7)], 1)); hit = 0
        for l in r:
            for j in T.query(l, predicate='intersects'):
                x = g[j].intersection(l); v = shapely.get_coordinates(g[j].interpolate(d := g[j].project(shapely.centroid(x))+1))[0]-shapely.get_coordinates(g[j].interpolate(d-2))[0]
                if abs(v@u) > .8*max(np.hypot(*v), 1e-6): hit += 1; break
        if hit < 2: return False
    return True

def run(a, ok, m=41):
    """The running median of what is known, also over the gaps and past the ends."""
    out = np.full(len(a), np.nan); n = ok.sum(); out[ok] = median_filter(a[ok], min(m, n//2*2-1), mode='nearest'); return bridge(out, ok)

def middle(o, E, lim, bar):
    """Where the scan sees both edges: the deck's middle and width from them, the width that nearly all of it has (o['width']) and the usual one around every station (o['usual']); what is wider for a stretch comes on top (`out`). Half a road that lies against the other half
    ends at the barrier between them (bar), else half way to its middle (lim). E: what scanned() says of both sides, from the new middle afterwards. All of it goes by what lies within 80 m, so that two tiles agree at their border: both see 150 m beyond it."""
    L, R = (np.where(np.isfinite(bar[s]), bar[s], np.where(np.isnan(E[s][0]) & (lim[s] < o['width']/2+1.5) & (lim[s] > 1.2), lim[s]+.2, E[s][0])) for s in (1, -1)); ok = np.isfinite(L) & np.isfinite(R)
    high = (o['z']-o['gz'] > 2) & ((o['p'] > -150) & (o['p'] < SRC+150)).all(1)
    if ok.sum() < 12 or ok[high].mean() < .3 or not any(np.isfinite(E[s][0][ok]).mean() > .3 for s in (1, -1)): return E
    m = len(L)//2*2-1; usual = run(L+R, ok); w = max(float(np.percentile(usual[ok], 5)), 4.); off = uniform_filter1d(run((L-R)/2, ok), min(41, m), mode='nearest')          # the line of the map wanders from side to side
    if max(.35*o['width'], 3.5) < np.median(usual[ok]) < 2.4*o['width']:
        off = np.clip(off, -7, 7); d = np.minimum(o['d'], o['d'][-1]-o['d']); f = np.clip(d/np.maximum(25, 8*np.abs(off)), 0, 1); off = np.clip(off, -1.5, 1.5)+(off-np.clip(off, -1.5, 1.5))*f*f*(3-2*f)          # at its ends it meets the streets of the map
        o['p0'] = o['p']; o['p'] = o['p']+o['n']*off[:, None]; o['width'], o['usual'] = w, usual; E = {s: tuple(a-s*off for a in E[s]) for s in E}          # p0: on the map's line, for bridges/seams.py
    return E

def aboard(o, D):
    """The ends of a ramp that lie on the deck it leaves: what the scan shows beside them are the edges of that one."""
    on = np.zeros(len(o['p']), bool)
    for q in D:
        if q is o or not q['marked'] or q['d'][-1] <= o['d'][-1] or q['line'].distance(o['line']) > 2: continue
        x, k, by = beside(q, o['p']); a = by & (np.abs(x) < q['width']/2-.5) & (np.abs(q['z'][k]-o['z']) < .9)
        for i, j in runs(a):
            if (i == 0 or j == len(a)-1) and o['d'][j]-o['d'][i] < min(90, .5*o['d'][-1]): on[i:j+1] = True
    return on

def sides(S, D):
    c = np.array([S.e0, S.n0]); road = [o for o in D if o['cls'] not in (*FOOT, 'rail') and not o['enclosed']]; T = paths()[3]; up = paths()[1]; g = paths()[0]
    P = around(S, [o for o in road if o['marked']]); seen_ = {}
    for i, o in enumerate(road):
        if not o['marked']: continue                                 # a deck that only the scan knows is mostly a street on a bank
        H = profile(P, o); lim = limits(o, D); half = limits(o, [q for q in D if q['cls'] == o['cls']]); on = aboard(o, road); seen_[i] = {s: tuple(np.where(on, np.nan, a) for a in scanned(o, *H, lim[s], s)) for s in (1, -1)}, {s: np.where(on, np.nan, lim[s]) for s in lim}, {s: np.where(on, np.nan, parted(H[1], H[2], half[s], s)) for s in (1, -1)}
    long = lambda k: np.isin(np.arange(len(k)), [i for a, b in runs(k) if b-a > 20 for i in range(a, b+1)]); bars = {i: {s: long(np.isfinite(b[s])) for s in b} for i, (_, _, b) in seen_.items()}
    for i in seen_: seen_[i] = middle(road[i], *seen_[i])
    for u, o in enumerate(road):
        m = len(o['p']); hw, half = o['width']/2, np.zeros(m)+o.get('usual', o['width'])/2; street = o['cls'] not in NOBODY; most = half+6; none = np.full(m, np.nan)
        if not o['marked']:
            k = np.full(m, hw-WALL-WALK) if hw > 4.5 and street else none; o['side'] = {s: dict(out=np.full(m, hw), kerb=k.copy(), foot=np.full(m, hw > 4.5 and street), open=np.zeros(m, bool), raised=False, mapped=np.zeros(m, bool)) for s in (1, -1)}; continue
        lim = limits(o, D); near = T.query(shapely.transform(o['line'], lambda q: q+c), predicate='dwithin', distance=hw+9); F = mapped(o, c, g[near[up[near]]], hw+8); o['side'] = {}
        for s in (1, -1):
            out, kerb = seen_[u][s]; seen = np.isfinite(out) & (out < most+2); open_ = lim[s] < half+1; known = seen.sum() > 6
            out = np.clip(grey_opening(median_filter(bridge(out, seen), 15, mode='nearest'), min(21, 2*(m//4)+1), mode='nearest'), hw, most) if known else half; a = np.full(m, np.nan); near = lambda k: uniform_filter1d(k.astype(float), 61, mode='nearest'); has = near(np.isfinite(kerb)) > .35*np.maximum(near(seen), .1); raised = known and bool((has & seen).any())
            if raised: a = np.where(has, bridge(kerb, np.isfinite(kerb), 25), np.nan); a = median_filter(np.where(np.isfinite(a), a, 99.), 15, mode='nearest'); a[a > 98] = np.nan
            far = F[s][0]; path = np.isfinite(far) & (far < np.minimum(out+2.5, lim[s]+1)); foot = path | np.isfinite(a) & street
            for i, j in runs(~foot):                                 # a path that the map leaves out for a stretch goes on, also to the end of the bridge near by
                if foot.any() and o['d'][j]-o['d'][i] < 80: foot[i:j+1] = True
            for i, j in runs(foot):
                if o['d'][j]-o['d'][i] < 10 < o['d'][-1]: foot[i:j+1] = False
            if not foot.any() and street and not open_.mean() > .5: foot[:] = arrives(o, c, s)
            # the map's path where the scan shows no kerb: as wide as there is room outside of it; and the deck reaches out to hold it
            if path.any(): far = median_filter(bridge(far, path), 9, mode='nearest'); reach = np.where(path, far+LEAST+WALL, 0); out = np.maximum(out, reach); a = np.where(path & ~np.isfinite(a), np.clip(2*far-(out-WALL), out-WALL-3., out-WALL-WALK), a)
            beside_ = between(o, road, s, half); o['half'] = o.get('half', False) or beside_.mean() > .3          # one half of a road
            foot &= street & ~beside_ | (near(path) > .02)          # nor on a highway, nor along the gap between the two halves of a road, but 60 m on from a path of the map
            a = np.where(foot, np.where(np.isfinite(a), a, out-WALL-WALK), np.nan); least = 2.2 if o['cls'] == 'service' else 2.9          # room for the cars
            if not known: a = np.maximum(a, least); out = np.where(np.isfinite(a), np.maximum(out, a+WALK+WALL), out)
            o['side'][s] = dict(out=np.where(open_, np.maximum(out, np.minimum(lim[s]+.4, most)), out), kerb=np.minimum(np.maximum(a, 1.5), out-WALL-LEAST), foot=foot, open=open_, raised=raised, mapped=path)
            if (w := bars[u][s] & open_).any(): o['side'][s]['seam'] = np.where(w, lim[s], np.nan)          # the barrier in the middle of a road
    for o, s in [(o, s) for o in road if o['marked'] for s in (1, -1)]: a = o['side'][s]; a['out'] = np.maximum(short(o, s, soft(a['out']), road), hw_(o)); a['kerb'] = np.minimum(soft(a['kerb']), a['out']-WALL-LEAST)
    for o, s in [(o, s) for o in road for s in (1, -1)]:                         # where a ramp comes in the sidewalk is the ramp's
        a = o['side'][s]; k = covered(o, s, a['out']-.6, road); a['kerb'][k] = np.nan; a['foot'][k] = False
    for q in [q for q in D if q['cls'] in FOOT and not q['enclosed']]:          # a footbridge that is a road deck's sidewalk
        on = np.zeros(len(q['p']), bool)
        for o in road:
            if o['line'].distance(q['line']) < 20: x, k, by = beside(o, q['p']); on |= by & (x < o['side'][1]['out'][k]+.8) & (x > -o['side'][-1]['out'][k]-.8) & (np.abs(o['z'][k]-q['z']) < 1.2)
        if on.mean() > .7: D.remove(q)
    return D

def between(o, D, s, half):
    """Where another road deck runs along side s of this one, less than 9 m from edge to edge and about as high."""
    on = np.zeros(len(o['p']), bool)
    for q in D:
        if q is o or not q['marked'] or q['line'].distance(o['line']) > half.max()+q['width']/2+9: continue
        x, k, by = beside(q, o['p']); x = x*np.sign((q['n'][k]*o['n']).sum(1))*-s; on |= by & (x > 0) & (x < half+q['width']/2+9) & (np.abs((q['t'][k]*o['t']).sum(1)) > .95) & (np.abs(q['z'][k]-o['z']) < 2)
    return on

def streets(src):
    """The carriageways of a tile as they are drawn on the ground, and all that people walk on, in metres from its corner."""
    f = WORK/'ways'/f'{src}.parquet'
    if not f.exists(): return None
    t = gpd.read_parquet(f, columns=['kind', 'geometry']); out = [shapely.transform(shapely.union_all(t.geometry.values[t.kind.isin(k)]), lambda c: c-parse(src)) for k in (('road', 'lanes', 'service'), ('walk', 'side', 'path', 'bike', 'board'))]
    for g in out: shapely.prepare(g)
    return out
def meets(o, k, ways, far=24.):
    """At the end k of a deck, going to its left and right: how far the carriageway reaches that it comes down to, and the far edge of a sidewalk beside that; nan where there is none."""
    u = o['t'][k]*(1 if k else -1); out = {}; road, walk = ways
    for s in (1, -1):
        R = []
        for m in (1., 2.5, 4.):
            q = o['p'][k]+u*m; x = np.arange(0, far, .1); P = q+o['n'][k]*s*x[:, None]; a, b = (shapely.contains_xy(g, *P.T) for g in (road, walk))
            if not a[:8].any(): continue
            i = a[:8].argmax(); i += (~a[i:]).argmax() if not a[i:].all() else len(a)-1-i; j = i+b[i:i+12].argmax() if b[i:i+12].any() else None          # a strip of grass between the two is no more than 1.2 m
            R.append((x[i], x[j+((~b[j:]).argmax() if not b[j:].all() else len(b)-1-j)] if j is not None else np.nan))
        r = np.array(R); f = r[:, 1][np.isfinite(r[:, 1])] if len(r) else r; out[s] = (np.nan, np.nan) if not len(r) else (float(np.median(r[:, 0])), float(np.median(f)) if len(f) > len(r)/2 else np.nan)
    return out
def land(src, D):
    """The ends of the road decks that come down to a street: over the last metres the deck becomes as wide as the street, its sidewalk goes on into the street's or, if that has none, narrows to nothing. o['lands'] = [does this end?, that one?]"""
    ways = streets(src); road = [o for o in D if 'side' in o]; ease = lambda a, lo, hi: (t := np.clip((a-lo)/(hi-lo), 0, 1))*t*(3-2*t)
    for o in road:
        o['lands'] = [False, False]; L = o['d'][-1]; joined = {1: 0, -1: 0}
        for i, k in enumerate((0, -1)):
            if o['ends'][i] != 'ground' or any(q is not o and on_it(q, o['p'][k], o['z'][k]) for q in road): continue
            o['lands'][i] = True; a = np.abs(o['d']-o['d'][k]); M = meets(o, k, ways) if ways else {1: (np.nan,)*2, -1: (np.nan,)*2}
            for s in (1, -1):
                q = o['side'][s]; r, f = M[s]; out, K = q['out'], q['kerb']
                if q['open'][k]: continue
                has = np.isfinite(K); walk = has & (a < 30) if has[a < 12].any() else np.zeros(len(a), bool); goal = out[k] if np.isnan(r) else r+WALL
                if np.isfinite(f) and walk.any() and f-r > LEAST-.1: goal = min(f, r+MOST)+WALL; joined[s] += 1; wide = lambda a: 1.; to = r
                else: wide = lambda a: ease(a, 1.5, 9.); to = None
                goal = float(np.clip(goal, min(2.2, out[k]), out[k]+1.5)); w = 1-ease(a, 2.5, max(min(max(14., 12*abs(goal-out[k])), .6*L, 45.), 4.))
                new = out*(1-w)+goal*w; q['out'] = new
                if to is not None: q['kerb'] = np.where(has, np.minimum(K*(1-w)+to*w, new-WALL-.3), np.nan)
                elif walk.any(): b = (out-WALL-K)*wide(a); q['kerb'] = np.where(has, np.where(b > .3, new-WALL-b, np.nan), np.nan); q['foot'] &= ~(a < 9) | ~has
        if o['marked'] and (o['z']-o['gz']).max() < .6:          # a bridge over a culvert: a piece of street
            for s in (1, -1):
                if joined[s] < 2: o['side'][s]['kerb'][:] = np.nan; o['side'][s]['foot'][:] = False
    return D
def on_it(q, p, z):
    """Does a point at height z lie on this deck?"""
    x, k, by = beside(q, p[None]); return by[0] and abs(x[0]) < q['width']/2 and abs(q['z'][k[0]]-z) < 1.2

def hw_(o): return o['width']/2
def soft(a, m=9):
    """What the scan says of an edge jumps by its half metres: drawn as the hand would."""
    out = a.copy()
    for i, j in runs(np.isfinite(a)):
        if j-i >= 2: out[i:j+1] = uniform_filter1d(a[i:j+1], min(m, (j-i)//2*2+1), mode='nearest')
    return out
def short(o, s, off, D):
    """A deck that goes over into another one ends at the kerb of the other's sidewalk, not on it."""
    P = o['p']+o['n']*(s*off)[:, None]; off = off.copy()
    for q in D:
        if q is o or not q['marked'] or q['d'][-1] <= o['d'][-1] or q['line'].distance(o['line']) > REACH+10: continue
        x, k, by = beside(q, P); m = beside(q, o['p'])[0]
        for v in (1, -1): a = q['side'][v]; over = x*v-a['kerb'][k]+.3; off -= np.where(by & np.isfinite(over) & (over > 0) & (x*v < a['out'][k]+1.5) & (m*v < a['kerb'][k]-1) & (np.abs(q['z'][k]-o['z']) < .9), over, 0)
    return off
def covered(o, s, off, D):
    """Which stations have, `off` m out on side s, another road deck there at the same height?"""
    P = o['p']+o['n']*(s*off)[:, None]; hit = np.zeros(len(P), bool)
    for q in D:
        if q is o or q['cls'] in (*FOOT, 'rail') or q['enclosed'] or q['line'].distance(o['line']) > REACH+10: continue
        x, k, by = beside(q, P); hit |= by & (x < reach(q, 1)[k]-.3) & (x > .3-reach(q, -1)[k]) & (np.abs(q['z'][k]-o['z']) < .9)
    return hit
def beside(o, xy):
    """Points as a deck sees them: metres to the left of its middle, the nearest station, and whether they lie beside it, not before or behind."""
    d, k = cKDTree(o['p']).query(xy); v = xy-o['p'][k]; return (v*o['n'][k]).sum(1), k, np.abs((v*o['t'][k]).sum(1)) < 1.6
def reach(o, s):
    """Outer face of a deck of any kind on side s, at every station."""
    return o['side'][s]['out'] if 'side' in o else np.full(len(o['p']), o['width']/2)
def road(o):
    """For the lanes: the kerb (or the foot of the barrier) to the left and to the right of a deck's middle, at each of its stations o['d']. The 1.8 m that a wide deck without a sidewalk has as a shoulder is not counted."""
    hw = o['width']/2; a = hw-WALL-(1.8 if hw > 4.5 else 0)
    if 'side' not in o: return [np.full(len(o['p']), a)]*2
    return [np.fmin(np.fmin(np.where(o['side'][s]['open'], o['side'][s]['out']-.6, o['side'][s]['out']-WALL-.5) if 'usual' in o else a, o['side'][s].get('seam', np.nan)-.8), o['side'][s]['kerb']) for s in (1, -1)]
def walks(o):
    """For people: [(side, metres to the left of the deck's middle, half the room for a person's centre, where)], .15 m above the deck there."""
    out = []
    for s in (1, -1) if 'side' in o else ():
        q = o['side'][s]; k = q['foot'] & np.isfinite(q['kerb'])
        if k.any(): a = np.where(k, q['kerb'], q['out']-WALL-WALK); b = q['out']-WALL; out.append((s, s*(a+b)/2, np.maximum((b-a)/2-.3, .15), k))
    return out
