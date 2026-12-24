"""Where trains run: ways through the mapped tracks, laid onto the rails as they are drawn. For pipeline/life/rides.py."""
import heapq, numpy as np, geopandas as gpd, shapely
from scipy.linalg import solveh_banded
from scipy.ndimage import label, median_filter
from pipeline.common.grid import WORK
from pipeline.common.scan import city
from pipeline.life.rides_cast import Drawn, Rails, along, lines_of, world
def region(): return shapely.union_all([shapely.box(e, n, e+1500, n+1500) for e, n in (map(int, t.split('_')) for t in city())])
def net(lines):
    """Tracks as a graph: {node: [(next node, points, heading there, heading at its end, length)]}."""
    E, key = {}, lambda c: (round(c[0], 1), round(c[1], 1))
    for g in shapely.get_parts(shapely.union_all(shapely.force_2d(lines))):
        c = shapely.get_coordinates(g)
        if g.length < .05: continue
        for q in (c, c[::-1]): l = shapely.LineString(q); a, b = np.array(l.interpolate(min(8, g.length)).coords[0])-q[0], q[-1]-np.array(l.interpolate(max(g.length-8, 0)).coords[0]); E.setdefault(key(q[0]), []).append((key(q[-1]), q, a/np.hypot(*a), b/np.hypot(*b), g.length))
    return E
def way(E, a, b, turn=.7):
    """The shortest way a train can take from the node nearest to a to the one nearest to b, no switch taken the wrong way round -> (n, 2)."""
    N = np.array(list(E)); near = lambda p: tuple(N[np.argmin(np.hypot(*(N-p).T))].tolist()); H, seen, par, B, n = [(0., 0, near(a), 0, None)], set(), {}, near(b), 0; best = {}
    while H:
        d, _, u, k, h = heapq.heappop(H)
        if (u, k) in seen: continue
        seen.add((u, k))
        if u == B:
            out, s = [], (u, k)
            while s in par: q, s = par[s]; out.append(q)
            return np.concatenate([q if i == 0 else q[1:] for i, q in enumerate(out[::-1])])
        for v, q, h0, h1, l in E[u]:
            if h is not None and h0@h < turn: continue
            s = (v, id(q))
            if s in seen or best.get(s, 1e18) <= d+l: continue
            n += 1; best[s] = d+l; par[s] = (q, (u, k)); heapq.heappush(H, (d+l, n, v, id(q), h1))
    raise ValueError(f'no way from {a} to {b}')
def smooth(z, w, lam):
    """Least bent line through the heights z with weights w; what sticks out counts less."""
    n = len(z); u = w.copy()
    for _ in range(6):
        A = np.zeros((3, n)); A[2] = u+1e-7; A[2, 0] += lam; A[2, 1] += 5*lam; A[2, 2:-2] += 6*lam; A[2, -2] += 5*lam; A[2, -1] += lam; A[1, 1] = A[1, -1] = -2*lam; A[1, 2:-1] = -4*lam; A[0, 2:] = lam; f = solveh_banded(A, u*z); u = w*np.minimum(1, .02/np.maximum(abs(f-z), 1e-9))
    return f
def bed(cand, ground, steep, step=2., fine=.1):
    """The height of a railway: the way through the drawn rails (cand: lists of (off, height)) and the ground that never climbs more than `steep`. A deck that some other bridge's height was given is passed by. -> heights to 10 cm"""
    known = [y for c in cand for _, y in c]+[g for g in ground if np.isfinite(g)]; lo, hi = min(known)-25, max(known)+2; n = int((hi-lo)/fine)+1; H = lo+np.arange(n)*fine; r = max(int(round(steep*step/fine)), 1); cost, back = np.zeros(n), np.zeros((len(cand), n), 'i1'); pad = np.full(r, 1e9)
    for i, c in enumerate(cand):
        w = np.stack([np.r_[pad, cost, pad][r+k:r+k+n]+.004*abs(k) for k in range(-r, r+1)]); j = w.argmin(0); back[i] = j-r; cost = w[j, np.arange(n)]; u = np.ones(n)
        if np.isfinite(ground[i]): u[abs(H-ground[i]) < .2] = .45
        for v, y in c: u[abs(H-y) < .12] = min(.1*abs(v), .2)
        cost = cost+u
    k = int(cost.argmin()); out = np.zeros(len(cand))
    for i in range(len(cand)-1, -1, -1): out[i] = H[k]; k = min(max(k+int(back[i, k]), 0), n-1)
    return out
class Track:
    """A course on rails: d (metres along it), p (map), y (height of the rail head), deep (under ground, out of sight), rail (it lies on drawn rails), off (how far right of the mapped line)."""
    def __init__(s, c, D, H, dug, steep=.07, step=2., wrong=()):
        s.d, p, t = along(c, step); x = world(p); r = np.c_[t[:, 1], -t[:, 0]]; s.cand = H.under(p, t); bare = np.array([not c for c in s.cand]); edge = np.flatnonzero(np.diff(np.r_[0, bare, 0]))
        for a, b in zip(edge[::2], edge[1::2]):          # two stations have their rails 2 m beside the line that leads there: look further where nothing is near for 60 to 400 m
            if 30 <= b-a <= 200:
                more = H.under(p[a:b], t[a:b], 3.6, 2.4)
                if np.mean([bool(c) for c in more]) > .6: s.cand[a:b] = more; print(f'    rails beside the line, {np.nanmedian([c[0][0] for c in more if c]):.1f} m, at {p[(a+b)//2].round()}')
        for e, n, r0, y0 in wrong: s.cand = [[v for v in cs if v[1] < y0] if np.hypot(p[i, 0]-e, p[i, 1]-n) < r0 else cs for i, cs in enumerate(s.cand)]
        some = np.convolve([bool(c) for c in s.cand], np.ones(9), 'same'); s.cand = [c if m > 4 else [] for c, m in zip(s.cand, some)]          # rails go on: a lone pair of strips is something else
        q, k, h = D.pairs(x[:, 0], x[:, 1]); k = D.of('terrain', 'streets')[k]; s.ground = np.full(len(p), np.nan); np.fmax.at(s.ground, q[k], h[k]); none = np.array([not c for c in s.cand]); i = np.arange(len(p)); a, b = np.maximum.accumulate(np.where(none, -1, i)), np.minimum.accumulate(np.where(none, len(p), i)[::-1])[::-1]; s.dug = shapely.contains_xy(dug, *p.T) | none & ((b-a)*step > 900); g = np.where(s.ground > .4, s.ground+.21, np.nan); s.way = way_ = bed(s.cand, np.where(s.dug, np.nan, g), steep, step)
        near = [min((c for c in cs if abs(c[1]-w) < .35), key=lambda c: abs(c[0]), default=(np.nan, np.nan)) for cs, w in zip(s.cand, way_)]; v, y = np.array(near).T; ok = np.isfinite(y); s.rail = ok; i = np.arange(len(p)); last, nxt = np.maximum.accumulate(np.where(ok, i, -1)), np.minimum.accumulate(np.where(ok, i, len(p))[::-1])[::-1]
        a, b = s.d[np.maximum(last, 0)], s.d[np.minimum(nxt, len(p)-1)]; gap = np.where((last < 0) | (nxt == len(p)), 1e4, b-a); m = np.interp(s.d, s.d[ok], y[ok]); flat = ~ok & ~s.dug & (abs(g-way_) < .3); e = np.minimum(np.where(last < 0, 1e6, s.d-a), np.where(nxt == len(p), 1e6, b-s.d))
        z, w = np.where(ok, y, np.where(flat, g, way_)), np.where(ok, 1., np.where(flat, .03, .004)); tube = ~ok & s.dug & (gap > 700); floor = median_filter(np.nan_to_num(s.ground, nan=20.), 151)-15; z[tube], w[tube] = np.minimum(m, np.maximum(floor, m-e*.055))[tube], .01          # a long tunnel goes down from its portals to 15 m under the streets
        s.y = smooth(z, w, 1.); s.rail_y, s.rail_v = y, v; o = np.interp(s.d, s.d[ok], median_filter(v[ok], 7)); o = np.where(gap > 80, 0, o); s.off = np.convolve(np.pad(o, 2, mode='edge'), np.ones(5)/5, 'valid'); k = ok & (abs(v-s.off) < .3); s.off[k] = v[k]; wide = np.abs(s.off) > 1.4; soft = np.convolve(np.pad(s.off, 10, mode='edge'), np.hanning(23)[1:-1]/np.hanning(23).sum(), 'valid'); m = np.convolve(np.abs(np.diff(wide.astype(float), prepend=wide[0])), np.ones(21), 'same') > 0; s.off[m] = soft[m]          # over to them within 40 m
        s.p = p+r*s.off[:, None]; s.deep = ~ok & (s.ground > s.y+4.6) & (s.dug | (gap > 700)); near = label((s.ground > s.y+2.9) | s.deep)[0]; s.deep = np.isin(near, np.setdiff1d(near[s.deep], 0))          # before a tunnel's mouth no roof skims along under the grass
        s.d = np.r_[0, np.cumsum(np.hypot(*np.diff(s.p, axis=0).T))]
def drawn(lines): A = shapely.union_all([shapely.LineString(c).buffer(5) for c in lines]).intersection(region()); D = Drawn(A, ['bridges', 'landmarks', 'terrain', 'streets']); return D, Rails(D)
