"""Outlines without the noise: nearly square corners made square, steps, notches and fins under STEP removed, curves kept; neighbours that almost touch share one wall."""
import numpy as np, shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
STEP = .6

def polys(g):
    """Every polygon inside any geometry."""
    return [q for p in getattr(g, 'geoms', [g]) for q in (polys(p) if hasattr(p, 'geoms') else [p]) if q.geom_type == 'Polygon' and not q.is_empty]

def biggest(g): return max(polys(g), key=lambda p: p.area, default=Polygon())

def bearing(p):
    """The direction most of the walls run in, 0 to 90 degrees (radians)."""
    c = np.asarray(p.exterior.coords); d = np.diff(c, axis=0); l = np.hypot(*d.T); t = np.arctan2(d[:, 1], d[:, 0]) % (np.pi/2)
    if not len(l) or l.sum() == 0: return 0.
    h = np.abs((t[:, None]-t+np.pi/4) % (np.pi/2)-np.pi/4); w = ((h < .07)*l).sum(1); k = h[int((w*(1+l/l.sum())).argmax())] < .07          # the best supported wall, then the mean of those within 4 degrees
    return float(np.angle((l[k]*np.exp(4j*t[k])).sum())/4 % (np.pi/2))

def turn(c, a):
    """Coordinates in the frame whose x axis runs along `a`."""
    s, k = np.sin(a), np.cos(a); return np.asarray(c)@np.array([[k, -s], [s, k]])

def round_part(c):
    """Edges that belong to a curve: four or more short edges in a row that turn the same way by 3 to 35 degrees each."""
    n = len(c); d = np.roll(c, -1, 0)-c; l = np.hypot(*d.T); t = np.arctan2(d[:, 1], d[:, 0]); bend = (np.roll(t, -1)-t+np.pi) % (2*np.pi)-np.pi; out = np.zeros(n, bool)         # bend[k]: at the end of edge k
    ok = (np.abs(bend) > .05) & (np.abs(bend) < .62) & (np.maximum(l, np.roll(l, -1)) < 9)
    if n < 6 or ok.sum() < 3: return out
    if ok.all(): return ~out
    s = int(np.argmin(ok)); k = 0
    while k < n:
        i = (s+k) % n
        if not ok[i]: k += 1; continue
        m = 0
        while m < n and ok[(i+m) % n] and np.sign(bend[(i+m) % n]) == np.sign(bend[i]): m += 1
        if m >= 3: out[[(i+j) % n for j in range(m+1)]] = True
        k += m
    return out

def ring(c, a, step=STEP):
    """One closed ring (without the repeated end) -> its clean corners, or None. An edge is kept as a line: normal (nx, ny), offset, length."""
    c = turn(c, a); curve = round_part(c); d = np.roll(c, -1, 0)-c; l = np.hypot(*d.T); t = np.arctan2(d[:, 1], d[:, 0]); E = []
    for k in range(len(c)):
        if l[k] < 1e-6: continue
        q = np.round(t[k]/(np.pi/2))*np.pi/2; off = abs(t[k]-q); square = not curve[k] and (off < .14 or l[k] < 1.5 and off < .4 or l[k]*np.sin(off) < .3)
        u = q if square else t[k]; n = np.array([np.round(np.sin(u)), -np.round(np.cos(u))]) if square else np.array([np.sin(u), -np.cos(u)]); m = c[k]+d[k]/2
        E.append([n, float(n@m), float(l[k]), bool(curve[k])])
    def corners():
        P = []
        for (n, o, *_), (m, r, *_) in zip(E[-1:]+E[:-1], E):
            x = n[0]*m[1]-n[1]*m[0]
            if abs(x) < .05: return None
            P.append([(o*m[1]-r*n[1])/x, (n[0]*r-m[0]*o)/x])
        return np.array(P)
    def join():                                                               # neighbours on (nearly) one line, or two parallel ones that meet: one wall
        k = 0
        while k < len(E) and len(E) > 3:
            A, B = E[k-1], E[k]; x = A[0]@B[0]
            if abs(A[0][0]*B[0][1]-A[0][1]*B[0][0]) < .05 and not (A[3] and B[3]):
                if x > 0: w = A[2]+B[2]; E[k-1] = [A[0] if A[2] >= B[2] else B[0], (A[1]*A[2]+x*B[1]*B[2])/w, w, False]; del E[k]
                elif A[2] >= B[2]: A[2] -= B[2]; del E[k]                      # a fin: what sticks out goes
                else: B[2] -= A[2]; del E[k-1 if k else len(E)-1]
                k = 0; continue
            k += 1
    join()
    for _ in range(200):
        P = corners() if len(E) >= 3 else None
        if P is None: return None
        L = np.roll(P, -1, 0)-P; along = np.array([-e[0][1]*v[0]+e[0][0]*v[1] for e, v in zip(E, L)])
        short = [(v, k) for k, v in enumerate(along) if v < step and not (E[k][3] and v > .15)]
        for e, v in zip(E, along): e[2] = max(float(v), .01)
        if not short or len(E) <= 4: break
        del E[min(short)[1]]; join()
    return turn(P, -a) if P is not None and len(P) >= 3 else None

def tidy(p, a=None, step=STEP):
    """A clean outline as near to `p` as its noise. a: the direction to square it to (default: its own)."""
    q = biggest(shapely.make_valid(p).simplify(.12)); a = bearing(q) if a is None else a; r = step/2
    m = biggest(q.buffer(r, join_style='mitre').buffer(-2*r, join_style='mitre').buffer(r, join_style='mitre'))                 # fills notches, cuts fins
    if m.area > .9*q.area: q = orient(m.simplify(.05), 1.)
    else: q = orient(q, 1.)
    try:
        e = ring(np.asarray(q.exterior.coords)[:-1], a, step); h = [ring(np.asarray(i.coords)[:-1], a, step) for i in q.interiors if Polygon(i).area > 6]
        if e is not None:
            out = Polygon(e, [i for i in h if i is not None])
            if out.is_valid and .9 < out.area/max(p.area, 1e-6) < 1.12 and out.hausdorff_distance(q) < max(1.2, .06*np.sqrt(p.area)): return orient(out, 1.)
    except (ValueError, shapely.errors.GEOSException): pass
    return orient(q, 1.)

def honest(p):
    """Without corners that are none: repeated ones, ones on a straight wall, and spikes of no width."""
    def loop(c):
        c = [np.asarray(x) for x in c]; k = 0; still = 0
        while len(c) > 3 and still <= len(c):
            k %= len(c); a, b, d = c[k-1], c[k], c[(k+1) % len(c)]; u, v = b-a, d-b; lu, lv = np.hypot(*u), np.hypot(*v); x = abs(u[0]*v[1]-u[1]*v[0])
            if min(lu, lv) < .02 or x < .004*max(lu, lv) or u@v < 0 and x < .03*max(lu, lv): del c[k]; still = 0; k -= 1
            else: k += 1; still += 1
        return c
    e = loop(np.asarray(p.exterior.coords)[:-1])
    if len(e) < 3: return Polygon()
    q = Polygon(e, [h for h in (loop(np.asarray(i.coords)[:-1]) for i in p.interiors if Polygon(i).area > 1) if len(h) > 2]); return orient(q if q.is_valid else biggest(shapely.make_valid(q)), 1.)

def lines_of(p):
    """(corner, next corner, unit direction, length) of a polygon's outer walls."""
    c = np.asarray(p.exterior.coords); a, b = c[:-1], c[1:]; d = b-a; l = np.hypot(*d.T); return a, b, d/np.maximum(l, 1e-9)[:, None], l

def share_walls(G, reach=.7):
    """Outlines, most trusted first. Where a wall faces a neighbour's within `reach`, or runs into it, it moves onto the neighbour's line; what still overlaps goes to the first."""
    G = list(G); tree = shapely.STRtree(G); done = np.zeros(len(G), bool); W = [None]*len(G)
    for i, g in enumerate(G):
        near = [j for j in tree.query(g.buffer(reach+.1)) if done[j] and not G[j].is_empty]; done[i] = True
        if near and not g.is_empty:
            a, b, d, l = lines_of(g); n = np.c_[d[:, 1], -d[:, 0]]; off = (n*a).sum(1); new = off.copy(); dirs = n.copy(); took = np.zeros(len(a), bool)
            for j in near:
                if W[j] is None: W[j] = lines_of(G[j])
                A, B, D, L = W[j]
                for k in np.flatnonzero(l > 1.2):
                    face = np.flatnonzero((D@d[k] < -.985) & (L > 1.2))
                    if not len(face): continue
                    t0, t1 = (A[face]-a[k])@d[k], (B[face]-a[k])@d[k]; lap = np.minimum(np.maximum(t0, t1), l[k])-np.maximum(np.minimum(t0, t1), 0); gap = ((A[face]+B[face])/2-a[k])@n[k]
                    ok = np.flatnonzero((lap > .4*min(l[k], 6)) & (gap < reach) & (gap > -1.2))
                    if not len(ok) or took[k]: continue
                    m = face[ok[int(lap[ok].argmax())]]; dirs[k] = -np.array([D[m][1], -D[m][0]]); new[k] = dirs[k]@A[m]; took[k] = True
            if took.any():
                P = []
                for k in range(len(a)):
                    n0, o0, n1, o1 = dirs[k-1], new[k-1], dirs[k], new[k]; x = n0[0]*n1[1]-n0[1]*n1[0]
                    P.append(a[k] if abs(x) < .1 else [(o0*n1[1]-o1*n0[1])/x, (n0[0]*o1-n1[0]*o0)/x])
                q = Polygon(P, g.interiors)
                if q.is_valid and .75 < q.area/g.area < 1.3: g = q
            hit = [G[j] for j in near if g.intersects(G[j])]
            if hit:
                cut = g.difference(shapely.union_all(hit))
                if cut.area < g.area-.05: cut = cut.buffer(-.25, join_style='mitre').buffer(.25, join_style='mitre').intersection(cut)
                g = orient(biggest(cut), 1.) if not cut.is_empty and polys(cut) else Polygon()
            G[i] = honest(g) if not g.is_empty else g
    return G
