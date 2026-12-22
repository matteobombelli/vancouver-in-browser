"""Covered front porches: a low roof strip on the street side of a house stands on posts instead of walls. reconstruct.py says where; the floor is on a level with the house's, so it is built when the pavement's height is known.
data/work/G5/SRC_porches.parquet, one row a porch: bid, geometry (its floor), floor, roof (height of the floor and of the lowest point under the roof), foot (ground at the stairs), x, y (middle of the gap for the stairs, on the floor's front edge), nx, ny (outwards from there), width (of the gap)."""
import numpy as np, shapely
from pipeline.buildings.solid import tri
RAIL, POST = .92, .16

def box(c, d, n, w, t, z0, z1, ends=True):
    """An upright beam or post: c middle in plan, d along, n across, w long, t thick. No bottom."""
    a, b = d*w/2, n*t/2; r = [c-a-b, c+a-b, c+a+b, c-a+b] if d[0]*n[1]-d[1]*n[0] > 0 else [c-a+b, c+a+b, c+a-b, c-a-b]; F = []
    for k in range(4):
        if not ends and k % 2: continue
        p, q = r[k], r[(k+1) % 4]; F.append((True, *tri([np.array([[*p, z0], [*q, z0], [*q, z1], [*p, z1]])])))
    F.append((True, *tri([np.array([[*p, z1] for p in r])]))); return F

def build(x, high, H):
    """x['open'] = dict(ring: floor corners a, b (front, seen from the street left to right is b to a), c, d; plane: underside of the roof, z = p0+p1 e+p2 n) -> (painted faces, faces like the wall, row)"""
    o = x['open']; a, b, c, d = (np.asarray(v, float) for v in o['ring']); u = (b-a)/np.hypot(*(b-a)); L = np.hypot(*(b-a)); n = np.array([u[1], -u[0]]); D = np.hypot(*(d-a)); pl = o['plane']; under = lambda p: pl[0]+p@pl[1:]; rng = np.random.default_rng(x['bid']+3)
    t = np.linspace(.2, L-.2, 7); front = H(*(a+np.multiply.outer(t, u)+n*.3).T); foot = float(np.median(front)); low = float(min(front.min(), H(*np.array([a, b, c, d]).T).min())); roof = float(min(under(a), under(b)))
    floor = float(np.clip(x['ground']+high+.3, foot+.18, max(min(foot+1.25, roof-2.05), foot+.18))); w = min(1.5, L-1.) if L > 2.6 else L-.5; at = L/2 if L < 3.6 else float(np.clip(L*[.5, .3, .7][rng.integers(3)], w/2+.35, L-w/2-.35))
    ring = np.array([a, b, c, d]); F, S = [], []; F.append((True, *tri([np.c_[ring if shapely.Polygon(ring).exterior.is_ccw else ring[::-1], np.full(4, floor)]])))
    for p, q in ((a, b), (b, c), (d, a)): S.append((True, *tri([np.array([[*p, low-.4], [*q, low-.4], [*q, floor], [*p, floor]])])))
    posts = [.12, L-.12]+([at-w/2-.1, at+w/2+.1] if L > 3.6 else []); posts = sorted(p for i, p in enumerate(posts) if all(abs(p-q) > .5 for q in posts[:i])); solid = rng.random() < .45
    for s in posts: m = a+u*s-n*.1; F += box(m, u, n, POST+.06*solid, POST+.06*solid, floor, float(under(m)))
    ends = [(a-n*.1, b-n*.1)]; F += box((a+b)/2-n*.1, u, n, L-.05, .12, roof-.02-float(np.clip(roof-floor-2.6, .18, .8)), roof-.02) if L > 2.4 and abs(under(a)-under(b)) < .05 else []
    runs = [(a+u*.12-n*.1, a+u*(at-w/2-.1)-n*.1), (a+u*(at+w/2+.1)-n*.1, a+u*(L-.12)-n*.1), (a+u*.1-n*.15, d+u*.1), (b-u*.1-n*.15, c-u*.1)]
    for p, q in runs:
        l = np.hypot(*(q-p))
        if l < .4 or floor-foot < .3 and not solid: continue
        v = (q-p)/l; m = (p+q)/2; k = np.array([-v[1], v[0]])
        if solid: S += box(m, v, k, l, .12, floor, floor+RAIL-.05, False); F += box(m, v, k, l, .17, floor+RAIL-.05, floor+RAIL, False)
        else: F += box(m, v, k, l, .07, floor+RAIL-.06, floor+RAIL, False)+box(m, v, k, l, .05, floor+.1, floor+.15, False); F += [f for s in np.arange(.45, l-.2, .45) for f in box(p+v*s, v, k, .035, .035, floor+.12, floor+RAIL-.05)[:4]]
    e = a+u*at; return F, S, dict(bid=x['bid'], geometry=shapely.Polygon(ring), floor=floor, roof=roof, foot=float(H(*(e+n*.3)[:, None])[0]), x=float(e[0]), y=float(e[1]), nx=float(n[0]), ny=float(n[1]), width=float(w))
