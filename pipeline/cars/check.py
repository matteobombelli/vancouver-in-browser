"""Proof for the vehicles as written to disk: python -m pipeline.cars.check [SRC]"""
import sys, json, numpy as np, shapely, pandas as pd
from pipeline.common.grid import OUT, ORIGIN, SLICE
from pipeline.cars.pack import Tile, SIZE, footprint, contacts, surface, unit

def run(src):
    t = Tile(src); d = OUT/'cars'; head = json.load(open(d/'cars.json'))
    rec = np.frombuffer((d/head['file']).read_bytes(), np.dtype([(k, s) for k, s, _ in head['fields']]))
    o, s, u = head['origin'], head['scale'], head['units']
    e = ORIGIN[0]+o[0]+s*rec['x']; n = ORIGIN[1]-(o[2]+s*rec['z']); y = o[1]+s*rec['y']
    m = (e >= t.e0) & (e < t.e0+1500) & (n >= t.n0) & (n < t.n0+1500); rec, e, n, y = rec[m], e[m], n[m], y[m]
    kinds = np.array(u['kind'])[rec['kind']]; inv = rec['flags'] & u['flags']['invented'] > 0
    a = rec['heading']/65536*2*np.pi; D = np.c_[np.sin(a), np.cos(a)]; C = np.c_[e, n]; L = rec['length']*u['length']
    boxes = np.array([footprint(c, dd, l, SIZE[k][1]) for c, dd, l, k in zip(C, D, L, kinds)])
    i, j = shapely.STRtree(boxes).query(boxes, predicate='intersects'); p = i < j
    overlaps = int((shapely.area(shapely.intersection(boxes[i[p]], boxes[j[p]])) > .01).sum())
    off = []
    for k in range(len(rec)):
        W = SIZE[kinds[k]][1]; w = contacts(C[k], D[k], L[k], W, kinds[k]); pitch, roll = rec['pitch'][k]*u['tilt'], rec['roll'][k]*u['tilt']
        z = y[k]+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*L[k]+np.array([1, -1, 1, -1])*np.tan(roll)*max(W/2-.14, 0)
        off.append(np.abs(z-surface(t, w)).max())
    off = np.array(off)
    touching = len(np.unique(t.fpt.query(boxes, predicate='intersects')[0]))
    walk = shapely.contains_xy(t.walk, *C.T) & ~shapely.contains_xy(t.lots, *C.T)
    against = checked = 0
    for k in np.flatnonzero(kinds != 'motorcycle'):
        if not shapely.contains_xy(t.closed, *C[k]): continue
        rd = t.road(C[k], D[k])
        if not rd or not rd[4] or abs(D[k]@rd[0]) < .9: continue
        f = t.flow(C[k], rd[0])
        if f: checked += 1; against += int(f*(D[k]@rd[0]) < 0)
    on_cross = int((shapely.area(shapely.intersection(boxes, t.cross)) > 2.5).sum())
    print(json.dumps(dict(vehicles=len(rec), real=int((~inv).sum()), invented=int(inv.sum()), moving=int((rec['flags'] & u['flags']['moving'] > 0).sum()),
        by_kind={k: [int(((kinds == k) & ~inv).sum()), int(((kinds == k) & inv).sum())] for k in u['kind']}, overlaps=overlaps,
        wheel_off_max_m=round(float(off.max()), 3), wheels_over_5cm=int((off > .05).sum()), touching_building=touching,
        sidewalk_share=round(float(walk.mean()), 4), on_one_way=checked, against_one_way=against, across_crosswalk=on_cross, bytes=(d/head['file']).stat().st_size)))

if __name__ == '__main__': run(sys.argv[1] if len(sys.argv) > 1 else SLICE)
