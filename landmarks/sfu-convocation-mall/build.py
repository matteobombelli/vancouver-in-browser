"""SFU's Convocation Mall (Erickson/Massey, 1965): the folded glass roof on its timber and steel-rod frame, the raised walks on both sides from the
Rotunda (Transportation Centre) to the Academic Quadrangle, the fountain court, and the W.A.C. Bennett Library with its deep concrete screens.
usage: python landmarks/sfu-convocation-mall/build.py      (all levels, the 2.74 m folds and the library's section from the 2022 scan; timber, rods, fin spacing and columns from general knowledge)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, lathe, card, mapped, grime
m = Mesh(('cast', .93, 0, None), ('glass', .1, .45, None), ('membrane', .95, 0, None), ('steel', .5, .4, None), ('grass', .95, 0, None), ('wood', .8, 0, None), ('pane', .22, .3, (.13, .11, .06)), ('under', .8, 0, (.34, .35, .34)), ('lamp', .5, 0, (1.4, 1.1, .7)), ('concrete', .95, 0, None), ('water', .12, .1, None))
CONC, LIGHT, DARK, GLASS, ROOF, WOOD, STEEL = (170, 166, 156), (186, 182, 172), (132, 128, 120), (60, 72, 78), (148, 146, 140), (168, 118, 70), (118, 122, 124)
F = Frame(m, 506073, 5458468, 13.35); g = lambda u, v: ground(*F.xy(u, v)); X = F.at
def q(u0, u1, v0, v1, z, col, mat='cast', up=1): m.quad(X(u0, v0, z), X(u1, v0, z), X(u1, v1, z), X(u0, v1, z), col, mat, (0, 0, up))
def slab(u0, u1, v0, v1, z, thick, col=LIGHT, topcol=(158, 154, 146), topmat='concrete'):
    F.box(u0, u1, v0, v1, z-thick, z, col, 'cast', top=False); q(u0, u1, v0, v1, z, topcol, topmat); q(u0, u1, v0, v1, z-thick, DARK, 'cast', -1)
def col(u, v, z, w=.45, d=.8, foot=None): F.box(u-w, u+w, v-d, v+d, (g(u, v) if foot is None else foot)-.4, z, LIGHT, 'cast', top=False)
# --- raised walks on both sides, 346.5, with planted rims outside and a parapet to the court
W0, W1, R0, R1 = -300.3, -84, -220.2, -131.1                                        # west end of the Rotunda, foot of the Quadrangle's stairs; west and east end of the glass roof
for s, a, b, wall in ((1, 10.6, 17.2, 19.4), (-1, -13.2, -19.8, -21.6)):
    lo, hi = min(a, b), max(a, b); out = min(b, wall), max(b, wall)
    for v0, v1 in ((-252.4, R0), (R0, R1), (R1, W1)):
        mall = v0 == R0; slab(lo, hi, v0, v1, 346.48, .62); F.box(*sorted((a-s*.0, a+s*.22)), v0, v1, 346.4, 347.35, LIGHT, 'cast')
        if not (mall and s > 0): slab(*out, v0, v1, 346.08, 1.1, LIGHT, (84, 102, 60), 'grass'); F.box(*sorted((wall-s*.2, wall)), v0, v1, 346.0, 346.5, LIGHT, 'cast')
        for v in np.arange(v0+2.7, v1, 5.48):
            col(a+s*.8, v, 345.9, .3, .3, 343.1 if v > -176 or v0 != 0 else None)
            if g(b, v) < 345: col(b+s*.6, v, 345.0, .35, .6)
        for v in np.arange(v0+5.4, v1, 10.96): F.box(a+s*2.9-.3, a+s*2.9+.3, v-.3, v+.3, 345.7, 345.84, (255, 236, 200), 'lamp', bottom=True)
# --- the floor of the mall and of the fountain court, over the service road
slab(-13.4, 10.8, -252.4, R0-1.2, 343.22, 1.); slab(-20, 17.4, R0-1.2, -135.6, 343.72, 1.1); slab(-13.4, 10.8, -135.6, -124, 344.16, .5); q(-13.4, 10.8, R0-2.4, R0-1.2, 343.46, LIGHT)
for v in np.arange(-248, -172, 9.):
    for u in (-17, -8, 1, 10):
        if g(u, v) < 341: col(u, v, 342.3, .45, .45)
for a in range(24):
    t0, t1 = a*np.pi/12, (a+1)*np.pi/12; c = lambda r, t, z: X(-.4+r*np.cos(t), -235.6+r*np.sin(t), z)
    for r0, r1, z0, z1, k, mt in ((4.9, 4.9, 343.2, 343.75, LIGHT, 'cast'), (4.9, 4.4, 343.75, 343.75, LIGHT, 'cast'), (4.4, 4.4, 343.75, 343.4, DARK, 'cast'), (4.4, .01, 343.5, 343.5, (66, 92, 98), 'water')):
        m.quad(c(r0, t0, z0), c(r0, t1, z0), c(r1, t1, z1), c(r1, t0, z1), k, mt, (*((F.u*np.cos((t0+t1)/2)+F.v*np.sin((t0+t1)/2))*(1 if z0 < z1 else -1)), 0) if r0 == r1 else UP)
# --- the glass roof: 32 folds of 2.74 m across the mall
P = 2.737; N = round((R1-R0)/P); P = (R1-R0)/N; U0, U1, V, T = -21.8, 16.9, 356.22, 356.86
n0, n1 = np.array([*(-F.v*(T-V)), P/2]), np.array([*(F.v*(T-V)), P/2])
for i in range(N):
    a, c, b = R0+i*P, R0+(i+.5)*P, R0+(i+1)*P
    for v0, v1, z0, z1, n in ((a, c, V, T, n0), (c, b, T, V, n1)):
        for k in range(4):
            u0, u1 = U0+(U1-U0)*k/4+.03, U0+(U1-U0)*(k+1)/4-.03; m.quad(X(u0, v0, z0), X(u1, v0, z0), X(u1, v1, z1), X(u0, v1, z1), (150, 170, 174), 'pane', tuple(n))
        m.quad(X(U0, v0, z0-.04), X(U1, v0, z0-.04), X(U1, v1, z1-.04), X(U0, v1, z1-.04), (196, 208, 208), 'under', tuple(-n))
    for u, s in ((U0, -1), (U1, 1)): m.tri(X(u, a, V), X(u, b, V), X(u, c, T), (150, 170, 174), 'pane', (*(F.u*s), 0))
    F.box(U0+.1, U1-.1, a-.09, a+.09, V-.42, V-.03, WOOD, 'wood', top=False, bottom=True)                    # timber along the valleys
    K = [(u, c, 353.5-1.25*np.sin(np.pi*(u+15.1)/27.3)) for u in np.linspace(-15.1, 12.2, 6)]                   # rods below, hung between the edge beams, and the struts from them up to the timber
    for p, r in zip(K, K[1:]): m.tube(X(*p), X(*r), .035, .035, STEEL, 'steel', 3)
    for j, p in enumerate(K[1:-1]):
        for v in (a, b): m.tube(X(*p), X(p[0], v, V-.38), .06, .06, WOOD, 'wood', 3)
    for u, ue in ((-15.1, U0+1.2), (12.2, U1-1)):
        for v in (a, b): m.tube(X(u, c, 353.6), X(ue, v, V-.4), .07, .07, WOOD, 'wood', 3); m.tube(X(u, c, 353.6), X(u+(3 if u < 0 else -3), v, V-.4), .07, .07, WOOD, 'wood', 3)
for u in (-15.1, 12.2):
    F.box(u-.4, u+.4, R0, R1, 352.9, 353.55, LIGHT, 'cast', bottom=True)
    for i in range(0, N+1, 4): v = min(max(R0+i*P, R0+.7), R1-.7); F.box(u-.4, u+.4, v-.65, v+.65, 343.3, 352.9, LIGHT, 'cast', top=False)
    for i in range(2, N, 4): F.box(u-.25, u+.25, R0+i*P-.25, R0+i*P+.25, 352.7, 352.88, (255, 236, 200), 'lamp', bottom=True)
for v in (R0-.1, R1+.1): F.box(U0, U1, v-.12, v+.12, V-.5, V+.02, WOOD, 'wood', bottom=True)
# --- the library: a plinth, five floors behind fins and floor slabs, a sloped hood under the roof
A0, A1, B0, B1 = 21.4, 51.5, -228., -125.; Z = [338.4, 342.45, 346.5, 350.5, 354.55, 358.6]; H = 362.7
low = min(g(u, v) for u in (20, 55) for v in (-232, -200, -170, -140, -121))
F.box(A0+.2, A1-.2, B0+.2, B1-.2, low-1, Z[0], CONC, 'cast', top=False); F.box(A0, A1, B0, B1, Z[0], 359.4, GLASS, 'glass', top=False); q(A0, A1, B0, B1, H, ROOF, 'membrane')
o = np.array([(A0+A1)/2, (B0+B1)/2]); hu, hv = (A1-A0)/2, (B1-B0)/2
for d, a, D, L in (((1, 0), (0, 1), hu, hv), ((-1, 0), (0, 1), hu, hv), ((0, 1), (1, 0), hv, hu), ((0, -1), (1, 0), hv, hu)):
    d, a = np.array(d, float), np.array(a, float); Y = lambda t, w, z: X(*(o+a*t+d*(D+w)), z); nn = (*(F.u*d[0]+F.v*d[1]), 0); an = F.u*a[0]+F.v*a[1]; w = 3.55
    m.quad(Y(-L-1.95, 1.95, 358.95), Y(L+1.95, 1.95, 358.95), Y(L, .0, H), Y(-L, .0, H), LIGHT, 'cast', (nn[0], nn[1], .55))             # hood
    for z in Z:
        e = L if z > 340 else L+.4; m.quad(Y(-e, w, z-.32), Y(e, w, z-.32), Y(e, w, z+.35), Y(-e, w, z+.35), LIGHT, 'cast', nn); m.quad(Y(-e, 0, z+.35), Y(e, 0, z+.35), Y(e, w, z+.35), Y(-e, w, z+.35), LIGHT, 'cast', UP); m.quad(Y(-e, 0, z-.32), Y(e, 0, z-.32), Y(e, w, z-.32), Y(-e, w, z-.32), DARK, 'cast', (0, 0, -1))
        for s in (-1, 1): m.quad(Y(s*e, 0, z-.32), Y(s*e, w, z-.32), Y(s*e, w, z+.35), Y(s*e, 0, z+.35), CONC, 'cast', (*(an*s), 0))
    n = round(2*L/1.665)
    for i in range(n+1):
        t = -L+.12+(2*L-.24)*i/n; e = .12; m.quad(Y(t-e, w-.12, Z[0]), Y(t+e, w-.12, Z[0]), Y(t+e, w-.12, Z[-1]), Y(t-e, w-.12, Z[-1]), LIGHT, 'cast', nn)
        for s in (-1, 1): m.quad(Y(t+s*e, .4, Z[0]), Y(t+s*e, w-.12, Z[0]), Y(t+s*e, w-.12, Z[-1]), Y(t+s*e, .4, Z[-1]), CONC, 'cast', (*(an*s), 0))
for u0, u1, v0, v1, z in ((29, 43, -200.5, -187.5, 368.2), (29, 43, -167.5, -152.5, 368.2), (27, 48, -207, -202.5, 366), (27, 50, -178, -173.5, 364.6), (27, 50, -151.8, -147.6, 364.6), (26, 38, -171, -168, 363.6)): F.box(u0, u1, v0, v1, H, z, CONC if z > 367 else (156, 156, 152), 'cast', topcol=ROOF)
# --- the Rotunda: a planted roof court at 347.3 on columns over the bus road, round drum, round skylight
u0, u1, v0, v1 = -18.7, 17.8, W0, -252.4
F.box(u0, u1, v0, v1, 345.1, 346.1, LIGHT, 'cast', bottom=True, topcol=(84, 102, 60)); F.box(u0+1.5, u1-1.5, v0+1.5, v1-1.2, 346.1, 347.3, LIGHT, 'cast', topcol=(158, 154, 146)); F.box(u0+3.5, u1-3.5, v0+3, v1-1, 340.9, 345.1, GLASS, 'glass', top=False); slab(u0+.4, u1-.4, v0+.4, v1, 340.9, .9)
F.box(11.2, 16.2, -286.5, -269, 347.2, 351.3, CONC, 'cast', topcol=ROOF)
for v in np.arange(v0+3, v1, 5.6):
    for u in (u0+1.6, u1-1.6): col(u, v, 345.1, .35, .35)
    for u in (-7, 6): col(u, v, 340, .45, .45)
lathe(m, F.xy(-1.5, -279.5), [(6.2, g(-1.5, -279.5)-.5), (6.2, 340.1)], CONC, 'cast', 24); lathe(m, F.xy(-1.5, -279.5), [(4.4, 347.3), (4.4, 347.8)], LIGHT, 'cast', 20); lathe(m, F.xy(-1.5, -279.5), [(4.2, 347.8), (3.2, 348.3), (1.7, 348.65), (.02, 348.75)], (150, 170, 174), 'pane', 20)
S = lambda *b: [list(np.round(F.xy(*p), 1)) for p in ((b[0], b[2]), (b[1], b[2]), (b[1], b[3]), (b[0], b[3]))]
ids = [i for pt, lo, hi in (((505905, 5458505), 3000, 4000), ((505905, 5458550), 3500, 4500), ((505800, 5458530), 1500, 2000)) for i, a in mapped(pt).items() if lo < a.area < hi]; print([i[:8] for i in ids])
mid = [F.xy(-1.5, v) for v in (W0, R0, R1, W1)]
card('sfu-convocation-mall', 'SFU Convocation Mall and Bennett Library', *F.xy(10, -195), 230, ids, covers=[S(-21, 19, -252, R0)], decks=[[round(float(x), 1) for x in (*a, *b)] for a, b in zip(mid, mid[1:])], over=[S(-20, 17, -182, -124)])
smooth(m, mats=('steel',)); grime(m, ('cast',), 160, .12, .92, 4, 4., .4); m.write('sfu-convocation-mall', leaf(*F.xy(10, -195)))
