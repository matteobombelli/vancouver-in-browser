"""Rivers above the tide: their sloping surface as the scan has it (the sea is one plane, ponds are level)."""
import numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from scipy import ndimage as nd
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.scan import read
PAD, TIDE, DEEP = 40, .5, .6                 # neighbours looked at, so both sides of a tile edge agree; above TIDE it is a river, below it the sea; the bed lies DEEP below the surface
def shapes(src):
    e0, n0 = parse(src); g = gpd.read_parquet(WORK/'vec/osm_water.parquet', bbox=(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD)); g = g[g['class'].isin(['river', 'stream']) & g.geom_type.isin(['Polygon', 'MultiPolygon'])]
    p = [p for q in g.geometry for p in shapely.get_parts(shapely.make_valid(q)) if p.geom_type == 'Polygon' and 100 < p.area < 1e6 and p.intersects(shapely.box(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD))]          # not the Fraser, which is all tide
    return shapely.union_all(p) if p else None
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
    e0, n0 = parse(src); w = burn([U.buffer(-.7)], e0, n0, SRC+1) & (S > .3); dry = nd.binary_opening(w & (nd.gaussian_filter(np.asarray(G, 'f4'), 1.5) > S+.35), iterations=2); return np.where(w & ~dry, np.maximum(S-DEEP, .36), B)
