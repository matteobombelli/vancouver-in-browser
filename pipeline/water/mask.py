"""1 m land/water mask of a source tile, on the node grid terrain uses (row 0 = south, node [i, j] = corner + (j, i) metres).
Kept in data/work/water, and made again when this file has changed."""
import os, numpy as np, shapely, geopandas as gpd
from scipy import ndimage as nd
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import SRC, WORK, parse
MIN_AREA, PAD = 50, 100      # PAD: metres of the neighbours looked at, so the coast runs straight across tile edges
def big(m, n):
    """Drop connected blobs of m smaller than n cells."""
    lab, _ = nd.label(m, np.ones((3, 3))); keep = np.bincount(lab.ravel()) >= n; keep[0] = False; return keep[lab]
def masks(src):
    """-> water, pier (bool grids; pier cells are also water), deck height grid, sea level at the time of the scan (0.29, the harbour's, where there is no sea)."""
    f = WORK/'water'/f'{src}.npz'
    if not f.exists() or f.stat().st_mtime < os.path.getmtime(__file__):
        f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npz'); r = find(src); np.savez_compressed(t, water=r[0], low=r[1].astype('f4'), level=np.nan if r[2] is None else r[2]); os.replace(t, f)
    r = np.load(f); w = r['water']; level = float(r['level'])
    return w, np.zeros_like(w), r['low'], .29 if np.isnan(level) else level     # docks and decks are real meshes now (pipeline/shoreworks); nothing is drawn from the pier mask
def burn(shapes, e0, n0, N):
    """True at the nodes of an N x N metre grid that lie inside."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    g = [p for p in shapely.get_parts(np.asarray(shapes, object)) if p.geom_type == 'Polygon' and not p.is_empty]
    return np.flipud(rasterize(g, (N, N), transform=from_origin(e0-.5, n0+N-.5, 1, 1), dtype='uint8')).astype(bool) if g else np.zeros((N, N), bool)
def blue(e0, n0, N):
    """Where OpenStreetMap has water."""
    t = gpd.read_parquet(WORK/'vec/osm_water.parquet', bbox=(e0, n0, e0+N, n0+N)); t = t[t.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]; return burn(shapely.make_valid(t.geometry.values), e0, n0, N)
def dry(water, src, i, j, c, z, e0, n0):
    """Land below a bridge's approach that was taken for water: the laser sees no ground there, and the strip joins the sea at its far end. Dry where the nearest ground
    is much nearer than any water the laser saw and stands higher than a shore does, unless OpenStreetMap has water there. i, j, c, z: the points, by cell."""
    from pipeline.retaining.under import ways
    H = ways(src, PAD)[1]; o = [parse(src)[0]-e0, parse(src)[1]-n0]; N = len(water); no = np.zeros_like(water)
    if not H or not water.any(): return no
    D = burn([shapely.union_all([l.buffer(h+9) for l, h in H])], -o[0], -o[1], N) & water
    if not D.any(): return no
    seen = lambda k: (lambda m: (m.__setitem__((i[k], j[k]), False), m)[1])(np.ones((N, N), bool)); ground, sea = c == 2, (c == 9) & (z < .8); g = np.zeros((N, N)); g[i[ground], j[ground]] = z[ground]
    near, k = nd.distance_transform_edt(seen(ground), return_indices=True); high = g[tuple(k)]; out = D & (high > 3) & (nd.distance_transform_edt(seen(sea)) > 2.5*near+4)
    if not out.any(): return no
    b = blue(e0, n0, N); out = nd.binary_dilation(out, iterations=2) & water & (high > 2.5) & ~b
    # and what was sea only through such a strip: no water seen in it either
    L, n = nd.label(water & ~out, np.ones((3, 3))); hits, sure, size = (np.bincount(L[m], minlength=n+1) for m in (~seen(sea), b, L > 0))
    touch = np.zeros(n+1, bool); touch[L[nd.binary_dilation(out, np.ones((3, 3)))]] = True; gone = touch & (hits < 500) & (sure < .3*size); gone[0] = False; return out | gone[L]
def find(src):
    e0, n0 = parse(src); N = SRC+1+2*PAD; e0 -= PAD; n0 -= PAD; f = scan_read(src, PAD); c = np.asarray(f.classification); z = np.asarray(f.z)
    i = np.clip((np.asarray(f.y)-n0).round().astype(int), 0, N-1); j = np.clip((np.asarray(f.x)-e0).round().astype(int), 0, N-1)
    g = np.zeros((N, N), bool); g[i[c == 2], j[c == 2]] = True
    w9 = np.zeros((N, N), bool); sea = (c == 9) & (z < .8); w9[i[sea], j[sea]] = True
    y, x = np.ogrid[-3:4, -3:4]; land = nd.binary_closing(np.pad(g, 4, 'edge'), x*x+y*y <= 9)[4:-4, 4:-4] & ~(w9 & ~g)
    # water = what isn't land AND holds a real body of sea returns (pools and courtyards don't)
    lab, n = nd.label(~land); hits = np.bincount(lab[w9], minlength=n+1); hits[0] = 0; water = (hits >= 500)[lab]
    water = big(water, MIN_AREA); water = ~big(~water, MIN_AREA)
    water &= ~dry(water, src, i, j, c, z, e0, n0)
    low = np.full((N, N), np.inf); m = (c == 0) & (z < 1.6) & (z > .4); np.minimum.at(low, (i[m], j[m]), z[m])
    cut = lambda a: a[PAD:-PAD, PAD:-PAD]
    return cut(water), cut(low), float(np.median(z[sea])) if sea.any() else None
