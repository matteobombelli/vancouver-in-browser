"""Rivers above the tide: their sloping surface as the scan has it (the sea is one plane, ponds are level).
usage: python -m pipeline.water.rivers      once for the region: where the water runs across bars that the scan, taken at low water, shows dry from bank to bank -> data/work/vec/river_channels.parquet"""
import numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from scipy import ndimage as nd
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.scan import read
CHANNELS = WORK/'vec/river_channels.parquet'
PAD, TIDE, DEEP = 40, .5, .6                 # neighbours looked at, so both sides of a tile edge agree; above TIDE it is a river, below it the sea; the bed lies DEEP below the surface
def shapes(src):
    e0, n0 = parse(src); g = gpd.read_parquet(WORK/'vec/osm_water.parquet', bbox=(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD)); g = g[g['class'].isin(['river', 'stream']) & g.geom_type.isin(['Polygon', 'MultiPolygon'])]
    p = [p for q in g.geometry for p in shapely.get_parts(shapely.make_valid(q)) if p.geom_type == 'Polygon' and 100 < p.area < 1e6 and p.intersects(shapely.box(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD))]          # not the Fraser, which is all tide
    if not p: return None
    w = gpd.read_parquet(WORK/'vec/osm_water.parquet', bbox=(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD)); w = shapely.make_valid(w.geometry[(w['class'] == 'water') & w.geom_type.isin(['Polygon', 'MultiPolygon'])].values); U = shapely.union_all(p)
    w = w[(shapely.area(w) < 3e4) & (shapely.area(shapely.intersection(shapely.buffer(w, 1.5), U)) > 60)]          # an arm or a pool of the same river, mapped by itself
    return shapely.union_all([*p, *w]).buffer(.6, join_style='mitre').buffer(-.6, join_style='mitre') if len(w) else U
@lru_cache(3)
def padded(src):
    """-> (the rivers as one shape or None, height of the surface on the 1 m nodes of the tile and PAD around it, out to 25 m from the river; nan elsewhere)."""
    from pipeline.water.mask import burn
    U = shapes(src); e0, n0 = parse(src); N = SRC+1+2*PAD
    if U is None: return None, None
    f = read(src, PAD, only=(2, 9)); k = shapely.contains_xy(U.buffer(.5), f.x, f.y); x, y, z = (np.asarray(v)[k] for v in (f.x, f.y, f.z))
    if len(z) < 50: return None, None
    c = np.clip(np.round(y-n0+PAD).astype(int), 0, N-1)*N+np.clip(np.round(x-e0+PAD).astype(int), 0, N-1); use = np.ones(len(z), bool); S = None
    for sigma in (8, 6, 5, 5):          # the mean first, then only what lies low: the water between the boulders and beside the bars
        a, b = (nd.gaussian_filter(np.bincount(c[use], v, N*N).reshape(N, N).astype(float), sigma, truncate=5) for v in (None, z[use])); S = np.where(a > 1e-5, b/np.maximum(a, 1e-9), np.nan); use = ~(z > S.ravel()[c]+.05)
    d, i = nd.distance_transform_edt(np.isnan(S), return_indices=True); S = S[tuple(i)]; r = burn([U], e0-PAD, n0-PAD, N)
    if not r.any(): return None, None
    d, i = nd.distance_transform_edt(~r, return_indices=True); return U, np.where(d < 25, S[tuple(i)], np.nan)
def surface(src): U, S = padded(src); return U, None if S is None else S[PAD:-PAD, PAD:-PAD]
def bed(src, G):
    """Height of the river bed on the tile's 1 m nodes, very high where no water runs: outside, and on bars and rocks that stand out of it. G: the ground."""
    U, S = surface(src); B = np.full((SRC+1, SRC+1), 1e4)
    if U is None: return B
    from pipeline.water.mask import burn
    e0, n0 = parse(src); w = burn([U.buffer(-.7)], e0, n0, SRC+1) & (S > .3); dry = nd.binary_opening(w & (nd.gaussian_filter(np.asarray(G, 'f4'), 1.5) > S+.35), iterations=2); B = np.where(w & ~dry, np.maximum(S-DEEP, .36), B)
    if not CHANNELS.exists(): return B
    c = gpd.read_parquet(CHANNELS, bbox=(e0-9, n0-9, e0+SRC+9, n0+SRC+9)).geometry.values
    if not len(c): return B
    d = nd.distance_transform_edt(~burn(c, e0-9, n0-9, SRC+19))[9:-9, 9:-9]; return np.where((d < 6) & (S > .3), np.minimum(B, np.maximum(S-DEEP+.42*d, .36)), B)          # its banks rise 0.42 m a metre
def channels(step=2):
    """The line the water takes from end to end of every river and arm, as low and as far from the banks as it can: as polygons 3 to 9 m wide."""
    from skimage.graph import MCP_Geometric
    from pipeline.common.ground import dtm
    from pipeline.common.region import region
    from pipeline.water.mask import burn
    own = {}
    for src in map(str, region()):
        U, S = surface(src)
        if U is None: continue
        e0, n0 = parse(src); d = np.where(burn([U.buffer(-.7)], e0, n0, SRC+1) & (S > .3), nd.gaussian_filter(np.asarray(dtm(src), 'f4'), 1.5)-S, np.nan)
        if np.isfinite(d).any(): own[int(e0), int(n0)] = d[::step, ::step]
    x0, y0 = np.min(list(own), 0); n = SRC//step; D = np.full(((max(y for _, y in own)-y0)//step+n+1, (max(x for x, _ in own)-x0)//step+n+1), np.nan, 'f4')
    for (x, y), d in own.items(): i, j = (y-y0)//step, (x-x0)//step; k = np.isfinite(d); D[i:i+n+1, j:j+n+1][k] = d[k]
    lab, m = nd.label(np.isfinite(D), np.ones((3, 3))); out = []
    for q, box in enumerate(nd.find_objects(lab), 1):
        wet = np.pad(lab[box] == q, 1); at = np.array([box[0].start-1, box[1].start-1])
        if wet.sum()*step*step < 600: continue
        bank = nd.distance_transform_edt(wet)*step; half = nd.maximum_filter(bank, 21); d = np.pad(np.nan_to_num(D[box], nan=9), 1)
        far = lambda seeds: (lambda c: np.where(np.isfinite(c), c, -1))(MCP_Geometric(np.where(wet, 1., -1)).find_costs(seeds)[0])*step
        cost = np.where(wet, .2+1.5*np.clip(d+.1, 0, 2.5)+.8/(bank+1), -1); top = lambda a: tuple(int(v) for v in np.unravel_index(np.argmax(a), a.shape)); seeds = [top(far([tuple(np.argwhere(wet)[0])]))]
        for _ in range(40):
            f = far(seeds); end = top(f)
            if f[end] < max(60, 2.5*half[end]): break
            g = MCP_Geometric(cost); g.find_costs(seeds, [end]); path = np.array(g.traceback(end)); seeds += [tuple(map(int, p)) for p in path]
            if len(path) < 5: continue
            p = nd.gaussian_filter1d((path+at).astype(float), 2.5, axis=0, mode='nearest')*step+(y0, x0); r = np.clip(.2*half[tuple(path.T)], 1.5, 4.5); r = nd.gaussian_filter1d(r*(1+.35*np.sin(np.arange(len(r))*.31+np.sin(np.arange(len(r))*.113)*2)), 2)
            out.append(shapely.union_all([shapely.LineString([a[::-1], b[::-1]]).buffer(w) for a, b, w in zip(p[:-1:2], [*p[2::2], p[-1]], r[::2])]).simplify(.3))
    gpd.GeoDataFrame(geometry=[p for q in out for p in shapely.get_parts(q)], crs=26910).to_parquet(CHANNELS, write_covering_bbox=True); return out
if __name__ == '__main__':
    o = channels(); print(len(o), 'channels', round(sum(p.length for p in o)/2000, 1), 'km')
