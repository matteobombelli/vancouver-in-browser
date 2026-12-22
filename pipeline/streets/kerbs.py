"""Where the kerbs really are: the laser scan's ground points, averaged along 50 m of a street, show the 15 cm step and the change from dark asphalt to pale concrete or grass.
edges(src, lines) -> for every line, every CELL metres: how far the carriageway reaches left and right of it, how sure that is, and how high the step is."""
import numpy as np, shapely
from scipy.ndimage import convolve1d, map_coordinates, median_filter
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, parse
from pipeline.common.ground import PAD, raw          # the scan alone: the finished ground is made from what this finds
from pipeline.common.scan import read
CELL, BIN, REACH, NEAR = 10, .25, 13.5, 1.75                          # NEAR: no kerb closer to the line than this

GRASS = 51500        # the scan's light is reflected brighter than this by grass, less by concrete (46000) and asphalt (42000)

def base(src):
    g = raw(src); e0, n0 = parse(src); return lambda x, y: map_coordinates(g, [np.asarray(y)-n0+PAD, np.asarray(x)-e0+PAD], order=1, mode='nearest')

def green(src, points=None, size=2, pad=60):
    """How many clear ground returns each 2 m cell has (row 0 = north, with a 60 m margin) and how many of them look like grass."""
    p = points or read(src, pad, only=(2,)); e0, n0 = parse(src); N = (SRC+2*pad)//size; k = p.number_of_returns == 1; i = np.clip((n0+SRC+pad-p.y[k])//size, 0, N-1).astype(int)*N+np.clip((p.x[k]-e0+pad)//size, 0, N-1).astype(int)
    return [np.bincount(i, w, N*N).reshape(N, N).clip(max=255).astype('u1') for w in (None, p.intensity[k] > GRASS)]

def frame(lines):
    """Points every 2 m of every line: line number, cell number, metres along, place, tangent, left normal."""
    rows, first, cells = [], [], 0
    for k, l in enumerate(lines):
        n = max(int(np.ceil(l.L/CELL)), 1); d = (np.arange(max(int(l.L/2), 1))+.5)*l.L/max(int(l.L/2), 1); p, t, nn = l.at(d)
        rows.append(np.c_[np.full(len(d), k), cells+np.minimum(d*n//l.L, n-1), d, p, t, nn]); first.append(cells); cells += n
    return (np.concatenate(rows) if rows else np.zeros((0, 9))), np.array(first+[cells])

def profiles(src, F, first, points=None):
    """-> (cells, bins) mean height above the line and mean brightness of the ground at each distance from it, over 50 m along it; how many points."""
    p = points or read(src, 60, only=(2,)); xy = np.c_[p.x, p.y]; nb = int(2*REACH/BIN); C = first[-1]
    dist, i = cKDTree(F[:, 3:5]).query(xy, distance_upper_bound=REACH, workers=2); m = np.isfinite(dist); i, xy, z, I = i[m], xy[m], p.z[m], p.intensity[m].astype(float)
    d = xy-F[i, 3:5]; along, v = (d*F[i, 5:7]).sum(1), (d*F[i, 7:9]).sum(1); z0 = base(src)(F[:, 3], F[:, 4])
    # height of the line itself, smoothed along it, with its slope
    for k in range(len(first)-1):
        s = np.s_[np.searchsorted(F[:, 0], k):np.searchsorted(F[:, 0], k+1)]
        z0[s] = median_filter(z0[s], 5, mode='nearest')
    g = np.gradient(z0)/2 if len(z0) > 1 else np.zeros(1); g[np.abs(g) > .3] = 0; h = z-z0[i]-g[i]*along
    ok = (np.abs(h) < 1.2) & (np.abs(along) < 3); j = np.clip(((v+REACH)/BIN).astype(int), 0, nb-1); c = F[i, 1].astype(int)[ok]*nb+j[ok]
    n, H, B = (np.bincount(c, w, C*nb).reshape(C, nb) for w in (None, h[ok], I[ok]))
    # +-2 cells along the same line only
    out = [np.zeros_like(H) for _ in range(3)]
    for a, b in zip(first[:-1], first[1:]):
        for o, x in zip(out, (n, H, B)): o[a:b] = convolve1d(x[a:b].astype(float), np.ones(5), axis=0, mode='constant')
    return out

def edges(src, lines, prior, most, points=None, step=True):
    """prior, most: per line, the usual half width and the widest believable one. -> F-like cell table: dict of arrays per cell (line, at, left, right, sure_l, sure_r, step_l, step_r)."""
    F, first = frame(lines); C = first[-1]; line = np.repeat(np.arange(len(lines)), np.diff(first)); at = np.concatenate([(np.arange(b-a)+.5)*l.L/(b-a) for l, a, b in zip(lines, first[:-1], first[1:])] or [np.zeros(0)])
    out = dict(line=line, at=at, first=first)
    if not C: return {**out, **{k+s: np.zeros(0) for k in ('w', 'sure', 'step') for s in 'lr'}}
    n, H, B = profiles(src, F, first, points); mid = n.shape[1]//2; w = np.arange(NEAR if step else .6, REACH-1.2, BIN)
    prior, most = np.asarray(prior, float)[line], np.asarray(most, float)[line]
    road = np.s_[mid-int(NEAR/BIN):mid+int(NEAR/BIN)] if step else np.s_[mid-2:mid+2]; I0 = B[:, road].sum(1)/np.maximum(n[:, road].sum(1), 1); floor = np.median(I0[I0 > 0]) if (I0 > 0).any() else 1; I0 = np.where(I0 > 0, I0, floor)
    for side, s in (('l', 1), ('r', -1)):
        half = lambda A: A[:, mid:] if s > 0 else A[:, :mid][:, ::-1]
        cn, cH, cB = (np.c_[np.zeros(C), np.cumsum(half(A), 1)] for A in (n, H, B)); K = cn.shape[1]-1
        def mean(c, a, b):                                            # over w+a .. w+b
            i, j = (np.clip(np.round((w+x)/BIN).astype(int), 0, K) for x in (a, b)); k = cn[:, j]-cn[:, i]; return np.where(k >= 4, (c[:, j]-c[:, i])/np.maximum(k, 1), np.nan)
        reach = 1. if step else .75
        hi, ho, hb = mean(cH, -reach, -.25), mean(cH, .25, reach), mean(cH, -2.5, -1.25); slope = np.clip(np.nan_to_num((hi-hb)/1.25), -.06, .02)
        rise = ho-hi-slope*(reach+.25); glow = (mean(cB, .25, reach)-mean(cB, -reach, -.25))/(.35*I0[:, None])
        score = (np.clip(np.nan_to_num(rise)/.1, -1, 1.2) if step else 0)+np.clip(np.nan_to_num(glow), -1, 1.2)*(.8 if step else 1.6)-.07*np.abs(w-prior[:, None])-9*(w > most[:, None])
        # best smooth path along each line: moving the kerb by 1 m from one cell to the next costs .8
        pen = .8*np.abs(w[:, None]-w[None]); best = np.zeros(C, int)
        for a, b in zip(first[:-1], first[1:]):
            V = score[a]; back = np.zeros((b-a, len(w)), int)
            for k in range(a+1, b): t = V[None]-pen; back[k-a] = t.argmax(1); V = t.max(1)+score[k]
            x = int(V.argmax())
            for k in range(b-1, a-1, -1): best[k] = x; x = back[k-a][x]
        k = np.arange(C); out['w'+side], out['sure'+side], out['step'+side] = w[best], score[k, best]+.07*np.abs(w[best]-prior), np.nan_to_num(rise[k, best])
    return out
