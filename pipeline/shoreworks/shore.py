"""What stands at the water's edge, as 2D shapes in source-tile metres (x east, y north of the SW corner):
fixed decks on piles, floating docks, seawall lines. Used by terrain/pack.py (to take decks out of the land) and shoreworks/pack.py."""
import re, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.measure import find_contours
from rasterio.features import shapes, rasterize
from rasterio.transform import Affine
from shapely.affinity import translate
from shapely.ops import nearest_points
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import ROOT, RAW, WORK, SRC, parse
from pipeline.water.mask import masks
# buildings on piles whose walkways the scan calls ground
PILED = ['Vancouver Convention Centre West']
NODES = Affine(1, 0, -.5, 0, 1, -.5)        # raster cell [i, j] is the node at (j, i) metres

def raster(geoms, grow=0.):
    g = [x.buffer(grow) if grow else x for x in geoms]; g = [x for x in g if not x.is_empty]
    return rasterize(g, (SRC+1, SRC+1), transform=NODES).astype(bool) if g else np.zeros((SRC+1, SRC+1), bool)
def parts(g): return [p for p in shapely.get_parts(g) if p.geom_type == 'Polygon' and not p.is_empty]
def trace(m): return [shapely.geometry.shape(g) for g, v in shapes(m.astype('uint8'), m, transform=NODES) if v]
def vec(name, src):
    e0, n0 = parse(src); g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))].copy()
    g.geometry = [translate(x, -e0, -n0) for x in shapely.make_valid(g.geometry.values)]; return g

@lru_cache
def sea(src):
    w = vec('osm_water', src); return shapely.union_all(w.geometry[w['class'].isin(['ocean', 'bay', 'strait']) & w.geom_type.str.contains('Polygon')].values)

def wet(water, src):
    """`water` plus what lies under decks, and the slivers of 'land' the scan leaves along a deck's edge (they stood up as fins)."""
    D = [p for p, _ in decks(src)]; w = water | raster(D); y, x = np.ogrid[-3:4, -3:4]
    thin = ~w & ~nd.binary_opening(np.pad(~w, 4, 'edge'), x*x+y*y <= 9)[4:-4, 4:-4]
    return w | thin & raster(D, 3)

@lru_cache
def walk(src):
    """The made paths along the water (streets/level.py knows which): -> their outline, the cells on them, and points on them with the height of the paving."""
    from pipeline.streets.ways import U, area, of
    f = WORK/'ways'/f'{src}_levels.parquet'; e0, n0 = parse(src)
    if not f.exists(): return shapely.Polygon(), raster([]), np.zeros((0, 3))
    l = gpd.read_parquet(f); l = l[l.kind.eq('seawall')]; W = of(src)
    if not len(l): return shapely.Polygon(), raster([]), np.zeros((0, 3))
    g = area(U([W.path, W.bike, W.gravel, W.plaza, W.side]).intersection(U(shapely.buffer(shapely.force_2d(l.geometry.values), l.half.to_numpy()+2.5)))); g = translate(g, -e0, -n0); return g, raster([g]), shapely.get_coordinates(shapely.segmentize(l.geometry.values, 1.), include_z=True)-[e0, n0, 0]

@lru_cache
def mounds(src, wide=16):
    """Jetties and breakwaters: heaps of rock, narrow land with water on both sides or what the map calls so, and nothing built on it. No seawall stands there."""
    from pipeline.streets.ways import U, area, of
    land = ~openwater(src); far = nd.distance_transform_edt; core = far(land) > wide/2 if not land.all() else land; thin = land & (far(~core) > wide/2+.5 if core.any() else True)
    i = vec('osm_infrastructure', src); thin |= land & raster(i.geometry[i['class'].isin(['breakwater', 'groyne']) & i.geom_type.str.contains('Polygon')])
    if not thin.any(): return thin
    e0, n0 = parse(src); W = of(src); made = translate(area(U([W.closed, W.side, W.path, W.bike, W.plaza])), -e0, -n0)
    thin &= ~raster([made, *vec('osm_buildings', src).geometry, *i.geometry[i['class'].isin(['pier', 'quay', 'bridge'])], *[p for p, _ in decks(src)]], 5)
    L, n = nd.label(thin); return (np.bincount(L.ravel(), minlength=n+1) > 120)[L] & thin          # not the corners of a quay
@lru_cache
def terrace(src):
    """-> (outline, height) of the Convention Centre West's water terrace, read from the landmark's own code (it is a deck too), what walk() gives, and mounds()."""
    s = (ROOT/'landmarks/convention-centre-west/build.py').read_text(); e0, n0 = parse(src)
    pix = re.findall(r'\((\d+), (\d+)\)', s.split('terrace = shapely.Polygon(')[1].split('\n')[0])
    return shapely.Polygon([(491429.07+int(X)/4-e0, 5459707.55-int(Y)/4-n0) for X, Y in pix]), float(re.search(r'TERRACE, ?BASE|BACK, BASE, TERRACE = [\d.]+, [\d.]+, ([\d.]+)', s).group(1)), *walk(src), mounds(src)

@lru_cache
def openwater(src):
    """Mask water that the map also calls sea (the mask alone counts some buildings' footprints), plus what lies under decks."""
    return wet(masks(src)[0] & raster([sea(src)], 8), src)

@lru_cache
def scan(src):
    e0, n0 = parse(src); f = scan_read(src); f.x -= e0; f.y -= n0
    return f.x, f.y, f.z, f.classification

@lru_cache
def decks(src):
    """-> [(polygon, height or None where the deck slopes with the ground)]"""
    box = shapely.box(0, 0, SRC, SRC); water = masks(src)[0]; inf = vec('osm_infrastructure', src); piers = inf.geometry[(inf['class'] == 'pier') & inf.geom_type.str.contains('Polygon')]; out = []
    if len(piers):
        e0, n0 = parse(src); f = scan_read(src, only=(2,)); x, y, gz = f.x-e0, f.y-n0, f.z; del f
        def on(g): a, b, c, d = g.bounds; k = np.flatnonzero((x >= a) & (x <= c) & (y >= b) & (y <= d)); shapely.prepare(g); return k[shapely.intersects_xy(g, x[k], y[k])]          # no tree of all points: it took half a gigabyte
    for g in piers:
        g = g.intersection(box)
        if g.is_empty or len(on(g)) < .3*g.area: continue   # no ground on it: it floats
        if g.area > 5000: g = g.intersection(sea(src))                                     # the mapped pier runs on into the street
        for p in parts(g):
            if p.area < 50: continue
            i = on(p.difference(p.buffer(-6))); out.append((p.simplify(.4), float(np.median(gz[i]))))
    b = vec('osm_buildings', src); b = b[b['name'].isin(PILED)]
    if len(b):
        r = 14; yy, xx = np.ogrid[-r:r+1, -r:r+1]; land = ~water
        thin = land & ~nd.binary_opening(np.pad(land, r+1, 'edge'), xx*xx+yy*yy <= r*r)[r+1:-r-1, r+1:-r-1] & raster(b.geometry, 25)
        for p in trace(thin):
            if p.area > 400: out.append((p.simplify(2.5), None))
    return out

def widths(line, px, py, pz, tree):
    """Look across the line every 2 m for the run of dock-height returns: -> widths, offsets, heights."""
    W, O, Z = [], [], []
    for s in np.arange(1, line.length-.5, 2.):
        a, b = np.array(line.interpolate(s-.5).coords[0]), np.array(line.interpolate(s+.5).coords[0]); t = (b-a)/(np.linalg.norm(b-a) or 1); n = np.array([-t[1], t[0]]); m = (a+b)/2
        i = tree.query(shapely.box(*(m-5), *(m+5))); d = np.c_[px[i], py[i]]-m; k = (np.abs(d@t) < 1) & (np.abs(d@n) < 4)
        if k.sum() < 4: continue
        off = d[k]@n; occ = np.histogram(off, 16, (-4, 4))[0] > 0; near = np.flatnonzero(occ[5:11])+5
        if not len(near): continue
        lo = hi = near[np.argmin(np.abs(near-7.5))]
        while lo > 0 and occ[lo-1]: lo -= 1
        while hi < 15 and occ[hi+1]: hi += 1
        W.append((hi-lo+1)*.5); O.append((hi+lo+1)*.25-4); Z.append(np.median(pz[i][k]))
    return W, O, Z

@lru_cache
def floats(src):
    """-> [(polygon, deck height)], stats"""
    box = shapely.box(0, 0, SRC, SRC); water, _, _, level = masks(src); N = SRC+1; inf = vec('osm_infrastructure', src); pier = inf[inf['class'] == 'pier']
    if not water.any() and not len(pier): return [], dict(lines_seen_m=0, median_width=None, median_offset=None, patches_added=0, patch_m2=0)          # the scan of a tile in the hills is long
    x, y, z, c = scan(src)
    low = (c == 0) & (z > level+.23) & (z < 1.4); px, py, pz = x[low], y[low], z[low]; tree = shapely.STRtree(shapely.points(px, py))
    fixed = shapely.union_all([p for p, _ in decks(src)])
    got, offs, ws, seen = [], [], [], 0
    for g in pier.geometry:
        g = g.intersection(box).difference(fixed.buffer(1))
        if g.is_empty: continue
        if 'Polygon' in g.geom_type:
            i = tree.query(g, predicate='intersects')
            if len(i) > .3*g.area: got += [(p.simplify(.5), float(np.median(pz[i]))) for p in parts(g)]     # enough returns: it is really there
            continue
        for line in [p for p in shapely.get_parts(g) if p.geom_type == 'LineString' and p.length > 1]:
            s = np.arange(0, line.length, 1.); q = shapely.get_coordinates(shapely.line_interpolate_point(line, s)).round().astype(int).clip(0, SRC)
            if (~water[q[:, 1], q[:, 0]]).mean() > .7: continue                    # a path on the shore, not a float
            W, O, Z = widths(line, px, py, pz, tree); ok = len(W) >= max(2, line.length/8)
            w = float(np.clip(np.median(W), 1.5, 4)) if ok else 2.5; h = float(np.clip(np.median(Z), .55, 1.2)) if ok else .66
            if ok: offs += O; ws.append(w); seen += line.length
            got.append((line.buffer(w/2, cap_style='square', join_style='mitre'), h))
    mapped = shapely.union_all([p for p, _ in got])
    # flat dock-height patches the map lacks: solid returns, no water returns among them
    def grid(m): a = np.zeros((N, N), bool); a[y[m].round().astype(int).clip(0, SRC), x[m].round().astype(int).clip(0, SRC)] = True; return a
    solid = nd.uniform_filter((grid(low) & ~grid(c == 9)).astype('f4'), 3) > .6
    solid &= water & (nd.distance_transform_edt(water) > 2) & ~raster([mapped], 4) & ~raster([fixed], 4)
    solid &= nd.uniform_filter(grid((c == 2) & (np.abs(z-level) < .5)).astype('f4'), 17) < .2          # open sea whose waves the scan took for ground, not a float
    added = [(a, .66) for p in trace(solid) if p.area >= 60 for a in parts(shapely.make_valid(p.buffer(.2, join_style="mitre").simplify(1.3)))]
    got += added
    U = shapely.union_all([p for p, _ in got]).simplify(.3); tz = shapely.STRtree([p for p, _ in got]); H = np.array([h for _, h in got])
    out = [(p, float(np.median(H[tz.query(p, predicate='intersects')]))) for p in parts(U) if p.area > 8]
    stats = dict(lines_seen_m=round(seen), median_width=round(float(np.median(ws)), 2) if ws else None, median_offset=round(float(np.median(np.abs(offs))), 2) if offs else None, patches_added=len(added), patch_m2=round(sum(p.area for p, _ in added)))
    return out, stats

def gantries(src):
    """Steel arches with lane signals over a two-way trunk road (the Stanley Park Causeway), as the scan shows them: a thin line of returns right across the road, 5-8 m up, with clear air
    before and behind it. -> [(point, unit vector across, height of the beam above sea, half the span)]"""
    from pipeline.common.ground import bare
    e0, n0 = parse(src); r = vec('osm_roads', src); no = lambda c: ~r[c].astype(str).eq('True'); r = r[r['class'].eq('trunk') & r.oneway.astype(str).isin(['0', '0.0']) & no('is_bridge') & no('is_tunnel') & no('is_link')]; out = []
    if not len(r): return out
    x, y, z, c = scan(src); H = bare(src); box = shapely.box(0, 0, SRC, SRC); merged = shapely.line_merge(shapely.union_all(r.geometry.values)); lines = shapely.get_parts(shapely.intersection(shapely.get_parts(merged), box))
    for l in lines:
        if l.geom_type != 'LineString' or l.length < 40: continue
        b = l.buffer(7, cap_style='flat'); shapely.prepare(b); w, s, e, n = b.bounds; m = (x > w) & (x < e) & (y > s) & (y < n); m[m] = shapely.contains_xy(b, x[m], y[m]); h = z[m]-H(x[m]+e0, y[m]+n0); q = (h > 4.8) & (h < 8); X, Y, h = x[m][q], y[m][q], h[q]
        if not len(X): continue
        p = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(l, np.clip(d, 0, l.length))); d = shapely.line_locate_point(l, shapely.points(X, Y)); t = p(d+2)-p(d-2); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; o = p(d); u = (Y-o[:, 1])*t[:, 0]-(X-o[:, 0])*t[:, 1]
        k = int(l.length)+1; wide = (np.histogram2d(d, u, (np.arange(k+1), np.arange(-5, 5.1)))[0] > 0).sum(1)
        for i in range(6, k-6):
            if wide[i] >= 6 and wide[i] == wide[i-1:i+2].max() and max(wide[i-6:i-2].max(), wide[i+3:i+7].max()) <= 1:
                a = np.abs(d-i-.5) < 1.6; c0 = p(np.array([i+.5]))[0]; v = p(np.array([i+2.5]))[0]-p(np.array([i-1.5]))[0]; v /= np.hypot(*v); high = np.median(h[a]); a &= np.abs(h-high) < 1.2
                if all(np.hypot(*(c0-g[0])) > 12 for g in out): out.append((c0, np.array([-v[1], v[0]]), float(high+H(*(c0+[e0, n0])[:, None])[0]), float(np.clip(np.percentile(np.abs(u[a]), 98)+.8, 5.4, 7.5))))
    return out

def at(A, p): return nd.map_coordinates(A, [p[:, 1], p[:, 0]], order=1, mode='nearest')

def walls(G, water, level, under=None):
    """Where the land drops steeply to the sea, or to a low ledge beside it.
    -> [(points, seaward normals, top heights)], max smoothing error, signed distance to the foot of the high ground (+ seaward)"""
    near = nd.distance_transform_edt(~water) <= 12; low = water | (near & (G < level+1.3))
    lab, _ = nd.label(low); low = water | np.isin(lab, np.unique(lab[water])) & low & (lab > 0)       # ledges open to the sea, not inland hollows
    path = under[2] if under else None      # a made path is high ground out to its edge, whatever the scan says of the metre beside the drop
    if path is not None and not path.is_empty:
        d, (i, j) = nd.distance_transform_edt(~under[3], return_indices=True); sea = nd.distance_transform_edt(~water); y, x = np.nonzero((d > 0) & (d < 14) & (sea < 60)); q = cKDTree(under[4][:, :2]).query(np.c_[x, y])[1]
        k = (sea[y, x] < sea[i[y, x], j[y, x]]-.3) & (G[y, x] < under[4][q, 2]-.7); shelf = np.zeros_like(low); shelf[y[k], x[k]] = True      # the shore below a walk, however wide: the wall stands along the walk
        low = (low | shelf) & ~(under[3] & (nd.distance_transform_edt(low | shelf) < 3.5)); rim = shapely.boundary(path); shapely.prepare(rim)
    sd = nd.gaussian_filter(np.where(low, nd.distance_transform_edt(low)-.5, .5-nd.distance_transform_edt(~low)), 1.)
    H = np.where(water, level, G)
    gy, gx = np.gradient(sd); out = []; err = 0.; rock = nd.distance_transform_edt(~under[5]) if under is not None and under[5].any() else np.full(water.shape, 1e3)
    for c in find_contours(sd, 0):
        line = shapely.LineString(c[:, ::-1])
        if line.length < 8: continue
        s = np.linspace(0, line.length, int(line.length/1.)+2); P = shapely.get_coordinates(shapely.line_interpolate_point(line, s)); closed = np.allclose(P[0], P[-1])
        Q = nd.gaussian_filter1d(P, 1.5, axis=0, mode='wrap' if closed else 'nearest'); d = np.linalg.norm(Q-P, axis=1); Q = P+(Q-P)*np.minimum(1, .45/np.maximum(d, 1e-9))[:, None]
        if path is not None and not path.is_empty:                                     # and there the wall is the path's own clean edge
            p = shapely.points(Q); k = by = shapely.distance(p, rim); q = shapely.get_coordinates(shapely.line_interpolate_point(rim, shapely.line_locate_point(rim, p))) if rim.geom_type == 'LineString' else np.array([nearest_points(rim, x)[0].coords[0] for x in p]); w = nd.gaussian_filter1d((k < 1.3).astype(float), 2, mode='nearest')[:, None]; Q = Q+(q-Q)*np.where(k < 1.3, 1, 0)[:, None]*np.clip(w*2-.6, 0, 1)
        N = np.c_[at(gx, Q), at(gy, Q)]; N = nd.gaussian_filter1d(N, 2, axis=0); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
        h1, h3 = at(G, Q-N), at(G, Q-3*N); foot = at(H, Q+1.5*N); steep = (h3-foot > 1.2) & (h1-foot > .8) & (nd.distance_transform_edt(~water)[tuple(Q[:, ::-1].round().astype(int).clip(0, SRC).T)] < 9) & (Q > 2).all(1) & (Q < SRC-2).all(1)
        if path is not None and not path.is_empty:                                     # along the walk its own height counts, not the scan's half metre behind the edge
            i = cKDTree(under[4][:, :2]).query(Q)[1]; low3 = np.min([at(H, Q+k*N) for k in (1., 1.5, 2., 2.5)], 0); steep |= (by < 1.3) & (under[4][i, 2]-low3 > .7) & (Q > 2).all(1) & (Q < SRC-2).all(1)
        if under is not None: steep &= rock[tuple(Q[:, ::-1].round().astype(int).clip(0, SRC).T)] > 4
        steep = nd.median_filter(steep.astype('u1'), 7).astype(bool); lab, n = nd.label(steep)
        top = nd.median_filter(np.maximum(at(G, Q-1.2*N), h1), 7)
        if under: top = np.where(shapely.contains_xy(under[0].buffer(2), Q[:, 0], Q[:, 1]), np.minimum(top, under[1]-.1), top)     # stays under that deck
        if path is not None and not path.is_empty and len(under[4]): h, i = cKDTree(under[4][:, :2]).query(Q); top = np.where((h < 4) & (shapely.distance(shapely.points(Q), rim) < .3), under[4][i, 2], top)      # level with the paving
        for k in range(1, n+1):
            i = np.flatnonzero(lab == k)
            if len(i) < 4: continue
            i = np.arange(max(i[0]-1, 0), min(i[-1]+2, len(Q)))                        # one step longer, so ends tuck into the slope
            keep = shapely.LineString(Q[i]).simplify(.25 if path is None or path.is_empty or not (by[i] < 1.3).any() else .06); j = i[np.unique([np.argmin(((Q[i]-v)**2).sum(1)) for v in keep.coords])]
            err = max(err, float(np.minimum(d[j], .45).max()+.25)); out.append((Q[j], N[j], top[j]))
    return out, err, sd
