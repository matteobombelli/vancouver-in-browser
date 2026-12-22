"""Far backdrop: one static mesh out to ~30 km. usage: python -m pipeline.backdrop.build (runs fetch first if needed)"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import Delaunay
import geopandas as gpd
from shapely import contains_xy, union_all
from pipeline.common.grid import WORK, OUT, SRC, world, corner, parse
from pipeline.common.region import region
from pipeline.common import tiles
from pipeline.backdrop.fetch import BOX, R, run as fetch
MAPPED = 600   # the vector map covers the region and this many metres round it
NAME = f'{BOX[0]}_{BOX[1]}'

def en(i, j): return BOX[0]+(j+.5)*R, BOX[3]-(i+.5)*R
def real(E, N):
    """Raster cells inside the finished tiles of the region: the backdrop hides under them."""
    m = np.zeros(E.shape, bool)
    for t in region():
        if (OUT/'terrain/2'/f'{t}.glb').exists(): e0, n0 = parse(t); m |= (E > e0) & (E < e0+SRC) & (N > n0) & (N < n0+SRC)
    return m
def lowest(E, N, m, h):
    """Lowest finished ground in each raster cell of the region (the cell's edges too), elsewhere the coarse height."""
    from pipeline.common.ground import height
    out = np.where(m, np.inf, h); a = np.arange(-15, 16, 7.5); dx, dy = map(np.ravel, np.meshgrid(a, a))
    for t in region():
        e0, n0 = parse(t); k = np.nonzero(m & (E > e0) & (E < e0+SRC) & (N > n0) & (N < n0+SRC))
        if len(k[0]): x, y = np.clip(E[k][:, None]+dx, e0, e0+SRC-.01), np.clip(N[k][:, None]+dy, n0, n0+SRC-.01); out[k] = np.nanmin(height(t)(x.ravel(), y.ravel()).reshape(x.shape), 1)
    return np.where(np.isfinite(out), out, h)
def load():
    if not (WORK/'D8/dem.npz').exists(): fetch()
    h = np.nan_to_num(np.load(WORK/'D8/dem.npz')['z'], nan=0.)
    n = len(h); E, N = en(*np.mgrid[0:n, 0:n])
    std = np.sqrt(np.maximum(ndi.uniform_filter((h-ndi.uniform_filter(h, 5))**2, 5), 0))
    w = ndi.binary_opening((h <= .35) & (std < .45))
    lab = ndi.label(w)[0]; w &= (np.bincount(lab.ravel()) >= 150)[lab]
    # below-sea-level farmland (Serpentine, Nicomekl, Pitt) is not water; the far SW corner is all strait
    w &= ~(((E > 504500) & (N > 5434000) & (N < 5446500)) | ((E > 499000) & (N > 5434000) & (N < 5440500)))
    w |= (E < 480000) & (N < 5434000)
    # round the city the 30 m heights blur narrow water (False Creek, Coal Harbour): use the mapped shoreline there
    g = gpd.read_parquet(WORK/'vec/osm_water.parquet'); g = g[g.geom_type.isin(['Polygon', 'MultiPolygon']) & (g.area > 15000)]
    m = real(E, N); k = np.nonzero(ndi.distance_transform_edt(~m)*R < MAPPED); w[k] = contains_xy(union_all(g.geometry.buffer(0).values), E[k], N[k])
    return h, w, E, N, m

def spacing(m):
    d = ndi.distance_transform_edt(~m)*R; s = np.clip(60+(d-1500)*190/15000, 60, 250)
    return np.where(m & (ndi.distance_transform_edt(m)*R > 2*R), 160, s)   # hidden under the real city, so no need for detail there

def lattice(mask, step):
    """One cell per (step x step*.866) hexagonal site, as a boolean raster."""
    n = len(mask); out = np.zeros_like(mask); ys = np.arange(0, n, step*.866/R)
    for k, y in enumerate(ys):
        x = np.arange((k % 2)*step/2/R, n, step/R); out[int(y), x.astype(int)] = True
    return out & mask

def points(h, w, s):
    """Cells to use as vertices: hex lattices by distance, the coastline on both sides, and the summits."""
    land = ~w; dl = ndi.distance_transform_edt(land)*R; dw = ndi.distance_transform_edt(w)*R
    P = np.zeros_like(w)
    for lo, hi, step in ((0, 80, 60), (80, 105, 90), (105, 140, 120), (140, 180, 160), (180, 230, 200), (230, 999, 250)):
        band = (s >= lo) & (s < hi); P |= lattice(band & land & (dl > .6*s), step)
    P |= lattice(w & (dw > 400), 600)
    for side in (land & (dl <= R), w & (dw <= R)):     # thin the shoreline to about one point per 0.8 spacing
        i, j = np.nonzero(side)
        for k in (60, 100, 160, 250):
            q = np.abs(s[i, j]-k) == np.min(np.abs(s[i, j][:, None]-[60, 100, 160, 250]), axis=1); c = max(1, int(round(.8*k/R)))
            _, first = np.unique((i[q]//c)*100000+j[q]//c, return_index=True); P[i[q][first], j[q][first]] = True
    P |= (h == ndi.maximum_filter(h, 11)) & (h > 150) & land
    n = len(h); P[[0, 0, -1, -1], [0, -1, 0, -1]] = True
    edge = np.arange(0, n, 20); P[0, edge] = P[-1, edge] = P[edge, 0] = P[edge, -1] = True
    return P

def surface(T, z, n):
    """Heights of the triangulation on every raster cell."""
    i, j = np.mgrid[0:n, 0:n]; q = np.c_[j.ravel(), i.ravel()]; t = T.find_simplex(q); b = np.einsum('ijk,ik->ij', T.transform[t, :2], q-T.transform[t, 2])
    return (z[T.simplices[t]]*np.c_[b, 1-b.sum(1)]).sum(1).reshape(n, n)

def smooth(a, lo, hi):
    t = np.clip((a-lo)/(hi-lo), 0, 1); return t*t*(3-2*t)

def colours(h, slope, E, N):
    rng = np.random.default_rng(1)
    def noise(m):   # value noise, cells of m raster steps, -1..1
        k = len(h)//m+2; return ndi.map_coordinates(rng.uniform(-1, 1, (k, k)), [(5488000-N)/R/m, (E-BOX[0])/R/m], order=1, mode='nearest')
    a, b = noise(20), noise(5)
    mix = lambda c, col, f: c+(np.array(col, float)-c)*f[..., None]
    c = np.zeros(h.shape+(3,))+(56, 72, 56)                                  # conifer
    c = mix(c, (76, 88, 66), smooth(a+.6*b, -.1, .9))                        # second-growth patches
    c = mix(c, (86, 90, 74), smooth(h, 1100, 1400))                          # thinning subalpine
    urban = smooth(-h-60*a, -300, -140)*smooth(-slope, -.28, -.12)*smooth(E, 478000, 482000)*smooth(-N, -5470000, -5467000)
    c = mix(c, (114, 110, 100), urban*(.85+.15*b))
    c = mix(c, (112, 112, 108), smooth(h+80*b, 900, 1250)*smooth(slope, .7, 1.1))   # rock
    c = mix(c, (205, 210, 216), smooth(h+90*b, 1360, 1520)*smooth(-slope, -1.3, -.7)*.85)   # early snow
    return np.clip(c*(1+.06*b[..., None]), 0, 255)

def run():
    h, w, E, N, city = load(); n = len(h); s = spacing(city)
    # sunk so the detailed tiles hide it, yet clear of the water; only at the shore of finished tiles does it go under, or it would stick out into their harbour
    built = np.zeros_like(city)
    for t in (OUT/'terrain/0').glob('*.glb'):
        e0, n0 = map(int, t.stem.split('_')); built |= (E > e0) & (E < e0+500) & (N > n0) & (N < n0+500)
    # a coarse triangle over a gully or a cliff cuts through the hills: in there take the lowest ground a triangle can reach, not the ground itself
    under = ndi.minimum_filter(np.where(w, 0, np.minimum(lowest(E, N, city, h), h)), 13)-15.
    built &= ndi.distance_transform_edt(~w)*R < 150; low = np.where(city, np.minimum(np.maximum(h, 3.)-15., under), np.maximum(h, 3.)); z = np.where(w, -10., np.where(built, low, np.where(city, np.minimum(np.maximum(low, 1.5), under+14), np.maximum(low, 1.5))))   # Richmond lies at 1 m: stay under it
    flat = ndi.maximum_filter(h, 9)-ndi.minimum_filter(h, 9) < 8; s = np.where(flat, np.maximum(s, 160), s)   # deltas need no fine mesh
    s = np.where(city & (ndi.binary_dilation(w, iterations=2) & ndi.binary_dilation(~w, iterations=2)), 60, s)   # but the city's shoreline does
    P = points(h, w, s); rim = city & ~ndi.binary_erosion(city) | ndi.binary_dilation(city) & ~city; P |= rim & (np.add(*np.mgrid[0:n, 0:n]) % 2 == 0)   # the step down follows the border
    for _ in range(3):   # add vertices where the mesh misses the ground most: this is what keeps ridges and gullies
        i, j = np.nonzero(P); T = Delaunay(np.c_[j, i]); err = np.abs(surface(T, z[i, j], n)-z)*(~w & ~city)*(ndi.distance_transform_edt(~P) >= 2)
        P |= (err > np.maximum(11, (s-60)*.2+11)) & (err == ndi.maximum_filter(err, 5))
    i, j = np.nonzero(P); ve, vn = en(i, j); vz = z[i, j]
    F = Delaunay(np.c_[ve, vn]).simplices   # counter-clockwise seen from above
    g = ndi.gaussian_filter(np.where(w, 0, h), 1.5); gy, gx = np.gradient(g, R); gy = -gy   # d/dnorth
    N3 = np.stack([-gx, np.ones_like(h), gy], -1); N3 /= np.linalg.norm(N3, axis=-1)[..., None]
    nrm = N3[i, j]; nrm[w[i, j]] = (0, 1, 0)
    col = colours(g, np.hypot(gx, gy), E, N)[i, j]
    o = np.array(corner(NAME)); pos = np.stack([*world(ve, vn, vz)], -1)-o
    m = {'POSITION': pos.astype('f4'), 'NORMAL': (nrm*127).round().astype('i1'), 'COLOR_0': np.c_[col, np.full(len(col), 255)].round().astype('u1'), 'indices': F.astype('u4').ravel()}
    out = OUT/'backdrop'; tiles.glb(out/'backdrop.glb', [m], NAME); tiles.compress(out)
    print(f'{len(vz)} vertices, {len(F)} triangles, {(out/"backdrop.glb").stat().st_size/1e6:.2f} MB')
    check(np.c_[ve, vn, vz], F, h, E, N); g = lowest(E, N, city, h); up = (surface(Delaunay(np.c_[j, i]), vz, n)-g)[city & ~w]; print(f'above the real ground in the region: {(up > 0).mean():.3%} of cells, worst {up.max():.1f} m')

def check(V, F, h, E, N):
    for name, e, n0, true in (('Grouse', 494430, 5470360, 1231), ('Seymour', 504000, 5471150, 1449), ('Black', 484150, 5471300, 1217)):
        near = np.hypot(V[:, 0]-e, V[:, 1]-n0) < 450; z = V[near, 2].max(); d = h[np.hypot(E-e, N-n0) < 450].max()
        print(f'{name}: mesh {z:.0f} m, DEM {d:.0f}, published {true}, mesh error {z-true:+.0f} m')

if __name__ == '__main__': run()
