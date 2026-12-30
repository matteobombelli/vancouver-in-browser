"""What the city looks like under its bridges, viaducts and guideways, where the scan saw nothing (common/beneath.py says where that is). usage: python -m pipeline.streets.beneath [SRC ...] [-j 2] [--out FILE]      all tiles that have ways, when none is given; 3 to 15 s a tile
One row per tile, water and landmarks left out:
  deck, wild    m2 of ground under decks; and of it with plants where neither rain nor light comes (dry() in common/beneath.py)            lumpy, open    % of it that lies over 12 cm off the ground around it (Gauss, 4 m); the same 5 to 25 m beside the decks
  street, bad   m of mapped road and path under decks; faults of streets.audit there (broken, pinched, jump, step, lump)
  houses        mapped buildings with over 12 m2 under a deck (stations left out), and of them: gone (under a fifth of it drawn), cut (the part under the deck is not all there), hung (walls that end in the air), high (nearer than 1 m to the deck's underside, or through it)
  trees         that stand under a deck and reach it"""
import sys, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from multiprocessing import get_context
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter
from pipeline.common.beneath import THICK, dry, overhead
from pipeline.common.grid import SRC, WORK, parse
PLANT = 'yard grass wood boulevard lawn rough bed moss'.split()

def mapped(src, box):
    """Every building a map has there: OSM's, and the towns' own where that has none."""
    from pipeline.buildings.footprints import local, read
    from pipeline.common.landmarks import outline
    o = read('osm_buildings', box); o = o[~o.is_underground.fillna(False).astype(bool) & ~(o.level.fillna(0) < 0)].explode(index_parts=False); o = o[~o['class'].fillna(o.subtype).isin(['roof', 'train_station', 'transportation', 'bridge'])]; L = local(box); g = o.geometry.values; t = shapely.STRtree(read('osm_buildings', box).geometry.values); i, j = t.query(L.geometry.values, 'intersects')
    over = np.bincount(i, shapely.area(shapely.intersection(L.geometry.values[i], t.geometries[j])), len(L)); g = np.r_[np.asarray(g), np.asarray(L.geometry.values)[over < .2*L.area]]; return shapely.difference(g, outline().intersection(box))

def tile(src):
    from pipeline.common.ground import PAD, dtm, lids
    from pipeline.ground.paint import C
    from pipeline.streets import audit
    from pipeline.trees.read import standing
    from pipeline.water.mask import masks
    e0, n0 = parse(src); box = shapely.box(e0, n0, e0+SRC, n0+SRC); cover, top = (a[PAD:-PAD, PAD:-PAD] for a in overhead(src)); N = SRC+1; out = dict(src=src, deck=0, wild=0, lumpy=0., open=0., street=0, bad=0, houses=0, gone=0, cut=0, hung=0, high=0, trees=0); bad = []
    if not cover.any(): return out, bad
    T = from_origin(e0-.5, n0+SRC+.5, 1, 1); paint = lambda g: np.flipud(rasterize([x for x in g if not x.is_empty], (N, N), transform=T, dtype='u1')) > 0 if len(g) else np.zeros((N, N), bool); at = lambda A, x, y: A[np.clip(np.round(y-n0).astype(int), 0, SRC), np.clip(np.round(x-e0).astype(int), 0, SRC)]
    fp = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet'); around = gpd.read_parquet(WORK/'G5'/f'{src}_around.parquet'); solid = paint(around.geometry.values); g = dtm(src); wet = binary_dilation(masks(src)[0], iterations=2); k = cover & ~wet & ~solid; out['deck'] = int(k.sum())
    off = np.abs(g-gaussian_filter(g, 4)) > .12; far = distance_transform_edt(~cover); free = ~cover & ~wet & ~solid & (far > 5) & (far < 25); out |= dict(lumpy=100*off[k].mean() if k.any() else 0., open=100*off[free].mean() if free.any() else 0.)
    f = WORK/'G3/class'/f'{src}.png'
    if f.exists(): a = np.asarray(Image.open(f)); a = np.flipud(a[::4, ::4]); q = np.zeros((N, N), 'u1'); q[:-1, :-1] = a; out['wild'] = int((k & dry(cover, top-g) & np.isin(q, [C[c] for c in PLANT])).sum())
    r = NET.iloc[NET.sindex.query(box, predicate='intersects')]; r = r[~r.bridge]; own = shapely.STRtree(r.geometry.values)          # not what runs over the bridge itself
    audit.NET = NET; found, _, _ = audit.tile(src); near = binary_dilation(cover, iterations=2); bad += [(x, y, w, n, a) for x, y, w, c, n, a, _ in found if at(near, np.array([x]), np.array([y]))[0] and w not in ('beside', 'seam', 'building') and len(own.query(shapely.Point(x, y), 'dwithin', distance=.5))]; out['bad'] = len(bad)
    p = shapely.get_coordinates(shapely.segmentize(shapely.intersection(r.geometry.values, box), 1.)); out['street'] = int(at(cover, *p.T).sum())
    # buildings: the roofs as drawn, and how low their walls reach
    M = mapped(src, box); M = M[shapely.area(M) > 12]; built = pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')); by = {x['bid']: x for x in built}; tree = shapely.STRtree(around.geometry.values)
    for m in M:
        c = m.centroid
        if not (e0 <= c.x < e0+SRC and n0 <= c.y < n0+SRC): continue
        on = paint([m]) & cover; n = on.sum()
        if n < 12 or n < .03*m.area and n < 40: continue
        out['houses'] += 1; I = tree.query(m, 'intersects'); bids = around.bid.values[I]; low = [i for i, b in zip(I, bids) if b not in by or by[b]['method'] != 'bridge']; mine = shapely.union_all(around.geometry.values[low]) if len(low) else shapely.Polygon(); have = shapely.intersection(mine, m).area/m.area; there = (paint([mine]) & on).sum()/n
        for what, yes in (('gone', have < .2), ('cut', have >= .2 and there < .7), ('hung', any(b in by and by[b]['method'] == 'bridge' for b in bids))):
            if yes: out[what] += 1; bad.append((c.x, c.y, what, '', round(n/m.area, 2)))
        z = -np.inf
        for b in bids:
            if b not in by or by[b]['method'] == 'bridge': continue
            for wall, q, t, nrm in by[b]['lod']['2.2']:
                if wall or nrm[2] < .1: continue
                s = shapely.points(q[:, :2]); u = at(cover, q[:, 0], q[:, 1]); z = max(z, (q[u, 2]-at(top, q[u, 0], q[u, 1])).max(initial=-np.inf))
        if z > -THICK-1+.05: out['high'] += 1; bad.append((c.x, c.y, 'high', '', round(float(z), 1)))
    t = standing(src)
    if len(t): k = at(cover, t[:, 0], t[:, 1]) & (at(g, t[:, 0], t[:, 1])+t[:, 3] > at(top, t[:, 0], t[:, 1])-THICK); out['trees'] = int(k.sum()); bad += [(x, y, 'tree', '', round(h, 1)) for x, y, _, h in t[k]]
    return out, bad

def main(names, jobs, to):
    global NET
    from pipeline.streets import audit
    NET = audit.network()
    if not names: from pipeline.common.region import region; names = [s for s in region() if (WORK/'ways'/f'{s}.parquet').exists()]
    with get_context('fork').Pool(jobs) as pool: res = pool.map(tile, names, chunksize=1)
    d = pd.DataFrame([r for r, _ in res]).set_index('src'); d = d[d.deck > 0]; w = d.deck.sum(); d.loc['all'] = d.sum(); d.loc['all', ['lumpy', 'open']] = [(d.lumpy*d.deck).iloc[:-1].sum()/max(w, 1), (d.open*d.deck).iloc[:-1].sum()/max(w, 1)]; pd.set_option('display.width', 250); print((d if len(d) < 60 else d.sort_values('deck').tail(60)).round(1).to_string())
    b = pd.DataFrame([(s['src'], *x) for s, L in res for x in L], columns=['src', 'e', 'n', 'what', 'name', 'amount']); print(b.groupby('what').size().to_dict()); to and (d.to_csv(to), b.to_csv(to+'.finds.csv', index=False))
if __name__ == '__main__': a = sys.argv[1:]; opt = lambda k, v: a[a.index(k)+1] if k in a else v; main([x for x in a if x[0].isdigit() and '_' in x], int(opt('-j', 2)), opt('--out', None))
