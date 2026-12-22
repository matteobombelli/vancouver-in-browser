"""Find every tree in a source tile (and MARGIN metres around it) from the scan. Run through pipeline.trees.pack."""
import numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from skimage.segmentation import watershed
from pipeline.common.scan import read as scan_read
from pipeline.common.footprints import footprints as outlines
from pipeline.common.grid import WORK, SRC, parse

R, MARGIN, TALL = 0.5, 20, 75
N = int((SRC+2*MARGIN)/R)

def vec(name, box):
    g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = g.geometry.make_valid(); return g

def buildings(src):
    """The tile's footprints; OSM outlines while pipeline.buildings has not built the tile yet."""
    if (WORK/'G5'/f'{src}_around.parquet').exists(): return outlines(src)
    print('no footprints for', src, '- using OSM outlines'); e0, n0 = parse(src)
    return vec('osm_buildings', shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60))[['geometry']]

def raster(geoms, x0, y1):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    return rf.rasterize(geoms, out_shape=(N, N), transform=from_origin(x0, y1, R, R), dtype='uint8') > 0 if geoms else np.zeros((N, N), bool)

def chm_of(src):
    """Ground, canopy height model and the other rasters over tile + margin, row 0 = north."""
    e0, n0 = parse(src); x0, y1 = e0-MARGIN, n0+SRC+MARGIN
    f = scan_read(src, MARGIN)
    x, y, z = f.x, f.y, f.z.astype('f4'); lab, cls = f.label, f.classification
    i = ((y1-y)/R).astype(int); j = ((x-x0)/R).astype(int); ok = (i >= 0) & (i < N) & (j >= 0) & (j < N)
    cell = np.where(ok, i*N+j, 0); del x, y, i, j
    def grid(m, val):   # highest value per cell
        g = np.full(N*N, -np.inf, 'f4'); np.maximum.at(g, cell[m & ok], val[m & ok]); return g.reshape(N, N)
    gnd = -grid(cls == 2, -z); gnd[~np.isfinite(gnd)] = np.nan
    if not np.isfinite(gnd).any(): gnd[:] = 0
    wat = np.isfinite(grid(cls == 9, z))
    # water = closer to a water return than to a ground return
    dg, gi = ndi.distance_transform_edt(np.isnan(gnd), return_indices=True)
    dw = ndi.distance_transform_edt(~wat) if wat.any() else np.full((N, N), 1e9)
    gnd = gnd[tuple(gi)]; del gi
    box = shapely.box(x0, y1-N*R, x0+N*R, y1)
    land = vec('osm_land', box); parks = vec('city_parks_polygon_representation', box)
    green = raster([*land.geometry[land['class'].isin(['wood', 'forest'])], *parks.geometry], x0, y1)   # thick canopy hides the ground
    water = np.where(green, dw*R <= 1, dw < dg)
    ship = (dg*R > 6) & (dw*R < 40) & ~green                 # moored hulls and decks: no ground seen for metres, water close
    del dg, dw, wat
    fp = buildings(src)
    bld = raster(fp.geometry, x0, y1)
    hag = z - gnd.ravel()[cell]
    # pipeline.common.labels marks what is not a building; where it has not run, take the unclassified points over 2 m
    veg = ok & (hag < TALL) & ((lab == 5) | ((lab == 0) & (cls == 0) & (hag > 2) & ~bld.ravel()[cell]))
    chm = grid(veg, hag); chm[~np.isfinite(chm)] = 0
    return dict(e0=x0, y1=y1, gnd=gnd, water=water, ship=ship, bld=bld, fp=fp, chm=chm, cell=cell[veg], hag=hag[veg], multi=f.number_of_returns[veg] > 1)

def planar_cells(s):
    """Cells whose 2.5 m neighbourhood is a plane (roof, deck, container, ship)."""
    k = 5; u = np.arange(k)-k//2; full = ndi.minimum_filter(s, k) > 2
    s = s.astype('f8'); mean = ndi.uniform_filter(s, k); var = ndi.uniform_filter(s*s, k)-mean**2
    one = np.ones(k)/k
    sx = ndi.correlate1d(ndi.correlate1d(s, u/k, axis=1), one, axis=0)
    sy = ndi.correlate1d(ndi.correlate1d(s, u/k, axis=0), one, axis=1)
    res = var - (sx**2 + sy**2)/np.mean(u**2)
    return full & (res < 0.15**2)

COLUMNS = 'e n height radius area points multi planar near_bld elong slope filled base row col'.split()
# one crown never grows wider than this (radius, m), so pieces of it are joined only up to there
widest = lambda h: 1.6+.33*h

def join(crown, s, pos, top, records):
    """Pieces of one crown -> one: neighbours with only a shallow dip between their tops, unless the City has a trunk under each. -> new number of every old one."""
    n = len(pos); num = np.arange(n+1); area = np.bincount(crown.ravel(), minlength=n+1)*R*R; held = np.zeros(n+1, bool)
    if len(records): held[crown[tuple(records.T)]] = True
    held[0] = False; A, B, S = [], [], []
    for a, b, sa, sb in ((crown[1:], crown[:-1], s[1:], s[:-1]), (crown[:, 1:], crown[:, :-1], s[:, 1:], s[:, :-1])):
        k = (a != b) & (a > 0) & (b > 0); A.append(np.minimum(a[k], b[k])); B.append(np.maximum(a[k], b[k])); S.append(np.minimum(sa[k], sb[k]))
    A, B, S = map(np.concatenate, (A, B, S)); key, at = np.unique(A.astype('i8')*(n+1)+B, return_inverse=True)
    pass_ = np.full(len(key), -1., 'f4'); np.maximum.at(pass_, at, S); A, B = key//(n+1), key % (n+1)
    dip = np.minimum(top[A], top[B])-pass_; lim = .3+.09*np.minimum(top[A], top[B])
    away = np.hypot(*(pos[A-1]-pos[B-1]).T)*R
    k = np.flatnonzero((dip < lim) & (away < widest(np.maximum(top[A], top[B])))); k = k[np.argsort(dip[k]/lim[k], kind='stable')]
    def root(i):
        while num[i] != i: num[i] = num[num[i]]; i = num[i]
        return i
    for a, b in zip(A[k].tolist(), B[k].tolist()):
        a, b = root(a), root(b)
        if a == b or (held[a] and held[b]): continue
        if top[a] < top[b]: a, b = b, a
        if np.sqrt((area[a]+area[b])/np.pi) > widest(top[a]) or np.hypot(*(pos[a-1]-pos[b-1]))*R > widest(top[a]): continue
        num[b] = a; area[a] += area[b]; held[a] |= held[b]
    return np.array([root(i) for i in range(n+1)])

def detect(src, records=np.zeros((0, 2))):
    """records: map x, y of trunks the City knows, which keep the crowns over them apart."""
    d = chm_of(src); chm = d['chm']
    closed = ndi.grey_closing(chm, 3)                       # fill pinholes between pulses
    filled = np.where(chm > 0, chm, closed); del closed
    s = ndi.gaussian_filter(filled, 0.8)
    s[(filled <= 0) | d['water']] = 0
    # local maxima, window radius growing with height
    peak = np.zeros(chm.shape, bool); ci, cj = np.nonzero((s >= 2.5) & (s == ndi.maximum_filter(s, 3))); top = s[ci, cj]
    for lo, hi, r in [(2.5, 7, 2), (7, 13, 3), (13, 20, 4), (20, 28, 5), (28, TALL, 6)]:   # height from, to, radius in cells
        k = np.flatnonzero((top >= lo) & (top < hi)); yy, xx = np.mgrid[-r:r+1, -r:r+1]; o = xx*xx+yy*yy <= r*r+1
        round_ = s[np.clip(ci[k, None]+yy[o], 0, N-1), np.clip(cj[k, None]+xx[o], 0, N-1)].max(1) if len(k) else top[k]; k = k[top[k] >= round_]; peak[ci[k], cj[k]] = True
    lab, n = ndi.label(peak, np.ones((3, 3))); ids = np.arange(1, n+1); del peak
    if not n: return pd.DataFrame(columns=COLUMNS+['why']).astype({c: float for c in COLUMNS}), d
    pos = np.array(ndi.maximum_position(s, lab, ids)); del lab
    markers = np.zeros(chm.shape, 'i4'); markers[tuple(pos.T)] = ids
    top = np.r_[0, s[tuple(pos.T)]].astype('f4')
    crown = watershed(-s, markers, mask=s > 2); del markers
    crown[s < 0.4*top[crown]] = 0
    rc = np.c_[(d['y1']-records[:, 1])/R, (records[:, 0]-d['e0'])/R].astype(int); rc = rc[((rc >= 0) & (rc < N)).all(1)]
    num = join(crown, s, pos, top, rc); del s
    kept = np.unique(num[1:]); new = np.zeros(n+1, 'i4'); new[kept] = np.arange(1, len(kept)+1); crown = new[num][crown]
    pos = pos[kept-1]; top = np.r_[0, top[kept]]; n = len(kept); ids = np.arange(1, n+1)
    ii, jj = (a.astype('f4') for a in np.ogrid[:N, :N])
    pr, pc = (np.r_[pos[-1, k], pos[:, k]].astype('f4') for k in (0, 1))
    dist = np.hypot(ii-pr[crown], jj-pc[crown])*R
    crown[dist > 1.35*widest(top[crown])] = 0

    L = crown.ravel(); count = lambda w=None, l=L: np.bincount(l, w, n+1)[1:]
    area = count(); radius = np.sqrt(area*R*R/np.pi)
    pl = L[d['cell']]
    pts = count(l=pl); multi = count(d['multi'].astype('f4'), pl)/np.maximum(pts, 1)
    height = np.minimum(np.array(ndi.maximum(chm, crown, ids)), 1.08*top[1:]+1)        # apex from the raw model, but not a stray echo above it
    # where up the tree its echoes come from: `filled` = share between 25 and 70 % of the height (a lamp or pole has next to none), `base` = bottom of the crown
    rel = np.clip((d['hag']/np.maximum(np.r_[1, height][pl], 1)*20).astype(int), 0, 19)
    bins = np.bincount(pl.astype('i8')*20+rel, minlength=(n+1)*20).reshape(-1, 20)[1:].astype(float); tall = np.maximum(bins[:, 2:].sum(1), 1)
    filled_ = bins[:, 5:14].sum(1)/tall; base = (np.cumsum(bins[:, 2:], 1) < .1*tall[:, None]).sum(1)/20+.1
    planar = count(planar_cells(filled).ravel().astype('f4'))/np.maximum(area, 1)
    near = count(ndi.binary_dilation(d['bld'], iterations=3).ravel().astype('f4'))/np.maximum(area, 1)
    at = tuple(pos.T)
    inwater = d['water'][at] | d['bld'][at]
    if d['ship'].any(): inwater |= ndi.distance_transform_edt(~d['ship'])[at]*R < 8
    # pointedness: how far the surface has dropped, per metre out, between 30% and 80% of the radius
    q = dist.ravel()/np.r_[1, radius].astype('f4')[L]; del dist
    ring = (q > 0.3) & (q < 0.8) & (L > 0); del q
    rn = count(ring.astype('f4')); drop = height - count(np.where(ring, filled.ravel(), 0))/np.maximum(rn, 1); del ring
    slope = np.where(rn > 0, drop/(0.55*np.maximum(radius, .5)), 0)
    # elongation from second moments, on the crown cells only
    k = np.flatnonzero(L); l = L[k]; ci, cj = (k//N).astype(float), (k % N).astype(float)
    a = np.maximum(area, 1); mom = lambda w: count(w, l)/a
    mi, mj = mom(ci), mom(cj)
    cii = mom(ci*ci)-mi**2+1/12; cjj = mom(cj*cj)-mj**2+1/12; cij = mom(ci*cj)-mi*mj
    half = np.hypot((cii-cjj)/2, cij); elong = np.sqrt((cii+cjj)/2+half)/np.sqrt(np.maximum((cii+cjj)/2-half, 1/12))

    t = pd.DataFrame(dict(row=pos[:, 0], col=pos[:, 1], height=height, radius=radius, area=area, points=pts,
                          multi=multi, planar=planar, near_bld=near, elong=elong, slope=slope, filled=filled_, base=base,
                          cr=mi, cc=mj))
    why = np.select([
        inwater, (t.height < 2.5) | (t.height > TALL), t.radius < 0.8, t.points < 6,
        t.multi < 0.25, (t.planar > 0.45) | ((t.planar > 0.2) & (t.multi < 0.45)),
        t.elong > 4,                                     # wires, jibs, facade slivers
        (t.near_bld > 0.6) | ((t.near_bld > 0.2) & (t.multi < 0.55)),   # wall edges, awnings
        (t.height > 12) & (t.height/t.radius > 9) & (t.radius < 1.4),   # masts and poles
        (t.height > 25) & (t.multi < 0.6),               # cranes, towers missing from the footprints
    ], ['water', 'height', 'thin', 'sparse', 'returns', 'planar', 'elongated', 'edge', 'pole', 'crane'], 'tree')
    t['why'] = why
    # a pointed tree stands under its tip, a round one nearer the middle of its crown
    mid = np.clip((2.2-t.slope)/1.2, 0, .6)
    t['e'] = d['e0']+(t.col+(t.cc-t.col)*mid+.5)*R; t['n'] = d['y1']-(t.row+(t.cr-t.row)*mid+.5)*R
    return t.drop(columns=['cr', 'cc']), d
