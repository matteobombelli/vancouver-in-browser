"""python -m pipeline.furniture.check SRC [SRC ...]   (reads the published tile)
Asserts: nothing stands on the carriageway or a lane, nothing inside a building, nothing floats or is sunk more than 5 cm, and streets with
houses have their lamps and hydrants: 85 % of their length lies within 50 m of a lamp and 160 m of a hydrant, whoever keeps the records there.
Prints counts per kind, recorded against filled in."""
import sys, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.furniture import decks, extras
from pipeline.furniture.pack import Tile, footprints, signalled
from pipeline.furniture.read import records, KINDS

def check(src):
    t = Tile(src); kind, e, n, y, heading, height, seed = records(src)
    if not len(kind): print(src, 'no furniture'); return True
    solid = np.flatnonzero(~np.isin(kind, extras.ATTACHED)); xy = np.c_[e, n]
    def foot(i):
        w, d = extras.size(kind[i], height[i], int(seed[i]))
        if kind[i] in ('fence', 'handrail'): w -= .3
        return extras.rect(e[i], n[i], heading[i], w, d)
    F = np.array([foot(i) for i in solid], object)
    surface = t.on(xy)
    # well above the drawn surface = on a bridge or plaza deck, whose height the drawn ground does not know
    # lamps on road bridges stand at the kerb or on the parapet by rule: bridges/dressed.py measures those
    high = decks.aboard(t, xy, y)[solid]; light = high & np.isin(kind[solid], ['lamp', 'post']); deck = (y-surface > 2)[solid] | high; off = np.abs(y-surface)[solid]
    on = lambda area, m: int(sum(area.intersection(g).area > .002 for g in F[m & shapely.intersects(area, F)])) if not area.is_empty else 0
    for a in (t.closed, t.lanes, t.bays, t.deck): shapely.prepare(a)
    own = kind[solid] == 'bus_stop'; road, lane, bridge = on(t.closed, ~deck), on(t.lanes, ~deck & ~own)+on(t.bays, ~deck & own), on(t.deck, deck & ~light)
    fp = shapely.STRtree(footprints(t)); inside = len(set(fp.query(F[~deck], predicate='intersects')[0]))
    floating = int((off[~deck] > .05).sum())
    tree = shapely.STRtree(F); a, b = tree.query(F, predicate='intersects'); a, b = a[a < b], b[a < b]
    k = kind[solid]; run = np.isin(k, ['fence', 'handrail'])
    over = int((shapely.area(shapely.intersection(F[a], F[b])) > .004)[~(run[a] & run[b])].sum())
    print(f'{src}: {len(kind)} records | on carriageway {road} | on a lane {lane} | on a bridge road {bridge} | inside a building {inside} | floating or sunk >5 cm {floating} | overlapping {over} | on decks (height not checked) {int(deck.sum())}')
    meter = kind == 'meter'; rack = kind == 'bicycle_parking'; rows = []
    for name in KINDS:
        m = kind == name
        if not m.any(): continue
        if name == 'meter': rows.append(f'meter posts recorded {int((m & (seed & 3 < 2) & (seed < 4)).sum())}, filled in {int((m & (seed >= 4)).sum())}; zone plates recorded {int((m & (seed == 2)).sum())}')
        elif name == 'bicycle_parking': rows.append(f'bike racks city (placed by address) {int((m & (seed >= 64)).sum())}, OSM {int((m & (seed < 64)).sum())}; bicycles on them (invented) {int((seed[m] >> 1 & 3).sum())}')
        else: rows.append(f'{name} {int(m.sum())} {"r" if name in extras.REAL else "i"}')
    print('  r = recorded, i = invented:', '; '.join(rows))
    own = []
    for name in ('lamps', 'hydrants', 'stops'):                       # `r` above means the kind has records; in the towns most rows of these are filled in
        g = t.load(f'towns_{name}'); p = shapely.get_coordinates(shapely.centroid(g.geometry.values)); g = g[(p[:, 0] >= t.e0) & (p[:, 0] < t.e0+1500) & (p[:, 1] >= t.n0) & (p[:, 1] < t.n0+1500)]
        if len(g): real = int(g.real.sum()) if 'real' in g else 0; own.append(f'{name} {real} recorded, {len(g)-real} filled in')
    if own: print('  outside the City, before clearing:', '; '.join(own))
    b = t.stops[t.stops.id.notna() & t.mine(t.stops[['e', 'n']].to_numpy(float))]; P = xy[kind == 'bus_stop']; far = cKDTree(P).query(b[['e', 'n']].to_numpy(float))[0] if len(P) and len(b) else np.full(len(b), np.inf)
    if len(b): print(f'  bus stops with a line: {len(b)}, {int((~b.real.astype(bool)).sum())} of them not in OSM (or elsewhere there); without a pole within 25 m: {int((far > 25).sum())}', [(i, *map(round, p)) for i, p in zip(b.id[far > 25], b[['e', 'n']].to_numpy(float)[far > 25])][:6])
    J = list(signalled(t))
    print(f'  signals: {len(J)} junctions, {int((kind == "signal").sum())} signal poles, {int((kind == "phase").sum())} with a clock')
    return not (road or lane or bridge or inside or floating) and served(t, kind, xy)

def served(t, kind, xy):
    s = t.load('city_public_streets'); s = s[~s.streetuse.isin(['Rural', 'Lane', 'Private', 'Closed', 'Leased'])]; h = t.load('osm_buildings').geometry.centroid
    p = shapely.get_coordinates([q for l in s.geometry for q in shapely.line_interpolate_point(l, np.arange(5, l.length, 20))]) if len(s) else np.zeros((0, 2))
    e, n = p.T if len(p) else (p[:, 0], p[:, 1]); p = p[(e > t.e0+60) & (e < t.e0+1440) & (n > t.n0+60) & (n < t.n0+1440)]
    if len(h) and len(p): p = p[cKDTree(shapely.get_coordinates(h)).query_ball_point(p, 45, return_length=True) > 1]
    if len(p) < 50: print('  hardly a built-up street here'); return True
    lit, wet = ((cKDTree(np.r_[xy[np.isin(kind, k)], [[0, 0]]]).query(p)[0] < r).mean() for k, r in ((['lamp', 'post', 'signal'], 50), (['hydrant'], 160)))
    print(f'  {len(p)*20/1000:.1f} km of built-up street: within 50 m of a lamp {lit:.0%}, within 160 m of a hydrant {wet:.0%}'); return lit > .85 and wet > .85

if __name__ == '__main__':
    ok = [check(s) for s in sys.argv[1:]]
    assert all(ok), 'furniture check failed'
