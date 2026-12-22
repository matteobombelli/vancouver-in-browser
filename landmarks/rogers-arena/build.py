"""Rogers Arena: the oval arena with its curved white roof and glass entrance front, beside BC Place. The towers next to it stay generic.
usage: python landmarks/rogers-arena/build.py
From the 2022 scan: the roof is sampled straight from the points (about 30 m at its edge, 43 m in the middle), the blocks round it are flat at the
heights measured there. Outlines from OSM; doors at the mapped gates."""
import pathlib, sys, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from kit import Mesh
from pipeline.common.ground import height
from pipeline.common.grid import WORK
from pipeline.common.scan import read

M = Mesh(('roof', .55, .1, None), ('wall', .85, 0, None), ('glass', .1, .35, (.07, .052, .03)), ('white', .5, 0, None))
ground = height('492000_5457000'); gz = lambda x, y: float(ground([x], [y])[0])
ROOF, ROOF2, SEAM, FLAT = (214, 218, 220), (202, 208, 212), (160, 166, 172), (150, 152, 150)
CONC, CONC2, WHITE, BLUE = (182, 174, 160), (168, 160, 148), (232, 232, 228), (34, 66, 118); GLASS, GLASS2 = (62, 100, 132), (84, 122, 152)
V = WORK/'vec'
outline = lambda t, i: shapely.make_valid(gpd.read_parquet(V/f'osm_{t}.parquet').set_index('id').geometry[i])
whole = outline('buildings', '3a4d5a5d-a68a-486b-b01b-a869f2e4de4a'); tower = outline('buildings', 'cdf44fd3-0172-4ffe-b5c9-9a5183ddcf6e')
dome = outline('building_parts', 'cd250d42-55f8-3b43-9baa-e45d93ccdf49').difference(tower.buffer(.4))
dome = max(shapely.get_parts(dome), key=lambda p: p.area)

# ---------------- the roof: rings shrunk towards the middle, heights read from the scan ----------------
p = read((491985, 5458285, 492170, 5458450))
C = np.array(dome.centroid.coords[0]); E = shapely.geometry.polygon.orient(dome).exterior
def reach(a):                                                                        # how far the outline is in direction a
    hit = E.intersection(shapely.LineString([C, C+200*np.array([np.cos(a), np.sin(a)])]))
    return max(np.hypot(q.x-C[0], q.y-C[1]) for q in shapely.get_parts(hit))
N = 96; A = np.arange(N)*2*np.pi/N; R = np.array([reach(a) for a in A]); D = np.c_[np.cos(A), np.sin(A)]
F = [.985, .95, .89, .81, .70, .56, .40, .22]
Z = []
for f in F:
    q = C+D*(R*f)[:, None]; z = []
    for x, y in q:
        s = (np.abs(p.x-x) < 1.5) & (np.abs(p.y-y) < 1.5) & (p.z > 24) & (p.z < 43); z.append(np.median(p.z[s]) if s.any() else np.nan)
    z = np.array(z); ok = ~np.isnan(z); z = np.interp(A, A[ok], z[ok], period=2*np.pi)
    for _ in range(3): z = (np.roll(z, 1)+2*z+np.roll(z, -1))/4
    Z.append(np.maximum(z, Z[-1]) if Z else np.clip(z, 27, 33))
TOP = float(Z[-1].max())+.6; Z = np.array(Z)
ring = lambda k, i: (*(C+D[i % N]*R[i % N]*F[k]), Z[k, i % N])
for i in range(N):
    for k in range(len(F)-1): M.quad(ring(k, i), ring(k, i+1), ring(k+1, i+1), ring(k+1, i), ROOF if (i//4) % 2 else ROOF2, 'roof', (0, 0, 1))
    M.tri(ring(len(F)-1, i), ring(len(F)-1, i+1), (*C, TOP), ROOF, 'roof', (0, 0, 1))
    if i % 4 == 0:                                                                   # standing seams over the roof
        for k in range(len(F)-1): M.tube(np.add(ring(k, i), (0, 0, .12)), np.add(ring(k+1, i), (0, 0, .12)), .2, .2, SEAM, 'roof', 3)
    a, b = ring(0, i), ring(0, i+1); o = (*(D[i]+D[(i+1) % N]), 0)
    M.tube(a, b, .55, .55, WHITE, 'white', 4)
# the plant platform on top
for a, b, z0, z1 in [(C+(-13, -5), C+(13, 5), TOP-1.4, TOP+1.6)]:
    P = [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])]
    for u, v in zip(P, P[1:]+P[:1]): M.quad((*u, z0), (*v, z0), (*v, z1), (*u, z1), FLAT, 'wall', (v[1]-u[1], u[0]-v[0], 0))
    M.cap(shapely.Polygon(P), z1, (128, 132, 134), 'wall')

# ---------------- walls: the bowl under the roof and the flat blocks round it ----------------
def walls(poly, top, style, roof=FLAT, cap=True):
    """style: 'bowl' = concrete with strip windows, 'glass' = a curtain wall."""
    for part in shapely.get_parts(poly):
        if part.geom_type != 'Polygon' or part.area < 25: continue
        q = shapely.geometry.polygon.orient(shapely.segmentize(part.simplify(.4), 6.5))
        pts = np.array(q.exterior.coords)
        for n, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            d = b-a; L = np.hypot(*d)
            if L < .3: continue
            o = np.array([d[1], -d[0]])/L; za, zb = gz(*a), gz(*b); base = min(za, zb)
            T = top(a) if callable(top) else top; Tb = top(b) if callable(top) else top
            def band(lo, hi, col, mat, out=0.):
                # lo, hi: heights above the sea; None = the wall's own foot or top
                l = (za-.8, zb-.8) if lo is None else (lo, lo); h = (T, Tb) if hi is None else (hi, hi)
                u, v = a+o*out, b+o*out
                M.quad((*u, l[0]), (*v, l[1]), (*v, h[1]), (*u, h[0]), col, mat, (*o, 0))
            G = max(za, zb)
            if style == 'glass':
                band(None, G+4.5, GLASS2 if n % 2 else GLASS, 'glass'); band(G+4.5, G+5.3, WHITE, 'white')
                z = G+5.3
                while z+3.4 < min(T, Tb)-1.5: band(z, z+3.0, GLASS if (n+int(z)) % 3 else GLASS2, 'glass'); band(z+3.0, z+3.4, SEAM, 'white'); z += 3.4
                band(z, min(T, Tb)-1.2, GLASS, 'glass'); band(min(T, Tb)-1.2, None, WHITE, 'white')
                if min(T, Tb)-base > 4: M.tube((*(a+o*.12), za-.5), (*(a+o*.12), T), .14, .14, WHITE, 'white', 4)
            else:
                col = CONC if n % 2 else CONC2
                lo = min(G+1.2, min(T, Tb)-.2); band(None, lo, CONC2, 'wall')
                if min(T, Tb)-G > 14:
                    band(lo, G+4.4, GLASS, 'glass'); band(G+4.4, G+9, col, 'wall'); band(G+9, G+11.2, GLASS2, 'glass')
                    band(G+11.2, min(T, Tb)-2.2, col, 'wall'); band(min(T, Tb)-2.2, min(T, Tb)-1.4, BLUE, 'wall'); band(min(T, Tb)-1.4, None, WHITE, 'white')
                else: band(lo, min(T, Tb)-.9, col, 'wall'); band(min(T, Tb)-.9, None, WHITE, 'white')
                if n % 2 == 0 and T-base > 6: M.tube((*(a+o*.25), za-.5), (*(a+o*.25), T-.3), .45, .45, WHITE, 'white', 4)
        if cap: M.cap(q, top if not callable(top) else 28.0, roof, 'wall')

# the dome's own walls, up to the edge of the roof
ang = lambda q: np.arctan2(q[1]-C[1], q[0]-C[0]) % (2*np.pi)
walls(dome, lambda q: float(np.interp(ang(q), A, Z[0], period=2*np.pi)), 'bowl', cap=False)
rest = whole.difference(shapely.union_all([dome.buffer(.05), tower.buffer(.4)]))
box = lambda x0, y0, x1, y1: shapely.box(492000+x0, 5458300+y0, 492000+x1, 5458300+y1)
done = []
for area, top, style in [(box(40, 84, 134, 135), 38.5, 'glass'), (box(134, 8, 170, 135), 28.2, 'bowl'), (box(115, -12, 170, 8), 31.5, 'bowl'),
                         (box(18, -12, 40, 110), 34.5, 'bowl'), (box(-20, -20, 180, 140), 17.6, 'glass')]:
    q = rest.intersection(area)
    if done: q = q.difference(shapely.union_all(done))
    walls(q, top, style); done.append(area)

# ---------------- doors at the mapped gates ----------------
solid = shapely.geometry.polygon.orient(max(shapely.get_parts(whole.difference(tower.buffer(.4))), key=lambda q: q.area)).exterior
for gx, gy, n in [(102, 106, 4), (62, 133, 7), (152, -6, 4), (115, -6, 4), (16, 24, 3), (77, 116, 3)]:
    s = solid.project(shapely.Point(492000+gx, 5458300+gy))
    c = np.array(solid.interpolate(s).coords[0]); t = np.array(solid.interpolate(s+2).coords[0])-np.array(solid.interpolate(s-2).coords[0]); t /= np.linalg.norm(t); o = np.array([t[1], -t[0]])
    w = n*2.1; z = max(gz(*(c+t*d+o*.8)) for d in (-w/2, 0, w/2))
    q = lambda u, d, h: (*(c+t*u+o*d), z+h); o3 = (*o, 0)
    for k in range(n):
        u = -w/2+k*2.1; M.quad(q(u+.12, .7, -.4), q(u+1.98, .7, -.4), q(u+1.98, .7, 2.8), q(u+.12, .7, 2.8), (32, 38, 48), 'glass', o3)
    for u in np.arange(n+1)*2.1-w/2: M.tube(q(u, .75, -.5), q(u, .75, 2.9), .09, .09, WHITE, 'white', 4)
    M.quad(q(-w/2-.6, 2.8, 3.0), q(w/2+.6, 2.8, 3.0), q(w/2+.6, 2.8, 3.6), q(-w/2-.6, 2.8, 3.6), BLUE, 'white', o3)
    for h, up in ((3.6, 1), (3.0, -1)): M.quad(q(-w/2-.6, -.2, h), q(w/2+.6, -.2, h), q(w/2+.6, 2.8, h), q(-w/2-.6, 2.8, h), WHITE, 'white', (0, 0, up))
    for u in (-w/2-.6, w/2+.6): M.quad(q(u, -.2, 3.0), q(u, 2.8, 3.0), q(u, 2.8, 3.6), q(u, -.2, 3.6), BLUE, 'white', (*(t*np.sign(u)), 0))
M.write('rogers-arena', '492000_5458000')
