"""Cars on the open top decks of car parks, fitted to the returns above the drawn roof. cars.pack draws them and
rooftops.pack leaves their returns out; both call find(), which depends only on the source data."""
import json, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pipeline.common.grid import WORK
from pipeline.cars.pack import SIZE, footprint, contacts, fit, split, left
from pipeline.rooftops.scene import Scene, main_angle, box_samples

class Lot:                                  # all fit() asks of a tile: every deck is a parking lot
    def context(s, p): return 'lot'

def car_parks(sc):
    """Buildings mapped as car parks: the footprint's own class, or mostly under multi-storey / rooftop parking."""
    inf = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet')
    tags = [json.loads(t) if isinstance(t, str) else {} for t in inf.source_tags]
    area = (inf['class'] == 'parking') & inf.geom_type.str.contains('Polygon'); kind = np.array([t.get('parking') for t in tags], object)
    U, under = (shapely.union_all(inf.geometry[area & np.isin(kind, k)].values) for k in (['multi-storey', 'rooftop'], ['underground']))
    mine = sc.fp.loc[[b['bid'] for b in sc.built]]; mine = mine[~mine.post2022]
    share = lambda g: shapely.area(shapely.intersection(mine.geometry.values, g))/mine.area.values
    return sorted(mine.index[((mine['class'] == 'parking') | (share(U) > .6)) & (share(under) < .5)])

def solid(car, q):
    """A car's returns cover its box from side to side at car height; walls, huts and planters mostly don't."""
    d = car['d']; u, v = (q-car['c'])@d, (q-car['c'])@left(d); L, W = car['L'], car['W']; m = (abs(u) < L/2) & (abs(v) < W/2)
    if not 1.3 <= car['mH'] <= 1.95 or m.sum() < 8: return False
    n = int(L/.6); cells = set(zip(((u[m]/L+.5)*n).astype(int), ((v[m]/W+.5)*3).astype(int)))
    return len(cells) >= .5*n*3 and np.linalg.eigvalsh(np.cov(u[m], v[m]))[0] >= .42**2

def stand(sc, bid, c, d, L, W):
    """Roof height at the centre, pitch and roll, if the whole box is over this roof, without a step, and all wheels touch."""
    n = left(d); i, j = sc.cells(*box_samples(c[0], c[1], L+.2, W+.2, np.arctan2(d[1], d[0])))
    if not (sc.id[i, j] == bid).all() or np.ptp(sc.z[i, j]) > .4: return None
    g = sc.z[sc.cells(*contacts(c, d, L, W, 'car').T)].astype(float)
    pitch = np.arctan((g[:2].mean()-g[2:].mean())/(.62*L)); roll = np.arctan((g[::2].mean()-g[1::2].mean())/(W-.28))
    fitted = g.mean()+np.array([1, 1, -1, -1])*np.tan(pitch)*.31*L+np.array([1, -1, 1, -1])*np.tan(roll)*(W/2-.14)
    if np.abs(fitted-g).max() > .035 or abs(pitch) > .25 or abs(roll) > .12: return None
    return float(g.mean()), float(pitch), float(roll)

@lru_cache(None)
def find(src):
    """(scene, car-park bids, vehicles as cars.pack dicts plus bid)."""
    sc = Scene(src); bids = car_parks(sc); sc.points(); x, y, z, i, j = sc.all
    f = sc.inside[i, j] & np.isin(sc.id[i, j], bids); h = np.where(f, z-sc.z[i, j], 0)
    tall = cKDTree(np.c_[x, y][f & (h > 3)]) if (f & (h > 3)).any() else None       # huts, walls, trees
    low = f & (h > .3) & (h < 2.6); cars = []
    for bid in bids:
        k = np.flatnonzero(low & (sc.id[i, j] == bid))
        if len(k) < 10: continue
        P = np.c_[x[k], y[k]]; pairs = cKDTree(P).query_pairs(.85, output_type='ndarray')
        lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), (len(P), len(P))), directed=False)[1]
        ang = main_angle(sc.fp.geometry[bid]); a = np.array([np.cos(ang), np.sin(ang)]); found = []
        for blob in range(lab.max()+1):
            g = np.flatnonzero(lab == blob)
            if len(g) < 10: continue
            q, qh = P[g], h[k[g]]; uv = np.c_[(q-q.mean(0))@a, (q-q.mean(0))@left(a)]; pieces = []
            split(uv, qh, np.arange(len(g)), True, pieces)
            for idx, turned in pieces:
                car = fit(Lot(), q[idx], qh[idx], np.zeros(len(idx)), a, turned, uv[idx])
                if isinstance(car, str) or not solid(car, P): continue
                if tall is not None and tall.query(car['c'])[0] < car['W']/2+.3: continue
                found.append(dict(car, bid=bid, inten=-1))
        placed = []
        for car in sorted(found, key=lambda c: -c['pts']):
            d = car['d']; n = left(d)
            for du, dv in sorted(((u, v) for u in (0, -.3, .3, -.6, .6) for v in (0, -.3, .3, -.6, .6)), key=lambda s: np.hypot(*s)):
                c = car['c']+d*du+n*dv; box = footprint(c, d, car['L'], car['W'])
                if any(box.distance(o['box']) < .08 for o in placed): continue
                if (s := stand(sc, bid, c, d, car['L'], car['W'])) is None: continue
                car.update(c=c, box=box, z=s[0], pitch=s[1], roll=s[2]); placed.append(car); break
        if len(placed) >= 3: cars += placed         # one or two lone fits among the huts are not a car park in use
    return sc, bids, cars
