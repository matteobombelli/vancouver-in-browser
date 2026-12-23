"""Roof parts (house.py) -> walls and roof faces that fit together, with eaves. Everything in the building's own frame; a face is (is_wall, points, triangles, normal)."""
import numpy as np, shapely
from mapbox_earcut import triangulate_float64
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from pipeline.buildings.shape import polys, biggest, turn
THICK, LIP = .16, .2                     # the soffit lies this far under the roof's surface; height of the fascia
BIG = 1e3

def tri(rings):
    """Rings of a flat polygon in space -> (points, triangles, normal), seen from the side where the first ring runs anticlockwise."""
    p = np.concatenate(rings); r = rings[0]-rings[0][0]; n = np.cross(r, np.roll(r, -1, 0)).sum(0); l = np.linalg.norm(n)
    if l < 1e-6: return None
    n /= l; a = int(np.argmax(abs(n))); q = np.delete(p-p[0], a, 1); t = triangulate_float64(q, np.cumsum([len(x) for x in rings]).astype('uint32')).reshape(-1, 3)
    if len(t) == 0: return None
    if np.dot(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]).sum(0), n) < 0: t = t[:, ::-1]
    return p, t, n

def inset(poly, by):
    """The outline with every outer wall moved in by its own distance."""
    c = np.asarray(poly.exterior.coords)[:-1]; d = np.roll(c, -1, 0)-c; l = np.hypot(*d.T); d = d/l[:, None]; n = np.c_[d[:, 1], -d[:, 0]]; o = (n*c).sum(1)-by; P = []
    for k in range(len(c)):
        x = n[k-1, 0]*n[k, 1]-n[k-1, 1]*n[k, 0]
        P.append(c[k]-n[k]*by[k] if abs(x) < .1 else [(o[k-1]*n[k, 1]-o[k]*n[k-1, 1])/x, (n[k-1, 0]*o[k]-n[k, 0]*o[k-1])/x])
    q = Polygon(P, [np.asarray(h.coords)[::-1] for h in poly.interiors] if len(poly.interiors) else None)
    if q.is_valid and q.area > .4*poly.area and shapely.contains_properly(poly.buffer(.01), q): return orient(q, 1.)
    m = float(np.median(by)); g = poly.buffer(-m, join_style='mitre'); g = max(polys(g), key=lambda x: x.area, default=poly) if m > 0 else poly
    return orient(g if g.area > .4*poly.area else poly, 1.)

def half(c, b):
    """The half-plane c0+c1 u+c2 v >= 0 as a big box within bounds b; None if all of it, empty if none."""
    n = np.hypot(c[1], c[2]); x = np.array([(b[0]+b[2])/2, (b[1]+b[3])/2]); D = np.hypot(b[2]-b[0], b[3]-b[1])/2+1
    v = c[0]+c[1]*x[0]+c[2]*x[1]
    if v >= n*D: return None
    if v <= -n*D or n < 1e-9: return Polygon() if v < 0 else None
    g = np.array([c[1], c[2]])/n; t = np.array([-g[1], g[0]]); m = x-g*v/n; return Polygon([m-t*3*D, m-t*3*D+g*5*D, m+t*3*D+g*5*D, m+t*3*D])

def above(part, plane, lift=0.):
    """Differences part's planes - plane, as linear functions: the part is higher where all are positive."""
    return part.planes-plane-np.array([lift, 0, 0])

def region(g, funcs):
    for f in funcs:
        if g.is_empty: break
        h = half(f, g.bounds)
        if h is not None: g = areas(g).intersection(h)
    return areas(g)
def areas(g):
    """Only what has an area: two shapes may also share a line or a point."""
    return g if g.geom_type in ('Polygon', 'MultiPolygon') else shapely.MultiPolygon(polys(g))

def lines_along(parts, A, B, side, dom):
    """For the segment A-B moved `side` metres to its left: per part the stretch that lies in its box and its planes as z = a+b*s."""
    L = np.hypot(*(B-A)); d = (B-A)/L; n = np.array([-d[1], d[0]]); a = A+n*side; out = []
    for p in parts:
        if p.poly is not None:
            g = shapely.LineString([a, a+d*L]).intersection(p.poly)
            for q in getattr(g, 'geoms', [g]):
                if q.geom_type == 'LineString' and q.length > 1e-3: t = (np.asarray(q.coords)[[0, -1]]-a)@d; out.append((t.min(), t.max(), p.planes[:, 0]+p.planes[:, 1:]@A, p.planes[:, 1:]@d))
            continue
        b = getattr(p, dom) or p.box; lo, hi = 0., L
        for ax in (0, 1):
            if abs(d[ax]) < 1e-9:
                if not b[2*ax] <= a[ax] <= b[2*ax+1]: hi = -1
            else: t = sorted(((b[2*ax]-a[ax])/d[ax], (b[2*ax+1]-a[ax])/d[ax])); lo, hi = max(lo, t[0]), min(hi, t[1])
        if hi-lo > 1e-3: out.append((lo, hi, p.planes[:, 0]+p.planes[:, 1:]@A, p.planes[:, 1:]@d))
    return out

def breaks(F, L):
    a = np.concatenate([f[2] for f in F]) if F else np.zeros(0); b = np.concatenate([f[3] for f in F]) if F else np.zeros(0); i, j = np.triu_indices(len(a), 1); db = b[j]-b[i]
    with np.errstate(all='ignore'): x = np.where(np.abs(db) > 1e-6, (a[i]-a[j])/db, -1)
    x = np.sort(np.r_[0, L, [f[0] for f in F], [f[1] for f in F], x[(x > 0) & (x < L)]]); return x[np.r_[True, np.diff(x) > 2e-3]]

def envelope(F, x):
    """Highest of the parts F over the stretches between x: height at both ends (n, 2), -inf where there is none."""
    m = (x[1:]+x[:-1])/2; out = np.full((len(m), 2), -np.inf); best = np.full(len(m), -np.inf)
    for lo, hi, a, b in F:
        Z = a[:, None]+np.multiply.outer(b, m); k = Z.argmin(0); z = np.where((m > lo) & (m < hi), Z[k, np.arange(len(m))], -np.inf); w = z > best; best[w] = z[w]
        out[w] = np.c_[a[k]+b[k]*x[:-1], a[k]+b[k]*x[1:]][w]
    return out

def lean(c):
    """A chain of (s, z) without points on a straight line."""
    c = [q for i, q in enumerate(c) if i == 0 or np.hypot(*(np.array(q)-c[i-1])) > 2e-3]; k = 1
    while k < len(c)-1:
        (a, b), (m, n), (e, f) = c[k-1:k+2]; l = np.hypot(e-a, f-b)
        if abs((e-a)*(n-b)-(f-b)*(m-a)) < 4e-3*max(l, 1e-6): del c[k]
        else: k += 1
    return c

def panel(A, B, low, high):
    """An upright face over A-B (outside on the right) between two chains of (s, z)."""
    d = (B-A)/np.hypot(*(B-A)); ring = [*low, *high[::-1]]; ring = [q for i, q in enumerate(ring) if np.hypot(*(np.array(q)-ring[i-1])) > 1e-3]
    if len(ring) < 3: return None
    s = np.array(ring); return tri([np.c_[A+np.multiply.outer(s[:, 0], d), s[:, 1]]])

def walls(ring, parts, z0, over):
    """Outer walls of one ring, their tops under the roof. over: overhang above each wall (0: the wall meets the roof's surface)."""
    c = np.asarray(ring)[:-1]; out = []
    for k in range(len(c)):
        A, B = c[k], c[(k+1) % len(c)]; L = np.hypot(*(B-A))
        if L < .02: continue
        F = lines_along(parts, A, B, .03, 'wall'); x = breaks(F, L); E = envelope(F, x)-(THICK if over[k] > .05 else 0); bad = ~np.isfinite(E[:, 0])
        if bad.all(): continue
        E[bad] = E[~bad].min(); top = lean([q for a, b, (y, w) in zip(x[:-1], x[1:], np.maximum(E, z0+.3)) for q in ((a, y), (b, w))])
        if (f := panel(A, B, [(0., z0), (L, z0)], top)): out.append((True, *f))
    return out

def sides(b): return [(0, 0, b[0]), (0, 1, b[1]), (1, 0, b[2]), (1, 1, b[3])]

def settle(O, parts, over):
    """Walls of upper parts stand back under their own eaves; lower roofs run on to those walls. Sets p.wall and widens p.box."""
    b = O.bounds; full = (b[0]-1, b[2]+1, b[1]-1, b[3]+1); new = []; shapely.prepare(O)
    for p in parts:
        if p.poly is not None: new.append((p.box, p.box)); continue
        w, r = list(p.box), list(p.box); into = p.extra.get('into')
        for ax, s, c in sides(p.box):
            k = 2*ax+s; sg = 1 if s else -1; edge = b[ax+2*s]
            if (c-edge)*sg > -.02: w[k] = r[k] = full[k]; continue
            if into and into[:2] == (ax, s): continue
            if p.top:
                if abs(c-edge) > .6: w[k] = c-sg*.15
                else: w[k] = r[k] = full[k]
                continue
            if over <= .05: continue
            t = np.linspace(p.box[2-2*ax]+.1, p.box[3-2*ax]-.1, 9); uv = (np.full(9, c+sg*.05), t) if ax == 0 else (t, np.full(9, c+sg*.05)); inn = shapely.contains_xy(O, *uv); h = np.full(9, -np.inf)
            for q in parts:
                if q is not p and not q.top: m = q.has(*uv); h[m] = np.maximum(h[m], q.z(uv[0][m], uv[1][m]))
            m = inn & np.isfinite(h)
            if not m.any(): continue
            d = float(np.median(p.z(uv[0][m], uv[1][m])-h[m]))
            if d > .5: w[k] = c-sg*over
            elif d < -.5: w[k] = r[k] = c+sg*over; p.extra['under'] = True
        new.append((tuple(w), tuple(r)))
    for p, (w, r) in zip(parts, new): p.wall, p.box = w, r

def steps(P, parts, over):
    """Walls between a part and the lower roofs beside it."""
    W = []; b = P.bounds
    rim = P.boundary.buffer(.02)
    def edges(p):                                                                  # its sides inside the building, the part on their left
        if p.poly is not None:
            for r in (p.poly.exterior, *p.poly.interiors):
                c = np.asarray(r.coords); e = shapely.linestrings(np.stack([c[:-1], c[1:]], 1)); off = shapely.covers(rim, e); part = shapely.crosses(rim, e)
                for k in np.flatnonzero(~off):
                    if not part[k]: yield c[k], c[k+1]; continue
                    for l in getattr(d := e[k].difference(rim), 'geoms', [d]):              # the stretch that leaves the outer wall
                        if l.length > .05: yield tuple(np.asarray(l.coords)[[0, -1]])
            return
        for ax, s, c0 in sides(p.wall):
            if not b[ax]+.02 < c0 < b[ax+2]-.02: continue
            q = np.array([(c0, p.wall[2]), (c0, p.wall[3])] if ax == 0 else [(p.wall[0], c0), (p.wall[1], c0)]).clip([b[0]-1, b[1]-1], [b[2]+1, b[3]+1]); g = shapely.LineString(q).intersection(P)
            for l in getattr(g, 'geoms', [g]):
                if l.geom_type != 'LineString' or l.length < .1 or rim.covers(l): continue
                A, B = np.asarray(l.coords)[[0, -1]]; d = B-A
                yield (B, A) if (d[1] if ax == 0 else -d[0])*(1 if s else -1) < 0 else (A, B)
    for n, p in enumerate(parts):
            for A, B in edges(p):
                own = lines_along([p], A, B, .03, 'wall'); beside = [lines_along(q, A, B, .03, 'wall') for q in (parts[:n], parts[n+1:])]; F = lines_along([q for q in parts if q is not p], A, B, -.03, 'wall')
                if not own or not (F or any(beside)): continue
                x = breaks(own+F+beside[0]+beside[1], np.hypot(*(B-A))); H, G, before, after = envelope(own, x), envelope(F, x), *[envelope(q, x) for q in beside]; i = 0
                top = (H.mean(1) > before.mean(1)+.01) & (H.mean(1) > after.mean(1)-.01); G = np.where(np.isfinite(G), G, np.maximum(before, after)); H = H-(THICK if over or p.top else 0)            # of the roofs that share this edge only the highest has a wall, down to the one outside
                up = top & np.isfinite(H[:, 0]) & np.isfinite(G[:, 0]) & (H.mean(1) > G.mean(1)+.03)
                while i < len(up):
                    if not up[i]: i += 1; continue
                    j = i
                    while j+1 < len(up) and up[j+1]: j += 1
                    lo = lean([q for m in range(i, j+1) for q in ((x[m], G[m, 0]-.04), (x[m+1], G[m, 1]-.04))]); hi = lean([q for m in range(i, j+1) for q in ((x[m], max(H[m, 0], G[m, 0]-.04)), (x[m+1], max(H[m, 1], G[m, 1]-.04)))])
                    if (f := panel(A, B, lo, hi)): W.append((True, *f))
                    i = j+1
    return W

def open_edges(F, z0, least, seam=0.):
    """Edges of roofs that drop more than `least` metres to the roof beside them or to the ground z0 without a full wall under them. -> (n, 6: middle, direction in plan, slope), length, height at the foot, drop, share of the wall that is missing. seam: a point this near the line between two roofs lies on them"""
    W = [f for f in F if f[0] and np.hypot(*f[3][:2]) > .5]; roofs = [f for f in F if not f[0] and f[3][2] > .05]; A = [np.zeros((0, 6))]
    for _, p, t, n in roofs:                                                       # the rim: edges of one triangle only
        e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).astype(int), 1); u, c = np.unique(e, axis=0, return_counts=True); u = u[c == 1]; a, b = p[u[:, 0]], p[u[:, 1]]; k = np.hypot(*(b-a)[:, :2].T) > .3; A.append(np.c_[(a+b)[k]/2, (b-a)[k]])
    A = np.concatenate(A); L = np.hypot(A[:, 3], A[:, 4]); out = np.c_[A[:, 4], -A[:, 3]]/np.maximum(L, 1e-9)[:, None]*.08; low = np.full((2, len(A)), float(z0))
    for _, p, t, n in roofs:
        g = shapely.union_all(shapely.polygons(p[t][:, :, :2]))
        for s, o in ((0, out), (1, -out)): q = A[:, :2]+o; m = shapely.contains_xy(g.buffer(seam) if seam else g, *q.T); low[s, m] = np.maximum(low[s, m], (p[0, 2]-((q-p[0, :2])@n[:2])/n[2])[m])
    low = low.min(0); drop = A[:, 2]-low; i = np.flatnonzero(drop > least); A, L, drop, low = A[i], L[i], drop[i], low[i]; ok = np.zeros((3, len(A)), bool)
    for _, p, _, n in W:
        tan = np.array([-n[1], n[0]])/np.hypot(*n[:2]); near = np.flatnonzero(np.abs((A[:, :2]-p[0, :2])@n[:2]) < .75)
        if not len(near): continue
        g = Polygon(np.c_[(p[:, :2]-p[0, :2])@tan, p[:, 2]]).buffer(.06); u = (A[near, :2]-p[0, :2])@tan
        for s, f in enumerate((.2, .5, .8)): ok[s, near] |= shapely.contains_xy(g, u, low[near]+f*drop[near])
    return A, L, low, drop, (~ok).mean(0)

def solid(O, parts, z0, by=None, porch=None):
    """O: outline of the roof's edge; by: how far each outer wall stands back under it; porch: a part whose roof stands on posts, without walls.
    -> dict(faces: walls, then the roof within the walls; roof: the roof with its overhang; trim: fascias and soffits; outline: the walls' outline; open: the porch's floor)"""
    c = np.asarray(O.exterior.coords); n = len(c)-1; by = np.zeros(n) if by is None else np.asarray(by, float); over = float(np.median(by[by > .05])) if (by > .05).any() else 0.; P = inset(O, by) if over else O
    parts = [p for p in parts if p.box[1]-p.box[0] > .2 and p.box[3]-p.box[2] > .2]; settle(O, parts, over); bx = lambda b: shapely.box(b[0], b[2], b[1], b[3]); floor = None; T = P
    if porch is not None and porch in parts:
        floor = biggest(P.intersection(bx(porch.wall))); rest = biggest(P.difference(bx(porch.wall))); floor, P = (floor, orient(rest, 1.)) if rest.area > .6*P.area and floor.area > 2 else (None, P)
    ends = shapely.linestrings(np.stack([c[:-1], c[1:]], 1))
    q = np.asarray(P.exterior.coords); near = shapely.distance(shapely.points((q[1:]+q[:-1])/2)[:, None], ends).min(1); W = walls(q, parts, z0, np.where(near > .05, over, 0.))
    for h in P.interiors: W += walls(orient(Polygon(h), 1.).exterior.coords[::-1], parts, z0, np.zeros(len(h.coords)))
    W += steps(P, parts, over); Rk = [p.poly or O.intersection(bx(p.box)) for p in parts]; strip = O.difference(T) if over else None; Wk = [p.poly or T.intersection(bx(p.wall)) for p in parts]
    Sub = [w.union(r.intersection(strip)) for w, r in zip(Wk, Rk)] if over else Wk
    roof, inner, trim = [], [], []; edge = list(ends[by > .05]) if over else []
    for k, p in enumerate(parts):
        if p.poly is not None: p.wall = p.box
        free = []                                                                    # edges of this roof that stand out over a lower one
        for (ax, s, c0), (*_, w0) in zip(sides(p.box), sides(p.wall)):
            if (c0-w0)*(1 if s else -1) > .05: free.append(shapely.LineString([(c0, p.box[2]), (c0, p.box[3])] if ax == 0 else [(p.box[0], c0), (p.box[1], c0)]))
        line = shapely.multilinestrings(free+edge) if free or edge else None
        for m, pl in enumerate(p.planes):
            g = big = region(Rk[k], [q-pl for i, q in enumerate(p.planes) if i != m])       # big: runs on under a higher roof where that saves corners; nobody sees it there
            for j, q in enumerate(parts):
                if j == k or g.is_empty: continue
                h = region((Wk if p.extra.get('under') else Sub)[j].intersection(g), above(q, pl, -.01 if j < k else .01))
                if h.is_empty or h.area <= 1e-3: continue
                g = areas(g.difference(h))
                if over and (cut := areas(big.difference(h).simplify(.004))) is not None and shapely.get_num_coordinates(cut) <= shapely.get_num_coordinates(big): big = cut
            lift = lambda c, dz=0.: np.c_[c, pl[0]+c@pl[1:]+dz]
            for i in polys(g.intersection(P)) if over else []:
                i = orient(i.simplify(.004), 1.)
                if i.area > .05 and (t := tri([lift(np.asarray(r.coords)[:-1]) for r in (i.exterior, *i.interiors)])): inner.append((False, *t))
            for f in polys(big if over else g):
                f = f.simplify(.004)
                if f.area < .05 or f.buffer(-.04).is_empty: continue
                f = orient(f, 1.); rings = [np.asarray(r.coords)[:-1] for r in (f.exterior, *f.interiors)]
                if (t := tri([lift(r) for r in rings])): roof.append((False, *t))
                if line is None: continue
                hung = False
                for r in rings:
                    b = np.roll(r, -1, 0)
                    for e in np.flatnonzero(shapely.dwithin(line, shapely.points((r+b)/2), .02) & (np.hypot(*(b-r).T) > .05)):
                        A, B = r[e], b[e]; za, zb = lift(np.array([A, B]))[:, 2]; hung = True
                        if (t := tri([np.array([[*A, za-LIP], [*B, zb-LIP], [*B, zb], [*A, za]])])): trim.append((True, *t))
                if hung and (t := tri([lift(r[::-1], -THICK) for r in rings])): trim.append((True, *t))
    A, _, low, drop, part = open_edges(W+(inner if over else roof), z0, .8)
    for a, z, d in zip(A[part > .3], low[part > .3], drop[part > .3]):              # where two outlines all but coincide a wall may be missing
        v = a[3:5]; h = a[5]/2; f = tri([np.array([[*(a[:2]-v/2), z-.04], [*(a[:2]+v/2), z-.04], [*(a[:2]+v/2), z+d+h], [*(a[:2]-v/2), z+d-h]])]); W += [(True, *f)] if f else []
    return dict(faces=W+(inner if over else roof), roof=roof, trim=trim, outline=P, open=floor)

def placed(faces, a, c):
    """Out of the building's frame, into the map."""
    out = []
    for w, p, t, n in faces: p = p.copy(); p[:, :2] = turn(p[:, :2], -a)+c; out.append((w, p, t, np.r_[turn(n[:2], -a), n[2]]))
    return out
