"""Shapes shared by job L5's landmarks, on top of kit.Mesh. Map metres; angles are degrees counter-clockwise from east."""
import json, pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from kit import Mesh, ROOT
from pipeline.common.ground import height
from pipeline.common.grid import SRC, LEAF, WORK

def ground(e, n):
    """-> g(x, y) = bare ground height, for things near (e, n)."""
    f = height(f'{int(e//SRC)*SRC}_{int(n//SRC)*SRC}'); return lambda x, y: float(f([x], [y])[0])

def turn(a):
    """Unit vectors along and across a heading a (degrees ccw from east)."""
    a = np.radians(a); return np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])

def ring(c, rx, ry, a=0, n=8, z=None):
    u, v = turn(a); c = np.array([c[0], c[1], c[2] if z is None else z], float); t = (np.arange(n)+.5)*2*np.pi/n
    return [c+u*rx*np.cos(q)+v*ry*np.sin(q) for q in t]

def loft(M, rings, col, m=0, bottom=False, top=True, cols=None):
    """Skin over a stack of equal-length rings (convex, going counter-clockwise)."""
    cen = [np.mean(r, 0) for r in rings]
    for k, (A, B) in enumerate(zip(rings, rings[1:])):
        for i in range(len(A)):
            j = (i+1) % len(A); out = (A[i]+A[j]+B[i]+B[j])/4-(cen[k]+cen[k+1])/2
            c = cols(k, i) if cols else col
            M.quad(A[i], A[j], B[j], B[i], c, m, out)
    for r, cn, other, want in ((rings[0], cen[0], cen[1], bottom), (rings[-1], cen[-1], cen[-2], top)):
        if want:
            for i in range(len(r)): M.tri(cn, r[i], r[(i+1) % len(r)], cols(0, i) if cols else col, m, cn-other)

def box(M, c, lx, ly, z0, z1, a, col, m=0, bottom=False, top=True):
    u, v = turn(a); c = np.array([c[0], c[1], 0.])
    r = lambda z: [c+u*sx*lx/2+v*sy*ly/2+(0, 0, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    loft(M, [r(z0), r(z1)], col, m, bottom, top)

def ball(M, c, rx, ry, rz, col, m=0, a=0, n=8, k=5, jit=0, seed=0, cols=None):
    """Ellipsoid of k bands; jit roughens it into a boulder."""
    rng = np.random.default_rng(seed); c = np.asarray(c, float); R = []
    for p in np.linspace(-np.pi/2, np.pi/2, k+1):
        s = max(np.cos(p), .04); r = ring(c+(0, 0, rz*np.sin(p)), rx*s, ry*s, a, n)
        if jit: cen = np.mean(r, 0); r = [cen+(q-cen)*(1+rng.uniform(-jit, jit))+(0, 0, rng.uniform(-jit, jit)*rz*.5) for q in r]
        R.append(r)
    loft(M, R, col, m, True, True, cols)

def walls(poly):
    """-> (a, b, outward normal, length) of every side of a polygon or multipolygon."""
    for p in shapely.get_parts(shapely.make_valid(poly)):
        if p.geom_type != 'Polygon' or p.area < 1: continue
        p = shapely.geometry.polygon.orient(p)
        for r in [p.exterior, *p.interiors]:
            E = np.array(r.coords)[:, :2]
            for a, b in zip(E[:-1], E[1:]):
                d = b-a; L = float(np.hypot(*d))
                if L > .05: yield a, b, np.array([d[1]/L, -d[0]/L, 0]), L

def panel(M, a, b, o, s0, s1, z0, z1, col, m=0, proud=0.):
    """A flat rectangle on the wall a-b, from s0 to s1 metres along it, standing `proud` of it."""
    d = (b-a)/np.linalg.norm(b-a); p = lambda s, z: (*(a+d*s+o[:2]*proud), z)
    M.quad(p(s0, z0), p(s1, z0), p(s1, z1), p(s0, z1), col, m, o)

def bays(L, pitch, edge=.4):
    """Centres and pitch of evenly spaced bays along a wall of length L."""
    n = int((L-2*edge)//pitch)
    return (edge+(np.arange(n)+.5)*(L-2*edge)/n, (L-2*edge)/n) if n else (np.array([]), 0)

def hip(M, c, lx, ly, a, eave, ridge, col, m=0, over=.6, gable=False, gcol=None):
    """Hip (or gable) roof on a rectangle whose long side lx runs along heading a."""
    u, v = turn(a); c = np.array([c[0], c[1], 0.]); hx, hy = lx/2+over, ly/2+over
    r = hx if gable else max(hx-hy, .2)
    P = lambda x, y, z: c+u*x+v*y+(0, 0, z); A, B = P(-r, 0, ridge), P(r, 0, ridge)
    for s in (1, -1):
        M.quad(P(-hx, s*hy, eave), P(hx, s*hy, eave), B, A, col, m, v*s+(0, 0, 1))
        M.tri(P(s*hx, -hy, eave), P(s*hx, hy, eave), B if s > 0 else A, (gcol or col), m, u*s+(0, 0, 0 if gable else 1))
    M.quad(P(-hx, -hy, eave), P(hx, -hy, eave), P(hx, hy, eave), P(-hx, hy, eave), (90, 84, 76), m, (0, 0, -1))

def leaf(e, n): return f'{int(e//LEAF)*LEAF}_{int(n//LEAF)*LEAF}'

def save(M, slug, name, e, n, size, replaces=()):
    """landmark.json, then the GLB."""
    (ROOT/'landmarks'/slug/'landmark.json').write_text(json.dumps({'name': name, 'e': round(float(e), 1), 'n': round(float(n), 1), 'size': size, 'replaces': list(replaces)})+'\n')
    M.write(slug, leaf(e, n))
