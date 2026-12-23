"""Asserts on the published files that no trunk stands where none can, that trunks and crowns have believable sizes, and that no crown fills a house:
python -m pipeline.trees.check SRC [SRC ...]"""
import sys, json, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK, OUT, SRC, parse
from pipeline.streets.ways import of
from pipeline.water.mask import masks
from pipeline.trees.detect import buildings, vec
from pipeline.trees.kinds import FIRST, conifer
from pipeline.trees.read import REC, SCALE, H, RAD, trunk

def check(src):
    if not (OUT/'trees'/f'{src}.bin').exists(): return print(src, 'no trees')
    r = np.fromfile(OUT/'trees'/f'{src}.bin', REC); e0, n0 = parse(src); W = of(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)
    if not len(r): print(src, 'no trees'); return True
    p = np.c_[e0+r['x']*SCALE, n0+SRC-r['z']*SCALE]; h, rad, d = r['height']*H, r["radius"]*RAD, trunk(r)
    def inside(g):
        g = [q for q in np.atleast_1d(np.asarray(g, object)) if q is not None and not q.is_empty]
        if not g: return 0
        return len(np.unique(shapely.STRtree(shapely.points(p)).query(g, predicate='contains')[1]))
    play = vec('osm_land_use', box); play = play[play['class'].isin(['pitch', 'track', 'tee', 'green', 'bunker', 'fairway']) & play.geom_type.str.contains('Polygon')]
    wet = masks(src)[0]; j, i = (np.clip(np.round(p[:, k]-o).astype(int), 0, wet.shape[1-k]-1) for k, o in ((0, e0), (1, n0)))
    walls = buildings(src).geometry.values; tree = shapely.STRtree(shapely.get_parts(np.asarray(walls, object))); gap = np.full(len(p), 99.)
    if len(tree): (k, _), q = tree.query_nearest(shapely.points(p), max_distance=30, all_matches=False, return_distance=True); gap[k] = q
    near = W.closed.buffer(1.5)
    bad = dict(road=inside(W.closed), lane=inside(shapely.get_parts(W.lanes)), service=inside(shapely.get_parts(W.service)), trail=inside(shapely.get_parts(W.trail)), path=inside([W.path, W.bike, W.gravel, W.board, W.side]),
               sidewalk=inside(W.paved.difference(near)), field=inside(shapely.buffer(play.geometry.values, -.8)), building=inside(walls), water=int(wet[i, j].sum()),
               closer_than_1_5=len(cKDTree(p).query_pairs(1.4)), crown_deep_in_wall=int((rad > np.maximum(gap+1.2, .5*rad+1.5)).sum()), old_file=int((r['kind'] < FIRST).sum()))
    s = json.loads((WORK/'C2'/f'{src}.json').read_text()); street = np.isin(np.arange(len(p)), []) if W.boulevard.is_empty else shapely.contains_xy(W.boulevard, p[:, 0], p[:, 1])
    print(src, 'trees', len(r), bad, 'conifers', int(conifer(r['kind']).sum()), 'in boulevards', int(street.sum()),
          'trunk cm 50/95/99 %', np.percentile(d*100, [50, 95, 99]).round().astype(int).tolist(), 'of street trees', np.percentile(d[street]*100, [50, 95, 99]).round().astype(int).tolist() if street.any() else '-',
          'height m', np.percentile(h, [50, 95, 99]).round().astype(int).tolist(), 'tall (> 20 m) within 3 m of a wall', int(((h > 20) & (gap < 3)).sum()), {k: s[k] for k in ('moved', 'mean_shift', 'dropped_no_ground', 'dropped_crowded')}, flush=True)
    if any(bad.values()): print('  WRONG', {k: v for k, v in bad.items() if v})
    return not any(bad.values())

if __name__ == '__main__':
    if not all([check(src) for src in sys.argv[1:]]): sys.exit(1)
