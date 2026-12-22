"""Science World: the silver geodesic ball with its lights, on the white-and-blue Expo 86 building at the head of False Creek.
usage: python landmarks/science-world/build.py
From the 2022 scan: a sphere of radius 19.3 m about 492444.0, 5457848.2, 29.7 m (top 49 m); base roof 14.5 m, east wing 18 m, west theatre box 21 m,
the white braces round the ball (posts 33 m out, 23 m up). Outlines from OSM."""
import pathlib, sys, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from kit import Mesh
from pipeline.common.ground import height
from pipeline.common.grid import WORK

M = Mesh(('white', .6, 0, None), ('silver', .28, .55, None), ('glass', .1, .35, (.05, .045, .025)), ('lights', .4, 0, (1.6, 1.4, 1.0)))
C = np.array([492444.0, 5457848.2, 29.7]); R = 19.3; ground = height('492000_5457000'); gz = lambda x, y: float(ground([x], [y])[0])
WHITE, ROOF, BLUE, DEEP = (232, 232, 228), (178, 180, 180), (30, 104, 176), (22, 70, 130)
GLASS = (78, 108, 130); SILVER = [(196, 202, 208), (178, 186, 196), (212, 216, 220), (164, 174, 188)]; STRUT = (232, 236, 240)

# ---------------- geodesic ball: icosahedron, a vertex on top, each edge split in six ----------------
h, r = 1/np.sqrt(5), 2/np.sqrt(5); a = np.arange(5)*2*np.pi/5
V = np.array([(0, 0, 1)]+[(r*np.cos(t), r*np.sin(t), h) for t in a]+[(r*np.cos(t+np.pi/5), r*np.sin(t+np.pi/5), -h) for t in a]+[(0, 0, -1)])
F = []
for k in range(5):
    j = (k+1) % 5; F += [(0, 1+k, 1+j), (1+k, 6+k, 1+j), (1+j, 6+k, 6+j), (11, 6+j, 6+k)]
N = 6; ids, P, tri = {}, [], []
def vert(p):
    p = p/np.linalg.norm(p); k = tuple(p.round(5))
    if k not in ids: ids[k] = len(P); P.append(p)
    return ids[k]
for f in F:
    a, b, c = V[list(f)]
    g = {(i, j): vert(a+(b-a)*i/N+(c-a)*j/N) for i in range(N+1) for j in range(N+1-i)}
    for i in range(N):
        for j in range(N-i):
            tri.append((g[i, j], g[i+1, j], g[i, j+1]))
            if i+j < N-1: tri.append((g[i+1, j], g[i+1, j+1], g[i, j+1]))
P = np.array(P); at = lambda i, d=0: C+P[i]*(R+d)
low = 13.6; edges = set()
for n, t in enumerate(tri):
    m = P[list(t)].mean(0)
    if C[2]+m[2]*R < low: continue
    M.tri(at(t[0]), at(t[1]), at(t[2]), SILVER[(n*7+n//5) % 4], 'silver', m)
    edges |= {tuple(sorted(e)) for e in zip(t, t[1:]+t[:1])}
for i, j in sorted(edges): M.tube(at(i, .08), at(j, .08), .13, .13, STRUT, 'white', 3)
for i in sorted({i for e in edges for i in e}):                                       # a small lamp at every node
    n = P[i]; x = np.cross(n, (1, 0, 0) if abs(n[0]) < .9 else (0, 1, 0)); x /= np.linalg.norm(x); y = np.cross(n, x)
    top, ring = at(i, .55), [at(i, .2)+.24*d for d in (x, y, -x, -y)]
    for p, q in zip(ring, ring[1:]+ring[:1]): M.tri(p, q, top, (255, 244, 214), 'lights', n)

# ---------------- the building under it ----------------
g = gpd.read_parquet(WORK/'vec/osm_building_parts.parquet').set_index('id').geometry
rnd = shapely.make_valid(g['f7cbaefc-67de-3e7b-a765-f79e166e21ff']); wing = shapely.make_valid(g['53d8dec5-65dc-37a4-9667-85fb8c5fcc4f'])
whole = gpd.read_parquet(WORK/'vec/osm_buildings.parquet').set_index('id').geometry['48f8150f-64c0-4eec-afb2-eea10293f5ef']
def parts(q): return [p for p in shapely.get_parts(q) if p.geom_type == 'Polygon' and p.area > 8]

def block(poly, top, bands, base=None, roof=ROOF, blue=True):
    """Walls of `poly` from the ground (or `base`) to `top`; bands = [(from, to, colour, material, stands out)] above the ground."""
    for p in parts(poly):
        p = shapely.geometry.polygon.orient(shapely.segmentize(p.simplify(.3), 4.0))
        for ring in [p.exterior, *p.interiors]:
            E = np.array(ring.coords)
            for a, b in zip(E[:-1], E[1:]):
                d = b-a; L = np.hypot(*d)
                if L < .05: continue
                o = np.array([d[1], -d[0], 0])/L; za, zb = (-.5, -.5) if base is None else (base, base)
                if base is None:
                    fa, fb = gz(*a), gz(*b)
                    M.quad((*a, za), (*b, zb), (*b, fb), (*a, fa), (132, 128, 120), 'white', o); za, zb = fa, fb      # sea wall under the deck
                M.quad((*a, za), (*b, zb), (*b, top), (*a, top), WHITE, 'white', o)
                if base is None:
                    z = (gz(*a)+gz(*b))/2
                    for lo, hi, col, mat, e in bands:
                        q = lambda v, h, e=e: (*(v+o[:2]*e), h)
                        M.quad(q(a, z+lo), q(b, z+lo), q(b, z+hi), q(a, z+hi), col, mat, o)
                        M.quad(q(a, z+hi, -.05), q(b, z+hi, -.05), q(b, z+hi), q(a, z+hi), col, mat, (0, 0, 1))
                        M.quad(q(a, z+lo, -.05), q(b, z+lo, -.05), q(b, z+lo), q(a, z+lo), col, mat, (0, 0, -1))
                if blue:                                                              # blue coping
                    q = lambda v, h, e: (*(v+o[:2]*e), h)
                    M.quad(q(a, top-.9, .12), q(b, top-.9, .12), q(b, top+.15, .12), q(a, top+.15, .12), BLUE, 'white', o)
                    M.quad(q(a, top+.15, -.3), q(b, top+.15, -.3), q(b, top+.15, .12), q(a, top+.15, .12), BLUE, 'white', (0, 0, 1))
        M.cap(p, top, roof, 'white')

def mullions(poly, step, lo, hi, out=.2):
    for p in parts(poly):
        p = shapely.geometry.polygon.orient(p.simplify(.3))
        for d in np.arange(0, p.exterior.length, step):
            a, b = np.array(p.exterior.interpolate(d).coords[0]), np.array(p.exterior.interpolate(d+.1).coords[0])
            if np.linalg.norm(b-a) < 1e-3: continue
            o = np.array([b[1]-a[1], a[0]-b[0]])/np.linalg.norm(b-a); q = a+o*out; z = gz(*a)
            M.tube((*q, z+lo), (*q, z+hi), .13, .13, WHITE, 'white', 4)

GROUND = [(.5, 4.2, GLASS, 'glass', .1), (4.5, 5.3, BLUE, 'white', .9), (7.0, 9.0, GLASS, 'glass', .1)]
main = rnd.difference(wing); block(main, 14.5, GROUND); mullions(main, 3.6, -.3, 4.4)
block(wing, 17.8, GROUND+[(11.2, 12.6, GLASS, 'glass', .1)]); mullions(wing, 3.6, -.3, 4.4)
rest = whole.difference(shapely.union_all([rnd, wing]).buffer(.3)); block(rest, 13.2, GROUND[:2], blue=False)
block(shapely.box(492408.5, 5457840.5, 492424.5, 5457857).intersection(main), 21.0, [], base=14.4)      # the theatre box on the west side
# the drum the ball sits in
ring = shapely.Point(C[:2]).buffer(17.6, 12); block(ring, 16.4, [], base=14.4, roof=(128, 134, 142))

# ---------------- white braces and pennants round the ball ----------------
def polar(rad, a, z): return np.array([C[0]+rad*np.cos(np.radians(a)), C[1]+rad*np.sin(np.radians(a)), z])
for a in (90, 45, 17, -17, -45, -90, -135, 135):
    post = polar(32.5, a, 23)
    for d in (-6.5, 6.5): M.tube(polar(32.5, a+d, 14.4), post, .24, .2, WHITE, 'white', 4)
    M.tube(post, polar(R-1.5, a, 20.5), .2, .2, WHITE, 'white', 4)
    M.tube(post, polar(23, a, 14.4), .2, .2, WHITE, 'white', 4)
    M.tube(post, post+[0, 0, 5], .1, .06, WHITE, 'white', 4, True)
    t = polar(1, a+90, 0)-polar(0, 0, 0); top = post+[0, 0, 5]
    for o in (1, -1): M.tri(top+t*.08*o, top+t*.08*o+[0, 0, -1.3], top+t*2.2+[0, 0, -.65], BLUE if a % 2 else DEEP, 'white', (-t[1]*o, t[0]*o, 0))

# ---------------- entrance on the east side (mapped door at 492510, 5457832) ----------------
e = wing.exterior; s = e.project(shapely.Point(492510, 5457832))
a, b = np.array(e.interpolate(s-6).coords[0]), np.array(e.interpolate(s+6).coords[0]); t = (b-a)/np.linalg.norm(b-a); o = np.array([t[1], -t[0]])
c = (a+b)/2
if wing.contains(shapely.Point(c+o*1.5)): o = -o
z = gz(*(c+o*1.5))
def q(s, d, h): return (*(c+t*s+o*d), z+h)
o3 = (*o, 0)
for k in range(5):
    s0 = -6+k*2.4; M.quad(q(s0+.15, 1.0, 0), q(s0+2.25, 1.0, 0), q(s0+2.25, 1.0, 3), q(s0+.15, 1.0, 3), (30, 40, 52), 'glass', o3)
for s0 in np.arange(6)*2.4-6: M.tube(q(s0, 1.05, -.3), q(s0, 1.05, 3.1), .1, .1, WHITE, 'white', 4)
lo, hi = 3.2, 4.0
M.quad(q(-7.5, 4, lo), q(7.5, 4, lo), q(7.5, 4, hi), q(-7.5, 4, hi), BLUE, 'white', o3)
for h_, up in ((hi, 1), (lo, -1)): M.quad(q(-7.5, -.5, h_), q(7.5, -.5, h_), q(7.5, 4, h_), q(-7.5, 4, h_), WHITE, 'white', (0, 0, up))
for s0 in (-7.5, 7.5): M.quad(q(s0, -.5, lo), q(s0, 4, lo), q(s0, 4, hi), q(s0, -.5, hi), BLUE, 'white', (*(t*np.sign(s0)), 0))
M.write('science-world', '492000_5457500')
