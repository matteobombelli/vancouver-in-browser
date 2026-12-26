"""Where the raised decks are and how high: mapped bridges plus road-wide flat surfaces the map does not mark, fitted to the scan.
All coordinates are metres from the source tile's SW corner."""
import numpy as np, pandas as pd, geopandas as gpd, shapely
from shapely import LineString, Point
from scipy.ndimage import median_filter
from scipy.spatial import cKDTree
from pipeline.common.scan import read as scan_read
from pipeline.common.footprints import footprints as outlines
from pipeline.common.grid import RAW, WORK, SRC, parse
from pipeline.common.ground import Ground
from pipeline.ground.paint import HALF
from pipeline.water.mask import masks

WIDTH = {**{k: 2*v for k, v in HALF.items()}, 'service': 5, 'link': 9, 'footway': 3, 'path': 3, 'cycleway': 3.5, 'pedestrian': 4, 'rail': 4.5}
FOOT = ['footway', 'path', 'cycleway', 'pedestrian']
# Tracks put right by hand, one list of (E, N, height of the bed) each, read off the scan: east of Stadium both Expo tracks dip under the two viaducts, too short a dip for track_height()
BEDS = [[(492438, 5458313, 6.3), (492472, 5458292, 5.3), (492484, 5458282, 5.4), (492505, 5458258, 6.3), (492514, 5458245, 7.2), (492522, 5458231, 8.1), (492528, 5458216, 9.1), (492533, 5458201, 9.95)],
        [(492424, 5458323, 7.1), (492439, 5458317, 6.7), (492446, 5458314, 6.5), (492479, 5458292, 5.7), (492491, 5458281, 5.95), (492512, 5458257, 7.), (492520, 5458243, 7.9), (492527, 5458229, 8.8), (492533, 5458214, 9.7), (492537, 5458199, 10.5)]]
MARGIN, STEP = 150, 2.     # scan borrowed from neighbour tiles; profile node spacing

class Scene:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); a = scan_read(src, MARGIN, only=(0, 1, 2)); k = a.number_of_returns <= 1
        s.P = np.empty((np.count_nonzero(k), 3))
        for i, (v, o) in enumerate((('x', s.e0), ('y', s.n0), ('z', 0))): s.P[:, i] = getattr(a, v)[k]; s.P[:, i] -= o; delattr(a, v)
        s.tree = cKDTree(s.P[:, :2], 32, False, balanced_tree=False); del a, k          # an STRtree of as many points takes 2 to 3 GB
        s.G = Ground(src)
        s.water = masks(src)[0]
        box = shapely.box(s.e0-MARGIN, s.n0-MARGIN, s.e0+SRC+MARGIN, s.n0+SRC+MARGIN)
        def load(name):
            g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = shapely.transform(g.geometry.make_valid().values, lambda p: p-[s.e0, s.n0]); return g
        r = load('osm_roads'); r.loc[r.is_link.astype(str).eq('True') & r['class'].isin(list(HALF)), 'class'] = 'link'; r['lv'] = pd.to_numeric(r.level, errors='coerce').fillna(0)
        r = r[~r.is_tunnel.astype(str).eq('True') & ~r.is_abandoned.astype(str).eq('True') & r['class'].isin(list(WIDTH)) & (r.lv >= 0)]
        rail = load('osm_rail'); rail['lv'] = pd.to_numeric(rail.level, errors='coerce').fillna(0); rail = rail[~rail.is_tunnel.astype(str).eq('True') & (rail.lv >= 0) & rail['class'].isin(['standard_gauge', 'subway'])]
        city = load('city_railways'); near = shapely.union_all(rail.geometry.values).buffer(3)
        s.metro = shapely.union_all(rail.geometry[rail['class'].eq('subway')].values).buffer(.5)
        s.track = [p for g in [*rail.geometry, *city.geometry.difference(near)] for p in shapely.get_parts(g) if p.geom_type == 'LineString' and p.length > 4]
        r = pd.concat([r, rail.assign(**{'class': 'rail'})])
        s.marked = r[r.is_bridge.astype(str).eq('True') | (r.lv > 0)]; s.ground = r[~r.index.isin(s.marked.index) | (r.lv == 0) & ~r.is_bridge.astype(str).eq('True')]
        g = s.ground[~s.ground['class'].isin(FOOT)]
        s.below = shapely.union_all(shapely.buffer(g.geometry.values, g['class'].map(WIDTH).to_numpy(float)/2))          # carriageways and tracks a pier must avoid
        fp = outlines(src); fp = fp[fp.intersects(box)]
        s.fp = shapely.union_all(shapely.transform(fp.geometry.values, lambda p: p-[s.e0, s.n0])); shapely.prepare(s.fp)
        inf = load('osm_infrastructure'); inf = inf[inf['class'].isin(['bridge', 'viaduct'])]; tag = inf.source_tags.fillna('').astype(str)
        s.indoor = shapely.union_all(inf.geometry[tag.str.contains('"indoor": "yes"|"min_height"')].values).buffer(4)

    def terrain(s, xy): return s.G(xy+[s.e0, s.n0])

    def wet(s, xy): i = np.clip(xy.round().astype(int), 0, SRC); return s.water[i[:, 1], i[:, 0]]

def frame(line, step=STEP):
    d = np.linspace(0, line.length, max(int(np.ceil(line.length/step)), 1)+1); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(d, 0, line.length)))
    t = at(d+2)-at(d-2); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; return d, at(d), t, np.c_[-t[:, 1], t[:, 0]]

def window(S, p, t, n, half, along=1.5):
    """Scan returns in a box across the line -> [(lateral offset, height)] per node."""
    out = []
    for q, u, v, J in zip(p, t, n, S.tree.query_ball_point(p, np.hypot(half, along)) if len(S.P) else [[]]*len(p)):
        P = S.P[J]; w = P[:, :2]-q; k = (np.abs(w@u) <= along) & (np.abs(w@v) <= half); out.append((w[k]@v, P[k, 2]))
    return out

def modes(z):
    """Heights where returns pile up (0.3 m slices): [(height, count)]."""
    z = np.sort(z); out = []
    while len(z) >= 3:
        n = np.searchsorted(z, z+.35)-np.arange(len(z)); i = int(n.argmax())
        if n[i] < 3 or len(out) == 5: break
        m = z[i:i+n[i]]; out.append((float(np.median(m)), int(n[i]))); z = z[(z < m[0]-.4) | (z > m[-1]+.4)]
    return out

def viterbi(C, d, floor, slope=.12, stiff=6., slack=.15, bare=1.4):
    """Cheapest smooth path through the per-node candidate heights; steeper than `slope` costs `stiff` a metre."""
    states = [np.array([m for m, c in cs if m > g-.6] + [g]) for cs, g in zip(C, floor)]
    unary = [np.r_[[1-min(c, 15)/15 for m, c in cs if m > g-.6], bare] for cs, g in zip(C, floor)]
    cost, back = unary[0], []
    for k in range(1, len(C)):
        dz = np.abs(states[k][None, :]-states[k-1][:, None]); ds = d[k]-d[k-1]; T = cost[:, None]+dz*.6+stiff*np.maximum(dz-slope*ds-slack, 0)
        back.append(T.argmin(0)); cost = T.min(0)+unary[k]
    j = int(cost.argmin()); path = [j]
    for b in back[::-1]: j = int(b[j]); path.append(j)
    path = path[::-1]; return np.array([s[j] for s, j in zip(states, path)]), np.array([j < len(s)-1 for s, j in zip(states, path)])

def track_height(C, d, p, gz):
    """The same for a guideway: it climbs 6 % at most, so station roofs and trains are not taken for it, nor the street below; where nothing was scanned (beyond the margin, under a roof) it goes straight on."""
    k = np.flatnonzero(((p > -MARGIN+3) & (p < SRC+MARGIN-3)).all(1)); z, s = np.full(len(d), np.nan), np.zeros(len(d), bool)
    for r in np.split(k, np.flatnonzero(np.diff(k) > 1)+1):                         # a line that leaves the tile and comes back is two lines
        if len(r) < 3: continue
        c_ = [C[i] for i in r]; have = np.array([bool(c) for c in c_])
        if not have.any(): continue
        whole = np.mean([any(q[0] > g+5 for q in c) for c, g in zip(c_, gz[r]) if c]) > .8; up = [[q for q in c if q[0] > g+2.5 and q[1] >= 5] or c for c, g in zip(c_, gz[r])] if whole else c_      # raised all along: the street seen past its edge is not it
        v = np.interp(d[r], d[r][have], [max(c, key=lambda q: q[1])[0] for c in up if c]); long = median_filter(v, min(2*int(110/max(d[1]-d[0], .1))+1, len(v)), mode='nearest')
        near = [[q for q in c if abs(q[0]-l) < (3.5 if whole else 2.5)] for c, l in zip(up, long)]
        z[r], seen = viterbi([(c or [(float(l), 3)])+([(float(l), 2)] if all(abs(l-m) > .3 for m, _ in c) else []) for c, l in zip(near, long)], d[r], gz[r], .06, 25., .03, 2.6 if whole else 1.4); s[r] = seen & have
    ok = np.isfinite(z)
    return (np.interp(d, d[ok], z[ok]), s) if ok.any() else (gz.copy(), s)

def road_height(C, d, p, gz):
    """viterbi for a mapped road bridge, as far as the scan reaches: beyond it there is only the bare ground, which would pull the whole deck down (Commissioner Street 494995,5459127); there it goes on level. The street seen past the deck's edge counts for less than the deck itself."""
    k = np.flatnonzero(((p > -MARGIN+3) & (p < SRC+MARGIN-3)).all(1)); z, s = np.full(len(d), np.nan), np.zeros(len(d), bool)
    C = [[(h, c if c == top[1] or h > top[0]-2.5 else 15*c/max(top[1], 15)) for h, c in cs] if (top := max(cs, key=lambda q: q[1], default=None)) else cs for cs in C]
    for r in np.split(k, np.flatnonzero(np.diff(k) > 1)+1):
        if len(r) > 2: z[r], s[r] = viterbi([C[i] for i in r], d[r], gz[r])
    ok = np.isfinite(z); return (np.interp(d, d[ok], z[ok]), s) if ok.any() else (gz.copy(), s)

def steady(d, z, seen, most=.055):
    """A guideway never climbs a metre or two at more than 9 %: beyond such a step lies a roof, a train or the street below, as far as `most` does not lead there from the longest even stretch. It goes straight on over that. -> z, seen, what was passed over"""
    k = 5; gone = np.zeros(len(d), bool)
    if len(d) < 4*k: return z, seen, gone
    step = np.zeros(len(d), bool)
    for i in np.flatnonzero(np.abs(z[k:]-z[:-k]) > .09*(d[k:]-d[:-k])+.8): step[i+1:i+k] = True
    run = [r for r in np.split(np.arange(len(d)), np.flatnonzero(np.diff(step.astype(int)) != 0)+1) if not step[r[0]]]
    if len(run) < 2: return z, seen, gone
    best = max(range(len(run)), key=lambda i: (seen[run[i]].sum(), len(run[i]))); ok = np.zeros(len(d), bool); ok[run[best]] = True
    for way in (run[best+1:], run[:best][::-1]):
        a = run[best][-1] if way and way[0][0] > run[best][0] else run[best][0]
        for r in way:
            r = r[np.abs(z[r]-z[a]) < most*np.abs(d[r]-d[a])+.5]
            if len(r) > 2: ok[r] = True; a = r[np.abs(r-a).argmax()]
    q = np.flatnonzero(ok); return np.interp(d, d[q], z[q]), seen & ok, ~ok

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
        out += [(cls, p, True) for p in shapely.get_parts(shapely.difference(m, S.own)) if p.length > 3]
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

def open_end(q, done, road=None):
    """Height of the deck in the air that ends at q (and on the line `road`), where no other deck goes on; or None. Not further out than the tile knows its ground."""
    D = [o for o in done if o['cls'] not in ('rail', *FOOT)]
    for o in D:
        for e in (0, -1):
            if o['ends'][e] != 'open' or o['z'][e]-o['gz'][e] < 2.5: continue
            c = shapely.get_coordinates(o['line'])[e]
            if (c > -60).all() and (c < SRC+60).all() and np.hypot(*(c-q)) < o['width']/2+4 and (road is None or road.distance(Point(c)) < 1.5) and not any(x is not o and x['line'].distance(Point(c)) < 1. for x in D): return float(o['z'][e])

def comes_up(C, d, e, z, most=30.):
    """A road whose end e (0 or -1) comes to the open end of a deck, z high, is there as high as that deck: what lies far above or below is something else (the guideway hides the ramp at Lougheed Highway 502244,5456446)."""
    k = e % len(d); I = np.flatnonzero(np.abs(d-d[k]) < most); L = [[c for c in C[i] if abs(c[0]-z) < 2+.1*abs(d[i]-d[k])] for i in I]; h = np.array([max(l, key=lambda c: c[1])[0] if l else z if i == k else np.nan for i, l in zip(I, L)]); ok = np.isfinite(h); C = list(C)
    for i, l, v in zip(I, L, np.interp(d[I], d[I][ok], h[ok])): C[i] = l or [(float(v), 3)]          # where nothing is seen: straight on between what is
    return C

def landing(low, e):
    """Of the nodes above the ground those from end e (0 or -1) on to where the road first comes down."""
    v = low[::-1] if e else low; return np.sort(v[np.cumprod(np.r_[True, np.abs(np.diff(v)) == 1]).astype(bool)])

def unmapped(S, taken, own, done):
    """Stretches of mapped road where the scan shows a flat, road-wide surface well above ground that comes down to the ground at one end at least.
    taken: the decks there are and what lies near them. own: those decks alone; done: the decks as made so far. A road that comes to the open end of one of them is looked at from there, however short; a stretch that is still in the air where `taken` ends goes on to the deck itself (Willingdon Avenue had a hole of 14 m there)."""
    r = S.ground[~S.ground['class'].isin(FOOT)]; out = []; road = [o['line'].buffer(o['width']/2+2) for o in done if o['cls'] != 'rail']; road = shapely.union_all(road) if road else shapely.Polygon()
    for cls in ('rail', 'road'):
        g = r[r['class'].eq('rail') == (cls == 'rail')]
        S_ = []
        for full, c in strokes(g.geometry.values, g['class'].values):          # the longest piece, and each that comes to the open end of a deck, under a guideway too
            line = max(shapely.get_parts(shapely.difference(full, taken)), key=lambda x: x.length, default=full); S_.append((full, line, c, None))
            S_ += [(full, x, c, (e, z)) for x in shapely.get_parts(shapely.difference(full, road)) if c != 'rail' and x.geom_type == 'LineString' and not x.is_empty for e in (0, -1) if (z := open_end(shapely.get_coordinates(x)[e], done, full)) is not None]
        for full, line, c, met in S_:
            cls = c
            if line.geom_type != 'LineString' or line.length < (20 if met is None else 8): continue
            d, p, t, n = frame(line, 3.); gz = S.terrain(p); w = 2.5 if cls == 'rail' else 3.5
            W = window(S, p, t, n, w); C = []
            for off, z in W:
                c = []
                for m, k in modes(z):
                    if np.histogram(off[np.abs(z-m) < .3], 8, (-w, w))[0].astype(bool).mean() > (.7 if met is None else .4): c.append((m, k))          # half hidden by what is above it
                C.append(c)
            C, few = (C, 5) if met is None else (comes_up(C, d, *met), 3)
            z, seen = track_height(C, d, p, gz) if cls == 'rail' else viterbi(C, d, gz); high = seen & (z-gz > 2.5) & ~shapely.contains_xy(S.fp, p[:, 0], p[:, 1])
            if high.sum() < few: continue
            # walk out from each high run while the surface is continuous; it must reach the ground
            ok = np.r_[np.abs(np.diff(z)) < .12*np.diff(d)+.25, False]; k = 0
            while k < len(d):
                j = k
                while j < len(d)-1 and ok[j]: j += 1
                seg = slice(k, j+1)
                if high[seg].sum() >= few and (met is None or (j == len(d)-1 if met[0] else k == 0)) and min(z[k]-gz[k], z[j]-gz[j]) < .7:
                    low = np.flatnonzero(z[seg]-gz[seg] > .4)+k; low = low if met is None else landing(low, met[0]); a, b = max(low[0]-1, 0), min(low[-1]+1, len(d)-1)
                    if met and (high[low].sum() < few or not shapely.intersects(shapely.box(0, 0, SRC, SRC), shapely.ops.substring(line, d[a], d[b]))): break          # what lies outside the tile altogether is its neighbour's, who knows the ground there
                    out.append((cls, reach(shapely.ops.substring(line, d[a], d[b]), a == 0 and z[a]-gz[a] > 1, b == len(d)-1 and z[b]-gz[b] > 1, full, own), False, met))
                k = j+1
    return out

def reach(piece, first, last, full, own, most=30.):
    """A piece of the line `full`, lengthened at its first or last end to where the decks `own` begin, if that is near."""
    if not (first or last) or full.geom_type != 'LineString' or full.is_ring: return piece
    g = next((g for g in shapely.get_parts(shapely.difference(full, own)) if g.geom_type == 'LineString' and g.distance(piece.interpolate(.5, True)) < .01), None)
    if g is None: return piece
    at = lambda c: full.project(Point(c)); a, b, u, v = at(piece.coords[0]), at(piece.coords[-1]), at(g.coords[0]), at(g.coords[-1])
    if first and .5 < a-u < most and own.distance(Point(g.coords[0])) < 1: a = u
    if last and .5 < v-b < most and own.distance(Point(g.coords[-1])) < 1: b = v
    return shapely.ops.substring(full, a, b) if a < b else piece

def hidden(d, z, seen, gz, most=60.):
    """Where a ramp crosses overhead the scan sees only the ramp: a deck in the air that leaps up and comes back down within `most` metres goes straight on under it (Arthur Laing). -> z, seen, what was passed over"""
    z, seen, gone, i = z.copy(), seen.copy(), np.zeros(len(d), bool), 1
    while i < len(d)-1:
        j = next((j for j in range(i+1, len(d)) if d[j]-d[i-1] < most and z[j-1]-z[j] > 2.5 and abs(z[j]-z[i-1]) < .1*(d[j]-d[i-1])+.5), 0) if z[i]-z[i-1] > 2.5 and z[i-1]-gz[i-1] > 2.5 and seen[i-1] else 0
        if j and seen[j] and z[j]-gz[j] > 2.5: z[i:j] = np.interp(d[i:j], [d[i-1], d[j]], [z[i-1], z[j]]); seen[i:j] = False; gone[i:j] = True; i = j
        i += 1
    return z, seen, gone

def fit(S, cls, line, marked, done, met=None):
    """-> deck record, or None where a building already draws it."""
    d, p, t, n = frame(line)
    covered = shapely.contains_xy(S.fp, p[:, 0], p[:, 1])
    if covered.mean() > .6 and cls != 'rail': return None              # a guideway runs through its stations, under their roofs
    gz = S.terrain(p); W0 = WIDTH[cls]; enclosed = shapely.intersection(line, S.indoor).length > .4*line.length
    half = min(W0/2, 3.5); W = window(S, p, t, n, half if not enclosed else 2.)
    C = [modes(z) for _, z in W]
    # what passes under a longer bridge does not lie on it: Anderson Street at Granville Island stood 26 m up in the air
    over = [] if cls == 'rail' or cls in FOOT else [o for o in done if o['cls'] != 'rail' and o['line'].length > 2*line.length and o['line'].distance(line) < o['width']/2+2 and min(o['line'].distance(Point(q)) for q in (p[0], p[-1])) > 1.]
    for o in over:
        q = shapely.points(p); h = np.interp(shapely.line_locate_point(o['line'], q), o['d'], o['z']); away = shapely.distance(q, o['line']); near = away < o['width']/2+3
        if sum(any(c[0] > v+2.5 and c[1] >= 15 for c in cs) for cs, v in zip(C, np.where(away < o['width']/2, h, np.inf))) >= 5: continue          # it crosses over that bridge, not under it (the ramp over Arthur Laing)
        for k, way in ((0, 1), (len(p)-1, -1)):          # a ramp that leaves one of two decks side by side does not pass under the other (Highway 91A 503774,5449406)
            q = Point(p[k]); i = k
            if any(j is not o and j['cls'] != 'rail' and j['line'].distance(q) < 1. and abs(np.interp(j['line'].project(q), j['d'], j['z'])-h[k]) < 2 for j in done):
                while 0 <= i < len(p) and near[i]: near[i] = False; i += way
        C = [[c for c in cs if not (k and abs(c[0]-v) < 1.6 and v-g > 5)] for cs, k, v, g in zip(C, near, h, gz)]
    if met: C = comes_up(C, d, *met)
    z, seen = track_height(C, d, p, gz) if cls == 'rail' else road_height(C, d, p, gz) if marked and cls not in FOOT else viterbi(C, d, gz)
    z, seen, gone = (steady(d, z, seen) if marked else (z, seen, np.zeros(len(d), bool))) if cls == 'rail' else hidden(d, z, seen, gz)
    # ends: join a deck already fitted, else the ground if the scan says the deck comes down to it
    pins, ends = {}, []
    for k, inner in ((0, min(2, len(d)-1)), (len(d)-1, max(len(d)-3, 0))):
        q = Point(p[k]); joint = [o for o in done if o['line'].distance(q) < 1. and not (cls == 'rail' and marked and seen[k] and abs(np.interp(o['line'].project(q), o['d'], o['z'])-z[k]) > 5 and d[-1] > 30) and (marked or not seen[k] or abs(np.interp(o['line'].project(q), o['d'], o['z'])-z[k]) < 2)]          # what only crosses there on another level is no joint
        near = z[min(k, inner):max(k, inner)+1][seen[min(k, inner):max(k, inner)+1]]
        if joint: o = joint[0]; pins[k] = float(np.interp(o['line'].project(q), o['d'], o['z'])); ends.append('joint')
        elif covered[k] and cls != 'rail': ends.append('building')
        elif cls == 'rail' and not len(near): ends.append('open')                # past the scan: goes on as it is
        elif not S.wet(p[k:k+1])[0] and (not len(near) or np.median(near)-gz[k] < 1.5) and not enclosed: pins[k] = float(gz[k])+.03; ends.append('ground')
        else: ends.append('open')
    if cls == 'rail' and marked and ends == ['joint', 'joint'] and d[-1] < 130:                          # a crossover between two tracks: no roof or train over it counts
        bar = np.interp(d, [0, d[-1]], [pins[0], pins[len(d)-1]]); off_ = np.abs(z-bar) > 1.2; z, seen, gone = np.where(off_, bar, z), seen & ~off_, gone | off_
    target, weight = z.copy(), np.zeros(len(d)); metro = cls == 'rail' and line.within(S.metro)
    for k, (off, zz) in enumerate(W):
        a = np.abs(zz-z[k]) < .3; low = zz[(zz > z[k]-.8) & (zz < z[k]-.3)]
        if seen[k] and a.sum() >= 3: target[k] = np.median(zz[a]); weight[k] = min(a.sum(), 20)/10
        if weight[k] and metro and len(low) > max(.4*a.sum(), 5) and np.ptp(np.percentile(low, (20, 80))) < .2: target[k] = np.median(low)          # the mapped line often lies nearer to the walk, half a metre over the track: where both are seen, the track is the lower one
    weight[gone] = .05
    for b in BEDS if metro and marked else ():
        h = np.array(b)-[S.e0, S.n0, 0]; q = shapely.points(h[:, :2])
        if shapely.distance(q, line).max() < 2: at = shapely.line_locate_point(line, q); i = at.argsort(); k = (d >= at.min()) & (d <= at.max()); target[k], weight[k], seen[k] = np.interp(d[k], at[i], h[i, 2]), 4., True
    if (weight > 0).sum() < 2:                                  # nothing seen: straight between the ends
        a, b = pins.get(0, pins.get(len(d)-1, gz[0]+.03) if cls == 'rail' else gz[0]+.03), pins.get(len(d)-1, pins.get(0, gz[-1]+.03) if cls == 'rail' else gz[-1]+.03); target, weight = np.interp(d, [0, d[-1]], [a, b]), np.ones(len(d))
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

def ashore(S, o, most=14):
    """The mapped end of a bridge often lies some metres before its abutment: the deck stopped in the air and the road had a hole, 8 m deep at worst.
    -> the deck's line, straight on at each such end to where the ground is as high as the deck; None if there is none."""
    c = shapely.get_coordinates(o['line']); d = np.arange(1., most+1); more = False
    for k in (0, -1):
        if o['ends'][k] != 'open' or o['z'][k]-o['gz'][k] < .5: continue
        t = o['t'][k]*(1 if k else -1); e = c[k]+t*d[:, None]; off = np.abs(S.terrain(e+o['n'][k]*((o['p'][k]-c[k])@o['n'][k]))-o['z'][k]); up = np.flatnonzero(off < max(.3, off.min()+.01))          # a road that falls away again never comes quite as high
        if off.min() < .7 and (c[k] > 0).all() and (c[k] < SRC).all(): c = np.r_[c, [c[k]+t*(d[up[0]]+1)]] if k else np.r_[[c[k]+t*(d[up[0]]+1)], c]; more = True
    return shapely.LineString(c) if more else None

def side_by_side(S, D):
    """Tracks beside each other on one structure lie at one height. Where the scan gave one of them a roof, a train or the street below, it takes its neighbour's height, all along the stretch where they are apart:
    if it lies on the ground and the neighbour does not, if it was hardly seen and the neighbour was, or if most of the others agree with it."""
    R = [o for o in D if o['cls'] == 'rail' and o['marked'] and len(o['d']) > 3]; new = []
    if len(R) < 2: return
    m = S.marked[S.marked['class'].eq('rail')]; tree = shapely.STRtree(m.geometry.values); level = [m.lv.to_numpy()[tree.nearest(shapely.points(o['p']))] for o in R]
    for o, lv in zip(R, level):
        n = len(o['d']); Z, G, seen, apart = (np.full((len(R), n), np.nan) for _ in range(4)); z = o['z'].copy(); moved = np.zeros(n, bool)
        for j, b in enumerate(R):
            if b is o or b['d'][-1] < min(100, .7*o['d'][-1]): continue                          # a crossover has nothing to say to the line it leaves
            d, k = cKDTree(b['p']).query(o['p'], distance_upper_bound=12.); q = np.flatnonzero(np.isfinite(d) & (d > (.2 if b['d'][-1] > 2*o['d'][-1] else 2.4))); q = q[(np.abs((o['t'][q]*b['t'][k[q]]).sum(1)) > .97) & (level[j][k[q]] == lv[q])]; Z[j, q], G[j, q], seen[j, q], apart[j, q] = b['z'][k[q]], b['gz'][k[q]], b['seen'][k[q]], d[q]
        for j in sorted(np.flatnonzero(np.isfinite(Z).any(1)), key=lambda j: np.isfinite(Z[j]).sum()):          # who runs beside it the longest has the last word
            q = np.flatnonzero((np.abs(Z[j]-o['z']) > .5) & (apart[j] < 7))
            for r in np.split(q, np.flatnonzero(np.diff(q) > 4)+1):
                if len(r) < 4 or np.abs(Z[j, r]-o['z'][r]).max() < 1: continue
                up = np.median(Z[j, r]-G[j, r]) > 2.2; low = np.mean((o['z'][r]-o['gz'][r] < 2.2) & (Z[j, r]-G[j, r] > 3)) > .6; blind = seen[j, r].mean()-o['seen'][r].mean() > .4; many = np.median((np.abs(Z[:, r]-Z[j, r]) < .8).sum(0)-(np.abs(Z[:, r]-o['z'][r]) < .8).sum(0)) > 1 and np.ptp(Z[j, r]-o['z'][r]) < 1.2
                if up and (low or blind or many): z[r] = Z[j, r]; moved[r] = True
        if not moved.any(): continue
        off = z-o['z']; d = o['d']
        for k, side in [(k, -1) for k in np.flatnonzero(np.diff(moved.astype(int)) > 0)+1]+[(k, 1) for k in np.flatnonzero(np.diff(moved.astype(int)) < 0)]:          # past the ends it comes back to its own height at 4 %
            w = (~moved) & ((d-d[k])*side > 0); ease = off[k]*np.maximum(1-np.abs(d-d[k])*.04/max(abs(off[k]), 1e-6), 0); off[w] = np.where(np.abs(ease[w]) > np.abs(off[w]), ease[w], off[w])
        new.append((o, o['z']+off, moved))
    for o, z, moved in new: o['z'] = np.maximum(smooth(z, np.ones(len(z)), {}), o['gz']+.03); o['moved'] = moved

def decks(S):
    done = []
    for c in chains(S):
        o = fit(S, *c, done)
        if o is None: continue
        if c[0] != 'rail' and c[0] not in FOOT and (line := ashore(S, o)) is not None: o = fit(S, c[0], line, c[2], done) or o
        if o['cls'] in FOOT and any(shapely.intersection(o['line'], m['line'].buffer(m['width']/2+3)).length > .7*o['line'].length for m in done if m['cls'] not in FOOT): continue   # it is that deck's sidewalk
        done.append(o)
    taken = shapely.union_all([o['line'].buffer(o['width']/2+2) for o in done]) if done else shapely.Polygon()
    own = shapely.union_all([o['line'].buffer(o['width']/2+2, cap_style='flat') for o in done]) if done else taken
    for *c, met in unmapped(S, taken, own, done):
        if any(shapely.intersection(c[1], m['line'].buffer(m['width'], cap_style='flat')).length > .5*c[1].length for m in done if not (met and m['cls'] == 'rail')): continue
        if o := fit(S, *c, done, met): done.append(o)
    own = [o['line'] for o in done if not o['marked']]
    if own:                                                     # the road a raised deck was found along is the deck, not a road under it
        g = S.ground[~S.ground['class'].isin(FOOT)]; rest = shapely.difference(g.geometry.values, shapely.union_all(own).buffer(4))
        S.below = shapely.union_all(shapely.buffer(rest, g['class'].map(WIDTH).to_numpy(float)/2))
    for _ in range(2): side_by_side(S, done)
    return done
