"""Floating docks / low piers -> a GLB, plus the sea level. usage: python -m pipeline.water.pack SRC"""
import sys, json, numpy as np, shapely
from scipy import ndimage as nd
from pipeline.common.grid import OUT
from pipeline.common import tiles
from pipeline.water.mask import masks
def run(src):
    water, pier, low, level = masks(src); out = OUT/'water'; P, N = [], []
    lab, n = nd.label(pier)
    for k, sl in enumerate(nd.find_objects(lab), 1):
        m = lab[sl] == k; top = float(np.clip(np.median(low[sl][m & np.isfinite(low[sl])]), .7, 1.4))
        runs = np.diff(np.pad(m, ((0, 0), (1, 1))).astype('i1')); r, a = np.nonzero(runs == 1); _, b = np.nonzero(runs == -1)
        x0, y0 = sl[1].start-.5, sl[0].start-.5; poly = shapely.union_all(shapely.box(x0+a, y0+r, x0+b, y0+r+1)).simplify(1.2)
        for g in shapely.get_parts(poly):
            g = shapely.geometry.polygon.orient(g)  # outer ring CCW, holes CW
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
                p = np.array(shapely.geometry.polygon.orient(t).exterior.coords)[:3]
                P += [(x, top, -y) for x, y in p]; N += [(0, 1, 0)]*3
            for ring in [g.exterior, *g.interiors]:
                q = np.array(ring.coords)
                for (ax, ay), (bx, by) in zip(q[:-1], q[1:]):
                    d = np.array([by-ay, 0, bx-ax]); d /= np.linalg.norm(d) or 1
                    A, B, C, D = (ax, 0, -ay), (bx, 0, -by), (bx, top, -by), (ax, top, -ay); P += [A, B, C, A, C, D]; N += [tuple(d)]*6
    if P: tiles.glb(out/f'{src}.glb', [{'POSITION': np.array(P, 'f4'), 'NORMAL': (np.array(N)*127).round().astype('i1'), 'indices': np.arange(len(P), dtype='u4')}], src)
    idx = out/'index.json'; old = json.loads(idx.read_text()) if idx.exists() else {'tiles': []}
    idx.write_text(json.dumps({'level': round(level if level is not None else old.get('level', .29), 3), 'tiles': sorted(set(old['tiles']) | ({src} if P else set()))}))
    print('water m2', int(water.sum()), 'pier m2', int(pier.sum()), 'piers', n, 'tris', len(P)//3, 'level', level)
if __name__ == '__main__': run(sys.argv[1]); tiles.compress(OUT/'water')
