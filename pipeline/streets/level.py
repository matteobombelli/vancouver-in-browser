"""The finished height of every made way that is not a street: lanes, paths, the seawall, steps and trails, even along their length, for pipeline/retaining/level.py to press the ground to.
usage: python -m pipeline.streets.level SRC ...      -> data/work/ways/SRC_levels.parquet, one row per way: geometry (LineString Z, map metres, a point at least every 3 m; z = top of the paving, level across),
half (half width, m), kind (lane, path, seawall, steps, trail). The tile and 25 m round it; no bridges, tunnels or decks. Heights come from the scan only (common/ground.py `fixed`), also from the neighbouring tiles."""
import os, sys, time, numpy as np, geopandas as gpd, shapely
from scipy.ndimage import gaussian_filter1d, map_coordinates, median_filter
from scipy.spatial import cKDTree
from pipeline.common.grid import CRS, SRC, WORK, parse
from pipeline.common.ground import PAD, fixed
from pipeline.streets.ways import U, Line, parts, vectors
KIND = {'lane': 'lane', 'service': 'lane', 'aisle': 'lane', 'driveway': 'lane', 'path': 'path', 'bike': 'path', 'gravel': 'path', 'plaza': 'path', 'sidewalk': 'path', 'walkway': 'path', 'steps': 'steps', 'trail': 'trail'}
ALONG = {'lane': 5., 'path': 5., 'steps': 1.2, 'trail': 3.}       # half width of the smoothing: 15 m in all on what was levelled, less where the ground is followed
NEAR, OUT = 160, 25                                                 # how far round the tile ways are read, and written

def scan(x, y):
    """The bare ground anywhere, from the tile each point lies in."""
    z = np.full(x.shape, np.nan); a, b = np.floor(x/SRC)*SRC, np.floor(y/SRC)*SRC
    for e, n in {*zip(a.ravel(), b.ravel())}:
        m = (a == e) & (b == n); g = fixed(f'{int(e)}_{int(n)}')[0]; z[m] = map_coordinates(g, [y[m]-n+PAD, x[m]-e+PAD], order=1, mode='nearest')
    return z

def lead(z, k=30):
    """The run of heights with k more at each end, along the middle slope of the first and last 12: one bad point at an end does not bend it."""
    def out(a):
        a = a[:12]; i = np.arange(len(a)); m = np.median((a[:, None]-a)[np.tril_indices(len(a), -1)]/(i[:, None]-i)[np.tril_indices(len(a), -1)]); return np.median(a-m*i)-m*np.arange(1, k+1)
    return np.r_[out(z)[::-1], z, out(z[::-1])]

def decks(src):
    from pipeline.shoreworks.shore import decks
    e, n = parse(src); return U([shapely.affinity.translate(p, e, n) for p, _ in decks(src)])

def levels(src):
    load, r = vectors(src, NEAR); roads = r.geometry[r.kind.eq('street')].values; r['group'] = r.kind.map(KIND); r = r[r.group.notna()]
    band = U(shapely.buffer(roads, 11, quad_segs=2)) if len(roads) else shapely.Polygon()
    beside = np.asarray(r.kind.eq('sidewalk')) & (shapely.length(shapely.intersection(r.geometry.values, band)) > .6*r.length.to_numpy()); r = r[~beside]          # those are lifted with their street
    ways = []
    for (k, h), g in r.groupby(['group', r.half.round(1)]): ways += [(p, k, float(h)) for p in parts(shapely.line_merge(U(g.geometry.values))) if p.length > 2]
    if not ways: return gpd.GeoDataFrame(dict(half=[], kind=[]), geometry=[], crs=CRS)
    P, Z, way, first = [], [], [], [0]
    for i, (g, k, half) in enumerate(ways):
        l = Line(g, None, 'x'); d = np.linspace(0, l.L, max(int(l.L), 2)+1); p, _, n = l.at(d); q = p[:, None]+n[:, None]*(np.linspace(-.6, .6, 5)*half)[None, :, None]
        z = np.nanmedian(scan(q[..., 0], q[..., 1]), 1); P.append(p); Z.append(z if k == 'steps' else median_filter(lead(z), 9)[30:-30]); way.append(np.full(len(p), i)); first.append(first[-1]+len(p))
    P, Z, way = map(np.concatenate, (P, Z, way)); group = np.array([k for _, k, _ in ways]); half = np.array([h for *_, h in ways]); tree = cKDTree(P); smooth = lambda z, k: gaussian_filter1d(lead(z), ALONG[k], mode='nearest')[30:-30]
    for i, (a, b) in enumerate(zip(first[:-1], first[1:])): Z[a:b] = smooth(Z[a:b], group[i])
    # two ways side by side (walk and bike track) are one surface; ways that end on another end at its height
    made = np.isin(group, ['path', 'lane'])[way]; far, near = tree.query(P, k=16, distance_upper_bound=5, workers=2); near = np.where(np.isfinite(far), near, 0); other = np.isfinite(far) & (way[near] != way[:, None]) & made[near] & made[:, None] & (far < half[way][near]+half[way][:, None]+1.2) & (np.abs(Z[near]-Z[:, None]) < 1)
    k = other.argmax(1); join = other[np.arange(len(P)), k]; mean = np.where(join, (Z+Z[near[np.arange(len(P)), k]])/2, Z); fixed_ = mean.copy()
    for i, (a, b) in enumerate(zip(first[:-1], first[1:])):
        if made[a]: fixed_[a:b] = smooth(mean[a:b], group[i])
    Z = fixed_.copy()
    for i, (a, b) in enumerate(zip(first[:-1], first[1:])):
        d = np.arange(b-a)
        for e, run in ((a, d), (b-1, d[::-1])):
            n = np.array(tree.query_ball_point(P[e], 1.5)); n = n[np.lexsort((np.hypot(*(P[n]-P[e]).T), way[n]))]; n = n[np.r_[True, np.diff(way[n]) > 0]]          # the nearest point of every way at this spot
            if len(n) > 1: h = half[way[n]]; goal = fixed_[n[h > h.max()-.3]].mean(); Z[a:b] += np.clip(goal-fixed_[e], -.8, .8)*np.clip(1-run/20, 0, 1)      # the widest decide, all of them alike
        if group[i] == 'steps' and np.ptp(Z[a:b]) < abs(Z[b-1]-Z[a])+.5: Z[a:b] = np.maximum.accumulate(Z[a:b]) if Z[b-1] >= Z[a] else np.maximum.accumulate(Z[a:b][::-1])[::-1]
    e0, n0 = parse(src); box = shapely.box(e0-OUT, n0-OUT, e0+SRC+OUT, n0+SRC+OUT); off = decks(src); sea = load('osm_water'); sea = U(sea.geometry[sea['class'].isin(['ocean', 'bay', 'strait'])].values).buffer(9); rows = []
    for i, (a, b) in enumerate(zip(first[:-1], first[1:])):
        k = np.unique(np.r_[np.arange(a, b, 3), b-1]); g = shapely.linestrings(np.c_[P[k], Z[k]]); g = shapely.intersection(g, box); g = shapely.difference(g, off) if not off.is_empty else g
        for p in parts(g):
            if p.geom_type == 'LineString' and p.length > .5: rows.append((p, half[i], 'seawall' if group[i] == 'path' and shapely.length(shapely.intersection(p, sea)) > .5*p.length else group[i]))
    return gpd.GeoDataFrame([(h, k) for _, h, k in rows], columns=['half', 'kind'], geometry=[p for p, *_ in rows], crs=CRS)

if __name__ == '__main__':
    for src in sys.argv[1:]:
        t = time.time(); L = levels(src); f = WORK/'ways'/f'{src}_levels.parquet'; tmp = f.with_suffix(f'.{os.getpid()}.parquet'); L.to_parquet(tmp); os.replace(tmp, f)
        c = shapely.get_coordinates(L.geometry.values, include_z=True); d = np.abs(c[:, 2]-scan(c[:, 0], c[:, 1])) if len(c) else np.zeros(1); print(src, f'{time.time()-t:.1f} s;', {k: f'{g.length.sum()/1000:.1f} km' for k, g in L.groupby('kind')}, 'off the scan, m:', dict(zip(('median', '90 %', '99 %', 'most'), np.nanpercentile(d, (50, 90, 99, 100)).round(2).tolist())))
