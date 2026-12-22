"""BC Place: the oval bowl, 36 white masts leaning outward, the cable-hung fabric roof with its raised centre, the lit band round the facade.
usage: python landmarks/bc-place/build.py
From the 2022 scan (retractable centre open that day; it is drawn closed): mast directions and how far out their tips are, tips 89 m,
mast feet and roof edge 51 m, inner ring 62.5 m about 48 x 44 m out, centre 66 m, ring walk 52.5 m, concourse deck 24.5 m."""
import pathlib, sys, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from kit import Mesh
from pipeline.common.ground import height
from pipeline.common.grid import WORK
FOUND = WORK/'G5/490500_5457000_buildings.parquet'

M = Mesh(('white', .55, 0, None), ('fabric', .7, 0, (.015, .017, .022)), ('concrete', .9, 0, None), ('glass', .12, .35, None), ('led', .35, 0, (.16, .08, .42)))
C = np.array([491851.3, 5458218.9]); ground = height('490500_5457000')
ANG = np.array([4.4,13.4,22.5,31.8,40.9,50.2,59.3,68.4,77.5,86.8,96.5,107,118.4,130.3,141.9,153,163.2,173.1,182.8,192.5,202.3,212.2,222.1,232,241.7,251.3,262,272,280.9,291.7,303.2,315,326.1,336.5,346.1,355.3])
TIP = np.array([135,136.7,134.7,133.5,133.2,134.6,136.2,133.6,131.5,125.9,119.3,113.2,108.7,107.7,110.5,115.4,120.5,125.4,128.5,128.5,127.3,125.2,125.6,127.5,129.6,130,126,121,116.6,111.8,109.6,110.4,114.6,120.5,126.3,132.7])
basis = lambda a: np.stack([np.ones_like(a)]+[f(k*np.radians(a)) for k in (1, 2, 4) for f in (np.cos, np.sin)], -1)
FIT = np.linalg.lstsq(basis(ANG), TIP, rcond=None)[0]
rm = lambda a: basis(np.asarray(a, float))@FIT-12.5                                  # mast feet and roof edge
rin = lambda a: 1/np.hypot(np.cos(np.radians(a))/48, np.sin(np.radians(a))/44)        # the retractable opening
def P(r, a, h): return np.array([C[0]+r*np.cos(np.radians(a)), C[1]+r*np.sin(np.radians(a)), h])
def out(a): return np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0])
UP = (0, 0, 1)

WHITE, BRIGHT = (222, 224, 224), (238, 238, 236); FAB = [(226, 228, 228), (212, 216, 220)]; CABLE = (150, 156, 162)
CONC, CONC2, DARK = (164, 160, 150), (146, 143, 136), (84, 86, 90); GLASS, GLASS2 = (74, 96, 112), (98, 122, 138); LED = [(186, 190, 208), (168, 176, 200)]

# ---- angles: four steps between each pair of masts
wrap = np.r_[ANG, ANG[0]+360]; A = np.concatenate([np.linspace(a, b, 5)[:-1] for a, b in zip(wrap[:-1], wrap[1:])]); A = np.r_[A, A[0]+360]
S = np.sin(np.pi*(np.arange(len(A)) % 4)/4)                                           # 0 on a cable, 1 mid-panel

# ---- fabric roof: puffed panels from the edge to the inner ring, then the raised centre
F = [0, .07, .2, .4, .6, .8, .93, 1]
def panel(a, s, f): return P(rm(a)-1+(rin(a)-(rm(a)-1))*f, a, 51.3+11.2*f**.9+1.3*s*np.sin(np.pi*f)**.6)
CF = [0, .12, .4, .72, 1]; CZ = [63.3, 64.9, 65.3, 66.2, 66.4]
def centre(a, s, f, z): return P(rin(a)+(14-rin(a))*f, a, z+.7*s*np.sin(np.pi*min(f*1.2, 1)))
for i in range(len(A)-1):
    a, b, s, t = A[i], A[i+1], S[i], S[i+1]; col = FAB[(i//4) % 2]
    for f, g in zip(F[:-1], F[1:]): M.quad(panel(a, s, f), panel(b, t, f), panel(b, t, g), panel(a, s, g), col, 'fabric', UP)
    M.quad(panel(a, s, 1), panel(b, t, 1), centre(b, 0, 0, 63.3), centre(a, 0, 0, 63.3), CABLE, 'white', out((a+b)/2))       # the frame of the opening
    for (f, z), (g, y) in zip(zip(CF[:-1], CZ[:-1]), zip(CF[1:], CZ[1:])):
        M.quad(centre(a, s, f, z), centre(b, t, f, z), centre(b, t, g, y), centre(a, s, g, y), FAB[1-(i//4) % 2], 'fabric', UP)
    # hub: a shallow drum and cap
    M.quad(P(15, a, 65), P(15, b, 65), P(15, b, 67.2), P(15, a, 67.2), WHITE, 'white', out((a+b)/2))
    M.quad(P(15, a, 67.2), P(15, b, 67.2), P(6, b, 68.3), P(6, a, 68.3), BRIGHT, 'white', UP); M.tri(P(6, a, 68.3), P(6, b, 68.3), P(0, 0, 68.8), WHITE, 'white', UP)
M.tube(P(0, 0, 68.5), P(0, 0, 72), .5, .3, WHITE, 'white', 6, True)

# ---- on the fabric: a seam along each cable line, and the ring round the opening
for i in range(0, len(A)-1, 4):
    a = A[i]; pts = [panel(a, 0, f)+[0, 0, .25] for f in F]+[centre(a, 0, f, z)+[0, 0, .3] for f, z in zip(CF, CZ)]
    for p, q in zip(pts[:-1], pts[1:]): M.tube(p, q, .22, .22, CABLE, 'white', 3)
for i in range(0, len(A)-1, 2): M.tube(panel(A[i], 0, 1)+[0, 0, .35], panel(A[i+2], 0, 1)+[0, 0, .35], .5, .5, BRIGHT, 'white', 4)

# ---- masts and their cables
for k, a in enumerate(ANG):
    r = float(rm(a)); foot, mid, tip = P(r+.3, a, 50.5), P(r+5.6, a, 66), P(r+13.3, a, 88.4)
    M.tube(foot, mid, .65, 1.05, BRIGHT, 'white', 6); M.tube(mid, tip, 1.05, .5, BRIGHT, 'white', 6, True)
    M.tube(tip, tip+(tip-mid)/np.linalg.norm(tip-mid)*.9, .28, .1, DARK, 'concrete', 4, True)
    path = [tip-[0, 0, .6], P(62, a, 70.6), P(34, a, 67.3), P(15, a, 66.6)]
    for p, q in zip(path[:-1], path[1:]): M.tube(p, q, .17, .17, CABLE, 'white', 3)
    M.tube(tip-[0, 0, 1], P(r+13.2, a, 52.4), .13, .13, CABLE, 'white', 3)                                                   # back stay to the ring
    for d in (-1, 1): M.tube(P(r+1, a, 52), P(float(rm(ANG[(k+d) % 36]))+13, ANG[(k+d) % 36], 51.6), .3, .3, WHITE, 'white', 3)
    M.tube(P(r, a, 51), P(r+13.2, a, 51.2), .55, .55, WHITE, 'white', 4)

# ---- ring walk, roof-edge gutter, and the deck you see down to between them
def ring(a, b, r0, r1, z0, z1, col, m='white'):
    R = lambda t, d, z: P(float(rm(t))+d, t, z)
    M.quad(R(a, r0, z1), R(b, r0, z1), R(b, r1, z1), R(a, r1, z1), col, m, UP); M.quad(R(a, r0, z0), R(b, r0, z0), R(b, r1, z0), R(a, r1, z0), col, m, (0, 0, -1))
    M.quad(R(a, r1, z0), R(b, r1, z0), R(b, r1, z1), R(a, r1, z1), col, m, out((a+b)/2)); M.quad(R(a, r0, z0), R(b, r0, z0), R(b, r0, z1), R(a, r0, z1), col, m, -out((a+b)/2))
for a, b in zip(A[:-1], A[1:]):
    ring(a, b, 11.8, 14.8, 50.3, 52.5, BRIGHT); ring(a, b, -1.6, 1.1, 49.6, 51.5, WHITE)
    M.quad(P(float(rm(a))-1.6, a, 46), P(float(rm(b))-1.6, b, 46), P(float(rm(b))+11.6, b, 46), P(float(rm(a))+11.6, a, 46), DARK, 'concrete', UP)
    M.quad(P(float(rm(a))-1.6, a, 46), P(float(rm(b))-1.6, b, 46), P(float(rm(b))-1.6, b, 49.6), P(float(rm(a))-1.6, a, 49.6), DARK, 'concrete', out((a+b)/2))

# gantry platforms the scan shows inside the ring walk at 52 m: the generic tile draws them as blocks, so each gets a lid
if FOUND.exists():
    g = gpd.read_parquet(FOUND); g = g[(g.source == 'scan') & (g.roof_max > 50) & (g.roof_max < 53) & (g.geometry.centroid.distance(shapely.Point(C)) < 145)]
    for q in shapely.get_parts(g.geometry.values):
        q = shapely.segmentize(q.buffer(.15, join_style='mitre'), 20); R = np.array(shapely.geometry.polygon.orient(q).exterior.coords)
        M.cap(q, 52.4, (120, 122, 126), 'concrete')
        for a, b in zip(R[:-1], R[1:]): M.quad((*a, 51.5), (*b, 51.5), (*b, 52.4), (*a, 52.4), (120, 122, 126), 'concrete', (b[1]-a[1], a[0]-b[0], 0))

# ---- facade, bottom to top: street glass, concrete, deck edge, glass, lit band, parapet
low = lambda a: float(ground(*[[v] for v in P(float(rm(a))+12, a, 0)[:2]])[0])
G = np.array([low(a) for a in A]); G[-1] = G[0]
def skin(i, d0, z0, d1, z1, col, m, face=None):
    a, b = A[i], A[i+1]; z = lambda v, j: v(G[j]) if callable(v) else v
    M.quad(P(float(rm(a))+d0, a, z(z0, i)), P(float(rm(b))+d0, b, z(z0, i+1)), P(float(rm(b))+d1, b, z(z1, i+1)), P(float(rm(a))+d1, a, z(z1, i)), col, m, out((a+b)/2) if face is None else (0, 0, face))
for i in range(len(A)-1):
    top = lambda g: min(g+6.5, 22)
    skin(i, 11.6, lambda g: g-.8, 11.6, top, GLASS if i % 2 else GLASS2, 'glass')
    skin(i, 11.6, top, 12.3, top, CONC, 'concrete', -1); skin(i, 12.3, top, 12.3, 24.0, CONC if (i//2) % 2 else CONC2, 'concrete')
    skin(i, 12.3, 24.0, 12.8, 24.0, BRIGHT, 'white', -1); skin(i, 12.8, 24.0, 12.8, 25.4, BRIGHT, 'white'); skin(i, 12.8, 25.4, 11.4, 25.4, BRIGHT, 'white', 1)
    skin(i, 11.4, 25.4, 11.4, 37, GLASS if i % 4 < 2 else GLASS2, 'glass'); skin(i, 11.4, 31, 11.55, 31.4, WHITE, 'white')
    skin(i, 11.4, 37, 11.9, 37.6, WHITE, 'white')
    for k, (z0, z1) in enumerate([(37.6, 40.6), (41, 44), (44.4, 47.6)]):                                                     # the lit band, in three rows
        skin(i, 11.9+.3*k, z0, 12.2+.3*k, z1, LED[(i+k) % 2], 'led'); skin(i, 12.2+.3*k, z1, 12.2+.3*k, z1+.4, WHITE, 'white')
    skin(i, 12.8, 48, 12.8, 50.3, BRIGHT, 'white')
# columns at each mast, street to ring
for i in range(0, len(A)-1, 4):
    a = A[i]; M.tube(P(float(rm(a))+12.5, a, G[i]-.8), P(float(rm(a))+12.9, a, 24.2), .75, .65, WHITE, 'white', 6)
    M.tube(P(float(rm(a))+11.8, a, 25.4), P(float(rm(a))+13, a, 50.4), .35, .35, WHITE, 'white', 4)

# ---- entrances: Terry Fox Plaza (north-west, at Robson and Beatty) and the two doors mapped on the south side
for a, n in ((135, 6), (217, 3), (309, 3)):
    r = float(rm(a))+12.4; o = out(a); t = np.array([-o[1], o[0], 0]); g = low(a)
    at = lambda s, d, z: P(r, a, z)+t*s+o*d
    w = n*2.4
    for k in range(n):
        s = -w/2+k*2.4
        M.quad(at(s+.15, .5, g), at(s+2.25, .5, g), at(s+2.25, .5, g+3), at(s+.15, .5, g+3), (38, 46, 54), 'glass', o)
    for s in np.arange(n+1)*2.4-w/2: M.tube(at(s, .55, g-.3), at(s, .55, g+3.1), .09, .09, WHITE, 'white', 4)
    lo, hi = g+3.3, g+3.9
    M.quad(at(-w/2-1, 3, lo), at(w/2+1, 3, lo), at(w/2+1, 3, hi), at(-w/2-1, 3, hi), BRIGHT, 'white', o)
    M.quad(at(-w/2-1, -.5, hi), at(w/2+1, -.5, hi), at(w/2+1, 3, hi), at(-w/2-1, 3, hi), WHITE, 'white', UP)
    M.quad(at(-w/2-1, -.5, lo), at(w/2+1, -.5, lo), at(w/2+1, 3, lo), at(-w/2-1, 3, lo), WHITE, 'white', (0, 0, -1))
    for s in (-w/2-1, w/2+1): M.quad(at(s, -.5, lo), at(s, 3, lo), at(s, 3, hi), at(s, -.5, hi), WHITE, 'white', t*np.sign(s))
M.write('bc-place', '491500_5458000')
