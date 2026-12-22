"""Doug Mitchell Thunderbird Sports Centre: the oval 2010 Games ice hall in ribbed silver metal, glass lobby under a flat canopy on slim columns, two smaller rinks behind.
usage: python landmarks/doug-mitchell-arena/build.py      (plan, roof curve and heights from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, called, ground, curtain, rail, parapet, mapped, card
m = Mesh(('sheet', .6, .1, None), ('metal', .45, .4, None), ('glass', .08, .4, None), ('lamp', .5, 0, (1.0, .92, .78)), ('cast', .9, 0, None), ('membrane', .9, 0, None))
SIL, SIL2, DARK, CONC, ROOF, WHITE, WOOD = (186, 191, 194), (160, 166, 170), (54, 58, 64), (176, 172, 163), (204, 206, 204), (222, 223, 220), (150, 112, 76)
C = (482398.07, 5456425.08); F = Frame(m, *C, 332); g = min(ground(*F.xy(u, v)) for u in (-70, 0, 70) for v in (-50, 0, 50))
# ---- the oval hall: a superellipse 70 x 108 m, wall heights and dome as scanned
CU, A, B, P = -42., 35., 54., 3.; T = np.linspace(0, 2*np.pi, 97); o = lambda t, k=1.: (CU+A*k*np.sign(np.cos(t))*abs(np.cos(t))**(2/P), B*k*np.sign(np.sin(t))*abs(np.sin(t))**(2/P)); zr = lambda u, v: 114.3-3.0*abs(v/B)**3.2*1.9-1.6*abs((u-CU)/A)**4
for a, b in zip(T, T[1:]):
    p, q = o(a), o(b); n = np.array([(q[1]-p[1]), -(q[0]-p[0])]); n /= np.hypot(*n)+1e-9; N = F.u*n[0]+F.v*n[1]; N = N if N@(np.array(F.xy(*p))-np.array(F.xy(CU, 0))) > 0 else -N; zp, zq = zr(*p), zr(*q)
    m.quad(F.at(*p, g-1), F.at(*q, g-1), F.at(*q, 99.2), F.at(*p, 99.2), CONC, 'cast', (*N, 0)); m.quad(F.at(*p, 99.2), F.at(*q, 99.2), F.at(*q, zq), F.at(*p, zp), SIL, 'sheet', (*N, 0))
    x = np.array((*N, 0))*.05; [m.quad(np.array(F.at(*p, z0))+x, np.array(F.at(*q, z0))+x, np.array(F.at(*q, z0+.35))+x, np.array(F.at(*p, z0+.35))+x, SIL2, 'metal', (*N, 0)) for z0 in (99.2, 103.6)]
    x = np.array((*N, 0))*.5; m.quad(np.array(F.at(*p, zp-.5))+x, np.array(F.at(*q, zq-.5))+x, np.array(F.at(*q, zq+.2))+x, np.array(F.at(*p, zp+.2))+x, WHITE, 'metal', (*N, 0)); m.quad(np.array(F.at(*p, zp+.2))+x, np.array(F.at(*q, zq+.2))+x, F.at(*q, zq+.2), F.at(*p, zp+.2), WHITE, 'metal', UP); m.quad(np.array(F.at(*p, zp-.5))+x, np.array(F.at(*q, zq-.5))+x, F.at(*q, zq-.5), F.at(*p, zp-.5), SIL2, 'metal', (0, 0, -1))
    for k0, k1 in ((1, .88), (.88, .7), (.7, .4)): m.quad(F.at(*o(a, k0), zr(*o(a, k0))), F.at(*o(b, k0), zr(*o(b, k0))), F.at(*o(b, k1), zr(*o(b, k1))), F.at(*o(a, k1), zr(*o(a, k1))), ROOF, 'membrane', UP)
    m.tri(F.at(*o(a, .4), zr(*o(a, .4))), F.at(*o(b, .4), zr(*o(b, .4))), F.at(CU, 0, 114.3), ROOF, 'membrane', UP)
for u, v in ((-60, -20), (-60, 20), (-24, -20), (-24, 20), (-42, 0)): F.box(u-2.6, u+2.6, v-1.6, v+1.6, zr(u, v)-.4, zr(u, v)+1.9, SIL2, 'metal')
# ---- behind it: concourse, the gently arched rink, the flat rink, workshops
def block_(u0, u1, v0, v1, z, col=SIL, glass=(), ribs=6.):
    F.box(u0, u1, v0, v1, g-1, z, col, 'sheet', topcol=ROOF); F.box(u0-.06, u1+.06, v0-.06, v1+.06, g-1, g+4.4, CONC, 'cast', top=False); parapet(m, shapely.Polygon([F.xy(*q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]), z, .5, .3, WHITE, 'metal')
    [F.box(u0-.1, u1+.1, v0-.1, v1+.1, a, b, DARK, 'glass', top=False) for a, b in glass]
block_(-9, 24, -42, 39, 104.3); block_(20, 73, -3, 39, 103.7, glass=((101.4, 102.4),)); block_(19, 82, -45, -39, 102.8)
V = np.linspace(-39, -3, 9); z = lambda v: 107.9-1.0*((v+21)/18)**2
for a, b in zip(V, V[1:]): m.quad(F.at(19, a, z(a)), F.at(82, a, z(a)), F.at(82, b, z(b)), F.at(19, b, z(b)), ROOF, 'membrane', UP); [m.quad(F.at(u, a, g-1), F.at(u, b, g-1), F.at(u, b, z(b)), F.at(u, a, z(a)), SIL, 'sheet', (*(F.u*s), 0)) for u, s in ((19, -1), (82, 1))]
for v, s in ((-39, -1), (-3, 1)): m.quad(F.at(19, v, g-1), F.at(82, v, g-1), F.at(82, v, z(v)), F.at(19, v, z(v)), SIL, 'sheet', (*(F.v*s), 0)); [F.box(u, u+.3, *sorted((v, v+s*.25)), g, z(v)-.3, SIL2, 'metal') for u in np.arange(22, 82, 6)]
for u, v, a, b, h in ((8, -20, 5, 3, 2.4), (8, 10, 6, 3, 2.8), (46, 18, 4, 3, 2.2), (62, 26, 3, 2, 1.8)): F.box(u-a, u+a, v-b, v+b, 103.6, 104.3+h, SIL2, 'metal')
# ---- the lobby: glass front to the north-east, canopy with a thin edge, slim columns in front, wood soffit
gl = max(ground(*F.xy(u, 52)) for u in (-24, -5, 14)); F.box(-25, 15, 30, 50.4, gl-1.5, gl+.12, CONC, 'cast'); F.box(-25, 15, 36, 50.4, gl+.12, 101.2, (88, 92, 96), 'sheet', top=False)
a = np.array(F.xy(15, 50.5)); d = -F.u; curtain(m, a, d, F.v, 0, 40, gl+.12, 101.2, (74, 96, 108), (196, 200, 202), 2.0, (gl+2.7, gl+4.6), .08, .2); a = np.array(F.xy(15, 39)); curtain(m, a, F.v, F.u, 0, 11.5, gl+.12, 101.2, (74, 96, 108), (196, 200, 202), 2.0, (gl+2.7, gl+4.6), .08, .2); a = np.array(F.xy(-25, 50.5)); curtain(m, a, -F.v, -F.u, 0, 11.5, gl+.12, 101.2, (74, 96, 108), (196, 200, 202), 2.0, (gl+2.7, gl+4.6), .08, .2)
F.box(-28, 18, 36, 57, 101.2, 102.2, WHITE, 'metal', bottom=True, topcol=ROOF); m.quad(F.at(-27.6, 50.6, 101.18), F.at(17.6, 50.6, 101.18), F.at(17.6, 56.6, 101.18), F.at(-27.6, 56.6, 101.18), WOOD, 'cast', (0, 0, -1))
for u in np.linspace(-26, 16, 8): m.tube(F.at(u, 55.4, ground(*F.xy(u, 55.4))-.5), F.at(u, 55.4, 101.2), .16, .16, (120, 124, 128), 'metal', 10)
for u in np.linspace(-23, 13, 7): F.box(u-.25, u+.25, 53.2, 53.7, 101.0, 101.17, (255, 244, 220), 'lamp', bottom=True)
for u in (-8.2, -5.4, -2.6, .2): F.box(u, u+2.4, 50.5, 50.8, gl+.12, gl+2.6, (36, 40, 46), 'metal'); F.box(u+.12, u+2.28, 50.8, 50.84, gl+.3, gl+2.45, (96, 120, 130), 'glass')
m.cap(shapely.Polygon([F.xy(*x) for x in ((-28, 50.4), (18, 50.4), (18, 58), (-28, 58))]), gl+.1, CONC, 'cast')
rep = mapped((482398, 5456425), inside=shapely.Polygon([F.xy(*x) for x in ((-80, -57), (84, -57), (84, 43), (18, 43), (18, 58), (-80, 58))])); card('doug-mitchell-arena', 'Doug Mitchell Thunderbird Sports Centre', *C, 180, rep); smooth(m, roofs=True); called(m, metal='steel', sheet='metal'); m.write('doug-mitchell-arena', '482000_5456000')
