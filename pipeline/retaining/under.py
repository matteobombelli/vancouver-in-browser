"""Ways and creeks that pass below a bridge or through a short underpass. The scan sees only what is on top, so its bare ground stands across them like a dam.
Each is followed out to the open on both sides, and the ground between is drawn straight from one end to the other, with an abutment wall on either side.
usage: python -m pipeline.retaining.under SRC ...      lists what it finds; pipeline.retaining.level uses it"""
import sys, numpy as np, pandas as pd, shapely, geopandas as gpd
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.cuts import places
from pipeline.common.ground import PAD
HALF = {'motorway': 6.5, 'trunk': 7.5, 'primary': 7.5, 'secondary': 6.5, 'tertiary': 5.5, 'residential': 5, 'unclassified': 5, 'living_street': 4, 'service': 3.5, 'track': 2.5, 'cycleway': 2, 'standard_gauge': 3.2, 'unknown': 3.2, 'subway': 3.2, 'river': 5, 'stream': 1.8, 'ditch': 1.2, 'drain': 1.2, 'canal': 4}
LONG = 110
FOOT, REACH, GAP = 1.8, 42, 3.          # half width of all other ways; how far the open ground may be; corridors closer than this become one opening
no = lambda t, c: ~t[c].astype(str).eq('True') if c in t else np.ones(len(t), bool)
def ways(src, pad=PAD):
    """-> ways on the ground, bridges, short underpasses: arrays of lines with half widths, in metres from the tile's corner."""
    e0, n0 = parse(src); box = shapely.box(e0-pad, n0-pad, e0+SRC+pad, n0+SRC+pad); low, high, short = [], [], []
    for f in ('osm_roads', 'osm_rail', 'osm_water'):
        t = gpd.read_parquet(WORK/'vec'/f'{f}.parquet'); t = t[t.geometry.geom_type.isin(['LineString', 'MultiLineString']) & t.intersects(box) & no(t, 'is_abandoned') & no(t, 'is_indoor')]; wet = f == 'osm_water'
        if wet: t = t[t['class'].isin(['river', 'stream', 'ditch', 'drain', 'canal'])]
        bridge, tunnel = ~no(t, 'is_bridge'), ~no(t, 'is_tunnel') | (t.source_tags.fillna('').astype(str).str.contains('tunnel') if wet else False); lv = t.level.fillna(0).astype(float)
        for g, c, b, u, l in zip(t.geometry.values, t['class'], bridge, tunnel, lv):
            for p in shapely.get_parts(g):
                w = HALF.get(c, FOOT)
                if b: wet or high.append((p, w))
                elif u: wet or f == 'osm_rail' or p.length < 60 and short.append((p, w))
                elif l <= 0: low.append((p, w, wet))
    near = lambda f: (lambda t: t[t.intersects(box)])(gpd.read_parquet(WORK/'vec'/f'{f}.parquet')) if (WORK/'vec'/f'{f}.parquet').exists() else gpd.GeoDataFrame(dict(width=[]), geometry=[])
    for g, w in (lambda t: zip(t.geometry.values, t.width))(pd.concat([near('dnv_creeks'), near('by_creeks')])): low += [(p, float(w)/2+.6 if w > 0 else 1.8, True) for p in shapely.get_parts(g)]
    for f in ('dnv_road_bridges', 'dnv_foot_bridges'):         # outlines: the long middle line and half the width
        for g in near(f).geometry.values:
            c = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g))
            if len(c) == 5: a, b = np.hypot(*(c[1]-c[0])), np.hypot(*(c[2]-c[1])); q = (c[0]+c[3], c[1]+c[2]) if a > b else (c[0]+c[1], c[3]+c[2]); high.append((shapely.LineString([q[0]/2, q[1]/2]), min(a, b)/2))
    move = lambda q: [(shapely.transform(p, lambda c: c-[e0, n0]), *r) for p, *r in q]; return move(low), move(high), move(short)
def follow(line, lines, tree):
    """The line and, past its ends, whatever goes on most nearly straight."""
    c = shapely.get_coordinates(line)
    for end in (0, 1):
        used = 0.
        for _ in range(12):
            if used > REACH+20: break
            p = c[-1]; t = p-c[max(len(c)-3, 0)]; t = t/max(np.hypot(*t), 1e-9); best = (.5, None)
            for k in tree.query(shapely.Point(p), predicate='dwithin', distance=.3):
                q = shapely.get_coordinates(lines[k])
                for q in (q, q[::-1]):
                    if np.hypot(*(q[0]-p)) > .3 or len(q) < 2: continue
                    d = q[min(2, len(q)-1)]-q[0]; s = d@t/max(np.hypot(*d), 1e-9)
                    if s > best[0]: best = (s, q)
            if best[1] is None: break
            c = np.r_[c, best[1][1:]]; used += shapely.LineString(best[1]).length
        c = c[::-1]
    return shapely.LineString(c)
AWAY = LONG+REACH          # an opening may reach this far into the tile from outside
def everywhere(src, g):
    """Bare ground at any point near the tile, each from the tile it lies in, so that both tiles along an edge see the same openings."""
    from pipeline.common.ground import fixed
    from pipeline.common.scan import city
    e0, n0 = parse(src); T = set(city())
    def at(p):
        c = np.floor(p/SRC).astype(int); out = map_coordinates(g, [p[:, 1]+PAD, p[:, 0]+PAD], order=1, mode='nearest')
        for j, i in np.unique(c[(c != 0).any(1)], axis=0):
            s = f'{e0+j*SRC}_{n0+i*SRC}'; k = (c == (j, i)).all(1)
            if s in T: out[k] = map_coordinates(fixed(s)[0].astype(float), [p[k, 1]-i*SRC+PAD, p[k, 0]-j*SRC+PAD], order=1, mode='nearest')
        return out
    return at
def find(src, g):
    """g: bare ground with its margin -> list of (line along the opening, half width, height at both ends, needs a lid, depth)."""
    from pipeline.common.scan import read
    low, high, short = ways(src, 2*AWAY); out = []; at = everywhere(src, g); e0, n0 = parse(src)
    if not high and not short: return out
    lines = np.array([l for l, *_ in low]+[l for l, _ in short], object); half = np.array([w for _, w, _ in low]+[w for _, w in short]); wet = np.array([v for *_, v in low]+[False]*len(short), bool); tree = shapely.STRtree(lines); jobs = []
    if high:
        decks = shapely.union_all([p.buffer(w+1., cap_style='flat') for p, w in high]); shapely.prepare(decks); seen = shapely.unary_union([p for p, _ in high])
        for k in np.flatnonzero(shapely.intersects(lines[:len(low)], decks)):
            for q in shapely.get_parts(shapely.intersection(lines[k], decks)):
                if q.geom_type == 'LineString' and q.length > 2 and q.crosses(seen): jobs.append((k, q, False))      # crosses it, not merely the ramp's own end or a path alongside
    jobs += [(len(low)+k, l, True) for k, (l, _) in enumerate(short)]
    for k, q, lid in jobs:
        m = shapely.get_coordinates(q.interpolate(.5, normalized=True))[0]
        if not ((m > -AWAY) & (m < SRC+AWAY)).all(): continue
        L = follow(lines[k], lines, tree); a, b = sorted(L.project(shapely.Point(c)) for c in shapely.get_coordinates(q)[[0, -1]]); d = np.arange(max(a-REACH, 0), min(b+REACH, L.length), 1.); p = shapely.get_coordinates(shapely.line_interpolate_point(L, d)); z = at(p)
        if len(d) < 14: continue
        steep = np.abs(np.gradient(z)) > .2; quiet = np.convolve(steep, np.ones(5), 'same') == 0; e = [np.flatnonzero(quiet & (d < a)), np.flatnonzero(quiet & (d > b))]
        if not len(e[0]) or not len(e[1]): continue
        top = np.median(z[(d >= a) & (d <= b)]) if (b-a) >= 1 else z[len(z)//2]
        # the nearest quiet stretch that lies clearly below the deck; on top of the dam it is quiet too
        A = e[0][z[e[0]] < top-1.2]; B = e[1][z[e[1]] < top-1.2]
        if not len(A) or not len(B): continue
        i, j = A[-1], B[0]; za, zb = np.median(z[max(i-3, 0):i+1]), np.median(z[j:j+4]); depth = top-(za+zb)/2
        if abs(za-zb) > (.2 if wet[k] else .1)*(d[j]-d[i])+.5 or d[j]-d[i] > LONG or depth < (1.2 if wet[k] else 2.): continue          # steeper is a ramp up beside the bridge, longer a culvert
        w = half[k]+(1. if half[k] > 3 else .5); t = np.arange(i, j+1); h = za+(zb-za)*(t-i)/(j-i)
        if lid:        # a mapped tunnel: what lies over it stays whole, only the open cuts down to its two mouths are dug
            q = p[i:j+1]+[e0, n0]; c = read((*q.min(0)-3, *q.max(0)+3), 0, only=(2,)); n, m = cKDTree(np.c_[c.x, c.y]).query(q, distance_upper_bound=1.6) if len(c.x) else (np.full(len(q), np.inf), None)
            solid = np.flatnonzero((n < 1.6) & (z[i:j+1] > h+1.6))
            if len(solid): t = [t[:solid[0]+1], t[solid[-1]:]]; out += [(shapely.line_interpolate_point(L, d[u]), w, float(h[u[0]-i]), float(h[u[-1]-i]), False, float(depth)) for u in t if len(u) > 3]; continue
        out.append((shapely.line_interpolate_point(L, d[i:j+1]), w, float(za), float(zb), lid, float(depth)))
    return out
def plaza(src, i, j, z, top):
    """Where what stands over an opening is no mapped bridge but a square on a deck that the scan took for ground: flat, at the height of the top, ground points in it."""
    from pipeline.common.scan import read
    e0, n0 = parse(src); high = ways(src)[1]; p = read(src, PAD, only=(2,)); seen = np.ones((SRC+1+2*PAD,)*2, bool); a, b = (np.round(v).astype(int)+PAD for v in (p.y-n0, p.x-e0)); k = (a >= 0) & (b >= 0) & (a < len(seen)) & (b < len(seen)); seen[a[k], b[k]] = False
    q = shapely.union_all([l.buffer(w) for l, w in high]) if high else shapely.Polygon(); shapely.prepare(q); return (distance_transform_edt(seen)[i, j] < 1.6) & (np.abs(z-top) < 1.2) & ~shapely.contains_xy(q, j-PAD, i-PAD)
def dig(src, g):
    """-> ground with the openings, their outline (tile metres), abutment lines, and True where a lid is missing above."""
    F = find(src, g); over = np.zeros(g.shape, bool); hand = [shapely.transform(p, lambda c: c-parse(src)) for p, *_ in places(src, PAD)]          # those are dug already: only their walls are missing
    if not F and not hand: return g, shapely.Polygon(), [], over
    C = hand+[shapely.LineString(l).buffer(w, cap_style='flat', join_style='mitre') for l, w, *_ in F]; area = shapely.union_all(C).buffer(GAP/2, join_style='mitre').buffer(-GAP/2, join_style='mitre')
    x0, y0, x1, y1 = (int(np.clip(v+PAD+o, 0, len(g))) for v, o in zip(area.bounds, (-1, -1, 2, 2))); I, J = np.mgrid[y0:y1, x0:x1]; q = np.c_[J.ravel()-PAD, I.ravel()-PAD]; shapely.prepare(area); on = shapely.contains_xy(area, *q.T); q = q[on]; i, j = I.ravel()[on], J.ravel()[on]
    best, h, lid, top = np.full(len(q), np.inf), np.full(len(q), np.nan), np.zeros(len(q), bool), np.zeros(len(q)); pts = shapely.points(q)
    for l, w, za, zb, cover, dp in F:                  # each point takes the way whose edge it is deepest inside
        L = shapely.LineString(l); k = np.flatnonzero(shapely.dwithin(pts, L, w+GAP)); e = shapely.distance(pts[k], L)-w; m = e < best[k]; k = k[m]; best[k] = e[m]; h[k] = za+(zb-za)*shapely.line_locate_point(L, pts[k], normalized=True); lid[k] = cover; top[k] = (za+zb)/2+dp
    k = np.isfinite(h); new = g.copy(); i, j, h, lid, top = i[k], j[k], h[k], lid[k], top[k]; deep = g[i, j]-h; lid = lid | plaza(src, i, j, g[i, j], top); new[i, j] = np.minimum(g[i, j], h); over[i, j] = lid & (deep > 1.6)
    walls = []; at = lambda A, p: map_coordinates(A, [p[:, 1]+PAD, p[:, 0]+PAD], order=1, mode='nearest')
    for p in shapely.get_parts(area):
        for ring in [p.exterior, *p.interiors] if p.geom_type == 'Polygon' else []:
            c = shapely.get_coordinates(shapely.segmentize(shapely.simplify(ring, .25), 4.)); a, b = c[:-1], c[1:]; t = b-a; n = np.hypot(*t.T); ok = n > .3; a, b, t = a[ok], b[ok], t[ok]/n[ok, None]; o = np.c_[t[:, 1], -t[:, 0]]*(1 if ring.is_ccw else -1); mid = (a+b)/2; o = np.where(shapely.contains_xy(area, *(mid+o*.3).T)[:, None], -o, o)
            up = np.maximum(at(g, mid+o*1.2), at(g, mid+o*2.2))-at(new, mid-o*1.2); walls += [np.stack([u, v]) for u, v, r in zip(a, b, up) if r > .6]
    return new, area, walls, over
if __name__ == '__main__':
    from pipeline.common.ground import fixed
    for s in sys.argv[1:]:
        e0, n0 = parse(s); g = fixed(s)[0].astype(float); F = find(s, g); print(s, len(F), 'openings', *[f'  {l[len(l)//2].x+e0:.0f},{l[len(l)//2].y+n0:.0f} {len(l)} m long, {2*w:.0f} wide, {za:.1f}..{zb:.1f} m, {depth:.1f} m below the top'+(' (lid)' if lid else '') for l, w, za, zb, lid, depth in F], sep='\n')
