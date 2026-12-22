"""The ground as it is drawn and stood on, for one source tile -> data/work/ground/SRC.npz, which pipeline/common/ground.py reads.
From the scan's bare ground: lumps taken off the carriageway, the sidewalk's true level (the scan already sees it 15 cm above the gutter), crisp steps at walls
(find.py), and the triangles of the near mesh. usage: python -m pipeline.retaining.level SRC      run it again when surfaces(), find.py or this changes"""
import sys, os, time, numpy as np, shapely, geopandas as gpd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, median_filter
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.ground import DIR, PAD, STEP, N, fixed
from pipeline.common.scan import read
from pipeline.common.footprints import footprints
from pipeline.retaining import find, net
from pipeline.retaining.mesh import active, surface
KERB = .15                              # sidewalk above the road
YARD, EDGE, ROAD, HIDDEN, WILD = .12, .1, .05, .3, .2     # how far the near mesh may be from the ground: anywhere, within 4 m of a sidewalk, on a carriageway, under a sidewalk slab, in a wood
def mask(geom, src):
    """True at the 1 m nodes inside, with the margin; row 0 = south."""
    e0, n0 = parse(src); n = SRC+1+2*PAD; g = [x for x in shapely.get_parts(geom) if x.geom_type == 'Polygon' and not x.is_empty]
    return np.flipud(rasterize(g, (n, n), transform=from_origin(e0-PAD-.5, n0+SRC+PAD+.5, 1, 1), dtype='uint8')).astype(bool) if g else np.zeros((n, n), bool)
def soft(g, m, s):
    """Smoothed within a mask only."""
    w = gaussian_filter(m.astype('f4'), s); return gaussian_filter(np.where(m, g, 0).astype('f4'), s)/np.maximum(w, 1e-4)
def pavement(g, road, walk, low, drive):
    """-> ground with an even carriageway and room for the sidewalk slab, and the level the slab is lifted from (its surface less KERB)."""
    if not drive.any(): return g, g
    d = distance_transform_edt(drive); med = median_filter(g, 5); g = np.where((d >= 2) & (np.abs(g-med) > .06), med, g); s = soft(g, drive, 1.5); g = g+np.where(drive, (s-g)*np.clip(d-1, 0, 2)/2, 0)
    if not road.any() or not walk.any(): return g, g
    d = distance_transform_edt(road)
    inner = road & (d >= 1); far, k = distance_transform_edt(~(inner if inner.any() else road), return_indices=True); street = g[tuple(k)]; dk = distance_transform_edt(~road)
    back = walk & (dk >= 2.2) & (distance_transform_edt(walk | road) >= 1); b = np.full(g.shape, np.nan)
    if back.any(): db, k = distance_transform_edt(~back, return_indices=True); b = np.where(db < 6, soft(g, walk, 1.)[tuple(k)], np.nan)
    up = np.nan_to_num(b-KERB-street); up = np.where(dk < 3, np.clip(up, -.3-.25*dk, .3+.25*dk), up); top = street+KERB+up*np.clip(dk/3, 0, 1); top = np.where(far > 9, g+.02, top)            # level across, from the kerb to the height measured behind it
    dw, k = distance_transform_edt(~walk, return_indices=True); top = np.where(dw < 5, soft(top, walk, 1.)[tuple(k)], g+KERB); slab = top-KERB
    g = np.where(~walk & (dw < 2), np.minimum(g, top+.05+np.maximum(dw-1, 0)), g)          # a bank behind the sidewalk begins at its edge
    return np.where(walk, np.minimum(g, np.where(low, slab-.07, slab+.08*np.clip(dk/1.5-1.7, 0, 1))), g), slab          # 15 cm down by the kerb (grass strips count on that), lower where cars and wheelchairs cross, nearly up to the surface at the back, so that yards meet it
def under(src):
    """Well inside a building, where nobody sees the ground."""
    f = footprints(src).geometry; return distance_transform_edt(mask(f.values, src)) > 2 if len(f) else np.zeros((SRC+1+2*PAD,)*2, bool)
def opened(L, ways):
    """Gaps in the walls for steps, paths and drives."""
    if not len(L): return L
    ways = shapely.buffer(ways, -.3); shapely.prepare(ways); n = np.ceil(L.length.to_numpy()/.2).astype(int)+1; w = np.repeat(np.arange(len(L)), n); t = (np.arange(len(w))-np.repeat(np.cumsum(n)-n, n))/np.repeat(n-1, n)
    q = shapely.get_coordinates(shapely.line_interpolate_point(L.geometry.values[w], t, normalized=True)); out = ~shapely.contains_xy(ways, *q.T); same = np.r_[False, (w[1:] == w[:-1]) & out[1:] & out[:-1]]
    a = np.flatnonzero(~same); b = np.r_[a[1:], len(w)]-1; k = out[a] & (np.hypot(*(q[b]-q[a]).T) > 1.5); M = L.iloc[w[a[k]]].reset_index(drop=True); M['geometry'] = shapely.linestrings(np.stack([q[a[k]], q[b[k]]], 1)); return M
def build(src):
    from pipeline.streets.ways import clear, of
    e0, n0 = parse(src); g0 = fixed(src)[0].astype('f8'); W = of(src); walk = W.walk; road, pave, low = mask(W.closed, src), mask(walk, src), mask(shapely.buffer(W.low, 1.6, quad_segs=2), src); drive = road | mask(shapely.geometrycollections([W.lanes, W.service, W.apron, W.drive]), src); s = gaussian_filter(g0, 2); g = g0+(s-g0)*np.clip((.16-np.abs(s-g0))/.06, 0, 1); g, slab = pavement(g, road, pave, low, drive)      # one or two laser points a metre: take their noise out, leave every step in
    # both tiles along an edge must get the same: there, only what the scan says
    a = np.arange(SRC+1+2*PAD)-PAD; e = np.clip(np.minimum(np.abs(a), np.abs(a-SRC))/7.5, 0, 1); e = np.minimum(e[:, None], e[None]); g = g0+(g-g0)*e; slab = g0-.1+(slab-g0+.1)*e
    f = find.OUT/f'{src}.parquet'
    if not f.exists() or f.stat().st_mtime < (WORK/'ways'/f'{src}.parquet').stat().st_mtime: find.main(src)
    L = opened(gpd.read_parquet(f), clear(src))
    at = lambda q, A=g: map_coordinates(A, [q[:, 1]+PAD, q[:, 0]+PAD], order=1, mode='nearest'); x = np.arange(N+1)*STEP; X, Y = np.meshgrid(x, x); Q = np.c_[X.ravel(), Y.ravel()]
    S, V = np.zeros((0, 2, 2)), np.zeros((0, 4)); H = np.maximum(at(Q), .45); T, C = np.zeros((0, 3, 3)), np.zeros((0, 2), int); mat = np.zeros(0, 'u1')
    if len(L):
        c = [shapely.get_coordinates(l)-[e0, n0] for l in L.geometry]; A, B = np.array([v[0] for v in c]), np.array([v[-1] for v in c]); S = net.noded(net.loose(net.noded(np.stack(net.meet(A, B), 1))))
        n = np.ceil(np.hypot(*(S[:, 1]-S[:, 0]).T)/3.2).astype(int); k = np.repeat(np.arange(len(S)), n); i = np.arange(len(k))-np.repeat(np.cumsum(n)-n, n); d = (S[:, 1]-S[:, 0])[k]/n[k][:, None]; S = np.stack([S[k, 0]+d*i[:, None], S[k, 0]+d*(i+1)[:, None]], 1).round(4)
        p = read(src, only=(2,)); V = net.heights(S, np.c_[p.x-e0, p.y-n0], p.z, at); d = S[:, 1]-S[:, 0]; d /= np.hypot(*d.T)[:, None]; shapely.prepare(walk)
        for i, (e, sign) in enumerate(((0, 1), (1, 1), (0, -1), (1, -1))):          # foot of a wall on a sidewalk: under the slab
            q = S[:, e]+(d*[.3, .3]*(1-2*e))+np.c_[-d[:, 1], d[:, 0]]*.3*sign; on = shapely.contains_xy(walk, q+[e0, n0]); V[on, i] = np.minimum(V[on, i], at(q[on], slab)+.07)
        V = np.maximum(V, .45); H0, below = H.copy(), g.copy()
        near = shapely.STRtree(shapely.linestrings(np.stack([A, B], 1))).nearest(shapely.points(S.mean(1))); mat = np.array([find.KINDS.index(k) for k in L.kind], 'u1')[near]
        # beside a wall the grid takes the ground of its own side
        m = np.arange(SRC+1.); MX, MY = np.meshgrid(m, m)
        for q, lo, hi in ((np.c_[MX.ravel(), MY.ravel()], .7, 1.5), (Q, 1., 1.8)):
            z, dist = net.beside(S, V, q, hi); k = np.isfinite(z); w = np.clip((hi-dist[k])/(hi-lo), 0, 1)
            if q is Q: H[k] = H[k]*(1-w)+z[k]*w
            else: i, j = q[k, 1].astype(int)+PAD, q[k, 0].astype(int)+PAD; g[i, j] = g[i, j]*(1-w)+z[k]*w
        k = shapely.contains_xy(walk, Q+[e0, n0]); H[k] = np.minimum(H[k], H0[k]); g = np.where(pave, np.minimum(g, below), g)
    H = H.reshape(N+1, N+1)
    if len(S): T, C, V = net.cells(S, V, H)
    cut = np.zeros((N, N), bool); cut[C[:, 0], C[:, 1]] = True; must = np.zeros(H.shape, bool); must[[0, -1]] = must[:, [0, -1]] = True
    for a in (0, 1):
        for b in (0, 1): must[a:N+a, b:N+b] |= cut
    k = np.round(x).astype(int)+PAD; wood = gpd.read_parquet(WORK/'vec/osm_land.parquet'); wood = wood[wood['class'].isin(['wood', 'forest', 'scrub', 'wetland'])].geometry; tol = np.full(H.shape, YARD)
    for m, t in ((distance_transform_edt(~pave) < 4, EDGE), (mask(wood[wood.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))].values, src), WILD), (drive, ROAD), (pave, HIDDEN), (mask(W.boulevard, src), EDGE/2), (under(src), .25)): tol[m[np.ix_(k, k)]] = t
    base = np.maximum(at(Q, slab), .45).reshape(H.shape)
    top = base+np.where(low[np.ix_(k, k)], -.01, .12); hid = pave[np.ix_(k, k)]
    for _ in range(4):                                             # nowhere up through the slab
        seen = surface(H, active(H, tol, must)); up = hid & (seen > top) & ~must
        if not up.any(): break
        must |= up
    out = DIR/f'{src}.npz'; DIR.mkdir(exist_ok=True); t = out.with_suffix(f'.{os.getpid()}.npz'); order = np.lexsort((C[:, 1], C[:, 0]))
    np.savez_compressed(t, metre=g.astype('f4'), nodes=H, tol=tol.astype('f4'), must=must, seen=seen, slab=base, cut=cut, tri=T[order], cell=C[order], wall=S, side=V, kind=mat, walk=np.frombuffer(shapely.to_wkb(walk), 'u1')); os.replace(t, out)
    return dict(stretches=len(S), km=round(float(np.hypot(*(S[:, 1]-S[:, 0]).T).sum()/1000), 1), cut_cells=int(cut.sum()), bad=int(np.isnan(T).any((1, 2)).sum()), moved_5cm=round(float((np.abs(g-g0)[PAD:-PAD, PAD:-PAD] > .05).mean()*100), 1))
if __name__ == '__main__': t = time.time(); print(sys.argv[1], build(sys.argv[1]), f'{time.time()-t:.0f} s')
