"""Lakes, ponds and swimming pools -> one small GLB per source tile (viewer/src/layers/water.ts draws them and the sea). usage: python -m pipeline.water.pack SRC"""
import sys, json, numpy as np, shapely
from pipeline.common.grid import OUT, SRC, parse, corner
from pipeline.common import tiles
from pipeline.water.ponds import ponds
LEVEL = .29             # the sea: the harbour's in the scan
DEEP, POOL, STONE = (30, 74, 66), (60, 178, 190), (172, 168, 158)      # COLOR_0: linear water colour x 255; alpha 0 = stone, 128 = pool, 255 = pond
def flat(g, z, col, a, out):
    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
        q = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]; out[0].append(np.c_[q, np.full(3, z)]); out[1].append(np.tile((*col, a), (3, 1)))
def build(src, tmp):
    e0, n0 = parse(src); out = [], []; size = 12; box = shapely.box(e0, n0, e0+SRC, n0+SRC); n = 0
    for p, z, pool in ponds(src):
        if pool:
            if not box.contains(p.centroid): continue
            n += 1; flat(p.simplify(.1), z, POOL, 128, out); flat(p.buffer(.45, join_style='mitre', mitre_limit=2).difference(p.simplify(.1)), z+.03, STONE, 0, out)
        else:
            size = max(size, float(np.hypot(*np.subtract(p.bounds[2:], p.bounds[:2]))))
            for q in shapely.get_parts(p.buffer(1.2).simplify(.3).intersection(box)):      # a little into the bank: terrain/pack.py sinks the bed, the ground cuts the edge
                if q.geom_type == 'Polygon': flat(q, z, DEEP, 255, out)
    if not out[0]: return None
    P = np.concatenate(out[0]); P = np.c_[P[:, 0]-e0, P[:, 2], n0-P[:, 1]]; m = {'POSITION': P.astype('f4'), 'NORMAL': np.tile(np.array([0, 127, 0], 'i1'), (len(P), 1)), 'COLOR_0': np.concatenate(out[1]).astype('u1'), 'indices': np.arange(len(P), dtype='u4')}
    tiles.glb(tmp/'0'/f'{src}.glb', [m], src); o = np.array(corner(src)); print(src, 'pools', n, 'triangles', len(P)//3); return tiles.near(tiles.node(P.min(0)+o-.1, P.max(0)+o+.1, 0, f'0/{src}.glb'), size)
if __name__ == '__main__':
    (OUT/'water').mkdir(exist_ok=True); (OUT/'water/index.json').write_text(json.dumps({'level': LEVEL})); tiles.publish('ponds', sys.argv[1], lambda tmp: build(sys.argv[1], tmp))
