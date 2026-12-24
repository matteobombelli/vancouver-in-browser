"""Which photos show which shopfront best -> data/work/photos/pick.parquet: a row per wall and photo (wall = SRC:bid:number), best first.
usage: python -m pipeline.photos.pick [photos per wall]"""
import sys, numpy as np, pandas as pd, shapely, glob, re
from concurrent.futures import ProcessPoolExecutor
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK
from pipeline.photos.camera import see
OUT = WORK/'photos'; UP = 2.2                        # a camera on a car or in a hand, metres above the pavement
def sun(t):
    """Its height over Vancouver in degrees, near enough to tell day from night. t: UTC"""
    n = t.dt.day_of_year+t.dt.hour/24; h = np.radians(15*(t.dt.hour+t.dt.minute/60-12)-123.1); d = np.radians(-23.44*np.cos(2*np.pi*(n+10)/365)); p = np.radians(49.25)
    return np.degrees(np.arcsin(np.sin(p)*np.sin(d)+np.cos(p)*np.cos(d)*np.cos(h)))
def photos():
    d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(OUT/'list/*.parquet')))]).drop_duplicates('id'); d = d[d.rot.notna() & d.par.notna() & d['head'].notna()]
    from pipeline.photos.camera import turn
    solved = np.array([p is not None and len(p) > 1 and abs(p[1]) > 1e-6 for p in d.par]) | (d.cam == 'spherical'); d = d[solved & d.fixed & (sun(d.t) > 3)]
    up = np.array([-turn(r)[1, 2] for r in d.rot]); d = d.assign(over=(up < -.8) & (d.cam != 'spherical')); return d[(up > .8) | d.over].reset_index(drop=True)      # over: a camera mounted upside down; the picture itself is served upright
def walls(src):
    f = WORK/'names'/f'{src}_walls.parquet'; w = pd.read_parquet(f); w = w[(w.side == 1) & (w.long > 3)].copy(); w['wall'] = [f'{src}:{b}:{int(x*10) % 100000}_{int(y*10) % 100000}' for b, x, y in zip(w.bid, w.x, w.y)]; w['nx'], w['ny'] = w.uy, -w.ux; return w
def one(q):
    src, most = q; W = walls(src)
    if not len(W): return None
    e, n = map(int, src.split('_')); d = D[(D.x > e-60) & (D.x < e+1560) & (D.y > n-60) & (D.y < n+1560)]
    if not len(d): return None
    import geopandas as gpd
    G = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet').geometry.values; T = shapely.STRtree(shapely.buffer(G, -1.2)); K = cKDTree(d[['x', 'y']].to_numpy()); out = []
    for w in W.itertuples():
        A = np.array([w.x, w.y]); u = np.array([w.ux, w.uy]); nv = np.array([w.nx, w.ny]); m = A+u*w.long/2; js = K.query_ball_point(m, 26+w.long/2); t = np.linspace(.3, w.long-.3, 12); rows = []
        for j in js:
            c = d.iloc[j]; p = A+u*t[:, None]-[c.x, c.y]; far = -(p[0]@nv)
            if not 4 < far < 40: continue
            size = (2048, round(2048*c.h/c.w)) if c.w >= c.h else (round(2048*c.w/c.h), 2048)
            a, b, ok = see(c, np.r_[np.c_[p, np.full(12, 3.-UP)], np.c_[p, np.full(12, .5-UP)]], size); ok = ok[:12] & ok[12:]
            if not ok.any(): continue
            du = np.abs(np.gradient(a[:12]))/(t[1]-t[0]); ok &= du > 18                     # pixels per metre along the wall
            if ok.sum() < 3: continue
            rows.append((j, ok, np.where(ok, np.minimum(du, 90), 0), c))
        if not rows: continue
        L = shapely.linestrings([np.array([[c.x, c.y], A+u*np.average(t, weights=ok)+nv*.8]) for _, ok, _, c in rows]); hid = set(T.query(L, predicate='intersects')[0]); rows = [r for i, r in enumerate(rows) if i not in hid]
        have = np.zeros(12); seen = set()
        for k in range(most):                       # each next one adds what the ones before do not show
            best = max((r for r in rows if r[0] not in seen), key=lambda r: (np.maximum(r[2]*(.55+.09*max(r[3].t.year-2016, 0)*.5)-.75*have, 0)).sum(), default=None)
            if best is None: break
            g = best[2]*(.55+.09*max(best[3].t.year-2016, 0)*.5)
            if np.maximum(g-.75*have, 0).sum() < 25: break
            seen.add(best[0]); have = np.maximum(have, g); out.append((w.wall, w.x, w.y, w.ux, w.uy, w.long, k, best[3].id, best[3].t.year, float(best[1].mean()), float(best[2][best[1]].mean())))
    return pd.DataFrame(out, columns='wall x y ux uy long rank id year part ppm'.split())
def start(d): global D; D = d
if __name__ == '__main__':
    most = int(sys.argv[1]) if len(sys.argv) > 1 else 5; d = photos(); print(len(d), 'photos with a solved camera'); S = sorted(re.search(r'(\d+_\d+)_walls', f)[1] for f in glob.glob(str(WORK/'names/*_walls.parquet')))
    with ProcessPoolExecutor(6, initializer=start, initargs=(d,)) as P: r = [x for x in P.map(one, [(s, most) for s in S]) if x is not None]
    r = pd.concat(r, ignore_index=True); f = OUT/'pick.parquet'
    if f.exists(): old = pd.read_parquet(f); r = pd.concat([old, r[~r.wall.isin(old.wall)]], ignore_index=True)      # a wall keeps its photos: the notes read from them count on it (delete the file to pick all anew)
    r.to_parquet(f); n = sum(len(walls(s)) for s in S); print(f'{r.wall.nunique()} of {n} shop walls seen, {r.id.nunique()} photos', r.year.value_counts().sort_index().to_dict())
