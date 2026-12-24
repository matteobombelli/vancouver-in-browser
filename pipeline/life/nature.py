"""Where birds and other animals are: python -m pipeline.life.nature SRC ...   (after wires.pack, shoreworks.pack, rooftops.pack, ground.paint, trees.pack)      --check SRC ... tests what was written
Real: the lawns, squares, shores, ponds, wires, lamps, roof edges, docks and woods they use, all as drawn. Invented: how many, which kind where, and the flyways' exact lines (the evening flight to Still Creek is real).
-> tiles/nature/SRC.bin (table.py), read by viewer/src/layers/birds.ts. Places are x, z in steps of .025 m from the tile's west and north edge less 60 m, y in cm above the note's `low`:
  at (n, 3) u2, what (n, 4) u1, loop (n, 2) u2      flocks. what: kind (index into KINDS), how (STAND, GROUND, SWIM), when (index into WHEN), how many
  m (m, 6) i1                                       their birds, flock after flock: x, z (.15 m), y (.02 m) from the flock's place; then slope along x and z (1/100) and the room to walk (.1 m); of a bird that only stands: its heading (1/256 turn), 0, 0
  line (n, 6) u2, line_what (n, 4) u1, line_loop    birds in a row on a wire (sag as wires.ts draws it), a roof's or a dock's edge: both ends; kind, sag (5 cm), when, how many. An edge's outer side is to the right of A -> B
  air (n, 3) u2, air_what (n, 6) u1                 birds that go round: the middle; kind, when, how many, half axes (2 m), turn (1/256 half turn)
  track (n * 32, 3) u2, track_what (n, 2)           a night animal's round: kind, when
A loop is one way to fly up and land again, tried against everything that stands there: heading of the take-off (1/16 turn, from east to south), side (+16), radius (RADII, << 5), height (half metres, << 7); see arc(). 65535 = none.
index.json: kinds, and `ways`: the flyways of the whole region (ways(), kept in data/work/life/birds; delete the file there to make them again)."""
import sys, json, time, zlib, subprocess, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as nd
from pipeline.common import parts
from pipeline.common.grid import ORIGIN, OUT, ROOT, SRC, WORK, leaves, lock, parse
from pipeline.common.ground import dtm, ground
from pipeline.common.scan import read as scan_read
from pipeline.common.footprints import footprints
from pipeline.furniture.read import poles
from pipeline.ground.paint import C as CLASS
from pipeline.life import table
from pipeline.streets.pack import Lift
from pipeline.streets.ways import of
from pipeline.trees.read import standing
from pipeline.water.mask import masks
from pipeline.water.ponds import ponds
Image.MAX_IMAGE_PIXELS = None
KINDS = 'crow gull pigeon goose mallard hen cormorant heron eagle hawk starling sparrow swallow snowgoose seal squirrel raccoon coyote'.split(); K = {k: i for i, k in enumerate(KINDS)}
STAND, GROUND, SWIM = range(3); WHEN = ['day', 'roost', 'gulls', 'night', 'dusk', 'always']; W = {k: i for i, k in enumerate(WHEN)}
RADII = np.array([12, 20, 32, 50]); PAD, GRID, EDGE, SEA = 180, .025, 60, .29
# a take-off and landing: radius liked best, usual height, steepest climb (height over radius)
FLIES = dict(crow=(20, 6, .6), gull=(20, 7, .6), pigeon=(20, 12, .65), goose=(50, 9, .4), mallard=(32, 8, .5), hen=(32, 8, .5), cormorant=(50, 3, .3), heron=(32, 5, .4), starling=(20, 8, .65), sparrow=(12, 3, .65), snowgoose=(50, 9, .4), squirrel=(12, 0, 0), seal=(12, 0, 0))
ROOST = (499600, 5456000)      # Still Creek at Willingdon and Grandview

def arc(code, x):
    """The round flight of a loop at the shares x of its one lap: metres east, south and up. The shader (layers-lib/life/birds/motion.ts) does the same sums."""
    a = (code & 15)*np.pi/8; side = 1-2*((code >> 4) & 1); R = RADII[(code >> 5) & 3]; H = (code >> 7)/2; t = 2*np.pi*x; f, r = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])*side
    p = R*(np.sin(t)[:, None]*f+(1-np.cos(t))[:, None]*r); return p[:, 0], p[:, 1], H*climb(x)
climb = lambda x: np.sin(np.pi/2*np.clip(x/.3, 0, 1))*np.sin(np.pi/2*np.clip((1-x)/.3, 0, 1))

def meshes(src, *layers):
    """-> {layer: (points: x from the west edge, z from the north edge, y; triangles)}: exactly what is drawn close by."""
    x0, _, z0 = parts.corner(src); files = [(l, OUT/l/'0'/f'{n}.glb') for l in layers for n in leaves(src)]; files = [(l, str(f)) for l, f in files if f.exists()]
    js = """import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { MeshoptDecoder } from 'meshoptimizer'
await MeshoptDecoder.ready; const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder })
for (const f of process.argv.slice(1)) { const d = await io.read(f), V = [], F = []; for (const n of d.getRoot().listNodes()) { const m = n.getMesh(); if (!m) continue; const M = n.getWorldMatrix(); for (const p of m.listPrimitives()) { const a = p.getAttribute('POSITION'), at = V.length / 3, v = [0, 0, 0]
for (let i = 0; i < a.getCount(); i++) { a.getElement(i, v); for (let r = 0; r < 3; r++) V.push(M[r] * v[0] + M[4 + r] * v[1] + M[8 + r] * v[2] + M[12 + r]) } const ix = p.getIndices(); for (let i = 0; i < ix.getCount(); i++) F.push(ix.getScalar(i) + at) } }
process.stdout.write(Buffer.from(new Uint32Array([V.length, F.length]).buffer)); process.stdout.write(Buffer.from(new Float64Array(V).buffer)); process.stdout.write(Buffer.from(new Uint32Array(F).buffer)) }"""
    out = {l: ([np.zeros((0, 3))], [np.zeros((0, 3), int)]) for l in layers}
    if files:
        b = subprocess.run(['node', '--input-type=module', '-e', js, *[f for _, f in files]], cwd=ROOT/'viewer', check=True, capture_output=True).stdout; at = 0
        for l, _ in files:
            n, m = np.frombuffer(b, '<u4', 2, at); V = np.frombuffer(b, '<f8', n, at+8).reshape(-1, 3); F = np.frombuffer(b, '<u4', m, at+8+8*int(n)).reshape(-1, 3).astype(int); at += 8+8*int(n)+4*int(m); P, T = out[l]
            T.append(F+sum(map(len, P))); P.append(np.c_[V[:, 0]-x0, V[:, 2]-z0, V[:, 1]])
    return {l: (np.concatenate(P), np.concatenate(T)) for l, (P, T) in out.items()}
class Top:
    """Height of the highest drawn surface over or under each point (x, z), -inf where there is none."""
    def __init__(s, V, F): T = V[F]; b, c = T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]; n = b[:, 0]*c[:, 1]-b[:, 1]*c[:, 0]; k = np.abs(n) > 1e-5; s.T, s.n = T[k], n[k]; s.tree = shapely.STRtree(shapely.polygons(s.T[:, :, :2]))
    def __call__(s, P):
        out = np.full(len(P), -np.inf); i, t = s.tree.query(shapely.points(P[:, :2]), predicate='intersects'); a, b, c = np.moveaxis(s.T[t], 1, 0); q = P[i, :2]-a[:, :2]; b, c = b-a, c-a
        np.maximum.at(out, i, a[:, 2]+(q[:, 0]*c[:, 1]-q[:, 1]*c[:, 0])/s.n[t]*b[:, 2]+(b[:, 0]*q[:, 1]-b[:, 1]*q[:, 0])/s.n[t]*c[:, 2]); return out
def cast(P, *tops): return np.max([t(P) for t in tops], 0)
def edges(V, F, least=1.):
    """Level edges a bird can stand on -> (n, 2, 3) points, outside to the right: rims, .1 m in from where a flat top ends over a wall, and ridges with a slope on both sides."""
    if not len(F): return np.zeros((0, 2, 3))
    U, inv = np.unique(np.round(V*100).astype(int), axis=0, return_inverse=True); F = inv.ravel()[F]; U = U/100; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    N = np.cross(U[F[:, 1]]-U[F[:, 0]], U[F[:, 2]]-U[F[:, 0]]); up = np.abs(N[:, 2])/np.maximum(np.linalg.norm(N, axis=1), 1e-9)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); far = np.concatenate([F[:, 2], F[:, 0], F[:, 1]]); up = np.tile(up, 3); e.sort(1)
    k = (np.abs(U[e[:, 0], 2]-U[e[:, 1], 2]) < .025) & (np.linalg.norm(U[e[:, 0]]-U[e[:, 1]], axis=1) > least); e, far, up = e[k], far[k], up[k]; o = np.lexsort(e.T); e, far, up = e[o], far[o], up[o]
    two = np.flatnonzero((e[1:] == e[:-1]).all(1)); low = U[far, 2] < U[e[:, 0], 2]-.05; out = []
    for i, j in np.c_[two, two+1]:
        a, b = U[e[i]]
        if low[i] and low[j] and up[i] > .15 and up[j] > .15: out.append((a, b)); continue
        if up[j] > up[i]: i, j = j, i
        if up[i] > .98 and up[j] < .2 and low[j]:
            t = (b-a)[:2]/np.hypot(*(b-a)[:2]); n = np.array([-t[1], t[0]]); s = np.sign((U[far[i]]-a)[:2]@n); a, b = a.copy(), b.copy(); a[:2] += n*s*.1; b[:2] += n*s*.1; out.append((a, b) if s < 0 else (b, a))      # x east, z south: (-t1, t0) is to the right
    return np.array(out).reshape(-1, 2, 3)

class Tile:
    def __init__(s, src):
        s.src, (s.e0, s.n0) = src, parse(src); s.rng = np.random.default_rng(zlib.crc32(src.encode())); s.water = np.flipud(masks(src)[0])[1:, :-1]
        f = WORK/'G3/class'/f'{src}.png'; s.cls = np.asarray(Image.open(f))[2::4, 2::4] if f.exists() else np.full((SRC, SRC), CLASS['sea'], 'u1')
        s.bare = np.flipud(dtm(src))[1:, :-1].astype('f4'); s.top = s.roof(); s.high = nd.maximum_filter(s.top, 5); s.own = s.top[PAD:-PAD, PAD:-PAD]; s.D = meshes(src, 'buildings', 'rooftops', 'shoreworks', 'streets'); s.tops = {k: Top(*v) for k, v in s.D.items()}; s.paving = s.tops['streets']; s.G = ground(src); s.W = of(src); s.lift = Lift(s.W.low); shapely.prepare(s.W.walk)
        s.pond = [(p, l) for p, l, pool in ponds(src) if not pool]; s.lake = s.burn([p for p, _ in s.pond]); s.wet = s.water | s.lake
        s.trees = standing(src); s.trees = np.c_[s.trees[:, 0]-s.e0, s.n0+SRC-s.trees[:, 1], s.trees[:, 2:]]; x0, _, z0 = parts.corner(src); s.low = int(np.floor(min(np.percentile(s.bare, 0), 0)))-2; s.flocks, s.lines, s.air, s.tracks = [], [], [], []
    def vec(s, name, pad=0):
        f = WORK/'vec'/f'{name}.parquet'; b = (s.e0-pad, s.n0-pad, s.e0+SRC+pad, s.n0+SRC+pad)
        if not f.exists(): return None
        try: g = gpd.read_parquet(f, bbox=b)
        except ValueError: g = gpd.read_parquet(f)          # small files have no boxes
        return g[g.intersects(shapely.box(*b))]
    def burn(s, geoms, grow=0.):
        g = [q for q in shapely.buffer(np.asarray(geoms, object), grow) if not q.is_empty] if len(geoms) else []; return rasterize(g, (SRC, SRC), transform=from_origin(s.e0, s.n0+SRC, 1, 1), dtype='uint8').astype(bool) if g else np.zeros((SRC, SRC), bool)
    def roof(s):
        """Highest thing in every square metre, PAD m past the edges too: the scan, buildings newer than it, drawn trees. Rows run south."""
        n = SRC+2*PAD; t = np.full(n*n, -9., 'f4')
        for i in range(-1, 4):
            for j in range(-1, 4):
                b = (max(s.e0+i*500, s.e0-PAD), max(s.n0+j*500, s.n0-PAD), min(s.e0+i*500+500, s.e0+SRC+PAD), min(s.n0+j*500+500, s.n0+SRC+PAD)); p = scan_read(b); u = np.clip((p.x-s.e0+PAD).astype(int), 0, n-1); v = np.clip((s.n0+SRC+PAD-p.y).astype(int), 0, n-1); np.maximum.at(t, v*n+u, p.z.astype('f4'))
        t = t.reshape(n, n); f = WORK/'G5'/f'{s.src}_buildings.parquet'; b = gpd.read_parquet(f, columns=['geometry', 'roof_max']) if f.exists() else []
        if len(b): t = np.maximum(t, rasterize(zip(shapely.buffer(b.geometry.values, .7), b.roof_max+1.), (n, n), fill=-9, transform=from_origin(s.e0-PAD, s.n0+SRC+PAD, 1, 1), dtype='float32'))
        T = standing(s.src)
        if len(T): v, u = (s.n0+SRC-T[:, 1]).astype(int).clip(0, SRC-1), (T[:, 0]-s.e0).astype(int).clip(0, SRC-1); np.maximum.at(t, (v+PAD, u+PAD), (s.bare[v, u]+T[:, 3]).astype('f4'))
        return t
    def base(s, p):
        """The drawn ground under points (x, z), the sidewalk's slab and other paving included."""
        q = np.c_[s.e0+p[:, 0], s.n0+SRC-p[:, 1]]; z = s.G(q); on = shapely.contains_xy(s.W.walk, *q.T); z[on] += s.lift(q[on]); h = s.paving(p); return np.where(np.abs(h-z) < .3, h, z)
    def isin(s, *names): return np.isin(s.cls, [CLASS[n] for n in names])
    def near(s, m): return nd.distance_transform_edt(~m) if m.any() else np.full(m.shape, 1e9)
    def pick(s, mask, n, gap, weight=None, tries=4000):
        """Up to n places in the mask, `gap` metres apart, likelier where weight is high."""
        k = np.flatnonzero(mask); out = np.zeros((0, 2))
        if not len(k) or n < 1: return out
        k = s.rng.choice(k, min(tries, len(k)), replace=False); r = s.rng.random(len(k)); k = k[np.argsort(-(r if weight is None else r**(1/np.maximum(weight.ravel()[k], 1e-3))))]
        for p in np.c_[k % SRC, k//SRC]+s.rng.random((len(k), 2)):
            if len(out) >= n: break
            if not len(out) or np.hypot(*(out-p).T).min() > gap: out = np.r_[out, [p]]
        return out
    def loops(s, P, kind):
        """The two best rounds for a flock whose outermost birds stand at P (x, z, y); they start in directions as different as can be."""
        like, usual, steep = FLIES[kind]; best = []
        if not steep: return (65535, 65535)
        code = np.arange(128); x = np.linspace(0, 1, 49)[1:-1]; off = np.array([arc(c, x)[:2] for c in code]).transpose(0, 2, 1); R = RADII[code >> 5]; P = np.asarray(P, float).reshape(-1, 3); q = np.floor(P[:, None, None, :2]+off+PAD).astype(int); ok = ((q >= 2) & (q < SRC+2*PAD-2)).all((2, 3)); q = q.clip(0, SRC+2*PAD-1)
        close = np.minimum(x, 1-x)*2*np.pi*R[:, None] < 6; t = np.where(close, s.top[q[..., 1], q[..., 0]]-.3, s.high[q[..., 1], q[..., 0]]+1.)-P[:, 2][:, None, None]; H = np.where(ok, (t/climb(x)).max(2), 1e9).max(0)+.5; fine = H <= steep*R
        if not fine.any(): return None
        cost = np.where(fine, np.abs(R-like)/12+np.maximum(H, 0)/12+s.rng.random(128)*.8, 1e9); a = int(cost.argmin()); turn = np.abs(((code-a) % 16+8) % 16-8); b = int(np.where(turn > 4, cost, 1e8+cost).argmin()); b = b if cost[b] < 1e9 else a
        return tuple(int(c+(int(np.ceil(2*max(H[c], min(usual, steep*R[c]))-1e-6)) << 7)) for c in (a, b))
    # ---- what is put down
    def flock(s, kind, how, when, P, y=None, yaw=None, slope=None, room=None):
        P = np.asarray(P, float).reshape(-1, 2); c = np.round(P[0 if len(P) == 1 else int(np.hypot(*(P-P.mean(0)).T).argmin())]/GRID)*GRID; d = np.round((P-c)/.15); k = (np.abs(d) < 127).all(1); d = d[k]; q = c+d*.15
        if not len(q): return False
        y = s.base(q) if y is None else np.broadcast_to(np.asarray(y, float), (len(P),))[k]; y0 = np.round(y[(d == 0).all(1).argmax()], 2); dy = np.round((y-y0)/.02); k2 = np.abs(dy) < 127; d, dy, q = d[k2], dy[k2], q[k2]; far = np.unique([q[:, 0].argmin(), q[:, 0].argmax(), q[:, 1].argmin(), q[:, 1].argmax()])
        if (L := s.loops(np.c_[q, y0+dy*.02][far], kind)) is None: return False
        tail = np.c_[np.round(np.broadcast_to(yaw, len(P))/(2*np.pi)*256).astype(int) % 256-128, np.zeros((len(P), 2))][k][k2] if yaw is not None else np.c_[np.round(slope*100), np.floor(room*10+1e-6)][k][k2] if slope is not None else np.c_[np.zeros((len(P), 2)), np.floor(np.broadcast_to(room, len(P))*10)][k][k2]
        s.flocks.append((*c, y0, K[kind], how, W[when], L, np.c_[d, dy, tail])); return True
    def gather(s, c, mask, n, gap):
        """n places round c, about `gap` apart, in the mask."""
        r = int(np.ceil(np.sqrt(n)*1.1))+1; i, j = np.mgrid[-r:r+1, -r:r+1].reshape(2, -1); p = c+np.c_[i+j % 2*.5, j*.87]*gap*1.25+s.rng.uniform(-.17, .17, (len(i), 2))*gap; k = ((p >= 0) & (p < SRC)).all(1); p = p[k]; p = p[mask[p[:, 1].astype(int), p[:, 0].astype(int)]]
        return p[np.argsort(np.hypot(*(p-c).T)*s.rng.uniform(.6, 1.4, len(p)))[:n]]
    def flat(s, p, mask, most):
        """Birds that walk: slope of the drawn ground at each, and how far it is as good as a plane and free, up to `most` m (0 = nowhere). At the place that will be stored."""
        r = np.array([.3, .5, .8, 1.2, 1.8, 2.5, 3.]); r = r[r <= most]; a = np.arange(8)*np.pi/4; ring = np.stack([np.cos(a), np.sin(a)], 1)[None]*r[:, None, None]; q = p[:, None, None]+ring; z = s.base(q.reshape(-1, 2)).reshape(len(p), len(r), 8); z0 = s.base(p); u = np.stack([np.cos(a), np.sin(a)], 1)
        i = np.floor(q).astype(int).clip(0, SRC-1); free = mask[i[..., 1], i[..., 0]].all(2); g = np.round(np.einsum('nk,kd->nd', (z[:, 1]-z0[:, None])/r[1], u)/4, 2).clip(-1.2, 1.2); err = np.abs(z-z0[:, None, None]-np.einsum('nd,rkd->nrk', g, ring)).max(2); good = np.cumprod(free & (err < .018), 1).astype(bool); return g, np.where(good.any(1), r[good.sum(1)-1], 0)
    def walkers(s, kind, when, c, mask, n, gap, most, least=.3):
        p = s.gather(c, mask, n, gap)
        if not len(p): return False
        c = np.round(p[0]/GRID)*GRID; p = c+np.round((p-c)/.15)*.15; g, room = s.flat(p, mask, most); k = room >= least; k[0] = True if room[0] >= least else False
        if not k[0] or k.sum() < max(1, n//3): return False
        k = np.flatnonzero(k); P = p[k]; order = np.r_[0, 1+np.argsort(np.hypot(*(P[1:]-P[0]).T))]; P, g, room = P[order], g[k][order], room[k][order]; c = P[0]; d = np.round((P-c)/.15); y = s.base(P); m = (np.abs(d) < 127).all(1) & (np.abs(y-y[0]) < 2.4); P, y, g, room = P[m], y[m], g[m], room[m]
        L = s.loops(np.c_[P, y][np.unique([P[:, 0].argmin(), P[:, 0].argmax(), P[:, 1].argmin(), P[:, 1].argmax()])], kind)
        if L is None: return False
        y0 = round(float(y[0]), 2); s.flocks.append((*c, y0, K[kind], GROUND, W[when], L, np.c_[np.round((P-c)/.15), np.round((y-y0)/.02), np.round(g*100), np.floor(room*10+1e-6)])); return True
    def swimmers(s, kind, when, c, mask, level, n, gap):
        p = s.gather(c, mask, n, gap)
        if not len(p): return False
        d = s.shoreless[p[:, 1].astype(int), p[:, 0].astype(int)]; return s.flock(kind, SWIM, when, p, y=level, room=np.clip(d-1., .3, 3.))
    def row(s, kind, when, a, b, sag, n):
        m = (a+b)/2; m[2] -= sag; L = s.loops(np.array([a, b, m]) if not sag else m, kind)
        if L is None or not ((np.array([a, b])[:, :2] > -EDGE) & (np.array([a, b])[:, :2] < SRC+EDGE)).all(): return False
        s.lines.append((a, b, K[kind], sag, W[when], n, L)); return True
    def round_(s, kind, when, c, a, b, y, n):
        """y is raised over whatever stands inside the round."""
        r = int(np.ceil(max(a, b)))+10; u, v = np.floor(c).astype(int)+PAD; q = s.top[max(v-r, 0):v+r+1, max(u-r, 0):u+r+1]
        if min(u-r, v-r) < 0 or max(u+r, v+r) >= SRC+2*PAD: return False
        s.air.append((*c, max(y, float(q.max())+3), K[kind], W[when], n, a, b, s.rng.integers(256))); return True

def wires(src):
    """Power and telephone spans as drawn -> (n, 2, 3) ends, sag."""
    f = OUT/'wires'/f'{src}.bin'; h = json.loads((OUT/'wires/index.json').read_text())
    if src not in h['tiles']: return np.zeros((0, 2, 3)), np.zeros(0), np.zeros((0, 3))
    own = h['tiles'][src]; b = f.read_bytes(); V = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('type', 'u1'), ('next', 'u1')]), own['vertices']); Q = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('kind', 'u1'), ('yaw', 'u1'), ('h', 'u1'), ('flags', 'u1')]), own['poles'], own['vertices']*8)
    at = lambda p: p[:, [0, 2, 1]]*h['scale']-[h['pad'], h['pad'], 10]; P = at(V['p'].astype(float)); i = np.flatnonzero((V['next'] > 0) & np.isin(V['type'], (3, 4))); q = Q[Q['kind'] == 0]; a = -q['yaw']/256*2*np.pi; H = q['h']/10
    x, z = .72, .13; arm = np.c_[at(q['p'].astype(float))[:, :2]+np.c_[np.cos(a)*x+np.sin(a)*z, -np.sin(a)*x+np.cos(a)*z], q['p'][:, 1]*h['scale']-10+11.9875*H/12] if len(q) else np.zeros((0, 3))      # beside an insulator on the crossarm (models.ts, wood)
    return np.stack([P[i], P[i+1]], 1) if len(i) else np.zeros((0, 2, 3)), (V['next'][i]-1.)/100, arm
def lamps(src):
    """Top of the lamp heads (models.ts, lamp): x, z, y, heading of the arm."""
    f = poles(src); f = f[f['kind'] == 'lamp']; e0, n0 = parse(src); a = np.radians(f['heading']); h = f['height']/9; r = 2.2; return np.c_[f['x']-e0+np.sin(a)*r, n0+SRC-f['y']-np.cos(a)*r, f['z']+8.774*h, a-np.pi/2] if len(f) else np.zeros((0, 4))

def place(s):
    """All the rules of who is where."""
    rng, src = s.rng, s.src; box = shapely.box(s.e0, s.n0, s.e0+SRC, s.n0+SRC); clear = s.own-s.bare < .6; trunk = np.zeros((SRC, SRC), bool); D = s.D; inv = s.vec('osm_infrastructure', 60)
    if len(s.trees): k = s.trees[:, 3] > 2; trunk[s.trees[k, 1].astype(int).clip(0, SRC-1), s.trees[k, 0].astype(int).clip(0, SRC-1)] = True
    built = s.burn(footprints(src).geometry.make_valid().values, .8) if (WORK/'G5'/f'{src}_buildings.parquet').exists() else np.zeros((SRC, SRC), bool); held = s.burn(shapely.points(np.c_[poles(src)['x'], poles(src)['y']]), .8); solid = built | held | nd.binary_dilation(trunk, np.ones((3, 3)))
    lawn = s.isin('grass', 'lawn', 'boulevard', 'rough') & ~solid & ~s.wet; square = s.isin('plaza') & ~solid & clear; walk = s.isin('sidewalk', 'plaza') & ~solid & clear; sand = s.isin('sand', 'shingle') & ~solid & clear & ~s.wet
    use = s.vec('osm_land_use'); green = [g for n in ('city_parks_polygon_representation', 'by_parks', 'dnv_parks', 'ubc_park') if (t := s.vec(n)) is not None for g in t.geometry]+list(use.geometry[use['class'].isin(['park', 'golf_course', 'recreation_ground', 'cemetery', 'pitch', 'fairway', 'nature_reserve'])]) ; park = s.burn([g for g in shapely.make_valid(np.array(green, object)) if 'Polygon' in g.geom_type]) if green else np.zeros((SRC, SRC), bool)
    big = s.trees[s.trees[:, 3] > 15] if len(s.trees) else s.trees; wood = s.isin('wood'); woodland = nd.uniform_filter(wood.astype('f4'), 101) > .55; ha = lambda m: m.sum()/1e4
    docks = np.zeros((SRC, SRC), bool); V, F = D['shoreworks']
    if len(F): T = V[F][:, :, :2]; q = shapely.polygons(T*[1, -1]+[s.e0, s.n0+SRC]); docks = s.burn([g for g in q if g.area > .01], .3)
    s.shoreless = np.minimum(s.near(~s.wet), s.near(docks)); shore = s.near(s.wet); sea = s.water & ~s.lake; land = s.near(~s.wet); salt = ha(sea); f = s.vec('osm_water'); bridge = inv[inv['class'].eq('bridge')].geometry.values if len(inv) else []; under = s.burn(shapely.make_valid(np.array(list(bridge), object)), 2) if len(bridge) else np.zeros((SRC, SRC), bool); open_sea = sea & ~under & (s.own < 2.5)
    roost = box.distance(shapely.Point(ROOST)) < 700; far = lambda p: np.hypot(s.e0+p[0]-ROOST[0], s.n0+SRC-p[1]-ROOST[1])
    n_ = lambda x, most: int(min(most, np.floor(x+rng.random())))      # so many on average

    # on the ground: crows in twos and threes on every lawn, some on the pavement; pigeons on squares and at stations; geese on open lawns by the water; gulls on beaches and playing fields; starlings, sparrows, squirrels
    for c in s.pick(lawn & clear, n_(5+ha(lawn)*.45, 21), 50): s.walkers('crow', 'day', c, lawn, int(rng.choice([1, 2, 2, 3, 3, 5])), 3.4, 1.5)
    for c in s.pick(walk & (nd.uniform_filter(built.astype('f4'), 61) > .15), n_(ha(walk)*.4, 9), 80): s.walkers('crow', 'day', c, walk, int(rng.integers(1, 3)), 2.4, .8)
    trail = s.isin('path', 'trail', 'gravel') & park & ~solid & clear
    for c in s.pick(trail, n_(ha(trail)*1.6, 6), 110): s.walkers('crow', 'day', c, trail | lawn & clear, int(rng.choice([1, 1, 2, 3])), 1.8, .7)
    stops = inv[inv['class'].isin(['subway_station', 'railway_station', 'bus_station', 'ferry_terminal'])].geometry.centroid.values if len(inv) else []; station = s.burn(stops, 70) if len(stops) else np.zeros((SRC, SRC), bool); wide = nd.uniform_filter(walk.astype('f4'), 9) > .75
    for c in [*s.pick(square & wide, n_(ha(square)*2.5, 4), 110), *s.pick(walk & station & wide, 2*min(len(stops), 2), 70), *s.pick(walk & wide & (shore < 60), n_(ha(walk & (shore < 60))*1.5, 2), 150)]: s.walkers('pigeon', 'day', c, walk, int(rng.integers(7, 19)), .75, 1.2)
    tidy = s.isin('grass', 'lawn') & lawn & clear & park; meadow = tidy & (nd.uniform_filter(tidy.astype('f4'), 25) > .85) & (shore < 260)
    for c in s.pick(meadow, n_(ha(meadow)*.9, 4), 170, 1/(1+shore/60)): s.walkers('goose', 'day', c, tidy, int(rng.integers(8, 25)), 2.3, 1.2)
    beach = sand & (nd.uniform_filter(sand.astype('f4'), 9) > .7) & (shore < 60)
    for i, c in enumerate(s.pick(beach, n_(ha(beach)*3.4, 8), 70)): s.walkers('crow' if i % 3 == 1 else 'gull', 'day' if i % 3 == 1 else 'gulls', c, sand, int(rng.integers(1, 4) if i % 3 == 1 else rng.integers(3, 12)), 2., 1.2)
    fields = use[use['class'].eq('pitch')].geometry.values; field = (s.burn(shapely.make_valid(fields)) if len(fields) else np.zeros((SRC, SRC), bool)) & s.isin('grass', 'lawn') & clear
    for c in s.pick(field, n_(ha(field)*.35, 2), 250): s.walkers('gull', 'gulls', c, lawn & clear, int(rng.integers(6, 16)), 2.6, 1.5)
    for c in s.pick(lawn & clear, n_(ha(lawn)*.06, 3), 200): s.walkers('starling', 'day', c, lawn & clear, int(rng.integers(8, 17)), 1., .8)
    for c in s.pick(walk & (nd.uniform_filter(built.astype('f4'), 41) > .3), n_(ha(walk)*.5, 7), 90): s.walkers('sparrow', 'day', c, walk, int(rng.integers(3, 8)), .6, .5)
    if len(big):
        t = np.zeros((SRC, SRC), bool); t[big[:, 1].astype(int).clip(0, SRC-1), big[:, 0].astype(int).clip(0, SRC-1)] = True; d = s.near(t); m = lawn & park & (d > 1.5) & (d < 14)
        for c in s.pick(m, n_(ha(m)*1.2, 9), 45): s.walkers('squirrel', 'day', c, lawn, int(rng.integers(1, 3)), 6., 3., .8)
    fields = s.burn(shapely.make_valid(use.geometry[use['class'].isin(['farmland', 'meadow'])].values)) if len(use) else np.zeros((SRC, SRC), bool); fields &= s.isin('dirt', 'rough', 'grass') & clear & ~solid
    if s.n0 < 5451000 and s.e0 < 486000:      # the first of the snow geese reach the fields of Richmond at the end of September
        for c in s.pick(fields, n_(ha(fields)*.03, 1), 400): s.walkers('snowgoose', 'day', c, fields, 26, 1.8, 1.)
    # on the water
    dry = s.near(s.water) > 2      # a pond may overlap the sea by a pixel: there it lies under it
    for p, level in s.pond:
        m = s.burn([p.buffer(-1.5)]) & ~s.water & (s.shoreless > 1.6) if p.area < 4e4 else s.burn([p]) & ~s.water & (land < 45) & (s.shoreless > 1.6); m &= dry; a = p.area/1e4; got = 0
        for i, c in enumerate(s.pick(m, n_(.6+a*1.2, 7), 28)): kind = 'goose' if a > 1 and i % 4 == 2 else 'mallard' if i % 2 == 0 else 'hen'; got += s.swimmers(kind, 'always', c, m, level, int(rng.integers(3, 9)), 2.2 if kind == 'goose' else 1.5); kind == 'mallard' and s.swimmers('hen', 'always', c+1.2, m, level, int(rng.integers(2, 5)), 1.8)
        rim = s.burn([p]) & ~s.water & (land < 2.2) & (s.near(docks) > 6)
        if a > .8: [s.flock('heron', STAND, 'always', c, y=level-.16, yaw=rng.random()*7) for c in s.pick(rim & (s.near(s.isin('sidewalk', 'asphalt', 'path')) > 8), 1+(a > 8), 200)]
    calm = open_sea & (s.shoreless > 5) & (land < 90)
    for i, c in enumerate(s.pick(calm, n_(ha(calm)*.35, 7), 90)): kind = ['gull', 'goose', 'gull', 'mallard', 'cormorant'][i % 5]; s.swimmers(kind, 'always' if kind != 'gull' else 'gulls', c, calm, SEA, int(rng.integers(1, 4) if kind == 'cormorant' else rng.integers(3, 10)), 3.)
    for c in s.pick(open_sea & (s.shoreless > 22) & (land < 170), n_(salt*.03, 3), 260): s.swimmers('seal', 'always', c, open_sea & (s.shoreless > 20), SEA, int(rng.integers(1, 4)), 9.)
    shallow = sea & ~under & (land < 3.2) & (land > 1.) & (s.near(docks) > 8) & (s.near(sand | s.isin('rough', 'grass', 'moss', 'rock')) < 5) & (s.own < 1.6)
    for c in s.pick(shallow, n_(ha(shallow)*7, 3), 220): s.flock('heron', STAND, 'always', c, y=SEA-.16, yaw=rng.random()*7)

    # on wires, poles, lamps
    E, sag, arm = wires(src); inside = lambda p: (p[..., 0] >= 0) & (p[..., 0] < SRC) & (p[..., 1] >= 0) & (p[..., 1] < SRC)
    if len(E):
        k = np.flatnonzero((np.linalg.norm(E[:, 1]-E[:, 0], axis=1) > 12) & inside(E.mean(1))); got = 0
        for i in rng.permutation(k)[:120]:
            night = roost and far(E[i].mean(0)) < 750; n = int(rng.integers(6, 22)) if night else int(rng.choice([1, 2, 2, 3, 4, 9]))
            got += s.row('starling' if n == 9 and rng.random() < .5 else 'pigeon' if n == 9 else 'crow', 'roost' if night else 'day', *(e for e in E[i]), sag[i], n)
            if got >= (40 if roost else min(4+len(k)/45, 15)): break
    got = 0
    for p in rng.permutation(arm[inside(arm)] if len(arm) else arm)[:40]:
        got += s.flock('crow', STAND, 'day', p[:2], y=p[2], yaw=rng.random()*7)
        if got > 5: break
    L = lamps(src); L = L[inside(L)] if len(L) else L
    if len(L):
        d = shore[L[:, 1].astype(int), L[:, 0].astype(int)]; o = np.argsort(d*rng.uniform(.3, 1, len(L))); by = 0
        for i in o[:60]:
            if by < 11 and d[i] < 350: by += s.flock('gull', STAND, 'gulls', L[i, :2], y=L[i, 2], yaw=np.pi+rng.normal(0, .5))
        crows = 0
        for i in rng.permutation(len(L))[:25]:
            if crows < 5 and d[i] > 350: crows += s.flock('crow', STAND, 'day', L[i, :2], y=L[i, 2], yaw=L[i, 3]+rng.normal(0, 1))
    # on roofs, docks, seawalls and logs
    def rims(layers, least, tall=0.):
        R = np.concatenate([edges(*D[l], least) for l in layers]) if any(len(D[l][1]) for l in layers) else np.zeros((0, 2, 3)); R = R[inside(R).all(1)] if len(R) else R; m = R.mean(1); u, v = m[:, 0].astype(int), m[:, 1].astype(int); k = (s.own[v, u] < m[:, 2]+1.2) & (m[:, 2] > s.bare[v, u]+tall); return R[k]
    def free(R, *layers):
        """The highest thing drawn there is the edge itself, all along the stretch that row() is given and as it is stored."""
        e = R[:, 1]-R[:, 0]; e *= .15/np.linalg.norm(e, axis=1)[:, None]; a, b = (np.round(p/GRID)*GRID for p in (R[:, 0]+e, R[:, 1]-e)); q = a[:, None]+(b-a)[:, None]*np.linspace(0, 1, 13)[None, :, None]; return (np.abs(cast(q.reshape(-1, 3), *[s.tops[l] for l in layers]).reshape(-1, 13)-q[..., 2]) < .025).all(1)
    R = rims(['buildings', 'rooftops'], 1.2, 2.5)
    if len(R):
        m = R.mean(1); t = (R[:, 1]-R[:, 0])[:, :2]; L_ = np.hypot(*t.T); out = m[:, :2]+np.c_[-t[:, 1], t[:, 0]]/L_[:, None]*5; o = out.astype(int).clip(0, SRC-1); street = s.near(s.isin('sidewalk', 'asphalt', 'plaza'))[o[:, 1], o[:, 0]] < 3; high = m[:, 2]-s.bare[m[:, 1].astype(int), m[:, 0].astype(int)]; roosts = roost & (np.hypot(s.e0+m[:, 0]-ROOST[0], s.n0+SRC-m[:, 1]-ROOST[1]) < 650)
        o = np.argsort(rng.random(len(R))*np.where(street, .3, 1)*np.where(high > 30, 3, 1))[:260]; R, L_, high, roosts, m = R[o], L_[o], high[o], roosts[o], m[o]; k = free(R, *s.tops); R, L_, high, roosts, m = R[k], L_[k], high[k], roosts[k], m[k]; dense = nd.uniform_filter(built.astype('f4'), 201); most = 14; pigeons = gulls = crows = night = 0
        for (a, b), l, h, r, c in zip(R, L_, high, roosts, m):
            u, v = c[:2].astype(int); e = (b-a)/l*.15; a, b = a+e, b-e
            if r and night < 34 and l > 4: night += s.row('crow', 'roost', a, b, 0, int(min(l/.7, rng.integers(8, 26))))
            elif shore[v, u] < 500 and gulls < 9 and rng.random() < .6: gulls += s.row('gull', 'gulls', a, b, 0, int(min(1+l/2.5, rng.integers(1, 4))))
            elif dense[v, u] > .3 and l > 3 and pigeons < 6 and h < 28: pigeons += s.row('pigeon', 'day', a, b, 0, int(min(l/.45, rng.integers(3, 10))))
            elif crows < most and h < 40: crows += s.row('crow', 'day', a, b, 0, int(min(1+l/1.5, rng.choice([1, 1, 2, 2, 3]))))
    R = rims(['shoreworks'], .9)
    if len(R):
        R = R[rng.permutation(len(R))[:300]]; m = R.mean(1); R = R[(shore[m[:, 1].astype(int), m[:, 0].astype(int)] < 4)]; R = R[free(R, *s.tops)] if len(R) else R; g = c_ = 0
        for a, b in R:
            l = np.linalg.norm(b-a); e = (b-a)/l*.15; a, b = a+e, b-e; m = (a+b)/2; out_ = land[int(m[1]), int(m[0])] > 7
            if out_ and c_ < 6 and rng.random() < .5: c_ += s.row('cormorant', 'day', a, b, 0, int(min(1+l/1.6, rng.integers(1, 5))))
            elif g < 13: g += s.row('gull', 'gulls', a, b, 0, int(min(1+l/1.8, rng.integers(1, 5))))

    # in the air
    low = nd.maximum_filter(s.own[::10, ::10], 9).repeat(10, 0).repeat(10, 1); ones = np.ones((SRC, SRC), bool); waters = nd.uniform_filter(s.water.astype('f4'), 61); y = lambda c: float(s.bare[int(c[1]), int(c[0])])
    for c in s.pick((waters > .15) & (waters < .97), n_(min(salt*.12, 4)+1, 5) if salt > 1 else 0, 160): a = rng.uniform(13, 34); s.round_('gull', 'gulls', c, a, a*rng.uniform(.7, 1), y(c)+rng.uniform(9, 40), int(rng.choice([1, 1, 2, 3])))
    for c in s.pick(~s.water, 2 if ha(~s.water) > 60 else 0, 400): a = rng.uniform(16, 34); s.round_('gull', 'gulls', c, a, a*.9, y(c)+rng.uniform(35, 70), int(rng.integers(1, 3)))
    for c in s.pick(~s.water & (low-s.bare < 45), n_(ha(~s.water)/32, 7), 180): a = rng.uniform(40, 130); s.round_('crow', 'day', c, a, a*rng.uniform(.45, .9), y(c)+rng.uniform(18, 34), int(rng.choice([1, 2, 2, 3])))
    for c in s.pick(nd.uniform_filter(built.astype('f4'), 101) > .3, n_(ha(built)/9, 3), 350): a = rng.uniform(26, 42); s.round_('pigeon', 'day', c, a, a*.75, y(c)+15, int(rng.integers(7, 15)))
    for c in s.pick(~s.water & (low-s.bare < 30), 1 if ha(lawn) > 5 and rng.random() < .6 else 0, 500): a = rng.uniform(34, 55); s.round_('starling', 'day', c, a, a*.6, y(c)+16, int(rng.integers(14, 25)))
    steep = np.ptp(s.bare[::50, ::50]) > 60; wild = ha(woodland)
    if (wild > 6 or salt > 60 and ha(wood) > 1) and rng.random() < .75+(wild > 25):
        for c in s.pick(woodland if wild > 6 else wood, 1, 1): s.round_('eagle', 'day', c, a := rng.uniform(42, 75), a*.9, y(c)+rng.uniform(110, 210), int(rng.integers(1, 3)))
    if (wild > 10 or steep or ha(tidy) > 12) and rng.random() < .7:
        for c in s.pick(woodland | tidy, 1, 1): s.round_('hawk', 'day', c, a := rng.uniform(34, 60), a*.9, y(c)+rng.uniform(65, 140), 1)
    span = under & s.water
    if span.sum() > 400:
        d = s.near(span); m = open_sea & (d > 24) & (d < 48) & (nd.maximum_filter(s.own, 41) < 3)
        for c in s.pick(m, 2, 150): a = rng.uniform(10, 13); s.round_('swallow', 'day', c, a, a*.7, SEA+rng.uniform(3.5, 6), int(rng.integers(4, 7)))
    if roost:      # tens of thousands circle here before they settle
        for c in s.pick(~s.water & (np.hypot(s.e0+np.arange(SRC)[None]-ROOST[0], s.n0+SRC-np.arange(SRC)[:, None]-ROOST[1]) < 420) & (low-s.bare < 40), 8, 90): a = rng.uniform(30, 75); s.round_('crow', 'dusk', c, a, a*rng.uniform(.6, .95), y(c)+rng.uniform(22, 48), 45)

    # by night, in the big woods: a raccoon, a coyote
    if ha(woodland) > 25:
        ok = s.isin('wood', 'trail', 'path', 'grass', 'rough', 'dirt', 'lawn', 'gravel') & ~solid & ~s.wet; t = np.arange(32)/32*2*np.pi; edge = (nd.uniform_filter(s.isin('trail', 'path', 'gravel').astype('f4'), 31) > .02) & ok; got = {'raccoon': 0, 'coyote': 0}
        for c in s.pick(edge, 400, 25):
            kind = 'raccoon' if got['raccoon'] <= got['coyote'] else 'coyote'; r = rng.uniform(7, 10) if kind == 'raccoon' else rng.uniform(13, 18); r = r*(1+.22*np.sin(2*t+rng.random()*7)+.1*np.sin(3*t+rng.random()*7)); p = c+np.c_[np.cos(t), np.sin(t)]*r[:, None]
            if (p < 1).any() or (p > SRC-1).any() or got[kind] > 1: continue
            p = np.round(p/GRID)*GRID; q = (p[:, None]+(np.roll(p, -1, 0)-p)[:, None]*np.array([0, .25, .5, .75])[:, None]); i = q.astype(int); z = s.base(q.reshape(-1, 2)).reshape(32, 4)
            if not ok[i[..., 1], i[..., 0]].all() or np.abs(z-(z[:, :1]+(np.roll(z[:, 0], -1)-z[:, 0])[:, None]*np.array([0, .25, .5, .75]))).max() > .028: continue
            s.tracks.append((np.c_[p, z[:, 0]], K[kind], W['night'])); got[kind] += 1

def run(src):
    t = time.time(); s = Tile(src); place(s); q = lambda p: np.round((np.asarray(p, float).reshape(-1, 3)-[-EDGE, -EDGE, s.low])/[GRID, GRID, .01]).astype(int)[:, [0, 2, 1]]; out = {}      # stored as x, y, z
    if s.flocks: out |= {'at': q([f[:3] for f in s.flocks]), 'what': np.array([(*f[3:6], len(f[7])) for f in s.flocks], 'u1'), 'loop': np.array([f[6] for f in s.flocks], 'u2'), 'm': np.concatenate([f[7] for f in s.flocks])[:, [0, 1, 2, 3, 4, 5]].astype('i1')}
    if s.lines: out |= {'line': q([p for l in s.lines for p in l[:2]]).reshape(-1, 6), 'line_what': np.array([(l[2], round(l[3]/.05), l[4], l[5]) for l in s.lines], 'u1'), 'line_loop': np.array([l[6] for l in s.lines], 'u2')}
    if s.air: out |= {'air': q([a[:3] for a in s.air]), 'air_what': np.array([(a[3], a[4], a[5], round(a[6]/2), round(a[7]/2), a[8]) for a in s.air], 'u1')}
    if s.tracks: out |= {'track': q(np.concatenate([r[0] for r in s.tracks])), 'track_what': np.array([r[1:] for r in s.tracks], 'u1')}
    for k in ('at', 'line', 'air', 'track'):
        if k in out: assert out[k].min() >= 0, (src, k, out[k].min()); out[k] = out[k].astype('u2' if out[k].max() < 65536 else 'u4')          # u4: a mountainside that climbs more than 655 m
    n = table.write('nature', src, out, {'low': s.low}, {'kinds': KINDS, 'when': WHEN, 'radii': RADII.tolist(), 'ways': ways()}) or 0; many = {}
    for k, m in [(f[3], len(f[7])) for f in s.flocks]+[(l[2], l[5]) for l in s.lines]+[(a[3], a[5]) for a in s.air]+[(r[1], 1) for r in s.tracks]: many[KINDS[k]] = many.get(KINDS[k], 0)+m
    f = OUT/'nature'/f'{src}.bin'; print(src, f'{time.time()-t:.0f} s, {n} bytes, {len(zlib.compress(f.read_bytes(), 9)) if n else 0} zipped;', len(s.flocks), 'flocks,', len(s.lines), 'rows,', len(s.air), 'in the air;', many, flush=True)

# ---- the region's flyways
# kind, when (dusk: towards the roost, at dawn the other way), birds abreast and in length: metres between two birds, or [V formations, birds in each]; the line in map metres
WAYS = [('crow', 'dusk', 1.12, [(487900, 5461300), (489300, 5460700), (491500, 5460500), (493600, 5459600), (495800, 5458300), (497900, 5457000), ROOST]), ('crow', 'dusk', 0.91, [(483000, 5456900), (486500, 5457000), (489800, 5456700), (492600, 5456300), (495400, 5456300), (497700, 5455900), ROOST]),
        ('crow', 'dusk', 1.19, [(484600, 5453300), (488300, 5453200), (491900, 5453700), (494900, 5454700), (497600, 5455500), ROOST]), ('crow', 'dusk', 1.26, [(486500, 5447800), (489800, 5449600), (493200, 5451600), (496300, 5453700), (498300, 5455200), ROOST]),
        ('crow', 'dusk', 1.19, [(491500, 5464600), (494200, 5463000), (496700, 5460700), (498500, 5458500), (499500, 5457200), ROOST]), ('crow', 'dusk', 1.4, [(507900, 5456300), (505200, 5455800), (502300, 5455700), ROOST]), ('crow', 'dusk', 1.4, [(507200, 5449800), (504600, 5451900), (501800, 5453800), (500200, 5455100), ROOST]),
        ('goose', 'day', [3, 17], [(501300, 5455000), (497600, 5457300), (494800, 5459300), (492300, 5460500), (489500, 5460300), (487400, 5458700), (484200, 5458300)]), ('goose', 'day', [2, 11], [(488100, 5464200), (488300, 5461700), (488700, 5459600), (489000, 5457900), (486200, 5457900), (482800, 5458700)]), ('goose', 'day', [2, 21], [(501600, 5454700), (500300, 5453300), (498700, 5450300), (495700, 5448700), (490900, 5449800), (486200, 5450400)]),
        ('snowgoose', 'day', [2, 25], [(480200, 5452800), (483000, 5449700), (485600, 5446600), (488400, 5444200)])]
def heights():
    """Top of whatever stands, 50 m squares, by a tile at a time: buildings, trees on the ground."""
    @lru_cache(None)
    def f(src):
        g = WORK/'dtm'/f'{src}.npy'
        if not g.exists(): return np.zeros((30, 30))
        d = np.flipud(np.load(g)[64:1564, 64:1564]).reshape(30, 50, 30, 50).max((1, 3)).astype('f8'); T = standing(src); e0, n0 = parse(src); h = np.zeros((30, 30)); u = lambda x, y: (np.clip((n0+SRC-y)//50, 0, 29).astype(int), np.clip((x-e0)//50, 0, 29).astype(int))
        if len(T): np.maximum.at(h, u(T[:, 0], T[:, 1]), T[:, 3])
        d += h; b = WORK/'G5'/f'{src}_buildings.parquet'
        if b.exists():
            b = gpd.read_parquet(b, columns=['geometry', 'roof_max'])
            if len(b): q = shapely.bounds(b.geometry.values); [np.maximum.at(d, u(q[:, i], q[:, j]), b.roof_max.to_numpy()) for i in (0, 2) for j in (1, 3)]
        return d
    return f
def ways():
    """-> [{kind, when, gap or flocks and birds, turns: how often an hour a bird passes the whole line, long: m, at: [x, y, z in world metres] * 64, evenly spaced}]"""
    f = WORK/'life/birds/ways.json'; f.parent.mkdir(parents=True, exist_ok=True); held = lock('nature_ways')      # noqa: kept until return
    if f.exists(): return json.loads(f.read_text())
    H = heights(); out = []
    for kind, when, many, line in WAYS:
        p = np.array(line, float)
        for _ in range(4): p = np.r_[p[:1], np.stack([p[:-1]*.75+p[1:]*.25, p[:-1]*.25+p[1:]*.75], 1).reshape(-1, 2), p[-1:]]          # corners cut until it is a curve
        l = shapely.LineString(p); s = np.arange(0, l.length, 25.); q = shapely.get_coordinates(shapely.line_interpolate_point(l, s)); h = np.zeros(len(q))
        for a in (-75, 0, 75):
            for b in (-75, 0, 75):
                e, n = q[:, 0]+a, q[:, 1]+b; h = np.maximum(h, [H(f'{int((x-478500)//1500*1500+478500)}_{int((y-5442000)//1500*1500+5442000)}')[29-int(((y-5442000) % 1500)//50), int(((x-478500) % 1500)//50)] for x, y in zip(e, n)])
        wide = nd.maximum_filter1d(h, 25)+(16 if kind == 'crow' else 55); y = np.maximum(nd.gaussian_filter1d(wide, 14), h+12); x = np.linspace(0, l.length, 64); g = shapely.get_coordinates(shapely.line_interpolate_point(l, x)); v = 11.5 if kind == 'crow' else 16.
        if kind == 'crow': y = np.where(l.length-s < 900, np.maximum(h+12, y-(900-(l.length-s))/900*25), y)
        y = np.maximum(np.interp(x, s, nd.maximum_filter1d(y, 13)), 25)
        out.append({'kind': K[kind], 'when': W[when], 'gap': many if kind == 'crow' else 0, 'flocks': 0 if kind == 'crow' else many[0], 'birds': 0 if kind == 'crow' else many[1], 'turns': round(3600*v/l.length), 'long': round(l.length, 1), 'at': [[round(a-ORIGIN[0]), round(float(c), 1), round(ORIGIN[1]-b)] for (a, b), c in zip(g, y)]})
    f.write_text(json.dumps(out, separators=(',', ':'))); return out

# ---- the check: from the published file alone, against what is drawn
def check(src):
    d = table.read('nature', src); h = json.loads((OUT/'nature/index.json').read_text())
    if not d: print(src, 'empty'); return True
    low = h['tiles'][src]['low']; at = lambda p: p.reshape(-1, 3)[:, [0, 2, 1]]*[GRID, GRID, .01]+[-EDGE, -EDGE, low]; s = Tile(src); bad = []; loops = []; say = []
    def off(name, e, most): e = np.abs(e); say.append(f'{name} {len(e)}, off by {e.max(initial=0)*100:.1f} cm at most'); (e > most).any() and bad.append((name, int((e > most).sum())))
    if 'at' in d:
        P, w = at(d['at']), d['what']; i = np.repeat(np.arange(len(P)), w[:, 3]); m = d['m'].astype(float); assert len(m) == len(i); Q = P[i]+np.c_[m[:, :2]*.15, m[:, 2]*.02]; how = w[i, 1]; loops += list(zip(Q, d['loop'][i])); g = how == GROUND
        if g.any():
            a = np.arange(6)*np.pi/3; r = np.stack([np.cos(a), np.sin(a)], 1)*m[g, 5][:, None, None]/10; q = np.concatenate([Q[g][:, None, :2], Q[g][:, None, :2]+r], 1); y = Q[g][:, 2][:, None]+np.einsum('nkd,nd->nk', q-q[:, :1], m[g, 3:5]/100); z = s.base(q.reshape(-1, 2)).reshape(y.shape); paved = s.paving(q.reshape(-1, 2)).reshape(y.shape); off('birds that walk', y-z, .03); print('   of them over the drawn paving:', int((paved > -9).any(1).sum()))
        k = how == SWIM
        if k.any(): u, v = Q[k, 0].astype(int).clip(0, SRC-1), Q[k, 1].astype(int).clip(0, SRC-1); level = np.where(s.water[v, u], SEA, np.nan); [np.copyto(level, l, where=shapely.contains_xy(p, s.e0+Q[k, 0], s.n0+SRC-Q[k, 1]) & np.isnan(level)) for p, l in s.pond]; off('swimmers', np.nan_to_num(Q[k, 2]-level, nan=9), .03)
        k = (how == STAND) & (w[i, 0] != K['heron'])
        if k.any(): from_ = np.r_[lamps(src)[:, :3], wires(src)[2]]; e = np.array([np.linalg.norm(from_-p, axis=1).min() for p in Q[k]]); off('on lamps and poles', e, .03)
        k = (how == STAND) & (w[i, 0] == K['heron']); print('   herons:', int(k.sum()), 'in the water:', int(s.wet[Q[k, 1].astype(int), Q[k, 0].astype(int)].sum()))
    if 'line' in d:
        A, B = at(d['line'][:, :3]), at(d['line'][:, 3:]); w = d['line_what']; t = np.linspace(0, 1, 7)[None, :, None]; X = A[:, None]+(B-A)[:, None]*t; sag = w[:, 1] > 0; loops += [(p, l) for a, b, g, l in zip(A, B, w[:, 1]*.05, d['line_loop']) for p in ((a+b)/2-[0, 0, g],)]; e = X[~sag].reshape(-1, 3); off('on edges', cast(e, *s.tops.values())-e[:, 2], .03) if len(e) else None
        E, g, _ = wires(src); [bad.append(('no such wire', int(i))) for i in np.flatnonzero(sag) if np.abs(E-np.stack([A[i], B[i]])).max((1, 2)).min() > .02]; say.append(f'on wires {int(sag.sum())} rows')
    B = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet', columns=['geometry', 'roof_max']) if (WORK/'G5'/f'{src}_buildings.parquet').exists() else gpd.GeoDataFrame({'geometry': [], 'roof_max': []}); tree = shapely.STRtree(B.geometry.values); top = B.roof_max.to_numpy(); T = s.trees; crowns = shapely.STRtree(shapely.points(T[:, :2])) if len(T) else None; hit = trees = n = 0; x = np.linspace(0, 1, 121)[2:-2]
    def clash(X):
        """-> points inside a building, inside a crown (taken as a cone from its full width at .4 of its height)"""
        i, b = tree.query(shapely.points(s.e0+X[:, 0], s.n0+SRC-X[:, 1]), predicate='intersects'); a = (X[i, 2] < top[b]-.05); c = 0
        if a.any(): a[a] = s.tops['buildings'](X[i[a]]) > X[i[a], 2]+.05          # under the highest roof, but over the lower part it is above
        if crowns is not None: i, k = crowns.query(shapely.buffer(shapely.points(X[:, :2]), .01), predicate='dwithin', distance=3.5); r = np.hypot(*(X[i, :2]-T[k, :2]).T); y0 = s.bare[T[k, 1].astype(int).clip(0, SRC-1), T[k, 0].astype(int).clip(0, SRC-1)]; up = (X[i, 2]-y0)/T[k, 3]; c = int(((up < 1) & (up > .3) & (r < T[k, 2]*np.clip((1-up)/.6, 0, 1)*.8)).sum())
        return int(a.sum()), c
    for p, codes in loops:
        for c in codes:
            if c == 65535: continue
            u, v, y = arc(int(c), x); a, b = clash(np.c_[p[0]+u, p[1]+v, p[2]+y]); hit += a > 0; trees += b > 0; n += 1
    say.append(f'{n} rounds from a perch: {hit} touch a building, {trees} a tree'); hit and bad.append(('rounds through buildings', hit))
    if 'air' in d:
        P, w = at(d['air']), d['air_what'].astype(float); t = np.linspace(0, 2*np.pi, 73); turn = w[:, 5]*np.pi/256; h2 = 0
        for p, a, b, r in zip(P, w[:, 3]*2, w[:, 4]*2, turn): X, Z = a*np.cos(t), b*np.sin(t); a_, b_ = clash(np.c_[p[0]+X*np.cos(r)-Z*np.sin(r), p[1]+X*np.sin(r)+Z*np.cos(r), np.full(73, p[2])]); h2 += a_ > 0; trees += b_ > 0
        say.append(f'{len(P)} rounds in the air: {h2} touch a building'); h2 and bad.append(('air through buildings', h2))
    print(src, 'BAD' if bad else 'ok', bad or '', '; '.join(say), flush=True); return not bad
if __name__ == '__main__':
    a = sys.argv[1:]; ok = [check(s) for s in a if s != '--check'] if '--check' in a else [run(s) for s in a]
    if '--check' in a and not all(ok): sys.exit(1)
