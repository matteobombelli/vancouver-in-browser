"""The street lights that stand on road decks. The scan sees them: a pole and its arm are the only thing over a deck that is tall, thin and alone; on Oak Street Bridge every 48.7 m, on the Lions Gate every 67 m on either side. The lists of the towns say where poles
stand, but not whether on the bridge or on the street below it, which the scan also tells. The furniture (furniture/decks.py) makes whole rows of them.
posts(src, D)    gives every road deck o['posts']: an array POST, only what lies in the tile itself; and where poles of a list, whose feet are known, stand in a row well inside the edge, that side's 'row': metres from the outer face. They stand at a kerb"""
import numpy as np, geopandas as gpd
from functools import lru_cache
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.scan import read
from pipeline.bridges.edges import LEAST, WALL, beside, covered, reach, runs
from pipeline.bridges.decks import FOOT
POST = np.dtype([('d', 'f4'), ('x', 'f4'), ('h', 'f4'), ('e', 'f8'), ('n', 'f8'), ('listed', '?'), ('seen', '?'), ('side', 'i1')])      # metres along the deck and to the left of its middle; height; where it is; is it in a list; did the scan see it; 1, -1: at the left, right edge, 2, -2: between this deck and the one that goes on there
LOW, TOP = 4.6, 17.                      # a lorry is lower, a bridge's own frame is mostly higher

@lru_cache(1)
def listed():
    """Recorded poles of all towns: x, y, height (nan: unknown)."""
    vec = lambda n, **k: gpd.read_parquet(WORK/f'vec/{n}.parquet', **k); a = vec('city_street_lighting_poles', columns=['geometry']); b = vec('dnv_light_poles'); c = vec('by_light_poles'); d = vec('osm_detail'); d = d[d.kind.eq('highway=street_lamp')]; P = []
    for g, h in ((a, None), (b[b.kind.ne('hydro')], 'height'), (c[c.kind.eq('standard')], 'height'), (d, None)): q = g.geometry.centroid; P.append(np.c_[q.x, q.y, g[h].astype(float) if h else np.full(len(g), np.nan)])
    return np.concatenate(P)

def thin(o, x, d, h):
    """Returns over a deck -> [(along, across, height)] of what is thin, tall and alone, on either edge and down the middle."""
    hw = o['width']/2; L = int(o['d'][-1])+2; out = []; L_, R_ = (np.median(reach(o, s)) for s in (1, -1)); tall = (h > LOW) & (h < TOP); at = np.clip(d.astype(int), 0, L-1); count = lambda m: np.bincount(at[m], minlength=L)
    zones = [(x > L_-5.5) & (x < L_+3.5), (x < 5.5-R_) & (x > -R_-3.5)]+([np.abs(x-(L_-R_)/2) < 4] if hw > 9.5 else [])
    for z in zones:
        z = z & tall; n = count(z); full = np.convolve(n > 0, np.ones(41), 'same'); other = count(tall & ~z & (np.abs(x) < hw+2))
        for a, b in runs(np.convolve(n > 0, np.ones(3), 'same') > 0):
            a, b = a+1, b-1; m = z & (at >= a) & (at <= b)
            if b-a > 4 or m.sum() < 2 or full[(a+b)//2]-(b-a+1) > 14 or other[max(a-1, 0):b+2].sum() > 4 or np.ptp(x[m]) > 6: continue
            out.append((float(np.median(d[m])), float(np.median(x[m])), float(np.percentile(h[m], 97))))
    return out

def posts(src, D):
    road = [o for o in D if o['cls'] not in (*FOOT, 'rail') and not o['enclosed']]; high = [o for o in road if o['marked'] and o['d'][-1] > 20 and (o['z']-o['gz'] > 1).any()]; c = np.array(parse(src), float)
    for o in road: o['posts'] = np.zeros(0, POST)
    if not high: return D
    p = np.concatenate([o['p'] for o in high]); near = np.zeros((190, 190), bool); q = (p/10).astype(int)+20; a = np.arange(-3, 4)
    for i in a:
        for j in a: near[np.clip(q[:, 0]+i, 0, 189), np.clip(q[:, 1]+j, 0, 189)] = True          # 10 m squares round the decks
    s = read(src, 150); X, Y = np.asarray(s.x)-c[0], np.asarray(s.y)-c[1]; k = near[np.clip((X/10).astype(int)+20, 0, 189), np.clip((Y/10).astype(int)+20, 0, 189)] & (np.asarray(s.label) != 7); P = np.c_[X[k], Y[k], np.asarray(s.z)[k]]; del s, X, Y
    T = listed(); T = T[((T[:, :2] > c-20) & (T[:, :2] < c+SRC+20)).all(1)]
    for o in high:
        lo, hi = o['p'].min(0)-25, o['p'].max(0)+25; Q = P[((P[:, :2] > lo) & (P[:, :2] < hi)).all(1) & (P[:, 2] > o['z'].min()+3)]; found = []; L = o['d'][-1]
        def on(xy): x, k, by = beside(o, xy); return x, k, by, o['d'][k]+((xy-o['p'][k])*o['t'][k]).sum(1)
        x, k, by, d = on(Q[:, :2]); h = Q[:, 2]-o['z'][k]; m = by & (np.abs(x) < 26); x, d, h = x[m], d[m], h[m]; S = np.array(thin(o, x, d, h)).reshape(-1, 3)
        if len(T):
            tx, tk, by, td = on(T[:, :2]-c); l, r = reach(o, 1)[tk], reach(o, -1)[tk]; free = o['z'][tk]-o['gz'][tk]
            for i in np.flatnonzero(by & (tx < l+4) & (tx > -r-4)):
                m = (np.abs(d-td[i]) < 1.6) & (np.abs(x-tx[i]) < 3.2) & (h > LOW) & (h < TOP); top = float(np.percentile(h[m], 97)) if m.sum() > 1 else np.nan
                if m.sum() > 1 and m.sum() < 90 or free[i] < 2.5 and tx[i] < l[i]+1 and tx[i] > -r[i]-1: found.append((td[i], tx[i], top if np.isfinite(top) else T[i, 2], *T[i, :2], True, bool(m.sum() > 1), 0))
        for a, b, e in S:
            if not any(abs(a-f[0]) < 4 and (abs(b-f[1]) < 5) for f in found): k = min(int(np.searchsorted(o['d'], a)), len(o['d'])-1); found.append((a, b, e, *(o['p'][k]+o['n'][k]*b+o['t'][k]*(a-o['d'][k])+c), False, True, 0))
        r = np.array(found, POST); o['posts'] = r[np.argsort(r['d'], kind='stable')]
    share(high)
    for o in high:
        for s in (1, -1):
            q = o['side'][s]; r = o['posts']; r = r[(r['side'] == s) & r['listed'] & ~(r['h'] < 6.6)]; k = np.clip(np.searchsorted(o['d'], r['d']), 0, len(o['d'])-1); a = q['out'][k]-r['x']*s
            if len(r) < 4 or np.subtract(*np.percentile(a, [75, 25])) > 1.6: continue
            q['row'] = a = float(np.median(a))
            if not q['raised'] and 1.5 < a < 5.3: K = q['kerb']; q['kerb'] = np.where(np.isfinite(K), np.minimum(np.maximum(q['out']-a-.35, 2.9), q['out']-WALL-LEAST), K)          # where the scan shows no kerb they tell where it is
    for o in high: q = np.c_[o['posts']['e'], o['posts']['n']]-c; o['posts'] = o['posts'][((q >= 0) & (q < SRC)).all(1) & (o['posts']['side'] != 0)]
    return D

def share(high):
    """Where decks lie side by side each post belongs to one of them: to the one with an edge there, else to the seam between two."""
    A = []
    for i, o in enumerate(high):
        for j, r in enumerate(o['posts']):
            k = min(int(np.searchsorted(o['d'], r['d'])), len(o['d'])-1); s = 1 if r['x'] > 0 else -1
            for s in (1, -1):
                q = o['side'][s]; far = r['x']*s-q['out'][k]
                if q['open'][k] or covered_at(o, s, k, high): far += .4; A.append((abs(far)+6, i, j, 2*s)) if abs(far) < 3 else None          # a lane's width from the seam it would stand among the cars
                elif -6.5 < far < 4: A.append((abs(far), i, j, s))
    P = [o['posts'] for o in high]; done = []
    for _, i, j, s in sorted(A):
        r = P[i][j]
        if r['side'] or any(np.hypot(r['e']-e, r['n']-n) < (1. if l and r['listed'] else 3.5) for e, n, l in done): continue
        r['side'] = s; P[i][j] = r; done.append((r['e'], r['n'], r['listed']))
def covered_at(o, s, k, D):
    if s not in o.setdefault('_c', {}): o['_c'][s] = covered(o, s, reach(o, s)-.6, D)
    return o['_c'][s][k]
