"""Streets where the scan's bare ground is the wrong level: a plaza lying over the street (Expo Boulevard), a construction pit across it (Broadway).
The street then ran up over a cliff and down again. Here its height is drawn straight from the last good point to the next, and ground.padded() puts that in.
usage: python -m pipeline.common.cuts      once for the whole city, after which terrain and everything on it must be rebuilt for the tiles it names"""
import os, numpy as np, shapely
from functools import lru_cache
from .grid import SRC, WORK, parse
FILE = WORK/'dtm'/'cuts.npy'
WIDE = {'motorway': 11, 'trunk': 11, 'primary': 11, 'secondary': 10, 'tertiary': 9}
LID = 3.5        # so far above the street the old ground was a deck: bridges/pack.py draws it back over the street
def lines():
    import geopandas as gpd
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet'); no = lambda c: ~r[c].astype(str).eq('True')
    r = r[no('is_bridge') & no('is_abandoned') & r['class'].isin([*WIDE, 'residential', 'unclassified', 'living_street'])]
    for (cls, _), g in r.groupby(['class', r.name.fillna('').where(r.name.notna(), r.id)]):
        for l in shapely.get_parts(shapely.line_merge(shapely.union_all(g.geometry.values))):
            if l.geom_type == 'LineString' and l.length > 20: yield WIDE.get(cls, 8), l
def tunnels():
    import geopandas as gpd
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet'); return shapely.STRtree(r.geometry[r.is_tunnel.astype(str).eq('True')].values)
def find(sample):
    out = []; deep = tunnels()
    for wide, l in lines():
        d = np.arange(0, l.length, 2.); p = shapely.get_coordinates(shapely.line_interpolate_point(l, d)); z = sample(p)
        if len(z) < 12 or np.isnan(z).all(): continue
        bad = np.zeros(len(z), bool); k = np.flatnonzero(np.abs(z[4:]-z[:-4]) > 2.)          # more than one in four
        for i in range(5): bad[k+i] = True
        if not bad.any(): continue
        # stretches between the cliffs; keep the longest set of them that a car could drive one after the other, and join those up
        k = np.flatnonzero(~bad & ~np.isnan(z)); S = [(q[0], q[-1]) for q in np.split(k, np.flatnonzero(np.diff(k) > 1)+1) if len(q) > 1]; best, back = [], []
        for m, (a, b) in enumerate(S):
            c = [(best[q], q) for q in range(m) if abs(z[a]-z[S[q][1]]) < .24*(a-S[q][1])+1]; v, q = max(c, default=(0, -1)); best.append(v+b-a); back.append(q)
        m = int(np.argmax(best)) if best else -1
        while m >= 0 and back[m] >= 0:
            a, b = S[back[m]][1], S[m][0]; m = back[m]
            # a street on a steep slope jumps a little too; put straight, its whole width would be a terrace in the hillside
            if b-a < 100 and not np.isnan(z[a:b+1]).any() and np.abs(up := np.linspace(z[a], z[b], b-a+1)-z[a:b+1]).max() > 1.2:
                if up.max() > -up.min():
                    way = shapely.LineString(p[a:b+1]).buffer(1.5)
                    if sum(shapely.intersection(deep.geometries[i], way).length for i in deep.query(way)) > 8: continue          # no pit: the street itself goes down into a tunnel here
                out += [(*p[i], h, wide, i == a or i == b) for i, h in zip(range(a, b+1), np.linspace(z[a], z[b], b-a+1))]
    return np.array(out).reshape(-1, 5)
@lru_cache(1)
def load(): return np.load(FILE) if FILE.exists() else np.zeros((0, 5))
def cut(src, g, pad):
    """-> (heights with the streets put right, True where a deck lies over one)."""
    e0, n0 = parse(src); C = load(); N = len(g); x, y = C[:, 0]-e0+pad, C[:, 1]-n0+pad; m = (x > -15) & (y > -15) & (x < N+15) & (y < N+15); deck = np.zeros(g.shape, bool)
    if not m.any(): return g, deck
    new = g.copy(); near = np.full(g.shape, np.inf)
    for px, py, h, w in zip(x[m], y[m], C[m, 2], C[m, 3]):
        i0, i1, j0, j1 = (int(np.clip(v, 0, N)) for v in (py-w, py+w+1, px-w, px+w+1)); i, j = np.mgrid[i0:i1, j0:j1]; d = np.hypot(i-py, j-px); s = np.s_[i0:i1, j0:j1]
        k = (d < w) & (d < near[s]); near[s][k] = d[k]; new[s][k] = h
    same = np.abs(new-g) < 1.; new[same] = g[same]; return new, new < g-LID
if __name__ == '__main__':
    from .ground import raw
    from .scan import city
    G = {}
    def sample(p):
        z = np.full(len(p), np.nan); c = np.floor((p-[483000, 5449500])/SRC).astype(int)
        for i, j in np.unique(c, axis=0):
            s = f'{483000+i*SRC}_{5449500+j*SRC}'; k = (c == (i, j)).all(1)
            if s not in T: continue
            if s not in G: G[s] = raw(s)
            e0, n0 = parse(s); from scipy.ndimage import map_coordinates; from .ground import PAD
            z[k] = map_coordinates(G[s], [p[k, 1]-n0+PAD, p[k, 0]-e0+PAD], order=1)
        return z
    T = set(city()); C = find(sample); t = FILE.with_suffix(f'.{os.getpid()}.npy'); np.save(t, C); os.replace(t, FILE)
    names, n = np.unique([f'{483000+int((x-483000)//SRC)*SRC}_{5449500+int((y-5449500)//SRC)*SRC}' for x, y in C[:, :2]], return_counts=True); print(len(C)*2, 'm of street put right:', dict(zip(names.tolist(), (n*2).tolist())))
