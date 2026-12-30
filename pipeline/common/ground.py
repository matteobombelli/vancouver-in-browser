"""The ground of a source tile.
bare(src)      f(x, y): what the laser scan says, smoothed over 1 m; drawn on under bridges (beneath.py), streets at the wrong level put right (cuts.py). For steps that come before level.py.
height(src)    f(x, y): the ground as drawn, up to 64 m outside the tile (there without walls)
Ground(src)    the same for points (n, 2), and under the sidewalk slab the level it is lifted from: things on the sidewalk stand at Ground + 0.15
drape(G, geom) polygons laid on it, cut along its triangles
raw() is kept in data/work/dtm, the drawn ground in data/work/ground (made by pipeline.retaining.level; without that file the drawn ground is the bare one)."""
import os, numpy as np, shapely
from functools import lru_cache
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from .grid import LEAF, SRC, WORK, parse
from .scan import DIR as SCAN, read
from .cuts import cut, places
DIR = WORK/'ground'
PAD, STEP, N = 64, 2.5, 600            # margin in metres; spacing and number of the near mesh's cells
MANY = 1000000                         # points looked up at a time
def raw(src):
    f = WORK/'dtm'/f'{src}.npy'; e0, n0 = parse(src); near = [SCAN/f'{e0+i*LEAF}_{n0+j*LEAF}.npy' for i in range(-1, 4) for j in range(-1, 4)]
    if f.exists() and f.stat().st_mtime > max((p.stat().st_mtime for p in near if p.exists()), default=0): return np.load(f)          # its margin is a neighbour's ground: made again once that has a scan
    M = SRC+1+2*PAD; p = read(src, PAD+1, only=(2,)); i = (p.y-n0).round().astype(int)+PAD; j = (p.x-e0).round().astype(int)+PAD
    k = (i >= 0) & (j >= 0) & (i < M) & (j < M); c = i[k]*M+j[k]; n = np.bincount(c, minlength=M*M); hole = (n == 0).reshape(M, M)
    g = (np.bincount(c, p.z[k], M*M)/np.maximum(n, 1)).reshape(M, M)
    if hole.all(): g[:] = 0.
    else: g = g[tuple(distance_transform_edt(hole, return_distances=False, return_indices=True))]
    g = np.where(hole, gaussian_filter(g, 4), g).astype('f4'); f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npy'); np.save(t, g); os.replace(t, f); return g
def heads(src, was, g, top, L, w):
    """Where the map ends a bridge on earth as high as its deck: the deck's height there, for the cells of its width from 2.5 m before that end to 16 m behind it, elsewhere NaN. bridges/decks.py sets the deck down on the ground there."""
    e0, n0 = parse(src); out = np.full(g.shape, np.nan); C = [shapely.get_coordinates(l)-[e0-PAD, n0-PAD] for l in L]; p = np.array([c[k] for c in C for k in (0, -1)]).reshape(-1, 2)
    for m, (x, y) in enumerate(p):
        i, j = int(round(y)), int(round(x))
        if not (20 <= min(i, j) and max(i, j) < len(g)-20) or (was-g)[i-1:i+2, j-1:j+2].max() < 1.5 or (np.hypot(*(p-[x, y]).T) < .5).sum() > 1: continue          # it goes on there as another bridge
        t = top[i-4:i+5, j-4:j+5]; c = C[m//2][::1-m % 2*2]; u = np.array(shapely.LineString(c).interpolate(5.).coords[0])-[x, y]; u /= max(np.hypot(*u), 1e-9); Y, X = np.mgrid[i-19:i+20, j-19:j+20]; a, b = (X-x)*u[0]+(Y-y)*u[1], np.abs((Y-y)*u[0]-(X-x)*u[1])
        if np.isfinite(t).any() and was[i, j] > np.nanmedian(t)-1.5: out[i-19:i+20, j-19:j+20][(a < 2.5) & (a > -16) & (b < w[m//2]+1)] = np.nanmedian(t)
    return out
@lru_cache(4)
def fixed(src):
    """Under a bridge the scan has no ground. A road that climbs to one (cuts.climbs) stands on earth as far as the bridge's mapped end, but not on a street that runs through below. Where the earth that carried it is gone and no bridge of the map lies above, the scan's deck is one of lids()."""
    from .beneath import LOW, floor, lines, overhead, passage
    g, low = raw(src), floor(src); (on, top), was = overhead(src), g; g, deck = cut(src, np.where(np.isfinite(low), low, g), PAD); k = passage(src); bare = on & (was > top-1.5) & (g < top-LOW)
    if not (k.any() or bare.any()): return g, deck
    e0, n0 = parse(src); k = k & (g > low+LOW); i, j = np.nonzero(k); hand = shapely.contains_xy(shapely.union_all([a for a, *_ in places(src, PAD)]), j-PAD+e0, i-PAD+n0); k[i[hand], j[hand]] = False
    L, w = lines((e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD))[:2]; h = heads(src, was, g, top, L, w); earth = (was > np.where(on, top, h)-1.5) & np.isfinite(h) & (was-g > 1) & ~passage(src) & ~deck; g = np.where(earth, was, g); bare &= ~earth; up = shapely.union_all(shapely.buffer(L, w)); shapely.prepare(up); i, j = np.nonzero(bare); bare[i, j] = ~shapely.contains_xy(up, j-PAD+e0, i-PAD+n0); return np.where(k, low, g), deck | k | bare
def lids(src, pad=0):
    """-> (old ground, True where it was a deck over a street), without the margin (or with pad metres of it). Past the deck's edge its own height goes on: the street below would pull its corners down to points."""
    from scipy.ndimage import distance_transform_edt, maximum_filter
    L = level(src); c = np.s_[PAD-pad:SRC+1+PAD+pad, PAD-pad:SRC+1+PAD+pad]; g, over = raw(src)[c], (fixed(src)[1] if L is None else L['over'])[c]
    if not over.any(): return g, over
    from .beneath import overhead; on, top = (a[c] for a in overhead(src)); g = np.where(over & on, top, g)          # the scan's own height of the deck
    up = over & (g > maximum_filter(np.where(over, g, -99), 9)-1.5) & (g > fixed(src)[0][c]+2.5)
    hand = bool(places(src))
    if hand: up &= maximum_filter(np.hypot(*np.gradient(g)), 3) < .4          # a deck drawn by hand reaches past what the scan saw of it: only its level part is carried on
    up = up if up.any() else over; d, k = distance_transform_edt(~up, return_indices=True); return np.where(over | (d < (12 if hand else 4)), g[tuple(k)], g), over
@lru_cache(3)
def level(src): f = DIR/f'{src}.npz'; return dict(np.load(f)) if f.exists() else None
def padded(src): L = level(src); return fixed(src)[0] if L is None else L['metre']
def dtm(src): return padded(src)[PAD:-PAD, PAD:-PAD].astype('f8')
def bare(src): g = fixed(src)[0]; e0, n0 = parse(src); return lambda x, y: map_coordinates(g, [np.asarray(y)-n0+PAD, np.asarray(x)-e0+PAD], order=1, mode='nearest')
def height(src):
    if level(src) is None: return bare(src)
    G = ground(src); g = padded(src); e0, n0 = parse(src)
    def f(x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        if x.size > MANY: q, p = x.ravel(), y.ravel(); return np.concatenate([f(q[i:i+MANY], p[i:i+MANY]) for i in range(0, x.size, MANY)]).reshape(x.shape)          # each point needs a dozen numbers while it is looked up
        z = np.array(map_coordinates(g, [y-n0+PAD, x-e0+PAD], order=1, mode='nearest'), float); k = (x >= e0) & (x <= e0+SRC) & (y >= n0) & (y <= n0+SRC)
        if k.any(): q = G.land(np.c_[x[k], y[k]]); z[k] = np.where(q > .4501, q, np.minimum(z[k], q))          # the mesh is never below 0.45, the shore is
        return z
    return f
class Ground:
    """The near mesh's own surface: 2.5 m cells split SW-NE where row + column is even, NW-SE where odd (some on steep steps the other way: turn), never below 0.45; in cells a wall runs through, their own triangles.
    A tile without a level file still has the plain old mesh: every cell split SW-NE."""
    def __init__(s, src):
        s.e0, s.n0 = parse(src); L = level(src); s.tree = s.paved = s.turn = None; s.same = L is None
        if L is None: x = np.arange(N+1)*STEP; X, Y = np.meshgrid(x, x); s.H = s.P = np.maximum(map_coordinates(dtm(src), [Y, X], order=1, mode='nearest'), .45); s.cut = np.zeros((N, N), bool); return
        s.H, s.P, s.cut, s.tri, s.turn = L['seen'], L['slab'], L['cut'], L['tri'], L.get('turn', np.zeros((N, N), bool))
        if len(s.tri): s.tree = shapely.STRtree(shapely.polygons(s.tri[:, :, :2]))
        p = [q for q in shapely.get_parts(shapely.from_wkb(L['walk'].tobytes())) if not q.is_empty]
        if p: s.paved = shapely.STRtree(shapely.buffer(shapely.transform(np.array(p, object), lambda c: c-[s.e0, s.n0]), .03, quad_segs=1))
    def at(s, xy): q = np.asarray(xy, float)-[s.e0, s.n0]; w = np.clip(q/STEP, 0, N-1e-9); j, i = w.astype(int).T; return q, w[:, 0]-j, w[:, 1]-i, i, j
    def land(s, xy):
        """The terrain itself, also under a sidewalk."""
        from pipeline.retaining.mesh import plane
        q, u, v, i, j = s.at(xy); z = plane(s.H, u, v, i, j, s.same, s.turn); k = np.flatnonzero(s.cut[i, j])
        if len(k): p, t = s.tree.query_nearest(shapely.points(np.clip(q[k], 0, SRC)), all_matches=False); a, b, c = np.moveaxis(s.tri[t], 1, 0); d = q[k[p]]-a[:, :2]; b, c = b-a, c-a; w = b[:, 0]*c[:, 1]-b[:, 1]*c[:, 0]; z[k[p]] = a[:, 2]+(d[:, 0]*c[:, 1]-d[:, 1]*c[:, 0])/w*b[:, 2]+(b[:, 0]*d[:, 1]-b[:, 1]*d[:, 0])/w*c[:, 2]
        return z
    def __call__(s, xy):
        from pipeline.retaining.mesh import plane
        xy = np.asarray(xy, float).reshape(-1, 2); z = s.land(xy)
        if s.paved is not None and len(xy): q, u, v, i, j = s.at(xy); k = np.unique(s.paved.query(shapely.points(q), predicate='intersects')[0]); z[k] = plane(s.P, u[k], v[k], i[k], j[k], s.same, s.turn)
        return z
    def flat(s, k, tol):
        """Which k x k blocks of cells are matched by two big triangles (split like a cell) to within tol, sidewalk level included."""
        from pipeline.retaining.mesh import blocks, plane
        m = N//k; f = np.arange(k+1)/k; u, v = np.meshgrid(f, f); I, J = np.indices((m, m)); ok = ~(s.cut if s.turn is None else s.cut | s.turn).reshape(m, k, m, k).any((1, 3))
        for A in (s.H, s.P): ok &= np.abs(blocks(A, k)-plane(A[::k, ::k], u, v, I[..., None, None], J[..., None, None], s.same)).max((2, 3)) <= tol
        return ok
@lru_cache(3)
def ground(src): return Ground(src)
def drape(G, geom, tol):
    """Cut polygons along the terrain's triangle edges (coarser where it is flat) -> (n, 3, 2) counter-clockwise triangles."""
    polygons = lambda g: [p for p in shapely.get_parts(shapely.get_parts(np.atleast_1d(np.asarray(g, object)))) if p.geom_type == 'Polygon' and not p.is_empty]
    def cut(P, size):
        if not len(P): return np.zeros(0, object), np.zeros((0, 2), int)
        b = shapely.bounds(P); o = np.array([G.e0, G.n0]); lo = np.floor((b[:, :2]-o)/size).astype(int).clip(0); hi = np.ceil((b[:, 2:]-o)/size).astype(int).clip(max=int(SRC/size))
        n = (hi-lo).clip(0); c = n.prod(1); i = np.repeat(np.arange(len(P)), c); k = np.arange(c.sum())-np.repeat(np.cumsum(c)-c, c)
        cell = lo[i]+np.c_[k % n[i, 0], k//np.maximum(n[i, 0], 1)]; x, y = (o+cell*size).T
        boxes = shapely.box(x, y, x+size, y+size); A = np.asarray(P, object); shapely.prepare(A)
        hit = shapely.intersects(A[i], boxes); i, cell, boxes = i[hit], cell[hit], boxes[hit]; whole = shapely.contains(A[i], boxes)
        out = boxes.copy(); out[~whole] = shapely.intersection(A[i[~whole]], boxes[~whole]); return out, cell
    P = polygons(cut(polygons(geom), 100)[0]); tris = []
    for k in (4, 2, 1):
        size = STEP*k; C, cell = cut(P, size); C, idx = shapely.get_parts(C, return_index=True); cell = cell[idx]
        keep = shapely.get_type_id(C) == 3; C, cell = C[keep], cell[keep]
        flat = G.flat(k, tol)[cell[:, 1], cell[:, 0]] if k > 1 else np.ones(len(C), bool)
        if flat.any():
            xy = np.array([G.e0, G.n0])+cell[flat]*size; even = cell[flat].sum(1) % 2 == 0; even = G.same | (even ^ G.turn[cell[flat, 1], cell[flat, 0]] if k == 1 and G.turn is not None else even)
            for a, b in ((((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 0), (0, 1))), (((0, 0), (1, 1), (0, 1)), ((1, 0), (1, 1), (0, 1)))):
                T = shapely.polygons(xy[:, None]+np.where(even[:, None, None], a, b)*size); q = shapely.get_parts(shapely.intersection(C[flat], T)); q = q[(shapely.get_type_id(q) == 3) & (shapely.area(q) > 1e-3)]
                tris.append(shapely.get_parts(shapely.constrained_delaunay_triangles(q)))
        P = list(C[~flat])
    if not tris: return np.zeros((0, 3, 2))
    T = shapely.get_coordinates(np.concatenate(tris)).reshape(-1, 4, 2)[:, :3]
    a, b = T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]; area = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]; T[area < 0] = T[area < 0][:, ::-1]
    return T[np.abs(area) > 2e-3]
