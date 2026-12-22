"""Asserts what the user asked for, on the published files: python -m pipeline.trees.check SRC [SRC ...]"""
import sys, json, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK
from pipeline.streets.pack import vectors, surfaces, U
from pipeline.ground.paint import LANE_HALF
from pipeline.water.mask import masks
from pipeline.trees.detect import buildings
from pipeline.trees.read import standing

def check(src):
    t = standing(src); p = t[:, :2]; load, r = vectors(src); _, closed, _ = surfaces(load, r)
    par = load('city_property_parcel_polygons'); parcels = U(par[par.geom_type.str.contains('Polygon')].geometry)
    lanes = U(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF)).difference(parcels)
    def inside(g):
        shapely.prepare(g); return int(shapely.contains_xy(g, p[:, 0], p[:, 1]).sum()) if len(p) else 0
    e0, n0 = map(int, src.split('_')); wet = masks(src)[0]
    j = np.clip(np.round(p[:, 0]-e0).astype(int), 0, wet.shape[1]-1); i = np.clip(np.round(p[:, 1]-n0).astype(int), 0, wet.shape[0]-1)
    bad = dict(road=inside(closed), lane=inside(lanes), building=inside(U(buildings(src).geometry)), water=int(wet[i, j].sum()),
               closer_than_1_5=len(cKDTree(p).query_pairs(1.5)) if len(p) else 0)
    s = json.loads((WORK/'C2'/f'{src}.json').read_text())
    print(src, 'trees', len(t), bad, {k: s[k] for k in ('recorded', 'detected', 'added_from_records', 'moved', 'mean_shift', 'dropped_no_ground', 'dropped_crowded')})
    assert not any(bad.values()), f'{src}: {bad}'

if __name__ == '__main__':
    for src in sys.argv[1:]: check(src)
