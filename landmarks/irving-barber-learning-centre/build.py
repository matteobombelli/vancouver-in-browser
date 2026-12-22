"""Irving K. Barber Learning Centre, UBC: the granite Main Library of 1925 between the white and blue-glass wings of 2008.
usage: python landmarks/irving-barber-learning-centre/build.py      (outline, roofs and slopes from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, curtain, rail, outlines, card
m = Mesh(('granite', .85, 0, None), ('glass', .08, .45, None), ('metal', .45, .35, None), ('membrane', .9, 0, None), ('oak', .6, 0, None), ('warm', .6, 0, (1.0, .74, .42)), ('stone', .85, 0, None))
C, HEAD = (481615.75, 5457231.65), 332; F = Frame(m, *C, HEAD)                      # u along the building (north-north-west), v away from the clock tower
GLASS, MULL, WHITE, JOINT, GRAN, GRAN2, TRIM, SLATE, ROOF, LEAD = (52, 92, 132), (206, 212, 214), (214, 213, 206), (176, 176, 170), (150, 149, 144), (134, 134, 131), (178, 174, 164), (92, 98, 102), (158, 156, 150), (44, 56, 66)
G = lambda u, v: ground(*F.xy(u, v))
def side(k, at, t0, t1):
    """A face of the building: k = 'W' (to the clock tower, v = at), 'E', 'N', 'S'; from t0 to t1 along it, left to right from outside -> start, unit, normal, length."""
    a, d, n = {'W': (F.xy(t1, at), -F.u, -F.v), 'E': (F.xy(t0, at), F.u, F.v), 'N': (F.xy(at, t1), -F.v, F.u), 'S': (F.xy(at, t0), F.v, -F.u)}[k]; return np.array(a), d, n, t1-t0
def white(k, at, t0, t1, z0, z1, rows=(), slots=0):
    """White panel wall with joints, and tall narrow windows that step from floor to floor."""
    a, d, n, L = side(k, at, t0, t1); panel(m, a, d, n, 0, L, z0, z1, WHITE, 'stone')
    for z in np.arange(z1-1.2, z0, -1.2): panel(m, a, d, n, 0, L, z, z+.04, JOINT, 'stone', .015)
    for i in range(slots):
        t = L*(i+.5)/slots
        for j, z in enumerate(np.arange(z0+1.2, z1-3.2, 4.3)): block(m, a, d, n, t-.42+.35*(j % 2), t+.42+.35*(j % 2), z-.1, z+3.3, .05, JOINT, 'stone'); panel(m, a, d, n, t-.32+.35*(j % 2), t+.32+.35*(j % 2), z, z+3.2, GLASS, 'glass', .07)
def glassbox(k, at, depth, t0, t1, z0, z1, zt, bays):
    """A glass bay window as tall as the wing, its frame rising a little over the roof towards the front."""
    a, d, n, L = side(k, at, t0, t1); rows = np.arange(z0+.1, z1, (z1-z0)/5); curtain(m, a, d, n, 0, L, z0, zt, GLASS, MULL, L/bays, [*rows, *(rows+1.0), zt], wide=.11, deep=.2)
    for z in rows[1:]: block(m, a, d, n, 0, L, z-.3, z+.1, .16, (120, 150, 172), 'metal')
    A = lambda t, o, z: (*(a+d*t+n*o), z)
    for t, s in ((0, -1), (L, 1)): m.quad(A(t, -depth, z0), A(t, 0, z0), A(t, 0, zt), A(t, -depth, z1), GLASS, 'glass', (*(d*s), 0)); [m.quad(A(t+s*.04, -depth, z-.05), A(t+s*.04, 0, z-.05), A(t+s*.04, 0, z+.05), A(t+s*.04, -depth, z+.05), MULL, 'metal', (*(d*s), 0)) for z in rows]
    m.quad(A(0, 0, zt), A(L, 0, zt), A(L, -depth, z1+.05), A(0, -depth, z1+.05), WHITE, 'metal', UP); m.quad(A(0, 0, z0), A(L, 0, z0), A(L, -depth, z0), A(0, -depth, z0), JOINT, 'metal', (0, 0, -1))
Z = 101.8
# ---- the wings: (u0, u1), white ends, glass bays on both long sides
for u0, u1 in ((11, 62.4), (-62, -22)):
    m.cap(shapely.Polygon([F.xy(u, v) for u, v in ((u0, -21.5), (u1, -21.5), (u1, 22), (u0, 22))]), Z, ROOF, 'membrane')
    F.box(u0, u1, -21.5, -21.1, Z, Z+.6, WHITE, 'stone'); F.box(u0, u1, 21.6, 22, Z, Z+.6, WHITE, 'stone')
g = min(G(62, -20), G(62, 20))-1; s = min(G(-62, -20), G(-62, 20))-1
white('W', -21.5, 11, 62.4, G(35, -23)-1, Z); white('E', 22, 11, 62.4, G(35, 24)-1, Z); white('N', 62.4, -21.5, 22, g, Z, slots=0); white('S', -62, -21.5, 22, s, Z, slots=10); white('W', -21.5, -62, -22, G(-45, -23)-1, Z); white('E', 22, -62, -22, G(-45, 24)-1, Z)
for t0, t1 in ((13, 21.6), (24, 32.6), (34.3, 41.2), (43, 50.6)): glassbox('W', -24, 2.5, t0, t1, 90.2, Z, 103.7, 6)
for t0, t1 in ((15, 23.5), (26.5, 33.5), (35.5, 42), (43.8, 52), (54.5, 61)): glassbox('E', 25.4, 3.4, t0, t1, 88.6, Z, 104.1, 6)
glassbox('W', -24, 2.5, -48.6, -31.8, 90.6, Z, 104.2, 11); glassbox('E', 25.4, 3.4, -47.8, -34, 88.6, Z, 104.2, 9); glassbox('E', 25.4, 3.4, -20.5, -14.5, 88.6, Z, 103.8, 4); glassbox('E', 25.4, 3.4, 2.5, 9.6, 88.6, Z, 104.1, 5)
for t0, t1 in ((50.6, 62.4), (-62, -48.6)):                                                 # slot windows beside the bays
    a, d, n, L = side('W', -21.5, t0, t1)
    for j, z in enumerate((89.2, 93.6, 98)):
        for t in np.arange(1.6, L-1, 3.1): panel(m, a, d, n, t+.5*(j % 2), t+.65+.5*(j % 2), z, z+3, GLASS, 'glass', .06)
a, d, n, L = side('W', -24, -48.6, -31.8); curtain(m, a-n*2.4, d, n, 0, L, G(-40, -25)-.2, 90.5, LEAD, MULL, 2.1, [G(-40, -25)+2.5])          # cafe front under the big bay
# north block with its rising roof
zz = lambda u: 102.6+(u-52)*.19; r = [(52, -9.4), (72.3, -9.4), (72.3, 9.3), (52, 9.3)]; m.quad(*[F.at(u, v, zz(u)) for u, v in r], ROOF, 'membrane', UP)
white('N', 72.3, -9.4, 9.3, G(74, 0)-1, zz(72.3), slots=5)
for v, s_ in ((-9.4, -1), (9.3, 1)): z0 = G(67, v)-1; m.quad(F.at(52, v, z0), F.at(72.3, v, z0), F.at(72.3, v, zz(72.3)), F.at(52, v, zz(52)), WHITE, 'stone', (*(F.v*s_), 0))
# plant rooms, the rising glass lantern on the east side
for u0, u1, v0, v1, z in ((8.7, 23.5, 7, 19.3, 106.2), (-36, -17, 8, 20, 106.2), (-38.5, -36, -14, 4, 103.6)): F.box(u0, u1, v0, v1, Z, z, (176, 180, 180), 'metal', topcol=ROOF); [F.box(u, u+.15, v0-.05, v1+.05, Z+.4, z-.3, (150, 154, 156), 'metal', top=False) for u in np.arange(u0+.4, u1, .8)]
lz = lambda v: 102.0+(v-1)*.31
F.box(-13.6, 2.4, 1, 22, Z-.1, Z+.1, ROOF, 'membrane'); m.quad(F.at(-13.6, 1, lz(1)), F.at(2.4, 1, lz(1)), F.at(2.4, 27, lz(27)), F.at(-13.6, 27, lz(27)), (178, 184, 186), 'metal', UP)
for u, s_ in ((-13.6, -1), (2.4, 1)): m.quad(F.at(u, 1, 101.6), F.at(u, 27, 101.6), F.at(u, 27, lz(27)), F.at(u, 1, lz(1)), WHITE, 'stone', (*(F.u*s_), 0)); m.quad(F.at(u, 22, G(u, 28)-1), F.at(u, 27, G(u, 28)-1), F.at(u, 27, 101.6), F.at(u, 22, 101.6), WHITE, 'stone', (*(F.u*s_), 0))
a, d, n, L = side('E', 27, -13.6, 2.4); e = G(-5, 29); curtain(m, a, d, n, 0, L, e, lz(27)-.2, GLASS, MULL, 1.6, np.arange(e+2.9, 110, 2.1), wide=.1, deep=.2)
F.box(-9.4, -1.8, 27, 30.5, e+3.1, e+3.5, WHITE, 'metal', bottom=True)
# ---- the old library: granite, pitched slate roof, stepped gables, two bays in front with flat roofs, a terrace and steps between them
E0 = 102.6; RID = 109.3; mid = -5.9; f = G(mid, -34)
def ashlar(k, at, t0, t1, z0, z1, seed=0):
    """Rough granite: courses of blocks in two greys, quoins at the ends."""
    a, d, n, L = side(k, at, t0, t1); panel(m, a, d, n, 0, L, z0, z1, GRAN, 'granite'); rng = np.random.default_rng(int(L*10)+seed)
    for i, z in enumerate(np.arange(z0+.6, z1-.4, .9)):
        for t in np.arange(rng.random()*1.6, L-1.2, 2.6):
            if rng.random() < .55: panel(m, a, d, n, t, t+.8+rng.random()*.7, z, z+.42, GRAN2 if rng.random() < .6 else TRIM, 'granite', .02)
    for t in (0, L-.55): block(m, a, d, n, t, t+.55, z0, z1, .08, TRIM, 'granite')
def mullioned(a, d, n, t0, t1, z0, z1, cols, rows, arch=False):
    block(m, a, d, n, t0-.28, t1+.28, z0-.3, z1+.3, .1, TRIM, 'granite'); panel(m, a, d, n, t0, t1, z0, z1, LEAD, 'glass', .12)
    for t in np.linspace(t0, t1, cols+1)[1:-1]: panel(m, a, d, n, t-.07, t+.07, z0, z1, TRIM, 'granite', .16)
    for z in np.linspace(z0, z1, rows+1)[1:-1]: panel(m, a, d, n, t0, t1, z-.07, z+.07, TRIM, 'granite', .16)
def crest(k, at, t0, t1, z, tooth=0.):
    a, d, n, L = side(k, at, t0, t1); block(m, a, d, n, -.1, L+.1, z-.35, z, .18, TRIM, 'granite', -.5); block(m, a, d, n, 0, L, z, z+.75, .02, GRAN, 'granite', -.45)
    if tooth:
        for t in np.arange(tooth/2, L-tooth*.6, tooth*2): block(m, a, d, n, t, t+tooth, z+.75, z+1.35, .05, TRIM, 'granite', -.45)
U0, U1, VF, VB = -21.6, 9.8, -18.0, 1.0                                                     # main hall
for k, at, t0, t1 in (('W', VF, U0, U1), ('E', VB, U0, U1), ('N', U1, VF, VB), ('S', U0, VF, VB)): ashlar(k, at, t0, t1, f-1 if k == 'W' else 88, E0 if k in 'WE' else E0)
hv = (VF+VB)/2; m.quad(F.at(U0+.5, VF+.6, E0+.5), F.at(U1-.5, VF+.6, E0+.5), F.at(U1-.5, hv, RID), F.at(U0+.5, hv, RID), SLATE, 'membrane', UP); m.quad(F.at(U0+.5, VB-.6, E0+.5), F.at(U1-.5, VB-.6, E0+.5), F.at(U1-.5, hv, RID), F.at(U0+.5, hv, RID), SLATE, 'membrane', UP)
for u, s_ in ((U0, -1), (U1, 1)):                                                           # end gables
    P = [(VF, E0), (VB, E0), (hv+1, RID+.6), (hv-1, RID+.6)]
    for o in (0, -.5): m.quad(*[F.at(u+s_*o, v, z) for v, z in P], GRAN, 'granite', (*(F.u*s_*(1 if o == 0 else -1)), 0))
    for a_, b_ in ((P[0], P[3]), (P[3], P[2]), (P[2], P[1])): m.quad(F.at(u+s_*.1, *a_), F.at(u+s_*.1, *b_), F.at(u-s_*.6, *b_), F.at(u-s_*.6, *a_), TRIM, 'granite', UP)
crest('W', VF, U0, U0+8.4, E0, .55); crest('W', VF, U1-8.4, U1, E0, .55); crest('E', VB, U0, U1, E0)
# front gable over the great window: shoulders, slope, a finial
a, d, n, L = side('W', VF, mid-7.4, mid+7.4); A = lambda t, z, o=0: (*(a+d*t+n*o), z)
prof = [(0, E0+.6), (1.2, E0+1.9), (3.4, E0+1.9), (6.7, 107.6), (8.1, 107.6), (11.4, E0+1.9), (13.6, E0+1.9), (14.8, E0+.6)]
for (t0, z0), (t1, z1) in zip(prof, prof[1:]):
    m.quad(A(t0, E0-.2, .12), A(t1, E0-.2, .12), A(t1, z1, .12), A(t0, z0, .12), GRAN, 'granite', (*n, 0)); m.quad(A(t0, E0-.2, -.6), A(t1, E0-.2, -.6), A(t1, z1, -.6), A(t0, z0, -.6), GRAN, 'granite', (*-n, 0)); m.quad(A(t0, z0, .3), A(t1, z1, .3), A(t1, z1, -.7), A(t0, z0, -.7), TRIM, 'granite', UP); m.quad(A(t0, z0-.35, .3), A(t1, z1-.35, .3), A(t1, z1, .3), A(t0, z0, .3), TRIM, 'granite', (*n, 0))
m.tube(A(7.4, 107.6, -.2), A(7.4, 109.3, -.2), .5, .12, TRIM, 'granite', 8, True)
for s_ in (0, 14.8): block(m, a, d, n, s_-.7, s_+.7, f-1, E0+1.2, .55, GRAN2, 'granite'); block(m, a, d, n, s_-.8, s_+.8, E0+1.2, E0+1.7, .65, TRIM, 'granite', -.5)
arched(m, a, d, n, 7.4, 4.6, 97.4, 100.7, LEAD, 'glass', TRIM, .2, 10, .5)
for t in (-1.55, -.75, 0, .75, 1.55): panel(m, a, d, n, 7.4+t-.07, 7.4+t+.07, 97.4, 100.7+np.sqrt(max(0, 2.3**2-t*t))-.1, TRIM, 'granite', .3)
for z in (98.6, 100.0): panel(m, a, d, n, 5.1, 9.7, z, z+.12, TRIM, 'granite', .3)
for t in (1.7, 12.0): mullioned(a, d, n, t, t+1.1, 97.6, 100.2, 2, 2)
for t0 in (-6.6, 15.8): mullioned(a, d, n, t0+.6, t0+4.4, 99.3-.2, 101.4, 4, 1)
for u0, u1 in ((.4, 9.7), (-22.8, -11.7)):                                                  # the two front bays
    for k, at, t0, t1 in (('W', -32.9, u0, u1), ('N', u1, -32.9, VF), ('S', u0, -32.9, VF)): ashlar(k, at, t0, t1, f-1, 98.2, 3); crest(k, at, t0, t1, 98.2, .5 if k == 'W' else 0)
    m.cap(shapely.Polygon([F.xy(u, v) for u, v in ((u0, -32.9), (u1, -32.9), (u1, VF), (u0, VF))]), 98.2, ROOF, 'membrane'); a, d, n, L = side('W', -32.9, u0, u1)
    mullioned(a, d, n, L/2-2.7, L/2+2.7, 93.7, 97.0, 6, 3); mullioned(a, d, n, L/2-2.7, L/2+2.7, f+1.5, f+3.4, 6, 2); block(m, a, d, n, 0, L, 92.4, 92.75, .14, TRIM, 'granite')
    for k, at in (('N', u1), ('S', u0)):
        a, d, n, L = side(k, at, -32.9, VF)
        for t in (3.2, 9.2): mullioned(a, d, n, t, t+2.4, 93.9, 96.8, 3, 3); mullioned(a, d, n, t, t+2.4, f+1.5, f+3.4, 3, 2)
T0, T1, hall = -11.7, .4, 88.0                                                               # the porch between them, its balcony, the terrace and steps in front
F.box(T0, T1, -33.1, -23, f-1.5, 92.7, GRAN, 'granite', topcol=ROOF); F.box(T0, T1, -23, VF, f-1, 97.2, GRAN, 'granite', topcol=ROOF); crest('W', -23, T0, T1, 97.2, .5)
a, d, n, L = side('W', -33.1, T0, T1); c = L/2; ashlar('W', -33.1, T0, T1, 87, 92.7, 5); block(m, a, d, n, 0, L, 92.4, 92.8, .2, TRIM, 'granite', -.5); block(m, a, d, n, 0, L, 92.8, 93.9, .06, GRAN, 'granite', -.45); block(m, a, d, n, 0, L, 93.9, 94.1, .16, TRIM, 'granite', -.55)
for t in np.arange(.6, L-.5, 1.1): block(m, a, d, n, t, t+.55, 93.0, 93.7, .1, LEAD, 'granite')
block(m, a, d, n, c-2.2, c+2.2, 92.7, 94.9, .3, TRIM, 'granite', -.6); block(m, a, d, n, c-.7, c+.7, 93.2, 94.5, .36, GRAN2, 'granite')
for t in (c-3.6, c+3.6): block(m, a, d, n, t-.55, t+.55, hall-1, 92.4, .5, TRIM, 'granite'); block(m, a, d, n, t-.35, t+.35, 92.4, 95.2, .35, TRIM, 'granite', -.5)
arched(m, a, d, n, c, 4.4, hall, 89.9, (120, 78, 44), 'oak', TRIM, .12, 12, .55); block(m, a, d, n, c-2.75, c-2.2, hall, 89.9, .4, TRIM, 'granite'); block(m, a, d, n, c+2.2, c+2.75, hall, 89.9, .4, TRIM, 'granite')
for t in (-1.0, 1.0): block(m, a, d, n, c+t-.95, c+t+.95, hall+.03, hall+2.45, .2, (138, 88, 48), 'oak'); [panel(m, a, d, n, c+t+q-.33, c+t+q+.33, hall+.95, hall+2.2, (70, 60, 48), 'glass', .22) for q in (-.45, .45)]
panel(m, a, d, n, c-1.6, c+1.6, 90.65, 91.55, (255, 214, 150), 'warm', .2)
for t in (1.3, L-1.3): panel(m, a, d, n, t-.35, t+.35, 88.9, 91.4, LEAD, 'glass', .1); block(m, a, d, n, t-.6, t+.6, 88.55, 88.85, .15, TRIM, 'granite')
F.box(T0+1, T1-1, -40.4, -33.1, 87, 87.98, TRIM, 'granite')
for i in range(9): F.box(T0+1.6, T1-1.6, -40.4-(9-i)*.34, -40.4, 85.8, 86.42+i*.175, (168, 165, 157), 'granite')
for u in (T0+1.4, T1-1.4): rail(m, [F.at(u, -34, 87.98), F.at(u, -40.4, 87.98), F.at(u, -43.5, 86.45)], (120, 140, 140), step=1.5)
for u in (T0+1.6, T1-1.6): m.tube(F.at(u, -39.6, 87.9), F.at(u, -39.6, 91.1), .07, .05, (50, 52, 54), 'metal', 6); m.tube(F.at(u, -39.6, 91.1), F.at(u, -39.6, 91.6), .2, .16, (255, 236, 196), 'warm', 6, True)
card('irving-barber-learning-centre', 'Irving K. Barber Learning Centre', *C, 130, outlines('212c7e8c', '7efddd14')); smooth(m); m.write('irving-barber-learning-centre', '481500_5457000')
