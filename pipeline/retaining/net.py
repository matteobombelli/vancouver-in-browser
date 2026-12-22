"""Walls -> one tidy network: ends that nearly meet are joined, loose ends stop on a grid line, and each side of each stretch gets its own ground height from the scan.
A stretch runs from p0 to p1; l0, l1 = ground on its left at both ends, r0, r1 = on its right."""
import numpy as np, shapely
from pipeline.common.grid import SRC
STEP = 2.5
def meet(A, B):
    """Move ends onto the walls they nearly touch."""
    L = shapely.linestrings(np.stack([A, B], 1)); tree = shapely.STRtree(L); ln = np.hypot(*(B-A).T); T = (B-A)/ln[:, None]; E = [A.copy(), B.copy()]; best = np.full((2, len(A)), np.inf)
    for side, (P, Q) in enumerate(((A, B), (B, A))):
        for i, k in zip(*tree.query(shapely.points(P), predicate='dwithin', distance=2.4)):
            if i == k: continue
            u = T[i]*(1 if side else -1); w = A[k]-P[i]; c = u[0]*T[k][1]-u[1]*T[k][0]
            if abs(c) < .26:                                       # one after the other: meet half way
                e = min((A[k], B[k]), key=lambda x: np.hypot(*(x-P[i]))); d = e-P[i]
                if np.hypot(*d) < 2.4 and abs(d@[-u[1], u[0]]) < .6: x = (e+P[i])/2
                else: continue
            else:
                s, r = (w[0]*T[k][1]-w[1]*T[k][0])/c, (w[0]*u[1]-w[1]*u[0])/c; x = P[i]+u*s
                if not (-min(2.2, ln[i]*.4) < s < 2.4 and -2.4 < r < ln[k]+2.4): continue
            m = np.hypot(*(x-P[i]))
            if m < best[side, i]: best[side, i] = m; E[side][i] = x
    return E
def noded(S):
    """Segments (k, 2, 2) cut where they cross or touch; millimetre coordinates."""
    if not len(S): return S
    p = shapely.get_parts(shapely.union_all(shapely.linestrings(S), grid_size=.001)); c, i = shapely.get_coordinates(p, return_index=True); k = i[1:] == i[:-1]; S = np.stack([c[:-1][k], c[1:][k]], 1); return S[np.hypot(*(S[:, 1]-S[:, 0]).T) > .01]
def ends(S):
    """-> node number of each end, node places, how many stretches each has."""
    key, inv = np.unique(np.round(S.reshape(-1, 2)*1000).astype('i8'), axis=0, return_inverse=True); inv = inv.reshape(-1, 2); return inv, key/1000, np.bincount(inv.ravel(), minlength=len(key))
def loose(S):
    """Loose ends stop on a line of the terrain grid, so no triangle has a wall ending inside it."""
    for _ in range(3):                                             # stubs left over at a crossing
        I, P, n = ends(S); one = n[I] == 1; k = (np.hypot(*(S[:, 1]-S[:, 0]).T) < 1.2) & (one.sum(1) == 1)
        if not k.any(): break
        S = S[~k]
    I, P, n = ends(S); S = S.copy()
    for k, e in zip(*np.nonzero(n[I] == 1)):
        p, q = S[k, e], S[k, 1-e]; L = np.hypot(*(p-q)); u = (p-q)/L; best = None
        for ax in (0, 1):
            if abs(u[ax]) < .05: continue
            for g in (np.floor(p[ax]/STEP), np.floor(p[ax]/STEP)+1):
                s = (g*STEP-p[ax])/u[ax]
                if s > -L+.6 and (best is None or abs(s) < abs(best[0])): x = p+u*s; x[ax] = g*STEP; best = (s, x)
        if best: S[k, e] = best[1]
    return S
def heights(S, P, z, ground, told=None):
    """-> l0, l1, r0, r1, agreeing round every meeting point. P, z: ground points; ground(q): the smooth ground, where a side has no points. told: what the finder measured
    (n, left and right, both ends; NaN = nothing): a wall may have been moved up to a metre off the real step, on to a lot line or the edge of a road, and the points between belong to the other side."""
    n = len(S); told = np.full((n, 2, 2), np.nan) if told is None else told; wide = np.clip(.45*np.abs(told[:, 0].mean(1)-told[:, 1].mean(1)), .15, .4); a, d = S[:, 0], S[:, 1]-S[:, 0]; ln = np.hypot(*d.T); t = d/ln[:, None]; nn = np.c_[-t[:, 1], t[:, 0]]; lines = shapely.linestrings(S); V = np.zeros((2, n, 2))      # side, stretch, end
    k = np.flatnonzero(near(P, lines)); q, i = shapely.STRtree(lines).query_nearest(shapely.points(P[k]), max_distance=1.4, all_matches=False); q = k[q]; o = P[q]-a[i]; s = (o*t[i]).sum(1)/ln[i]-.5; v = (o*nn[i]).sum(1); h = z[q]
    for side, m in enumerate((v > .1, v < -.1)):
        tell = told[:, side]; own = np.abs(h-tell[i, 0]-(tell[i, 1]-tell[i, 0])*(s+.5)); m = m & ~(own > wide[i]); ok = m.copy()
        for _ in range(3):                                          # straight line along the stretch, held level where points are few
            w = np.where(ok, np.exp(-np.abs(v)/.6), 0); f = lambda x: np.bincount(i, w*x, n); W = f(np.ones(len(h))); g = np.maximum(W, 1e-9); ms, mh = f(s)/g, f(h)/g; L = ln[i]
            b = f((s-ms[i])*(h-mh[i]))/(f((s-ms[i])**2)+.6/ln**2*1.); b = np.clip(b, -.5*ln, .5*ln); ok = m & (np.abs(h-mh[i]-b[i]*(s-ms[i])) < .3)
        mid = S.mean(1)+nn*(1.1 if side == 0 else -1.1); far = ground(mid); far = np.where(np.isnan(tell[:, 0]), far, tell.mean(1)); lone = W < .7; mh = np.where(lone, far, mh-b*ms); b = np.where(lone, 0, b); V[side] = np.c_[mh-b/2, mh+b/2]
    # the two stretches either side of each gap between walls see the same yard: one height
    I, _, _ = ends(S); H = np.r_[np.c_[I[:, 0], np.arctan2(d[:, 1], d[:, 0])], np.c_[I[:, 1], np.arctan2(-d[:, 1], -d[:, 0])]]; left, right = np.r_[V[0][:, 0], V[1][:, 1]], np.r_[V[1][:, 0], V[0][:, 1]]
    o = np.lexsort((H[:, 1], H[:, 0])); g = H[o, 0]; first = np.r_[True, g[1:] != g[:-1]]; start = np.maximum.accumulate(np.where(first, np.arange(len(o)), 0)); last = np.r_[first[1:], True]; nxt = np.where(last, start, np.arange(len(o))+1)
    m = (left[o]+right[o[nxt]])/2; left[o] = m; right[o[nxt]] = m; return np.c_[left[:n], right[n:], right[:n], left[n:]]
def near(P, lines, r=3.):
    """Quick first choice: points within a few metres of any line."""
    q = shapely.get_coordinates(shapely.segmentize(lines, 1.5)); lo = q.min(0)-2*r; hi = np.ceil((q.max(0)-lo+2*r)/r).astype(int)+1; M = np.zeros(hi, bool); c = ((q-lo)/r).astype(int)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): M[tuple((c+[i, j]).T)] = True
    c = np.floor((P-lo)/r).astype(int); ok = ((c >= 0) & (c < hi)).all(1); c = c.clip(0, hi-1); return ok & M[tuple(c.T)]
def beside(S, V, q, reach):
    """Ground height at points near a wall, on their own side of it, and the distance; NaN beyond reach."""
    z, dist = np.full(len(q), np.nan), np.full(len(q), np.inf)
    if not len(S): return z, dist
    k = np.flatnonzero(near(q, shapely.linestrings(S), max(reach, 2.)))
    (p, i), D = shapely.STRtree(shapely.linestrings(S)).query_nearest(shapely.points(q[k]), max_distance=reach, all_matches=True, return_distance=True); p = k[p]; a, d = S[i, 0], S[i, 1]-S[i, 0]; ln = np.hypot(*d.T); t = d/ln[:, None]; o = q[p]-a
    s = np.clip((o*t).sum(1)/ln, 0, 1); left = t[:, 0]*o[:, 1]-t[:, 1]*o[:, 0] > 0; h = np.where(left, V[i, 0]+(V[i, 1]-V[i, 0])*s, V[i, 2]+(V[i, 3]-V[i, 2])*s)
    # nearest to a meeting point of several: the stretch that points most nearly at it decides
    e = np.where((s > 0)[:, None], S[i, 1], a); w = q[p]-e; aim = np.where((s <= 0) | (s >= 1), (w*np.where((s > 0)[:, None], -t, t)).sum(1), 1e9); r = np.lexsort((aim, p)); z[p[r]] = h[r]; dist[p[r]] = D[r]; return z, dist
def cells(S, V, H):
    """The grid cells walls run through -> triangles (k, 3, 3) with heights, and the cell (row, column) of each. H: node heights; loose ends take theirs from it."""
    I, _, n = ends(S); one = n[I] == 1; N = len(H)-1
    def onto(p):                                                    # height of a grid line at p
        u = p/STEP; j, i = np.floor(u+1e-6).astype(int).clip(0, N-1); f, g = u-[j, i]; return H[i, j]*(1-f)*(1-g)+H[i, j+1]*f*(1-g)+H[i+1, j]*(1-f)*g+H[i+1, j+1]*f*g
    V = V.copy()
    for k, e in zip(*np.nonzero(one)): V[k, e] = V[k, 2+e] = onto(S[k, e])
    per = {}
    for (a, b), (l0, l1, r0, r1) in zip(S, V):
        d = b-a; ts = [0., 1.]; put = {}
        for ax in (0, 1):
            if abs(d[ax]) < 1e-9: continue
            lo, hi = sorted((a[ax], b[ax]))
            for g in range(int(np.ceil(lo/STEP-1e-7)), int(np.floor(hi/STEP+1e-7))+1):
                t = min(max((g*STEP-a[ax])/d[ax], 0.), 1.); ts.append(t); put.setdefault(round(t, 7), {})[ax] = g*STEP
        ts = sorted(set(round(t, 7) for t in ts)); pts = []
        for t in ts:
            p = a+d*t
            for ax, x in put.get(t, {}).items(): p[ax] = x
            pts.append((round(p[0], 4), round(p[1], 4)))
        for t, u, p, q in zip(ts, ts[1:], pts, pts[1:]):
            if p == q: continue
            c = (int(np.floor((p[1]+q[1])/2/STEP)), int(np.floor((p[0]+q[0])/2/STEP))); per.setdefault(c, []).append((p, q, l0+(l1-l0)*t, l0+(l1-l0)*u, r0+(r1-r0)*t, r0+(r1-r0)*u))
    F, Z, C = [], [], []
    for (i, j), pc in per.items():
        if not (0 <= i < N and 0 <= j < N): continue
        x0, y0, x1, y1 = j*STEP, i*STEP, (j+1)*STEP, (i+1)*STEP; corner = {(x0, y0): H[i, j], (x1, y0): H[i, j+1], (x1, y1): H[i+1, j+1], (x0, y1): H[i+1, j]}; ring = [(0, (x0, y0)), (1, (x1, y0)), (2, (x1, y1)), (3, (x0, y1))]; edge = {}
        for p, q, l0, l1, r0, r1 in pc:
            edge[p, q], edge[q, p] = (l0, l1), (r1, r0)
            for x, y in (p, q):
                if (x, y) in corner: continue
                if y == y0: ring.append(((x-x0)/STEP, (x, y)))
                elif x == x1: ring.append((1+(y-y0)/STEP, (x, y)))
                elif y == y1: ring.append((2+(x1-x)/STEP, (x, y)))
                elif x == x0: ring.append((3+(y1-y)/STEP, (x, y)))
        ring = [p for _, p in sorted(set(ring))]; lines = [shapely.LineString(s) for s in zip(ring, ring[1:]+ring[:1])]+[shapely.LineString(s[:2]) for s in pc]
        for f in shapely.get_parts(shapely.polygonize([shapely.union_all(lines, grid_size=1e-4)] if len(pc) > 1 else lines)):
            c = [tuple(np.round(p, 4)) for p in shapely.get_coordinates(f.exterior)[:-1]]
            if not f.exterior.is_ccw: c = c[::-1]
            m = len(c); z = {}
            for k, p in enumerate(c):
                h = [edge[p, c[(k+1) % m]][0]] if (p, c[(k+1) % m]) in edge else []
                if (c[k-1], p) in edge: h.append(edge[c[k-1], p][1])
                z[p] = sum(h)/len(h) if h else corner[p] if p in corner else onto(np.array(p))
            F.append(shapely.Polygon(c)); Z.append(z); C.append((i, j))
    if not F: return np.zeros((0, 3, 3)), np.zeros((0, 2), int), V
    T, k = shapely.get_parts(shapely.constrained_delaunay_triangles(np.array(F, object)), return_index=True); c = shapely.get_coordinates(T).reshape(-1, 4, 2)[:, :3]; a, b = c[:, 1]-c[:, 0], c[:, 2]-c[:, 0]; w = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]; c[w < 0] = c[w < 0][:, ::-1]
    ok = np.abs(w) > 1e-5; T = np.array([[(x, y, Z[f].get((round(x, 4), round(y, 4)), np.nan)) for x, y in t] for t, f in zip(c[ok].tolist(), k[ok])]).reshape(-1, 3, 3); return T, np.array(C)[k[ok]], V
