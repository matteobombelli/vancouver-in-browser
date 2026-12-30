"""What stands on road bridges, and the lights of the streets under them. Everything goes by the decks as they are drawn (data/work/G9, pipeline/bridges): run bridges.pack --decks for the tiles around first.
rows(src)      the street lights of the tile's bridges: the poles that the scan sees there or a list has (bridges/posts.py), at the edge of the deck. A row with gaps is filled at its own spacing, an empty bridge with what such a road usually has.
               The whole bridge is planned at once, from end to end (spans()), so that all tiles it crosses agree
Decks(src)     where on a deck a thing stands, how high it is there, what is roadway
under(d, t)    lights below decks: a pole that is too tall becomes lower, or a lamp on the deck's underside ('soffit': its y is up there, its height how far it hangs above the ground); a street below without any gets those"""
import pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, WORK, parse
from pipeline.furniture import towns
from pipeline.bridges.decks import FOOT, HALF, WIDTH, frame
from pipeline.bridges.edges import WALL, beside, covered, reach, road as kerbs, runs
STREET = ['trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street']
USUAL = {'motorway': (48, 10.5), 'trunk': (45, 10.5), 'primary': (42, 9.), 'secondary': (42, 9.), 'tertiary': (42, 9.), 'link': (45, 9.)}; QUIET = (38, 7.5)          # m between the lights of a row, their height
SMALL, POST = 6.6, 5.5                   # m: up to here a light is a low post beside the walkway; the lowest usual lamp
LIT = 90                                 # a small street's bridge has lights if the street has some this near to its ends

@lru_cache(12)
def deck_records(t):
    f = WORK/'G9'/f'{t}.pkl'; return [o for o in pickle.loads(f.read_bytes()) if 'side' in o] if f.exists() else []

# ---------------------------------------------------------------- rows of lights
@lru_cache(1)
def spans():
    """All road bridges of the region, whole: the same lines that bridges/decks.py cuts its decks from. -> lines, classes, one-way (1 along the line, -1 against it, 0 no), tree"""
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'level', 'oneway', 'is_bridge', 'is_tunnel', 'is_link', 'is_abandoned', 'geometry']); yes = lambda c: r[c].astype(str).eq('True')
    cls = r['class'].where(~(yes('is_link') & r['class'].isin(list(HALF))), 'link'); lv = pd.to_numeric(r.level, errors='coerce').fillna(0); k = ~yes('is_tunnel') & ~yes('is_abandoned') & cls.isin([c for c in WIDTH if c not in (*FOOT, 'rail')]) & (lv >= 0) & (yes('is_bridge') | (lv > 0)); r, cls = r[k], cls[k].to_numpy(); L, C = [], []
    for c in np.unique(cls): m = shapely.union_all(r.geometry.values[cls == c]); p = [q for q in shapely.get_parts(shapely.line_merge(m) if m.geom_type != 'LineString' else m) if q.length > 12]; L += p; C += [c]*len(p)
    L = np.array(L, object); g = r.geometry.values; T = shapely.STRtree(g); way = []
    for l in L:
        p = l.interpolate(.5, normalized=True); i = T.nearest(p); q = g[i]; s = q.project(p); a, b = (np.array(q.interpolate(np.clip(s+e, 0, q.length)).coords[0]) for e in (-2, 2)); s = l.project(p); u, v = (np.array(l.interpolate(np.clip(s+e, 0, l.length)).coords[0]) for e in (-2, 2)); way.append(int(np.sign((b-a)@(v-u)))*int(r.oneway.iloc[i]))
    return L, C, way, shapely.STRtree(L)

@lru_cache(1)
def lamps_on_land():
    P = [shapely.get_coordinates(shapely.centroid(gpd.read_parquet(WORK/f'vec/{n}.parquet', columns=['geometry']).geometry.values)) for n in ('city_street_lighting_poles', 'towns_lamps')]; return cKDTree(np.concatenate(P))

def whole(line, cls):
    """One bridge from end to end out of the records of the tiles it crosses: stations every 2 m, and the posts on it."""
    d, p, t, n = frame(line); m = len(d); own = np.floor(p/SRC).astype(int)*SRC; N = dict(d=d, at=[None]*m, x={s: np.zeros(m) for s in (1, -1)}, ok={s: np.zeros(m, bool) for s in (1, -1)}, seam={s: np.zeros(m, bool) for s in (1, -1)}, high=np.zeros(m, bool), room=np.zeros(m)); posts = []
    for e0, n0 in np.unique(own, axis=0):
        I = np.flatnonzero((own == (e0, n0)).all(1)); D = deck_records(f'{e0}_{n0}'); c = np.array([e0, n0]); best = np.full(len(I), 2.5); pick = np.full(len(I), -1)
        for j, o in enumerate(D):
            if o['cls'] != cls or not o['marked']: continue
            q = shapely.distance(o['line'], shapely.points(p[I]-c)); k = q < best; best[k], pick[k] = q[k], j
        for j in np.unique(pick[pick >= 0]):
            o = D[j]; k = I[pick == j]; _, st, by = beside(o, p[k]-c); turn = int(np.sign((o['t'][st]*t[k]).sum(1).sum())) or 1; kl, kr = kerbs(o)
            for a, i, b in zip(k, st, by):
                if by.any() and b: N['at'][a] = (o, int(i), c, turn)
            N['high'][k] = (o['z']-o['gz'])[st] > .6; N['room'][k] = (kl+kr)[st]
            for s in (1, -1): q = o['side'][s*turn]; hid = covered(o, s*turn, q['out']-.6, D); N['ok'][s][k] = (~q['open'] & ~hid)[st] & by; N['seam'][s][k] = q['open'][st]
            if len(o['posts']):
                r = o['posts']; xy = np.c_[r['e'], r['n']]; s = shapely.line_locate_point(line, shapely.points(xy)); near = np.abs(d[k][:, None]-s[None]).min(0) < 3; posts += [(float(a), int(v)*turn, float(h), bool(l), bool(w)) for a, v, h, l, w, g in zip(s, r['side'], r['h'], r['listed'], r['seen'], near) if g]
    return N, sorted(posts)

def beat(s):
    """The usual distance in a row: the one that comes most often between two of its posts."""
    s = np.asarray(s); g = np.abs(s[:, None]-s[None])[np.triu_indices(len(s), 1)]; g = np.sort(g[(g > 22) & (g < 130)])
    if not len(g): return None
    near = np.abs(g[:, None]-g[None]) < .05*g[:, None]+1; k = int(near.sum(1).argmax()); return float(np.median(g[near[k]]))
def row(P, L, gap, ok, ends=True):
    """One row of posts [(s, height, listed, seen)], made whole -> [(s, height)]. gap: the usual distance on this bridge, ok(s): is there an edge to stand on? ends: go on to the ends of the bridge"""
    h = np.array([p[1] for p in P]); med = float(np.nanmedian(h[h > SMALL])) if (h > SMALL).any() else 9.; med = float(np.clip(med, 7, 17)); keep = []
    for s, q, l, w in sorted(P, key=lambda p: (not p[2], abs((p[1] if np.isfinite(p[1]) else med)-med), p[0])):
        others = [abs(s-a) for a, *_ in P if abs(s-a) > 8]; regular = any(abs(v-m*gap) < .13*gap for v in others for m in (1, 2))
        if (l or regular) and all(abs(s-a) > min(17, .55*gap) for a, _ in keep): keep.append((s, q if np.isfinite(q) and abs(q-med) < 2.5 else med))
    keep.sort()
    if not keep: return []
    out = list(keep)
    for (a, x), (b, y) in zip(keep, keep[1:]):
        m = int(round((b-a)/gap))
        if m > 1 and (b-a) > 1.5*gap: out += [(a+(b-a)*k/m, (x+y)/2) for k in range(1, m)]
    if ends: out += [(s, keep[0][1]) for s in np.arange(keep[0][0]-gap, .3*gap, -gap)]+[(s, keep[-1][1]) for s in np.arange(keep[-1][0]+gap, L-.3*gap, gap)]
    return sorted((s, q) for s, q in out if ok(s) or (s, q) in keep)

def plan(line, cls, way, near_lit):
    """-> lights of one bridge: [(station, side as in posts, height)]"""
    N, posts = whole(line, cls); d = N['d']; L = line.length; at = lambda s: int(np.clip(round(s/max(d[1]-d[0], .1)), 0, len(d)-1))
    if not N['high'].any(): return N, []
    ok = {s: (lambda x, s=s: bool(N['ok'][s][at(x)] and N['at'][at(x)])) for s in (1, -1)}; side = {s: [(a, h, l, w) for a, v, h, l, w in posts if v == s] for s in (1, -1, 2, -2)}; tall = {s: [p for p in side[s] if not p[1] <= SMALL] for s in side}; out = []
    usual, high = USUAL.get(cls, QUIET); real = {s: len(tall[s]) >= 3 or sum(p[2] for p in tall[s]) >= min(2, 1+int(L > 90)) for s in tall}; gaps = [g for s in tall if real[s] and (g := beat([p[0] for p in tall[s]]))]; gap = float(np.median(gaps)) if gaps else usual
    for s in (1, -1):
        if real[s]: out += [(a, s, h) for a, h in row(tall[s], L, beat([p[0] for p in tall[s]]) or gap, ok[s])]
        low = [p for p in side[s] if p[1] <= SMALL and p[2]]          # low lights of the walkway between the tall ones: only the recorded ones, they come in no rule
        if len(low) >= 3:
            last = -99.
            for a, h, *_ in low:
                if a-last > 14: out.append((a, s, h)); last = a
    for s in (2, -2):
        if real[s] and sum(p[2] for p in tall[s]) > 1: out += [(a, s, h) for a, h in row(tall[s], L, gap, lambda x, s=s: bool(N['seam'][s//2][at(x)]), False)]
    if cls not in USUAL and not near_lit and not out: return N, []
    # what is still dark for a stretch gets the usual row: along the outer edge of a one-way road, in turns on both sides of a wide one
    lit = np.zeros(len(d), bool)
    for a, _, h in out: lit |= np.abs(d-a) < max(.75*gap, 1.2*h)
    for i, j in runs(~lit & N['high']):
        if d[j]-d[i] < (.6*gap if out else 14): continue
        a, b = d[i], d[j]; room = np.median(N['room'][i:j+1]); both = {s: np.mean(N['ok'][s][i:j+1]) > .5 for s in (1, -1)}; first = -(way or 1); first = first if both[first] or not both[-first] else -first
        turns = not way and room > 9.5 and both[1] and both[-1]; step = usual if not (turns and room > 16) else usual/2; m = max(int(round((b-a)/step)), 1)
        for k in range(m):
            x = a+(b-a)*(k+.5)/m; s = -first if turns and k % 2 else first; s = next((v for v in (s, -s) if ok[v](x)), None)
            if s: out.append((x, s, high))
    return N, sorted(out)

@lru_cache(64)
def planned(i):
    L, C, way, _ = spans(); q = shapely.get_coordinates(shapely.get_point(L[i], [0, -1])); lit = lamps_on_land(); return plan(L[i], C[i], way[i], bool(len(lit.query_ball_point(q, LIT)[0]) or len(lit.query_ball_point(q, LIT)[1])))

def compass(v): return float(np.degrees(np.arctan2(v[0], v[1])) % 360)
def stand(o, k, x, s):
    """Where a light stands at the edge of a deck: at the railing of a sidewalk, or at its kerb if the real ones do; without a sidewalk on the barrier. -> metres from the middle, height"""
    q = o['side'][s]; out, a = q['out'][k], q['kerb'][k]; y = float(q['z'][k])
    if np.isfinite(a):
        x = out-WALL-.27; r = out-q.get('row', WALL+.27); return (float(np.clip(r, a+.35, x)) if x-a > 3 else a+.35 if abs(r-a-.35) < abs(r-x) else x), y+.15          # on a wide one between the bicycles and those on foot
    return out-WALL/2, y+(1. if q['wall'][k] else 0.)

def rows(src):
    """-> table of the lights on the tile's bridges: e, n, y, kind, heading, height; `h` ends at the light, whatever it stands on."""
    L, C, _, T = spans(); e0, n0 = parse(src); out = []; own = [o for o in deck_records(src) if o['marked']]
    for i in sorted(T.query(shapely.box(e0, n0, e0+SRC, n0+SRC), predicate='intersects')) if own else ():
        N, lights = planned(int(i))
        for s, side, h in lights:
            s = float(np.clip(s, 1.5, max(L[i].length-1.5, 1.5))); at = N['at'][int(np.clip(round(s/max(N['d'][1]-N['d'][0], .1)), 0, len(N['d'])-1))]
            if at is None: continue
            o, k, c, turn = at; v = side*turn; w = 1 if v > 0 else -1; q = o['side'][w]; g = q.get('seam', q['out']*np.nan)[k]; x, y = stand(o, k, 0, w) if abs(v) == 1 else (g, float(q['z'][k])+.8) if np.isfinite(g) else (q['out'][k]-.4, float(q['z'][k]))
            along = 0. if not 0 < k < len(o['d'])-1 else float(np.clip((np.array(shapely.get_coordinates(L[i].interpolate(s)))[0]-c-o['p'][k])@o['t'][k], -1, 1)); xy = o['p'][k]+o['t'][k]*along+o['n'][k]*w*x+c; low = h <= SMALL
            if not ((xy >= (e0, n0)) & (xy < (e0+SRC, n0+SRC))).all(): continue
            top = max(h-(y-float(q['z'][k])), 3.5); f = -o['n'][k]*w; put = lambda f: out.append(dict(e=xy[0], n=xy[1], y=y, kind='post' if low else 'lamp', heading=compass(f), height=top, one=len(out)-(abs(v) == 2 and f is not f_))); f_ = f
            put(f)
            if abs(v) == 2 and any(p['cls'] == o['cls'] and p is not o and beside(p, xy[None]-c)[2][0] and p['line'].distance(shapely.Point(xy-c)) < p['width']/2+3 for p in own): put(-f)          # between the two halves of a road: two arms on one pole; at a ramp only one
    d = pd.DataFrame(out, columns=['e', 'n', 'y', 'kind', 'heading', 'height', 'one']); P = d[['e', 'n', 'y']].to_numpy(float); keep = np.ones(len(d), bool)          # two bridges that join: not two posts at one spot
    for j in range(len(d)):
        near = np.flatnonzero(keep[:j] & (np.hypot(*(P[:j, :2]-P[j, :2]).T) < 9) & (np.abs(P[:j, 2]-P[j, 2]) < 2)); near = near[(d.kind.to_numpy()[near] == d.kind.iloc[j]) & (d.one.to_numpy()[near] != d.one.iloc[j])]; keep[j] = not len(near)
    return d[keep].drop(columns='one').reset_index(drop=True)

# ---------------------------------------------------------------- other things on decks
class Decks:
    """The road decks of a tile that stand over the ground. room: where things may stand on them, off: what lies between the kerbs, all: the whole of them, map metres."""
    def __init__(s, src):
        s.c = np.array(parse(src), float); s.D = [o for o in deck_records(src) if o['marked']]; R, Q, A = [], [], []
        for o in s.D:
            K = kerbs(o); p, n = o['p']+s.c, o['n']; strip = lambda a, b, k: [shapely.Polygon(np.r_[(p+n*a[:, None])[i:j+1], (p+n*b[:, None])[i:j+1][::-1]]).buffer(0) for i, j in runs(k) if j > i]; high = o['z']-o['gz'] > 1.2; A += strip(-reach(o, -1), reach(o, 1), high); edge = []
            for v, a in ((1, K[0]), (-1, K[1])):
                q = o['side'][v]; has = np.isfinite(q['kerb']) & q['foot'] & ~q['open']; edge.append(np.where(has, q['kerb'], q['out'])); R += strip(v*(np.where(has, q['kerb'], q['out']-WALL)+.02), v*(q['out']-WALL), high & has)
            Q += strip(-edge[1], edge[0], high)
        s.all, s.off = (shapely.union_all(v) for v in (A, Q)); s.near = s.all.buffer(1.5); shapely.prepare(s.near); s.room = shapely.union_all(R).difference(s.off.buffer(-.01)); s.mid, s.rim = s.room.buffer(-.45), s.all.buffer(-.4).boundary; [shapely.prepare(g) for g in (s.all, s.off, s.room)]
    def spot(s, xy, kind):
        """Where a thing of a bridge goes: on its sidewalk, the poles of signals to its edge where it has none; nan if there is no place within 12 m."""
        xy = np.asarray(xy, float); out = np.full(xy.shape, np.nan); sig = np.isin(kind, ['signal', 'beacon'])
        for g, m in ((s.rim, sig), (s.mid, np.isin(kind, ['hydrant'], invert=True))):          # no hydrants: those near a bridge are in the street below
            if g.is_empty or not m.any(): continue
            q = shapely.get_coordinates(shapely.shortest_line(shapely.points(xy[m]), g)).reshape(-1, 2, 2)[:, 1]; far = np.hypot(*(q-xy[m]).T) < 12; out[np.flatnonzero(m)[far]] = q[far]
        return out
    def height(s, xy, z=None):
        """Drawn height at map points on a deck, nan elsewhere; the upper of two decks, or the one nearest to z."""
        xy = np.asarray(xy, float).reshape(-1, 2); out = np.full(len(xy), np.nan)
        for o in s.D:
            m = np.flatnonzero(shapely.dwithin(o['line'], shapely.points(xy-s.c), 30))
            if not len(m): continue
            x, k, by = beside(o, xy[m]-s.c); lo, hi = -reach(o, -1)[k], reach(o, 1)[k]; ok = by & (x > lo) & (x < hi); m, x, k = m[ok], x[ok], k[ok]; ok = (o['z']-o['gz'])[k] > 1.2; m, x, k = m[ok], x[ok], k[ok]
            if not len(m): continue
            X, Z = o['xs'], np.asarray(o['zs'], float); j = np.clip(np.searchsorted(X, x)-1, 0, len(X)-2); f = np.clip((x-X[j])/(X[j+1]-X[j]), 0, 1); y = Z[j, k]*(1-f)+Z[j+1, k]*f
            for v in (1, -1): q = o['side'][v]; r = reach(o, v)[k]; g = np.clip((x*v-o['width']/2)/np.maximum(r-o['width']/2, .1), 0, 1); y = np.where(x*v > o['width']/2, y*(1-g)+q['z'][k]*g, y); y = y+np.where(np.isfinite(q['kerb'][k]) & (x*v > q['kerb'][k]) & ~q['open'][k], .15, 0)
            old = out[m]; new = np.isnan(old) | (y > old if z is None else np.abs(y-z[m]) < np.abs(old-z[m])); out[m[new]] = y[new]
        return out

def bridges_own(t, xy, kind):
    """Which things belong to a bridge: the nearest road is one, and its deck is drawn there. Not lamps: rows() has them all, what is left of the lists stands below (taken())."""
    if not len(t.roads) or not len(t.high.D): return np.zeros(len(xy), bool)
    i = t.tree_.nearest(shapely.points(xy)); return t.roads.is_bridge.astype(str).eq('True').to_numpy()[i] & shapely.contains_xy(t.high.near, *np.asarray(xy, float).T) & ~np.isin(kind, ['lamp', 'post'])

def aboard(t, xy, y):
    """Which things stand on a drawn road deck, however low, or on its parapet."""
    out = np.zeros(len(xy), bool)
    for o in t.high.D: x, k, by = beside(o, xy-t.high.c); out |= by & (x < reach(o, 1)[k]+.3) & (x > -reach(o, -1)[k]-.3) & (np.abs(y-o['z'][k]-.5) < .9)
    return out

def taken(d, t):
    """Lamps of the lists that stand on a deck, and those that furniture/towns.py puts along the middle line of a bridge: rows() has them."""
    lamp = d.kind.eq('lamp').to_numpy(); xy = d[['e', 'n']].to_numpy(float); out = np.zeros(len(d), bool)
    if not lamp.any() or not len(t.high.D): return out
    P = [np.c_[o['posts']['e'], o['posts']['n']][o['posts']['listed']] for o in t.high.D]; P = np.concatenate(P) if P else np.zeros((0, 2))
    if len(P): out |= cKDTree(P).query(xy)[0] < .5
    if 'cx' in d and len(t.bridges):
        c = d[['cx', 'cy']].to_numpy(float); k = np.flatnonzero(np.isfinite(c[:, 0])); q = shapely.points(c[k]); out[k] |= (shapely.distance(q, shapely.union_all(t.bridges.geometry.values)) < 1.) & shapely.contains_xy(t.high.all, *c[k].T)
    k = np.flatnonzero(lamp & ~out & shapely.contains_xy(t.high.near, *xy.T)); w = t.load('osm_water').geometry; w = shapely.union_all(w.values[w.geom_type.str.contains('Polygon').to_numpy()]) if len(k) else None          # a pole on a list that the scan does not see on the deck is below it: not if that is water
    if len(k): out[k] = shapely.contains_xy(w, *xy[k].T)
    return out & lamp

# ---------------------------------------------------------------- under decks
@lru_cache(4)
def ceilings(src):
    f = WORK/'G9'/f'{src}.pkl'; return [o for o in pickle.loads(f.read_bytes()) if 'low' in o and not o['enclosed']] if f.exists() else []
def ceiling(src, xy, over):
    """Height of the lowest underside more than 2 m above `over` at map points, inf in the open; and how far inside the deck's edge."""
    xy = np.asarray(xy, float).reshape(-1, 2)-parse(src); z, deep = np.full(len(xy), np.inf), np.zeros(len(xy))
    for o in ceilings(src):
        m = np.flatnonzero(shapely.dwithin(o['line'], shapely.points(xy), 26))
        if not len(m): continue
        x, k, by = beside(o, xy[m]); a = np.minimum(reach(o, 1)[k]-x, x+reach(o, -1)[k]); low = o['low'][k]; ok = by & (a > -.1) & (low > np.asarray(over)[m]+2) & (low < z[m]); z[m[ok]], deep[m[ok]] = low[ok], a[ok]
    return z, deep

def under(d, t):
    """d: all things, with heights y. Lamps under decks made to fit, and new ones for streets below without any."""
    if not ceilings(t.src): return d
    k = np.flatnonzero(d.kind.isin(['lamp', 'post']) & d.up.isna()); xy, y, h = d[['e', 'n']].to_numpy(float)[k], d.y.to_numpy(float)[k], d.height.to_numpy(float)[k]; a = np.radians(d.heading.to_numpy(float)[k]); arm = np.c_[np.sin(a), np.cos(a)]*np.where(d.kind.to_numpy()[k] == 'lamp', 2.15, 0)[:, None]
    z, deep = ceiling(t.src, xy, y); z2, _ = ceiling(t.src, xy+arm, y); drop = []; kind, height, head, level = d.kind.to_numpy(object).copy(), d.height.to_numpy(float).copy(), d.heading.to_numpy(float).copy(), d.y.to_numpy(float).copy()
    for i, j in enumerate(k):
        room = min(z[i], z2[i])-y[i]
        if h[i] < room-.35: continue
        if not np.isfinite(z[i]):                                    # beside the deck, only the arm reaches in: along the street, or away from it
            for turn in (90, -90, 180):
                b = np.radians(head[j]+turn)
                if not np.isfinite(ceiling(t.src, xy[i]+np.array([np.sin(b), np.cos(b)])*2.2, y[i:i+1])[0][0]): head[j] = (head[j]+turn) % 360; break
            else: height[j] = max(room-.4, 4.)
        elif deep[i] < 1. and room > 5: height[j] = room-.4
        elif 3.2 < room < 25: kind[j], height[j], level[j] = 'soffit', z[i]-y[i], z[i]
        elif room >= 25: height[j] = 9.
        else: drop.append(j)
    d = d.assign(kind=kind, height=height, heading=head, y=level).drop(index=d.index[drop]); new = []
    # streets below
    r = t.major[~t.major.is_bridge.astype(str).eq('True') & t.major['class'].isin(STREET)]; O = [shapely.Polygon(np.r_[(p+n*reach(o, 1)[:, None])[i:j+1], (p-n*reach(o, -1)[:, None])[i:j+1][::-1]]).buffer(0) for o in ceilings(t.src) if o['cls'] not in FOOT for p, n in [(o['p']+parse(t.src), o['n'])] for i, j in runs(o['low']-o['gz'] > 4) if j > i]
    if not O or not len(r): return d.reset_index(drop=True)
    roof = shapely.union_all(O); lit = d[d.kind.isin(['lamp', 'post', 'soffit'])]; L = [tuple(v) for v in np.c_[lit[['e', 'n']].to_numpy(float), lit.y-np.where(lit.kind.eq('soffit'), lit.height, 0)]]
    for g, half in zip(r.geometry.values, r.half):
        s = np.arange(4., g.length, 4.); p = shapely.get_coordinates(shapely.line_interpolate_point(g, s)) if len(s) else np.zeros((0, 2)); m = shapely.contains_xy(roof, *p.T) & t.mine(p) if len(p) else np.zeros(0, bool)
        if not m.any(): continue
        u = shapely.get_coordinates(shapely.line_interpolate_point(g, np.minimum(s[m]+2, g.length)))-shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(s[m]-2, 0))); u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]; p = p[m]; y = t.G(p); z, deep = ceiling(t.src, p, y)
        kerb = towns.kerbside(pd.DataFrame(dict(cx=p[:, 0], cy=p[:, 1], nx=u[:, 1], ny=-u[:, 0], back=.9)), t.closed)          # high above: a pole at the kerb
        for a, h, c, w, k, v in zip(p, y, z, deep, kerb, u):
            if c-h < 4.2 or w < 1.2 or any((a[0]-x)**2+(a[1]-b)**2 < 24**2 and abs(h-f) < 4 for x, b, f in L): continue
            if c-h < 14: new.append(dict(e=a[0], n=a[1], y=c, kind='soffit', heading=compass(v), height=c-h, seed=0, arm=np.nan, deck=np.nan))
            elif np.isfinite(k[0]) and not any(np.hypot(*(np.asarray(q)+t.high.c-k)) < r+.6 for o in ceilings(t.src) for q, r in o.get('piers', [])): new.append(dict(e=k[0], n=k[1], y=float(t.on(k[None])[0]), kind='lamp', heading=compass(a-k), height=8., seed=0, arm=np.nan, deck=np.nan))
            else: continue
            L.append((*a, h))
    return pd.concat([d, pd.DataFrame(new)], ignore_index=True) if new else d.reset_index(drop=True)

def lights(d, t):
    """The finished table with the bridges' lights in it, and those under decks put right."""
    a = rows(t.src); xy = d[['e', 'n']].to_numpy(float)
    if len(a) and len(d):                                            # a light that was taken for one below, or a thing where a pole now stands
        w, n = t.e0-32, t.n0+SRC+32; near, i = cKDTree(a[['e', 'n']].to_numpy(float)).query(xy); gap = np.abs(d.y.to_numpy(float)-a.y.to_numpy(float)[i]); light = d.kind.isin(['lamp', 'post']).to_numpy(); d = d[~((gap < 2.5) & (near < np.where(light, 8., .55)))].reset_index(drop=True)
    a['up'] = a.y; a['deck'] = a.y; a['seed'] = (a.e*73+a.n*151).astype(np.int64) % 256 if len(a) else 0; d = pd.concat([d.assign(up=np.nan), a], ignore_index=True) if len(a) else d.assign(up=np.nan); return under(d, t).drop(columns='up')
