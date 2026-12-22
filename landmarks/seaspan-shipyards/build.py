"""Seaspan Vancouver Shipyards: the blue 80 m gantry crane over the slip with a grey ship under construction, and the big assembly halls.
usage: python landmarks/seaspan-shipyards/build.py      (halls, gantry and hull measured in the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, bar, rail, curtain, mapped, card
m = Mesh(('sheet', .6, .1, None), ('metal', .45, .4, None), ('blue', .5, .1, None), ('glass', .08, .4, None), ('membrane', .9, 0, None), ('lamp', .5, 0, (1.0, .94, .82)), ('cast', .9, 0, None), ('hull', .6, .1, None))
WHITE, GREY, BLUE, BLUE2, DARK, ROOF, NAVY, RED = (212, 214, 212), (176, 181, 183), (32, 84, 156), (26, 66, 124), (58, 62, 68), (196, 199, 198), (136, 144, 150), (122, 44, 38)
g = 3.6
# ---- the halls: ribbed sheet, blue band under the eaves, tall doors at both ends, vents along the ridge
def hall(e, n, head, L, W, eave, ridge, col=WHITE, vents=0, doors=2, lean=None):
    F = Frame(m, e, n, head); a, b = L/2, W/2
    for s in (-1, 1):
        m.quad(F.at(-a-.4, s*(b+.4), eave), F.at(a+.4, s*(b+.4), eave), F.at(a+.4, 0, ridge), F.at(-a-.4, 0, ridge), ROOF, 'sheet', (*(F.v*s*.2), 1)); d = F.u*(1 if s > 0 else -1); A = np.array(F.xy(-a*(1 if s > 0 else -1), s*b)); N = F.v*s
        panel(m, A, d, N, 0, L, g-1, eave, col, 'sheet'); panel(m, A, d, N, 0, L, eave-2.4, eave-.9, BLUE, 'blue', .04); [panel(m, A, d, N, t, t+.14, g, eave-2.4, GREY, 'sheet', .05) for t in np.arange(3, L, 6)]; panel(m, A, d, N, 2, L-2, eave-5.2, eave-3.6, (150, 170, 178), 'glass', .05)
        A = np.array(F.xy(s*a, -b*(1 if s > 0 else -1))); d = F.v*(1 if s > 0 else -1); N = F.u*s; A, d = (A, d) if np.dot((d[1], -d[0]), N) > 0 else (A+d*W, -d); panel(m, A, d, N, 0, W, g-1, eave, col, 'sheet'); m.tri(F.at(s*a, -b, eave), F.at(s*a, b, eave), F.at(s*a, 0, ridge), col, 'sheet', (*N, 0)); panel(m, A, d, N, 0, W, eave-2.4, eave-.9, BLUE, 'blue', .04)
        for i in range(doors): w = W/doors; block(m, A, d, N, i*w+w*.12, i*w+w*.88, g-.5, eave-4.2, .12, BLUE2, 'blue'); [panel(m, A, d, N, i*w+w*.12, i*w+w*.88, z, z+.1, (52, 100, 170), 'blue', .14) for z in np.arange(g+2.5, eave-4.4, 2.6)]; block(m, A, d, N, i*w+w*.42, i*w+w*.58, eave-3.7, eave-3.3, .5, (255, 240, 212), 'lamp')
    for t in np.linspace(-a+8, a-8, vents) if vents else (): F.box(t-3, t+3, -2.2, 2.2, ridge-.6, ridge+1.4, GREY, 'metal')
    return F
hall(492243.5, 5462546, .6, 172, 29, 21.0, 21.6, vents=0); hall(492277, 5462560, .3, 126, 10, 16.5, 16.8, doors=1); hall(492293, 5462566, .6, 104, 33, 25.0, 26.1); hall(492295, 5462473, 0, 36, 39, 24.9, 25.4)
hall(492345, 5462534, .6, 182, 29, 23.2, 23.9, vents=9); hall(492380, 5462531, .4, 78, 30, 26.6, 28.0); hall(492381, 5462597, .4, 54, 36, 19.2, 19.8)
for n0, n1, z in ((5462518, 5462566, 25.4), (5462572, 5462607, 25.4), (5462456, 5462488, 25.4)):                          # the block shelters east of the slip
    hall(492465, (n0+n1)/2, 0, n1-n0, 29, z-3.2, z, (198, 200, 196), doors=1)
hall(492500, 5462568, .5, 58, 13, 8.5, 9.4, doors=1); hall(492500, 5462419, .5, 33, 19, 9.5, 10.5, doors=1)
# ---- the gantry: two legs on rails 82 m apart, twin girders at 75-79 m, trolley, small service crane on top
F = Frame(m, 492446.5, 5462623.2, 90); H0, H1, X = 74.6, 79.4, 41.2
for v in (-2.6, 2.6):
    F.box(-X-3, X+3, v-1.3, v+1.3, H0, H1, BLUE, 'blue', bottom=True); [F.box(t, t+.2, v-1.36, v+1.36, H0-.05, H1+.05, BLUE2, 'blue', top=False) for t in np.arange(-X, X, 5.2)]
for s in (-1, 1): F.box(s*X-1.6, s*X+1.6, -5, 5, H0-1.4, H1, BLUE, 'blue', bottom=True)
def box_leg(p, q, a, b, a2, b2, col=BLUE):
    """A tapering box from foot p to head q, half sizes a along the girder and b across."""
    P = [(p[0]+x*a, p[1]+y*b, p[2]) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; Q = [(q[0]+x*a2, q[1]+y*b2, q[2]) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i, o in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))): j = (i+1) % 4; m.quad(F.at(*P[i]), F.at(*P[j]), F.at(*Q[j]), F.at(*Q[i]), col, 'blue', (*(F.u*o[0]+F.v*o[1]), 0))
for s in (-1, 1):
    for v in (-8.2, 8.2): box_leg((s*X, v, g+2.6), (s*X, v*.36, H0), 1.2, 1.0, 1.7 if s < 0 else 1.1, 1.2)
    F.box(s*X-1.3, s*X+1.3, -11.5, 11.5, g+1.0, g+2.8, BLUE2, 'blue', bottom=True); F.box(s*X-1, s*X+1, -6.6, 6.6, 30, 31.8, BLUE, 'blue', bottom=True)
    for v in np.arange(-10.4, 10.5, 2.6): c = np.array(F.at(s*X, v, g+.55)); u = np.array((*F.u, 0)); m.tube(c-u*.35, c+u*.35, .5, .5, DARK, 'metal', 10, True)
    m.quad(F.at(s*X-.5, -120, g+.06), F.at(s*X-.5, 120, g+.06), F.at(s*X+.5, 120, g+.06), F.at(s*X+.5, -120, g+.06), (120, 118, 112), 'cast', UP)
for z in np.arange(8, H0, 5.5): rail(m, [F.at(-X-2.4, -1.5, z), F.at(-X-2.4, 1.5, z)], (220, 190, 60), 'metal', 1.1, 1.5, 1)
m.tube(F.at(-X-2.4, 1.7, g), F.at(-X-2.4, 1.7, H0), .12, .12, (220, 190, 60), 'metal', 4)
F.box(-34.5, -25.5, -5.4, 5.4, H1, 84.2, BLUE, 'blue', bottom=True, topcol=GREY); F.box(-33, -27, -3.6, 3.6, 84.2, 88, WHITE, 'sheet', topcol=GREY); F.box(-6, 3, -4.6, 4.6, H1, 82.2, WHITE, 'sheet', bottom=True, topcol=GREY)
for x in (-31, -3): [m.tube(F.at(x+q, v, H0), F.at(x+q, v, 38 if x < -10 else 50), .06, .06, DARK, 'metal', 3) for q in (-1.4, 1.4) for v in (-1.2, 1.2)]; F.box(x-2, x+2, -1.4, 1.4, (38 if x < -10 else 50)-2.6, 38 if x < -10 else 50, (222, 188, 44), 'metal', bottom=True)
rail(m, [F.at(u, -4.1, H1) for u in (-X-3, X+3)], (210, 214, 214), 'metal', 1.1, 5, 1); rail(m, [F.at(u, 4.1, H1) for u in (-X-3, X+3)], (210, 214, 214), 'metal', 1.1, 5, 1)
bar(m, F.at(X-2, 0, H1), F.at(X-2, 0, 88), .4, BLUE, 'blue'); bar(m, F.at(X+1, 0, 95.6), F.at(X-24, 0, 92.6), .28, BLUE, 'blue'); bar(m, F.at(X-2, 0, 88), F.at(X-14, 0, 93.6), .2, BLUE, 'blue'); m.tube(F.at(X-2, 0, 96), F.at(X-2, 0, 96.6), .3, .3, (255, 90, 60), 'lamp', 6, True)
# ---- the ship on the slip: bow to the north, hull to 23.5 m, house amidships and aft, still in grey primer
S = Frame(m, 492430, 5462522, .6); stem, stern, dk = 69, -78, 21.4
prof = [(stern, 9.8), (-60, 12), (20, 12), (42, 10.6), (56, 6.4), (stem, .4)]; ring = lambda k, dz=0: [(u, v*k) for u, v in prof]+[(u, -v*k) for u, v in prof[::-1]]
def hull(z0, k0, z1, k1, col):
    A, B = ring(k0), ring(k1)
    for i in range(len(A)): j = (i+1) % len(A); d = np.subtract(A[j], A[i]); L = np.hypot(*d)+1e-9; o = F.u*0+S.u*(-d[1]/L)*-1+S.v*(d[0]/L)*-1; c = np.array(S.xy(*np.add(A[i], A[j])/2))-np.array(S.xy(-5, 0)); o = o if o@c > 0 else -o; m.quad(S.at(*A[i], z0), S.at(*A[j], z0), S.at(*B[j], z1), S.at(*B[i], z1), col, 'hull', (*o, 0))
hull(6.2, .5, 7.6, .82, RED); hull(7.6, .82, 11.8, 1, RED); hull(11.8, 1, dk, 1, NAVY); m.cap(shapely.Polygon([S.xy(*x) for x in ring(1)]), dk, (126, 130, 132), 'hull'); hull(dk, 1, dk+1.1, 1, NAVY)
for u in np.arange(-70, 60, 9): S.box(u, u+2, -4, 4, g-.2, 6.6, (108, 92, 72), 'cast')
for u0, u1, w, z0, z1 in ((-66, -34, 10.4, dk, 26.2), (-60, -44, 8, 26.2, 29.4), (-24, -6, 10.4, dk, 27), (-20, -10, 7, 27, 30.4), (30, 44, 7.6, dk, 25)): S.box(u0, u1, -w, w, z0, z1, (150, 156, 160), 'hull', topcol=(134, 138, 140)); [S.box(u0-.04, u1+.04, -w-.04, w+.04, z, z+.9, DARK, 'glass', top=False) for z in np.arange(z0+1.4, z1-1, 2.9)]
m.tube(S.at(-15, 0, 30), S.at(-15, 0, 39), .4, .2, (150, 156, 160), 'hull', 6)
for s in (-1, 1):                                                                             # scaffolds along the sides
    for u in np.arange(-64, 40, 13): [bar(m, S.at(u, s*14.4, g), S.at(u, s*14.4, 20), .1, (200, 170, 70), 'metal') for _ in (0,)]
    for z in (8, 12, 16, 20): S.box(-66, 34, s*14.4-1 if s > 0 else s*14.4, s*14.4 if s > 0 else s*14.4+1, z, z+.15, (160, 150, 120), 'metal', bottom=True)
C = np.array((492436., 5462448.)); [bar(m, (C[0]-2, C[1], 4), (C[0]+dx, C[1]+30, 42), .18, (214, 60, 44), 'metal') for dx in (-4, -2.6)]; Frame(m, C[0]-2, C[1]-3, 0).box(-5, 4, -1.8, 1.8, g+.6, g+3.4, (214, 60, 44), 'metal')                     # crawler crane by the stern
rep = mapped((492240, 5462540), (492290, 5462540), (492345, 5462540), (492380, 5462530), (492430, 5462510), (492467, 5462572), (492500, 5462568), (492500, 5462419), inside=shapely.box(492400, 5462440, 492492, 5462615)); card('seaspan-shipyards', 'Seaspan Vancouver Shipyards', 492370, 5462540, 330, rep, covers=plan(m)+[[[492411, 5462450], [492450, 5462450], [492450, 5462602], [492411, 5462602]]]); grime(m, ('sheet',), 200, .7); grime(m, ('hull',), 40, .8, .92); grime(m, ('blue',), 60, .7, .92); smooth(m); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand'); m.write('seaspan-shipyards', '492000_5462500')
