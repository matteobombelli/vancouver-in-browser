"""Where people can walk on what is drawn: floors one above the other, stairs between them, and what stands in the way. For pipeline/life/rides_folk.py.
Floor(D, area) looks at a net of STEP m: every flat face with 1.95 m free above it is a place to stand; walls, glass, rails and posts are found by points on every steep face."""
import numpy as np, shapely
from scipy.ndimage import maximum_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from pipeline.common.grid import ORIGIN
from pipeline.life.rides_cast import world
STEP, FINE, RISE, HEAD = .2, .15, .4, 1.95          # m: cells; layers of what is in the way; highest step up; free height
class Floor:
    def __init__(s, D, area, low, high):
        """area: map polygon; low, high: heights between which it looks."""
        x0, y0, x1, y1 = area.bounds; s.o = np.array([x0, y0]); s.nx, s.ny = int((x1-x0)/STEP)+1, int((y1-y0)/STEP)+1; s.low = low-.6; nz = int((high+2.4-s.low)/FINE)+1; shapely.prepare(area)
        X, Y = np.meshgrid(x0+np.arange(s.nx)*STEP, y0+np.arange(s.ny)*STEP); inside = shapely.contains_xy(area, X, Y); c = np.flatnonzero(inside.ravel()); w = world(np.c_[X.ravel()[c], Y.ravel()[c]]); n = np.cross(D.T[:, 1]-D.T[:, 0], D.T[:, 2]-D.T[:, 0]); size = np.linalg.norm(n, axis=1); flat = np.abs(n[:, 1]) > .72*size
        q, t, h = D.pairs(w[:, 0], w[:, 1]); k = flat[t] & (h > low-.5) & (h < high+2.3); q, h, kind = c[q[k]], h[k], t[k]; o = np.lexsort((h, q)); q, h, kind = q[o], h[o], kind[o]; top = np.r_[(q[1:] != q[:-1]) | (h[1:]-h[:-1] > .14), True]; q, h, kind = q[top], h[top], kind[top]          # one floor where two lie on each other: the upper
        free = np.r_[(q[1:] != q[:-1]) | (h[1:]-h[:-1] > HEAD), True] & (h < high+.1)
        # points on everything steep -> which cells and layers are taken
        lo, hi = D.lo, D.hi; a, b = world(np.array([[x0, y1], [x1, y0]])); k = np.flatnonzero(~flat & (hi[:, 0] > a[0]) & (lo[:, 0] < b[0]) & (hi[:, 2] > a[1]) & (lo[:, 2] < b[1]) & (hi[:, 1] > low) & (lo[:, 1] < high+2.2)); T = D.T[k]; long = np.max([np.linalg.norm(T[:, i]-T[:, j], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 0)
        m = np.ceil(np.maximum(size[k]/2/.012, long/.1)).astype(int)+2; j = np.repeat(np.arange(len(k)), m); i = np.arange(len(j))-np.repeat(np.r_[0, np.cumsum(m)[:-1]], m); r = np.stack([(i*.7548776662+.5) % 1, (i*.5698402910+.5) % 1], 1); f = r.sum(1) > 1; r[f] = 1-r[f]; first = np.r_[0, np.cumsum(m)[:-1]]; r[first] = 0; r[first+1] = (1, 0)
        P = T[j, 0]+(T[j, 1]-T[j, 0])*r[:, :1]+(T[j, 2]-T[j, 0])*r[:, 1:]; u, v, z = np.round((P[:, 0]+ORIGIN[0]-x0)/STEP).astype(int), np.round((ORIGIN[1]-P[:, 2]-y0)/STEP).astype(int), ((P[:, 1]-s.low)/FINE).astype(int); k = (u >= 0) & (v >= 0) & (z >= 0) & (u < s.nx) & (v < s.ny) & (z < nz)
        V = np.zeros((nz, s.ny, s.nx), bool); V[z[k], v[k], u[k]] = True; sums = lambda V: np.r_[np.zeros((1, s.ny, s.nx), 'i2'), np.cumsum(V, 0, dtype='i2')]; own, wide = sums(V), sums(maximum_filter(V, (1, 3, 3)))
        row, col = np.divmod(q, s.nx); level = lambda up: np.clip(((h+up-s.low)/FINE).astype(int), 0, nz); block = (own[level(1.8), row, col] > own[level(.5), row, col]) | (wide[level(1.8), row, col] > wide[level(.86), row, col])          # beside one, only what is higher than the next two steps of a stair
        k = free & ~block; s.cell, s.h, s.tri = q[k], h[k], kind[k]; s.row, s.col = row[k], col[k]; s.all = (q, h); s.roof = np.r_[(q[1:] == q[:-1]) & (h[1:]-h[:-1] < 7), False][k]; s.xy = s.o+np.c_[s.col, s.row]*STEP; s.first = np.searchsorted(s.cell, np.arange(s.nx*s.ny+1))
        # neighbours: 8 ways, no step higher than RISE
        A, B, W = [], [], []; most = int(np.diff(s.first).max(initial=0)); s.open = np.zeros(len(s.cell), int)
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1), (-1, 0), (0, -1), (-1, -1), (1, -1)):
            r, c = s.row+dy, s.col+dx; ok = (r >= 0) & (c >= 0) & (r < s.ny) & (c < s.nx); n = np.where(ok, r*s.nx+c, 0); has = np.zeros(len(ok), bool)
            for l in range(most):
                j = s.first[n]+l; k = ok & (j < s.first[n+1]); j = np.where(k, j, 0); k &= np.abs(s.h[j]-s.h) < RISE; has |= k; i = np.flatnonzero(k); A.append(i); B.append(j[i]); W.append(np.full(len(i), np.hypot(dx, dy)*STEP))
            s.open += has
        s.A, s.B, s.W = np.concatenate(A), np.concatenate(B), np.concatenate(W); s.rim = s.open < 8          # beside a wall or an edge
        near = s.rim.copy(); np.logical_or.at(near, s.A, s.rim[s.B]); s.near = near
    def at(s, p, h, off=.35):
        """The place at a map point nearest to height h, or -1."""
        i = np.round((np.asarray(p, float)-s.o)/STEP).astype(int); out = np.full(len(i), -1)
        for n, ((c, r), y) in enumerate(zip(i, np.broadcast_to(h, len(i)))):
            if 0 <= c < s.nx and 0 <= r < s.ny:
                a, b = s.first[r*s.nx+c], s.first[r*s.nx+c+1]
                if b > a and abs(s.h[j := a+int(np.argmin(np.abs(s.h[a:b]-y)))]-y) < off: out[n] = j
        return out
    def flood(s, start, keep=None, narrow=2., tight=5.):
        """-> metres walked from the places `start` to every other, and the place before each. Rather in the middle than along a wall or an edge; keep: places that may be used."""
        ok = np.ones(len(s.h), bool) if keep is None else keep.copy(); ok[start] = True; w = s.W*np.where(s.rim[s.B], tight, np.where(s.near[s.B], narrow, 1))*(1+2*np.abs(s.h[s.A]-s.h[s.B])); k = ok[s.A] & ok[s.B]
        d, back, _ = dijkstra(coo_matrix((w[k], (s.A[k], s.B[k])), (len(s.h),)*2).tocsr(), indices=np.atleast_1d(start), return_predecessors=True, min_only=True); return d, back
    def way(s, back, end):
        out = [end]
        while back[out[-1]] >= 0: out.append(back[out[-1]])
        return np.array(out[::-1])
    def passes(s, a, b, za, zb, tight=False):
        """Is the straight line between two places free, its height near the floor all the way?"""
        n = max(int(np.hypot(*(b-a))/.1), 1)+1; w = np.linspace(0, 1, n)[:, None]; j = s.at(a+(b-a)*w, za+(zb-za)*w[:, 0], .3); return (j >= 0).all() and (tight or s.rim[j].mean() < .1)
    def straight(s, w):
        """A way over places -> its corners (map) and heights: as few as go round everything and stay on the floor."""
        p, h = s.xy[w], np.convolve(np.pad(s.h[w], 2, mode='edge'), np.ones(5)/5, 'valid'); h[[0, -1]] = s.h[w[[0, -1]]]; out = [0]
        while out[-1] < len(w)-1:
            i = out[-1]; j = min(i+60, len(w)-1)
            while j > i+1 and not (np.abs(np.interp(np.arange(i, j+1), [i, j], h[[i, j]])-h[i:j+1]).max() < .16 and s.passes(p[i], p[j], h[i], h[j])): j -= max((j-i)//6, 1)
            out.append(j)
        return p[out], h[out]
    def room(s, c, z):
        """How far right and left of a way one can walk: .32 m at most, 0 = only one after the other."""
        for r in (.32, .24, .16):
            ok = []
            for a, b, x, y in zip(c, c[1:], z, z[1:]):
                n = np.array([b[1]-a[1], a[0]-b[0]]); n = n/max(np.hypot(*n), 1e-6)*r; m = max(int(np.hypot(*(b-a))/.2), 1)+1; w = np.linspace(0, 1, m)[:, None]; ok += [s.at(a+(b-a)*w+n*f, x+(y-x)*w[:, 0], .4) >= 0 for f in (-1, 1)]
            if np.concatenate(ok).mean() > .96: return r
        return 0.
