"""How far a source lies from the 2022 scan: slides building outlines over the scanned heights until the walls fit. The result goes into SHIFT in pipeline/common/grid.py.
usage: python -m pipeline.towns.offset TABLE[+dx,dy] TOWN_OR_TILE [...]   TABLE = a parquet of outlines in data/work/vec, a town = 'ubc', 'nv', 'ri', 'city' (its 12 most built-up leaves).
Prints the metres still to ADD to that table (0, 0 = it fits), and the spread between leaves."""
import sys, geopandas as gpd, numpy as np, rasterio.features as rf, shapely
from concurrent.futures import ProcessPoolExecutor
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter
from pipeline.common.grid import CRS, LEAF, WORK, leaves, parse
from pipeline.common.region import region, town
from pipeline.common.scan import DIR, read
R, REACH = .25, 5.; N = int(LEAF/R)
def fill(a): return a[tuple(distance_transform_edt(~np.isfinite(a), return_distances=False, return_indices=True))]
def heights(e, n, S=LEAF):
    """Metres above ground, 0 to 4, in a square of S m on a 25 cm grid, row 0 = north."""
    p = read((e, n, e+S, n+S)); at = lambda r, m: (np.clip((n+S-p.y[m])/r, 0, S/r-1).astype(int), np.clip((p.x[m]-e)/r, 0, S/r-1).astype(int)); N = int(S/R)
    g = np.full((S, S), np.inf); m = np.isin(p.classification, (2, 9)); np.minimum.at(g, at(1., m), p.z[m]); g = fill(g)
    h = np.full((N, N), -np.inf); np.maximum.at(h, at(R, slice(None)), p.z); return np.clip(fill(h)-np.kron(g, np.ones((4, 4))), 0, 4)
def surface(job):
    """Score of every slide of up to REACH metres on one leaf: height just inside the outlines minus height just outside."""
    leaf, polys = job; e, n = parse(leaf); T = from_origin(e, n+LEAF, R, R); burn = lambda g: rf.rasterize(g[~shapely.is_empty(g)], out_shape=(N, N), transform=T).astype('f4')
    A = burn(polys); inn = A-burn(shapely.buffer(polys, -.75)); out = burn(shapely.buffer(polys, .75))-A
    H = heights(e, n); H -= H.mean(); c = np.fft.irfft2(np.fft.rfft2(H)*np.conj(np.fft.rfft2(inn/inn.sum()-out/out.sum())), s=H.shape); k = int(REACH/R)
    return np.roll(c, (k, k), (0, 1))[:2*k+1, :2*k+1]
def peak(c):
    c = gaussian_filter(c, 1); k = c.shape[0]//2; i, j = np.unravel_index(c[1:-1, 1:-1].argmax(), (2*k-1, 2*k-1)); i += 1; j += 1
    f = lambda a, b, d: np.clip(.5*(a-d)/(a-2*b+d), -.5, .5) if a-2*b+d else 0
    return (j-k+f(c[i, j-1], c[i, j], c[i, j+1]))*R, -(i-k+f(c[i-1, j], c[i, j], c[i+1, j]))*R
def measure(g, where, most=12):
    """g: outlines (GeoSeries, EPSG:26910); where: towns or tiles -> (dx, dy), its spread, leaves used."""
    g = np.asarray(g[g.area > 40]); tree = shapely.STRtree(g); jobs = []
    for s in [t for t in region() if t in where or town(t) in where]:
        for l in leaves(s):
            if not (DIR/f'{l}.npy').exists(): continue
            e, n = parse(l); k = tree.query(shapely.box(e+6, n+6, e+LEAF-6, n+LEAF-6), predicate='contains')
            if len(k) > 14: jobs.append((l, g[k]))
    jobs = sorted(jobs, key=lambda j: -len(j[1]))[:most]
    if not jobs: return None
    with ProcessPoolExecutor(2) as pool: c = list(pool.map(surface, jobs))
    each = np.array([peak(x) for x in c]); return np.array(peak(sum(c))), np.abs(each-np.median(each, 0)).mean(0), [j[0] for j in jobs], each
if __name__ == '__main__':
    t, _, add = sys.argv[1].partition('+'); g = gpd.read_parquet(WORK/'vec'/f'{t}.parquet').geometry
    if add: g = g.translate(*map(float, add.split(',')))
    for w in sys.argv[2:]:
        r = measure(g, [w])
        print(t, w, 'no outlines on scanned leaves' if r is None else f'add {r[0].round(2)} m, leaves differ by {r[1].round(2)} m ({len(r[2])} leaves)', flush=True)
