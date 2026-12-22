"""Flat-roofed and tall buildings: podium, tower, rooftop box, each a level roof over a clean outline. In the building's own frame, like house.py."""
import numpy as np, shapely
from scipy import ndimage as ndi
from skimage.measure import find_contours
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from pipeline.buildings.house import Part, CAP
from pipeline.buildings.shape import tidy, polys, biggest, lines_of
Q = .5

APART, LEAST, TOL, FIT, JOG = 1.8, 20., .8, .88, .35     # metres between two levels; area of the smallest thing on a roof; how far a free outline may stray from the scan; how much of it a squared one must share; jogs beside a wall below that go
def grid(O, P):
    """-> (roof heights on a Q metre grid, nan outside; the grid's corner)"""
    x0, y0, x1, y1 = O.bounds; x0, y0 = x0-2*Q, y0-2*Q; n, m = int((x1-x0)/Q)+3, int((y1-y0)/Q)+3; u, v, z, w = P[P[:, 3] > .4].T if (P[:, 3] > .4).any() else P.T; shapely.prepare(O)
    i, j = np.clip(((u-x0)/Q).astype(int), 0, n-1), np.clip(((v-y0)/Q).astype(int), 0, m-1); T = np.full((n, m), -np.inf); np.maximum.at(T, (i, j), z); seen = np.isfinite(T)
    U, V = np.meshgrid(x0+(np.arange(n)+.5)*Q, y0+(np.arange(m)+.5)*Q, indexing='ij'); inn = shapely.contains_xy(O, U, V); d, ix = ndi.distance_transform_edt(~seen, return_indices=True); T = T[tuple(ix)]
    T = np.where(inn, T, np.nan)                                                             # medians over 1.5 m take out masts and pinholes
    S = np.stack([np.roll(np.roll(np.pad(T, 1, constant_values=np.nan), a, 0), b, 1)[1:-1, 1:-1] for a in (-1, 0, 1) for b in (-1, 0, 1)])
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings(): warnings.simplefilter('ignore'); M = np.nanmedian(S, 0)
    return np.where(inn, M, np.nan), (x0, y0), seen & inn

def plateaus(T, small=16.):
    """Level areas: neighbours less than 0.6 m apart belong together. -> heights per cell, one per plateau"""
    inn = np.isfinite(T); n = T.size; idx = np.arange(n).reshape(T.shape); from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    a, b = [], []
    for A, B, x, y in ((T[:-1], T[1:], idx[:-1], idx[1:]), (T[:, :-1], T[:, 1:], idx[:, :-1], idx[:, 1:])): k = np.abs(A-B) < .6; a.append(x[k]); b.append(y[k])
    a, b = np.concatenate(a), np.concatenate(b); lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)[1].reshape(T.shape); lab = np.where(inn, lab, -1)
    ids, inv, cnt = np.unique(lab[inn], return_inverse=True, return_counts=True); z = T[inn]; o = np.lexsort((z, inv)); st = np.cumsum(cnt)-cnt; med = z[o][st+cnt//2]; big = cnt*Q*Q >= small; H = np.full(T.shape, np.nan); H[inn] = np.where(big, med, np.nan)[inv]
    if not big.any(): H[inn] = np.median(z); return H
    d, ix = ndi.distance_transform_edt(np.isnan(H), return_indices=True); near = H[tuple(ix)]; H = np.where(inn & np.isnan(H), near, H)           # crumbs join the plateau next to them
    return np.where(inn, H, np.nan)

def levels(H, apart, least=16.):
    """Few heights that stand for them all, `apart` metres from each other: [(height, area)], low to high."""
    z, c = np.unique(np.round(H[np.isfinite(H)], 2), return_counts=True); out = []
    for k in np.argsort(-c):
        if c[k]*Q*Q < least and out: break
        if all(abs(z[k]-t) >= apart for t in out): out.append(float(z[k]))
    return sorted(out)

def snap(q, O, reach=1.1):
    """Walls of an upper part that stand almost over a wall below move onto it."""
    a, b, d, l = lines_of(q); A, B, D, L = lines_of(O); n = np.c_[d[:, 1], -d[:, 0]]; off = (n*a).sum(1); n = n.copy()
    for k in range(len(a)):
        f = np.flatnonzero((D@d[k] > .97) & (L > 1))
        if l[k] < 1 or not len(f): continue
        t0, t1 = (A[f]-a[k])@d[k], (B[f]-a[k])@d[k]; lap = np.minimum(t1, l[k])-np.maximum(t0, 0); gap = np.abs(((a[k]+b[k])/2-A[f])@np.array([1, 0])*D[f, 1]-((a[k]+b[k])/2-A[f])@np.array([0, 1])*D[f, 0]); ok = np.flatnonzero((lap > .5*l[k]) & (gap < reach))
        if len(ok): m = f[ok[gap[ok].argmin()]]; n[k] = [D[m, 1], -D[m, 0]]; off[k] = n[k]@A[m]
    P = []
    for k in range(len(a)): x = n[k-1, 0]*n[k, 1]-n[k-1, 1]*n[k, 0]; P.append(a[k] if abs(x) < .1 else [(off[k-1]*n[k, 1]-off[k]*n[k-1, 1])/x, (n[k-1, 0]*off[k]-n[k, 0]*off[k-1])/x])
    r = Polygon(P, q.interiors); return r if r.is_valid and .75 < r.area/q.area < 1.3 else q

def outline(m, at, below, known=(), least=12.):
    """Cells -> clean outlines inside `below`. known: outlines from a map, used where one matches."""
    out = []; f = ndi.gaussian_filter(np.pad(m, 2).astype(float), .8); rings = [c for c in find_contours(f, .5) if len(c) > 6]; g = [Polygon((c-2+.5)*Q+at) for c in rings]; g = [p.buffer(0) for p in g]
    area = None
    for p in sorted((p for p in g if not p.is_empty), key=lambda p: -p.area): area = p if area is None else area.symmetric_difference(p)
    for p in polys(area) if area is not None else []:
        if p.area < least: continue
        hit = max(known, key=lambda k: k.intersection(p).area/k.union(p).area, default=None)
        if hit is not None and hit.intersection(p).area/hit.union(p).area > .82: q = hit
        else:
            like = lambda t: t.intersection(p).area/t.union(p).area; r = max(1.4, min(.09*p.area**.5, 2.4)); q = None
            for a, r_ in ((0., r), (None, r), (0., 1.2), (None, 1.)):
                t = tidy(p, a, r_)
                if like(t) > FIT: q = t; break
            if q is None: q = p.simplify(TOL)
        q = snap(orient(q, 1.), below); q = q.intersection(below)
        for r in polys(q.buffer(-.5, join_style='mitre').buffer(.5, join_style='mitre').intersection(below)):
            if r.area < .8*least: continue
            t = shapely.snap(r.simplify(JOG), below, 2*JOG) if JOG else r; t = biggest(t.intersection(below)) if t.is_valid else r
            out.append(orient((t if abs(t.area-r.area) < .06*r.area else r).simplify(.05), 1.))
    return out

def fit(O, P, known=()):
    """-> (parts, mean error): the outline at its lowest level, and on it everything that rises above."""
    T, at, seen = grid(O, P); H = plateaus(T)
    if not np.isfinite(H).any(): return [], np.inf
    least = max(LEAST, .004*O.area); lv = levels(H, APART, least+4); box = lambda g: (g.bounds[0], g.bounds[2], g.bounds[1], g.bounds[3]); parts = [Part(box(O), np.array([[lv[0], 0, 0]]), poly=O)]; tier = [O]; H = np.where(np.isfinite(H), H, -np.inf); prev = lv[0]
    for z in lv[1:]:
        m = H > (z+prev)/2; now = []
        for b in tier:
            up = outline(m, at, b, known, least)
            if len(up) == 1 and up[0].area > .93*b.area: next(p for p in parts if p.poly is b).planes[0, 0] = z; now.append(b); continue      # all of it is higher
            for q in up: now.append(q); parts.append(Part(box(q), np.array([[z, 0, 0]]), poly=q))
        if now: tier = now; prev = z
    # each level lies where most of what it covers lies
    for k, p in enumerate(parts):
        own = shapely.contains_xy(p.poly, P[:, 0], P[:, 1]) & (P[:, 3] > .4)
        for q in parts[k+1:]: own &= ~shapely.contains_xy(q.poly, P[:, 0], P[:, 1])
        z = P[own, 2]; c = p.planes[0, 0]; z = z[np.abs(z-c) < 1.]
        if len(z) > 8: p.planes[0, 0] = float(np.median(z))
    return parts, error(parts, P)

def huts(O, parts, P, high, most=6):
    """Lift rooms and plant on a flat roof that the levels have missed: boxes along the building's axes, at least 10 m2 and 1.4 m high. high: no tree reaches up there, so doubtful points count where they are level. -> parts with them"""
    from pipeline.buildings.house import height
    sure = grid(O, P)[2]; T, at, seen = grid(O, np.c_[P[:, :3], np.ones(len(P))]) if high else grid(O, P); i, j = np.nonzero(np.isfinite(T)); u, v = at[0]+(i+.5)*Q, at[1]+(j+.5)*Q; up = np.zeros(T.shape); up[i, j] = T[i, j]-height(parts, u, v); m = ndi.binary_opening((up > 1.4) & (up < 14), np.ones((4, 4))); lab, n = ndi.label(m); new = []
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        c = lab[sl] == k; z = T[sl][c]; a = c.sum()*Q*Q
        if a < 10 or (seen[sl] & c).sum() < .3*c.sum() or np.percentile(z, 75)-np.percentile(z, 25) > (.8 if (sure[sl] & c).sum() < .3*c.sum() else 3 if a > 24 else 1.6): continue            # crumbs, guesses, treetops
        x, y = c.any(1).nonzero()[0], c.any(0).nonzero()[0]; w = [np.array([c[t].sum() for t in x])*Q, np.array([c[:, t].sum() for t in y])*Q]; x, y = x[w[0] > .4*np.median(w[0])], y[w[1] > .4*np.median(w[1])]
        b = shapely.box(at[0]+(sl[0].start+x[0])*Q, at[1]+(sl[1].start+y[0])*Q, at[0]+(sl[0].start+x[-1]+1)*Q, at[1]+(sl[1].start+y[-1]+1)*Q)
        if a < .55*b.area: B = outline(lab == k, at, O, (), 30.) if a > 40 else []            # an upper floor that is no box
        else: B = polys(snap(orient(b, 1.), O).intersection(O)) if min(b.bounds[2]-b.bounds[0], b.bounds[3]-b.bounds[1]) > 2.2 else []
        for b in B:
            if b.area > 9: new.append(Part((b.bounds[0], b.bounds[2], b.bounds[1], b.bounds[3]), np.array([[float(np.percentile(z, 60)), 0, 0]]), poly=orient(b, 1.)))
    return parts+sorted(new, key=lambda p: -p.poly.area)[:most]

def error(parts, P):
    from pipeline.buildings.house import height
    r = np.abs(P[:, 2]-height(parts, P[:, 0], P[:, 1])); return float((P[:, 3]*np.minimum(r, CAP)).sum()/max(P[:, 3].sum(), 1e-9))
