"""Overhead wires: python -m pipeline.wires.pack 490500_5458500
Trolleybus contact and span wires (routes from OSM, heights from standards), utility poles with power and telephone lines.
Writes viewer/public/tiles/wires/SRC.bin and wires.json. Run after pipeline.furniture.pack (its poles are the anchors)."""
import sys, json, time, numpy as np, geopandas as gpd, shapely
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.spatial import cKDTree
from shapely import LineString, Point
from pipeline.common.grid import WORK, OUT, SRC, SLICE, ORIGIN, parse, world
from pipeline.streets.pack import Ground, vectors, surfaces, parts, U
from pipeline.furniture.pack import outward

CONTACT, SPAN, HANGER, POWER, PHONE, DROP = range(6)
WOOD, TRAFO, STEEL = range(3)
SCALE, HIGH, GAUGE = .025, 5.5, .3          # quantum; contact wire above the road; half the distance between the two wires
unit = lambda v: v/max(np.hypot(*v), 1e-9)
right = lambda t: np.array([t[1], -t[0]])
turn = lambda a, b: np.degrees(np.arccos(np.clip(a@b, -1, 1)))
rnd = lambda xy, m: int(xy[0]*7.3+xy[1]*13.7) % m          # the same choice every run

class Tile:
    def __init__(s, src):
        s.e0, s.n0 = parse(src); s.load, r = vectors(src); _, s.closed, s.walk = surfaces(s.load, r); s.G = Ground(src)
        fp = gpd.read_file(WORK/'slice/fp.gpkg') if src == SLICE else s.load('city_building_footprints_2015')
        s.fp = fp.geometry.values; s.fpt = shapely.STRtree(s.fp); s.core = shapely.buffer(s.fp, -.15); s.coret = shapely.STRtree(s.core)
        shapely.prepare(s.closed); shapely.prepare(s.walk)
        s.strips, s.poles, s.stats = [], [], {}
    def count(s, k, n=1): s.stats[k] = s.stats.get(k, 0)+n
    def inside(s, p): return s.e0 <= p[0] < s.e0+SRC and s.n0 <= p[1] < s.n0+SRC
    def ground(s, xy): return s.G(np.atleast_2d(xy))
    def base(s, p): return float(s.ground(p)[0]+.15*shapely.contains_xy(s.walk, *p))
    def hits(s, a, b): return len(s.coret.query(LineString([a, b]), predicate='intersects')) > 0
    def built(s, p): return len(s.fpt.query(Point(p), predicate='within')) > 0
    def road(s, p): return bool(shapely.dwithin(s.closed, Point(p), .1))
    def strip(s, type_, P):
        """One polyline of (e, n, height)."""
        s.strips.append((type_, np.asarray(P, float)))
    def pole(s, kind, p, h, yaw, y=None): s.poles.append((kind, p[0], p[1], s.base(p) if y is None else y, h, yaw))

# ---------------------------------------------------------------- trolley routes
def chains(t):
    """Directed travel paths: each way in every direction buses run on it, joined straight on, else round the corner."""
    g = t.load('osm_detail'); g = g[g.kind == 'trolley_wire']
    E = []
    for line, tags in zip(g.geometry, g.tags):
        j = json.loads(tags); c = shapely.get_coordinates(line); one = j.get('oneway')
        fw, bw = j.get('trolley_wire:forward'), j.get('trolley_wire:backward'); v = j.get('trolley_wire')
        dirs = [1] if v == 'forward' or (fw == 'yes' and bw != 'yes') or one == 'yes' else [-1] if v == 'backward' or (bw == 'yes' and fw != 'yes') or one == '-1' else [1, -1]
        for d in dirs: E.append((c if d > 0 else c[::-1], one in ('yes', '-1')))
    head = lambda c: unit(c[min(1, len(c)-1)]-c[0]); tail = lambda c: unit(c[-1]-c[-2])
    starts = cKDTree(np.array([c[0] for c, _ in E])); nxt, taken = {}, set()
    for lo, hi in ((0, 35), (35, 135)):              # straight on first, then turns
        cand = []
        for i, (c, _) in enumerate(E):
            for k in starts.query_ball_point(c[-1], 1.5 if lo else 4):
                a = turn(tail(c), head(E[k][0]))
                if k != i and lo <= a < hi: cand.append((a, i, k))
        for a, i, k in sorted(cand):
            if i not in nxt and k not in taken: nxt[i] = k; taken.add(k)
    seen, out = set(), []
    for i in [*[i for i in range(len(E)) if i not in taken], *range(len(E))]:
        path = []
        while i is not None and i not in seen: seen.add(i); path.append(E[i]); i = nxt.get(i)
        if path: out.append(path)
    return out

def runs(path):
    """Split a chain where it turns a corner; each run is (coords, one-way flag per segment)."""
    out = [[path[0][0][0]]]; one = [[]]
    for c, o in path:
        for q in c[1:]:
            a = out[-1]
            if np.hypot(*(q-a[-1])) < .05: continue
            if len(a) > 1 and turn(unit(a[-1]-a[-2]), unit(q-a[-1])) > 35: out.append([a[-1]]); one.append([])
            out[-1].append(q); one[-1].append(o)
    return [(np.array(a), np.array(o)) for a, o in zip(out, one) if o]

def section(t, coords, step=2.):
    """Every 2 m along a centre line: point, tangent, and the drawn carriageway's true centre offset and half width."""
    line = LineString(coords); L = line.length; s = np.arange(0, L, step).tolist()+[L]; s = np.array(s)
    at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(d, 0, L)))
    p = at(s); tan = np.array([unit(v) for v in at(s+4)-at(s-4)]); n = np.c_[-tan[:, 1], tan[:, 0]]   # left normal
    cut = shapely.intersection(shapely.linestrings(np.stack([p-n*18, p+n*18], 1)), t.closed)
    lo, hi = np.full(len(s), np.nan), np.full(len(s), np.nan)
    for k, c in enumerate(cut):
        for q in parts(c):
            v = (shapely.get_coordinates(q)-p[k])@n[k]
            if v.min() <= 2 and v.max() >= -2: lo[k], hi[k] = v.min(), v.max()
    W = hi-lo; typ = np.nanmedian(W) if np.isfinite(W).any() else 11.
    ok = (W > 6) & (W < min(typ*1.1+.5, 30))                  # junctions are wider than the street: interpolate across them
    if ok.sum() < 2: return s, p, tan, n, np.zeros(len(s)), np.full(len(s), 5.5), ok
    smooth = lambda a: uniform_filter1d(median_filter(np.interp(s, s[ok], a[ok]), 17, mode='nearest'), 15, mode='nearest')
    return s, p, tan, n, smooth((hi+lo)/2), smooth(W)/2, ok

def lanes(t, path):
    """The line a bus's wires follow along a whole chain, about 3.6 m in from the right kerb, and the street runs it came from."""
    pieces, secs = [], []
    for coords, one in runs(path):
        if len(coords) < 2 or LineString(coords).length < 1: continue
        s, p, tan, n, c, half, ok = section(t, coords)
        oneway = np.interp(s, np.linspace(0, s[-1], len(one)), one.astype(float)) > .5
        off = np.where(oneway, np.maximum(half-3.6, 0), np.maximum(half-3.6, 1.6))
        off = uniform_filter1d(off, 11, mode='nearest')
        pieces.append(p+n*(c-off)[:, None]); secs.append((s, p, tan, n, c, half, ok))
    if not pieces: return None, secs
    out = pieces[0]
    for q in pieces[1:]:                                             # round the corner with a curve
        a, b = unit(out[-1]-out[-4 if len(out) > 3 else 0]), unit(q[min(3, len(q)-1)]-q[0])
        cross = a[0]*b[1]-a[1]*b[0]
        if abs(cross) < .3: out = np.r_[out, q]; continue
        d = q[0]-out[-1]; X = out[-1]+a*((d[0]*b[1]-d[1]*b[0])/cross)   # where the two lane lines meet
        T = 11.
        A = out[(out-X)@a < -T]; B = q[(q-X)@b > T]
        P0, P2 = X-a*T, X+b*T; u = np.linspace(0, 1, 13)[:, None]
        out = np.r_[A, (1-u)**2*P0+2*u*(1-u)*X+u**2*P2, B]
    keep = np.r_[True, np.hypot(*np.diff(out, axis=0).T) > .5]
    return out[keep], secs

def tidy(xy):
    """Drop points that double back, then ease any corner still sharper than 20 degrees."""
    xy = shapely.get_coordinates(shapely.segmentize(shapely.simplify(LineString(xy), .05), 2.5))
    for _ in range(60):
        d = np.diff(xy, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        bad = np.flatnonzero((d[1:]*d[:-1]).sum(1) < np.cos(np.radians(20)))+1
        if not len(bad): break
        bad = np.unique(np.clip(np.r_[bad-1, bad, bad+1], 1, len(xy)-2)); xy[bad] = (xy[bad-1]+2*xy[bad]+xy[bad+1])/4
    return shapely.get_coordinates(shapely.segmentize(shapely.simplify(LineString(xy), .04), 4.))

def furniture_poles():
    h = json.loads((OUT/'furniture/furniture.json').read_text())
    d = np.fromfile(OUT/'furniture'/h['file'], np.dtype({'names': [f[0] for f in h['fields']], 'formats': [f[1] for f in h['fields']], 'offsets': [f[2] for f in h['fields']], 'itemsize': h['stride']}))
    d = d[np.isin(d['kind'], [h['units']['kind'].index(k) for k in ('lamp', 'post', 'signal')])]
    x, z = (h['origin'][i]+h['scale']*d[k].astype(float) for i, k in ((0, 'x'), (2, 'z')))
    return np.c_[x+ORIGIN[0], ORIGIN[1]-z], d['height']*h['units']['height']

def trolley(t):
    P, H = furniture_poles(); kd = cKDTree(P); own = []             # own: steel poles we add
    L = []
    for path in chains(t):
        xy, secs = lanes(t, path)
        if xy is not None and len(xy) > 1: L.append((tidy(xy), secs))
    # contact wires, two per direction
    wires = []
    for xy, _ in L:
        d = np.diff(xy, axis=0); d /= np.hypot(*d.T)[:, None]
        m = np.r_[d[:1], d[:-1]+d[1:], d[-1:]]; m /= np.hypot(*m.T)[:, None]
        for side in (-GAUGE, GAUGE):
            q = xy+np.c_[m[:, 1], -m[:, 0]]*side; wires.append(q)
            y = t.ground(q)+HIGH
            keep = np.array([t.inside(p) and not t.built(p) for p in q])
            for run in np.split(np.arange(len(q)), np.flatnonzero(np.diff(keep))+1):
                if keep[run[0]] and len(run) > 1: t.strip(CONTACT, np.c_[q[run], y[run]])
    segs = np.concatenate([np.stack([w[:-1], w[1:]], 1) for w in wires]); geo = shapely.linestrings(segs); wt = shapely.STRtree(geo)
    done = []                                                        # (station, tangent)

    def anchor(c, tan, side, kerb):
        """(point, absolute height, kind) on one side of the road: a standing pole, a wall at the sidewalk, or a new pole."""
        out = right(tan)*side; best = None
        for i in kd.query_ball_point(c+out*(kerb+3), 9):
            v = P[i]-c; lat, along = v@out, abs(v@tan)
            if kerb-.3 < lat < kerb+7 and along < 8 and H[i] >= 6.2 and (best is None or along < best[0]) and not t.hits(c, P[i]): best = (along, P[i], min(max(H[i]-.5, 6.5), 8.))
        if best: return best[1], t.base(best[1])+best[2], 'pole'
        for q, h in own:
            if abs((q-c)@tan) < 6 and kerb-.3 < (q-c)@out < kerb+7 and not t.hits(c, q): return q, h, 'shared'
        ray = LineString([c, c+out*(kerb+6.5)])
        near = [x for i in t.fpt.query(ray, predicate='intersects') for x in shapely.get_coordinates(shapely.intersection(ray, t.fp[i].boundary))]
        if near:
            q = min(near, key=lambda x: (x-c)@out)
            if (q-c)@out > kerb-.5: return q, t.base(q-out*.3)+7., 'wall'
        for lat in (kerb+.7, kerb+1.6):
            for al in (0, -3, 3):
                q = c+out*lat+tan*al
                if not t.road(q) and not t.built(q) and not t.hits(c, q): return q, t.base(q)+7.3, 'new'

    def station(c, tan, half, centre_off):
        n = right(tan); mid = c - n*centre_off        # centre_off is along the left normal
        mid = c + np.array([-tan[1], tan[0]])*centre_off
        cross = LineString([mid-n*(half-.2), mid+n*(half-.2)])
        hit = wt.query(cross, predicate='intersects'); pts = []
        for i in hit:
            d = unit(segs[i, 1]-segs[i, 0])
            if abs(d@tan) < .7: continue
            q = shapely.intersection(cross, geo[i])
            if q.geom_type == 'Point': pts.append(np.array(q.coords[0]))
        pts = sorted(pts, key=lambda q: q@n)
        pts = [q for i, q in enumerate(pts) if not i or np.hypot(*(q-pts[i-1])) > .15]
        if not pts or not t.inside(mid): return False
        ends = []
        for side in (-1, 1):
            a = anchor(mid, tan, side, half)
            if a is None: t.count('stations_without_anchor'); return False
            ends.append(a)
        for q, h, kind in ends:
            t.count('anchor_'+kind)
            if kind == 'new': own.append((q, h)); t.pole(STEEL, q, h-t.base(q)+.4, 0)
        (a, ha, _), (b, hb, _) = ends
        tops = [(q[0], q[1], t.ground(q)[0]+HIGH+.42) for q in pts]
        line = [(a[0], a[1], ha)]+tops+[(b[0], b[1], hb)]
        full = [line[0]]
        for u, v in zip(line[:-1], line[1:]):                        # sag
            d = np.hypot(v[0]-u[0], v[1]-u[1])
            if d > 2.5: full.append(((u[0]+v[0])/2, (u[1]+v[1])/2, (u[2]+v[2])/2-min(.012*d, .18)))
            full.append(v)
        t.strip(SPAN, full)
        for q in tops: t.strip(HANGER, [q, (q[0], q[1], q[2]-.42)])
        t.count('spans'); return True

    def poles_near(mid, tan, half):
        """How well the standing poles suit a span here: 1 per side for a pole dead abreast, less the further along."""
        n = right(tan); got = 0
        for side in (-1, 1):
            c = mid+n*side*(half+3)
            got += max([1-abs((P[i]-mid)@tan)/9 for i in kd.query_ball_point(c, 7) if abs((P[i]-mid)@tan) < 8 and half-.3 < (P[i]-mid)@(n*side) < half+7 and H[i] >= 6.2], default=0)
        return got

    secs = sorted([sec for _, ss in L for sec in ss], key=lambda x: -x[0][-1])
    for s, p, tan, n, c, half, ok in secs:
        mids = p+n*c[:, None]
        good = np.array([poles_near(m, u, h)+(2.5 if o else 0) for m, u, h, o in zip(mids, tan, half, ok)])
        def used(k): return any(abs((mids[k]-q)@tan[k]) < 20 and abs((mids[k]-q)@right(tan[k])) < 9 and abs(u@tan[k]) > .8 for q, u in done)
        last = -30.
        while True:
            win = np.flatnonzero((s >= last+24) & (s <= last+35)) if last > -30 else np.flatnonzero(s <= 10)
            if not len(win):
                if last+24 >= s[-1]: break
                last += 5; continue
            covered = [k for k in win if used(k)]
            if covered: last = s[covered[-1]]; continue
            order = sorted(win, key=lambda k: (-good[k], abs(s[k]-last-30)))
            for k in order:
                if station(p[k], tan[k], half[k], c[k]): done.append((mids[k], tan[k])); last = s[k]; break
            else: last = s[win[-1]]
    t.stats['trolley_km_of_contact_wire'] = round(sum(np.linalg.norm(np.diff(w, axis=0), axis=1).sum() for w in wires)/1000, 1)

# ---------------------------------------------------------------- utility poles and lines
def sag(a, b, depth, k=8):
    u = np.linspace(0, 1, k+1)[:, None]; P = a+(b-a)*u; P[:, 2] -= (4*u*(1-u))[:, 0]*depth
    return P

def utility(t):
    g = t.load('osm_detail'); raw = g[g.kind.isin(['power=pole', 'man_made=utility_pole'])]
    F, _ = furniture_poles(); fkd = cKDTree(F)
    pts = []
    for q in shapely.get_coordinates(raw.geometry):
        if t.inside(q) and all(np.hypot(*(q-p)) > 1.5 for p in pts): pts.append(q)
    mapped = len(pts); lines = list(g[g.kind == 'power=minor_line'].geometry)
    for l in lines:                                                  # a line vertex far from every pole gets one
        for q in shapely.get_coordinates(l):
            if t.inside(q) and not t.built(q) and all(np.hypot(*(q-p)) > 25 for p in pts): pts.append(q)
    P = np.array(pts); shared = np.zeros(len(P), bool)
    for i, q in enumerate(P):                                        # out of buildings and carriageway; use a drawn pole if one is there
        d, k = fkd.query(q)
        if d < 1: P[i] = F[k]; shared[i] = True; continue
        for _ in range(3):
            for j in t.fpt.query(Point(q), predicate='dwithin', distance=1.15):   # the crossarm clears the wall
                on = shapely.get_coordinates(shapely.shortest_line(Point(q), t.fp[j].boundary))[1]
                q = on+unit(on-q if shapely.contains_xy(t.fp[j], *q) else q-on)*1.2
            if t.road(q): q = outward(q[None], t.closed.buffer(.45, quad_segs=4))[0]; t.count('utility_poles_moved_off_road')
        P[i] = q
    kd = cKDTree(P); edges = set(); deg = np.zeros(len(P), int)
    def join(a, b, how):
        if a == b or (min(a, b), max(a, b)) in edges: return
        side = right(unit(P[b]-P[a]))
        if any(t.hits(P[a]+side*k, P[b]+side*k) for k in (-.97, 0, .97)): t.count('spans_dropped_for_buildings'); return
        edges.add((min(a, b), max(a, b))); deg[a] += 1; deg[b] += 1; t.count(how)
    onl = np.zeros(len(P), bool)
    for l in lines:
        near = [(l.project(Point(P[i])), i) for i in range(len(P)) if l.distance(Point(P[i])) < 3]
        near.sort(); onl[[i for _, i in near]] = True
        for (sa, a), (sb, b) in zip(near[:-1], near[1:]):
            if sb-sa < 65: join(a, b, 'lines_along_mapped')
    lane = t.load('city_lanes').geometry.values; lt = shapely.STRtree(lane)
    def along_lane(a, b):
        u = unit(P[b]-P[a])
        for i in lt.query_nearest(Point((P[a]+P[b])/2), max_distance=9):
            c = shapely.get_coordinates(lane[i]); return abs(unit(c[-1]-c[0])@u) > .93
        return False
    cand = sorted((np.hypot(*(P[a]-P[b])), a, b) for a, b in kd.query_pairs(55))
    nb = lambda a: [y if x == a else x for x, y in edges if a in (x, y)]
    for d, a, b in cand:                                             # the rest: nearest neighbours in the same lane, nearly straight on
        if (onl[a] and onl[b]) or deg[a] >= 2 or deg[b] >= 2 or d < 4 or not along_lane(a, b): continue
        if any(turn(unit(P[a]-P[o]), unit(P[b]-P[a])) > 30 for o in nb(a)) or any(turn(unit(P[b]-P[o]), unit(P[a]-P[b])) > 30 for o in nb(b)): continue
        join(a, b, 'lines_joined_by_lane')
    h = np.array([11+rnd(q, 21)/10 for q in P])
    y = np.array([t.base(q) for q in P])
    direction = [np.zeros(2) for _ in P]
    for a, b in edges:
        u = unit(P[b]-P[a]); u = u if u[0] > 0 or (u[0] == 0 and u[1] > 0) else -u
        direction[a] = direction[a]+u; direction[b] = direction[b]+u
    for i, q in enumerate(P):
        u = unit(direction[i]) if direction[i].any() else np.array([1., 0])
        direction[i] = u; yaw = np.degrees(np.arctan2(u[0], u[1])) % 360
        if not shared[i]:
            t.pole(WOOD, q, h[i], yaw, y[i])
            if deg[i] and rnd(q, 4) == 1: t.pole(TRAFO, q, h[i], yaw, y[i]); t.count('transformers')
    top = lambda i, lat, drop: np.r_[P[i]+right(direction[i])*lat, y[i]+h[i]-drop]
    for a, b in sorted(edges):
        span = np.hypot(*(P[b]-P[a])); flip = 1 if direction[a]@direction[b] >= 0 else -1
        for lat, up in ((-.95, -.08), (0, -.3), (.95, -.08)):        # power, on the insulators
            t.strip(POWER, sag(top(a, lat, up), top(b, lat*flip, up), .015*span))
        for lat, drop in ((.2, 1.8), (-.2, 2.15), (.2, 2.4))[:2+rnd(P[a], 2)]:
            t.strip(PHONE, sag(top(a, lat, drop), top(b, lat*flip, drop), .017*span))
    for i, q in enumerate(P):                                        # service drops to the nearest wall
        if not deg[i] or rnd(q, 5) > 2: continue
        walls = sorted((t.fp[j].distance(Point(q)), j) for j in t.fpt.query(Point(q), predicate='dwithin', distance=18))
        for d, j in walls:
            if d < 3: continue
            on = shapely.get_coordinates(shapely.shortest_line(Point(q), t.fp[j].boundary))[1]
            if t.hits(q, on+unit(q-on)*.4): continue
            start = np.r_[q, y[i]+h[i]-2.6]; end = np.r_[on, t.base(on+unit(q-on)*.4)+min(3.5+d*.15, 5.5)]
            t.strip(DROP, sag(start, end, .02*d, 4)); t.count('service_drops'); break
    t.stats.update(utility_poles_mapped=mapped, utility_poles_added_on_lines=len(P)-mapped, utility_poles_drawn_by_furniture=int(shared.sum()))

# ---------------------------------------------------------------- output
def write(t, src):
    out = OUT/'wires'; out.mkdir(parents=True, exist_ok=True)
    origin = np.array([t.e0-60-ORIGIN[0], -10., -(t.n0+SRC+60-ORIGIN[1])])
    q = lambda e, n, h: np.clip(np.round((np.stack(world(e, n, h), -1)-origin)/SCALE), 0, 65535)
    V = np.zeros(sum(len(p) for _, p in t.strips), np.dtype([('p', '<u2', 3), ('type', 'u1'), ('next', 'u1')])); k = 0
    for type_, p in t.strips:
        r = V[k:k+len(p)]; r['p'] = q(*p.T); r['type'] = type_; r['next'] = 1; r['next'][-1] = 0; k += len(p)
    Q = np.zeros(len(t.poles), np.dtype([('p', '<u2', 3), ('kind', 'u1'), ('yaw', 'u1'), ('h', 'u1'), ('pad', 'u1')]))
    for r, (kind, e, n, y, h, yaw) in zip(Q, t.poles): r['p'] = q(e, n, y); r['kind'] = kind; r['yaw'] = round(yaw/360*256) % 256; r['h'] = min(round(h*10), 255)
    (out/f'{src}.bin').write_bytes(V.tobytes()+Q.tobytes())
    f = out/'wires.json'; j = json.loads(f.read_text()) if f.exists() else dict(tiles={})
    j['tiles'][src] = dict(origin=origin.tolist(), scale=SCALE, vertices=len(V), poles=len(Q))
    f.write_text(json.dumps(j))
    return (out/f'{src}.bin').stat().st_size

def run(src):
    start = time.time(); t = Tile(src); trolley(t); utility(t); size = write(t, src)
    print(src, t.stats, 'segments', sum(len(p)-1 for _, p in t.strips), 'poles', len(t.poles), f'{size/1e6:.2f} MB in {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
