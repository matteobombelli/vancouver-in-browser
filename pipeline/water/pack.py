"""Lakes, ponds, rivers and swimming pools -> one small GLB per source tile (viewer/src/layers/water.ts draws them and the sea). usage: python -m pipeline.water.pack SRC"""
import sys, json, numpy as np, shapely
from scipy.ndimage import gaussian_filter, map_coordinates
from pipeline.common.grid import OUT, SRC, parse, corner
from pipeline.common import tiles
from pipeline.common.region import region
from pipeline.water.ponds import ponds
from pipeline.water.rivers import surface
LEVEL = .29             # the sea: the harbour's in the scan
DEEP, POOL, STONE, BROOK = (30, 74, 66), (60, 178, 190), (172, 168, 158), (44, 78, 62)      # COLOR_0: linear water colour x 255; alpha 0 = stone, 128 = pool, 255 = pond, 195-255 = river, whiter the lower
def flat(g, z, col, a, out):
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
        q = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]; out[0].append(np.c_[q, np.full(3, z)]); out[1].append(np.tile((*col, a), (3, 1)))
def river(src, out, step=5.):
    """The sloping surface of the rivers, in cells of 5 m; the steeper, the whiter (alpha: 255 smooth, 195 rapids). -> cells"""
    U, S = surface(src); e0, n0 = parse(src); box = shapely.box(e0, n0, e0+SRC, n0+SRC)
    if U is None: return 0
    q = U.buffer(1.2).simplify(.3).intersection(box); a, b, c, d = q.bounds if not q.is_empty else (0, 0, 0, 0); x, y = np.meshgrid(np.arange(np.floor((a-e0)/step), np.ceil((c-e0)/step))*step+e0, np.arange(np.floor((b-n0)/step), np.ceil((d-n0)/step))*step+n0); cells = shapely.box(x, y, x+step, y+step).ravel()
    shapely.prepare(q); cells = cells[shapely.intersects(q, cells)]; at = lambda A, p: map_coordinates(A, [p[:, 1]-n0, p[:, 0]-e0], order=1, mode='nearest'); Z = np.where(np.isfinite(S), S, 0); gy, gx = np.gradient(gaussian_filter(Z, 2)); steep = np.hypot(gx, gy); n = 0
    rough = gaussian_filter(np.random.default_rng(e0*7+n0).random(S.shape), 2.); rough = (rough-rough.mean())/rough.std()
    for g in shapely.get_parts(shapely.intersection(cells, q)):
        if g.geom_type != 'Polygon' or g.area < .05: continue
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            p = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]; z = at(Z, p)
            if z.min() < .3: continue          # there the sea is drawn
            w = np.clip((at(steep, p)-.008)/.075+.12*at(rough, p), 0, 1); n += 1; out[0].append(np.c_[p, z]); out[1].append(np.c_[np.tile(BROOK, (3, 1)), 255-60*w])
    return n
def beyond(src):
    """Tiles next to this one that are not in the region: a lake that goes on there is drawn from here, over the backdrop (each such tile from one side only)."""
    T = set(region()); at = lambda t, i, j: f'{parse(t)[0]+i*SRC}_{parse(t)[1]+j*SRC}'; side = (-1, 0), (0, -1), (1, 0), (0, 1)
    return [t for t in (at(src, *d) for d in side) if t not in T and next(at(t, *d) for d in side if at(t, *d) in T) == src]
def build(src, tmp):
    e0, n0 = parse(src); out = [], []; size = 12; box = shapely.box(e0, n0, e0+SRC, n0+SRC); n = 0
    own = shapely.union_all([box, *(shapely.box(*parse(t), parse(t)[0]+SRC, parse(t)[1]+SRC) for t in beyond(src))])
    for p, z, pool in ponds(src):
        if pool:
            if not box.contains(p.centroid): continue
            n += 1; flat(p.simplify(.1), z, POOL, 128, out); flat(p.buffer(.45, join_style='mitre', mitre_limit=2).difference(p.simplify(.1)), z+.03, STONE, 0, out)
        else:
            size = max(size, float(np.hypot(*np.subtract(p.bounds[2:], p.bounds[:2]))))
            for q in shapely.get_parts(p.buffer(1.2).simplify(.3).intersection(own)):      # a little into the bank: terrain/pack.py sinks the bed, the ground cuts the edge
                if q.geom_type == 'Polygon': flat(q, z, DEEP, 255, out)
    cells = river(src, out)
    if cells: size = max(size, 700)
    if not out[0]: return None
    P = np.concatenate(out[0]); P = np.c_[P[:, 0]-e0, P[:, 2], n0-P[:, 1]]; m = {'POSITION': P.astype('f4'), 'NORMAL': np.tile(np.array([0, 127, 0], 'i1'), (len(P), 1)), 'COLOR_0': np.concatenate(out[1]).astype('u1'), 'indices': np.arange(len(P), dtype='u4')}
    tiles.glb(tmp/'0'/f'{src}.glb', [m], src); o = np.array(corner(src)); print(src, 'pools', n, 'river', cells, 'triangles', len(P)//3); return tiles.near(tiles.node(P.min(0)+o-.1, P.max(0)+o+.1, 0, f'0/{src}.glb'), size)
if __name__ == '__main__':
    (OUT/'water').mkdir(exist_ok=True); (OUT/'water/index.json').write_text(json.dumps({'level': LEVEL})); tiles.publish('ponds', sys.argv[1], lambda tmp: build(sys.argv[1], tmp))
