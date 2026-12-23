"""Low walls in the laser scan: lines where the ground jumps by 0.35 m or more within half a metre. Lot lines and mapped walls say where to look first (most
of the city's walls stand on a lot line), then the scan is searched freely. -> data/work/retaining/SRC.parquet: geometry (a straight stretch, the low side on
its right), bottom and top (ground at its start and end, below and above), height, kind, lot (True: found along a lot line),
edge (True: stands on the edge of a carriageway, as the loading docks of Yaletown do).
usage: python -m pipeline.retaining.find SRC"""
import sys, time, numpy as np, shapely, geopandas as gpd
from scipy.ndimage import binary_dilation, distance_transform_edt, label
from pipeline.common.grid import WORK, SRC, CRS, parse
from pipeline.common.parcels import parcels
from pipeline.common.scan import read
OUT = WORK/'retaining'
R, W, M = 2.6, .2, 26            # how far from a candidate line to look, bin width, bins
DS, LOW, KEEP = 2., .33, .22     # bins along a line; a wall starts at LOW and goes on while the jump stays over KEEP
def vec(name, box, col='geometry'):
    f = WORK/'vec'/f'{name}.parquet'
    if not f.exists(): return gpd.GeoDataFrame(geometry=[], crs=CRS)
    g = gpd.read_parquet(f); return g[g.intersects(box)]
def pieces(lines, least=2.5):
    """Straight pieces (a, b) of lines."""
    c, i = shapely.get_coordinates(shapely.simplify(shapely.get_parts(lines), .12), return_index=True); k = i[1:] == i[:-1]
    a, b = c[:-1][k], c[1:][k]; k = np.hypot(*(b-a).T) > least; return a[k], b[k]
def along(P, z, A, B):
    """For every candidate piece: ground heights gathered in bins along it and across it, and the points themselves."""
    ln = np.hypot(*(B-A).T); T = (B-A)/ln[:, None]; N = np.c_[-T[:, 1], T[:, 0]]
    lo = np.minimum(A, B).min(0)-R-3; q = shapely.get_coordinates(shapely.segmentize(shapely.linestrings(np.stack([A, B], 1)), 1.5)); hi = np.ceil((q.max(0)-lo+R+3)/3).astype(int)+1; near = np.zeros(hi, bool)
    near[tuple(((q-lo)/3).astype(int).T)] = True; near = binary_dilation(near, np.ones((3, 3))); c = np.floor((P-lo)/3).astype(int); k = np.flatnonzero(((c >= 0) & (c < hi)).all(1)); k = k[near[tuple(c[k].T)]]; P, z = P[k], z[k]      # only the points that can matter
    tree = shapely.STRtree(shapely.linestrings(np.stack([A, B], 1))); ip, g = tree.query(shapely.points(P), predicate='dwithin', distance=R)
    V = P[ip]-A[g]; s, d, z = (V*T[g]).sum(1), (V*N[g]).sum(1), z[ip]; k = (s >= 0) & (s < ln[g]) & (np.abs(d) < R); g, s, d, z = g[k], s[k], d[k], z[k]
    nb = np.maximum(1, np.round(ln/DS).astype(int)); off = np.r_[0, np.cumsum(nb)]; sb = off[g]+np.minimum((s/ln[g]*nb[g]).astype(int), nb[g]-1); db = np.minimum(((d+R)/W).astype(int), M-1)
    n = np.bincount(sb*M+db, minlength=off[-1]*M).reshape(-1, M).astype(float); t = np.bincount(sb*M+db, z, off[-1]*M).reshape(-1, M)
    o = np.argsort(sb, kind='stable'); return dict(ln=ln, T=T, N=N, off=off, n=n, t=t, s=s[o], d=d[o], z=z[o], start=np.searchsorted(sb[o], np.arange(off[-1]+1)))
KS = np.arange(3, M-2)           # where the jump may be: between bins
def jumps(q):
    """Height jump at every place along (3 bins smoothed) and across, less what the slope on either side explains; NaN where there are too few points."""
    seg = np.repeat(np.arange(len(q['off'])-1), np.diff(q['off'])); same = lambda k: np.r_[np.zeros(k, bool), seg[k:] == seg[:-k]] if k > 0 else np.r_[seg[:k] == seg[-k:], np.zeros(-k, bool)]
    roll = lambda a: a+np.where(same(1)[:, None], np.roll(a, 1, 0), 0)+np.where(same(-1)[:, None], np.roll(a, -1, 0), 0)
    n, t = roll(q['n']), roll(q['t']); cn, ct = (np.c_[np.zeros(len(a)), np.cumsum(a, 1)] for a in (n, t))
    def win(a, b):
        lo, hi = np.clip(KS+a, 0, M), np.clip(KS+b, 0, M); m = cn[:, hi]-cn[:, lo]; return np.where(m >= 2, (ct[:, hi]-ct[:, lo])/np.maximum(m, 1), np.nan)
    l, r, l2, r2 = win(-3, 0), win(0, 3), win(-7, -3), win(3, 7)         # 0.6 m right by the wall, then 0.8 m beyond
    bank = np.nan_to_num((l-l2)/.7)+np.nan_to_num((r2-r)/.7); j = r-l-.6*np.clip(bank/2, -.8, .8)
    thin = np.isnan(j); wide = win(0, 7)-win(-7, 0); j = np.where(thin, wide*np.where(np.abs(wide) > .6, 1, .6), j)       # few points close by (hedge, shade of a wall): 1.4 m each side
    far = r2-l2; bump = np.isfinite(far) & ~((np.sign(far) == np.sign(j)) & (np.abs(far) > .55*np.abs(j))); j[bump] = 0     # up and down again is a hedge or a kerb, not a wall
    return j, l, r
def runs(j):
    """Stretches of one piece where the jump holds: (first bin, last bin, place across, sign)."""
    out = []; v = np.nan_to_num(j)
    while True:
        i, k = np.unravel_index(np.abs(v).argmax(), v.shape); top = v[i, k]
        if abs(top) < LOW: return out
        s = np.sign(top); near = (s*v[:, max(k-2, 0):k+3]).max(1); ends = []
        for step in (-1, 1):
            e = i; miss = 0; q = i+step
            while 0 <= q < len(v):
                if near[q] > KEEP: e, miss = q, 0
                elif np.isnan(j[q, max(k-2, 0):k+3]).all() and miss < 4: miss += 1       # nothing known there: go on
                else: break
                q += step
            ends.append(e)
        a, b = ends; v[max(a-1, 0):b+2] = 0
        if (b-a+1)*DS >= 3 or (len(j) <= 2 and b-a+1 == len(j)): out.append((a, b, KS[k], s))
def fit(q, i, run):
    """Exact place across, how wide the rise is, and the ground on both sides every 2.5 m or less -> dict in map metres."""
    a, b, k, s = run; o = q['off'][i]; w = slice(q['start'][o+a], q['start'][o+b+1]); S, D, Z = q['s'][w], q['d'][w], q['z'][w]; d0 = k*W-R; L = q['ln'][i]; ds = L/(q['off'][i+1]-o)
    for _ in range(2):           # heights beside it, then the place that best splits the points, once more
        c = np.unique(np.r_[np.arange(a, b+1)*ds+ds/2]); x = D-d0; side = {}
        for sgn in (-1, 1):
            k = (sgn*x > .1) & (sgn*x < 2.2); h = np.full(len(c), np.nan)
            for m, u in enumerate(c):
                e = k & (np.abs(S-u) < 1.6*ds); f = e & (sgn*x < 1.); e = f if f.sum() > 1 else e
                if e.sum() >= 2: h[m] = np.median(Z[e])
            g = np.isfinite(h)
            if not g.any(): return None
            side[sgn] = np.interp(c, c[g], h[g])
        lo, hi = side[-s], side[s]; near = np.abs(x) < (.8 if min((np.abs(x+.4) < .4).sum(), (np.abs(x-.4) < .4).sum()) > 2 else 1.8); y = np.clip((Z[near]-np.interp(S[near], c, lo))/np.maximum(np.interp(S[near], c, hi-lo), .15), 0, 1); u = s*D[near]
        if len(u) < 4: break
        r = np.argsort(u); u, y = u[r], y[r]; cost = np.r_[0, np.cumsum(y)]+np.r_[np.cumsum((1-y)[::-1])[::-1], 0]; m = int(cost.argmin())
        d0 = s*float((u[max(m-1, 0)]+u[min(m, len(u)-1)])/2)
    if np.median(hi-lo) < LOW*.85: return None
    out = (np.abs(x) > .5) & (np.abs(x) < 2.4); g = [np.polyfit(D[e], Z[e]-np.interp(S[e], c, h), 1)[0]*s if e.sum() > 5 else 0 for e, h in ((out & (s*x < 0), lo), (out & (s*x > 0), hi))]
    if min(g) > .3 or max(g) > .7: return None                       # the middle of a bank or of a flight of steps
    y1 = np.clip(np.polyfit(u, y, 1)[0], .01, 9) if len(u) > 5 and np.ptp(u) > .3 else 1
    t = np.r_[a*ds, c, (b+1)*ds]; f = lambda h: np.interp(t, c, np.convolve(np.pad(h, 1, 'edge'), [.25, .5, .25], 'valid'))
    return dict(t=t, d=d0, lo=f(lo), hi=f(hi), sign=s, soft=float(((y > .25) & (y < .75)).mean()) if len(y) else 0.)
def search(P, z, A, B):
    """Walls near the candidate pieces -> list of (points (n, 2), low, high), low side on the right."""
    if not len(A): return []
    q = along(P, z, A, B); j, _, _ = jumps(q); best = np.nan_to_num(np.abs(j)).max(1); out = []
    for i in np.unique(np.searchsorted(q['off'], np.flatnonzero(best >= LOW), 'right')-1):
        for run in runs(j[q['off'][i]:q['off'][i+1]]):
            f = fit(q, i, run)
            if f is None: continue
            p = A[i]+np.outer(f['t'], q['T'][i])+q['N'][i]*f['d']; w = (p, f['lo'], f['hi'])
            out.append(w if f['sign'] > 0 else tuple(v[::-1] for v in w))
    return out
def trace(P, z, e0, n0, taken):
    """Straight pieces along jumps the known lines didn't lead to: an edge finder on a 0.5 m grid. taken: where walls are known already."""
    r, N = .5, SRC*2; i, j = ((P[:, 1]-n0)/r).astype(int), ((P[:, 0]-e0)/r).astype(int); k = (i >= 0) & (j >= 0) & (i < N) & (j < N); c = i[k]*N+j[k]
    n = np.bincount(c, minlength=N*N); g = (np.bincount(c, z[k], N*N)/np.maximum(n, 1)); n = (n > 0).astype('f4'); pad = 6
    G, H = (np.pad(a.reshape(N, N).astype('f4'), pad) for a in (g*n, n)); w = N+2*pad; have = H > 0; top = np.where(have, G, -1e9); low = np.where(have, G, 1e9)
    for ax in (0, 1, 0, 1):                                          # 2.5 m across: a wall hides the ground at its foot
        top, low = np.maximum(np.maximum(np.roll(top, 1, ax), top), np.roll(top, -1, ax)), np.minimum(np.minimum(np.roll(low, 1, ax), low), np.roll(low, -1, ax))
    near = (top-low > LOW+.05) & (top > -1e8); near[:pad] = near[-pad:] = False; near[:, :pad] = near[:, -pad:] = False; near[pad:-pad, pad:-pad] &= ~taken; q = np.flatnonzero(near)
    if not len(q): return np.zeros((0, 2)), np.zeros((0, 2))
    G, H = G.ravel(), H.ravel(); best, turn = np.zeros(len(q), 'f4'), np.zeros(len(q), 'i1'); A = np.arange(12)*np.pi/12
    for m, a in enumerate(A):                                        # a = direction of the wall; 3.5 m of it, 1.5 m on each side
        t, o = np.array([np.sin(a), np.cos(a)]), np.array([np.cos(a), -np.sin(a)])       # (row, column)
        def side(sgn, reach):
            D = np.array([np.round(t*s+sgn*o*u).astype(int) for s in np.arange(-3, 3.1) for u in reach]); D = np.unique(D[:, 0]*w+D[:, 1])
            h, v = np.zeros(len(q), 'f4'), np.zeros(len(q), 'f4')
            for d in D: h += H[q+d]; v += G[q+d]
            return np.where(h > 2, v/np.maximum(h, 1), np.nan)
        l, u, l2, u2 = side(-1, (1, 2, 3)), side(1, (1, 2, 3)), side(-1, (4, 5)), side(1, (4, 5)); s = u-l-.9*np.clip((np.nan_to_num((u2-u))+np.nan_to_num((l-l2)))/2, -.8, .8)
        s = np.nan_to_num(np.where(np.isfinite(u2-l2) & (np.sign(u2-l2)*s < .55*np.abs(s)*np.minimum(1, np.abs(s)/np.maximum(np.abs(u2-l2), .01))), 0, s)); k = np.abs(s) > np.abs(best); best[k] = s[k]; turn[k] = m
    S = np.zeros(w*w, 'f4'); S[q] = np.abs(best); keep = S[q] > LOW+.04; o = np.round(np.c_[np.cos(A), -np.sin(A)]*1.2).astype(int); o = (o[:, 0]*w+o[:, 1])[turn]
    keep &= (S[q] >= S[q+o]*.999) & (S[q] >= S[q-o]*.999)
    E = np.zeros(w*w, bool); E[q[keep]] = True; L, m = label(binary_dilation(E.reshape(w, w), np.ones((2, 2))), np.ones((3, 3))); L = L.ravel()[q[keep]]; X = np.c_[q[keep] % w, q[keep]//w]-pad+.5; o = np.argsort(L, kind='stable'); out = []
    def cut(x, deep=0):                                              # a run of cells -> chords no more than 0.3 m off it
        if len(x) < 5: return
        c = x.mean(0); v = np.linalg.svd(x-c, full_matrices=False)[2][0]; v = v*(1 if tuple(v.round(6)) > (0, 0) else -1); s = (x-c)@v; d = np.abs((x-c)@[-v[1], v[0]])*r; long = np.ptp(s)*r
        if long < 2.5: return
        if np.percentile(d, 85) > .4 and deep < 5: m = np.median(s) if deep else (s.min()+s.max())/2; cut(x[s <= m], deep+1); cut(x[s > m], deep+1); return
        if len(x) >= .7*long/r: out.append((c+v*s.min(), c+v*s.max()))
    for x in np.split(X[o], np.flatnonzero(np.diff(L[o]))+1):
        if len(x) >= 5: cut(x)
    if not out: return np.zeros((0, 2)), np.zeros((0, 2))
    a, b = np.array(out).transpose(1, 0, 2)*r+[e0, n0]; return a, b
length = lambda w: float(np.hypot(*np.diff(w[0], axis=0).T).sum())
def once(walls, wide=.9):
    """Longest first; what runs along a wall already kept is dropped, or cut down to the part that doesn't."""
    out, zone, dirs, B = [], [], np.zeros((0, 2)), np.zeros((0, 4))
    for w in sorted(walls, key=lambda w: -length(w)*min(np.median(w[2]-w[1]), 1.5)):
        t = w[0][-1]-w[0][0]; t /= max(np.hypot(*t), 1e-9); lo, hi = w[0].min(0), w[0].max(0)
        k = np.flatnonzero((B[:, 0] < hi[0]) & (B[:, 2] > lo[0]) & (B[:, 1] < hi[1]) & (B[:, 3] > lo[1]) & (np.abs(dirs@t) > .8))
        for v in ([w] if not len(k) else keep(w, lambda p: ~shapely.contains_xy(shapely.union_all([zone[i] for i in k]), *p.T))):
            b = shapely.LineString(v[0]).buffer(wide); out.append(v); zone.append(b); dirs = np.r_[dirs, [t]]; B = np.r_[B, [b.bounds]]
    return out
def keep(w, good, least=2.6):
    """The parts of a wall where good(points) holds; a miss of a metre is forgiven."""
    l = np.r_[0, np.cumsum(np.hypot(*np.diff(w[0], axis=0).T))]; s = np.linspace(0, l[-1], max(int(l[-1]/.5), 2)+1); at = lambda u: np.c_[np.interp(u, l, w[0][:, 0]), np.interp(u, l, w[0][:, 1])]
    g = good(at(s)); bad = np.flatnonzero(~g); out = []
    if not len(bad): return [w]
    for q in np.split(np.arange(len(s)), np.unique(np.r_[bad, bad+1])):
        if len(q) > 1 and g[q].all() and s[q[-1]]-s[q[0]] >= least: u = np.unique(np.r_[s[q[0]], l[(l > s[q[0]]+.3) & (l < s[q[-1]]-.3)], s[q[-1]]]); out.append((at(u), np.interp(u, l, w[1]), np.interp(u, l, w[2])))
    return out
def joined(W, gap=4.):
    """Pieces that follow one another along the same edge, a few metres apart, are one wall: the gaps between them are closed. The low side is on the right of all."""
    if len(W) < 2: return W
    a, b = (np.array([w[0][k] for w in W]) for k in (0, -1)); t = b-a; t /= np.hypot(*t.T)[:, None]; more = []
    for i in range(len(W)):
        d = a-b[i]; l = np.hypot(*d.T); ok = (l > .05) & (l < gap) & (t@t[i] > .7) & (d@t[i] > -.3); ok[i] = False
        for j in np.flatnonzero(ok)[np.argsort(l[ok])][:1]:
            h = W[i][2][-1]-W[i][1][-1], W[j][2][0]-W[j][1][0]
            if min(h) > .5*max(h): more.append((np.array([b[i], a[j]]), np.array([W[i][1][-1], W[j][1][0]]), np.array([W[i][2][-1], W[j][2][0]])))
    return W+more
def linked(P, z, W, gap=10.):
    """High street edges (over 2 m) that break off and go on within a few metres, where the edge changes from the road's side to the sidewalk's: what lies between, as the points have it. -> the pieces to add"""
    T = [w for w in W if np.median(w[2]-w[1]) > 2]
    if len(T) < 2: return []
    a, b = (np.array([w[0][k] for w in T]) for k in (0, -1)); t = b-a; t /= np.hypot(*t.T)[:, None]; more = []
    for i in range(len(T)):
        d = a-b[i]; l = np.hypot(*d.T); ok = (l < gap) & (t@t[i] > .5) & (d@t[i] > .4*l); ok[i] = False
        if l[np.arange(len(T)) != i].min() < .3 or not ok.any(): continue          # it goes on
        j = np.flatnonzero(ok)[np.argmin(l[ok])]; n = np.array([d[j][1], -d[j][0]])/l[j]; mean = lambda q, r=.8: np.median(z[k]) if (k := np.hypot(*(P-q).T) < r).sum() > 1 else np.nan
        lo, hi = (np.array([np.median(T[k][m]) for k in (i, j)]) for m in (1, 2)); mid = (lo.mean()+hi.max())/2; path = [b[i]]
        for f in ((.2, .5, .8) if l[j] > 5 else (.5,)):          # the outermost place that is still up
            q = b[i]+f*d[j]; up = [o for o in np.arange(-3, 3.1, .25) if mean(q+n*o) > mid]
            if l[j] <= 6 and (not up or mean(q+n*3.4) > mid): path.append(q); continue          # a deck above, or a neighbour's wall: straight across
            if not up or mean(q+n*3.4) > mid: break
            path.append(q+n*(max(up)+.4 if l[j] > 5 else 0))
        else: path = np.array([*path, a[j]]); more += [(path[k:k+2], np.repeat(lo.min(), 2), np.repeat(hi.max(), 2)) for k in range(len(path)-1)]
    return more
def free(P, z, e0, n0, taken):
    """Walls the lot lines don't know of: trace, check with the points, then follow each one as far as it goes."""
    A, B = trace(P, z, e0, n0, taken); w = once(search(P, z, A, B)); out = []
    for again in range(2):
        a, b = (np.array([v[0][k] for v in w]).reshape(-1, 2) for k in (0, -1)); t = (b-a)/np.maximum(np.hypot(*(b-a).T), .1)[:, None]; w = once(w+search(P, z, a-t*10, b+t*10))
    return [v for v in w if length(v) >= 4 and np.median(v[2]-v[1]) > .42]
def raster(geoms, e0, n0, r=.5, pad=0):
    """True where a grid point's cell is covered; row 0 = south."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    n = int((SRC+2*pad)/r); g = [x for x in np.atleast_1d(np.asarray(geoms, object)) if x is not None and not x.is_empty]
    return np.flipud(rasterize(g, (n, n), transform=from_origin(e0-pad, n0+SRC+pad, r, r), dtype='uint8')).astype(bool) if g else np.zeros((n, n), bool)
def seawall(src):
    """3 m round the walls at the water, which pipeline/shoreworks builds, and the jetties of loose rock."""
    from pipeline.common.ground import PAD, fixed
    from pipeline.shoreworks.shore import masks, openwater, terrace, trace, walls as shore
    e0, n0 = parse(src); W = openwater(src)
    if not W.any(): return shapely.Polygon()
    T = terrace(src); L = shore(fixed(src)[0][PAD:-PAD, PAD:-PAD].astype(float), W, masks(src)[3], T)[0]; heap = [shapely.affinity.translate(p, e0, n0).buffer(4) for p in trace(T[5])]; return shapely.union_all([shapely.LineString(p+[e0, n0]).buffer(3) for p, *_ in L if len(p) > 1]+heap)
def walls(src):
    from pipeline.streets.ways import of
    e0, n0 = parse(src); inside = shapely.box(e0+3, n0+3, e0+SRC-3, n0+SRC-3); box = shapely.box(e0, n0, e0+SRC, n0+SRC); p = read(src, only=(2, 6)); k = p.classification == 2; P, z = np.c_[p.x[k], p.y[k]], p.z[k]
    if k.sum() < 1000 or (z > 1).sum() < 1000: return []
    # nothing under a roof
    i, j = (np.clip(((v[~k]-o)/.5).astype(int), 0, 2*SRC-1) for v, o in ((p.y, n0), (p.x, e0))); roof = np.bincount(i*2*SRC+j, minlength=4*SRC*SRC).reshape(2*SRC, 2*SRC) > 0; ground = np.zeros_like(roof)
    i, j = (np.clip(((v-o)/.5).astype(int), 0, 2*SRC-1) for v, o in ((P[:, 1], n0), (P[:, 0], e0))); ground[i, j] = True; from scipy.ndimage import binary_closing; roof = binary_closing(roof, np.ones((3, 3))) & ~ground
    # nor in a street; a wall found a little inside one stands on the lot line
    U, ways = shapely.union_all, of(src); lots = parcels(src).geometry.values; lots = shapely.make_valid(lots[np.isin(shapely.get_type_id(lots), (3, 6))])
    street = U([ways.closed, ways.walk, ways.lanes]); shapely.prepare(street); hard = raster([street.buffer(.1)], e0, n0)
    def ok(q): i, j = (np.clip(((q[:, a]-o)/.5).astype(int), 0, 2*SRC-1) for a, o in ((1, n0), (0, e0))); return ~roof[i, j] & ~hard[i, j]
    def place(w, street=street, most=1.6):
        a, b = w[0][0], w[0][-1]; t = (b-a)/np.hypot(*(b-a)); n = np.array([-t[1], t[0]]); s = a+np.linspace(0, 1, 9)[:, None]*(b-a)
        for d in (0, .15, -.15, .3, -.3, .5, -.5, .75, -.75, 1., -1., 1.3, -1.3, 1.6, -1.6):
            if abs(d) <= most and shapely.contains_xy(street, *(s+n*d).T).mean() < .15: return (w[0]+n*(d+np.sign(d)*.08), *w[1:])
        return w
    # a step at the edge of a carriageway: the road keeps its level up to its edge and the wall stands there
    road = ways.closed; shapely.prepare(road); kerb = shapely.intersection(shapely.boundary(road), box); rim = shapely.boundary(road).buffer(.6); shapely.prepare(rim)
    def high(w):
        """A road that ends at a drop, a bridge's or a terrace's edge: the wall goes out to its drawn edge, up to 2.6 m."""
        a, b = w[0][0], w[0][-1]; t = (b-a)/np.hypot(*(b-a)); n = np.array([t[1], -t[0]]); s = a+np.linspace(0, 1, 9)[:, None]*(b-a)
        if np.median(w[2]-w[1]) < 2 or shapely.contains_xy(road, *(s-n*1.5).T).mean() < .7 or shapely.contains_xy(road, *(s+n*3.5).T).mean() > .2: return w
        for d in np.arange(0, 2.7, .2):
            if shapely.contains_xy(road, *(s+n*d).T).mean() < .15: return (w[0]+n*(d+.08), *w[1:])
        return w
    def even(w):
        """The top of a high street edge is the road's own height a few metres in, not what the scan saw where only the drawing has road."""
        a, b = w[0][0], w[0][-1]; t = (b-a)/np.hypot(*(b-a)); n = np.array([t[1], -t[0]])
        if np.median(w[2]-w[1]) < 2: return w
        up = [np.median(z[k]) if (k := np.hypot(*(P-q+n*3.5).T) < 1.2).sum() > 2 and shapely.contains_xy(road, *(q-n*3.5)) else -99 for q in w[0]]; return w[0], w[1], np.where(np.array(up) > w[2]+.5, up, w[2])
    def dock(w):
        w = even(high(w))
        for v in keep(place(w, road, 1.), lambda q: shapely.contains_xy(rim, *q.T) & ~roof[tuple(np.clip(((q[:, a]-o)/.5).astype(int), 0, 2*SRC-1) for a, o in ((1, n0), (0, e0)))]):
            if shapely.LineString(v[0]).within(inside) and np.median(v[2]-v[1]) > .36: yield v
    docks = joined(once([v for w in search(P, z, *pieces(kerb)) for v in dock(w)]))
    # a drop at the back of a sidewalk: the paving keeps its level up to its drawn edge and the wall stands there, though the real edge may lie a step or two inside
    back = shapely.boundary(U([road, ways.walk])) or shapely.LineString(); shapely.prepare(back); line = shapely.intersection(back, box); near = back.buffer(1.2); shapely.prepare(near)
    def rim(w):
        a, b = w[0][0], w[0][-1]; t = (b-a)/np.hypot(*(b-a)); n = np.array([t[1], -t[0]]); m = (a+b)/2          # n: to the low side
        for d in np.arange(-.5, 2.8, .25):
            q = a+np.linspace(0, 1, 9)[:, None]*(b-a)+n*d
            if shapely.contains_xy(street, *(q+n*.3).T).mean() < .2: break
        else: return
        if shapely.contains_xy(ways.walk, *(q-n*.8).T).mean() < .6 or shapely.contains_xy(street, *(q+n*2).T).mean() > .3: return
        for v in keep((w[0]+n*(d+.08), *w[1:]), lambda q: shapely.contains_xy(near, *q.T)):
            if shapely.LineString(v[0]).within(inside) and np.median(v[2]-v[1]) > .6: yield v
    rims = joined(once([v for w in search(P, z, *pieces(line)) for v in rim(w)])); held = shapely.union_all([shapely.LineString(d[0]).buffer(1.) for d in docks]); shapely.prepare(held); rims = [x for v in rims for x in (keep(v, lambda q: ~shapely.contains_xy(held, *q.T)) if docks else [v])]; count = len(docks); docks = docks+rims; docks += linked(P, z, docks)
    old = vec('osm_infrastructure', box); old = old[old['class'].isin(['retaining_wall', 'wall'])].geometry.values
    L = shapely.get_parts(shapely.line_merge(U(shapely.set_precision(shapely.boundary(lots), .05)))) if len(lots) else np.zeros(0, object)
    old = shapely.intersection(np.r_[old, vec('dnv_retaining_walls', box).geometry.values], box); A, B = (np.concatenate(v) for v in zip(pieces(L), pieces(old[~shapely.is_empty(old)])))
    fix = lambda W, near=1.: [v for w in W for v in keep(place(w), ok) if shapely.LineString(v[0]).within(inside)]
    w = once(fix(search(P, z, A, B))); taken = raster(shapely.buffer([shapely.LineString(v[0]) for v in w+docks], 1.1), e0, n0) | hard | roof
    wild = vec('osm_land', box); wild = raster(wild.geometry[wild['class'].isin(['wood', 'forest', 'scrub', 'wetland', 'cliff', 'beach', 'shingle', 'bare_rock', 'rock', 'stone', 'scree'])].buffer(2).values, e0, n0)      # the banks and cliffs of a wood are no walls
    v = once(w+fix(free(P, z, e0, n0, taken | wild))); near = shapely.union_all([shapely.LineString(d[0]).buffer(1.2) for d in docks]); shapely.prepare(near); lot = [any(x[0] is y[0] for y in w) for x in v]
    out = [(*x, False, True, k >= count) for k, x in enumerate(docks)]+[(*x, l, False, False) for v_, l in zip(v, lot) for x in ([v_] if not docks else keep(v_, lambda q: ~shapely.contains_xy(near, *q.T)))]
    sea = seawall(src); shapely.prepare(sea); return out if sea.is_empty else [(*x, *w[3:]) for w in out for x in keep(w[:3], lambda q: ~shapely.contains_xy(sea, *q.T))]
KINDS = ['concrete', 'stone', 'block', 'timber']
STUFF = {'concrete - cast in place': 'concrete', 'concrete - pre fab block': 'block', 'mse': 'block', 'rock': 'stone', 'gabien': 'stone', 'wood': 'timber'}
def known(src, W):
    """What the District of North Vancouver says its walls are made of, by wall number."""
    e0, n0 = parse(src); t = vec('dnv_retaining_walls', shapely.box(e0, n0, e0+SRC, n0+SRC))
    if not len(t) or not W: return {}
    i, j = shapely.STRtree(t.geometry.values).query_nearest(shapely.linestrings([w[0][[0, -1]] for w in W]), max_distance=1.8, all_matches=False); m = t.material.fillna('').astype(str).str.lower().to_numpy(); return {a: STUFF[m[b]] for a, b in zip(i, j) if m[b] in STUFF}
def kind(p, h, lot):
    """Nobody records what a wall is made of. High ones and those in public places are concrete; round houses it is a mix, the same along a lot."""
    if h > 1.5 or not lot: return 'concrete'
    c = np.floor(p.mean(0)/18).astype(int); u = np.random.default_rng([int(c[0]), int(c[1])]).random(); return 'concrete' if u < .42 else 'stone' if u < .74 else 'block' if u < .9 or h > 1.1 else 'timber'
def main(src):
    t = time.time(); W = walls(src); h = np.array([np.median(w[2]-w[1]) for w in W]); told = known(src, W)
    g = gpd.GeoDataFrame(dict(bottom=[w[1].round(2).tolist() for w in W], top=[w[2].round(2).tolist() for w in W], height=h.round(2), kind=[told.get(i) or kind(w[0], x, w[3]) for i, (w, x) in enumerate(zip(W, h))], lot=[bool(w[3]) for w in W], edge=[bool(w[4]) for w in W], rim=[bool(w[5]) for w in W]), geometry=[shapely.LineString(w[0]) for w in W], crs=CRS)
    OUT.mkdir(parents=True, exist_ok=True); g.to_parquet(OUT/f'{src}.parquet'); L = g.length
    print(src, f'{len(g)} walls, {L.sum()/1000:.1f} km ({L[g.lot].sum()/1000:.1f} on lot lines, {L[g.edge].sum()/1000:.1f} on road edges, {L[g.rim].sum()/1000:.1f} of them behind a sidewalk), median height {np.median(h) if len(h) else 0:.2f} m, {time.time()-t:.0f} s')
if __name__ == '__main__': main(sys.argv[1])
