"""AMS Student Nest, UBC (2015): brown metal wings round a glass atrium under a folded timber roof.
usage: python landmarks/ams-nest/build.py      (outline, roofs and folds from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, curtain, mapped, card
m = Mesh(('panels', .6, .1, None), ('glass', .08, .4, None), ('metal', .45, .4, None), ('membrane', .9, 0, None), ('cedar', .7, 0, None), ('cast', .9, 0, None), ('warm', .6, 0, (1.0, .74, .42)), ('hall', .08, .4, (.44, .33, .2)))
C, HEAD = (481827.8, 5457119.79), 332; F = Frame(m, *C, HEAD); G = lambda u, v: ground(*F.xy(u, v))
TAUPE, TAUPE2, PALE, GLASS, DARK, ROOF, WOOD, CONC, LIGHT = (104, 95, 88), (88, 81, 76), (176, 186, 190), (66, 92, 104), (54, 56, 60), (152, 151, 146), (196, 142, 88), (172, 169, 161), (206, 206, 200)
def side(k, at, t0, t1):
    a, d, n = {'W': (F.xy(t1, at), -F.u, -F.v), 'E': (F.xy(t0, at), F.u, F.v), 'N': (F.xy(at, t1), -F.v, F.u), 'S': (F.xy(at, t0), F.v, -F.u)}[k]; return np.array(a), d, n, t1-t0
rng = np.random.default_rng(5)
def slots(k, at, t0, t1, z0, z1, floor=4.3, big=()):
    """Brown panels with two rows of tall narrow windows out of step, pale strips between them, and big corner windows."""
    a, d, n, L = side(k, at, t0, t1); panel(m, a, d, n, 0, L, z0, z1, TAUPE, 'panels')
    for t in np.arange(1.35, L-.3, 1.35): panel(m, a, d, n, t, t+.04, z0, z1, TAUPE2, 'panels', .015)
    for j, z in enumerate(np.arange(z0+.7, z1-3.1, floor)):
        for i, t in enumerate(np.arange(1.0, L-1.7, 1.75)):
            if any(b0-1 < t < b1 for b0, b1 in big): continue
            o, h = .35*((i+j) % 2), 2.3+.5*((i*7+j*3) % 3 == 0); block(m, a, d, n, t+o, t+o+.72, z, z+h, .05, DARK, 'metal'); panel(m, a, d, n, t+o+.05, t+o+.67, z+.05, z+h-.05, GLASS, 'glass', .08)
            if (i*5+j*2) % 3 == 0: block(m, a, d, n, t+o+.95, t+o+1.2, z-.4, z+h+.5, .06, PALE, 'metal')
    for b0, b1 in big: block(m, a, d, n, b0-.12, b1+.12, z0+.5, z1-1.1, .12, DARK, 'metal'); curtain(m, a, d, n, b0, b1, z0+.6, z1-1.2, GLASS, PALE, 1.5, [z0+4.4], out=.15)
def wing(u0, u1, v0, v1, z0, z1, sides, low=3., big={}):
    """An upper block on round columns over a set-back glass ground floor."""
    F.box(u0, u1, v0, v1, z0-.02, z1, ROOF, 'membrane', bottom=False); m.quad(*[F.at(u, v, z0) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], WOOD, 'cedar', (0, 0, -1))
    for k in 'WENS':
        at, t0, t1 = {'W': (v0, u0, u1), 'E': (v1, u0, u1), 'N': (u1, v0, v1), 'S': (u0, v0, v1)}[k]; a, d, n, L = side(k, at, t0, t1); block(m, a, d, n, 0, L, z1-.1, z1+.6, .05, TAUPE2, 'panels', -.35)
        if k in sides: slots(k, at-(0 if 1 else 0), t0, t1, z0, z1, big=big.get(k, ()))
        i = low if k in sides else 0; s = 1 if k in 'EN' else -1; a, d, n, L = side(k, at-s*i, t0+(low if ('S' if k in 'WE' else 'W') in sides else 0), t1-(low if ('N' if k in 'WE' else 'E') in sides else 0))
        g = min(ground(*(a+n)), ground(*(a+d*L+n)))-.4
        if k in sides: curtain(m, a, d, n, 0, L, g, z0, GLASS, DARK, 2.2, [g+3.1]); [m.tube((*(a+d*t+n*(low-.9)), g), (*(a+d*t+n*(low-.9)), z0), .32, .32, CONC, 'cast', 10) for t in np.arange(1.5, L, 7.5)]
Z0 = 92.4
wing(43, 55, -30, 21, Z0, 106.6, 'WN', big={'W': [(1, 5)], 'N': [(12, 18)]}); wing(30, 43, -30, -24.4, Z0, 103.0, 'WS', 2.4); F.box(43, 55, 5, 21, 106.6, 109.6, TAUPE, 'panels', topcol=ROOF); slots('E', 25, 32, 55, 88.5, 106.8); F.box(32, 55, 21, 25, 86, 106.8, TAUPE, 'panels', topcol=ROOF)
wing(-38, -8, -30, -1, Z0-.6, 102.7, 'WS', big={'W': [(24.6, 29.2)], 'S': [(.8, 5.2)]}); wing(-66, -38, 2, 25, Z0-.6, 102.6, 'WSE', big={'S': [(17.6, 22.2)], 'E': [(1, 6)]})
slots('N', -8.0, -30, -24.2, Z0-.6, 102.7)
# ---- the tall middle and its set-back top, stairs and plant
F.box(-24, 43, 0, 17.6, 100, 112.9, TAUPE, 'panels', topcol=ROOF); F.box(-24.2, 43.2, -.2, 17.8, 112.9, 113.4, TAUPE2, 'panels', topcol=ROOF)
a, d, n, L = side('E', 17.6, -24, 43); curtain(m, a, d, n, 1, L-1, 109.8, 112.4, GLASS, PALE, 1.5); a, d, n, L = side('W', 0, -8, 43); curtain(m, a, d, n, .5, L-.5, 109.9, 112.6, GLASS, PALE, 1.5)
F.box(-32, -24, 4, 21, 86, 109.6, TAUPE, 'panels', topcol=ROOF); F.box(-38, -32, 0, 10, 100, 107.7, TAUPE, 'panels', topcol=ROOF); F.box(-30, -7, -2.2, 0, 100, 106.8, TAUPE, 'panels', topcol=ROOF); F.box(-22, 36, 17.6, 20.2, 100, 109.6, TAUPE, 'panels', topcol=ROOF)
for u, l, v, w, h in ((2, 9, 4, 6, 1.7), (22, 6, 5, 5, 1.3)): F.box(u, u+l, v, v+w, 113.3, 113.3+h, (150, 152, 152), 'metal')
# ---- the east front: glass that leans back towards the top
g = min(G(-20, 26), G(30, 26))-.4; a, d, n, L = side('E', 22.8, -21, 32); curtain(m, a, d, n, 0, L, g, 103, GLASS, PALE, 1.55, [g+3.6, g+7.6, g+11.6], mat='hall'); A = lambda t, o, z: (*(a+d*t+n*o), z)
m.quad(A(0, .05, 103), A(L, .05, 103), A(L, -2.7, 109.6), A(0, -2.7, 109.6), GLASS, 'hall', (*(n*.9), .4))
for t in np.linspace(0, L, 35): m.tube(A(t, .12, 103), A(t, -2.6, 109.65), .05, .05, PALE, 'metal', 4)
for t, s in ((0, -1), (L, 1)): m.tri(A(t, 0, 103), A(t, -2.7, 109.6), A(t, -2.7, 103), TAUPE, 'panels', (*(d*s), 0)); m.quad(A(t, 0, g), A(t, -8, g), A(t, -8, 103), A(t, 0, 103), TAUPE, 'panels', (*(d*s), 0))
# ---- atrium: glass wall with timber posts, under eleven folds
V0, V1, HI, LO = -26.4, .4, 109.95, 107.3; g = G(20, -26)-.4; a, d, n, L = side('W', -23.6, -8, 30); curtain(m, a, d, n, 0, L, g, LO, GLASS, PALE, 1.53, [g+3.3, g+7.5, g+11.7, g+15.9], wide=.09, deep=.18, mat='hall')
for t in np.arange(0, L+.1, 4.6): block(m, a, d, n, max(0, t-.16), min(L, t+.16), g, LO+1, -.12, WOOD, 'cedar', -.75)
a2, d2, n2, L2 = side('W', -23.6, 30, 43); curtain(m, a2, d2, n2, 0, L2, 103, LO, GLASS, PALE, 1.5, mat='hall')
for i in range(11):
    p = -4+4.6*i; q = [(max(-8, p-2.3), LO), (p, HI), (min(43.6, p+2.3), LO)]
    for (u0, z0), (u1, z1) in zip(q, q[1:]):
        s = np.sign(z0-z1)*1.; m.quad(F.at(u0, V0, z0+.28), F.at(u1, V0, z1+.28), F.at(u1, V1, z1+.28), F.at(u0, V1, z0+.28), LIGHT, 'membrane', (*(F.u*s*.6), .8)); m.quad(F.at(u0, V0, z0), F.at(u1, V0, z1), F.at(u1, V0+3, z1), F.at(u0, V0+3, z0), WOOD, 'cedar', (0, 0, -1))
        m.quad(F.at(u0, V0, z0-.12), F.at(u1, V0, z1-.12), F.at(u1, V0, z1+.3), F.at(u0, V0, z0+.3), WOOD, 'cedar', (*-F.v, 0)); m.quad(F.at(u0, V0+.02, z0+.3), F.at(u1, V0+.02, z1+.3), F.at(u1, V0+.02, z1+.4), F.at(u0, V0+.02, z0+.4), DARK, 'metal', (*-F.v, 0))
    m.tri((*(a+d*(30-q[0][0])+n*.05), LO), (*(a+d*(30-q[2][0])+n*.05), LO), (*(a+d*(30-p)+n*.05), HI), GLASS, 'hall', (*n, 0))
# doors in the atrium front with a warm glow, the south entrance and the leaning glass wedge beside it
for t in (14, 24.6): block(m, a, d, n, t-2.6, t+2.6, g+3.0, g+3.3, 2.2, DARK, 'metal'); block(m, a, d, n, t-2, t+2, g+.4, g+3.0, .22, DARK, 'metal'); [panel(m, a, d, n, t+q-.42, t+q+.42, g+.5, g+2.8, (90, 112, 120), 'glass', .25) for q in (-1.5, -.5, .5, 1.5)]
W = [(-40, -4.6), (-64, 1.9), (-40, 1.9)]; P = shapely.Polygon([F.xy(*w) for w in W]); prism(m, P, G(-50, -4)-1, 99.4, GLASS, 'glass', topcol=ROOF, topmat='membrane')
a, d, n, L = [(q, e, w, l) for q, e, w, l in edges(P, 2) if w@F.v < -.5][0]; curtain(m, a, d, n, 0, L, G(-50, -4)-.4, 99.4, GLASS, PALE, 1.55, [91.6, 95.5], mat='hall'); block(m, a, d, n, 0, L, 99.2, 100.2, .3, TAUPE2, 'panels', -.4)
# the west steps and terrace wall
g = G(-20, -36); F.box(-33, -10, -36.5, -30.5, g-1, g+.9, CONC, 'cast')
for i in range(5): F.box(-10, 2, -36.5+i*.0, -30.5-0, g-1, g+.02, CONC, 'cast') if i == 0 else F.box(-33, -10, -36.5-(5-i)*.4, -36.5, g-1, g+.9-(5-i)*.18, LIGHT, 'cast')
card('ams-nest', 'AMS Student Nest', *C, 140, mapped(C, F.xy(0, -12), F.xy(-50, 14), F.xy(-20, -15), F.xy(48, -10))); smooth(m); m.write('ams-nest', '481500_5457000')
