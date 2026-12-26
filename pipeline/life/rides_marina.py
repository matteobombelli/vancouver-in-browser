"""Small boats about their business in every marina and boat basin of the map, for pipeline/life/rides.py. Real: the marinas, their docks and fairways as they are drawn, the water. Invented: the boats, their berths, where they go and when.
Each lies alongside a dock, bow in; backs out, swings round (a turn in three parts), runs out through the fairway to open water, keeps to the right, turns and comes in again. Every way is tried on a map of the drawn docks, moored boats and piles in cells of 1 m, with the hull's real outline."""
import numpy as np, geopandas as gpd, shapely
from scipy.ndimage import distance_transform_edt, label
from skimage.graph import MCP_Geometric
from pipeline.common.grid import WORK
from pipeline.life.rides_clash import abreast
from pipeline.life.rides_move import go
from pipeline.life.rides_sea import Sea, pull, soft
from pipeline.life.rides_track import region
from pipeline.life.rides_water import SIZE, Boat, Course, beside, level, moorings
ONLY = slice(None); RANK = [.03, .1, .24, .4, .5, .58, .66, .72, .74, .76]; FLEET = ['motor', 'tender', 'sloop', 'launch', 'tender', 'motor', 'launch', 'cruiser', 'sloop']; NAME = dict(motor='motor boat', tender='tender', sloop='yacht under motor', launch='launch', cruiser='cruiser'); TURNS = [600, 720, 900, 1200, 1800, 3600]
def basins():
    """-> [(name, polygon, metres of dock)], neighbours that share their water as one."""
    g = gpd.read_parquet(WORK/'vec/osm_land_use.parquet'); g = g[g['class'].eq('marina')]; g = g[g.intersects(region())]; pier = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet'); pier = pier[pier['class'].eq('pier')]; out = []
    for q in shapely.get_parts(shapely.union_all(g.geometry.buffer(12).values)): m = pier[pier.intersects(q)]; k = g[g.intersects(q)]; out.append((next((n for n in k.name if isinstance(n, str)), 'boat basin'), q, float(m.geometry.length.sum())))
    return sorted(out, key=lambda b: -b[2])
def clear(sea, p, t, L, W, room=.3):
    """Does a hull fit at these places (map), bow towards t?"""
    n = np.c_[t[:, 1], -t[:, 0]]; u = np.linspace(-.5, .5, max(int(L/.8), 4))*(L+2*room); v = np.array([-.5, 0, .5])*(W+2*room); q = p[:, None, None]+t[:, None, None]*u[None, :, None, None]+n[:, None, None]*(v[None, None, :, None]*np.where(abs(u) > .4*L, .7, 1)[None, :, None, None])
    i, j = ((q[..., 1]-sea.n)/sea.k).astype(int), ((q[..., 0]-sea.e)/sea.k).astype(int); ok = (i >= 0) & (j >= 0) & (i < sea.free.shape[0]) & (j < sea.free.shape[1]); return (ok & sea.free[np.clip(i, 0, sea.free.shape[0]-1), np.clip(j, 0, sea.free.shape[1]-1)]).all((1, 2))
def fits(sea, p, L, W, room=.3): t = np.gradient(p, axis=0); return clear(sea, p, t/np.maximum(np.hypot(*t.T), 1e-9)[:, None], L, W, room).all()
def quarter(c, a, b, R):
    """From c, looking along a, a quarter of a circle until one looks along b."""
    q = np.linspace(0, np.pi/2, 9)[:, None]; return c+R*np.sin(q)*a+R*(1-np.cos(q))*b
class Basin:
    def __init__(s, polygon, rng, far=330):
        x0, y0, x1, y1 = polygon.bounds; s.rng = rng; s.sea = Sea((x0-far, y0-far, x1+far, y1+far)); [s.sea.stamp(q) for q in moorings()]; s.d = distance_transform_edt(s.sea.free); s.poly = polygon; s.used = []; s.known = {}; I = np.argwhere(s.d > 1); P = s.map(I); s.inside = I[shapely.contains_xy(polygon.buffer(8), *P.T)]
        lab = label(s.d > 2.2)[0]; k = lab[tuple(s.inside.T)]; s.lab, s.one = lab, np.bincount(k[k > 0]).argmax() if (k > 0).any() else 0
    def map(s, I): return np.c_[I[:, 1]+.5+s.sea.e, I[:, 0]+.5+s.sea.n]
    def deep(s, p): i, j = ((p[..., 1]-s.sea.n)).astype(int), ((p[..., 0]-s.sea.e)).astype(int); return s.d[np.clip(i, 0, s.d.shape[0]-1), np.clip(j, 0, s.d.shape[1]-1)]
    def berths(s, L, W, n=60):
        """Free places alongside a dock -> [(middle, bow)]."""
        k = s.inside[(abs(s.d[tuple(s.inside.T)]-W/2-.9) < .6) & (s.lab[tuple(s.inside.T)] == s.one)]; out = []
        if not len(k): return out
        for c in s.map(k[s.rng.permutation(len(k))[:600]]):
            a = np.radians(np.arange(0, 180, 7.5)); t = np.c_[np.sin(a), np.cos(a)]; line = s.deep(c+t[:, None]*np.linspace(-.5, .5, 5)[None, :, None]*L); ok = (line.max(1) < W/2+1.9) & (line.min(1) > W/2+.2); ok[ok] = clear(s.sea, np.repeat(c[None], ok.sum(), 0), t[ok], L, W, .15)
            if ok.any() and all(np.hypot(*(c-u)) > 9+L for u in s.used): i = np.flatnonzero(ok)[np.ptp(line[ok], 1).argmin()]; out += [(c, t[i]), (c, -t[i])]
            if len(out) >= n: break
        return out
    def goals(s, W, near):
        """Four places to turn round: open water outside, or for a tender the widest of the fairways; each with the cheapest ways there from everywhere."""
        if (near, W > 2.7) not in s.known:
            half = (3.3 if W > 2.7 else 2.4 if not near else 1.6)/2+.55; R = 5. if near else 11.; ok = s.d > half; cost = np.where(ok, 1+16*np.maximum(1-s.d/9, 0)**2, -1); one = label(s.d > (R+W+1.5))[0]; k = (one > 0) & (s.lab == s.one); I = np.argwhere(k); got = []
            if len(I):
                far = shapely.distance(s.poly, shapely.points(s.map(I))); I = I[far < 25 if near and (far < 25).any() else (far > 35) & (far < 280) if ((far > 35) & (far < 280)).any() else far > -1]
                for c in I[s.rng.permutation(len(I))[:4]]: m = MCP_Geometric(cost); m.find_costs([tuple(c)]); got.append((s.map(c[None])[0], m))
            s.known[near, W > 2.7] = (half, R, got)
        return s.known[near, W > 2.7]
    def ways(s, W, near, home):
        """-> [(way from home to a turning place, the circle there)]; those out of reach or too far are left out."""
        half, R, got = s.goals(W, near); q = np.argwhere(s.d[(w := s.window(home, 4))] > half)+[w[0].start, w[1].start]; out = []
        if not len(q): return out
        h = tuple(q[np.hypot(*(s.map(q)-home).T).argmin()])
        for x, m in got:
            try: r = np.array(m.traceback(h), float)[::-1]
            except ValueError: continue
            if 30 < len(r)*1.15 < 560: out.append((s.map(pull(r, s.d, half)), R))
        s.rng.shuffle(out); return out
    def window(s, p, r): i, j = int(p[1]-s.sea.n), int(p[0]-s.sea.e); return np.s_[max(i-r, 0):i+r+1, max(j-r, 0):j+r+1]
    def trip(s, kind, paint):
        """-> a Boat, or None where there is no room for one."""
        L, W = SIZE[kind]; near = kind == 'tender'
        for c, bow, way, R in ((c, bow, way, R) for c, bow in s.berths(L, W) for way, R in s.ways(W, near, c-bow*(.75*L+1))):
            S = soft(np.r_[[c], way], 1.4+.18*L, 1.); g = np.r_[0, np.cumsum(np.hypot(*np.diff(S, axis=0).T))]                     # from the berth out
            for q in np.arange(L*1.1, min(g[-1]-3*L, L*1.1+90), 2.5):                                                             # where it swings round: the first place with room
                i = int(np.searchsorted(g, q)); t = S[max(i-2, 0)]-S[i+2]; t /= np.hypot(*t); r = max(.55*L, 2.2); j = int(np.searchsorted(g, q+2*r))
                if j >= len(S)-5 or np.hypot(*(S[j]-(S[i]-2*r*t))) > .8: continue                                                  # straight enough here
                for side in (-1, 1):
                    b = side*np.array([t[1], -t[0]]); E = S[i]-r*b-r*t; arc = quarter(E, b, t, r); back = np.r_[arc[:-1], S[i::-1]]; back = soft(back, .8, .8); turn = quarter(E, b, -t, r)
                    if not fits(s.sea, back[3:], L, W, .2): continue
                    n = len(S); wide = np.minimum(np.maximum((g-g[j])/18, 0), 1)*np.minimum(level(np.maximum(s.deep(S)-W/2-.9, 0), 9), 2.6 if near else 4.); wide = np.maximum(wide, np.maximum(1-(g[-1]-g)/40, 0)**1.5*np.minimum(R, np.maximum(s.deep(S)-W/2-1, 0)))
                    o, h = beside(S, wide)[j:], beside(S[::-1], wide[::-1]); m = (o[-1]+h[0])/2; u = o[-1]-m; f = np.r_[0:np.pi:12j][1:-1, None]; e = (S[-1]-S[-4]); e /= np.hypot(*e); F = soft(np.r_[turn[:-1], o, m+np.cos(f)*u+np.sin(f)*e*np.hypot(*u), h], 1.2+.12*L, 1.)
                    if fits(s.sea, F[3:], L, W, .2): return s.boat(kind, paint, back, F, c)
        return None
    def boat(s, kind, paint, back, F, c):
        s.used.append(c); B, C = Course(back), Course(F); top = float(s.rng.uniform(1.7, 2.5)); room = np.minimum.accumulate(np.minimum(s.deep(C.p), 30)[::-1])[::-1]*0+s.deep(C.p); slow = lambda q: np.interp(q, C.d, np.clip(.9+(room-2)*.16, .9, top))
        a = go(B.p, B.d, B.d[-1], 0., top=.8, a=.12, side=.25, long=0); a = np.r_[a, [[a[-1, 0]+3, a[-1, 1], 0]]]; b = go(C.p, C.d, 0., C.d[-1], top=top, a=.18, side=.3, long=0, limit=slow); b[:, 0] += a[-1, 0]; T = next((t for t in TURNS if t > b[-1, 0]+40), None)
        if T is None: s.used.pop(); return None
        return Boat(NAME[kind], [(kind, 0.)], [(B, 1, a), (C, 1, np.r_[b, [[T, C.d[-1], 0.]]])], T, paint=paint)
def marinas(say=print):
    """-> [(Boat, None)], three to eight in each."""
    A = basins()[ONLY]; out = []
    def one(k):
        name, q, docks = A[k]; b = Basin(q, np.random.default_rng(100+k)); n = int(np.clip(round(docks/420)+3, 5, 10)); got = []
        if not b.one: return got, f'    {name}: no water'
        for i in range(n):
            x = b.trip(FLEET[(i+k) % len(FLEET)], i+k) or b.trip('tender', i+k)
            if x: x.rank, x.home = RANK[i], (k, q.centroid.x, q.centroid.y); got.append(x)
        return got, f'    {name[:34]:34s} {q.centroid.x:.0f},{q.centroid.y:.0f}  docks {docks:.0f} m  boats {len(got)} of {n}  under way {sum((x.legs[1][2][-2, 0])/x.T for x in got):.1f} at a time'
    for got, line in abreast(one, range(len(A)), 0): out += [(x, None) for x in got]; say(line)
    return out
