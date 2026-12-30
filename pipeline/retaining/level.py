"""The ground as it is drawn and stood on, for one source tile -> data/work/ground/SRC.npz, which pipeline/common/ground.py reads.
From the scan's bare ground: lumps taken off the carriageway, the sidewalk's true level (the scan already sees it 15 cm above the gutter), crisp steps at walls
(find.py), and the triangles of the near mesh. usage: python -m pipeline.retaining.level SRC      run it again when surfaces(), find.py or this changes"""
import sys, os, time, numpy as np, pandas as pd, shapely, geopandas as gpd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import binary_dilation, binary_opening, distance_transform_edt, find_objects, gaussian_filter, label, map_coordinates, maximum_filter, median_filter, minimum_filter
from scipy.spatial import cKDTree
from pipeline.water.ponds import ponds
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.beneath import overhead
from pipeline.common.cuts import places
from pipeline.common.ground import DIR, PAD, STEP, N, fixed
from pipeline.common.scan import read
from pipeline.common.footprints import footprints
from pipeline.retaining import find, net, under
from pipeline.retaining.mesh import active, surface, triangles, turned
KERB = .15                              # sidewalk above the road
YARD, EDGE, ROAD, HIDDEN, WILD = .08, .06, .04, .3, .2     # how far the near mesh may be from the ground: anywhere, within 4 m of a sidewalk, on a carriageway, under a sidewalk slab, in a wood
def mask(geom, src):
    """True at the 1 m nodes inside, with the margin; row 0 = south."""
    e0, n0 = parse(src); n = SRC+1+2*PAD; g = [x for x in shapely.get_parts(geom) if x.geom_type == 'Polygon' and not x.is_empty]
    return np.flipud(rasterize(g, (n, n), transform=from_origin(e0-PAD-.5, n0+SRC+PAD+.5, 1, 1), dtype='uint8')).astype(bool) if g else np.zeros((n, n), bool)
NOISE = .035
def calm(g):
    """One or two laser points a metre: averages neighbours that lie on the same slope to within the laser's noise, so every step stays a step."""
    sy, sx = np.gradient(gaussian_filter(g, 2.5)); a, w = np.zeros_like(g), np.zeros_like(g)
    for i in range(-2, 3):
        for j in range(-2, 3): d = np.roll(g, (-i, -j), (0, 1))-g-i*sy-j*sx; k = np.exp(-(i*i+j*j)/4.5-d*d/(2*NOISE*NOISE)); a += k*d; w += k
    return g+a/w
def soft(g, m, s):
    """Smoothed within a mask only."""
    w = gaussian_filter(m.astype('f4'), s); return gaussian_filter(np.where(m, g, 0).astype('f4'), s)/np.maximum(w, 1e-4)
def filled(g, road):
    """A construction pit that bites into a street: small parts of the carriageway over 1.5 m below the rest go to the level of the rest."""
    gy, gx = np.gradient(g); flat = road & (np.hypot(gx, gy) < .35); part, n = label(flat); size = np.bincount(part.ravel()); size[0] = 0; big = size[part] > 2500
    if not big.any(): return g
    far, k = distance_transform_edt(~big, return_indices=True); off = road & ~big & (far < 25) & (g < g[tuple(k)]-1.5)
    if not off.any(): return g
    off = binary_dilation(off, iterations=2) & road; near = distance_transform_edt(~(road & ~off), return_distances=False, return_indices=True); h = np.where(off, g[tuple(near)], g); return np.where(off, soft(h, road, 2.5), g)
def even(g, road, leave):
    """Carriageways even from kerb to kerb: a plane through the middle of the road within some 5 m of each spot, and nothing strays from it by more than 10 cm, 4 cm more for each metre from the middle. On a wooded hillside the
    scan has few points on the ground, and the edge of the road ran up the bank. Not where two roadways lie side by side at different heights (no plane fits them), nor where `leave` is set."""
    core = road & ~leave & (distance_transform_edt(road) >= 2.5)
    if not core.any(): return g
    y, x = np.indices(g.shape, dtype='f8'); count = core.astype('f8'); lay = lambda a: gaussian_filter(a*count, 3., truncate=3.)
    for n in range(4):          # points off the plane count for less the next time: a bank inside a road that is drawn too wide
        w = lay(np.ones_like(x)); on = road & ~leave & (w > .02); w = np.maximum(w, 1e-9); mean = lambda a: lay(a)/w; mx, my, mz = mean(x), mean(y), mean(g); cov = lambda a, b, ma, mb: mean(a*b)-ma*mb
        xx, yy, xy, xz, yz = cov(x, x, mx, mx)+.3, cov(y, y, my, my)+.3, cov(x, y, mx, my), cov(x, g, mx, mz), cov(y, g, my, mz); det = xx*yy-xy*xy; a, b = (xz*yy-yz*xy)/det, (yz*xx-xz*xy)/det; plane = mz+a*(x-mx)+b*(y-my)
        rough = np.sqrt(np.maximum(cov(g, g, mz, mz)-a*xz-b*yz, 0)); count = core/(1+((g-plane)/.2)**2)**2
    room = .1+.04*np.minimum(distance_transform_edt(~core), 4); return np.where(on & (rough < .3) & (np.abs(g-plane) < np.where(core, 3, 6)), np.clip(g, plane-room, plane+room), g)
def shoulder(g, road, walk, leave, L, src, under):
    """Within 3.5 m of a street, on bare ground or behind a narrow sidewalk, the land is no more than some 35 cm above or below the street's edge; the bank begins behind that. The near mesh has a point every 2.5 m: one that
    lies up the bank would take the edge of the road along. Not across a wall, not into the water, and neither under a deck nor on a path (`under`) far below or above it: the street is a bridge's approach there, with a wall at its side, and what lies behind such a strip keeps its height too."""
    if not (road & ~leave).any(): return g
    e0, n0 = parse(src); d, k = distance_transform_edt(~(road & ~leave), return_indices=True); deep, m = distance_transform_edt(~(road & ~leave & (distance_transform_edt(road) >= 2)), return_indices=True)
    on = ~road & ~walk & ~leave & (d < 7) & (deep < d+2.5) & (g > .8); i, j = np.nonzero(on)
    if len(L) and len(i):
        q = shapely.linestrings(np.stack([np.c_[j, i], np.c_[k[1][i, j], k[0][i, j]]], 1)+[e0-PAD, n0-PAD]); w = np.unique(shapely.STRtree(q).query(L.geometry.values, predicate='intersects')[1]); on[i[w], j[w]] = False
    edge = g[tuple(m)]; far = on & (np.abs(g-edge) > 1.5); own = far & under; on &= ~(far & (distance_transform_edt(~own) < 7)) if own.any() else True; room = .12+.07*np.minimum(d, 3.5)+1.*np.clip(d-3.5, 0, None); return np.where(on, np.clip(g, edge-room, edge+room), g)
def ground(g, road, walk, low, drive, L, dug, src, under):
    """pavement(), with the paving level out to the walls behind it (find.py's rims): what the scan saw at their foot inside the drawn sidewalk is not the sidewalk."""
    R = L[L.edge & (L.rim | (L.height > 2))]; paved = walk | road
    if len(R):
        e0, n0 = parse(src); p, h, m = [], [], []
        for l, t in zip(R.geometry, R.top): c = shapely.get_coordinates(l); s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; u = np.arange(0, s[-1]+.5, .5).clip(0, s[-1]); p.append(np.c_[np.interp(u, s, c[:, 0]), np.interp(u, s, c[:, 1])]-[e0-PAD, n0-PAD]); h.append(np.interp(u, s, t)); v = c[-1]-c[0]; m.append(np.tile([-v[1], v[0]]/np.hypot(*v), (len(u), 1)))          # to the high side
        p, h, m = (np.concatenate(v) for v in (p, h, m)); i, j = np.nonzero(paved); d, k = cKDTree(p).query(np.c_[j, i], distance_upper_bound=4.); q = np.isfinite(d); q[q] = ((np.c_[j, i][q]-p[k[q]])*m[k[q]]).sum(1) > 0; i, j, t = i[q], j[q], h[k[q]]; q = g[i, j] < t-.2; g = g.copy(); g[i[q], j[q]] = t[q]
    return pavement(g, road, walk, low, drive, mask(shapely.union_all(shapely.buffer(L.geometry[L.edge & ~L.rim].values, 1.3)), src), dug, mask(shapely.union_all(shapely.buffer(L.geometry[L.edge & (L.height > 2)].values, 8)), src) | under, under)
def pavement(g, road, walk, low, drive, dock, dug, cliff, under):
    """-> ground with an even carriageway and room for the sidewalk slab, and the level the slab is lifted from (its surface less KERB). dock: where a wall stands on the edge of the road; the sidewalk behind it keeps its own height. cliff: near a high one or under a deck; an even sidewalk at its foot is no part of the street above (a ledge in a building pit is). under: by a deck, where the carriageway is drawn on past the abutment and over the street below: its edge stays one."""
    if not drive.any(): return g, g
    g = filled(g, road & ~dug); d = distance_transform_edt(drive); still = under & (maximum_filter(g, 5)-minimum_filter(g, 5) > 2); med = median_filter(g, 5); g = np.where((d >= 2) & ~still & (np.abs(g-med) > .06), med, g); s = soft(g, drive, .8); g = g+np.where(drive & ~still, (s-g)*np.clip(d-1, 0, 2)/2, 0)
    if not road.any() or not walk.any(): return g, g
    d = distance_transform_edt(road)
    inner = road & (d >= 1); far, k = distance_transform_edt(~(inner if inner.any() else road), return_indices=True); street = g[tuple(k)]; dk = distance_transform_edt(~road); foot = walk & cliff & (g < street-2); foot = binary_opening(foot, iterations=1); foot_, n = label(foot); foot &= np.array([False]+[len(v := g[b][foot_[b] == i+1]) >= 30 and np.ptp(np.percentile(v, (10, 80))) < .8 for i, b in enumerate(find_objects(foot_))])[foot_]; walk_ = walk & ~foot
    back = walk_ & (dk >= 1.6) & (distance_transform_edt(walk_ | road) >= 1); b = np.full(g.shape, np.nan)
    if back.any(): db, k = distance_transform_edt(~back, return_indices=True); b = np.where(db < 6, soft(g, walk_, .8)[tuple(k)], np.nan)
    up = np.nan_to_num(b-KERB-street); strip = distance_transform_edt(~walk)[tuple(distance_transform_edt(~road, return_distances=False, return_indices=True))]; least = -.08-.06*dk-.25*np.clip(strip-1, 0, None); up = np.maximum(np.minimum(up, .12+.12*dk+1.*np.clip(dk-2.5, 0, None)), least); top = street+KERB+up*np.clip(dk/1.6, 0, 1); top = np.where(far > 9, g+.02, top); own = walk & (dock & road)[tuple(distance_transform_edt(~road, return_distances=False, return_indices=True))] & np.isfinite(b); top = np.where(own, b, top)            # level across, from the kerb to the height measured behind it
    top = soft(top, walk_, .6) if not foot.any() else np.where(foot, soft(g, foot, .8), soft(top, walk_, .6)); dw, k = distance_transform_edt(~walk, return_indices=True); top = np.where(dw < 5, top[tuple(k)], g+KERB); slab = top-KERB
    g = np.where(~walk & (dw < 2), np.minimum(g, top+.05+np.maximum(dw-1, 0)), g)          # a bank behind the sidewalk begins at its edge
    return np.where(walk, np.clip(g, slab-.25, np.where(low, slab-.07, slab+.08*np.clip(dk/1.5-1.7, 0, 1))), g), slab          # 15 cm down by the kerb (grass strips count on that), lower where cars and wheelchairs cross, nearly up to the surface at the back, so that yards meet it
def false(L, g, paved, leave, src):
    """Walls on the edge of a street whose top would stand over .8 m above the street itself: a bank inside the drawn sidewalk, read as the paving's own height. High ones are real (terraces, viaducts)."""
    e0, n0 = parse(src); bad = np.zeros(len(L), bool); at = lambda A, q: map_coordinates(A.astype('f8'), [q[:, 1]-n0+PAD, q[:, 0]-e0+PAD], order=1, mode='nearest')
    for i in np.flatnonzero(L.edge.to_numpy(bool) & (L.height.to_numpy(float) < 5)):
        l = L.geometry.iloc[i]; c = shapely.get_coordinates(l); d = c[-1]-c[0]; m = shapely.get_coordinates(shapely.line_interpolate_point(l, [.2, .5, .8], normalized=True)); q = np.concatenate([m+np.array([-d[1], d[0]])/np.hypot(*d)*k for k in (1., 2., 3.)]); on = at(paved, q) > .5
        bad[i] = on.sum() >= 3 and not (at(leave, q) > 0).any() and np.median(L.top.iloc[i])-np.median(at(g, q)[on]) > .8
    return bad
def indoors(src):
    """Well inside a building, where nobody sees the ground."""
    f = footprints(src).geometry; return distance_transform_edt(mask(f.values, src)) > 2 if len(f) else np.zeros((SRC+1+2*PAD,)*2, bool)
def opened(L, ways):
    """Gaps in the walls for steps, paths and drives."""
    if not len(L): return L
    ways = shapely.buffer(ways, -.3); shapely.prepare(ways); n = np.ceil(L.length.to_numpy()/.2).astype(int)+1; w = np.repeat(np.arange(len(L)), n); t = (np.arange(len(w))-np.repeat(np.cumsum(n)-n, n))/np.repeat(n-1, n)
    q = shapely.get_coordinates(shapely.line_interpolate_point(L.geometry.values[w], t, normalized=True)); out = ~shapely.contains_xy(ways, *q.T); same = np.r_[False, (w[1:] == w[:-1]) & out[1:] & out[:-1]]
    a = np.flatnonzero(~same); b = np.r_[a[1:], len(w)]-1; last = np.cumsum(n); whole = (a == last[w[a]]-n[w[a]]) & (b == last[w[a]]-1); k = out[a] & (whole | (np.hypot(*(q[b]-q[a]).T) > 1.5)); M = L.iloc[w[a[k]]].reset_index(drop=True); M['geometry'] = shapely.linestrings(np.stack([q[a[k]], q[b[k]]], 1)); return M
def measured(L, S, abut, e0, n0):
    """What find.py measured on both sides of each stretch: (n, left and right, both ends); NaN for the abutments of an opening, and for walls that stand
    where they were found: there the points right beside them say it better."""
    told = np.full((len(S), 2, 2), np.nan)
    if not len(L) or not L.edge.any(): return told
    mid = shapely.points(S.mean(1)); G = shapely.transform(L.geometry.values, lambda c: c-[e0, n0]); i, w = shapely.STRtree(G).query_nearest(mid, max_distance=1.5, all_matches=False); k = L.edge.to_numpy()[w]; i, w = i[k], w[k]
    if len(abut): far = shapely.distance(mid[i], shapely.union_all(shapely.linestrings(abut))) > .3; i, w = i[far], w[far]
    for a, b in zip(i, w):
        c = shapely.get_coordinates(G[b]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; t = shapely.line_locate_point(G[b], shapely.points(S[a])); same = (S[a, 1]-S[a, 0])@(c[-1]-c[0]) > 0; told[a, int(same)] = np.interp(t, d, L.bottom.iloc[b]); told[a, int(not same)] = np.interp(t, d, L.top.iloc[b])          # the low side is on its right
    return told
def build(src):
    from pipeline.streets.ways import clear, of
    if not (WORK/'ways'/f'{src}_levels.parquet').exists(): raise SystemExit(f'{src}: no way heights; run python -m pipeline.streets.level {src} first')          # shoreworks would quietly put the seawall elsewhere
    e0, n0 = parse(src); g0, over = fixed(src); g0, below, abut, lid = under.dig(src, g0.astype('f8')); dug = mask(shapely.transform(below.buffer(6), lambda c: c+[e0, n0]), src); over = over | lid; W = of(src); walk = W.walk; road, pave, low = mask(W.closed, src), mask(walk, src), mask(shapely.buffer(W.low, 1.6, quad_segs=2), src); drive = road | mask(shapely.geometrycollections([W.lanes, W.service, W.apron, W.drive]), src); f = find.OUT/f'{src}.parquet'
    if not f.exists() or f.stat().st_mtime < max((WORK/'ways'/f'{src}.parquet').stat().st_mtime, os.path.getmtime(find.__file__)): find.main(src)
    L = gpd.read_parquet(f)
    if P := places(src, PAD):          # drawn by hand, with walls of its own; a sidewalk that is drawn on past such a wall ends at it
        here = shapely.union_all([a for a, *_ in P]); d, k = distance_transform_edt(~mask(here, src), return_indices=True); on = ~((d > 0) & (d < 8) & (g0 > g0[tuple(k)]+1.5)); road, pave, drive = road & on, pave & on, drive & on; L = L[~shapely.contains(here.buffer(1.5), L.geometry.interpolate(.5, normalized=True).values)].reset_index(drop=True)
    if lake := [p for p, _, pool in ponds(src) if not pool and p.area > 20000]: L = L[~L.intersects(shapely.union_all(lake).buffer(2))].reset_index(drop=True)          # stumps and driftwood on the bed of a drawn-down reservoir
    rail = gpd.read_parquet(WORK/'vec/osm_rail.parquet', bbox=(e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD)); rail = rail[~rail.is_tunnel.astype(str).eq('True') & ~rail.is_bridge.astype(str).eq('True')]; leave = dug | over | mask(rail.buffer(4).values, src)          # a level crossing keeps the height of the tracks
    street = even(calm(g0), road, leave); L = L[~false(L, street, road | pave, leave, src)].reset_index(drop=True); under_ = binary_dilation(overhead(src)[0], iterations=2); g, slab = ground(street, road, pave, low, drive, L, dug, src, under_)
    g = shoulder(even(g, road, leave), road, pave, leave, L, src, under_ | binary_dilation(mask(shapely.geometrycollections([W.path, W.bike, W.side, W.track]), src), iterations=2))
    if P: g, slab = np.where(on, g, g0), np.where(on, slab, slab[tuple(k)])
    # both tiles along an edge must get the same: there, only what the scan says
    a = np.arange(SRC+1+2*PAD)-PAD; e = np.clip(np.minimum(np.abs(a), np.abs(a-SRC))/7.5, 0, 1); e = np.minimum(e[:, None], e[None]); g = g0+(g-g0)*e; slab = g0-.1+(slab-g0+.1)*e
    # a high edge of a street stays closed though a sidewalk is drawn at its foot; only what crosses it opens it
    pit = shapely.transform(below, lambda c: c+[e0, n0]); tall = (L.edge & (L.height > 2)).to_numpy(); cross = shapely.union_all([W.lanes, W.service, W.apron, W.path, W.bike, W.gravel, W.board, W.trail, W.track, *[l.buffer(w) for l, w in W.steps], pit])
    whole = L; L = pd.concat([opened(L[~tall].reset_index(drop=True), shapely.union(clear(src), pit)), opened(L[tall].reset_index(drop=True), cross)], ignore_index=True); abut = np.array([w for w in abut if (w > 2.5).all() and (w < SRC-2.5).all()]).reshape(-1, 2, 2)
    at = lambda q, A=g: map_coordinates(A, [q[:, 1]+PAD, q[:, 0]+PAD], order=1, mode='nearest'); x = np.arange(N+1)*STEP; X, Y = np.meshgrid(x, x); Q = np.c_[X.ravel(), Y.ravel()]
    S, V = np.zeros((0, 2, 2)), np.zeros((0, 4)); H = np.maximum(at(Q), .45); T, C = np.zeros((0, 3, 3)), np.zeros((0, 2), int); mat = np.zeros(0, 'u1')
    if len(L)+len(abut):
        c = [shapely.get_coordinates(l)-[e0, n0] for l in L.geometry]; A, B = np.array([v[0] for v in c]+[*abut[:, 0]]), np.array([v[-1] for v in c]+[*abut[:, 1]]); M = np.stack(net.meet(A, B), 1); M[len(L):] = abut; S = net.noded(net.loose(net.noded(M)))
        n = np.ceil(np.hypot(*(S[:, 1]-S[:, 0]).T)/3.2).astype(int); k = np.repeat(np.arange(len(S)), n); i = np.arange(len(k))-np.repeat(np.cumsum(n)-n, n); d = (S[:, 1]-S[:, 0])[k]/n[k][:, None]; S = np.stack([S[k, 0]+d*i[:, None], S[k, 0]+d*(i+1)[:, None]], 1).round(4)
        p = read(src, only=(2,)); P = np.c_[p.x-e0, p.y-n0]; k = np.ones(len(P), bool)
        if not below.is_empty: solid = below.buffer(.4); shapely.prepare(solid); k = ~shapely.contains_xy(solid, *P.T)          # the scan's points there lie on the deck
        V = net.heights(S, P[k], p.z[k], at, measured(whole, S, abut, e0, n0)); d = S[:, 1]-S[:, 0]; d /= np.hypot(*d.T)[:, None]; shapely.prepare(walk)
        for i, (e, sign) in enumerate(((0, 1), (1, 1), (0, -1), (1, -1))):          # foot of a wall on a sidewalk: under the slab
            q = S[:, e]+(d*[.3, .3]*(1-2*e))+np.c_[-d[:, 1], d[:, 0]]*.3*sign; on = shapely.contains_xy(walk, q+[e0, n0]); foot = at(q[on], slab)+.07; V[on, i] = np.where(V[on, i] < foot+1.5, np.minimum(V[on, i], foot), V[on, i])          # a sidewalk far below is not the one up here
        V = np.maximum(V, .45); H0, before = H.copy(), g.copy()
        near = shapely.STRtree(shapely.linestrings(np.stack([A, B], 1))).nearest(shapely.points(S.mean(1))); mat = np.array([find.KINDS.index(k) for k in L.kind]+[0]*len(abut), 'u1')[near]
        # beside a wall the grid takes the ground of its own side
        m = np.arange(SRC+1.); MX, MY = np.meshgrid(m, m)
        for q, lo, hi in ((np.c_[MX.ravel(), MY.ravel()], .7, 1.5), (Q, 1., 1.8)):
            z, dist = net.beside(S, V, q, hi); k = np.isfinite(z); w = np.clip((hi-dist[k])/(hi-lo), 0, 1)
            if q is Q: H[k] = H[k]*(1-w)+z[k]*w
            else: i, j = q[k, 1].astype(int)+PAD, q[k, 0].astype(int)+PAD; g[i, j] = g[i, j]*(1-w)+z[k]*w
        k = shapely.contains_xy(walk, Q+[e0, n0]); H[k] = np.where(H[k] < H0[k]+1.5, np.minimum(H[k], H0[k]), H[k]); g = np.where(pave & (g < before+1.5), np.minimum(g, before), g)
    H = H.reshape(N+1, N+1)
    if len(S): T, C, V = net.cells(S, V, H)
    cut = np.zeros((N, N), bool); cut[C[:, 0], C[:, 1]] = True; must = np.zeros(H.shape, bool); must[[0, -1]] = must[:, [0, -1]] = True
    for a in (0, 1):
        for b in (0, 1): must[a:N+a, b:N+b] |= cut
    k = np.round(x).astype(int)+PAD; wood = gpd.read_parquet(WORK/'vec/osm_land.parquet'); wood = wood[wood['class'].isin(['wood', 'forest', 'scrub', 'wetland'])].geometry; tol = np.full(H.shape, YARD)
    for m, t in ((distance_transform_edt(~pave) < 4, EDGE), (mask(wood[wood.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))].values, src), WILD), (drive, ROAD), (pave, HIDDEN), (mask(W.boulevard, src), EDGE/2), (indoors(src), .25)): tol[m[np.ix_(k, k)]] = t
    base = np.maximum(at(Q, slab), .45).reshape(H.shape)
    top = base+np.where(low[np.ix_(k, k)], -.01, .12); hid = pave[np.ix_(k, k)]
    for _ in range(4):                                             # nowhere up through the slab
        seen = surface(H, active(H, tol, must)); up = hid & (seen > top) & ~must
        if not up.any(): break
        must |= up
    act = active(H, tol, must); seen = surface(H, act); turn = turned(H, triangles(act)[1]) & ~cut
    out = DIR/f'{src}.npz'; DIR.mkdir(exist_ok=True); t = out.with_suffix(f'.{os.getpid()}.npz'); order = np.lexsort((C[:, 1], C[:, 0]))
    np.savez_compressed(t, metre=g.astype('f4'), nodes=H, tol=tol.astype('f4'), must=must, seen=seen, turn=turn, slab=base, over=over, cut=cut, tri=T[order], cell=C[order], wall=S, side=V, kind=mat, walk=np.frombuffer(shapely.to_wkb(walk), 'u1')); os.replace(t, out)
    return dict(stretches=len(S), km=round(float(np.hypot(*(S[:, 1]-S[:, 0]).T).sum()/1000), 1), cut_cells=int(cut.sum()), bad=int(np.isnan(T).any((1, 2)).sum()), moved_5cm=round(float((np.abs(g-g0)[PAD:-PAD, PAD:-PAD] > .05).mean()*100), 1))
if __name__ == '__main__': t = time.time(); print(sys.argv[1], build(sys.argv[1]), f'{time.time()-t:.0f} s')
