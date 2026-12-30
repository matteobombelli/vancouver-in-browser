"""For pipeline.life.walks: what stands in the way of people on foot in and round a tile, and how high the ground is as drawn.
things(src)    -> polygons (map metres), the level they stand on, what they are: everything one can't walk through
Cast(src)      the drawn meshes themselves (streets, terrain, decks, docks, landmarks): at(xy, z) -> height of the surface nearest to z
cover(p, n, polygons) -> (points, offsets) True where the line across the way (normal n, REACH each side) lies in one of them"""
import json, os, subprocess, tempfile, numpy as np, shapely
from functools import lru_cache
from pathlib import Path
from pipeline.common import parts as layer
from pipeline.common.footprints import footprints
from pipeline.common.grid import LEAF, ORIGIN, OUT, ROOT, SRC, WORK, leaves, parse
from pipeline.common.landmarks import all as landmarks
from pipeline.streets.ways import polygons, vectors
HERE = WORK/'life/walks'
REACH, FINE = 6., .1                                                 # how far across a way is looked at, and in what steps
OFF = np.round(np.arange(-REACH, REACH+FINE/2, FINE), 3)

maps = lru_cache(2)(vectors)                                          # reading the map's layers takes seconds, and several files here want them
def around(src): e, n = parse(src); return [f'{e+i*SRC}_{n+j*SRC}' for j in (-1, 0, 1) for i in (-1, 0, 1)]
def rects(x, y, heading, wide, deep):
    """Rectangles whose front points to `heading` (compass degrees)."""
    a = np.radians(heading); f = np.c_[np.sin(a), np.cos(a)]*np.reshape(deep, (-1, 1))/2; s = np.c_[np.cos(a), -np.sin(a)]*np.reshape(wide, (-1, 1))/2; c = np.c_[x, y]
    return shapely.polygons(np.stack([c+f+s, c+f-s, c-f-s, c-f+s], 1))
def pieces(g, size=40., most=60):
    """Big polygons cut along a grid, so that asking about one spot does not look at all of them."""
    out = []
    for p in polygons(g):
        if shapely.get_num_coordinates(p) <= most: out.append(p); continue
        out += [v for q in squares(p, size*8) for v in squares(q, size)]            # in two steps: a tile's whole road in 1500 squares at once took ten times as long
    return np.array(out, object)
def squares(p, size):
    x0, y0, x1, y1 = np.floor_divide(p.bounds, size); x, y = [v.ravel() for v in np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1))]; b = shapely.box(x*size, y*size, (x+1)*size, (y+1)*size)
    shapely.prepare(p); b = b[shapely.intersects(p, b)]; whole = shapely.contains_properly(p, b); return [*b[whole], *polygons(shapely.intersection(p, b[~whole]))]

POLE = {'lamp': .3, 'post': .3, 'signal': .4, 'beacon': .3}          # what stands on the ground of a pole; furniture/extras.py keeps more room round it
FLAT = ('grate', 'cctv', 'blade', 'phase', 'soffit')
def close(b, *xy):
    """Which of the spots x, y (or x, y, x, y ...) lie in the box b or within 15 m of it, so that nobody draws the outlines of eight whole tiles around."""
    x, y = np.stack(xy[::2]), np.stack(xy[1::2]); return (x.max(0) > b[0]-15) & (x.min(0) < b[2]+15) & (y.max(0) > b[1]-15) & (y.min(0) < b[3]+15)
ALL = (-np.inf, -np.inf, np.inf, np.inf)
def furniture(s, b=ALL):
    from pipeline.furniture.extras import size
    from pipeline.furniture.read import records
    kind, x, y, z, head, high, seed = records(s); k = ~np.isin(kind, FLAT) & close(b, x, y); kind, x, y, z, head, high, seed = (v[k] for v in (kind, x, y, z, head, high, seed))
    if not len(kind): return []
    wd = np.array([(POLE[a],)*2 if a in POLE else size(a, h, int(q)) for a, h, q in zip(kind, high, seed)], float); return [(rects(x, y, head, *wd.T), z, kind)]
def cars(s, b=ALL):
    from pipeline.cars.pack import SIZE
    r, h = layer.read('cars', s); e0, n0 = parse(s)
    x, y = e0+r['x']*h['scale']-h['off'], n0+SRC-r['z']*h['scale']+h['off']; k = close(b, x, y); r, x, y = r[k], x[k], y[k]
    if not len(r): return []
    u = h['units']; kind = np.array(u['kind'])[r['kc'] & 7]; a = (r['hp'] & 8191).astype(float)*360/8192; wide = np.array([SIZE[k][1] for k in u['kind']])[r['kc'] & 7]
    return [(rects(x, y, a, wide, r['length']*u['length']), layer.corner(s)[1]+layer.lift(h, s)+r['y']*h['yscale'], np.full(len(r), 'car'))]
def trees(s, b=ALL):
    from pipeline.trees.read import REC, SCALE, trunk
    f = OUT/'trees'/f'{s}.bin'; e0, n0 = parse(s)
    if not f.exists(): return []
    r = np.fromfile(f, REC); r = r[close(b, e0+r['x']*SCALE, n0+SRC-r['z']*SCALE)]; h = json.loads((OUT/'trees/index.json').read_text()); return [(shapely.buffer(shapely.points(e0+r['x']*SCALE, n0+SRC-r['z']*SCALE), np.maximum(trunk(r)/2*1.15, .12), quad_segs=2), r['y']*SCALE-10+layer.lift(h, s), np.full(len(r), 'tree'))]
def wires(s, b=ALL):
    f = OUT/'wires'/f'{s}.bin'; h = json.loads((OUT/'wires/index.json').read_text()); own = h['tiles'].get(s)
    if own is None or not f.exists(): return []
    q = np.frombuffer(f.read_bytes(), np.dtype([('p', '<u2', 3), ('kind', 'u1'), ('yaw', 'u1'), ('h', 'u1'), ('flags', 'u1')]), own['poles'], own['vertices']*8); e0, n0 = parse(s); w = q['p']*h['scale']; k = close(b, e0-h['pad']+w[:, 0], n0+SRC+h['pad']-w[:, 2]); q, w = q[k], w[k]
    return [(shapely.buffer(shapely.points(e0-h['pad']+w[:, 0], n0+SRC+h['pad']-w[:, 2]), .18, quad_segs=2), w[:, 1]-10+own.get('up', 0), np.full(len(q), 'pole'))]
def yards(s, b_=ALL):
    from pipeline.yards.pack import FENCES, GATE, THINGS, unpack
    rows, _ = unpack(s)
    if not rows: return []
    k = np.array([r[0] for r in rows]); v = np.array([r[1:] for r in rows], float); on = close(b_, *v[:, :4].T); k, v = k[on], v[on]; a, b = v[:, :2], v[:, 2:4]; look = v[:, 8].astype(int); fence = np.isin(k, FENCES) & (look & GATE == 0); thick = np.isin(k, ('hedge', 'wall', 'plants')) & (v[:, 7] > .25); thing = np.isin(k, THINGS)
    half = np.where(fence, .06, np.where(thing, .35, np.maximum(v[:, 6]/2, .08))); on = fence | thick | thing; still = np.hypot(*(b-a).T) < .02
    g = shapely.buffer(np.where(still, shapely.points(a), shapely.linestrings(np.stack([a, b+still[:, None]*.01], 1))), half, quad_segs=2); return [(g[on], v[on, 4], np.where(fence, 'fence', np.where(thing, 'thing', k))[on])]
def shops(s, b=ALL):
    from pipeline.shops.pack import CAFE, STEPS
    r, h = layer.read('shops', s); k = np.isin(r['kind'], (STEPS, CAFE)); r = r[k]; e0, n0 = parse(s)
    r = r[close(b, e0-h['pad']+r['x']/h['xz'], n0+SRC+h['pad']-r['z']/h['xz'])]
    if not len(r): return []
    a = r['yaw']*2*np.pi/65536; n = np.c_[np.sin(a), -np.cos(a)]; x, y = e0-h['pad']+r['x']/h['xz'], n0+SRC+h['pad']-r['z']/h['xz']; step = r['kind'] == STEPS; deep = r['u']/100; o = np.where(step, deep/2, 0)[:, None]*n
    return [(rects(x+o[:, 0], y+o[:, 1], np.degrees(np.arctan2(n[:, 0], n[:, 1])), r['a']*.05, deep), r['y']/100-10+layer.lift(h, s), np.where(step, 'step', 'cafe'))]
def pylons(s):
    from pipeline.pylons.clear import feet
    f = feet(s); return [(shapely.buffer(shapely.points(f), .6, quad_segs=2), np.full(len(f), np.nan), np.full(len(f), 'pylon'))] if len(f) else []

def fresh(t, f): return t.exists() and t.stat().st_mtime_ns == f.stat().st_mtime_ns
def triangles(files):
    """The meshes as triangles in map metres (k, 3, 3), decoded once by viewer/tools/triangles.mjs and kept for the tiles around too; a copy has its mesh's date."""
    to = HERE/'f32'; copy = {f: to/f'{f.parent.parent.name}_{f.stem}.f32' for f in files}; old = [f for f in files if not fresh(copy[f], f)]; to.mkdir(parents=True, exist_ok=True)
    if old:
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            d = Path(d); (d/'in').mkdir(); date = {f: f.stat().st_mtime_ns for f in old}; [os.symlink(f, d/'in'/f'{copy[f].stem}.glb') for f in old]; subprocess.run(['node', 'tools/triangles.mjs', str(d/'in'), str(d/'out')], cwd=ROOT/'viewer', check=True)
            for f in old: t = d/'out'/copy[f].name; os.utime(t, ns=(date[f],)*2); os.replace(t, copy[f])
    return {f: T for f in files if len(T := mapped(copy[f]))}
def mapped(f): T = np.fromfile(f, 'f4').reshape(-1, 3, 3).astype(float); return np.stack([T[..., 0]+ORIGIN[0], ORIGIN[1]-T[..., 2], T[..., 1]], -1)
@lru_cache(3)
def monuments(src, pad=60):
    """Every triangle of the landmarks in and around the tile."""
    if any(not (t := WORK/'landmarks'/f'{f.stem}.f32').exists() or t.stat().st_mtime <= f.stat().st_mtime for f in (OUT/'landmarks').glob('*.glb')): subprocess.run(['node', 'tools/triangles.mjs', str(OUT/'landmarks'), str(WORK/'landmarks')], cwd=ROOT/'viewer', check=True)
    e0, n0 = parse(src); out = [np.zeros((0, 3, 3))]
    for l in landmarks():
        p = WORK/'landmarks'/f"{l['slug']}.f32"
        if not p.exists() or max(e0-l['e'], l['e']-e0-SRC, n0-l['n'], l['n']-n0-SRC) > l['size']+pad: continue
        T = mapped(p); lo, hi = T[..., :2].min(1), T[..., :2].max(1); out.append(T[((hi > [e0-pad, n0-pad]) & (lo < [e0+SRC+pad, n0+SRC+pad])).all(1)])
    return np.concatenate(out)
def normals(T): n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); return n/np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
def upright(T, G):
    """Walls, columns and rails among triangles: what stands between 0.3 and 1.8 m above the ground. -> thin polygons, level"""
    n = normals(T); k = np.abs(n[:, 2]) < .5; T = T[k]; c = T.mean(1)
    if not len(T): return []
    g = G(c[:, :2]); k = (T[..., 2].min(1) < g+1.8) & (T[..., 2].max(1) > g+.3); T = T[k]
    return [(shapely.buffer(shapely.convex_hull(shapely.multipoints(T[..., :2])), .04, quad_segs=1), g[k], np.full(len(T), 'landmark'))] if len(T) else []

@lru_cache(2)
def things(src, pad=45):
    from pipeline.common.ground import height
    e0, n0 = parse(src); H = height(src); out = []
    for s in around(src):
        for f in (furniture, cars, trees, wires, yards, shops): out += f(s, (e0-pad, n0-pad, e0+SRC+pad, n0+SRC+pad))
    out += pylons(src)+upright(monuments(src), lambda q: H(*q.T))
    g, z, k = (np.concatenate(v) for v in zip(*[(np.asarray(a, object), np.asarray(b, float), np.asarray(c, 'U16')) for a, b, c in out])); b = shapely.bounds(g); on = (b[:, 0] < e0+SRC+pad) & (b[:, 2] > e0-pad) & (b[:, 1] < n0+SRC+pad) & (b[:, 3] > n0-pad); g, z, k = g[on], z[on], k[on]
    c = shapely.get_coordinates(shapely.centroid(g)); up = z > H(*c.T)+1.6          # on a deck or a roof
    house = footprints(src).geometry.values; house = pieces(house[shapely.intersects(house, shapely.box(e0-pad, n0-pad, e0+SRC+pad, n0+SRC+pad))])
    return np.r_[g, house], np.r_[z, np.full(len(house), np.nan)], np.r_[k, np.full(len(house), 'house')], np.r_[up, np.zeros(len(house), bool)]

def edges(g):
    """All sides of the polygons g -> first side of each, from, to."""
    q, i = shapely.get_parts(g, return_index=True); r, j = shapely.get_rings(q, return_index=True); c, k = shapely.get_coordinates(r, return_index=True); s = np.flatnonzero(k[1:] == k[:-1]); return np.searchsorted(i[j[k[s]]], np.arange(len(g)+1)), c[s], c[s+1]
def cover(p, n, g, tree=None):
    """For points p with the way's left normals n: which steps of OFF (left is plus) lie in one of the polygons g. Counts where the line across meets their sides, two by two: in and out."""
    out = np.zeros((len(p), len(OFF)+1), 'i2')
    if len(p) and len(g):
        i, j = (tree or shapely.STRtree(g)).query(shapely.linestrings(np.stack([p-n*REACH, p+n*REACH], 1)), predicate='intersects'); u, j = np.unique(j, return_inverse=True); first, A, B = edges(g[u]); m = np.diff(first)[j]
        o = p[0]; p = p-o; (ax, ay), (bx, by) = (A-o).T, (B-o).T; px, py, nx, ny = *p[i].T, *n[i].T; c = px*ny-py*nx
        for x in np.split(np.arange(len(i)), np.flatnonzero(np.diff(np.cumsum(m)//100_000))+1):          # few at a time, so that they stay in the processor's cache
            q = m[x]; e = np.arange(q.sum())-np.repeat(np.cumsum(q)-q-first[j[x]], q); X, Y, C = (np.repeat(v[x], q) for v in (nx, ny, c)); s, t = ax[e]*Y-ay[e]*X-C, bx[e]*Y-by[e]*X-C; k = np.flatnonzero((s > 0) != (t > 0)); s, t, X, Y, e = s[k], t[k], X[k], Y[k], e[k]; pair = np.repeat(x, q)[k]; P, Q = px[pair], py[pair]
            v = (ax[e]-P)*X+(ay[e]-Q)*Y; v += ((bx[e]-P)*X+(by[e]-Q)*Y-v)*s/(s-t); o = np.lexsort([v, pair]); v, r = v[o].reshape(-1, 2), i[pair[o][::2]]; k = (v[:, 1]-v[:, 0] > 1e-6) & (v[:, 1] > -REACH) & (v[:, 0] < REACH)
            a, b = np.ceil((v[:, 0]+REACH)/FINE-1e-6).astype(int).clip(0, len(OFF)), (np.floor((v[:, 1]+REACH)/FINE+1e-6).astype(int)+1).clip(0, len(OFF)); k &= b > a; np.add.at(out, (r[k], a[k]), 1); np.add.at(out, (r[k], b[k]), -1)
    return np.cumsum(out, 1, 'i2')[:, :-1] > 0

class Cast:
    """The surfaces one can stand on, as the viewer draws them."""
    def __init__(s, src, pad=45):
        e0, n0 = parse(src); more = [f'{e0+i*LEAF}_{n0+j*LEAF}' for i in range(-1, 4) for j in range(-1, 4) if not (0 <= i < 3 and 0 <= j < 3)]; files = [f for q in [*leaves(src), *more] for l in ('streets', 'terrain', 'bridges', 'shoreworks') if (f := OUT/l/'0'/f'{q}.glb').exists()]; T = np.concatenate([*triangles(files).values(), monuments(src)]); n = normals(T); T = T[n[:, 2] > .35]          # winding says what is top
        lo, hi = T[..., :2].min(1), T[..., :2].max(1); T = T[(hi[:, 0] > e0-pad) & (lo[:, 0] < e0+SRC+pad) & (hi[:, 1] > n0-pad) & (lo[:, 1] < n0+SRC+pad)]
        lo, hi = T[..., :2].min(1), T[..., :2].max(1); big = (hi-lo).max(1) > 8; s.big, s.lo, s.hi = T[big], lo[big], hi[big]
        c = np.floor(lo[~big]/8).astype(int); s.o = c.min(0) if len(c) else np.zeros(2, int); s.n = c.max(0)-s.o+1 if len(c) else np.ones(2, int); k = (c-s.o)@[s.n[1], 1]; s.T = T[~big][np.argsort(k, kind='stable')]; s.first = np.r_[0, np.cumsum(np.bincount(k, minlength=s.n.prod()))]          # the small ones by the 8 m square their lower corner lies in
    def hits(s, xy):
        """-> point number, height of every surface over or under it"""
        if not len(xy): return np.zeros(0, int), np.zeros(0)
        c = (np.unique(np.floor(xy/8).astype(int), axis=0)-s.o)[:, None]-[[0, 0], [0, 1], [1, 0], [1, 1]]; c = c.reshape(-1, 2); c = np.unique(c[((c >= 0) & (c < s.n)).all(1)]@[s.n[1], 1]); a = s.first[c]; n = s.first[c+1]-a; k = np.repeat(a-np.cumsum(n)+n, n)+np.arange(n.sum())
        T = np.concatenate([s.T[k], s.big[((s.hi >= xy.min(0)-.01) & (s.lo <= xy.max(0)+.01)).all(1)]]); P = shapely.points(xy)
        i, j = shapely.STRtree(shapely.polygons(T[..., :2])).query(P, predicate='dwithin', distance=.004); a, b, c = np.moveaxis(T[j], 1, 0); d = xy[i]-a[:, :2]; b, c = b-a, c-a; w = b[:, 0]*c[:, 1]-b[:, 1]*c[:, 0]; k = np.abs(w) > 1e-7
        z = a[k, 2]+((d[k, 0]*c[k, 1]-d[k, 1]*c[k, 0])*b[k, 2]+(b[k, 0]*d[k, 1]-b[k, 1]*d[k, 0])*c[k, 2])/w[k]; return i[k], z
    def at(s, xy, z, up=.4, down=.8):
        """The highest surface from `down` under to `up` over z; NaN where there is none."""
        out = np.full(len(xy), -np.inf)
        if len(xy): i, h = s.hits(np.asarray(xy, float)); k = (h < z[i]+up) & (h > z[i]-down); np.maximum.at(out, i[k], h[k])
        return np.where(np.isfinite(out), out, np.nan)

@lru_cache(1)
def cast(src): return Cast(src)
