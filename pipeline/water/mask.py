"""1 m land/water mask of a source tile, on the node grid terrain uses (row 0 = south, node [i, j] = corner + (j, i) metres).
Kept in data/work/water, and made again when this file has changed."""
import os, numpy as np, shapely, geopandas as gpd
from scipy import ndimage as nd
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import SRC, WORK, parse
SEA, SHORE = .29, .45                  # the terrain's lowest land, just over the sea (.29)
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
def blue(e0, n0, N, sea=False):
    """Where OpenStreetMap has water. sea: only the sea, its bays and the river."""
    t = gpd.read_parquet(WORK/'vec/osm_water.parquet', bbox=(e0, n0, e0+N, n0+N)); t = t[(t.subtype.isin(['physical', 'ocean', 'river']) | (not sea))]; t = t[t.geometry.geom_type.isin(['Polygon', 'MultiPolygon'])]; return burn(shapely.make_valid(t.geometry.values), e0, n0, N)
def dry(water, src, i, j, c, z, e0, n0):
    """Land taken for water because the laser saw no ground there and the gap joins the sea: below a bridge's approach, or in the woods of a cliff. Dry where the nearest ground
    is much nearer than any water the laser saw and stands higher than a shore does, unless OpenStreetMap has water there. i, j, c, z: the points, by cell."""
    from pipeline.retaining.under import ways
    N = len(water); no = np.zeros_like(water); b = blue(e0, n0, N)
    if not (water & ~b).any(): return no
    H = ways(src, PAD)[1]; o = [parse(src)[0]-e0, parse(src)[1]-n0]; D = burn([shapely.union_all([l.buffer(h+9) for l, h in H])], -o[0], -o[1], N) if H else no
    seen = lambda k: (lambda m: (m.__setitem__((i[k], j[k]), False), m)[1])(np.ones((N, N), bool)); ground, sea = c == 2, (c == 9) & (z < .8); g = np.zeros((N, N)); g[i[ground], j[ground]] = z[ground]
    near, k = nd.distance_transform_edt(seen(ground), return_indices=True); high = g[tuple(k)]; out = water & ~b & (high > np.where(D, 3, 6)) & (nd.distance_transform_edt(seen(sea)) > 2.5*near+4)
    if not out.any(): return no
    out = nd.binary_dilation(out, iterations=2) & water & (high > 2.5) & ~b
    # and what was sea only through such a strip: no water seen in it either
    L, n = nd.label(water & ~out, np.ones((3, 3))); hits, sure, size = (np.bincount(L[m], minlength=n+1) for m in (~seen(sea), b, L > 0))
    touch = np.zeros(n+1, bool); touch[L[nd.binary_dilation(out, np.ones((3, 3)))]] = True; gone = touch & (hits < 500) & (sure < .3*size); gone[0] = False; return out | gone[L]
def specks(water, h, seen, e0, n0):
    """Small low patches out in the sea that no map knows: waves, or a shoal that the tide covers."""
    N = len(water); L, n = nd.label(~water, np.ones((3, 3))); size = np.bincount(L.ravel(), minlength=n+1); edge = np.unique(np.r_[L[0], L[-1], L[:, 0], L[:, -1]]); some = size < 2000; some[0] = False; some[edge] = False
    if not some.any(): return np.zeros_like(water)
    a, b = (gpd.read_parquet(WORK/f'vec/osm_{t}.parquet', bbox=(e0, n0, e0+N, n0+N)) for t in ('land', 'infrastructure')); a = a[(a.subtype != 'physical') & ~a['class'].isin(['wetland', 'beach', 'sand'])]; b = b[b['class'].isin(['breakwater', 'pier', 'groyne', 'quay', 'dyke'])]
    known = burn(shapely.buffer(shapely.make_valid(np.r_[a.geometry.values, b.geometry.values]), 4), e0, n0, N) if len(a)+len(b) else np.zeros_like(water)
    held = np.bincount(L[known], minlength=n+1) > 0; tall = np.bincount(L[seen & (h > 1.1)], minlength=n+1) > .2*np.bincount(L[seen], minlength=n+1); return (some & ~held & ~tall)[L]
def find(src):
    e0, n0 = parse(src); N = SRC+1+2*PAD; e0 -= PAD; n0 -= PAD; f = scan_read(src, PAD); c = np.asarray(f.classification); z = np.asarray(f.z)
    i = np.clip((np.asarray(f.y)-n0).round().astype(int), 0, N-1); j = np.clip((np.asarray(f.x)-e0).round().astype(int), 0, N-1)
    g = np.zeros((N, N), bool); g[i[c == 2], j[c == 2]] = True
    w9 = np.zeros((N, N), bool); sea = (c == 9) & (z < .8); w9[i[sea], j[sea]] = True
    y, x = np.ogrid[-3:4, -3:4]; land = nd.binary_closing(np.pad(g, 4, 'edge'), x*x+y*y <= 9)[4:-4, 4:-4] & ~(w9 & ~g)
    # water = what isn't land AND holds a real body of sea returns (pools and courtyards don't)
    lab, n = nd.label(~land); hits = np.bincount(lab[w9], minlength=n+1); hits[0] = 0; water = (hits >= 500)[lab]
    water = big(water, MIN_AREA); water = ~big(~water, MIN_AREA)
    # the scan was flown at low tide: banks and mud that it took for ground lie under water here, and in the deep nothing came back at all
    n = np.bincount(i[c == 2]*N+j[c == 2], minlength=N*N).reshape(N, N); h = np.bincount(i[c == 2]*N+j[c == 2], z[c == 2], N*N).reshape(N, N); w = nd.gaussian_filter((n > 0).astype('f4'), 1.5); h0 = np.where(n > 0, h/np.maximum(n, 1), 0).astype('f4'); h = nd.gaussian_filter(h0, 1.5)/np.maximum(w, 1e-6)
    salt = blue(e0, n0, N, True); far = nd.distance_transform_edt(np.pad(salt, 1, constant_values=True))[1:-1, 1:-1] > PAD-20
    tall = np.zeros((N, N), 'f4'); tall[i[z > 3], j[z > 3]] = 1; tall = nd.gaussian_filter(tall, 2.5) > .1          # a hall on piles, a ship
    wave = far & ~water & (w > .004) & (h < 1.3) & ~tall; wave = far & ~water & (nd.distance_transform_edt(~(nd.distance_transform_edt(wave) > 7)) < 10)          # far out, broad sheets of waves that the scan took for ground; a jetty is narrow
    t = gpd.read_parquet(WORK/'vec/osm_land.parquet', bbox=(e0, n0, e0+N, n0+N)); t = t[t['class'].isin(['wetland', 'beach', 'sand', 'shingle', 'bare_rock'])]
    creek = burn(shapely.make_valid(t.geometry.values), e0, n0, N) & (w > .05) & (h < SEA) if len(t) else False          # outside the dykes; the fields behind them lie as low, and dry
    k = nd.distance_transform_edt(n == 0, return_distances=False, return_indices=True) if n.any() else None; void = (w < .004) & (h0[tuple(k)] < 1.2 if n.any() else True) & ~tall          # nothing came back; not a river in its canyon, nor a hall on piles
    # a scan flown at a higher tide took some of the water's surface for ground: level to a centimetre or two, and as high as the water beside it; wet sand slopes or ripples
    k = (c == 9) & (z < 1.6); sums = lambda k, v=None: np.bincount(i[k]*N+j[k], v, N*N).reshape(N, N).astype('f4'); blur = lambda a, r: nd.gaussian_filter(a, r); u = blur(sums(k), 6); tide = np.zeros_like(water)
    if u.max() > .02:
        u = np.where(u > .02, blur(sums(k, z[k]), 6)/np.maximum(u, .02), np.nan); d, q = nd.distance_transform_edt(np.isnan(u), return_indices=True); u = u[tuple(q)]
        k = c == 2; m = np.maximum(blur(sums(k), 2), 1e-6); mean = blur(sums(k, z[k]), 2)/m; rough = np.sqrt(np.maximum(blur(sums(k, z[k]**2), 2)/m-mean**2, 0)); tide = salt & ~water & (m > .3) & (np.abs(mean-u) < .03) & (rough < .02) & (d < 80)
        tide = ~water & (nd.distance_transform_edt(~(nd.distance_transform_edt(tide) > 4)) < 5.5) & (mean < u+.1)
    flood = salt & (void | ((w >= .004) & (h < SHORE)) | wave) | tide | creek; water = big(water | flood, MIN_AREA); water = ~big(~water, MIN_AREA)
    water |= salt & specks(water, h0, n > 0, e0, n0)
    water &= ~dry(water, src, i, j, c, z, e0, n0)
    low = np.full((N, N), np.inf); m = (c == 0) & (z < 1.6) & (z > .4); np.minimum.at(low, (i[m], j[m]), z[m])
    cut = lambda a: a[PAD:-PAD, PAD:-PAD]
    from pipeline.water.rivers import TIDE, padded, PAD as Q
    U, S = padded(src)          # a river above the tide is no sea, though its water joins it
    if S is not None: o = PAD-Q; water[o:N-o, o:N-o] &= ~(S > TIDE)
    return cut(water), cut(low), float(np.median(z[sea])) if sea.any() else None
