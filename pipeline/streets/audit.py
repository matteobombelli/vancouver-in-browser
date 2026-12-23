"""Follows every mapped road and path through what is drawn (data/work/ways, bridge decks in data/work/G9, heights) and lists where it fails.
usage: python -m pipeline.streets.audit [SRC ...] [-j 2] [--lumps: list them tile by tile]      (every tile of the region that has ways, when none is given; about half a second a tile)
Writes data/work/audit.parquet: point, what, class, name, amount (metres), src. What can be wrong:
  broken    the way is mapped but nothing is drawn there, for `amount` metres (tunnels and indoor ways don't count)
  beside    a footway whose paving runs up to 1 m off its mapped line for `amount` metres (a surveyed sidewalk): there, so not counted as missing
  pinched   a carriageway narrower than 2.5 m                     step     its surface jumps by `amount` within a metre, also where it meets a bridge
  jump      it gets wider or narrower by `amount` within 4 m, away from junctions
  seam      two tiles draw it with widths that differ by `amount`  building it runs through a house
  lump      the ground of the carriageway rises or drops by `amount` against the road's own cross-section, tilt and crown allowed (a smeared loading dock, a bank, a hole); 'lump under a deck' where the scan could not see it
  gap       two ends of the map itself, `amount` apart and facing each other, that nothing joins"""
import os, pickle, sys, time, numpy as np, pandas as pd, geopandas as gpd, shapely
from multiprocessing import get_context
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import binary_dilation, distance_transform_edt
from pipeline.common.footprints import footprints
from pipeline.common.grid import CRS, WORK, SRC, parse
from pipeline.streets.ways import HALF, curve, flag, table
RES, M, STEP, REACH = .5, 20, 1., 9.             # raster cell, margin, spacing of the samples along a way, how far to each side the width is looked for
DRIVE = ('closed', 'road', 'lanes', 'service', 'loose', 'drive', 'apron'); WALK = ('walk', 'paved', 'side', 'path', 'bike', 'track', 'gravel', 'trail', 'board', 'plaza', 'rest')
CAR = [*HALF, 'service']; NET = None

def network():
    """Every way that should be seen, drawn round as ways.vectors() does, with the number of ways that meet at each end."""
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet'); r['level'] = pd.to_numeric(r.level, errors='coerce').fillna(0); tunnel = flag(r, 'is_tunnel') | flag(r, 'is_indoor') | flag(r, 'is_abandoned') | (r.level < 0)
    ends = np.round(np.stack([shapely.get_coordinates(shapely.get_point(r.geometry.values, i)) for i in (0, -1)], 1), 1); key = ends[..., 0]*1e8+ends[..., 1]
    u, inv, n = np.unique(key, return_inverse=True, return_counts=True); n = n[inv.reshape(-1, 2)]; hidden = np.isin(key, key[np.asarray(tunnel)])
    r['alone0'], r['alone1'] = ((n == 1) & ~hidden).T; r['bridge'] = flag(r, 'is_bridge') | (r.level > 0); r = r[~np.asarray(tunnel) & (r.length > .5) & r['class'].ne('unknown').to_numpy()]
    return r[['geometry', 'class', 'name', 'alone0', 'alone1', 'bridge']].reset_index(drop=True)

def runs(bad):
    """[(first, last+1)] of the stretches where bad."""
    e = np.flatnonzero(np.diff(np.r_[0, bad.astype('i1'), 0])); return list(zip(e[::2], e[1::2]))

def tile(src):
    e0, n0 = parse(src); box = shapely.box(e0, n0, e0+SRC, n0+SRC); r = NET.iloc[NET.sindex.query(box, predicate='intersects')]; found = []; N = int((SRC+2*M)/RES); T = from_origin(e0-M, n0+SRC+M, RES, RES)
    w = table(src); lines = w.geom_type.eq('LineString'); half = w.half.fillna(0).to_numpy(float); f = WORK/'G9'/f'{src}.pkl'; D = pickle.load(open(f, 'rb')) if f.exists() else []
    decks = [(shapely.transform(d['line'], lambda c: c+[e0, n0]).buffer(d['width']/2+.6), d['cls'] in (*CAR, 'link')) for d in D]; paint = lambda G: rasterize(G, (N, N), transform=T, dtype='u1') > 0 if len(G) else np.zeros((N, N), bool)
    A = paint([*w.geometry[w.kind.isin(DRIVE)], *(g for g, c in decks if c)]); F = A | paint([*w.geometry[w.kind.isin(WALK)], *(g.buffer(h) for g, h in zip(w.geometry[lines], half[lines])), *(g for g, _ in decks)])       # for cars, for feet
    look = lambda A, p: A[np.clip(((n0+SRC+M-p[..., 1])/RES).astype(int), 0, N-1), np.clip(((p[..., 0]-e0+M)/RES).astype(int), 0, N-1)]
    beside = distance_transform_edt(~F)*RES <= 1          # paving within a metre
    fp = footprints(src).geometry; B = paint(fp.buffer(-.7).values)
    h = WORK/'dtm'/f'{src}.npy'; height = lid = None
    if h.exists(): from pipeline.common.ground import height as f, lids; height = f(src); lid = binary_dilation(lids(src)[1], iterations=4)
    deck_z = None
    if D: P = np.concatenate([d['p'] for d in D])+[e0, n0]; Z = np.concatenate([d['z'] for d in D]); deck_z = shapely.STRtree(shapely.points(P))
    roof = shapely.union_all([*(shapely.transform(d['line'], lambda c: c+[e0, n0]).buffer(d['width']/2+3) for d in D), *(g.buffer(8) for g in r.geometry[r.bridge]), *fp.buffer(1).values]); shapely.prepare(roof)
    off = np.arange(-REACH, REACH+RES/2, RES); mid = len(off)//2; seams = []; km = {}; ends = []
    add = lambda p, what, row, amount: found.append((*p, what, row['class'], row['name'], round(float(amount), 2), src))
    cars = shapely.STRtree(np.where(r['class'].isin(CAR), r.geometry.values, None)); junction = shapely.STRtree(shapely.points(np.concatenate([shapely.get_coordinates(shapely.get_point(r.geometry.values, i)) for i in (0, -1)]))) if len(r) else None
    for row, g in zip(r.to_dict('records'), r.geometry):
        g = curve(g); d = np.arange(0, g.length+STEP/2, STEP).clip(max=g.length); p = shapely.get_coordinates(shapely.line_interpolate_point(g, d)); inside = (p[:, 0] >= e0) & (p[:, 0] < e0+SRC) & (p[:, 1] >= n0) & (p[:, 1] < n0+SRC)
        if not inside.any(): continue
        car = row['class'] in CAR; ok = look(A if car else F, p); k = km.setdefault(row['class'], [0., 0.]); k[0] += inside.sum()*STEP
        house = look(B, p)
        near = look(beside, p)
        for a, b in runs(~ok & inside):
            if not car and (b-a)*STEP > 2 and near[a:b].all(): add(p[(a+b)//2], 'beside', row, (b-a)*STEP); continue          # the surveyed sidewalk runs along up to 1 m off the mapped line; a gap across the way is no longer than 2 m if all of it is that near, and stays one
            if b-a >= 2 and house[a:b].mean() < .5: k[1] += (b-a)*STEP; add(p[(a+b)//2], 'broken', row, (b-a)*STEP)
        for a, b in runs(house & inside):                              # in at one side and out at the other; a drive that ends in a house goes down to its garage
            if b-a >= 4 and not row['bridge'] and not (a == 0 and row['alone0'] or b == len(p) and row['alone1']): add(p[(a+b)//2], 'building', row, (b-a)*STEP)
        if car and len(p) > 6:
            t = np.gradient(p, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; q = p[:, None]+np.c_[-t[:, 1], t[:, 0]][:, None]*off[None, :, None]; on = look(A, q)
            left = np.argmin(np.c_[on[:, mid::-1], np.zeros(len(p), bool)], 1); right = np.argmin(np.c_[on[:, mid:], np.zeros(len(p), bool)], 1); wide = np.maximum(left+right-1, 0)*RES
            i = junction.query_nearest(shapely.points(p), return_distance=True, all_matches=False)[1]; free = inside & ok & (i > 14)
            for a, b in runs(free & (wide < 2.5)):
                if b-a >= 2: add(p[(a+b)//2], 'pinched', row, wide[a:b].min())
            if not row['bridge']:
                j = np.r_[np.abs(wide[4:]-wide[:-4]), np.zeros(4)]; j[wide > 2*REACH-1] = 0
                for a, b in runs(free & (j > 3)):
                    q = shapely.Point(p[(a+b)//2]); near = cars.query(q, predicate='dwithin', distance=16)
                    if not any(r.geometry.values[i] is not row['geometry'] for i in near): add(p[(a+b)//2], 'jump', row, j[a:b].max())      # not where a second carriageway or a parking lot joins in
                if height is not None:                                 # seven points across, up to 40 cm from the kerbs, against a tilted, crowned surface through the middle five
                    u = np.linspace(-1, 1, 7)*np.maximum(np.minimum(np.minimum(left, right)*RES, np.median(wide)/2)-.4, .5)[:, None]; c = p[:, None]+np.c_[-t[:, 1], t[:, 0]][:, None]*u[..., None]; h = np.asarray(height(c[..., 0], c[..., 1]), float)
                    x = u[:, 1:6]; worst = np.full(len(p), np.inf)
                    for crown in np.arange(-.02, .071, .01):           # a road falls to both sides, up to 7 % on old Richmond roads: whichever fits best
                        y = h+crown*np.abs(u); m = (y[:, 1:6]*x).sum(1)/np.maximum((x*x).sum(1), 1e-6); o = np.median(y[:, 1:6]-m[:, None]*x, 1); worst = np.minimum(worst, np.abs(y-m[:, None]*u-o[:, None]).max(1))
                    for a, b in runs(inside & ok & (worst > .15)):
                        if b-a >= 2: q = p[(a+b)//2]; add(q, 'lump under a deck' if worst[a:b].max() > 2.5 or shapely.contains_xy(roof, *q) or lid[int(np.clip(q[1]-n0, 0, SRC)), int(np.clip(q[0]-e0, 0, SRC))] else 'lump', row, worst[a:b].max())
                for a in np.flatnonzero(np.diff((p//SRC).sum(1)) != 0):
                    if np.all((p[a] > [e0-3, n0-3]) & (p[a] < [e0+SRC+3, n0+SRC+3])): seams.append((*np.round(p[a]/2)*2, wide[a]))
        if height is not None and row['class'] != 'steps':
            # on the ground or on a deck, whichever makes the smoother way: a road passes under one bridge and over the next
            z = np.stack([np.asarray(height(p[:, 0], p[:, 1]), float), np.full(len(p), np.nan)], 1)
            if deck_z is not None: a, b = deck_z.query_nearest(shapely.points(p), max_distance=2.5, all_matches=False); z[a, 1] = Z[b]
            z = np.where(np.isfinite(z), z, 1e4+np.arange(2)*1e4); cost = (z[0] > 9e3)*1e3+(np.array([3., 0]) if row['bridge'] else np.array([0, 3.])); back = []
            for a in range(1, len(z)): c = cost[:, None]+np.minimum(np.abs(z[a]-z[a-1][:, None]), 50)+(z[a] > 9e3)*1e3; back.append(c.argmin(0)); cost = c.min(0)
            w = [int(cost.argmin())]
            for b in back[::-1]: w.append(int(b[w[-1]]))
            z = z[np.arange(len(z)), w[::-1]]; s = np.abs(np.diff(z)); s[s > 50] = 0; ends.append((np.round(p[0], 1), z[0], np.round(p[-1], 1), z[-1], row))
            for a, b in runs((s > .3) & inside[1:]): add(p[(a+b)//2], 'step', row, s[a:b].max())
    # ways that meet must meet at one height
    Q = {}
    for a, za, b, zb, row in ends:
        for q, h in ((a, za), (b, zb)): Q.setdefault(tuple(q), []).append((h, row))
    for q, v in Q.items():
        h = [x for x, _ in v]
        if len(v) > 1 and .3 < max(h)-min(h) < 40 and e0 <= q[0] < e0+SRC and n0 <= q[1] < n0+SRC: add(q, 'step', max(v, key=lambda x: x[1]['class'] in CAR)[1], max(h)-min(h))
    return found, km, seams

def gaps(r):
    """Ends of the map itself that face each other with nothing between them."""
    out = []; car = r[r['class'].isin(CAR)]; P, V, row = [], [], []
    for i, e in ((0, 'alone0'), (-1, 'alone1')):
        g = car[car[e].to_numpy()]; c = shapely.get_coordinates(shapely.get_point(g.geometry.values, i)); q = shapely.get_coordinates(shapely.line_interpolate_point(g.geometry.values, np.minimum(6, g.length)*(1 if i == 0 else -1))); v = c-q; P.append(c); V.append(v/np.maximum(np.hypot(*v.T), 1e-9)[:, None]); row += g.to_dict('records')
    P, V = np.concatenate(P), np.concatenate(V); i, j = shapely.STRtree(shapely.points(P)).query(shapely.points(P), predicate='dwithin', distance=15)
    for a, b in zip(i, j):
        if a < b and (V[a]@V[b]) < -.8: d = P[b]-P[a]; n = np.hypot(*d); (n < .3 or V[a]@d/n > .8) and out.append((*(P[a]+P[b])/2, 'gap', row[a]['class'], row[a]['name'], round(float(n), 2), ''))
    return out

def main(names, jobs=2):
    global NET
    t = time.time(); NET = network()
    if not names: from pipeline.common.region import region; names = [s for s in region() if (WORK/'ways'/f'{s}.parquet').exists()]
    bare = [s for s in names if not all((WORK/'G5'/f'{s}_{k}.parquet').exists() for k in ('buildings', 'around'))]; names = [s for s in names if s not in bare]; bare and print('left out, no building outlines yet:', *bare)
    with get_context('fork').Pool(jobs) as pool: res = pool.map(tile, names, chunksize=1)
    found = [x for f, _, _ in res for x in f]+gaps(NET.iloc[NET.sindex.query(shapely.union_all([shapely.box(*parse(s), parse(s)[0]+SRC, parse(s)[1]+SRC) for s in names]), predicate='intersects')])
    S = {}
    for s, (_, _, seams) in zip(names, res):
        for x, y, w in seams: S.setdefault((x, y), []).append((w, s))
    for (x, y), w in S.items():
        if len({t for _, t in w}) > 1 and max(w)[0]-min(w)[0] > 1: found.append((x, y, 'seam', '', '', max(w)[0]-min(w)[0], w[0][1]))
    d = pd.DataFrame(found, columns=['e', 'n', 'what', 'class', 'name', 'amount', 'src']); gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.e, d.n), crs=CRS).to_parquet(WORK/'audit.parquet')
    km = pd.DataFrame([(c, *v) for _, k, _ in res for c, v in k.items()], columns=['class', 'mapped', 'missing']).groupby('class').sum()/1000
    print(km.round(2).to_string()); print(f"all: {km.mapped.sum():.0f} km mapped, {km.missing.sum():.2f} km missing; {d.amount[d.what.eq('beside')].sum()/1000:.2f} km of footways are paved up to 1 m beside their mapped line"); print(d.assign(of=np.where(d['class'].isin(CAR), 'road', 'path')).groupby(['what', 'of']).amount.agg(['size', 'max']).to_string()); print(f'{len(names)} tiles, {time.time()-t:.0f} s')
    show = lambda g: '\n'.join(f'  {r.amount:6.2f} m  {r.cls:13} {r.name_ if isinstance(r.name_, str) else "-":32} {r.e:.0f},{r.n:.0f}  {r.src}' for r in g.rename(columns={'name': 'name_', 'class': 'cls'}).itertuples())
    l = d[d.what.eq('lump')].sort_values('amount', ascending=False); print(f"the ten worst lumps of {len(l)}, without {d.what.eq('lump under a deck').sum()} on roads under decks and plazas (or with a step over 2.5 m in the carriageway, which only a deck makes):"); print(show(l.head(10)))
    b = d[d.what.eq('broken')].sort_values('amount', ascending=False); car = b['class'].isin(CAR); print(f'roads that break off ({car.sum()}):'); print(show(b[car].head(40))); print(f'paths that break off ({(~car).sum()}), the ten longest:'); print(show(b[~car].head(10)))
    if '--lumps' in sys.argv:
        for src, g in l.groupby('src'): print(f'{src}: {len(g)} lumps over 15 cm, {(g.amount > .3).sum()} over 30 cm'); print(show(g.head(8)))

if __name__ == '__main__': a = sys.argv[1:]; j = int(a[a.index('-j')+1]) if '-j' in a else 2; main([x for i, x in enumerate(a) if x[0] != '-' and (i == 0 or a[i-1] != '-j')], j)
