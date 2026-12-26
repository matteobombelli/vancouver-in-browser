"""Parts of a SkyTrain station, shared by landmarks/skytrain-stations/build.py. Everything is given in the station's own frame: t metres along the track, v to its right, z above sea level.
Station() reads the scan round the station, finds the height of the track bed in it and draws the guideway through the station; its ends lie exactly on the decks that pipeline/bridges draws (data/work/G9, or the mapped line where that tile is not built yet).
The rest are parts: platforms, roofs fitted to the scan (roof()), hoops, glass, stairs, lifts, halls. finish() writes the model and its card: "decks" so that the bridges leave this stretch out, "covers" so that no generic building stands in it."""
import functools, pathlib, pickle, sys, warnings; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from kit import *
import geopandas as gpd
from pipeline.common.scan import read
warnings.filterwarnings('ignore', category=RuntimeWarning)
MATS = [('glass', .12, .35, None), ('steel', .45, .4, None), ('cast', .9, 0, None), ('membrane', .8, 0, None), ('oak', .7, 0, None), ('lamp', .5, 0, (1.4, 1.3, 1.1)), ('sidewalk', .92, 0, None), ('paint', .8, 0, None), ('hall', .12, .35, (.24, .2, .14)), ('metal', .5, .2, None)]
CONC, EDGE, UNDER, FRAME, GLASS, WHITE, WOOD, FLOOR, YELLOW = (170, 167, 159), (186, 183, 175), (118, 115, 108), (140, 146, 150), (66, 86, 92), (222, 224, 223), (196, 150, 98), (172, 169, 162), (226, 186, 40)
ZINC, PALE, DARK, RAILS, CLEAR = (164, 170, 173), (206, 208, 207), (52, 56, 60), (112, 104, 98), (150, 170, 174)
HALF = {'motorway': 6.5, 'trunk': 7.5, 'primary': 7.5, 'secondary': 6.5, 'tertiary': 5.5, 'residential': 5, 'unclassified': 5, 'living_street': 4, 'service': 3.5}
@functools.lru_cache(4)
def table(name, box): g = gpd.read_parquet(ROOT/f'data/work/vec/{name}.parquet'); return g[g.intersects(shapely.box(*box))]
def lerp(a, b, w): return a+(b-a)*w
def pieces(t0, t1, v0, v1, holes=()):
    """A rectangle without the holes (t0, t1, v0, v1, ...) in it, as rectangles."""
    cuts = sorted({t0, t1, *[x for h in holes for x in h[:2] if t0 < x < t1]}); out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        x = v0
        for h in sorted((h for h in holes if h[0] < (a+b)/2 < h[1]), key=lambda h: h[2]): out.append((a, b, x, h[2])); x = h[3]
        out.append((a, b, x, v1))
    return [q for q in out if q[3]-q[2] > .05]
def soft(x): x = min(max(x, 0.), 1.); return x*x*(3-2*x)

class Station:
    def __init__(s, e, n, d, tracks, bed, span, plats, turn=0., reach=None):
        """tracks: v of each track's middle at the platforms; bed: rough height of the deck the rails lie on; span: (t0, t1) of guideway drawn here; plats: [(t0, t1, v0, v1)]; turn: correction of the direction d."""
        s.o = np.array([e, n], float); d = np.array(d, float); d += turn*np.array([d[1], -d[0]]); s.d = d/np.hypot(*d); s.n = np.array([s.d[1], -s.d[0]]); s.m = Mesh(*MATS); s.tracks, s.span, s.plats, s.exits, s.bends, s.rise, s.off = tracks, span, plats, [], {}, .5, 1.3      # bends: {track: [(t, v), ...]} where a track is not straight; rise: of the walk between the tracks over their bed; off: how far that walk keeps from the tracks' middle
        r = reach or max(abs(span[0]), abs(span[1]))+12; s.box = (e-r, n-r, e+r, n+r); p = read(s.box); q = np.c_[p.x, p.y]-s.o; s.t, s.v, s.z = q@s.d, q@s.n, p.z; k = (abs(s.t) < r) & (abs(s.v) < 60); s.t, s.v, s.z = s.t[k], s.v[k], s.z[k]
        T, Z = [], []
        for c in tracks:                                                                      # the deck between the rails, every 4 m where the scan sees it
            k = (abs(s.v-c) < .85) & (abs(s.z-bed) < 1.) & (s.t > span[0]) & (s.t < span[1])
            for a in np.arange(span[0], span[1], 4.):
                w = s.z[k & (s.t >= a) & (s.t < a+4)]
                if len(w) > 3: T.append(a+2); Z.append(np.percentile(w, 25))
        T, Z = np.array(T), np.array(Z); s.line = np.array([0., bed])
        if len(T) > 5:
            i, j = np.triu_indices(len(T), 1); k = abs(T[i]-T[j]) > 8; b = float(np.median((Z[i]-Z[j])[k]/(T[i]-T[j])[k])) if k.any() else 0.; s.line = np.array([b, np.median(Z-b*T)])
        s.pa, s.pb = min(p[0] for p in plats), max(p[1] for p in plats); s.ends = [[s.meet(c, t) for t in span] for c in tracks]
    def A(s, t, v=0., z=None): p = s.o+s.d*t+s.n*v; return (*p,) if z is None else (*p, z)
    def bed(s, t): return float(s.line[0]*t+s.line[1])
    def floor(s, t): return s.bed(t)+1.
    def g(s, t, v): return ground(*s.A(t, v))
    def low(s, t0, t1, v0, v1): return min(s.g(t, v) for t in np.linspace(t0, t1, 5) for v in np.linspace(v0, v1, 4))
    def see(s, t0, t1, v0, v1, lo, hi, q=50):
        z = s.z[(s.t > t0) & (s.t < t1) & (s.v > v0) & (s.v < v1) & (s.z > lo) & (s.z < hi)]; return float(np.percentile(z, q)) if len(z) > 3 else None
    @functools.lru_cache(None)
    def lines(s):
        r = table('osm_rail', s.box); r = r[r['class'].eq('subway')]; m = shapely.line_merge(shapely.union_all(shapely.force_2d(r.geometry.values))) if len(r) else shapely.LineString(); return [np.c_[(c-s.o)@s.d, (c-s.o)@s.n] for c in map(shapely.get_coordinates, shapely.get_parts(m)) if len(c) > 1]
    def mapped(s, c, t):
        """v of the mapped track nearest to c at t."""
        out = [P[0, 1]+(P[1, 1]-P[0, 1])*(t-P[0, 0])/(P[1, 0]-P[0, 0]) for L in s.lines() for P in zip2(L) if (P[0, 0]-t)*(P[1, 0]-t) <= 0 and P[0, 0] != P[1, 0]]; return min(out, key=lambda v: abs(v-c), default=c)
    @functools.lru_cache(None)
    def decks(s):
        out = []
        for e in {int(x//1500)*1500 for x in s.box[::2]}:
            for n in {int(y//1500)*1500 for y in s.box[1::2]}:
                f = ROOT/f'data/work/G9/{e}_{n}.pkl'
                for o in pickle.load(open(f, 'rb')) if f.exists() else ():
                    p = np.array(o['p']); k = ((p > -20) & (p < 1520)).all(1)          # farther outside its own tile a deck saw no scan: its height there is only drawn on (Stadium's east end, 8 m too high)
                    if o['cls'] == 'rail' and k.sum() > 2: out.append(np.c_[(p+[e, n]-s.o)@s.d, (p+[e, n]-s.o)@s.n, o['z'], o['gz']][k])
        return out
    def meet(s, c, t):
        """(v, z) where the track with its middle at c meets the bridges' own deck at t."""
        v = s.mapped(c, t); best = None
        for P in s.decks():
            i = abs(P[:, 0]-t).argmin()
            if abs(P[i, 0]-t) < 3 and abs(P[i, 1]-v) < 1.5 and (best is None or abs(P[i, 1]-v) < abs(best[0]-v)): k = min(max(i, 1), len(P)-2); q = P[k-1:k+2]; q = q[np.argsort(q[:, 0])]; best = (float(np.interp(t, q[:, 0], q[:, 1])), float(np.interp(t, q[:, 0], q[:, 2])))
        if best: return best
        return v, s.see(t-4, t+4, min(v, c)-.9, max(v, c)+.9, s.bed(t)-1.2, s.bed(t)+.4, 40) or s.bed(t)
    def track(s, i, t):
        """(v, z) of track i at t: on the scan along the platforms, eased over to where the bridges have it."""
        c = float(np.interp(t, *zip(*s.bends[i]))) if i in s.bends else s.tracks[i]; w = 0. if s.pa-3 <= t <= s.pb+3 else soft((s.pa-3-t)/(s.pa-3-s.span[0])) if t < s.pa else soft((t-s.pb-3)/(s.span[1]-s.pb-3)); v, z = s.ends[i][int(t > s.pa)]; T = s.span[int(t > s.pa)]
        return c+(v-c)*w, s.bed(t)+(z-s.bed(T))*w
    # ---- mesh helpers in the frame
    def quad(s, P, col, mat, out=None):
        """Four (t, v, z) corners; out: (dt, dv, dz) the face looks towards."""
        s.m.quad(*[s.A(*p) for p in P], col, mat, None if out is None else (*(s.d*out[0]+s.n*out[1]), out[2]))
    def flat(s, t0, t1, v0, v1, z0, z1, col, mat, up=1): s.quad([(t0, v0, z0), (t1, v0, z1), (t1, v1, z1), (t0, v1, z0)], col, mat, (0, 0, up))
    def side(s, t0, t1, v, lo, hi, col, mat, face):
        """An upright face along the track; lo, hi: a height or (at t0, at t1)."""
        a, b = np.broadcast_to(lo, 2), np.broadcast_to(hi, 2); s.quad([(t0, v, a[0]), (t1, v, a[1]), (t1, v, b[1]), (t0, v, b[0])], col, mat, (0, face, 0))
    def tube(s, p, q, r, col=WHITE, mat='steel', sides=6, r1=None): s.m.tube(s.A(*p), s.A(*q), r, r if r1 is None else r1, col, mat, sides)
    def box3(s, t0, t1, v0, v1, z0, z1, col, mat='cast', top=None, bottom=True):
        """A block; z0, z1: a height or (at t0, at t1)."""
        a, b = np.broadcast_to(z0, 2), np.broadcast_to(z1, 2); s.flat(t0, t1, v0, v1, *b, top or col, mat); bottom and s.flat(t0, t1, v0, v1, *a, col, mat, -1); mat = 'steel' if mat == 'metal' else mat
        for v, f in ((v0, -1), (v1, 1)): s.side(t0, t1, v, a, b, col, mat, f)
        for t, f, k in ((t0, -1, 0), (t1, 1, 1)): s.quad([(t, v0, a[k]), (t, v1, a[k]), (t, v1, b[k]), (t, v0, b[k])], col, mat, (f, 0, 0))
    # ---- guideway
    def near(s, i, t, side):
        """What lies on this side of track i at t: 'platform', 'track' (the other one, close by) or None."""
        c = s.tracks[i]
        for a, b, v0, v1 in s.plats:
            if a <= t <= b and 0 < ((v0-c) if side > 0 else (c-v1)) < 2.4: return 'platform'
        return 'track' if s.pa <= t <= s.pb and any(0 < (x-c)*side < 6. for x in s.tracks) else None
    def guideway(s, low=False, step=7., walk=True, skip=()):
        """The decks of all tracks through the station, shaped like the bridges' own: box girder, parapets where neither platform nor the other track is, rails and the plate between them. low: on the ground, no girder. skip: stretches (t0, t1) left out (under a street)."""
        cuts = sorted({*np.linspace(*s.span, max(2, round((s.span[1]-s.span[0])/step))+1), *[x for p in s.plats for x in p[:2] if s.span[0] < x < s.span[1]], *[x for k in skip for x in k]})
        for i in range(len(s.tracks)):
            for a, b in zip(cuts[:-1], cuts[1:]):
                if b-a < .2 or any(x <= (a+b)/2 <= y for x, y in skip): continue
                (va, za), (vb, zb) = s.track(i, a), s.track(i, b); mid = (a+b)/2; q = lambda va0, vb0, za0, vb1, va1, za1, col, mat, out: s.quad([(a, va+va0, za+za0), (b, vb+vb0, zb+za0), (b, vb+vb1, zb+za1), (a, va+va1, za+za1)], col, mat, out)
                q(-2.25, -2.25, 0, 2.25, 2.25, 0, CONC, 'cast', (0, 0, 1))
                for x in (-.72, .72): q(x-.04, x-.04, .19, x+.04, x+.04, .19, RAILS, 'steel', (0, 0, 1)); [q(x+k*.04, x+k*.04, .02, x+k*.04, x+k*.04, .19, RAILS, 'steel', (0, k, 0)) for k in (-1, 1)]
                q(-.15, -.15, .12, .15, .15, .12, (150, 154, 156), 'steel', (0, 0, 1))
                if not low: q(-1.15, -1.15, -1.9, 1.15, 1.15, -1.9, UNDER, 'cast', (0, 0, -1))
                for k in (-1, 1):
                    n = s.near(i, mid, k); e = k*2.25; n = n or ('close' if any(0 < (s.track(j, mid)[0]-s.track(i, mid)[0])*k < 3.7 for j in range(len(s.tracks)) if j != i) else None)      # close: tracks that run together have no wall between them
                    if not low: q(e, e, -.3, e, e, 0, EDGE, 'cast', (0, k, 0)); q(k*1.15, k*1.15, -1.9, e, e, -.3, UNDER, 'cast', (0, k, -.6))
                    if n is None and not low:
                        i_ = e-k*.2; q(e, e, 0, e, e, .8, EDGE, 'cast', (0, k, 0)); q(i_, i_, 0, i_, i_, .8, EDGE, 'cast', (0, -k, 0)); q(i_, i_, .8, e, e, .8, EDGE, 'cast', (0, 0, 1))
                    if n == 'track' and k > 0 and walk:                                                  # the raised walk between the tracks
                        c0, c1 = s.tracks[i]+s.off, min(x for x in s.tracks if x > s.tracks[i])-s.off
                        if c1-c0 > .3: s.box3(a, b, c0, c1, (za, zb), (za+s.rise, zb+s.rise), CONC, bottom=False); low or s.flat(a, b, c0, c1, za-.3, zb-.3, UNDER, 'cast', -1)
    def posts(s, ts, vs, top=None, head=None, r=.62, sides=10, deep=1.1):
        """Columns under the guideway with a cross head from head[0] to head[1]. Slid along the track, up to 9 m, until they stand clear of the streets."""
        b = shapely.box(*s.box); road = table('osm_roads', s.box); road = road[road['class'].isin(list(HALF)) & ~road.is_tunnel.astype(str).eq('True') & ~road.is_bridge.astype(str).eq('True')]; no = shapely.union_all([g.buffer(HALF[c]+r+.4) for g, c in zip(road.geometry, road['class'])]) if len(road) else shapely.Polygon()
        for t in ts:
            for dt in sorted(np.arange(-9, 9.1, 1.5), key=abs):
                if not any(no.contains(shapely.Point(s.A(t+dt, v))) for v in vs): t = t+dt; break
            else: continue
            z = (s.bed(t)-1.9) if top is None else top; h = head or (min(vs)-1.2, max(vs)+1.2)
            if z-deep < s.g(t, vs[0])+.4: continue                                                              # the deck lies on the ground
            for v in vs: s.tube((t, v, s.g(t, v)-1.5), (t, v, z-deep+.05), r, CONC, 'cast', sides)
            s.box3(t-.75, t+.75, *h, z-deep, z+.02, CONC)
            if top is None:
                for a, b, v0, v1 in s.plats:
                    if a < t < b and v0 >= h[0]-3 and v1 <= h[1]+3: s.box3(t-.45, t+.45, max(v0+.25, h[0]), min(v1-.25, h[1]), z, s.floor(t)-.55, CONC, bottom=False)
    # ---- platforms
    def platform(s, k, edges=None, thick=.55, line=True, holes=()):
        """Platform k of s.plats. edges: is its left / right side a track side (found out if not given). holes: stairwells (t0, t1, v0, v1, open end 'a', 'b'), with a glass rail round them."""
        t0, t1, v0, v1 = s.plats[k]; F = s.floor; edges = edges or tuple(any(0 < (v0-c if i == 0 else c-v1) < 2.4 for c in s.tracks) for i in (0, 1))
        for a, b, x, y in pieces(t0, t1, v0, v1, holes): s.flat(a, b, x, y, F(a), F(b), FLOOR, 'sidewalk'); s.flat(a, b, x, y, F(a)-thick, F(b)-thick, UNDER, 'cast', -1)
        for a, b, x, y, o in holes:
            for v, f in ((x, 1), (y, -1)): s.side(a, b, v, (F(a)-thick, F(b)-thick), (F(a), F(b)), EDGE, 'cast', f)
            for t, f, k_ in ((a, 1, 'a'), (b, -1, 'b')): s.quad([(t, x, F(t)-thick), (t, y, F(t)-thick), (t, y, F(t)), (t, x, F(t))], EDGE, 'cast', (f, 0, 0)); o != k_ and s.glaze((t, x), (t, y), F(t), F(t)+1.15, 2, mat='glass')
            for v in (x, y): s.screen(a, b, v)
        for on, v, f in ((edges[0], v0, -1), (edges[1], v1, 1)):
            z = np.array([F(t0), F(t1)]); s.side(t0, t1, v, z-(1. if on else thick), z, EDGE, 'cast', f)
            if on and line: s.flat(t0, t1, v-f*.12, v-f*.72, *(z+.012), YELLOW, 'paint')
        for t, f in ((t0, -1), (t1, 1)): s.quad([(t, v0, F(t)-thick), (t, v1, F(t)-thick), (t, v1, F(t)), (t, v0, F(t))], EDGE, 'cast', (f, 0, 0))
    def sides(s, h, gaps=((), ()), wind=2.3, seats=4, lamp=6., holes=((), ()), bay=2.5, lit=None, ends='ab'):
        """Both platforms of a station with the tracks in the middle: a wind screen along the outer edges and at the ends, benches, lamps under a roof at h(t, v). gaps: stretches (t0, t1) of the left / right edge where a stair or a lift comes in; ends: which ends are closed."""
        for k, (t0, t1, v0, v1) in enumerate(s.plats):
            f = -1 if (v0+v1)/2 < np.mean(s.tracks) else 1; o, i = (v0, v1) if f < 0 else (v1, v0); g = gaps[f > 0]; s.platform(k, holes=holes[f > 0]); cuts = sorted({t0, t1, *[min(max(x, t0), t1) for q in g for x in q]})
            for a, b in zip(cuts[:-1], cuts[1:]):
                if b-a > .5 and not any(x <= (a+b)/2 <= y for x, y in g): s.screen(a, b, o-f*.12, wind, bay=bay, rows=(1.1,))
            for t, e in ((t0, 'a'), (t1, 'b')): e in ends and s.glaze((t, i+f*.5), (t, o-f*.12), s.floor(t), s.floor(t)+1.15, 1.6, mat='glass')
            s.lamps(*(lit or (t0+2, t1-2)), (v0+v1)/2, h, lamp)
            for t in np.linspace(t0+7, t1-7, seats): any(x-1.5 < t < y+1.5 for q in holes[f > 0] for x, y in [q[:2]]) or s.bench(t, o-f*.5)
    def wing(s, roof, v0, v1, top, foot, lobby=None, col=ZINC, mat='metal', outer=None, under=WOOD, thick=.35, doors=()):
        """A glass stair house beside a platform: the roof along roof = [(t, z), ...], a stair and an escalator from the platform at t = top down to t = foot (on the ground, or a floor at height lobby); doors: openings at its foot, (side, t or v of the middle[, width]); it then has a level floor there and steps outside."""
        c = (v0+v1)/2; f = 1 if foot > top else -1; k = (max if f > 0 else min)(r[0] for r in roof); own = lobby is None; F = s.floor(top)
        if own and doors: lobby = max(s.g(t, v) for t in np.linspace(foot, k, 6) for v in np.linspace(v0, v1, 5))+.06; s.box3(*sorted((foot-f*.6, k)), v0, v1, lobby-1.2, lobby, CONC, top=FLOOR, bottom=False); [s.stoop(*((x, v0 if o_ == 'l' else v1) if o_ in 'lr' else (k, x)), *dict(l=(0, -1), r=(0, 1), a=(-1, 0), b=(1, 0))[o_], lobby, *w) for o_, x, *w in doors]
        g = s.g(foot, c)+.02 if lobby is None else lobby; s.ways(foot, g, top, F, v0+.25, v1-.25)
        lo = lambda t, v: float(np.interp(t*f, (top*f, foot*f), (F-.6, g-.4))) if t*f < foot*f else (s.g(t, v)-.3 if own else lobby-.4)
        T = [r[0] for r in roof]; near = min(T) if f > 0 else max(T); o = 'l' if (v0+v1)/2 < np.mean(s.tracks) else 'r'; s.slope(min(T), max(T), v0, v1, roof, lo, col, thick, o+('b' if f > 0 else 'a')+('a' if f > 0 else 'b'), rows=(1.1,), mat=mat, under=under, doors=[(o_, x, lobby, *(w or (2.4,))) for o_, x, *w in doors])
        i = v1 if o == 'l' else v0; k = [t for t in (min(T), max(T)) if (t-top)*f > 0][0]; a, b = sorted((top+f*2.5, k)); h = lambda t, v: float(np.interp(t, *zip(*roof)))-thick; s.glaze((a, i), (b, i), lo, h, 2.4, rows=(1.1,))      # and towards the platform, below its floor
        a, b = sorted((near, top)); b-a > .3 and s.box3(a, b, v0, v1, F-.55, F, CONC, top=FLOOR)
    def bench(s, t, v, z=None):
        z = s.floor(t) if z is None else z; s.box3(t-1.1, t+1.1, v-.24, v+.24, z+.4, z+.47, (150, 112, 74), 'oak'); [s.box3(t+x-.04, t+x+.04, v-.2, v+.2, z, z+.4, DARK, 'steel', bottom=False) for x in (-.8, .8)]
    def lamps(s, t0, t1, v, h, step=6., long=3., w=.09):
        """Strip lights along a platform, h(t, v): their height."""
        for t in np.arange(t0+step/2, t1, step): z = h(t, v); s.flat(t-long/2, t+long/2, v-w, v+w, z, z, (255, 248, 236), 'lamp', -1); s.flat(t-long/2, t+long/2, v-w, v+w, z+.05, z+.05, FRAME, 'steel')
    # ---- glass, frames
    def glaze(s, a, b, lo, hi, bay=2.4, rows=(), both=True, mat='hall', col=None, frame=FRAME, r=.05, foot=0., curb=CONC):
        """A glass wall from (t, v) a to b, seen from outside from right to left (both: from both sides); lo, hi: a height or a function of (t, v); rows: cross bars above lo; foot: height of a solid base."""
        col = col or (CLEAR if mat == 'glass' else GLASS); a, b = np.array(a, float), np.array(b, float); L = np.hypot(*(b-a)); n = max(1, round(L/bay)); f = lambda x: x if callable(x) else (lambda t, v: x); lo, hi = f(lo), f(hi); P = [a+(b-a)*i/n for i in range(n+1)]; D = (b-a)/L; o = np.array([-D[1], D[0]]); Lo, Hi = np.array([lo(*p) for p in P]), np.array([hi(*p) for p in P])
        x = np.arange(n+1)/n; straight = max(abs(Lo-lerp(Lo[0], Lo[-1], x)).max(), abs(Hi-lerp(Hi[0], Hi[-1], x)).max()) < .03
        for i, j in ([(0, n)] if straight else zip(range(n), range(1, n+1))):
            for k in (-1, 1) if both else (1,):
                p, q = P[i]+o*k*.02, P[j]+o*k*.02
                if min(Hi[i]-Lo[i], Hi[j]-Lo[j]) < -.05 or max(Hi[i]-Lo[i], Hi[j]-Lo[j]) < .1: continue
                if foot: s.quad([(*p, Lo[i]), (*q, Lo[j]), (*q, Lo[j]+foot), (*p, Lo[i]+foot)], curb, 'cast', (*(o*k), 0))
                s.quad([(*p, Lo[i]+foot), (*q, Lo[j]+foot), (*q, Hi[j]), (*p, Hi[i])], col, mat, (*(o*k), 0))
        for i, p in enumerate(P):
            if Hi[i]-Lo[i] > .3: s.tube((*p, Lo[i]), (*p, Hi[i]), r, frame, 'steel', 4)
        for h in (*rows, None):
            for i, j in ([(0, n)] if straight else zip(range(n), range(1, n+1))): y = (lambda k: Hi[k]-.03 if h is None else min(Lo[k]+h, Hi[k])); s.tube((*P[i], y(i)), (*P[j], y(j)), r*.9, frame, 'steel', 4)
    def wall(s, a, b, lo, hi, at=(), floor=0., w=2.4, h=2.5, rows=(), **q):
        """A glass wall like glaze() with openings to walk through, w wide and h high over `floor`; at: the points (t, v) of their middles, or (t, v, its own floor, its own width). Nothing stands in them and nothing about them is in the card: pipeline/life/rides_folk.py finds the way out by itself, on to the nearest walkway."""
        a, b = np.array(a, float), np.array(b, float); D = (b-a)/np.hypot(*(b-a)); x = 0.; far = lambda p, q: abs((q-p)@D) > .1
        for c, y, k in sorted(((np.array(p[:2], float)-a)@D, *(*p[2:], *(floor, w)[len(p)-2:])) for p in at):
            p, q_ = a+D*(c-k/2), a+D*(c+k/2); far(a+D*x, p) and s.glaze(a+D*x, p, lo, hi, rows=rows, **q); s.glaze(p, q_, y+h, hi, **q); x = c+k/2
        far(a+D*x, b) and s.glaze(a+D*x, b, lo, hi, rows=rows, **q)
    def stoop(s, t, v, dt, dv, z, w=2.4):
        """Steps before an opening at (t, v), out in the direction (dt, dv), from its floor z down to the ground."""
        for k in range(1, 14):
            a, y = .4*(k-1), z-.16*k; p, q = (t+dt*a-dv*w/2, v+dv*a-dt*w/2), (t+dt*(a+.4)+dv*w/2, v+dv*(a+.4)+dt*w/2)
            if y < s.g(t+dt*(a+.2), v+dv*(a+.2))+.1: break
            s.box3(*sorted((p[0], q[0])), *sorted((p[1], q[1])), y-1.2, y, CONC, top=FLOOR, bottom=False)
    def screen(s, t0, t1, v, h=1.15, base=0., bay=2.4, **q): s.glaze((t0, v), (t1, v), lambda t, w: s.floor(t)+base, lambda t, w: s.floor(t)+base+h, bay, mat='glass', **q)
    def hall(s, t0, t1, v0, v1, z1, z0=None, bay=2.6, band=.5, col=CONC, rows=(2.7,), roof=PALE, open_=(), over=.35, wells=(), floor=None, doors=()):
        """A glass-walled house from the ground (or z0) to z1 with a band of `col` round its flat roof. open_: sides left out, of 'a' (t0), 'b' (t1), 'l' (v0), 'r' (v1); wells: stairs that go down through the roof (what down() gave); floor: height of its floor (or at t0, at t1), else one stands on the bare ground; doors: openings to the street, (side, t or v of the middle), or with its own floor and steps down outside (side, middle, floor), or with its own width too and no steps (side, middle, floor, width)."""
        g = s.low(t0, t1, v0, v1)-.3 if z0 is None else z0; f = (lambda t, v: s.g(t, v)-.3) if z0 is None else z0
        for k, a, b in (('l', (t1, v0), (t0, v0)), ('r', (t0, v1), (t1, v1)), ('a', (t0, v0), (t0, v1)), ('b', (t1, v1), (t1, v0))):
            at = [((x, a[1]) if k in 'lr' else (a[0], x))+tuple(r) for o, x, *r in doors if o == k]; [s.stoop(p[0], p[1], *dict(l=(0, -1), r=(0, 1), a=(-1, 0), b=(1, 0))[k], p[2]) for p in at if len(p) == 3]
            if k not in open_: s.wall(a, b, g, z1-band, at, 0. if not at or floor is None else float(np.interp(at[0][0], (t0, t1), np.broadcast_to(floor, 2))), bay=bay, rows=[x+.3 for x in rows if g+x < z1-band-.4], both=False)
        if floor is not None: y = np.broadcast_to(floor, 2); s.box3(t0, t1, v0, v1, y-.5, y, CONC, top=FLOOR, bottom=False)
        cut = [(*sorted(lerp(t, u, (z-h)/(z-y)) for h in (min(z1+.1, z), max(z1-band-2.3, y))), a, b) for t, z, u, y, a, b in wells]
        for q in pieces(t0-over, t1+over, v0-over, v1+over, cut): s.box3(*q, z1-band, z1, col, 'cast')
        for q in pieces(t0-over+.25, t1+over-.25, v0-over+.25, v1+over-.25, cut): s.flat(*q, z1+.02, z1+.02, roof, 'membrane')
    def lift(s, t, v, z1, z0=None, w=1.25, l=1.25, col=FRAME):
        """A lift tower in glass with a steel frame."""
        g = s.low(t-l, t+l, v-w, v+w)-.3 if z0 is None else z0
        for a, b in (((t-l, v-w), (t+l, v-w)), ((t+l, v-w), (t+l, v+w)), ((t+l, v+w), (t-l, v+w)), ((t-l, v+w), (t-l, v-w))): s.glaze(b, a, g, z1-.35, 2.6, rows=np.arange(3., z1-g-1, 3.), both=False, r=.08, frame=col)
        s.box3(t-l-.1, t+l+.1, v-w-.1, v+w+.1, z1-.35, z1, col, 'steel')
    # ---- stairs
    def flight(s, t0, z0, t1, z1, v0, v1, esc=False, rails=True, solid=.35):
        """Steps from (t0, z0) up or down to (t1, z1) between v0 and v1; esc: an escalator."""
        if z1 < z0: t0, z0, t1, z1 = t1, z1, t0, z0
        f = 1 if t1 > t0 else -1
        if esc: s.quad([(t0, v0, z0), (t1, v0, z1), (t1, v1, z1), (t0, v1, z0)], (74, 78, 82), 'steel', (0, 0, 1))
        else:
            n = max(2, round((z1-z0)/.35)); T, Z = np.linspace(t0, t1, n+1), np.linspace(z0, z1, n+1)          # two real steps in one
            for i in range(n): s.quad([(T[i], v0, Z[i]), (T[i], v1, Z[i]), (T[i], v1, Z[i+1]), (T[i], v0, Z[i+1])], EDGE, 'cast', (-f, 0, 0)); s.flat(T[i], T[i+1], v0, v1, Z[i+1], Z[i+1], FLOOR, 'cast')
        s.quad([(t0, v0, z0-solid), (t1, v0, z1-solid), (t1, v1, z1-solid), (t0, v1, z0-solid)], UNDER, 'cast', (0, 0, -1))
        for v, k in ((v0, -1), (v1, 1)):
            s.quad([(t0, v, z0-solid), (t1, v, z1-solid), (t1, v, z1), (t0, v, z0)], EDGE, 'cast', (0, k, 0))
            if rails:
                if esc: [s.quad([(t0, v+x*.04, z0), (t1, v+x*.04, z1), (t1, v+x*.04, z1+.95), (t0, v+x*.04, z0+.95)], (118, 130, 134), 'glass', (0, x, 0)) for x in (-1, 1)]
                s.tube((t0, v, z0+1.), (t1, v, z1+1.), .05, DARK if esc else FRAME, 'steel', 4)
                if not esc: [s.tube((lerp(t0, t1, x), v, lerp(z0, z1, x)), (lerp(t0, t1, x), v, lerp(z0, z1, x)+1.), .03, FRAME, 'steel', 3) for x in np.linspace(0, 1, max(2, round(abs(t1-t0)/1.6))+1)]; s.tube((t0, v, z0+.5), (t1, v, z1+.5), .025, FRAME, 'steel', 3)
    def ways(s, t0, z0, t1, z1, v0, v1):
        """A stair and an escalator side by side."""
        w = v1-v0
        if w < 2.6: return s.flight(t0, z0, t1, z1, v0, v1)
        s.flight(t0, z0, t1, z1, v0, v1-1.3); s.flight(t0, z0, t1, z1, v1-1.15, v1, esc=True)
    def down(s, top, f, v0, v1, foot=None, lobby=None, steep=.62):
        """A stair and an escalator from the platform at t = top through its stairwell, in direction f, to the ground (or a floor at height lobby) at t = foot; glass round it under the platform. -> where it runs, for the roof of the hall below: hall(wells=...)."""
        c = (v0+v1)/2; F = s.floor(top)-.02; g = lambda t: s.g(t, c)+.1 if lobby is None else lobby
        if foot is None:
            foot = top+f*9.
            for _ in range(4): foot = top+f*(F-g(foot))/steep
        z = g(foot); s.ways(foot, z, top, F, v0, v1); s.box3(*sorted((top, top-f*.35)), v0, v1, F-.5, F, CONC, top=FLOOR); lo = lambda t, v: float(np.interp(t*f, (top*f, foot*f), (F-.45, z-.45))); hi = lambda t, v: s.floor(t)-.55
        a, b = sorted((top-f*.3, min(max(foot, s.pa), s.pb))); x, y = v0-.2, v1+.2; s.glaze((b, x), (a, x), lo, hi, 2.4, both=False); s.glaze((a, y), (b, y), lo, hi, 2.4, both=False); return top, F, foot, z, x, y
    def door(s, t, v, dt=0, dv=1, z=None, w=2.4, h=2.5):
        """A dark doorway in the wall at (t, v), one goes in in the direction (dt, dv). Its place goes into the card ("exits"): there pipeline/life/rides_folk.py lets people go in and come out."""
        z = s.floor(t) if z is None else z; a, b = (t-dv*w/2, v+dt*w/2), (t+dv*w/2, v-dt*w/2); o = lambda p, k=.05: (p[0]-dt*k, p[1]-dv*k); s.quad([(*o(a), z), (*o(b), z), (*o(b), z+h), (*o(a), z+h)], (20, 22, 24), 'cast', (-dt, -dv, 0))
        for p, q in (((*o(a), z), (*o(a), z+h)), ((*o(b), z), (*o(b), z+h)), ((*o(a), z+h), (*o(b), z+h))): s.tube(p, q, .07, FRAME, sides=4)
        s.exits.append([round(float(x), 2) for x in (*s.A(t-dt*.65, v-dv*.65), z, *s.A(t+dt*.9, v+dv*.9))])
    def zigzag(s, t, f, v0, v1, z=None, run=4.2, drop=2.1):
        """An open emergency stair from the platform's end at t down to the ground, going out in direction f and back."""
        z = s.floor(t) if z is None else z; g = s.g(t+f*run/2, (v0+v1)/2); m = (v0+v1)/2; k = max(1, round((z-g)/drop)); h = (z-g)/k; s.box3(t, t+f*1.2, v0, v1, z-.2, z, CONC) if f > 0 else s.box3(t-1.2, t, v0, v1, z-.2, z, CONC); a, b = t+f*1.2, t+f*(1.2+run)
        for i in range(k):
            lane = (v0, m-.05) if i % 2 == 0 else (m+.05, v1); p, q = (a, b) if i % 2 == 0 else (b, a); s.flight(p, z-i*h, q, z-(i+1)*h, *lane, solid=.2)
            if i < k-1: e = f if i % 2 == 0 else -f; x, y = sorted((q, q+e*1.2)); s.box3(x, y, v0, v1, z-(i+1)*h-.2, z-(i+1)*h, CONC); s.tube((q+e*1.2, v0, z-(i+1)*h+1), (q+e*1.2, v1, z-(i+1)*h+1), .04, FRAME, 'steel', 4)
        for v in (v0, v1): s.tube((b+f*1.1, v, g-.6), (b+f*1.1, v, z-h), .12, FRAME, 'steel', 6)
    def slope(s, t0, t1, v0, v1, roof, floor=None, col=ZINC, thick=.3, sides='lr', bay=2.4, rows=(), mat='metal', under=WOOD, doors=()):
        """A covered way: a roof along the points roof = [(t, z), ...] and glass sides down to floor(t, v) (None: the ground); doors: openings in them, (side, t or v of the middle, floor, width)."""
        T, Z = zip(*roof); h = lambda t, v=0: float(np.interp(t, T, Z)); f = floor or (lambda t, v: s.g(t, v)-.3); K = [x for x in T if t0 < x < t1]; K = [t0, *K, t1]
        for a, b in zip(K[:-1], K[1:]): s.box3(a, b, v0-.2, v1+.2, (h(a)-thick, h(b)-thick), (h(a), h(b)), col, mat); s.flat(a, b, v0, v1, h(a)-thick-.02, h(b)-thick-.02, under, 'oak', -1)
        for k, v, x in (('l', v0, -1), ('r', v1, 1)):
            if k in sides:
                for a, b in zip(K[:-1], K[1:]): s.wall(*(((a, v), (b, v)) if x > 0 else ((b, v), (a, v))), f, lambda t, v: h(t)-thick, [(u, v, *r) for o, u, *r in doors if o == k and a <= u < b], bay=bay, rows=rows, both=False)
        for k, t in (('a', t0), ('b', t1)):
            if k in sides: s.wall(*(((t, v0), (t, v1)) if k == 'a' else ((t, v1), (t, v0))), f, h(t)-thick, [(t, u, *r) for o, u, *r in doors if o == k], bay=2., rows=rows, both=False)
        return h
    # ---- the steel hoops of 1985
    def hoop(s, t, vl, vr, top, foot, turn=1.4, half=.42, deep=.62, r=.075, col=WHITE, lace=1.5):
        """A three-chord truss that goes up on one side, over the tracks and down on the other, with round corners."""
        arc = [(turn-turn*np.sin(q), turn-turn*np.cos(q)) for q in np.radians((90, 60, 30, 0))]; P = [(vl, foot), *[(vl+x, top-y) for x, y in arc], *[(vr-x, top-y) for x, y in arc[::-1]], (vr, foot)]; P = np.array(P); c = np.array([(vl+vr)/2, top-turn-2.])
        d = np.diff(P, axis=0); d /= np.hypot(*d.T)[:, None]; n = np.c_[d[:, 1], -d[:, 0]]; N = np.array([n[0], *[(a+b)/(1+a@b) for a, b in zip(n[:-1], n[1:])], n[-1]]); Q = P+N*deep                                  # inwards
        for a, b, p, q in zip(P[:-1], P[1:], Q[:-1], Q[1:]):
            for x in (-half, half): s.tube((t+x, *a), (t+x, *b), r, col, 'steel', 5)
            s.tube((t, *p), (t, *q), r, col, 'steel', 5); k = max(1, round(np.hypot(*(b-a))/lace))
            for i in range(k):
                u, w, z = a+(b-a)*i/k, a+(b-a)*(i+1)/k, p+(q-p)*(i+.5)/k
                for x in (-half, half): s.tube((t+x, *u), (t, *z), r*.45, col, 'steel', 3); s.tube((t, *z), (t+x, *w), r*.45, col, 'steel', 3)
                s.tube((t-half, *u), (t+half, *u), r*.45, col, 'steel', 3)
    # ---- roofs
    def roof(s, T, V, band, stiff=(1., .3), crease=((), ()), tilt=0.):
        """The roof the scan sees: heights at the nodes T x V (V: the same v everywhere, or a function of t) of a sheet laid through its points between band[0] and band[1] (heights, or functions of (t, v)). stiff: how hard it is to bend along t and along v; crease: node numbers where it may fold."""
        T = np.asarray(T, float); W = np.array([V(t) for t in T] if callable(V) else [V]*len(T), float); f = lambda x: x(s.t, s.v) if callable(x) else x; k = (s.t >= T[0]) & (s.t <= T[-1]); lo, hi = f(band[0]), f(band[1]); k &= (s.z > lo) & (s.z < hi); t, v, z = s.t[k], s.v[k], s.z[k]
        i = np.clip(np.searchsorted(T, t, 'right')-1, 0, len(T)-2); a = (t-T[i])/(T[i+1]-T[i]); w = W[i]*(1-a)[:, None]+W[i+1]*a[:, None]; k = (v >= w[:, 0]) & (v <= w[:, -1]); t, v, z, i, a, w = t[k], v[k], z[k], i[k], a[k], w[k]; j = np.clip((w <= v[:, None]).sum(1)-1, 0, w.shape[1]-2); b = (v-np.take_along_axis(w, j[:, None], 1)[:, 0])/(np.take_along_axis(w, j[:, None]+1, 1)-np.take_along_axis(w, j[:, None], 1))[:, 0]
        nt, nv = W.shape; N = nt*nv; id_ = lambda i, j: i*nv+j; J = np.stack([id_(i, j), id_(i+1, j), id_(i, j+1), id_(i+1, j+1)], 1); B = np.stack([(1-a)*(1-b), a*(1-b), (1-a)*b, a*b], 1); R = np.zeros((N, N)); D = np.sqrt(max(len(z), 1)/N)
        def bend(ids, x, k): r = np.zeros(N); h0, h1 = x[1]-x[0], x[2]-x[1]; r[ids[0]], r[ids[1]], r[ids[2]] = 1/h0, -1/h0-1/h1, 1/h1; r *= k*D*10; R[:] += np.outer(r, r)
        for p in range(1, nt-1):
            for q in range(nv): p in crease[0] or bend([id_(p-1, q), id_(p, q), id_(p+1, q)], T[p-1:p+2], stiff[0])
        for p in range(nt):
            for q in range(1, nv-1): q in crease[1] or bend([id_(p, q-1), id_(p, q), id_(p, q+1)], W[p, q-1:q+2], stiff[1])
        for p in range(nt-1):                                                                        # the bend across the track hardly changes along it: carries the shape over parts the scan missed
            for q in range(nv-1): r = np.zeros(N); r[[id_(p, q), id_(p+1, q), id_(p, q+1), id_(p+1, q+1)]] = 1, -1, -1, 1; R += np.outer(r, r)*(.02*D)**2
        u = np.ones(len(z)); zm = np.median(z)
        for _ in range(8):
            M = R+np.eye(N)*1e-6; y = np.zeros(N)
            for p in range(4):
                np.add.at(y, J[:, p], u*B[:, p]*(z-zm))
                for q in range(4): np.add.at(M, (J[:, p], J[:, q]), u*B[:, p]*B[:, q])
            Z = np.linalg.solve(M, y); e = z-zm-(Z[J]*B).sum(1); u = 1/(1+(e/.12)**2)**2
        return Roof(s, T, W, Z.reshape(nt, nv)+zm+tilt, float(np.median(abs(e))) if len(e) else 9.)
    def finish(s, slug, name, replaces=(), size=None, extra_decks=(), turn=35, mats=('membrane', 'oak', 'metal'), across=None, **more):
        """Writes the model and its card. across: (v0, v1) the station takes up, or a list of (t0, t1, v0, v1), 40 m long or longer. The bridges leave out 20 m on either side of a card's line; where another track or road is nearer than that, the lines are laid across the track instead, one every 40 m or less, and only this width is left out."""
        smooth(s.m, turn, mats, roofs=True); (ROOT/'landmarks'/slug).mkdir(exist_ok=True); r = lambda *p: [round(float(x), 1) for x in p]; across = [(*s.span, *across)] if across is not None and np.ndim(across) == 1 else across; D = [*([r(*s.A(s.span[0]), *s.A(s.span[1]))] if across is None else [r(*s.A(t, v0), *s.A(t, v1)) for a, b, v0, v1 in across for t in np.linspace(a+20, b-20, int(np.ceil((b-a)/40-.01)))]), *[r(*s.A(*a), *s.A(*b)) for a, b in extra_decks]]; e, n = s.A(sum(s.span)/2, float(np.mean(s.tracks)))
        more |= ({} if getattr(s, 'nodeck', False) else {'decks': D})|({'exits': s.exits} if s.exits else {}); card(slug, name, e, n, size or round(s.span[1]-s.span[0]+20), replaces, covers=plan(s.m), **more); s.m.write(slug, f'{int(e//1500)*1500}_{int(n//1500)*1500}')
def zip2(L): return [np.array((a, b)) for a, b in zip(L[:-1], L[1:])]

class Roof:
    def __init__(s, st, T, W, Z, miss): s.st, s.T, s.W, s.Z, s.miss = st, T, W, Z, miss
    def __call__(s, t, v):
        t = min(max(t, s.T[0]), s.T[-1]); i = min(max(int(np.searchsorted(s.T, t, 'right'))-1, 0), len(s.T)-2); a = (t-s.T[i])/(s.T[i+1]-s.T[i]); return float(np.interp(v, s.W[i]*(1-a)+s.W[i+1]*a, s.Z[i]*(1-a)+s.Z[i+1]*a))
    def edge(s, t, k): i = min(max(int(np.searchsorted(s.T, t, 'right'))-1, 0), len(s.T)-2); a = (t-s.T[i])/(s.T[i+1]-s.T[i]); return float(s.W[i, k]*(1-a)+s.W[i+1, k]*a)
    def draw(s, thick=.3, top=PALE, under=WOOD, edge=FRAME, mats=('membrane', 'oak', 'steel'), cols=None, only=None):
        """cols: which strips between v nodes to draw (all); only: a test of (t, v) for each field."""
        nt, nv = s.W.shape
        for j0, j1 in cols or [(0, nv-1)]: surf(s.st.m, lambda u, w: s.st.A(s.T[round(u*(nt-1))], s.W[round(u*(nt-1)), j0+round(w*(j1-j0))], s.Z[round(u*(nt-1)), j0+round(w*(j1-j0))]), nt-1, j1-j0, thick, top, under, edge, mats)
        return s
    def ribs(s, ts, drop=.45, r=.14, col=WOOD, mat='oak', sides=4, v=None):
        """Beams under the roof across the track."""
        for t in ts:
            i = min(max(int(np.searchsorted(s.T, t, 'right'))-1, 0), len(s.T)-2); a = (t-s.T[i])/(s.T[i+1]-s.T[i]); V = s.W[i]*(1-a)+s.W[i+1]*a; V = V if v is None else np.r_[v[0], V[(V > v[0]+.3) & (V < v[1]-.3)], v[1]]
            for p, q in zip(V[:-1], V[1:]): s.st.tube((t, p, s(t, p)-drop), (t, q, s(t, q)-drop), r, col, mat, sides)
    def props(s, ts, v, r=.14, col=WHITE, drop=.35, fork=0., foot=None):
        """Posts from the platform up to the roof; fork: metres the two arms reach out along v."""
        for t in ts:
            z = foot if foot is not None else s.st.floor(t); h = s(t, v)-drop
            if fork: k = lerp(z, h, .55); s.st.tube((t, v, z), (t, v, k), r, col); [s.st.tube((t, v, k), (t, v+x*fork, s(t, v+x*fork)-drop), r*.8, col) for x in (-1, 1)]
            else: s.st.tube((t, v, z), (t, v, h), r, col)
