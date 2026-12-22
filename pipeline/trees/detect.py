"""Find every tree in a source tile: python -m pipeline.trees.detect 490500_5458500"""
import sys, json, time, numpy as np, laspy, geopandas as gpd, pandas as pd, rasterio.features as rf
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from skimage.segmentation import watershed
from pipeline.common.grid import WORK, OUT, SRC, parse, world

R, N = 0.5, int(SRC/0.5)
ORIGIN, SCALE = (-7600, -10, -6800), 0.25

def chm_of(name):
    """Ground, canopy height model (class 5) and the other rasters, row 0 = north."""
    e0, n0 = parse(name); y1 = n0+SRC
    f = laspy.read(WORK/'slice/labelled.laz')   # ponytail: slice only; point at the per-tile labelled file when there is one
    x, y, z = (np.asarray(v) for v in (f.x, f.y, f.z)); c = np.asarray(f.classification)
    i = ((y1-y)/R).astype(int); j = ((x-e0)/R).astype(int); ok = (i >= 0) & (i < N) & (j >= 0) & (j < N)
    cell = np.where(ok, i*N+j, 0)
    def grid(m, val):   # highest value per cell
        g = np.full(N*N, -np.inf, 'f4'); np.maximum.at(g, cell[m & ok], val[m & ok]); return g.reshape(N, N)
    gnd = -grid(c == 2, -z); gnd[~np.isfinite(gnd)] = np.nan
    wat = np.isfinite(grid(c == 9, z))
    # water = closer to a water return than to a ground return
    dg = ndi.distance_transform_edt(np.isnan(gnd), return_distances=True, return_indices=True)
    dw = ndi.distance_transform_edt(~wat)
    water = dw < dg[0]
    ship = (dg[0]*R > 6) & (dw*R < 40)                      # moored hulls and decks: no ground seen for metres, water close
    gnd = gnd[tuple(dg[1])]
    fp = gpd.read_file(WORK/'slice/fp.gpkg')
    bld = rf.rasterize(fp.geometry, out_shape=(N, N), transform=from_origin(e0, y1, R, R), dtype='uint8') > 0
    hag = z - gnd.ravel()[cell]
    veg = (c == 5) & ok & (hag < 60)
    chm = grid(veg, hag); chm[~np.isfinite(chm)] = 0
    return dict(e0=e0, y1=y1, gnd=gnd, water=water, ship=ship, bld=bld, fp=fp, chm=chm, cell=cell[veg], hag=hag[veg],
                multi=np.asarray(f.number_of_returns)[veg] > 1)

def planar_cells(s):
    """Cells whose 2.5 m neighbourhood is a plane (roof, deck, container, ship)."""
    k = 5; u = np.arange(k)-k//2; full = ndi.minimum_filter(s, k) > 2
    s = s.astype('f8'); mean = ndi.uniform_filter(s, k); var = ndi.uniform_filter(s*s, k)-mean**2
    one = np.ones(k)/k
    sx = ndi.correlate1d(ndi.correlate1d(s, u/k, axis=1), one, axis=0)
    sy = ndi.correlate1d(ndi.correlate1d(s, u/k, axis=0), one, axis=1)
    res = var - (sx**2 + sy**2)/np.mean(u**2)
    return full & (res < 0.15**2)

def detect(name):
    d = chm_of(name); chm = d['chm']
    closed = ndi.grey_closing(chm, 3)                       # fill pinholes between pulses
    filled = np.where(chm > 0, chm, closed)
    s = ndi.gaussian_filter(filled, 0.8)
    s[(filled <= 0) | d['water']] = 0
    # local maxima, window radius growing with height
    peak = np.zeros(chm.shape, bool)
    bands = [(2.5, 7, 2), (7, 13, 3), (13, 20, 4), (20, 28, 5), (28, 60, 6)]   # height from, to, radius in cells
    for lo, hi, r in bands:
        yy, xx = np.ogrid[-r:r+1, -r:r+1]
        peak |= (s >= lo) & (s < hi) & (s == ndi.maximum_filter(s, footprint=xx*xx+yy*yy <= r*r+1))
    lab, n = ndi.label(peak, np.ones((3, 3))); ids = np.arange(1, n+1)
    pos = np.array(ndi.maximum_position(s, lab, ids))
    markers = np.zeros(chm.shape, 'i4'); markers[tuple(pos.T)] = ids
    top = np.r_[0, s[tuple(pos.T)]]
    crown = watershed(-s, markers, mask=s > 2)
    crown[s < 0.4*top[crown]] = 0
    ii, jj = np.indices(chm.shape)
    crown[np.hypot(ii-pos[:, 0][crown-1], jj-pos[:, 1][crown-1])*R > 2+0.3*top[crown]] = 0

    L = crown.ravel(); count = lambda w=None, l=L: np.bincount(l, w, n+1)[1:]
    area = count(); radius = np.sqrt(area*R*R/np.pi)
    pl = L[d['cell']]
    pts = count(l=pl); multi = count(d['multi'].astype(float), pl)/np.maximum(pts, 1)
    height = np.array(ndi.maximum(chm, crown, ids))        # apex from the raw model
    planar = count(planar_cells(filled).ravel().astype(float))/np.maximum(area, 1)
    near = count(ndi.binary_dilation(d['bld'], iterations=3).ravel().astype(float))/np.maximum(area, 1)
    inwater = d['water'][tuple(pos.T)] | (ndi.distance_transform_edt(~d['ship'])[tuple(pos.T)]*R < 8) | d['bld'][tuple(pos.T)]
    # elongation from second moments
    a = np.maximum(area, 1)
    mi, mj = count(ii.ravel().astype(float))/a, count(jj.ravel().astype(float))/a
    cii = count((ii.ravel().astype(float))**2)/a-mi**2+1/12; cjj = count((jj.ravel().astype(float))**2)/a-mj**2+1/12
    cij = count((ii*jj).ravel().astype(float))/a-mi*mj
    half = np.hypot((cii-cjj)/2, cij); elong = np.sqrt((cii+cjj)/2+half)/np.sqrt(np.maximum((cii+cjj)/2-half, 1/12))
    # pointedness: how far the surface has dropped, per metre out, between 30% and 80% of the radius
    rr = np.r_[1, radius]
    q = np.hypot(ii-pos[:, 0][crown-1], jj-pos[:, 1][crown-1]).ravel()*R/rr[L]
    ring = (q > 0.3) & (q < 0.8) & (L > 0)
    rn = count(ring.astype(float)); drop = height - count(np.where(ring, filled.ravel(), 0))/np.maximum(rn, 1)
    slope = np.where(rn > 0, drop/(0.55*np.maximum(radius, .5)), 0)

    t = pd.DataFrame(dict(row=pos[:, 0], col=pos[:, 1], height=height, radius=radius, area=area, points=pts,
                          multi=multi, planar=planar, near_bld=near, elong=elong, slope=slope))
    why = np.select([
        inwater, (t.height < 2.5) | (t.height > 60), t.radius < 0.8, t.points < 6,
        t.multi < 0.25, (t.planar > 0.45) | ((t.planar > 0.2) & (t.multi < 0.45)),
        t.elong > 4,                                     # wires, jibs, facade slivers
        (t.near_bld > 0.6) | ((t.near_bld > 0.2) & (t.multi < 0.55)),   # wall edges, awnings
        (t.height > 12) & (t.height/t.radius > 9) & (t.radius < 1.4),   # masts and poles
        (t.height > 25) & (t.multi < 0.6),               # cranes, towers missing from the footprints
    ], ['water', 'height', 'thin', 'sparse', 'returns', 'planar', 'elongated', 'edge', 'pole', 'crane'], 'tree')
    t['why'] = why
    t['e'] = d['e0']+(t.col+.5)*R; t['n'] = d['y1']-(t.row+.5)*R
    t['z'] = d['gnd'][t.row, t.col]
    ratio = t.height/t.radius
    t['kind'] = ((t.height > 9) & (((ratio > 4.3) & (t.slope > 2)) | (ratio > 7))).astype('u1')
    t['seed'] = ((t.col.astype('u8')*73856093) ^ (t.row.astype('u8')*19349663) >> np.uint64(3)).astype('u1')
    return t, d

def write(t):
    wx, wy, wz = world(t.e.to_numpy(), t.n.to_numpy(), t.z.to_numpy())
    r = np.zeros(len(t), np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('height', 'u1'), ('radius', 'u1'), ('kind', 'u1'), ('seed', 'u1')]))
    for k, v, o in zip('xyz', (wx, wy, wz), ORIGIN): r[k] = np.clip(np.round((v-o)/SCALE), 0, 65535)
    r['height'] = np.clip(np.round(t.height/0.5), 0, 255); r['radius'] = np.clip(np.round(t.radius/0.1), 0, 255)
    r['kind'], r['seed'] = t.kind, t.seed
    dest = OUT/'trees'; dest.mkdir(parents=True, exist_ok=True); (dest/'trees.bin').write_bytes(r.tobytes())
    json.dump(dict(file='trees.bin', count=len(r), stride=r.itemsize, origin=ORIGIN, scale=SCALE,
                   fields=[[k, r.dtype[k].str, r.dtype.fields[k][1]] for k in r.dtype.names],
                   units=dict(height=0.5, radius=0.1, kind=['broadleaf', 'conifer'])), open(dest/'trees.json', 'w'))

if __name__ == '__main__':
    start = time.time(); name = sys.argv[1]
    t, d = detect(name)
    print('rejected', t.why.value_counts().to_dict())
    t = t[t.why == 'tree'].drop(columns=['why', 'row', 'col']).reset_index(drop=True)
    write(t)
    (WORK/'G12').mkdir(parents=True, exist_ok=True); t.to_parquet(WORK/'G12/trees.parquet')
    print(f'trees {len(t)} conifer {int(t.kind.sum())} median h {t.height.median():.1f} r {t.radius.median():.1f} in {time.time()-start:.0f}s')
