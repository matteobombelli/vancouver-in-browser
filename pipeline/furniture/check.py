"""python -m pipeline.furniture.check SRC [SRC ...]   (reads the published tile)
Asserts: nothing stands on the carriageway or a lane, nothing inside a building, nothing floats or is sunk more than 5 cm.
Prints counts per kind, recorded against filled in."""
import sys, numpy as np, shapely
from pipeline.furniture import extras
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
    shapely.prepare(t.walk); G = t.G(xy); walk = shapely.contains_xy(t.walk, e, n); surface = G+.15*walk
    # well above the drawn surface = on a bridge or plaza deck, whose height the drawn ground does not know
    deck = (y-surface > 2)[solid]; off = np.abs(y-surface)[solid]
    on = lambda area, m: int(sum(area.intersection(g).area > .002 for g in F[m & shapely.intersects(area, F)])) if not area.is_empty else 0
    for a in (t.closed, t.lanes, t.deck): shapely.prepare(a)
    road, lane, bridge = on(t.closed, ~deck), on(t.lanes, ~deck), on(t.deck, deck)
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
    J = list(signalled(t))
    print(f'  signals: {len(J)} junctions, {int((kind == "signal").sum())} signal poles, {int((kind == "phase").sum())} with a clock')
    return not (road or lane or bridge or inside or floating)

if __name__ == '__main__':
    ok = [check(s) for s in sys.argv[1:]]
    assert all(ok), 'furniture check failed'
