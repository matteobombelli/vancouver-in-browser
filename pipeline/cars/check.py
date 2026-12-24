"""Proof for the vehicles as written to disk: python -m pipeline.cars.check SRC [SRC ...]
Fails if any vehicle overlaps another, or reaches more than 0.2 m into a travel lane, junction, crosswalk, sidewalk or building,
or stands at a kerb where nobody may (hydrant, bus stop, bike lane, driveway mouth).
Fails too if more than 0.5 % stand wrong on the ground as it is mapped now: at the kerb all four wheels on the carriageway and the two beside the kerb
0.15 to 0.45 m from it, off the street the whole car on paved ground. Many of them mean that the roads were made anew after the cars.
Without records it still has to look lived in: open car parks neither empty nor packed, those for days (airport, park and ride) fuller than the others."""
import sys, json, numpy as np, shapely, pandas as pd
from scipy.spatial import cKDTree
from pipeline.common import parts
from pipeline.common.grid import SRC, WORK, parse
from pipeline.cars.pack import HEAD, Tile, SIZE, PLACES, footprint, contacts, surface
from pipeline.cars.bays import bays, share
from pipeline.streets.pack import U

def load(src):
    rec, head = parts.read('cars', src); u = head['units']; e0, n0 = parse(src)
    C = np.c_[e0+rec['x']*head['scale']-head['off'], n0+SRC-(rec['z']*head['scale']-head['off'])]
    y = parts.corner(src)[1]+parts.lift(head, src)+rec['y']*head['yscale']
    a = (rec['hp'] & 8191)/8192*2*np.pi; D = np.c_[np.sin(a), np.cos(a)]
    kind = np.array(u['kind'])[rec['kc'] & 7]; inv = (rec['kc'] >> 6 & 1).astype(bool); place = np.array(u['place'])[rec['hp'] >> 13]
    pitch = rec['pitch']*u['tilt']; roll = ((rec['rh'] >> 4).astype(int)+8) % 16-8
    return rec, C, y, D, kind, inv, place, pitch, roll*u['roll'], rec['length']*u['length']

def wheels(t, c, d, l, w, kind, y, pitch, roll, at=None):
    """How far the worst wheel is off the ground that is drawn (`at`: other ground than the terrain, a parking deck)."""
    q = contacts(c, d, l, w, kind); z = y+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*l+np.array([1, -1, 1, -1])*np.tan(roll)*max(w/2-.14, 0); return np.abs(z-(surface(t, q) if at is None else at(q))).max()

def clean(src, t):
    """Take out the few vehicles that, once rounded for the file, still overlap another, stand in a junction, over a sidewalk, with a wheel in the air or, off the street, not wholly on paved ground (pack.py calls this last)."""
    rec, C, y, D, kind, inv, place, pitch, roll, L = load(src)
    if not len(rec): return 0
    W = np.array([SIZE[k][1] for k in kind]); boxes = np.array([footprint(c, d, l, w) for c, d, l, w in zip(C, D, L, W)]); deck = place == 'deck'
    out = shapely.intersects(t.jbox, shapely.buffer(boxes, -.2, join_style='mitre')) & ~deck | ~deck & (place != 'kerb') & ~np.array([t.paved(b) for b in boxes])
    small = shapely.buffer(boxes, -.2, join_style='mitre'); out |= ~deck & shapely.intersects(t.walk, small) & ~shapely.contains(t.lots, small)
    out |= ~deck & (np.array([wheels(t, *a) for a in zip(C, D, L, W, kind, y, pitch, roll)]) > .06)
    i, j = shapely.STRtree(boxes).query(boxes, predicate='intersects'); k = (i < j) & (deck[i] == deck[j]); i, j = i[k], j[k]
    for a, b in zip(*(v[shapely.area(shapely.intersection(boxes[i], boxes[j])) > .01] for v in (i, j))):
        if not (out[a] or out[b]): out[a if inv[a] and not inv[b] else b] = True
    if out.any(): parts.publish('cars', src, rec[~out], HEAD, parts.read('cars', src)[1]['tiles'].get(src))
    return int(out.sum())

def run(src):
    rec, C, y, D, kind, inv, place, pitch, roll, L = load(src)
    where = {p: dict(real=int(((place == p) & ~inv).sum()), invented=int(((place == p) & inv).sum())) for p in PLACES}
    if not len(rec): print(src, 'no vehicles'); return
    t = Tile(src)
    W = np.array([SIZE[k][1] for k in kind]); boxes = np.array([footprint(c, d, l, w) for c, d, l, w in zip(C, D, L, W)])
    small = shapely.buffer(boxes, -.2, join_style='mitre')
    i, j = shapely.STRtree(boxes).query(boxes, predicate='intersects'); p = i < j
    deck = place == 'deck'; kerb = place == 'kerb'
    i, j = i[p], j[p]; same = deck[i] == deck[j]
    bad = dict(overlapping_pairs=int((shapely.area(shapely.intersection(boxes[i[same]], boxes[j[same]])) > .01).sum()))
    hit = lambda g, m: int((shapely.intersects(g, small) & m).sum())
    lot = shapely.contains(t.lots, small)
    bad.update(travel_lane=hit(t.travel, kerb)+hit(t.closed, ~kerb & ~deck), junction=hit(t.jbox, ~deck), crosswalk=hit(t.cross, ~deck),
               sidewalk=hit(t.walk, ~deck & ~lot), building=int(len(np.unique(t.fpt.query(small[~deck], predicate='intersects')[0]))),
               sea=hit(t.water, ~deck), **{f'kerb_at_{k}': int((shapely.intersects(g, small) & kerb).sum()) for k, g in t.no.items() if k not in ('water', 'crosswalk')})
    bad['tree_or_pole'] = int(len(np.unique(t.obst.query(boxes[~deck], predicate='dwithin', distance=.15)[0])))
    # wheels on what is drawn
    off = np.zeros(len(rec))
    if deck.any():
        from pipeline.cars.decks import find
        sc = find(src)[0]
    for k in range(len(rec)): off[k] = wheels(t, C[k], D[k], L[k], W[k], kind[k], y[k], pitch[k], roll[k], (lambda q: sc.z[sc.cells(*q.T)]) if deck[k] else None)
    bad['wheels_over_6cm'] = int((off > .06).sum())
    # how close to the kerb the parked ones stand (their outer side)
    edge = shapely.boundary(t.closed); shapely.prepare(edge)
    k = np.flatnonzero(kerb & (kind != 'motorcycle'))
    n = np.c_[-D[:, 1], D[:, 0]]
    gap = np.array([min(shapely.distance(shapely.points(C[a]+s*n[a]*W[a]/2), edge) for s in (1, -1)) for a in k])
    print(src, json.dumps(dict(vehicles=len(rec), real=int((~inv).sum()), invented=int(inv.sum()), where=where,
          kerb_gap_m=dict(median=round(float(np.median(gap)), 2), p99=round(float(np.percentile(gap, 99)), 2), max=round(float(gap.max()), 2)) if len(k) else None,
          wheel_off_max_m=round(float(off.max()), 3), bytes=len(rec)*rec.itemsize, violations=bad)))
    P = np.array([contacts(*a) for a in zip(C, D, L, W, kind)]); street = kerb & (kind != 'motorcycle'); d = shapely.distance(shapely.points(P), edge); near = np.where((d[:, 0]+d[:, 2] < d[:, 1]+d[:, 3])[:, None], d[:, ::2], d[:, 1::2])
    off_road = street & ~shapely.contains_xy(t.closed, P[..., 0], P[..., 1]).all(1); far = street & ~off_road & ((near < .15) | (near > .45)).any(1); soft = ~kerb & ~deck & ~np.array([t.paved(b) for b in boxes]); wrong = off_road | far | soft
    print(f'  stand wrong: {wrong.sum()} of {len(rec)} ({wrong.mean():.1%}): a wheel off the carriageway {off_road.sum()}, wheels not 0.15-0.45 m from the kerb {far.sum()}, off the street not wholly on paved ground {soft.sum()}'+(' such as '+' '.join(f'{e:.0f},{n:.0f}' for e, n in C[wrong][:3]) if wrong.any() else ''))
    c, v, lot, tags = bays(t.load, U([t.closed, t.walk])); e0, n0 = parse(src); m = ((c >= [e0, n0]) & (c < [e0+SRC, n0+SRC])).all(1); c, lot = c[m], lot[m]
    if len(c):
        full = cKDTree(C).query(c)[0] < 2.2; days = np.array([share(tags[k], None, .5) > .75 for k in lot]); part = lambda k: f'{k.sum()} bays, {full[k].mean():.0%} taken' if k.any() else 'none'
        print(f'  open car parks: {len(np.unique(lot))}; for days {part(days)}; others {part(~days)}'); assert (~days).sum() < 150 or .2 < full[~days].mean() < .95, 'car parks'
    drives = [g for g in t.drives if 13 < g.area < 260 and shapely.box(e0, n0, e0+SRC, n0+SRC).contains(g.centroid)]
    if len(drives): print(f'  driveways: {len(drives)}, {np.isin(np.arange(len(drives)), shapely.STRtree(drives).query(shapely.points(C), predicate="dwithin", distance=.3)[1]).mean():.0%} with a car')
    assert not any(bad.values()), bad
    assert wrong.mean() <= .005, f'{wrong.mean():.1%} stand wrong'

if __name__ == '__main__':
    for s in sys.argv[1:] or ['490500_5458500']: run(s)
