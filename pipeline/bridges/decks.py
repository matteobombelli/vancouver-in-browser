"""Where the raised decks are and how high: mapped bridges plus road-wide flat surfaces the map does not mark, fitted to the scan.
All coordinates are metres from the source tile's SW corner."""
import numpy as np, pandas as pd, geopandas as gpd, shapely, laspy
from shapely import LineString, Point
from scipy.ndimage import map_coordinates
from pipeline.common.grid import RAW, WORK, SRC, parse
from pipeline.terrain.pack import dtm
from pipeline.ground.paint import HALF
from pipeline.water.mask import masks

WIDTH = {**{k: 2*v for k, v in HALF.items()}, 'service': 5, 'footway': 3, 'path': 3, 'cycleway': 3.5, 'pedestrian': 4, 'rail': 4.5}
FOOT = ['footway', 'path', 'cycleway', 'pedestrian']
MARGIN, STEP = 150, 2.     # scan borrowed from neighbour tiles; profile node spacing

class Scene:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); P = []
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                f = RAW/'slice_las'/f'{s.e0+i*SRC}_{s.n0+j*SRC}.las'
                if not f.exists(): continue
                a = laspy.read(f); x = np.asarray(a.x)-s.e0; y = np.asarray(a.y)-s.n0; c = np.asarray(a.classification)
                k = (np.asarray(a.number_of_returns) <= 1) & ((c == 0) | (c == 2)) & (x > -MARGIN) & (x < SRC+MARGIN) & (y > -MARGIN) & (y < SRC+MARGIN)
                P.append(np.c_[x[k], y[k], np.asarray(a.z)[k]])
        s.P = np.concatenate(P); s.tree = shapely.STRtree(shapely.points(s.P[:, :2]))
        # the terrain mesh's own surface: 2.5 m grid, split SW-NE, never below 0.45
        a = np.arange(601)*2.5; X, Y = np.meshgrid(a, a); s.H = np.maximum(map_coordinates(dtm(src), [Y, X], order=1, mode='nearest'), .45)
        s.water = masks(src)[0]
        box = shapely.box(s.e0-MARGIN, s.n0-MARGIN, s.e0+SRC+MARGIN, s.n0+SRC+MARGIN)
        def load(name):
            g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = shapely.transform(g.geometry.make_valid().values, lambda p: p-[s.e0, s.n0]); return g
        r = load('osm_roads'); r['lv'] = pd.to_numeric(r.level, errors='coerce').fillna(0)
        r = r[~r.is_tunnel.astype(str).eq('True') & ~r.is_abandoned.astype(str).eq('True') & r['class'].isin(list(WIDTH)) & (r.lv >= 0)]
        rail = load('osm_rail'); rail['lv'] = pd.to_numeric(rail.level, errors='coerce').fillna(0); rail = rail[~rail.is_tunnel.astype(str).eq('True') & (rail.lv >= 0) & rail['class'].isin(['standard_gauge', 'subway'])]
        city = load('city_railways'); near = shapely.union_all(rail.geometry.values).buffer(3)
        s.track = [p for g in [*rail.geometry, *city.geometry.difference(near)] for p in shapely.get_parts(g) if p.geom_type == 'LineString' and p.length > 4]
        r = pd.concat([r, rail.assign(**{'class': 'rail'})])
        s.marked = r[r.is_bridge.astype(str).eq('True') | (r.lv > 0)]; s.ground = r[~r.index.isin(s.marked.index) | (r.lv == 0) & ~r.is_bridge.astype(str).eq('True')]
        g = s.ground[~s.ground['class'].isin(FOOT)]
        s.below = shapely.union_all(shapely.buffer(g.geometry.values, g['class'].map(WIDTH).values/2))          # carriageways and tracks a pier must avoid
        fp = gpd.read_file(WORK/'slice/fp.gpkg'); fp = fp[fp.intersects(box)]
        s.fp = shapely.union_all(shapely.transform(fp.geometry.values, lambda p: p-[s.e0, s.n0])); shapely.prepare(s.fp)
        inf = load('osm_infrastructure'); inf = inf[inf['class'].isin(['bridge', 'viaduct'])]; tag = inf.source_tags.fillna('').astype(str)
        s.indoor = shapely.union_all(inf.geometry[tag.str.contains('"indoor": "yes"|"min_height"')].values).buffer(4)

    def terrain(s, xy):
        u = np.clip(xy[:, 0]/2.5, 0, 600-1e-9); v = np.clip(xy[:, 1]/2.5, 0, 600-1e-9); j, i = u.astype(int), v.astype(int); u, v = u-j, v-i; H = s.H
        a, b, c, d = H[i, j], H[i, j+1], H[i+1, j+1], H[i+1, j]
        return np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(c-d)*u+(d-a)*v)

    def wet(s, xy): i = np.clip(xy.round().astype(int), 0, SRC); return s.water[i[:, 1], i[:, 0]]

def frame(line, step=STEP):
    d = np.linspace(0, line.length, max(int(np.ceil(line.length/step)), 1)+1); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(d, 0, line.length)))
    t = at(d+2)-at(d-2); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; return d, at(d), t, np.c_[-t[:, 1], t[:, 0]]

def window(S, p, t, n, half, along=1.5):
    """Scan returns in a box across the line -> [(lateral offset, height)] per node."""
    q = shapely.polygons(np.stack([p-t*along-n*half, p+t*along-n*half, p+t*along+n*half, p-t*along+n*half], 1))
    I, J = S.tree.query(q, predicate='intersects'); cut = np.searchsorted(I, np.arange(len(p)+1)); out = []
    for k in range(len(p)):
        P = S.P[J[cut[k]:cut[k+1]]]; out.append((( P[:, :2]-p[k])@n[k], P[:, 2]))
    return out

def modes(z):
    """Heights where returns pile up (0.3 m slices): [(height, count)]."""
    z = np.sort(z); out = []
    while len(z) >= 3:
        n = np.searchsorted(z, z+.35)-np.arange(len(z)); i = int(n.argmax())
        if n[i] < 3 or len(out) == 5: break
        m = z[i:i+n[i]]; out.append((float(np.median(m)), int(n[i]))); z = z[(z < m[0]-.4) | (z > m[-1]+.4)]
    return out

def viterbi(C, d, floor):
    """Cheapest smooth path through the per-node candidate heights."""
    states = [np.array([m for m, c in cs if m > g-.6] + [g]) for cs, g in zip(C, floor)]
    unary = [np.r_[[1-min(c, 15)/15 for m, c in cs if m > g-.6], 1.4] for cs, g in zip(C, floor)]
    cost, back = unary[0], []
    for k in range(1, len(C)):
        dz = np.abs(states[k][None, :]-states[k-1][:, None]); ds = d[k]-d[k-1]; T = cost[:, None]+dz*.6+6*np.maximum(dz-.12*ds-.15, 0)
        back.append(T.argmin(0)); cost = T.min(0)+unary[k]
    j = int(cost.argmin()); path = [j]
    for b in back[::-1]: j = int(b[j]); path.append(j)
    path = path[::-1]; return np.array([s[j] for s, j in zip(states, path)]), np.array([j < len(s)-1 for s, j in zip(states, path)])

def smooth(z, w, pins, lam=60.):
    """Least squares on (data, curvature), Huber weights; pins = {node: height} held exactly."""
    n = len(z); D = np.diff(np.eye(n), 2, axis=0); R = lam*D.T@D; wi = w.copy()
    idx = np.array(list(pins), int); val = np.array(list(pins.values()), float)
    for _ in range(3):
        A = R+np.diag(wi+1e-6); b = wi*z
        A[idx, idx] += 1e6; b[idx] += 1e6*val
        f = np.linalg.solve(A, b); r = np.abs(f-z); wi = w*np.minimum(1, .15/np.maximum(r, 1e-6))
    return f

def chains(S):
    """Marked bridge segments merged into runs, roads first and longest first."""
    out = []
    for cls, g in S.marked.groupby('class'):
        m = shapely.union_all(g.geometry.values); m = shapely.line_merge(m) if m.geom_type != 'LineString' else m
        out += [(cls, p, True) for p in shapely.get_parts(m) if p.length > 3]
    return sorted(out, key=lambda c: (c[0] in FOOT, -c[1].length))

def strokes(geoms, classes):
    """Road segments joined straight on through junctions -> [(line, class of its longest part)]."""
    P = [(shapely.get_coordinates(g), c) for g, c in zip(geoms, classes) if g.geom_type == 'LineString']; ends = {}
    for i, (q, _) in enumerate(P):
        for e in (0, 1):
            v = q[-e]-q[1 if e == 0 else -2]; ends.setdefault(tuple(q[-e].round(1)), []).append((i, e, v/(np.linalg.norm(v) or 1)))
    link = {}
    for L in ends.values():
        for _, dot, a, b in sorted((P[a[0]][1] != P[b[0]][1], float(a[2]@b[2]), a[:2], b[:2]) for k, a in enumerate(L) for b in L[k+1:]):
            if dot < -.8 and a not in link and b not in link: link[a] = b; link[b] = a
    seen, out = set(), []
    for start in sorted(range(len(P)), key=lambda i: ((i, 0) in link) + ((i, 1) in link)):
        if start in seen: continue
        i, e = start, 0 if (start, 0) not in link else 1; pts, cl = [], {}
        while i not in seen:
            seen.add(i); q, c = P[i]; q = q if e == 0 else q[::-1]; pts.append(q if not pts else q[1:]); cl[c] = cl.get(c, 0)+LineString(q).length
            if (i, 1-e) not in link: break
            i, e = link[i, 1-e]
        out.append((LineString(np.concatenate(pts)), max(cl, key=cl.get)))
    return out

def unmapped(S, taken):
    """Stretches of mapped road where the scan shows a flat, road-wide surface well above ground that comes down to the ground at one end at least."""
    r = S.ground[~S.ground['class'].isin(FOOT)]; out = []
    for cls in ('rail', 'road'):
        g = r[r['class'].eq('rail') == (cls == 'rail')]
        for line, c in strokes(g.geometry.values, g['class'].values):
            line = max(shapely.get_parts(shapely.difference(line, taken)), key=lambda x: x.length, default=line)
            cls = c
            if line.geom_type != 'LineString' or line.length < 20: continue
            d, p, t, n = frame(line, 3.); gz = S.terrain(p); w = 2.5 if cls == 'rail' else 3.5
            W = window(S, p, t, n, w); C = []
            for off, z in W:
                c = []
                for m, k in modes(z):
                    if np.histogram(off[np.abs(z-m) < .3], 8, (-w, w))[0].astype(bool).mean() > .7: c.append((m, k))
                C.append(c)
            z, seen = viterbi(C, d, gz); high = seen & (z-gz > 2.5) & ~shapely.contains_xy(S.fp, p[:, 0], p[:, 1])
            if high.sum() < 5: continue
            # walk out from each high run while the surface is continuous; it must reach the ground
            ok = np.r_[np.abs(np.diff(z)) < .12*np.diff(d)+.25, False]; k = 0
            while k < len(d):
                j = k
                while j < len(d)-1 and ok[j]: j += 1
                seg = slice(k, j+1)
                if high[seg].sum() >= 5 and min(z[k]-gz[k], z[j]-gz[j]) < .7:
                    low = np.flatnonzero(z[seg]-gz[seg] > .4)+k; a, b = max(low[0]-1, 0), min(low[-1]+1, len(d)-1)
                    out.append((cls, shapely.ops.substring(line, d[a], d[b]), False))
                k = j+1
    return out

def fit(S, cls, line, marked, done):
    """-> deck record, or None where a building already draws it."""
    d, p, t, n = frame(line)
    covered = shapely.contains_xy(S.fp, p[:, 0], p[:, 1])
    if covered.mean() > .6: return None
    gz = S.terrain(p); W0 = WIDTH[cls]; enclosed = shapely.intersection(line, S.indoor).length > .4*line.length
    half = min(W0/2, 3.5); W = window(S, p, t, n, half if not enclosed else 2.)
    C = [modes(z) for _, z in W]; z, seen = viterbi(C, d, gz)
    # ends: join a deck already fitted, else the ground if the scan says the deck comes down to it
    pins, ends = {}, []
    for k, inner in ((0, min(2, len(d)-1)), (len(d)-1, max(len(d)-3, 0))):
        q = Point(p[k]); joint = [o for o in done if o['line'].distance(q) < 1.]
        near = z[min(k, inner):max(k, inner)+1][seen[min(k, inner):max(k, inner)+1]]
        if joint: o = joint[0]; pins[k] = float(np.interp(o['line'].project(q), o['d'], o['z'])); ends.append('joint')
        elif covered[k]: ends.append('building')
        elif not S.wet(p[k:k+1])[0] and (not len(near) or np.median(near)-gz[k] < 1.5) and not enclosed: pins[k] = float(gz[k])+.03; ends.append('ground')
        else: ends.append('open')
    target, weight = z.copy(), np.zeros(len(d))
    for k, (off, zz) in enumerate(W):
        a = np.abs(zz-z[k]) < .3
        if seen[k] and a.sum() >= 3: target[k] = np.median(zz[a]); weight[k] = min(a.sum(), 20)/10
    if (weight > 0).sum() < 2:                                  # nothing seen: straight between the ends
        a, b = pins.get(0, gz[0]+.03), pins.get(len(d)-1, gz[-1]+.03); target, weight = np.interp(d, [0, d[-1]], [a, b]), np.ones(len(d))
    f = smooth(target, weight, pins, 20. if cls in FOOT else 60.)
    if not enclosed: f = np.maximum(f, gz+.03)
    # width and centre from how far the surface carries across
    widths, offs = [], []
    wide = window(S, p, t, n, 14.)
    for k, (off, zz) in enumerate(wide):
        if not seen[k] or f[k]-gz[k] < 1.5: continue
        occ = np.histogram(off[np.abs(zz-f[k]) < .3], 56, (-14, 14))[0] > 0; occ[1:-1] |= occ[:-2] & occ[2:]
        on = np.flatnonzero(occ[25:31])+25
        if not len(on): continue
        lo = hi = on[len(on)//2]
        while lo > 0 and occ[lo-1]: lo -= 1
        while hi < 55 and occ[hi+1]: hi += 1
        widths.append((hi-lo+1)*.5); offs.append((hi+lo+1)*.25-14)
    width, off = W0, 0.
    if len(widths) >= 3 and cls != 'rail':
        m = float(np.median(widths))
        if .7*W0 <= m <= 1.7*W0: width, off = m, float(np.clip(np.median(offs), -2, 2))
    if enclosed: width = max(width, 5.)
    return dict(cls=cls, line=line, d=d, p=p+n*off, t=t, n=n, z=f, gz=gz, seen=seen & (weight > 0), width=width, ends=ends, marked=marked, enclosed=enclosed)

def decks(S):
    done = []
    for c in chains(S):
        o = fit(S, *c, done)
        if o is None: continue
        if o['cls'] in FOOT and any(shapely.intersection(o['line'], m['line'].buffer(m['width']/2+3)).length > .7*o['line'].length for m in done if m['cls'] not in FOOT): continue   # it is that deck's sidewalk
        done.append(o)
    taken = shapely.union_all([o['line'].buffer(o['width']/2+2) for o in done]) if done else shapely.Polygon()
    for c in unmapped(S, taken):
        if any(shapely.intersection(c[1], m['line'].buffer(m['width'])).length > .5*c[1].length for m in done): continue
        if o := fit(S, *c, done): done.append(o)
    own = [o['line'] for o in done if not o['marked']]
    if own:                                                     # the road a raised deck was found along is the deck, not a road under it
        g = S.ground[~S.ground['class'].isin(FOOT)]; rest = shapely.difference(g.geometry.values, shapely.union_all(own).buffer(4))
        S.below = shapely.union_all(shapely.buffer(rest, g['class'].map(WIDTH).values/2))
    return done
