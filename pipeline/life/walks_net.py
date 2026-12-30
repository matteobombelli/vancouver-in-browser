"""For pipeline.life.walks: the lines people walk along, before anything that stands about is looked at.
raw(src) -> Net for the tile and MARGIN m round it: the map's footways, sidewalks where only the drawn pavement shows one (its middle), the grass beside streets without pavement,
crossings from kerb to kerb (kind CROSSING) where one may cross (legal()), all joined where they meet. Nobody walks along a roadway or a back lane. Kept in data/work/life/walks/raw, because a tile needs those of its west and south neighbours too (gates in walks.py)."""
import fcntl, os, pickle, numpy as np, pandas as pd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import find_objects, label
from scipy.spatial import cKDTree
from skimage.graph import MCP_Geometric
from skimage.morphology import skeletonize
from pipeline.common.footprints import footprints
from pipeline.common.grid import OUT, SRC, WORK, leaves, parse
from pipeline.common.ground import Ground
from pipeline.life.painted import painted
from pipeline.life.walks_ground import HERE, maps, pieces
from pipeline.streets.ways import U, area, centre_lines, ease, flag, junctions, minus, of, parts, polygons
SIDEWALK, PATH, TRAIL, CROSSING, SQUARE, STAIRS, SEAWALL, LAWN, PIER, PLATFORM, EDGE, BRIDGE = range(12)          # EDGE: beside a street without pavement, on the grass behind the kerb; BRIDGE: up on a deck (walks_decks.py). Both are written as SIDEWALK
MARGIN, BACK, VERGE, CORNER, WIDE, TRACK, RAIL = 40, .01, 1.15, 19., 16., 4.5, 2.5                                               # a crossing ends at the kerb's edge: people wait behind it, on the sidewalk's last metre. VERGE: how far behind the kerb one walks on grass; CORNER, WIDE: how far from the middle of a junction, and over how broad a street, people cross where nothing is painted; TRACK: no such grass between a street and a railway so close to it; RAIL: nobody walks along nearer to the middle of a track
CODE = dict(sidewalk=SIDEWALK, crossing=SIDEWALK, path=PATH, walkway=PATH, gravel=PATH, bike=PATH, plaza=SQUARE, board=PATH, trail=TRAIL, steps=STAIRS)
unit = lambda v: v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
lines_of = lambda g: [p for p in parts(g) if p.geom_type == 'LineString' and p.length > .02]
sub = lambda g, a, b: shapely.ops.substring(g, a, b)

class Site:
    """What the ground is, once."""
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); s.W = W = of(src); s.load, s.r = maps(src); s.box = shapely.box(s.e0, s.n0, s.e0+SRC, s.n0+SRC); s.wide = s.box.buffer(MARGIN, join_style='mitre')
        s.streets = centre_lines(s.r); s.hard = pieces([W.paved, W.apron, W.side, W.path, W.gravel, W.trail, W.board, W.plaza, *[g.buffer(w) for g, w in W.steps]]); s.road = pieces(W.closed); s.raised = pieces([W.walk, W.apron])
        f = footprints(src).geometry.values; s.house = pieces(f[shapely.intersects(f, s.wide)]); w = s.load('osm_water').geometry.values; b = s.box.buffer(200, join_style='mitre'); s.water = pieces(U([shapely.intersection(shapely.make_valid(g), b) for g in w if g.geom_type.endswith('Polygon') and shapely.intersects(g, b)]))          # not the whole sea
        s.rail = tracks(s.load, s.box.buffer(100, join_style='mitre'))
        for k in ('hard', 'road', 'house', 'water', 'raised', 'rail'): setattr(s, k+'_', shapely.STRtree(getattr(s, k)))
    def on(s, what, g, much=.05):
        """How many metres of each line lie on it."""
        g = np.asarray(g, object); P = getattr(s, what); i, j = getattr(s, what+'_').query(g, predicate='intersects'); return np.bincount(i, shapely.length(shapely.intersection(g[i], P[j])), len(g)) if len(g) else np.zeros(0)

def tracks(load, box):
    """The tracks on the ground, those that pipeline/bridges/decks.py draws. The city's list still has some that are gone: not where the map has an abandoned one, or a path (the Arbutus Greenway)."""
    r = load('osm_rail'); lv = pd.to_numeric(r.level, errors='coerce').fillna(0); on = ~flag(r, 'is_tunnel') & (lv >= 0) & r['class'].isin(['standard_gauge', 'subway']); gone = flag(r, 'is_abandoned'); o = load('osm_roads'); o = o.geometry.values[o['class'].isin(['cycleway', 'footway', 'path'])]
    city = minus(load('city_railways').geometry.values, U([*shapely.buffer(r.geometry.values[on & ~gone], 3), *shapely.buffer(r.geometry.values[gone], 6), *shapely.buffer(o, 4)])); return np.array(lines_of(shapely.clip_by_rect(np.array([*r.geometry.values[on & ~gone & ~flag(r, 'is_bridge') & (lv == 0)], *parts(city)], object), *box.bounds)), object)
def along(rail, tree, p, t, far):
    """Which points p of ways that go in the direction t lie within `far` of a track that runs the same way."""
    out = np.zeros(len(p), bool); i, j = tree.query(shapely.points(p), predicate='dwithin', distance=far)
    if len(i): x = shapely.line_locate_point(rail[j], shapely.points(p[i])); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(rail[j], np.maximum(x+d, 0))); out[i[np.abs((unit(at(1.)-at(-1.))*t[i]).sum(1)) > .7]] = True
    return out

@lru_cache(2)
def site(src): return Site(src)

@lru_cache(2)
def sea(src):
    """The open water in and close round the tile, in small pieces: sea, bays, rivers and lakes, no garden ponds."""
    e0, n0 = parse(src); w = site(src).load('osm_water'); w = w[w.geom_type.isin(['Polygon', 'MultiPolygon']) & (w.area > 2500) & (w['class'] != 'swimming_pool')]
    return np.array([q for q in pieces(shapely.intersection(shapely.make_valid(w.geometry.values), shapely.box(e0-80, n0-80, e0+SRC+80, n0+SRC+80))) if q.area > .5], object)

class Local:
    """A big area g, asked about at spots: cut out once for every `size` m, with `room` m more on all sides."""
    def __init__(s, g, size=120., room=60.): s.g, s.size, s.room, s.kept = g, size, room, {}
    def at(s, c, far=0.):
        """What of it lies round c, whole for at least room-far m."""
        k = tuple(np.floor(np.asarray(c)/s.size).astype(int).tolist())
        if k not in s.kept: x, y = k[0]*s.size, k[1]*s.size; s.kept[k] = shapely.make_valid(shapely.clip_by_rect(s.g, x-s.room, y-s.room, x+s.size+s.room, y+s.size+s.room))
        return s.kept[k]

def legal(s, g):
    """Which lines from kerb to kerb are crossings: those on painted stripes (every signal has them), and the plain corners of small streets: square over a street without lane lines, right beside a junction."""
    if not len(g): return np.zeros(0, bool)
    g = np.asarray(g, object); P = painted(s.src); X = shapely.buffer(np.array(P['cross'], object), .7); L = shapely.length(g); on = np.zeros(len(g)); i, j = shapely.STRtree(X).query(g, predicate='intersects') if len(X) else np.zeros((2, 0), int); np.maximum.at(on, i, shapely.length(shapely.intersection(g[i], X[j]))); ok = on > .75*L
    S = np.array([p['g'] for p in P['lines']], object); m = shapely.line_interpolate_point(g, .5, normalized=True)
    if not len(S): return ok
    k, l = shapely.STRtree(S).query_nearest(m, max_distance=14, all_matches=False); small = np.array([p['quiet'] and not len(p['at']) and p['cls'] not in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary') for p in P['lines']]); a = shapely.line_locate_point(S[l], m[k]); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(S[l], np.maximum(d, 0))); t = unit(at(a+1)-at(a-1)); c = np.stack([shapely.get_coordinates(shapely.get_point(g, n)) for n in (0, -1)], 1); v = unit(c[:, 1]-c[:, 0])[k]
    J = np.array([q.coords[0] for q, _, _ in junctions(s.streets)]).reshape(-1, 2); mk = shapely.get_coordinates(m[k]); near = np.array([np.hypot(*(J-p).T).min(initial=99.) for p in mk]); ok[k[small[l] & (np.abs((t*v).sum(1)) < .3) & (L[k] < WIDE) & (near < CORNER)]] = True; return ok
def split(s, g, kind):
    """Lines cut where they go over a carriageway: (line, kind) with CROSSING from kerb to kerb, where one may cross."""
    g = np.asarray(g, object); out = []; W = s.W.closed; hit = np.zeros(len(g), bool); hit[s.road_.query(g, predicate='intersects')[0]] = True; axes = np.array([l.g for l in s.streets], object); T = shapely.STRtree(axes); shapely.prepare(W); B = W.boundary; shapely.prepare(B)
    for q, k, h in zip(g, kind, hit):
        if not h: out.append((q, k)); continue
        spans = []
        for p in lines_of(shapely.intersection(q, W)):
            c = shapely.get_coordinates(p)[[0, -1]]; a, b = sorted(q.project(shapely.Point(v)) for v in c); m = p.interpolate(.5, normalized=True); i = T.query_nearest(m, max_distance=25)
            if b-a < 2.5 or not len(i): continue
            l = s.streets[i[0]]; t = l.at([l.g.project(m)])[1][0]; v = unit(c[1]-c[0]); along = abs(t@v)
            if along > .8: continue                                  # it runs along in the road: the thread will move it onto the pavement
            spans.append([a, b])
        spans.sort(); joined = []
        for a, b in spans:                                            # an island narrower than 1 m is none
            if joined and a-joined[-1][1] < 1.: joined[-1][1] = b
            else: joined.append([a, b])
        at = 0.
        for a, b in joined:
            c = shapely.get_coordinates(sub(q, a, b)); head = tail = None; L = q.length
            if a < .02: head = kerb(c[0], c[0]-c[1], B, W)
            if b > L-.02: tail = kerb(c[-1], c[-1]-c[-2], B, W)
            a, b = max(a-BACK, 0), min(b+BACK, L); c = shapely.get_coordinates(sub(q, a, b)); c = np.vstack([v for v in (head, c, tail) if v is not None])
            if a-at > .3: out.append((sub(q, at, a), k))
            if len(c) > 1 and not ((head is not None or tail is not None) and b-a < 4): out.append((shapely.LineString(c[[0, -1]]), CROSSING))      # (a stub from a corner that the map has out in the road is none)
            at = b
        if q.length-at > .3: out.append((sub(q, at, q.length), k) if joined else (q, k))
    x = np.array([k == CROSSING for _, k in out], bool); x[x] = ~legal(s, [q for q, k in out if k == CROSSING]); return [o for o, bad in zip(out, x) if not bad]
def straight(g):
    """Cut where it turns by more than 40 degrees within 2 m: crossings that meet at a corner drawn in the road."""
    c = shapely.get_coordinates(g); d = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; at = [0.]
    for x in d[1:-1]:
        if x-at[-1] < 2 or d[-1]-x < 2: continue
        a, b, m = (shapely.get_coordinates(g.interpolate(v))[0] for v in (x-1.5, x+1.5, x))
        if unit(m-a)@unit(b-m) < .77: at.append(x)
    return [g] if len(at) == 1 else [sub(g, a, b) for a, b in zip(at, [*at[1:], g.length])]
def kerb(p, v, B, W):
    """A line that ends in the road goes straight on to the kerb. -> the point behind it, or None"""
    if not shapely.contains_xy(W, *p) or shapely.distance(B, shapely.Point(p)) < .05: return None
    v = unit(v); x = shapely.intersection(shapely.LineString([p, p+v*14]), B); d = min([shapely.distance(shapely.Point(p), q) for q in parts(x)] or [99]); return None if d > 13.5 else (p+v*(d+BACK))[None]

def middle(on):
    """skeletonize, piece by piece: the same lines in a fraction of the time, most of the tile is empty."""
    lab, _ = label(on, np.ones((3, 3))); out = np.zeros_like(on)
    for k, w in enumerate(find_objects(lab)): out[w] |= skeletonize(lab[w] == k+1)
    return out
def skeleton(s, known):
    """The middle of the pavement that no mapped footway accounts for."""
    M = minus(s.W.paved, U(shapely.buffer(known, 4.5, quad_segs=2))); M = [p for p in polygons(M.buffer(-.45).buffer(.45)) if p.area > 18]; step = .25
    if not M: return []
    T = from_origin(s.e0-60, s.n0+SRC+60, step, step); N = int((SRC+120)/step); on = middle(rasterize(M, (N, N), transform=T, dtype='u1') > 0); i, j = np.nonzero(on); num = np.full((N+2, N+2), -1); num[i+1, j+1] = np.arange(len(i)); P = np.c_[s.e0-60+(j+.5)*step, s.n0+SRC+60-(i+.5)*step]; E = []
    side = lambda a, b: num[i+1+a, j+1+b]
    for a, b in ((0, 1), (1, 0)): q = side(a, b); k = q >= 0; E.append(np.c_[np.flatnonzero(k), q[k]])
    for a, b in ((1, 1), (1, -1)): q = side(a, b); k = (q >= 0) & (side(a, 0) < 0) & (side(0, b) < 0); E.append(np.c_[np.flatnonzero(k), q[k]])
    E = np.concatenate(E); g = lines_of(shapely.line_merge(shapely.multilinestrings(shapely.linestrings(P[E])))); g = prune(np.array(g, object), 5.)
    return [shapely.LineString(ease(shapely.get_coordinates(shapely.simplify(q, .3)), 3., .4)) for q in g]
def between(s, g, reach=5.):
    """Does the line run between two carriageways? A narrow strip with one on a single side is a sidewalk."""
    x = np.arange(min(.5, g.length/2), g.length, 3.); p, a, b = (shapely.get_coordinates(shapely.line_interpolate_point(g, np.clip(x+d, 0, g.length))) for d in (0, -.3, .3)); t = unit(b-a); n = np.c_[-t[:, 1], t[:, 0]]*reach
    left, right = (np.isin(np.arange(len(p)), s.road_.query(shapely.linestrings(np.stack([p, p+n*k], 1)), predicate='intersects')[0]) for k in (1, -1)); return (left & right).mean() > .5
def ends(g):
    """-> node of the first and last point of each line, the nodes' places, how many ends meet there"""
    c = np.round(np.concatenate([shapely.get_coordinates(shapely.get_point(g, 0)), shapely.get_coordinates(shapely.get_point(g, -1))]), 2); u, inv = np.unique(c, axis=0, return_inverse=True); inv = inv.ravel(); return inv.reshape(2, -1).T, u, np.bincount(inv)
def blind(g, kind, wide):
    """Joints where a way ends, or where only crossings meet; one of the lines at each joint; ends(g)"""
    e, u, n = ends(g); m = np.bincount(e[kind != CROSSING].ravel(), minlength=len(u)); own = np.zeros(len(u), int); own[e.ravel()] = np.repeat(np.arange(len(g)), 2); return np.flatnonzero(((n == 1) | (m == 0)) & shapely.contains_xy(wide, *u.T)), own, e, u
def prune(g, least, keep=lambda u: np.zeros(len(u), bool), kind=None):
    """Without the blind ends shorter than `least`."""
    for _ in range(4):
        if not len(g): break
        e, u, n = ends(g); free = (n == 1) & ~keep(u); k = free[e].any(1) & (shapely.length(g) < least) & (e[:, 0] != e[:, 1])
        if kind is not None: k &= kind != CROSSING
        if not k.any(): break
        whole = free[e].all(1); k &= ~whole | (shapely.length(g) < 3)
        if not k.any(): break
        g = g[~k]; kind = kind[~k] if kind is not None else None
        m = [np.array(lines_of(shapely.line_merge(shapely.multilinestrings(list(g)))), object)] if kind is None else None
        if m: g = m[0]
    return g if kind is None else (g, kind)

def edges(s, have):
    """Streets that have no sidewalk on either side: beside them on the grass, VERGE behind the kerb and round the corners with it, where that is not too steep. None beside a motorway or trunk road. have: the ways there are; grass may lie between them and the kerb."""
    hard = s.hard_; T = shapely.STRtree(have); all_ = s.box.buffer(60, join_style='mitre'); B = s.W.closed; Q, bare_ = [], []          # as far as the ground is known here
    for l in s.streets:
        d = np.arange(0, l.L, 4.); p, t, n = l.at(d); side = {}; inn = shapely.contains_xy(all_, *p.T); near = shapely.make_valid(shapely.clip_by_rect(B, *p.min(0)-16, *p.max(0)+16)); Q.append(p)
        if l.cls in ('motorway', 'trunk') or l.L < 15: bare_.append(np.zeros(len(p), bool)); continue
        for k in (1, -1):
            x = shapely.intersection(shapely.linestrings(np.stack([p, p+n*k*14], 1)), near); w = np.array([max([shapely.length(q) for q in parts(v) if q.distance(shapely.Point(a)) < .05] or [0.]) for v, a in zip(x, p)]); q = p+n*k*(w+1.2)[:, None]
            bare = np.ones(len(p), bool); bare[hard.query(shapely.points(q), predicate='dwithin', distance=1.2)[0]] = False; bare[T.query(shapely.linestrings(np.stack([p+n*k*w[:, None], p+n*k*(w+9)[:, None]], 1)), predicate='intersects')[0]] = False
            for run in np.split(np.arange(len(p)), np.flatnonzero(np.diff(bare.astype(int)))+1): bare[run] |= len(run) < 8 and inn[max(run[0]-1, 0)] and inn[min(run[-1]+1, len(p)-1)]          # the paved way into a yard is no sidewalk; what the end of the known ground cuts may be one
            side[k] = w, bare
        bare_.append(inn & side[1][1] & side[-1][1] & (side[1][0] > 1.8) & (side[1][0] < 13))
    if not Q or not np.concatenate(bare_).any(): return []
    Q, bare_ = np.concatenate(Q), np.concatenate(bare_); D = cKDTree(Q); G = Ground(s.src); out = []; inner = s.box.buffer(52, join_style='mitre')
    block = lambda h: 2*(a := shapely.Polygon(h).area)/h.length > 7 and a > 700          # no island, no median
    for ring in [r for p in polygons(shapely.buffer(U([B, s.W.shoulder]), VERGE, quad_segs=4)) for r in (p.exterior, *filter(block, p.interiors))]:
        m = max(int(ring.length/2), 4); p = shapely.get_coordinates(shapely.line_interpolate_point(ring, np.linspace(0, ring.length, m+1)[:-1])); far, j = D.query(p); ok = bare_[j] & (far < 16)
        if not ok.any(): continue
        t = unit(np.roll(p, -1, 0)-np.roll(p, 1, 0)); n = np.c_[-t[:, 1], t[:, 0]]; first = int(np.flatnonzero(~ok)[0]) if not ok.all() else 0; p, n, ok = (np.roll(v, -first, 0) for v in (p, n, ok))          # so that no stretch runs over the ring's seam
        for run in np.split(np.arange(m), np.flatnonzero(np.diff(ok.astype(int)))+1): ok[run] |= len(run) < 13 and run[0] > 0 and run[-1] < m-1 and not len(hard.query(shapely.points(p[run]), predicate='dwithin', distance=.8)[0])          # round a corner, where the street's width says nothing
        ok &= shapely.contains_xy(inner, *p.T); steep = np.abs(G(p+n*.8)-G(p-n*.8)) > .7; ok &= ~steep          # nobody walks across a bank
        ok &= ~along(s.rail, s.rail_, p, t, TRACK)          # nor between a street and the railway close along it
        for run in np.split(np.arange(m), np.flatnonzero(np.diff(ok.astype(int)))+1):
            if ok[run[0]] and len(run) > 6: out.append(shapely.simplify(shapely.LineString(np.vstack([p[run], p[:1]]) if len(run) == m else p[run]), .12))
    return out

def crossings(s, have, walk):
    """Where two streets meet and the map has no crossing: from kerb to kerb beside the corner, if there is pavement or a way over the grass (walk) on both sides. And on every crosswalk that is painted."""
    out = []; foot = shapely.STRtree(walk); behind = lambda x, v, far=.8: all(len(s.raised_.query(q, predicate='dwithin', distance=far)) or len(foot.query(q, predicate='dwithin', distance=1.6)) for q in shapely.points([x[0]-v, x[1]+v])); W = s.W.closed; shapely.prepare(W)
    for q in painted(s.src)['cross']:
        c = shapely.get_coordinates(shapely.minimum_rotated_rectangle(q))[:4]; a, b = (c[0]+c[1])/2, (c[2]+c[3])/2; a, b = (a, b) if np.hypot(*(a-b)) > np.hypot(*(c[1]-c[0])) else ((c[1]+c[2])/2, (c[3]+c[0])/2); v = unit(b-a); x = [p for p in lines_of(shapely.intersection(shapely.LineString([a-v*2, b+v*2]), W)) if p.distance(q.centroid) < 1.5]
        if len(x) != 1 or x[0].length < 3: continue
        x = shapely.get_coordinates(x[0])[[0, -1]]; g = shapely.LineString([x[0]-v*BACK, x[1]+v*BACK])
        if not any(o.distance(g.centroid) < 1.6 and abs(v@unit(np.subtract(o.coords[-1], o.coords[0]))) > .8 for o in have) and behind(x, v, 1.6): out.append(g)
    have = np.array([*have, *out], object); out_ = out; out = []; J = junctions(s.streets); L = Local(s.W.closed); old = shapely.STRtree(have) if len(have) else None
    for c, i, j in J:
        B = L.at(shapely.get_coordinates(c)[0])
        for a, b in ((i, j), (j, i)):
            l, o = s.streets[a], s.streets[b]; s0 = l.g.project(c); wide = half(o, c, B)
            for sg in (-1, 1):
                d = s0+sg*(wide+2.4)
                if not 1 < d < l.L-1: continue
                p, t, n = (v[0] for v in l.at([d])); q = [v for v in lines_of(shapely.intersection(shapely.LineString([p-n*16, p+n*16]), B)) if v.distance(shapely.Point(p)) < 1.5]
                if not q or not 4 < q[0].length < 24: continue
                x = shapely.get_coordinates(q[0])[[0, -1]]; v = unit(x[1]-x[0]); g = shapely.LineString([x[0]-v*BACK, x[1]+v*BACK])
                same = lambda q: abs(v@unit(np.subtract(q.coords[-1], q.coords[0]))) > .8
                if old is not None and (any(same(have[k]) for k in old.query(g.centroid, predicate='dwithin', distance=9)) or len(old.query(sub(l.g, *sorted((float(np.clip(s0, 0, l.L)), float(np.clip(s0+sg*26, 0, l.L))))), predicate='intersects'))) or any(same(q) and q.distance(g.centroid) < 9 for q in out): continue
                if behind(x, v): out.append(g)
    return [*out_, *[g for g, k in zip(out, legal(s, out)) if k]]
def half(l, c, B):
    """Half the width of street l beside the junction at c."""
    d = l.g.project(c); p, _, n = l.at([d-14, d+14]); x = shapely.intersection(shapely.linestrings(np.stack([p-n*14, p+n*14], 1)), B); w = [v.length for q, a in zip(x, p) for v in parts(q) if v.distance(shapely.Point(a)) < 1.5]; return min(min(w)/2, 11) if w else l.hw

def joined(g, kind, grid=.01):
    """All lines cut where they meet, each piece once; crossings stay whole and are joined at their ends only. The kind of a piece: the map's order."""
    g, kind = np.asarray(g, object), np.asarray(kind); x = kind == CROSSING; c = single(shapely.set_precision(g[x], grid)); g, kind = g[~x], kind[~x]
    if not len(g): return c, np.full(len(c), CROSSING)
    u = np.array(lines_of(shapely.union_all(shapely.set_precision(g, grid), grid_size=grid)), object); m = shapely.line_interpolate_point(u, .5, normalized=True); i, j = shapely.STRtree(g).query(m, predicate='dwithin', distance=.03); rank = np.where(kind == EDGE, 2, 1)
    o = np.lexsort([rank[j], i]); i, j = i[o], j[o]; first = np.r_[True, np.diff(i) > 0] if len(i) else np.zeros(0, bool); k = np.zeros(len(u), int); k[i[first]] = kind[j[first]]; return heal(np.concatenate([u, c]), np.r_[k, np.full(len(c), CROSSING)])
def single(c):
    """Crossings without those that nearly repeat another."""
    if not len(c): return c
    p = np.stack([shapely.get_coordinates(shapely.get_point(c, 0)), shapely.get_coordinates(shapely.get_point(c, -1))], 1); i, j = shapely.STRtree(c).query(c, predicate='dwithin', distance=2.); k = i < j; i, j = i[k], j[k]; d = lambda a, b: np.hypot(*(a-b).T)
    same = np.minimum(np.maximum(d(p[i, 0], p[j, 0]), d(p[i, 1], p[j, 1])), np.maximum(d(p[i, 0], p[j, 1]), d(p[i, 1], p[j, 0]))) < 2.2; gone = np.zeros(len(c), bool)
    for a, b in zip(i[same], j[same]):
        if not gone[a]: gone[b] = True
    return c[~gone]
def heal(g, kind):
    """An end that lies on another line, but for a centimetre, cuts it."""
    e, u, n = ends(g); a, b = shapely.STRtree(shapely.points(u)).query(shapely.points(u), predicate='dwithin', distance=.04); to = np.arange(len(u)); np.minimum.at(to, a, b); to = to[to]; g = np.array(g, object)
    for k in np.flatnonzero((to[e] != e).any(1)): c = shapely.get_coordinates(g[k]); c[0], c[-1] = u[to[e[k, 0]]], u[to[e[k, 1]]]; g[k] = shapely.LineString(c)
    k = shapely.length(g) > .02; g, kind = g[k], np.asarray(kind)[k]; e, u, n = ends(g); own = np.zeros(len(u), int); own[e.ravel()] = np.repeat(np.arange(len(g)), 2); loose = np.flatnonzero(n == 1); i, j = shapely.STRtree(g).query(shapely.points(u[loose]), predicate='dwithin', distance=.04); at = {}
    for a, b in zip(loose[i], j):
        if own[a] != b and kind[b] not in (CROSSING, BRIDGE): at.setdefault(int(b), []).append(u[a])
    if not at: return g, kind
    out, K = [q for i, q in enumerate(g) if i not in at], [k for i, k in enumerate(kind) if i not in at]
    for b, P in at.items():
        q = g[b]; cut = sorted((q.project(shapely.Point(p)), *p) for p in P); last, start = 0., shapely.get_coordinates(q)[:1]
        for d, x, y in [*cut, (q.length, *q.coords[-1])]:
            if d-last < .02: start = np.array([[x, y]]); continue
            c = shapely.get_coordinates(sub(q, last, d)); c[0], c[-1] = start[0], (x, y); out.append(shapely.LineString(c)); K.append(kind[b]); last, start = d, np.array([[x, y]])
    return np.array(out, object), np.array(K)

def tie(s, g, kind, far=9.):
    """Blind ends that stop short of another way get the missing piece, if one can walk there. -> more lines, kinds"""
    loose, own, e, u = blind(g, kind, s.wide)
    if not len(loose): return [], []
    P = shapely.points(u[loose]); i, j = shapely.STRtree(g).query(P, predicate='dwithin', distance=far); self_ = (own[loose[i]] == j) | (kind[j] == CROSSING); i, j = i[~self_], j[~self_]; q = shapely.shortest_line(P[i], g[j]); L = shapely.length(q); mine = own[loose[i]]
    other = np.where(e[mine, 0] == loose[i], 1, -2); a = shapely.get_coordinates(P[i]); b = np.array([shapely.get_coordinates(shapely.line_interpolate_point(x, 2. if y == 1 else -2.))[0] for x, y in zip(g[mine], other)]).reshape(-1, 2); ahead = unit(a-b)
    v = shapely.get_coordinates(q).reshape(-1, 2, 2); v = unit(v[:, 1]-v[:, 0]); turn = np.where(L > .3, (v*ahead).sum(1), 1)
    road, hard = s.on('road', q), np.maximum(s.on('hard', q), s.on('raised', q)); house = s.on('house', q); wet = s.on('water', q); edge = (kind[mine] == EDGE) | (kind[j] == EDGE)
    ok = ~(np.isin(np.arange(len(q)), s.rail_.query(q, predicate='intersects')[0]) & (hard < .6*L)) & (house < .1) & (wet < .3) & (road < .7) & (turn > -.5) & (edge | (hard > .6*L-.5) | (L < 4))
    cost = L*(1.4-.4*turn); cost[~ok] = np.inf; o = np.lexsort([cost, i]); i, q, cost, mine, L = i[o], q[o], cost[o], mine[o], L[o]; f = np.r_[True, np.diff(i) > 0] & np.isfinite(cost) & (L > .005) if len(i) else np.zeros(0, bool)
    return list(q[f]), list(np.where(kind[mine[f]] == CROSSING, SIDEWALK, kind[mine[f]]))

def route(s, g, kind, far=32., step=.5):
    """What is still blind goes on over open ground (the grass at a street corner, a forecourt) to the nearest way, round whatever is built and never over a road. -> more lines, kinds"""
    loose, own, e, u = blind(g, kind, s.wide); n = ends(g)[2]; loose = loose[np.isin(kind[own[loose]], (SIDEWALK, CROSSING, SQUARE, STAIRS))]
    if not len(loose): return [], []
    M = 90; T = from_origin(s.e0-M, s.n0+SRC+M, step, step); N = int((SRC+2*M)/step); W = s.W; cost = np.full((N, N), 7., 'f4'); put = lambda G, v, **k: cost.__setitem__(rasterize(list(G), (N, N), transform=T, dtype='u1', **k) > 0, v) if len(G) else None
    put(pieces([W.rest, W.lanes, W.service]), 2.); put(shapely.buffer(s.rail, 1.6), -1.); put(s.raised, 1.7); put(s.hard, 1.); put(s.road, -1.); put(s.house, -1., all_touched=True); put(s.water, -1.); way = rasterize([(q if kind[i] != CROSSING else shapely.MultiPoint(shapely.get_coordinates(q)[[0, -1]]), i+1) for i, q in enumerate(g)], (N, N), transform=T, dtype='i4', all_touched=True); out, K = [], []; done = set()
    for v in loose:
        if v in done: continue
        c = ((u[v]-[s.e0-M, s.n0+SRC+M])/[step, -step]).astype(int)[::-1]; r = int(far/step); a = (c-r).clip(0); w = np.s_[a[0]:c[0]+r+1, a[1]:c[1]+r+1]; C = cost[w].copy(); c = c-a; C[tuple(np.clip(c+d, 0, np.array(C.shape)-1) for d in (0,))] = 1; near = np.s_[max(c[0]-1, 0):c[0]+2, max(c[1]-1, 0):c[1]+2]; C[near] = np.maximum(C[near], 1)
        t = way[w].copy(); t[t == own[v]+1] = 0; f = MCP_Geometric(C); D, _ = f.find_costs([tuple(c)]); D = np.where(t > 0, D, np.inf); k = np.unravel_index(D.argmin(), D.shape)
        if not np.isfinite(D[k]) or D[k]*1. > far*1.7/step: continue
        q = np.array(f.traceback(k))+a+.5; q = np.c_[s.e0-M+q[:, 1]*step, s.n0+SRC+M-q[:, 0]*step]; h = g[t[k]-1]; z = shapely.get_coordinates(h.interpolate(h.project(shapely.Point(q[-1])))); L = [x for x in e[t[k]-1] if n[x] == 1 and np.hypot(*(u[x]-q[-1])) < 2]
        if L: z = u[L[:1]]; done.add(L[0])
        q = np.vstack([u[v][None], q[1:-1], z]); q = shapely.simplify(shapely.LineString(q), .5); q = shapely.LineString(ease(shapely.get_coordinates(shapely.segmentize(q, 2.)), 2.5, 1.)) if q.length > 6 else q; out.append(q); K.append(SIDEWALK)
    return out, K

def knot(g, kind, short=1.8, wide=2.7):
    """Joints that lie close together, as at every street corner, become one. A crossing's end stays where it is, with the way up to it."""
    e, u, n = ends(g); L = shapely.length(g); x = kind == CROSSING; stay = np.zeros(len(u), bool); stay[e[x].ravel()] = True; root = np.arange(len(u)); inside = {}
    def find(a):
        while root[a] != a: root[a] = root[root[a]]; a = root[a]
        return a
    for k in np.argsort(L):
        a, b = e[k]
        if L[k] > short: break
        if x[k] or (stay[a] or stay[b]) and L[k] > .5: continue
        a, b = find(a), find(b)
        if a == b: continue
        m = inside.get(a, [a])+inside.get(b, [b])
        if stay[m].sum() > 1 or np.hypot(*np.ptp(u[m], axis=0)) > wide: continue
        root[b] = a; inside[a] = m
    to = np.arange(len(u))
    for m in {id(v): v for r, v in inside.items() if root[r] == r}.values(): m = np.array(m); c = u[m].mean(0); to[m] = m[np.argmin(np.hypot(*(u[m]-c).T)-3*n[m]-100*stay[m])]
    out, K = [], []
    for q, k, l, (a, b) in zip(g, kind, L, e):
        if to[a] == to[b] and a != b and l < 4 and k != CROSSING: continue
        if to[a] != a or to[b] != b:
            c = shapely.get_coordinates(q); r = min(l/3, 1.5); i = np.ones(len(c), bool); i[[0, -1]] = False
            if to[a] != a: i &= np.hypot(*(c-u[a]).T) > r
            if to[b] != b: i &= np.hypot(*(c-u[b]).T) > r
            q = shapely.LineString([u[to[a]], *c[i], u[to[b]]])
        out.append(q); K.append(k)
    return np.array(out, object), np.array(K)
def chains(g, kind, stop=None):
    """Pieces of one kind joined where nothing else meets them."""
    e, u, n = ends(g); fixed = n != 2
    if stop is not None: fixed |= stop(u)
    at = [[] for _ in range(len(u))]
    for k, (a, b) in enumerate(e): at[a].append(k); at[b].append(k)
    for k in np.flatnonzero(~fixed):
        a, b = at[k]
        if a == b or kind[a] != kind[b] or kind[a] == CROSSING: fixed[k] = True
    used = np.zeros(len(g), bool); out, kinds = [], []
    def follow(k, node):
        c = []
        while True:
            used[k] = True; p = shapely.get_coordinates(g[k]); a, b = e[k]
            if a != node: p = p[::-1]; a, b = b, a
            c.append(p if not c else p[1:]); node = b
            if fixed[node]: return np.concatenate(c)
            k = next((x for x in at[node] if not used[x]), None)
            if k is None: return np.concatenate(c)
    for k in np.flatnonzero(fixed[e].any(1)):
        if not used[k]: out.append(follow(k, e[k, 0] if fixed[e[k, 0]] else e[k, 1])); kinds.append(kind[k])
    for k in range(len(g)):
        if not used[k]: out.append(follow(k, e[k, 0])); kinds.append(kind[k])
    return shapely.linestrings(np.concatenate(out), indices=np.repeat(np.arange(len(out)), [len(c) for c in out])), np.array(kinds)

def build(src):
    s = site(src); r = s.r; k = r.kind.to_numpy(); g = r.geometry.values; foot = np.isin(k, [*CODE]) & (k != 'bike'); ride = k == 'bike'; G, K = [], []
    def add(a, c): a = [q for q in a if q is not None and q.length > .05]; G.extend(a); K.extend([c]*len(a) if np.ndim(c) == 0 else c)
    cross = (k == 'crossing') & ~r.subclass.astype(str).eq('cycle_crossing').to_numpy(); add([q for p in (lines_of(shapely.line_merge(U(g[cross]))) if cross.any() else []) for q in straight(p)], SIDEWALK)
    for c in CODE:
        m = (k == c) & (c != 'crossing')
        if c == 'bike':                                               # people walk on a cycle path only where there is nothing better beside it
            m = np.flatnonzero(ride); near = U(shapely.buffer(g[foot], 9, quad_segs=2)); m = m[shapely.length(minus(g[m], near)) > .5*shapely.length(g[m])] if len(m) else m
            # ... and it is no part of the road
            m = m[s.on('road', g[m]) < .5*shapely.length(g[m])] if len(m) else m
        add(lines_of(g[m]), CODE[c])
    known = np.array(G, object); skel = skeleton(s, known) if len(known) else skeleton(s, np.zeros(0, object)); strips = [p for p in polygons(U([s.W.walk, s.W.apron])) if p.length > 50 and 2*p.area/p.length < 6.5 and p.area < 4000]; T = shapely.STRtree(strips); add([q for q in skel if not (len(T.query(q.interpolate(.5, normalized=True), predicate='intersects')) and between(s, q))] if strips else skel, SIDEWALK)          # nobody walks along a median
    q = split(s, np.array(G, object), K) if G else []; G, K = [a for a, _ in q], [b for _, b in q]; add(edges(s, np.array([a for a, b in zip(G, K) if b not in (CROSSING, STAIRS)], object)), EDGE); add(crossings(s, np.array([a for a, b in zip(G, K) if b == CROSSING], object), np.array([a for a, b in zip(G, K) if b == EDGE], object)), CROSSING)
    if not G: return SimpleNamespace(g=np.zeros(0, object), kind=np.zeros(0, int), deck=None)
    G, K = joined(G, K); keep = lambda u: ~shapely.contains_xy(s.wide, *u.T)
    for far, least in ((3., 2.), (9., 4.), (9., 4.)):
        G, K = prune(G, least, keep, K); a, b = tie(s, G, K, far)
        q = split(s, np.array(a, object), b) if a else []
        if q: G, K = joined([*G, *[a for a, _ in q]], [*K, *[b for _, b in q]])
    a, b = route(s, G, K); q = split(s, a, b)
    if q: G, K = joined([*G, *[a for a, _ in q]], [*K, *[b for _, b in q]])
    G, K = prune(G, 6., keep, K); G, K = chains(*knot(G, K)); G, K = chains(*knot(G, K)); hollow = np.array([q.is_closed and len(q.coords) > 2 and abs(shapely.Polygon(q.coords).area) < 1.2*q.length if len(q.coords) > 3 else q.is_closed for q in G]); G, K = G[~hollow], K[~hollow]; from pipeline.life.walks_decks import attach, decks
    D = decks(src); G, K = attach(s, G, K, D); on = shapely.intersects(G, s.wide); f = lambda a: np.concatenate([np.broadcast_to(getattr(o, a), len(o.z)) for o in D]).astype('f4') if D else np.zeros(0, 'f4')
    return SimpleNamespace(g=G[on], kind=K[on], deck=dict(xy=np.concatenate([o.xy for o in D]) if D else np.zeros((0, 2)), id=np.repeat(np.arange(len(D)), [len(o.z) for o in D]), **{a: f(a) for a in ('z', 'right', 'left', 'stairs', 'cross')}))

def once(f, from_, make):
    """What make() gives, kept in f until something of from_ is younger. Of several processes that want it one makes it, the others wait."""
    good = lambda: f.exists() and not any(p.exists() and p.stat().st_mtime > f.stat().st_mtime for p in from_)
    if not good():
        f.parent.mkdir(parents=True, exist_ok=True); (HERE/'lock').mkdir(exist_ok=True)
        with open(HERE/'lock'/f'{f.parent.name}.{f.stem}', 'w') as l:
            fcntl.flock(l, fcntl.LOCK_EX)
            if not good(): out = make(); t = f.with_suffix(f'.{os.getpid()}'); t.write_bytes(pickle.dumps(out)); os.replace(t, f)
    return pickle.loads(f.read_bytes())
drawn = lambda src: [OUT/l/'0'/f'{q}.glb' for q in leaves(src) for l in ('streets', 'terrain', 'bridges', 'shoreworks')]          # what the heights come from
around = lambda src: (lambda e, n: [f'{e+i*SRC}_{n+j*SRC}' for j in (-1, 0, 1) for i in (-1, 0, 1)])(*parse(src))
def raw(src):
    here = Path(__file__).parent; g, k, d = once(HERE/'raw'/f'{src}.pkl', [here/'walks_net.py', here/'walks_decks.py', here/'painted.py', here.parent/'streets/pack.py', WORK/'ways'/f'{src}.parquet', *drawn(src), *[f for q in around(src) if (f := WORK/'G9'/f'{q}.pkl').exists()]], lambda: (lambda n: (shapely.to_wkb(n.g), n.kind, n.deck))(build(src))); return SimpleNamespace(g=shapely.from_wkb(g), kind=k, deck=d)
