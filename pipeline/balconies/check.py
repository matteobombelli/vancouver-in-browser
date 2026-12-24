"""Reads the written .bin back against the drawn buildings. usage: python -m pipeline.balconies.check SRC"""
import sys, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common import parts
from pipeline.common.grid import WORK, ORIGIN, SRC, parse
from pipeline.streets.pack import Ground
from pipeline.streets.ways import of
from pipeline.buildings.fronts import Fronts
from pipeline.balconies.pack import OUTSIDE, SLAB, RAIL, WRAP, MEASURED

def main(src):
    R, head = parts.read('balconies', src)
    if not len(R): print(src, 'no balconies'); return
    built = pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')); style = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').set_index('bid')
    A, B, C, who, base = [], [], [], [], []; roofs, rz, rwho = [], [], []
    for x in built:
        for w, p, t, n in x['lod']['2.2']:
            if w: A += list(p[t[:, 0]]); B += list(p[t[:, 1]]); C += list(p[t[:, 2]]); who += [x['bid']]*len(t); base += [x['ground']]*len(t)
            elif n[2] > -.5: roofs += [shapely.Polygon(p[i, :2]) for i in t]; rz += [p[i, 2].max() for i in t]; rwho += [x['bid']]*len(t)
    A, B, C, who, base, rz, rwho = map(np.array, (A, B, C, who, base, rz, rwho))
    walls = shapely.STRtree(shapely.linestrings(np.stack([A, B, C, A], 1)[..., :2]))      # a wall triangle is a line in plan
    E1, E2 = B-A, C-A; N = np.cross(E1, E2); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    fp = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet'); ft = shapely.STRtree(fp.geometry.values)
    top = pd.Series({x['bid']: max(p[:, 2].max() for w, p, t, n in x['lod']['2.2']) for x in built}).reindex(fp.bid).fillna(0).values
    rt = shapely.STRtree(roofs); road = of(src).closed; shapely.prepare(road); G = Ground(src)

    i = np.repeat(np.arange(len(R)), R['n']); k = np.arange(len(i))-np.repeat(np.cumsum(R['n'].astype(int))-R['n'], R['n']); q = R[i]; n = len(q)
    cx, cy, cz = parts.corner(src); y = cy+parts.lift(head, src)+q['y']/100+k*q['pitch']/1000; wid = q['width']/100; dep = q['depth']/50
    c = np.c_[cx+q['x']/100+ORIGIN[0], ORIGIN[1]-(cz+q['z']/100)]; yaw = q['yaw']/65536*2*np.pi
    nrm = np.c_[np.sin(yaw), -np.cos(yaw)]; tan = np.c_[-nrm[:, 1], nrm[:, 0]]
    at = lambda u, d: c+tan*u[:, None]+nrm*d[:, None]
    on = wid-np.where(q['flags'] & WRAP, dep, 0)            # the part with its own wall behind it
    worst = np.zeros(n); owner = np.zeros(n, 'int64'); ground = np.zeros(n)
    for u in (-wid/2+.04, -wid/2+on/2, -wid/2+on-.04):
        for dz in (-SLAB+.02, 0, RAIL):
            P = np.c_[at(u, np.zeros(n)), y+dz]; a, t = walls.query(shapely.points(P[:, :2]), predicate='dwithin', distance=.3)
            v = P[a]-A[t]; h = (v*N[t]).sum(1)
            d00, d01, d11 = (E1*E1).sum(1)[t], (E1*E2).sum(1)[t], (E2*E2).sum(1)[t]; d20, d21 = (v*E1[t]).sum(1), (v*E2[t]).sum(1)
            den = np.maximum(d00*d11-d01*d01, 1e-12); s = (d11*d20-d01*d21)/den; s2 = (d00*d21-d01*d20)/den
            e = .03/np.sqrt(np.maximum(d00, d11))
            ok = (s > -e) & (s2 > -e) & (s+s2 < 1+e)
            best = np.full(n, 9.); np.minimum.at(best, a[ok], np.abs(h[ok])); worst = np.maximum(worst, best)
            m = np.abs(h[ok]) < .05; owner[a[ok][m]] = who[t[ok][m]]; ground[a[ok][m]] = base[t[ok][m]]
    floating = int((worst > .05).sum())
    # floor lines of facade.ts
    sty = style['style'].reindex(owner).values.astype(int); fh = np.clip(np.minimum(np.round(style.floor_height.reindex(owner).values/.025), 255)*.025, 2.2, 8)
    high = pd.Series(fp['high'].values if 'high' in fp else 0., index=fp.bid.values).reindex(owner).fillna(0).values
    fronts = Fronts(src); up = np.select([sty == 5, sty == 6], [.3, 0.], 4.6)
    for x in built:                                         # flats over shops have a ground floor of their own
        if fronts.shops(x['bid']) and len(m := np.flatnonzero(owner == x['bid'])):
            g, f = fronts.floors(x, int(sty[m[0]]), float(style.floor_height[x['bid']]), high[m[0]])
            if g: up[m], fh[m] = g, np.clip(min(round(f/.025), 255)*.025, 2.2, 8)
    line = (y-ground-high-up)/fh; miss = np.abs(line-np.round(line))*fh
    # plan samples against every drawn roof, neighbours, and the road
    U, D = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 5)); U, D = U.ravel(), D.ravel(); poke = np.zeros(n, bool)
    for u, d in zip(U, D):
        P = at((u-.5)*(wid-.1), .3+d*(dep-.35)); a, t = rt.query(shapely.points(P), predicate='intersects'); poke[a[rz[t] > y[a]-SLAB]] = True
    rect = shapely.polygons(np.stack([at(-wid/2+.05, np.full(n, .05)), at(wid/2-.05, np.full(n, .05)), at(wid/2-.05, dep), at(-wid/2+.05, dep)], 1))
    a, t = ft.query(rect, predicate='dwithin', distance=2.95); near = np.zeros(n, bool); m = (fp.bid.values[t] != owner[a]) & (top[t] > y[a]-SLAB); near[a[m]] = True
    g = np.max([G(at(-wid/2, dep)), G(at(wid/2, dep))], 0); over = shapely.intersects(road, rect) & (y-SLAB-g < 5)
    meas = (q['flags'] & MEASURED) > 0
    e0, n0 = parse(src); out = np.maximum(np.maximum(e0-c[:, 0], c[:, 0]-e0-SRC), np.maximum(n0-c[:, 1], c[:, 1]-n0-SRC))
    foreign = ~np.isin(owner[owner != 0], fp.bid.values)
    assert not foreign.any() and out.max() <= OUTSIDE, 'something belongs to another tile'
    print(f'on buildings of another tile: {foreign.sum()}; anchors past the edge (walls of own buildings): {(out > 0).sum()}, at most {max(out.max(), 0):.1f} m')
    print(f'buildings with balconies {len(np.unique(owner))}\nbalconies {n} (measured {meas.sum()}, invented {n-meas.sum()}) in {len(R)} runs')
    print(f'floating off the wall > 5 cm: {floating}\nthrough a roof or another block: {poke.sum()}\nwithin 3 m of a taller neighbour: {near.sum()}')
    print(f'floor line mismatch > 0.15 m: {(miss > .15).sum()} (max {miss.max():.3f})\nover a carriageway below 5 m: {over.sum()}')

if __name__ == '__main__':
    for src in sys.argv[1:]: main(src)
