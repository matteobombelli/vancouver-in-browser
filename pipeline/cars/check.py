"""Proof for the vehicles as written to disk: python -m pipeline.cars.check [SRC]"""
import sys, json, numpy as np, shapely, pandas as pd
from pipeline.common.grid import OUT, ORIGIN, SLICE
from pipeline.cars.pack import Tile, SIZE, footprint, contacts, surface, unit
from pipeline.cars.decks import find
from pipeline.rooftops.scene import box_samples

def deck_check(sc, rec, e, n, y, u):
    """No car over a roof edge, overlapping another, or with a wheel more than 5 cm off the drawn roof."""
    boxes, off, over = [], [0.], 0
    for k in range(len(rec)):
        kind = u['kind'][rec['kind'][k]]; W = SIZE[kind][1]; L = rec['length'][k]*u['length']; a = rec['heading'][k]/65536*2*np.pi
        c = np.array([e[k], n[k]]); d = np.array([np.sin(a), np.cos(a)]); boxes.append(footprint(c, d, L, W))
        i, j = sc.cells(*box_samples(e[k], n[k], L, W, np.arctan2(d[1], d[0]))); over += len(np.unique(sc.id[i, j])) != 1 or not sc.id[i[0], j[0]]
        pitch, roll = rec['pitch'][k]*u['tilt'], rec['roll'][k]*u['tilt']
        z = y[k]+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*L+np.array([1, -1, 1, -1])*np.tan(roll)*(W/2-.14)
        off.append(np.abs(z-sc.z[sc.cells(*contacts(c, d, L, W, kind).T)]).max())
    overlaps = sum(boxes[a].intersection(boxes[b]).area > .01 for a in range(len(boxes)) for b in range(a))
    print(json.dumps(dict(on_car_park_roofs=len(rec), over_edge=over, overlaps=overlaps, wheel_off_max_m=round(float(max(off)), 3))))
    assert over == 0 and overlaps == 0 and max(off) <= .05

def run(src):
    t = Tile(src); d = OUT/'cars'; head = json.load(open(d/'cars.json'))
    rec = np.frombuffer((d/head['file']).read_bytes(), np.dtype([(k, s) for k, s, _ in head['fields']]))
    o, s, u = head['origin'], head['scale'], head['units']
    e = ORIGIN[0]+o[0]+s*rec['x']; n = ORIGIN[1]-(o[2]+s*rec['z']); y = o[1]+s*rec['y']
    m = (e >= t.e0) & (e < t.e0+1500) & (n >= t.n0) & (n < t.n0+1500); rec, e, n, y = rec[m], e[m], n[m], y[m]
    sc, bids, _ = find(src); i, j = sc.cells(e, n)                    # over a car-park roof and up at its height
    up = np.isin(sc.id[i, j], bids) & (y > t.G(np.c_[e, n])+.5)
    deck_check(sc, rec[up], e[up], n[up], y[up], u); rec, e, n, y = rec[~up], e[~up], n[~up], y[~up]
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
