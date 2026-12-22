"""Roofs of ordinary buildings from a small set of real roof shapes: flat, lean-to, gable, hip, half-hip, hip with a flat top, gables that cross, each fitted to the scan with one pitch for all its
slopes, level eaves and a level ridge. A building is cut along straight lines into parts with a roof of their own (porch, extension), then gets the dormers the scan shows.
All in the building's own frame: u along its main walls, v across. A roof part (Part) is a box and planes z = a+bu+cv; its height is the lowest of its planes, the building's the highest of its parts."""
import numpy as np, shapely
from shapely.geometry.polygon import orient
from pipeline.buildings.shape import polys
from dataclasses import dataclass, field
CAP = .5                                 # metres: an error beyond this is a tree or something else, and counts no more
DORMER = 1.2

@dataclass
class Part:
    box: tuple                           # u0, u1, v0, v1 of the roof's edge (may reach outside the outline)
    planes: np.ndarray                   # (n, 3)
    kind: str = 'flat'
    pitch: float = 0.
    ridge: int = -1                      # the axis the ridge runs along: 0 = u, 1 = v, -1 = none
    wall: tuple = None                   # the same for its walls
    poly: object = None                  # its outline, where that is not a box
    top: bool = False                    # sits on another part (dormer): its walls start at that roof
    extra: dict = field(default_factory=dict)
    def z(s, u, v): return (s.planes[:, 0]+np.multiply.outer(u, s.planes[:, 1])+np.multiply.outer(v, s.planes[:, 2])).min(-1)
    def has(s, u, v, box=None):
        if s.poly is not None: return shapely.contains_xy(s.poly, u, v)
        b = box or s.box; return (u >= b[0]) & (u <= b[1]) & (v >= b[2]) & (v <= b[3])

def height(parts, u, v, wall=False):
    """Highest part over each point; -inf where there is none."""
    out = np.full(np.shape(u), -np.inf)
    for p in parts: k = p.has(u, v, p.wall if wall and p.wall else None); out[k] = np.maximum(out[k], p.z(u[k], v[k]))
    return out

def rects(poly, small=1.8):
    """The largest boxes that fit into an outline, biggest first: (u0, u1, v0, v1)."""
    c = np.asarray(poly.exterior.coords); xs, ys = (merged(c[:, i]) for i in (0, 1))
    if len(xs) > 14 or len(ys) > 14: xs, ys = (thin(x) for x in (xs, ys))
    mx, my = (xs[1:]+xs[:-1])/2, (ys[1:]+ys[:-1])/2; U, V = np.meshgrid(mx, my, indexing='ij'); shapely.prepare(poly); inn = shapely.contains_xy(poly, U, V)
    S = np.zeros((len(xs), len(ys)), int); S[1:, 1:] = inn.cumsum(0).cumsum(1); i0, i1 = np.triu_indices(len(xs), 1); j0, j1 = np.triu_indices(len(ys), 1)
    full = S[i1][:, j1]-S[i0][:, j1]-S[i1][:, j0]+S[i0][:, j0] == np.multiply.outer(i1-i0, j1-j0); a, b = np.nonzero(full)
    R = np.c_[xs[i0[a]], xs[i1[a]], ys[j0[b]], ys[j1[b]]]; R = R[(R[:, 1]-R[:, 0] > small) & (R[:, 3]-R[:, 2] > small)]
    if not len(R): x0, y0, x1, y1 = poly.bounds; return np.array([[x0, x1, y0, y1]])
    R = R[np.argsort(-(R[:, 1]-R[:, 0])*(R[:, 3]-R[:, 2]))]; keep = []
    for r in R:                                                                  # not inside a bigger one
        if not any(k[0] <= r[0]+.05 and k[1] >= r[1]-.05 and k[2] <= r[2]+.05 and k[3] >= r[3]-.05 for k in keep): keep.append(r)
        if len(keep) == 5: break
    return np.array(keep)

def merged(x, tol=.25):
    x = np.sort(x); k = np.r_[True, np.diff(x) > tol]; return np.array([g.mean() for g in np.split(x, np.flatnonzero(k)[1:])])
def thin(x, n=12): return x if len(x) <= n else np.interp(np.linspace(0, len(x)-1, n), np.arange(len(x)), x)

def shapes(poly, R):
    """Candidate roofs of an outline: [(kind, penalty, f(u, v), build(a, p))]: the roof is a+p*f."""
    x0, x1, y0, y1 = R[0]; b = poly.bounds; full = (b[0], b[2], b[1], b[3]); out = []; W = (x1-x0, y1-y0); area = max(poly.area, 1)
    add = lambda kind, pen, f, make: out.append((kind, pen, f, make))
    add('flat', 0., lambda u, v: 0*u, lambda a, p: [Part(full, np.array([[a, 0, 0]]), 'flat')])
    for ax in (0, 1):
        for s in (1, -1):
            pl = lambda a, p, ax=ax, s=s: np.array([[a-p*s*full[2*ax+(s < 0)], p*s*(ax == 0), p*s*(ax == 1)]])
            add('shed', .012, lambda u, v, ax=ax, s=s: s*((u, v)[ax]-full[2*ax+(s < 0)]), lambda a, p, pl=pl, ax=ax: [Part(full, pl(a, p), 'shed', p, 1-ax)])
    for ax in (0, 1):                                                            # gable: ridge along ax, slopes across it
        lo, hi = R[0][2-2*ax], R[0][3-2*ax]; mid = (lo+hi)/2; w = hi-lo; m2 = (full[2-2*ax]+full[3-2*ax])/2
        for off in sorted({0., *(np.round(np.r_[m2-mid, np.array([-.25, -.17, -.09, .09, .17, .25])*w], 2))}, key=abs):
            c = mid+off
            pl = lambda a, p, c=c, ax=ax: np.array([[a+p*c, -p*(ax == 1), -p*(ax == 0)], [a-p*c, p*(ax == 1), p*(ax == 0)]])
            add('gable', .010+.05*abs(off)/w+(.004 if W[ax] < W[1-ax] else 0), lambda u, v, ax=ax, c=c: -np.abs((v, u)[ax]-c), lambda a, p, pl=pl, ax=ax: [Part(full, pl(a, p), 'gable', p, ax)])
    def sides(r, on): return [(s, (0, 1)[i > 1], r[i]) for i, s in ((0, 1), (1, -1), (2, 1), (3, -1)) if on[i]]
    def planes(r, on, a, p, cut=None): return np.array([[a-p*s*c, p*s*(ax == 0), p*s*(ax == 1)] for s, ax, c in sides(r, on)]+([[a+p*cut, 0, 0]] if cut else []))
    def dist(r, on, u, v): return np.min([s*((u, v)[ax]-c) for s, ax, c in sides(r, on)], 0)
    def grow(r): return tuple(full[i] if abs(r[i]-full[i]) < .3 else r[i] for i in range(4))
    all4 = (1, 1, 1, 1); hip = lambda u, v: np.max([np.where((u >= r[0]-.3) & (u <= r[1]+.3) & (v >= r[2]-.3) & (v <= r[3]+.3), dist(r, all4, u, v), -9) for r in R], 0)
    share = ((R[:, 1]-R[:, 0])*(R[:, 3]-R[:, 2])).max()/area; axis = lambda r: int(r[1]-r[0] < r[3]-r[2])
    add('hip', .016, hip, lambda a, p: [Part(grow(r), planes(r, all4, a, p), 'hip', p, axis(r)) for r in R])
    deep = max(min(r[1]-r[0], r[3]-r[2]) for r in R)/2
    for q in (.35, .55, .75): add('hipflat', .026, lambda u, v, q=q: np.minimum(hip(u, v), q*deep), lambda a, p, q=q: [Part(grow(r), planes(r, all4, a, p, q*deep), 'hipflat', p, axis(r)) for r in R])
    r = R[0]
    for on in ((0, 1, 1, 1), (1, 0, 1, 1), (1, 1, 0, 1), (1, 1, 1, 0)): add('halfhip', .02+.05*(1-share), lambda u, v, on=on: dist(r, on, u, v), lambda a, p, on=on: [Part(full, planes(r, on, a, p), 'halfhip', p, 0 if on[2] and on[3] else 1)])
    if len(R) > 1:                                                               # a gable over every wing, one pitch and one eave
        pair = [(1-axis(r), 1-axis(r), axis(r), axis(r)) for r in R]; on = [(0, 0, 1, 1) if axis(r) == 0 else (1, 1, 0, 0) for r in R]
        inside = lambda r, u, v: (u >= r[0]-.3) & (u <= r[1]+.3) & (v >= r[2]-.3) & (v <= r[3]+.3)
        add('gables', .024, lambda u, v: np.max([np.where(inside(r, u, v), dist(r, o, u, v), -9) for r, o in zip(R, on)], 0), lambda a, p: [Part(grow(r), planes(r, o, a, p), 'gable', p, axis(r)) for r, o in zip(R, on)])
    return out

def robust(F, z, w, prior=None):
    """z = a+p*F[k] for every row k, least absolute error beyond trees. -> a, p, error (metres, capped)"""
    K, M = F.shape; W = np.broadcast_to(w, (K, M)); lim = 4.
    r = None
    for it in range(8):
        if r is not None: q = np.abs(r); W = w/np.maximum(q, .05)*np.where(r > 0, q < lim*.7, q < lim); lim = max(lim*.62, .6)
        s, f, zz = W.sum(1)+1e-9, (W*F).sum(1), W@z; ff, fz = (W*F*F).sum(1), (W*F)@z; det = s*ff-f*f
        p = np.where(det > 1e-6*s*s, (s*fz-f*zz)/np.where(det > 1e-6*s*s, det, 1), 0.); p = np.clip(p, 0, 2.2); a = (zz-p*f)/s
        r = z-(a[:, None]+p[:, None]*F)
    return a, p, (w*np.minimum(np.abs(r), CAP)).sum(1)/max(w.sum(), 1e-9)

def best(poly, P, front=None):
    """The roof shape that suits the points (u, v, z, weight) best. front: (axis, 1 if it faces upwards along it) of a strip before a wall: no roof that drains to the wall. -> (error with penalty, parts, error)"""
    R = rects(poly); S = shapes(poly, R); u, v, z, w = P.T
    if len(z) > 360: k = np.linspace(0, len(z)-1, 360).astype(int); u, v, z, w = u[k], v[k], z[k], w[k]
    F = np.array([f(u, v) for *_, f, _ in S], 'f4'); at = z.mean(); a, p, e = robust(F, (z-at).astype('f4'), w.astype('f4')); a = a+at; pen = np.array([s[1] for s in S]); steep = np.array([s[0] != 'flat' for s in S])
    pen = pen+np.where(steep & (p < .05), .03, 0)+np.where(np.array([s[0] == 'shed' for s in S]) & (p > .3), .22*(p-.3)*min(poly.area/40, 1.5), 0)+np.where(steep & (p > 1.45), .05, 0)
    for k in np.argsort(e+pen, kind='stable'):
        q = S[k][3](float(a[k]), float(p[k]))
        if not front or not any(t.pitch > .04 and (t.ridge == 1-front[0] if t.kind != 'shed' else t.planes[0, 1+front[0]]*(1 if front[1] else -1) > -.02 and abs(t.planes[0, 1+front[0]]) > .02) for t in q): break
    return float(e[k]+pen[k]), q, float(e[k])

def clip(poly, box): return shapely.intersection(poly, shapely.box(box[0], box[2], box[1], box[3]))

def cuts_of(poly, P, box):
    """Lines along which the roof jumps, or that continue a corner of the outline: [(axis, position)]."""
    u, v, z, w = P.T; out = []; q = .5; x0, y0, x1, y1 = poly.bounds; nu, nv = int((x1-x0)/q)+1, int((y1-y0)/q)+1
    i, j = np.clip(((u-x0)/q).astype(int), 0, nu-1), np.clip(((v-y0)/q).astype(int), 0, nv-1); k = w > .4; T = np.full((nu, nv), -np.inf); np.maximum.at(T, (i[k], j[k]), z[k]); T[~np.isfinite(T)] = np.nan
    for ax, (A, o, n) in enumerate(((T, x0, nu), (T.T, y0, nv))):
        if n < 7: continue
        L, H = A[:-3], A[3:]; J = np.abs(H-L); seen = np.isfinite(J); jump = np.where(seen, J, 0) > .8; sc = jump.sum(1)/np.maximum(seen.sum(1), 4)*np.sqrt(np.minimum(jump.sum(1)*q/3, 1)); c = o+(np.arange(n-3)+2)*q
        for _ in range(3):
            m = int(sc.argmax())
            if sc[m] < .3: break
            out.append((ax, float(c[m]), float(sc[m]))); sc[max(m-3, 0):m+4] = 0
    co = np.asarray(max(getattr(poly, 'geoms', [poly]), key=lambda g: g.area).exterior.coords)
    for ax in (0, 1):
        lo, hi = poly.bounds[ax], poly.bounds[ax+2]
        for x in merged(co[:, ax], .5):
            if lo+1.4 < x < hi-1.4 and not any(a == ax and abs(c-x) < .3 for a, c, _ in out):
                near = [o for o in out if o[0] == ax and abs(o[1]-x) < .8]
                for o in near: out.remove(o)
                out.append((ax, float(x), max([o[2] for o in near], default=.2)))
    return [o[:2] for o in sorted(out, key=lambda o: -o[2])[:7]]

def split(poly, P, box, depth=3, fee=2.2, front=None):
    """Cut an outline until every piece has one clean roof. -> [(cost, box, poly, points, parts, error)]"""
    s, parts, e = best(poly, P, front); A = poly.area; whole = [(s*A, box, poly, P, parts, e)]
    if depth == 0 or A < 24 or e < .07 or len(P) < 40: return whole
    top = None; fee = fee+.006*A
    for ax, c in cuts_of(poly, P, box):
        lo, hi = list(box), list(box); lo[2*ax+1] = c; hi[2*ax] = c; a, b = clip(poly, lo), clip(poly, hi); k = P[:, ax] <= c
        if min(a.area, b.area) < 5 or min(k.sum(), (~k).sum()) < 10 or min((a.bounds[2+ax]-a.bounds[ax]), (b.bounds[2+ax]-b.bounds[ax])) < 1.3: continue
        a, b = largest(a), largest(b); sa, pa, ea = best(a, P[k], front); sb, pb, eb = best(b, P[~k], front); J = sa*a.area+sb*b.area
        if top is None or J < top[0]: top = (J, (a, P[k], tuple(lo)), (b, P[~k], tuple(hi)))
    if top is None: return whole
    if top[0]+fee > s*A and not (depth == 3 and e > .16): return whole
    two = [x for t in top[1:] for x in split(*t, depth-1, front=front)]
    return two if sum(x[0] for x in two)+fee*(len(two)-1) < s*A else whole

def largest(g): return max(getattr(g, 'geoms', [g]), key=lambda q: q.area)

def dormers(parts, P, poly, limit=4):
    """Small roofs on the slopes where the scan stands above them: [Part]."""
    from scipy import ndimage as ndi
    u, v, z, w = P.T; r = z-height(parts, u, v); q = .5; x0, y0, x1, y1 = poly.bounds; n, m = int((x1-x0)/q)+1, int((y1-y0)/q)+1; out = []
    i, j = np.clip(((u-x0)/q).astype(int), 0, n-1), np.clip(((v-y0)/q).astype(int), 0, m-1); k = (r > .3) & (r < 3.2) & (w > .4); A = np.zeros((n, m)); A[i[k], j[k]] = 1; seen = np.zeros((n, m)); seen[i, j] = 1
    on = ndi.binary_opening(ndi.binary_closing(np.pad(A, 2) > 0, np.ones((3, 3)))[2:-2, 2:-2], np.ones((2, 2))); lab, c = ndi.label(on)
    for t in sorted(range(1, c+1), key=lambda t: -(lab == t).sum())[:limit+2]:
        a, b = np.nonzero(lab == t)
        if len(a) < 10: continue
        bx = [x0+a.min()*q, x0+(a.max()+1)*q, y0+b.min()*q, y0+(b.max()+1)*q]; mid = np.array([(bx[0]+bx[1])/2, (bx[2]+bx[3])/2]); base = [p for p in parts if p.has(*mid[:, None])[0] and p.pitch > .12]
        if not base: continue
        base = max(base, key=lambda p: p.z(*mid[:, None])[0]); g = base.planes[np.argmin(base.planes[:, 0]+base.planes[:, 1:]@mid)]; ax = int(abs(g[2]) > abs(g[1])); up = np.sign(g[1+ax])        # the slope climbs along ax
        if not up or min(bx[1]-bx[0], bx[3]-bx[2]) < DORMER or len(a)*q*q < .55*(bx[1]-bx[0])*(bx[3]-bx[2]): continue
        s = (u > bx[0]) & (u < bx[1]) & (v > bx[2]) & (v < bx[3]); near = s & (r > .15) & (w > .4)
        if near.sum() < 9: continue
        U, Z, W = (u, v)[1-ax][near], z[near], w[near]; S = (u, v)[ax][near]; c0 = (bx[2*(1-ax)]+bx[2*(1-ax)+1])/2; F = np.array([0*U, up*S, -np.abs(U-c0)]); a_, p_, e_ = robust(F, Z, W); e_ = e_+np.array([0, .01, .015])+np.array([0, .3*(p_[1] > .9*base.pitch), .1*(p_[2] < .15)])
        t_ = int(e_.argmin())
        if e_[t_] > .2: continue
        along = lambda c, s1, s0: [c, s1, s0] if ax == 0 else [c, s0, s1]             # plane from: constant, slope along ax, slope across
        pl = np.array([along(a_[0], 0, 0)] if t_ == 0 else [along(a_[1], p_[1]*up, 0)] if t_ == 1 else [along(a_[2]+p_[2]*c0, 0, -p_[2]), along(a_[2]-p_[2]*c0, 0, p_[2])])
        # its roof runs back until it meets the slope; its front stays where the scan has it, or on the wall if that is near
        full = poly.bounds; edge = (full[ax] if up > 0 else full[ax+2]); front = bx[2*ax] if up > 0 else bx[2*ax+1]; front = edge if abs(front-edge) < 1.1 else front; top = pl[:, 0].max()+pl[:, 1+ax].max()*0
        ridge = max(base.planes[:, 0].min(), 0); zt = float(np.max(np.min(pl@np.array([1, *( (front, c0) if ax == 0 else (c0, front))]), 0))); back = (zt-g[0]-g[1+(1-ax)]*c0)/g[1+ax] if t_ != 1 else bx[2*ax+1] if up > 0 else bx[2*ax]
        if t_ == 1: back = (a_[1]-g[0]-g[1+(1-ax)]*c0)/(g[1+ax]-p_[1]*up) if abs(g[1+ax]-p_[1]*up) > .08 else back
        lo_, hi_ = base.box[2*ax], base.box[2*ax+1]; back = float(np.clip(back, max(lo_, front-9), min(hi_, front+9))); d = [min(front, back), max(front, back)]
        if d[1]-d[0] < 1: continue
        bx[2*ax], bx[2*ax+1] = d; before = (w[s]*np.minimum(np.abs(r[s]), CAP)).sum(); new = Part(tuple(bx), pl, ('flat', 'shed', 'gable')[t_], float(p_[t_]), ax if t_ == 2 else 1-ax, top=True)
        after = (w[s]*np.minimum(np.abs(z[s]-np.maximum(z[s]-r[s], new.z(u[s], v[s]))), CAP)).sum(); gain = (before-after)/max(w[s].sum(), 1)*(bx[1]-bx[0])*(bx[3]-bx[2])
        if gain > .8: out.append(new)
        if len(out) == limit: break
    return out

def even(leaves):
    """Parts of one building that nearly agree do agree: pitches within an eighth, eaves within 0.35 m."""
    P = [p for l in leaves for p in l]; S = [p for p in P if p.pitch > .1]
    for i, p in enumerate(S):
        for q in S[:i]:
            if abs(p.pitch-q.pitch) < .13*max(p.pitch, q.pitch) and p.pitch != q.pitch:
                k = q.pitch/p.pitch; c = np.array([(p.box[0]+p.box[1])/2, (p.box[2]+p.box[3])/2]); z = p.planes@np.array([1, *c]); p.planes[:, 1:] *= k; p.planes[:, 0] = z-p.planes[:, 1:]@c; p.pitch = q.pitch; break
    flats = sorted([p for p in P if p.kind == 'flat'], key=lambda p: p.planes[0, 0])
    for p, q in zip(flats, flats[1:]):
        if q.planes[0, 0]-p.planes[0, 0] < .25: q.planes[0, 0] = p.planes[0, 0]

def reach(leaves):
    """A wing's gable runs on into the slope of the part it stands against: its box grows up to that part's ridge, and the higher roof wins (this makes the valleys)."""
    for i, a in enumerate(leaves):
        for j, b in enumerate(leaves):
            if i == j or len(b) != 1 or b[0].ridge < 0 or b[0].pitch < .12 or not a or a[0].pitch < .12: continue
            p = b[0]; ax = p.ridge; q = max(a, key=lambda t: (t.box[1]-t.box[0])*(t.box[3]-t.box[2]))
            for s in (0, 1):                                                     # p's end s along its ridge touches q's near side
                e = p.box[2*ax+s]
                if abs(e-q.box[2*ax+1-s]) > .06: continue
                o = 1-ax; lap = min(p.box[2*o+1], q.box[2*o+1])-max(p.box[2*o], q.box[2*o])
                if lap < .8*(p.box[2*o+1]-p.box[2*o]): continue
                m = np.zeros(2); m[ax] = e+(.05 if s else -.05); m[o] = (p.box[2*o]+p.box[2*o+1])/2; g = q.planes[np.argmin(q.planes[:, 0]+q.planes[:, 1:]@m)]; climb = g[1+ax]*(1 if s else -1)
                if climb < .1: continue
                far = (p.planes[:, 0]+p.planes[:, 1:]@m).min()-(g[0]+g[1:]@m)      # how much higher its ridge is than the slope there
                if far < .1: continue
                d = min(far/climb+.3, q.box[2*ax+1]-q.box[2*ax]); bx = list(p.box); bx[2*ax+s] = e+(d if s else -d); p.box = tuple(bx); p.extra['into'] = (ax, s, e)

def strip(P, b, z0, front):
    """Where a low roof runs along the front of a house: (axis, position, 1 if it lies beyond it), or None. front: the way to the street."""
    ax = int(abs(front[1]) > abs(front[0])); s = int(front[ax] > 0); d = (b[ax+2*s]-P[:, ax])*(1 if s else -1); z = P[:, 2]-z0; k = P[:, 3] > .4; best = None
    for c in np.arange(1.2, 3.5, .3):
        t, u = z[k & (d > .2) & (d < c-.2)], z[k & (d > c+.2) & (d < c+1.4)]
        if len(t) > 7 and len(u) > 7 and 2.3 < np.median(t) < 5.4 and (j := np.median(u)-np.median(t)-.25*np.std(t)-.25*np.std(u)) > (best[0] if best else 1.1): best = (j, c)
    return (ax, b[ax+2*s]-best[1]*(1 if s else -1), s) if best else None

def fit(poly, P, low=None):
    """The roof of an outline from its points (n, 4: u, v, height, weight). low: a strip with a roof of its own (see strip). -> (parts, mean error)"""
    b = poly.bounds; box = (b[0], b[2], b[1], b[3]); L = None
    if low:
        ax, c, s = low; A, B = list(box), list(box); A[2*ax+1-s] = c; B[2*ax+s] = c; g, h = clip(poly, A), clip(poly, B); k = P[:, ax] > c if s else P[:, ax] < c
        if min(g.area, h.area) > 5 and min(k.sum(), (~k).sum()) > 9: L = split(largest(h), P[~k], tuple(B))+split(largest(g), P[k], tuple(A), 1, .5, (ax, s))
    L = L or split(poly, P, box); leaves = []
    for _, bx, g, q, parts, e in L:
        x0, y0, x1, y1 = g.bounds; cell = (max(bx[0], x0), min(bx[1], x1), max(bx[2], y0), min(bx[3], y1))
        for p in parts: p.box = (max(p.box[0], cell[0]), min(p.box[1], cell[1]), max(p.box[2], cell[2]), min(p.box[3], cell[3]))
        leaves.append(parts)
    rest = poly.difference(shapely.union_all([shapely.box(p.box[0], p.box[2], p.box[1], p.box[3]) for l in leaves for p in l]).buffer(.02, join_style='mitre')); own = [p for l in leaves for p in l]
    for g in polys(rest):                                                           # corners the cuts have left without a roof: one of their own, or the neighbour's
        if g.area < .05: continue
        k = shapely.contains_xy(g, P[:, 0], P[:, 1]); b = g.bounds; c = np.array(g.representative_point().coords[0])
        if g.area > 12 and k.sum() > 20: q = best(g, P[k])[1]
        else: near = min(own, key=lambda p: shapely.box(p.box[0], p.box[2], p.box[1], p.box[3]).distance(g)); m = np.clip(c, [near.box[0]+.1, near.box[2]+.1], [near.box[1]-.1, near.box[3]-.1]); z = float(np.median(P[k, 2])) if k.sum() > 8 else float(height([near], m[:1], m[1:])[0]); q = [Part((b[0], b[2], b[1], b[3]), np.array([[z, 0, 0]]))]
        g = orient(g.buffer(.02, join_style='mitre').intersection(poly), 1.); g = g if g.geom_type == 'Polygon' else largest(g); leaves.append([])
        for t in q: t.box = (b[0], b[2], b[1], b[3]); t.poly = g; own.append(t)
        leaves[-1] = q
    size = lambda p: (p.box[1]-p.box[0])*(p.box[3]-p.box[2]); flat = [p for l in leaves for p in l]; tops = np.array([p.planes[:, 0].max() if p.kind == 'flat' else float(height([p], *np.array([[(p.box[0]+p.box[1])/2], [(p.box[2]+p.box[3])/2]]))[0]) for p in flat])
    for p, t in zip(flat, tops):                                                    # a tree or a mast over a corner of the house is no tower
        rest = [(q, z) for q, z in zip(flat, tops) if q is not p]
        if rest and size(p) < .3*sum(map(size, flat)) and size(p) < 30 and t > (m := max(z for _, z in rest))+3.5: p.planes = np.array([[m-.6, 0, 0]]); p.kind, p.pitch, p.ridge = 'flat', 0., -1
    even(leaves); reach(leaves); parts = [p for l in leaves for p in l]; parts += dormers(parts, P, poly)
    u, v, z, w = P.T; r = np.abs(z-height(parts, u, v)); return parts, float((w*np.minimum(r, CAP)).sum()/max(w.sum(), 1e-9))

def common(poly, eave, guess, P=None):
    """The usual roof round here on this outline: guess = (kind, pitch, height of the walls). Its height comes from `eave`, or from the few points there are."""
    kind, pitch, _ = guess or ('gable', .5, 3.); b = poly.bounds; R = rects(poly); pick = [x for x in shapes(poly, R) if x[0] == kind]; pick = min(pick, key=lambda x: x[1])
    if P is None: a = eave if kind != 'gable' else eave+pitch*min(R[0][1]-R[0][0], R[0][3]-R[0][2])/2; return pick[3](a, pitch)
    u, v, z, w = P.T; r = z-pitch*pick[2](u, v); o = np.argsort(r); k = np.cumsum(w[o]); return pick[3](float(r[o][min(np.searchsorted(k, .45*k[-1]), len(o)-1)]), pitch)
