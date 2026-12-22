"""The Shipyards, Lower Lonsdale: Polygon Gallery with its saw-tooth roof, the crimson-roofed Pipe Shop, the open steel shed of Shipyard Commons, the yellow crane and the Burrard Dry Dock Pier.
usage: python landmarks/shipyards/build.py      (every roof, the crane and the pier measured in the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, ground, local, curtain, rail, mapped, card
m = Mesh(('mesh', .5, .35, None), ('glass', .08, .4, None), ('metal', .45, .4, None), ('sheet', .6, .1, None), ('membrane', .9, 0, None), ('red', .55, 0, None), ('yellow', .55, 0, None), ('cast', .9, 0, None), ('wood', .85, 0, None), ('warm', .6, 0, (1.0, .78, .46)), ('lamp', .5, 0, (1.0, .92, .76)))
SILVER, SILVER2, GLASS, DARK, ROOF, CRIM, CREAM, CREAM2, RUST, YEL, CONC, WOOD = (186, 190, 192), (164, 169, 172), (70, 94, 104), (54, 58, 62), (156, 156, 151), (140, 34, 40), (206, 198, 182), (186, 178, 162), (126, 48, 40), (232, 184, 32), (170, 166, 158), (150, 112, 74)
def sider(F):
    def side(k, at, t0, t1):
        a, d, n = {'W': (F.xy(t1, at), -F.u, -F.v), 'E': (F.xy(t0, at), F.u, F.v), 'N': (F.xy(at, t1), -F.v, F.u), 'S': (F.xy(at, t0), F.v, -F.u)}[k]; return np.array(a), d, n, t1-t0
    return side
# ---- Polygon Gallery: silver mesh box over a glass ground floor, five roof lights that face north
P = Frame(m, 494128.8, 5461954.2, 302.5); side = sider(P); U0, U1, V0, V1 = -18.8, 19.4, -16.2, 15.6; g = 4.3; Z0, Z1 = 9.0, 15.0
P.box(U0, U1, V0, V1, Z0, 14.6, SILVER, 'mesh', bottom=True, topcol=ROOF, topmat='membrane') if 'topmat' in Frame.box.__code__.co_varnames else P.box(U0, U1, V0, V1, Z0, 14.6, SILVER, 'mesh', bottom=True, topcol=ROOF)
for k, at, t0, t1 in (('W', V0, U0, U1), ('E', V1, U0, U1), ('N', U1, V0, V1), ('S', U0, V0, V1)):
    a, d, n, L = side(k, at, t0, t1); block(m, a, d, n, 0, L, 14.5, Z1, .06, SILVER, 'mesh', -.3)
    for t in np.arange(1.9, L, 1.9): panel(m, a, d, n, t, t+.05, Z0, Z1, SILVER2, 'mesh', .08)
    for i, z in enumerate(np.arange(Z0+1, Z1, 1.0)): panel(m, a, d, n, 0, L, z, z+.04, SILVER2, 'mesh', .08)
    a = a-n*2.2; curtain(m, a, d, n, 2.2, L-2.2, g-.6, Z0, GLASS, SILVER, 2.4, [g+2.9], deep=.1); [m.tube((*(a+d*t+n*1.7), g-.6), (*(a+d*t+n*1.7), Z0), .16, .16, SILVER, 'metal', 8) for t in np.arange(3, L-2, 7.6)]; panel(m, a, d, n, 2.4, L-2.4, 7.9, 8.4, (255, 226, 176), 'warm', .02)
a, d, n, L = side('W', V0, U0, U1); block(m, a, d, n, 11.4, L-1.4, 11.0, 13.4, .1, DARK, 'metal'); curtain(m, a, d, n, 11.6, L-1.6, 11.15, 13.25, (58, 84, 96), DARK, 1.8, out=.13, deep=.06)   # ribbon window to the harbour
a, d, n, L = side('N', U1, V0, V1); block(m, a, d, n, 16, 26, 11.2, 12.2, .1, DARK, 'metal'); panel(m, a, d, n, 16.1, 25.9, 11.3, 12.1, (58, 84, 96), 'glass', .13)
for i in range(5):
    v = -11.0+5.35*i; w = 5.35; lo, hi, e0, e1 = 14.8, 18.2, U0, 10.4 if i < 4 else U1-.2; p, q = v+w-.35, v+w
    m.quad(P.at(e0, v, lo), P.at(e1, v, lo), P.at(e1, p, hi), P.at(e0, p, hi), SILVER, 'mesh', (*(-P.v*.5), .85)); m.quad(P.at(e0, p, hi), P.at(e1, p, hi), P.at(e1, q, hi-.1), P.at(e0, q, hi-.1), SILVER, 'mesh', UP); m.quad(P.at(e0, q, lo), P.at(e1, q, lo), P.at(e1, q, hi-.1), P.at(e0, q, hi-.1), (120, 146, 154), 'glass', (*P.v, 0))
    for u in np.arange(e0+2, e1, 2): m.tube(P.at(u, q+.04, lo), P.at(u, q+.04, hi-.1), .05, .05, SILVER, 'metal', 4)
    for u, s in ((e0, -1), (e1, 1)): m.tri(P.at(u, v, lo), P.at(u, q, lo), P.at(u, p, hi), SILVER, 'mesh', (*(P.u*s), 0)); m.tri(P.at(u, q, lo), P.at(u, q, hi-.1), P.at(u, p, hi), SILVER, 'mesh', (*(P.u*s), 0))
def shed(F, u0, u1, v0, v1, ev, ridge, vr, z0, wall, roof, doors=(), bays=5.4, clere=False):
    """A gabled shed of ribbed sheet: walls, small-paned windows, roof with overhang."""
    side = sider(F); o = .5; k = (ridge-ev)/max(vr-v0, .1); k2 = (ridge-ev)/max(v1-vr, .1)
    m.quad(F.at(u0-o, v0-o, ev-o*k), F.at(u1+o, v0-o, ev-o*k), F.at(u1+o, vr, ridge), F.at(u0-o, vr, ridge), roof, 'sheet', (*(-F.v*.5), .85)); m.quad(F.at(u0-o, v1+o, ev-o*k2), F.at(u1+o, v1+o, ev-o*k2), F.at(u1+o, vr, ridge), F.at(u0-o, vr, ridge), roof, 'sheet', (*(F.v*.5), .85))
    dk = tuple(int(c*.86) for c in roof)
    for u in np.arange(u0, u1, 1.8):
        for s, ve, kk in ((-1, v0-o, ev-o*k), (1, v1+o, ev-o*k2)): m.tube(F.at(u, ve, kk+.03), F.at(u, vr, ridge+.03), .035, .035, dk, 'sheet', 3)
    for a, at, t0, t1 in (('W', v0, u0, u1), ('E', v1, u0, u1)):
        A, d, n, L = side(a, at, t0, t1); panel(m, A, d, n, 0, L, z0, ev, wall, 'sheet'); q = int(L/bays); w = L/q
        for i in range(q): t = (i+.5)*w; block(m, A, d, n, t-1.5, t+1.5, z0+2.0, z0+4.8, .06, DARK, 'metal'); panel(m, A, d, n, t-1.4, t+1.4, z0+2.1, z0+4.7, GLASS, 'glass', .09); [panel(m, A, d, n, t+x-.03, t+x+.03, z0+2.1, z0+4.7, wall, 'sheet', .11) for x in (-.7, 0, .7)]; panel(m, A, d, n, t-1.4, t+1.4, z0+3.35, z0+3.42, wall, 'sheet', .11)
    for a, at, s in (('N', u1, 1), ('S', u0, -1)):
        A, d, n, L = side(a, at, v0, v1); panel(m, A, d, n, 0, L, z0, ev, wall, 'sheet'); m.tri(F.at(at, v0, ev), F.at(at, v1, ev), F.at(at, vr, ridge), wall, 'sheet', (*(F.u*s), 0)); block(m, A, d, n, L/2-2.6, L/2+2.6, z0, z0+4.6, .08, DARK, 'metal'); curtain(m, A, d, n, L/2-2.4, L/2+2.4, z0, z0+4.4, GLASS, DARK, 1.2, [z0+2.5], out=.12, deep=.05); block(m, A, d, n, L/2-1, L/2+1, ev+.4, ev+2.2, .05, DARK, 'metal'); panel(m, A, d, n, L/2-.9, L/2+.9, ev+.5, ev+2.1, GLASS, 'glass', .08)
A = Frame(m, 494186.2, 5461941.3, 33.5); shed(A, -29.3, 29.3, -6.9, 6.9, 10.6, 17.2, -.6, 3.4, CREAM, CRIM); A.box(8, 22, -1.6, .4, 16.2, 18.0, CREAM2, 'sheet', topcol=CRIM)
A2 = Frame(m, 494221.0, 5461946.0, 34.0); shed(A2, -16.5, 20.2, -8.9, 7.8, 9.6, 16.2, -1.2, 3.4, CREAM, CRIM)
# ---- Shipyard Commons: the old machine shop as a frame. Tall nave with glass clerestory, open lean-to roofs both sides, new blocks at the north end
S = Frame(m, 494256, 5461897, 33.7); side = sider(S); U0, U1 = -46, 44; beam = lambda a, b, r=.16, c=RUST: m.tube(a, b, r, r, c, 'red', 4)
for s in (-1, 1): m.quad(S.at(U0, s*8.4, 18.75), S.at(U1, s*8.4, 18.75), S.at(U1, .3, 23.1), S.at(U0, .3, 23.1), (112, 116, 118), 'sheet', (*(S.v*s*.45), .87)); m.quad(S.at(U0, s*8.4, 18.6), S.at(U1, s*8.4, 18.6), S.at(U1, .3, 22.95), S.at(U0, .3, 22.95), WOOD, 'wood', (0, 0, -1)); [m.tube(S.at(u, s*8.4, 18.8), S.at(u, .3, 23.15), .035, .035, (94, 98, 100), 'sheet', 3) for u in np.arange(U0, U1, 2.4)]
for k, at in (('W', -7.8), ('E', 7.8)): a, d, n, L = side(k, at, U0, U1); curtain(m, a, d, n, 0, L, 15.4, 18.6, (150, 170, 172), RUST, 1.6, [17.0], bmat='red')
def slats(v0, z0, v1, z1, u0, u1):
    """A see-through roof: glass bars between slats of wood."""
    s = np.sign(v1); [m.quad(S.at(u, v0, z0), S.at(u+.85, v0, z0), S.at(u+.85, v1, z1), S.at(u, v1, z1), (176, 186, 186), 'sheet', (*(S.v*s*.4), .9)) for u in np.arange(u0, u1, 1.3)]; [m.quad(S.at(u, v0, z0-.12), S.at(u+.85, v0, z0-.12), S.at(u+.85, v1, z1-.12), S.at(u, v1, z1-.12), WOOD, 'wood', (0, 0, -1)) for u in np.arange(u0, u1, 1.3)]
slats(-8, 14.6, -19.6, 8.7, U0, 13); slats(8, 14.6, 13, 12.6, U0, 13)
for u in np.linspace(U0, U1, 14):                                                             # frames
    for s in (-1, 1): beam(S.at(u, s*7.8, 3.6), S.at(u, s*7.8, 18.6), .24); beam(S.at(u, s*7.8, 18.6), S.at(u, .3, 22.8), .14); beam(S.at(u, s*7.8, 15.2), S.at(u, s*3.9, 20.7), .1)
    beam(S.at(u, -7.8, 18.4), S.at(u, 7.8, 18.4), .13); beam(S.at(u, .3, 18.4), S.at(u, .3, 22.8), .09)
    if u < 13: beam(S.at(u, -19.4, 3.6), S.at(u, -19.4, 8.6), .2); beam(S.at(u, -19.4, 8.5), S.at(u, -7.8, 14.4), .15); beam(S.at(u, 12.8, 4.4), S.at(u, 12.8, 12.5), .16); beam(S.at(u, 12.8, 12.4), S.at(u, 7.8, 14.4), .12)
for v, z in ((-19.4, 8.5), (-7.8, 14.4), (7.8, 14.4), (-7.8, 18.5), (7.8, 18.5), (12.8, 12.4)): beam(S.at(U0, v, z), S.at(13 if abs(v) > 8 else U1, v, z), .17)
for k, at, s in (('S', U0, -1), ('N', U1, 1)): m.tri(S.at(at, -8, 18.7), S.at(at, 8, 18.7), S.at(at, .3, 23.0), (150, 170, 172), 'glass', (*(S.u*s), 0)); [beam(S.at(at+s*.05, v, 18.7), S.at(at+s*.05, v, 23.0-abs(v-.3)*.53), .06) for v in np.arange(-6, 6.1, 2)]
for u0, u1, v0, v1, z in ((13.5, 45.5, -23.6, -8, 14.5), (13.5, 45.5, 8, 17.4, 14.4), (U0+2, 13, 13.5, 17.5, 8.9)):   # shops and restaurants
    S.box(u0, u1, v0, v1, 3, z, (92, 88, 84), 'sheet', topcol=ROOF)
    for k, at, t0, t1 in (('W', v0, u0, u1), ('E', v1, u0, u1), ('N', u1, v0, v1), ('S', u0, v0, v1)):
        a, d, n, L = side(k, at, t0, t1); curtain(m, a, d, n, .5, L-.5, 3.9, 8.0, GLASS, RUST, 2.4, [6.9], bmat='red'); block(m, a, d, n, 0, L, 8.3, 8.6, 1.2, DARK, 'metal')
        if z > 10: curtain(m, a, d, n, .5, L-.5, 9.6, 13.2, GLASS, DARK, 2.4, [12.4]); block(m, a, d, n, 0, L, z-.2, z+.5, .1, DARK, 'metal', -.3)
    for u in np.arange(u0+2, u1-2, 6): S.box(u, u+3, (v0+v1)/2-1, (v0+v1)/2+1, z, z+1.1, (170, 172, 170), 'metal')
for u in np.linspace(U0+4, 40, 8): m.tube(S.at(u, 0, 18.3), S.at(u, 0, 17.4), .03, .03, DARK, 'metal', 3); m.tube(S.at(u, 0, 17.4), S.at(u, 0, 16.9), .28, .4, (255, 236, 200), 'lamp', 8, True)
# ---- strings of lights over the plaza between the sheds and the Commons
L0, L1 = np.array((494243., 5461950.)), np.array((494222., 5461909.))
for i in range(9):
    a = L0+(L1-L0)*i/8; b = a+np.array((-13., 8.2)) if False else a+np.array((9.5, -6.2)); z = 11.2
    for q in (a, b): m.tube((*q, 3.5), (*q, z), .09, .06, DARK, 'metal', 6)
    pts = [(*(a+(b-a)*t), z-1.0*4*t*(1-t)) for t in np.linspace(0, 1, 9)]; [m.tube(x, y, .02, .02, DARK, 'metal', 3) for x, y in zip(pts, pts[1:])]; [m.tube(p, np.subtract(p, (0, 0, .22)), .07, .1, (255, 240, 205), 'lamp', 5) for p in pts[1:-1]]
# ---- the yellow crane on its lattice legs
K = Frame(m, 494199.2, 5461918.6, 190.5); base = 3.7; W, w = 5.4, 3.6; H = 18.4; leg = lambda a, b, r, c=(58, 60, 62): m.tube(a, b, r, r, c, 'metal', 5)
lv = [base, 8.7, 12.7, 15.7, H]; ww = [W-(W-w)*(z-base)/(H-base) for z in lv]
for su in (-1, 1):
    for sv in (-1, 1): leg(K.at(su*W, sv*W, base-.5), K.at(su*w, sv*w, H), .26)
for (z0, a), (z1, b) in zip(zip(lv, ww), zip(lv[1:], ww[1:])):
    for s in (-1, 1): leg(K.at(-a, s*a, z0), K.at(b, s*b, z1), .12); leg(K.at(a, s*a, z0), K.at(-b, s*b, z1), .12); leg(K.at(s*a, -a, z0), K.at(s*b, b, z1), .12); leg(K.at(s*a, a, z0), K.at(s*b, -b, z1), .12); leg(K.at(-b, s*b, z1), K.at(b, s*b, z1), .13); leg(K.at(s*b, -b, z1), K.at(s*b, b, z1), .13)
K.box(-4.6, 4.6, -4.6, 4.6, H, H+.5, YEL, 'yellow', bottom=True); K.box(-7.6, 2.2, -2.3, 2.3, 19.2, 23.1, YEL, 'yellow', bottom=True, topcol=(206, 164, 40)); m.tube(K.at(0, 0, H+.4), K.at(0, 0, 19.3), 2.1, 2.1, DARK, 'metal', 16)
for s in (-1, 1): K.box(-6.6, -1, s*2.31-.02, s*2.31+.02, 20.8, 22.2, (62, 82, 92), 'glass'); K.box(.2, 3.8, s*3.0-.7, s*3.0+.7, 19.4, 21.9, YEL, 'yellow', bottom=True); K.box(1.2, 3.84, s*3.0-.74, s*3.0+.74, 20.4, 21.6, (62, 82, 92), 'glass')
rail(m, [K.at(u, v, H+.5) for u, v in ((-4.5, -4.5), (4.5, -4.5), (4.5, 4.5), (-4.5, 4.5), (-4.5, -4.5))], YEL, 'yellow', 1.1, 1.8, 2)
f0, f1 = np.array([3.2, 20.6]), np.array([31.4, 42.6]); jd = (f1-f0)/np.hypot(*(f1-f0)); jn = np.array([-jd[1], jd[0]]); J = np.hypot(*(f1-f0)); bays = 15
def jib(t, v, o): q = f0+jd*t*J+jn*o; s = 1-.55*t; return K.at(q[0], v*s, q[1])
for v, o in ((-1.3, 0), (1.3, 0), (-1.0, 1.7), (1.0, 1.7)):
    pr = [jib(i/bays, v, o*(min(1, .25+i/2.5) if i < 3 else 1-.5*i/bays)) for i in range(bays+1)]; [m.tube(a, b, .12, .12, YEL, 'yellow', 4) for a, b in zip(pr, pr[1:])]
    if o == 0: other = [jib(i/bays, v*.77, 1.7*(min(1, .25+i/2.5) if i < 3 else 1-.5*i/bays)) for i in range(bays+1)]; [m.tube(pr[i], other[i+1], .06, .06, YEL, 'yellow', 3) for i in range(bays)]; [m.tube(pr[i], other[i], .06, .06, YEL, 'yellow', 3) for i in range(bays+1)]
for i in range(bays): m.tube(jib(i/bays, -1.3, 0), jib((i+1)/bays, 1.3, 0), .06, .06, YEL, 'yellow', 3)
for v in (-1.8, 1.8): m.tube(K.at(1.5, v, 23), K.at(-2.6, v*.4, 31), .16, .12, YEL, 'yellow', 5); m.tube(K.at(-7.2, v, 23), K.at(-2.6, v*.4, 31), .16, .12, YEL, 'yellow', 5)
m.tube(K.at(-2.6, -.8, 31), K.at(-2.6, .8, 31), .2, .2, YEL, 'yellow', 6)
for v in (-.5, .5): m.tube(K.at(-2.6, v, 31), jib(.97, v, .8), .035, .035, DARK, 'metal', 3); m.tube(K.at(-2.6, v, 31), jib(.6, v, 1.2), .035, .035, DARK, 'metal', 3)
tip = jib(1, 0, 0); m.tube(tip, (tip[0], tip[1], 20), .03, .03, DARK, 'metal', 3); K_ = (tip[0], tip[1]); m.tube((*K_, 20), (*K_, 18.6), .35, .25, YEL, 'yellow', 8, True); m.tube((*K_, 18.6), (*K_, 17.6), .1, .1, DARK, 'metal', 6)
# ---- the Burrard Dry Dock Pier: deck, gangway, rails, lamps and the glass-roofed shelter, all where the scan has them (shoreworks draws no deck this high above the water)
Q = Frame(m, 494226, 5461814, 213.6); z = 3.49; TIMBER, SIDE, PILE = (158, 146, 128), (120, 110, 98), (92, 84, 74)
for u0, u1, v0, v1 in ((-6.1, 183.3, -8.0, 7.9), (-28.7, -6.1, -3.2, 2.8)):
    r = [Q.xy(u0, v0), Q.xy(u1, v0), Q.xy(u1, v1), Q.xy(u0, v1)]; prism(m, r, z-.6, z, SIDE, 'wood', topcol=TIMBER, topmat='wood'); m.quad(*[(*q, z-.6) for q in r], SIDE, 'wood', (0, 0, -1))
for u in np.arange(-4, 183, 6.2):
    for v in (-7, -2.4, 2.4, 7): m.tube(Q.at(u, v, -3), Q.at(u, v, z-.5), .24, .24, PILE, 'wood', 7)
for u in (-25, -16): [m.tube(Q.at(u, v, -3), Q.at(u, v, z-.5), .24, .24, PILE, 'wood', 7) for v in (-2.6, 2.2)]
for way in ([(-28.5, 2.6), (-6, 2.6), (-6, 7.7), (183.1, 7.7), (183.1, -7.8), (-6, -7.8), (-6, -3.0), (-28.5, -3.0)],): rail(m, [(*Q.xy(u, v), z) for u, v in way], (150, 156, 160), 'metal', 1.1, 2.4, 3)
for u in np.arange(20, 180, 18.):
    for v in (-7.2, 7.1): p = Q.xy(u, v); m.tube((*p, z), (*p, z+5.2), .08, .06, DARK, 'metal', 6); m.tube((*p, z+5.2), (*p, z+5.6), .2, .28, (255, 236, 200), 'lamp', 8, True)
Q.box(-3.0, 11.0, -8.0, -2.8, 9.45, 9.65, (96, 128, 140), 'glass', bottom=True); [m.tube(Q.at(u, v, z), Q.at(u, v, 9.45), .11, .11, RUST, 'red', 6) for u in (-2.6, 4, 10.6) for v in (-7.5, -3.2)]
for v in (-7.5, -3.2): m.tube(Q.at(-2.8, v, 9.38), Q.at(10.8, v, 9.38), .1, .1, RUST, 'red', 6)
Q.box(-1.6, 9.6, -5.6, -5.0, z, z+.45, WOOD, 'wood')
rep = mapped(P.xy(0, 0), A.xy(0, 0), A2.xy(0, 0), S.xy(0, 0), S.xy(30, 14), S.xy(30, -15)); card('shipyards', 'The Shipyards and Polygon Gallery', 494195, 5461890, 260, {k: v for k, v in rep.items() if v.area < 4000}, covers=plan(m)); smooth(m); called(m, metal='steel', sheet='metal'); m.write('shipyards', '493500_5461500')
