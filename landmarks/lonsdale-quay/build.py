"""Lonsdale Quay: the public market under its red Q, and the SeaBus terminal with a SeaBus at the berth.
usage: python landmarks/lonsdale-quay/build.py      (roofs, sign tower, berths and vessel measured in the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, called, ground, local, curtain, rail, mapped, card
m = Mesh(('panels', .7, 0, None), ('glass', .08, .4, None), ('metal', .45, .4, None), ('membrane', .9, 0, None), ('red', .5, 0, None), ('sign', .5, 0, (1.0, .06, .05)), ('warm', .6, 0, (1.0, .74, .42)), ('cast', .9, 0, None), ('hull', .4, .1, None), ('board', .9, 0, None))
WHITE, CREAM, TRIM, GLASS, RED, ROOF, DARK, CONC, STEEL = (222, 221, 214), (206, 200, 186), (128, 138, 142), (78, 104, 114), (176, 38, 34), (160, 160, 154), (62, 66, 70), (168, 164, 156), (200, 204, 206)
C, HEAD = (494048.12, 5461962.56), 33.7; F = Frame(m, *C, HEAD); to, back = local(C, HEAD); g0 = 3.9
def side(k, at, t0, t1):
    a, d, n = {'W': (F.xy(t1, at), -F.u, -F.v), 'E': (F.xy(t0, at), F.u, F.v), 'N': (F.xy(at, t1), -F.v, F.u), 'S': (F.xy(at, t0), F.v, -F.u)}[k]; return np.array(a), d, n, t1-t0
def shops(k, at, t0, t1, z0, z1, bay=4.2):
    """Market front: big shop windows with red posts, a white band above."""
    a, d, n, L = side(k, at, t0, t1); panel(m, a, d, n, 0, L, z0-1, z1, WHITE, 'panels'); curtain(m, a, d, n, .3, L-.3, z0+.1, z1-1.0, GLASS, TRIM, bay/3, [z0+2.6], wide=.06, deep=.1)
    for t in np.linspace(0, L, max(1, round(L/bay))+1): block(m, a, d, n, max(0, t-.16), min(L, t+.16), z0-1, z1-.9, .24, RED, 'red')
    block(m, a, d, n, 0, L, z1-.25, z1, .3, RED, 'red')
def rooms(k, at, t0, t1, z0, z1, floor=3.2, bay=3.6):
    """Hotel floors: white walls, wide windows, small red balcony rails."""
    a, d, n, L = side(k, at, t0, t1); panel(m, a, d, n, 0, L, z0, z1, WHITE, 'panels'); k = max(1, round(L/bay)); w = L/k
    for z in np.arange(z0+.5, z1-2.4, floor):
        block(m, a, d, n, 0, L, z-.45, z-.3, .1, CREAM, 'panels')
        for i in range(k): t = i*w+w*.17; panel(m, a, d, n, t, t+w*.66, z, z+2.1, GLASS, 'glass', .06); panel(m, a, d, n, t+w*.32, t+w*.34, z, z+2.1, WHITE, 'panels', .1); block(m, a, d, n, t-.1, t+w*.66+.1, z+.75, z+.85, .5, RED, 'red', .42); block(m, a, d, n, t-.1, t+w*.66+.1, z-.12, z, .5, WHITE, 'panels')
def cap(u0, u1, v0, v1, z, wall=.5): F.box(u0, u1, v0, v1, z-.3, z, WHITE, 'panels', topcol=ROOF); [F.box(*r, z, z+wall, WHITE, 'panels') for r in ((u0, u1, v0, v0+.25), (u0, u1, v1-.25, v1), (u0, u0+.25, v0, v1), (u1-.25, u1, v0, v1))]
# ---- the market: two shop floors all round, the long upper block, lower wings and the hotel at the north end
base = ((-60, 30, -11, 19), (-57, 56, -21, -11), (30, 58, -21, 9))
for k, at, t0, t1 in (('S', -60, -11, 19), ('E', 19, -60, 30), ('W', -21, -57, 56), ('S', -57, -21, -11), ('N', 57, -21, 9), ('E', 9, 30, 57)): shops(k, at, t0, t1, g0, 8.3); shops(k, at, t0, t1, 8.9, 12.6)
F.box(-60, 30, -11, 19, 12.3, 12.6, WHITE, 'panels', topcol=ROOF); F.box(-57, 57, -21, -11, 12.3, 12.6, WHITE, 'panels', topcol=ROOF); F.box(30, 57, -11, 9, 12.3, 12.6, WHITE, 'panels', topcol=ROOF)
for k, at, t0, t1 in (('W', -4, -55, 29), ('E', 18.6, -55, 29), ('S', -56.5, -4, 18.6), ('N', 29, -4, 18.6)): rooms(k, at, t0, t1, 12.6, 18.9)
cap(-56.5, 29, -4, 18.6, 18.9); F.box(-53, 13, -11, -4, 12.6, 16.0, CREAM, 'panels', topcol=ROOF); a, d, n, L = side('W', -11, -53, 13); curtain(m, a, d, n, .3, L-.3, 13.2, 15.4, GLASS, RED, 2.2, bmat='red')
for k, at, t0, t1 in (('W', -20, 26, 54), ('N', 54, -20, 8), ('E', 8, 29, 54), ('S', 26, -20, -4)): rooms(k, at, t0, t1, 12.6, 16.5)
cap(26, 54, -20, 8, 16.5)
for u0, u1, v0, v1, h in ((-44, -38, 4, 9, 1.8), (-30, -26, 2, 6, 1.4), (4, 10, 5, 12, 2.0), (20, 24, 8, 13, 1.7)): F.box(u0, u1, v0, v1, 18.9, 18.9+h, (176, 178, 176), 'metal')
# glass barrel over the west arcade, sloped greenhouses along the water side
def barrel(u0, u1, v, r, z, n=8):
    t = np.linspace(0, np.pi, n+1)
    for a, b in zip(t, t[1:]): m.quad(F.at(u0, v-r*np.cos(a), z+r*.75*np.sin(a)), F.at(u1, v-r*np.cos(a), z+r*.75*np.sin(a)), F.at(u1, v-r*np.cos(b), z+r*.75*np.sin(b)), F.at(u0, v-r*np.cos(b), z+r*.75*np.sin(b)), GLASS, 'glass', (*(-F.v*np.cos((a+b)/2)), np.sin((a+b)/2)))
    for u in np.arange(u0, u1+.1, 2.25):
        for a, b in zip(t, t[1:]): m.tube(F.at(u, v-(r+.05)*np.cos(a), z+(r*.75+.05)*np.sin(a)), F.at(u, v-(r+.05)*np.cos(b), z+(r*.75+.05)*np.sin(b)), .06, .06, WHITE, 'metal', 4)
    for a in t[1:-1:2]: m.tube(F.at(u0, v-(r+.04)*np.cos(a), z+(r*.75+.04)*np.sin(a)), F.at(u1, v-(r+.04)*np.cos(a), z+(r*.75+.04)*np.sin(a)), .04, .04, WHITE, 'metal', 4)
    for u, s in ((u0, -1), (u1, 1)): [m.tri(F.at(u, v, z), F.at(u, v-r*np.cos(a), z+r*.75*np.sin(a)), F.at(u, v-r*np.cos(b), z+r*.75*np.sin(b)), GLASS, 'glass', (*(F.u*s), 0)) for a, b in zip(t, t[1:])]
barrel(-35, 10, -16.4, 3.6, 12.6); barrel(-30, -8, 19.0, 2.6, 12.0, 6)
def lean(u0, u1, v0, z0, v1, z1):
    m.quad(F.at(u0, v0, z0), F.at(u1, v0, z0), F.at(u1, v1, z1), F.at(u0, v1, z1), GLASS, 'glass', (*(F.v*.6), .8)); a, d, n, L = side('E', v1, u0, u1); curtain(m, a, d, n, 0, L, g0-.5, z1, GLASS, WHITE, 1.8, [g0+2.6, 8.4])
    for u in np.arange(u0, u1+.1, 1.8): m.tube(F.at(u, v0, z0+.04), F.at(u, v1, z1+.04), .05, .05, WHITE, 'metal', 4)
    for u, s in ((u0, -1), (u1, 1)): m.quad(F.at(u, v0, g0-.5), F.at(u, v1, g0-.5), F.at(u, v1, z1), F.at(u, v0, z0), GLASS, 'glass', (*(F.u*s), 0))
lean(-56, -36, 19, 12.4, 23.6, 11.4); lean(-34, -12, 19, 11.8, 23.4, 8.6); lean(32, 56, 9.1, 12.2, 19, 7.4)
# round atrium with its glass cone, and the raised oval on the hotel roof
c = np.array(to((494056.0, 5461986.2))); q = lambda r, t, z, o=c: F.at(o[1]+r*np.cos(t), o[0]+r*np.sin(t), z); T = np.linspace(0, 2*np.pi, 25)
for a, b in zip(T, T[1:]):
    w = F.u*np.cos((a+b)/2)+F.v*np.sin((a+b)/2); m.quad(q(7.6, a, 12), q(7.6, b, 12), q(7.6, b, 17.1), q(7.6, a, 17.1), WHITE, 'panels', (*w, 0)); m.quad(q(7.6, a, 17.1), q(7.6, b, 17.1), q(4.4, b, 17.2), q(4.4, a, 17.2), ROOF, 'membrane', UP); m.quad(q(4.4, a, 17.2), q(4.4, b, 17.2), q(4.4, b, 18.4), q(4.4, a, 18.4), GLASS, 'glass', (*w, 0)); m.tri(q(4.6, a, 18.4), q(4.6, b, 18.4), q(0, 0, 21.1), GLASS, 'glass', (*(w*.5), .85)); m.tube(q(4.6, a, 18.45), q(.1, a, 21.1), .05, .05, WHITE, 'metal', 4)
c2 = np.array(to((494065, 5462003)))
for a, b in zip(T, T[1:]): w = F.u*np.cos((a+b)/2)+F.v*np.sin((a+b)/2); m.quad(q(6, a, 16.4, c2), q(6, b, 16.4, c2), q(6, b, 18.6, c2), q(6, a, 18.6, c2), GLASS if int(round(a*3.82)) % 2 else WHITE, 'glass' if int(round(a*3.82)) % 2 else 'panels', (*w, 0)); m.tri(q(6.3, a, 18.6, c2), q(6.3, b, 18.6, c2), q(0, 0, 19.6, c2), ROOF, 'membrane', UP)
# ---- the Q: a red steel tower with landings, the ring sign on its mast
Q = np.array((494034.4, 5461897.3)); S = Frame(m, *Q, HEAD); lat = lambda p, r=.09: m.tube(*p, r, r, RED, 'red', 5); W = 2.7
for z in (8.5, 12.5, 16.5, 18.5, 20.5): S.box(-W-.4, W+.4, -W-.4, W+.4, z-.15, z, RED, 'red', bottom=True); rail(m, [S.at(u, v, z) for u, v in ((-W-.3, -W-.3), (W+.3, -W-.3), (W+.3, W+.3), (-W-.3, W+.3), (-W-.3, -W-.3))], RED, 'red', 1.05, 1.5, 2) if z < 21 else None
Z = [g0-.6, 8.4, 12.4, 16.4, 20.4]
for u in (-W, W):
    for v in (-W, W): lat((S.at(u, v, Z[0]), S.at(u, v, Z[-1])), .16); lat((S.at(u, v, Z[-1]), S.at(u*.22, v*.22, 25.2)), .12)
for z0, z1 in zip(Z, Z[1:]):
    for s in (-W, W): lat((S.at(-W, s, z0), S.at(W, s, z1)), .08); lat((S.at(W, s, z0), S.at(-W, s, z1)), .08); lat((S.at(s, -W, z0), S.at(s, W, z1)), .08); lat((S.at(s, W, z0), S.at(s, -W, z1)), .08)
for i in range(4):                                                                            # stairs that turn inside the tower
    z0, z1 = Z[i], Z[i+1]; s = 1 if i % 2 else -1; a, b = S.at(-1.8, s*1.2, z0), S.at(1.8, s*1.2, z1); [m.tube(np.add(a, (0, 0, k)), np.add(b, (0, 0, k)), .07, .07, RED, 'red', 4) for k in (0, 1)]
m.tube(S.at(0, 0, 20.4), S.at(0, 0, 30.4), .28, .2, RED, 'red', 8); n = np.array([np.sin(np.radians(212)), np.cos(np.radians(212))]); d = np.array([-n[1], n[0]]); zc, R1, R0, th = 33.05, 2.65, 1.75, .45; X = lambda r, t, o: (*(Q+d*(-r*np.sin(t))+n*o), zc+r*np.cos(t)); T = np.linspace(0, 2*np.pi, 33)
for a, b in zip(T, T[1:]):
    w = (*(d*(-np.sin((a+b)/2))), np.cos((a+b)/2))
    for o, s in ((th, 1), (-th, -1)): m.quad(X(R0, a, o), X(R0, b, o), X(R1, b, o), X(R1, a, o), (208, 34, 30), 'sign', (*(n*s), 0))
    m.quad(X(R1, a, -th), X(R1, b, -th), X(R1, b, th), X(R1, a, th), RED, 'red', w); m.quad(X(R0, a, -th), X(R0, b, -th), X(R0, b, th), X(R0, a, th), RED, 'red', tuple(-x for x in w))
for s in (1, -1):                                                                             # the tail, to the lower right from either side
    e = -d*s if s > 0 else -d*s; A = lambda x, z, o: (*(Q+(-d*s)*0+np.array([n[1], -n[0]])*(-s)*x+n*s*o), zc+z); m.quad(A(.55, -.75, th+.03), A(1.15, -.35, th+.03), A(2.75, -2.35, th+.03), A(2.1, -2.75, th+.03), (208, 34, 30), 'sign', (*(n*s), 0))
# ---- SeaBus terminal: low ribbed roof over both berths, folded down to a gutter in the middle
g = max(mapped((493920, 5461890)).values(), key=lambda p: p.area); g = shapely.transform(g, to); gu = shapely.transform(shapely.geometry.polygon.orient(max(mapped((493920, 5461890)).values(), key=lambda p: p.area)), to)
from pipeline.common.scan import read
b = shapely.transform(gu, back).bounds; p = read(b); q_ = to(np.c_[p.x, p.y]); k = p.z > 4.6; q_, z_ = q_[k], p.z[k]
roof = gu.buffer(-1.2).buffer(1.2); u0, u1 = gu.bounds[1], gu.bounds[3]; v0, v1 = gu.bounds[0], gu.bounds[2]; SV, SU = np.arange(v0-1, v1+4.5, 4.5), np.arange(u0-1, u1+6, 6)
from scipy.spatial import cKDTree
tree = cKDTree(q_); H = np.array([[np.median(z_[tree.query((v, u), 24)[1]]) for v in SV] for u in SU]); hz = lambda v, u: float(np.clip(H[min(len(SU)-1, max(0, round((u-SU[0])/6))), min(len(SV)-1, max(0, round((v-SV[0])/4.5)))], 5.2, 8.7))
wet = lambda poly: shapely.intersection(poly, roof)
def hat(v, u):
    i = np.clip((u-SU[0])/6, 0, len(SU)-1.001); j = np.clip((v-SV[0])/4.5, 0, len(SV)-1.001); a, b_ = int(i), int(j); s, t = i-a, j-b_; return float(np.clip((H[a, b_]*(1-s)*(1-t)+H[a+1, b_]*s*(1-t)+H[a, b_+1]*(1-s)*t+H[a+1, b_+1]*s*t), 5.2, 8.7))
low = [(v, u) for v, u in roof.exterior.coords]
for v in SV[:-1]:
    for u in SU[:-1]:
        for tri in (((v, u), (v+4.5, u), (v+4.5, u+6)), ((v, u), (v+4.5, u+6), (v, u+6))):
            c_ = shapely.intersection(shapely.Polygon(tri), roof)
            for part in shapely.get_parts(c_):
                if part.geom_type != 'Polygon' or part.area < .05: continue
                r = list(part.exterior.coords)[:-1]
                for i in range(1, len(r)-1): P3 = [(*back(np.array(x)), hat(*x)) for x in (r[0], r[i], r[i+1])]; m.tri(*P3, (112, 116, 120), 'metal', UP); m.tri(*[(x, y, z-.35) for x, y, z in P3], (216, 216, 210), 'panels', (0, 0, -1))
ring = np.array(shapely.geometry.polygon.orient(roof).exterior.segmentize(4).coords); sea = [ground(*back(x)) for x in ring]
for a, b_ in zip(ring, ring[1:]):
    A, B = back(a), back(b_); e = B-A; L = np.hypot(*e)
    if L < .2: continue
    n_ = (e[1]/L, -e[0]/L, 0); m.quad((*A, hat(*a)-.4), (*B, hat(*b_)-.4), (*B, hat(*b_)+.12), (*A, hat(*a)+.12), (30, 74, 140), 'red', n_)
    m.quad((*(A-np.array(n_[:2])*1.2), 3.1), (*(B-np.array(n_[:2])*1.2), 3.1), (*(B-np.array(n_[:2])*1.2), hat(*b_)-.4), (*(A-np.array(n_[:2])*1.2), hat(*a)-.4), GLASS, 'glass', n_); m.tube((*(A-np.array(n_[:2])*1.05), 1.0), (*(A-np.array(n_[:2])*1.05), hat(*a)-.2), .1, .1, WHITE, 'metal', 6)
floor = shapely.transform(roof.buffer(-.4), back); [prism(m, x, 1.9, 3.1, CONC, 'cast') for x in shapely.get_parts(floor) if x.area > 5]
for v in np.arange(v0+4, v1, 9):                                                             # piles under the deck
    for u in np.arange(u0+4, u1, 9):
        if roof.contains(shapely.Point(v, u)): e, n1 = back((v, u)); m.tube((e, n1, -3), (e, n1, 1.9), .4, .4, (120, 114, 104), 'cast', 8)
# the concourse between terminal, bus loop and market, and the round-ended waiting hall
for x, z in ((mapped((493925, 5461946)), 9.9), (mapped((493955, 5461948)), 9.8), (mapped((493938, 5461925)), 6.2)):
    for q in x.values(): 
        if q.area > 3000: continue
        prism(m, q, z-.9, z, WHITE, 'panels', topcol=ROOF, topmat='membrane', bottom=True) if 'bottom' in prism.__code__.co_varnames else prism(m, q, z-.9, z, WHITE, 'panels', topcol=ROOF, topmat='membrane')
        for a, d, n, L in edges(q, 2):
            if L > 3: curtain(m, a-n*1.0, d, n, 1, L-1, 3.0, z-.9, GLASS, RED, 2.6, [5.8], bmat='red')
# ---- the SeaBus: twin hulls, blue below a yellow line, glass all round, wheelhouse amidships under a mast; alike at both ends
B = Frame(m, 493899.3, 5461835.4, 31.6); BLUE, YELL, BLACK = (28, 78, 158), (236, 188, 40), (30, 34, 40); hl, hw = 17.2, 6.2
def tier(z0, z1, c0, c1, col, mat, w=hw, l=hl, cut=2.6):
    P = [(-l, -w+cut), (-l+cut, -w), (l-cut, -w), (l, -w+cut), (l, w-cut), (l-cut, w), (-l+cut, w), (-l, w-cut)]
    for (u, v), (u2, v2) in zip(P, P[1:]+P[:1]): e = (F.u*0, 0); A, B1, C1, D1 = B.at(u*c0, v*c0, z0), B.at(u2*c0, v2*c0, z0), B.at(u2*c1, v2*c1, z1), B.at(u*c1, v*c1, z1); o = np.array([B.u*(u+u2)/2/l+B.v*(v+v2)/2/w])[0]; m.quad(A, B1, C1, D1, col, mat, (*o, 0))
    m.cap(shapely.Polygon([B.xy(u*c1, v*c1) for u, v in P]), z1, (224, 226, 226), 'panels')
for s in (-1, 1): B.box(-hl+.6, hl-.6, s*4.3-1.7, s*4.3+1.7, -1, .9, (120, 30, 28), 'hull')
tier(.9, 2.5, .985, 1, BLUE, 'hull'); tier(2.5, 2.75, 1, 1, YELL, 'hull'); tier(2.75, 3.2, 1, 1, (236, 238, 238), 'hull'); tier(3.2, 4.9, 1, .97, BLACK, 'glass'); tier(4.9, 5.3, .985, .985, (236, 238, 238), 'hull')
for u in np.arange(-14, 14.1, 3.5): [m.tube(B.at(u, s*(hw+.02), 3.2), B.at(u, s*(hw*.97+.05), 4.9), .07, .07, (236, 238, 238), 'hull', 4) for s in (-1, 1)]
for s in (-1, 1): [B.box(u-1.1, u+1.1, s*hw-.06, s*hw+.06, 1.6, 4.7, (190, 194, 196), 'metal') for u in (-8.5, -3, 3, 8.5)]
tier(5.3, 6.4, .52, .5, (236, 238, 238), 'hull', cut=2); tier(6.4, 7.9, .32, .34, BLACK, 'glass', cut=1.5); tier(7.9, 8.2, .37, .37, (236, 238, 238), 'hull', cut=1.5)
for u, v in ((-.8, -.8), (.8, -.8), (.8, .8), (-.8, .8)): m.tube(B.at(u, v, 8.2), B.at(u*.25, v*.25, 13.6), .07, .05, (232, 234, 234), 'metal', 4)
for z in (9.4, 10.6, 11.8): B.box(-.7*(14-z)/5.8-.1, .7*(14-z)/5.8+.1, -.7*(14-z)/5.8-.1, .7*(14-z)/5.8+.1, z, z+.07, (232, 234, 234), 'metal')
B.box(-.15, .15, -1.4, 1.4, 12.4, 12.7, (232, 234, 234), 'metal'); m.tube(B.at(0, 0, 13.6), B.at(0, 0, 15.8), .05, .04, (232, 234, 234), 'metal', 4)
# the public deck on piles round the Q tower, where the ground as drawn is already water: outline and height from the scan
from pipeline.common.scan import read as scan
from scipy import ndimage as nd
p = scan((493980, 5461860, 494060, 5461935)); X, Y = np.meshgrid(np.arange(493980.5, 494060), np.arange(5461860.5, 5461935)); A = np.zeros(X.shape); k = (p.z > 2.5) & (p.z < 4.4); np.add.at(A, (np.clip((p.y[k]-5461860).astype(int), 0, 74), np.clip((p.x[k]-493980).astype(int), 0, 79)), 1); D = nd.binary_opening(nd.binary_closing(A > 1, iterations=2), iterations=2); lab, cnt = nd.label(D)
D = lab == 1+np.argmax(nd.sum(D, lab, range(1, cnt+1))); dk = shapely.union_all([shapely.box(x-.5, y-.5, x+.5, y+.5) for x, y in zip(X[D], Y[D])]).buffer(.8).buffer(-1.6).buffer(.8).simplify(.7); dk = max(shapely.get_parts(dk), key=lambda q: q.area); k &= shapely.contains_xy(dk, p.x, p.y); wet = np.array([ground(x, y) < 1.5 for x, y in zip(p.x[k][::7], p.y[k][::7])]); zd = float(np.median(p.z[k][::7][wet])); print('quay deck', round(dk.area), 'm2 at', round(zd, 2))
low = shapely.union_all([shapely.box(x-1, y-1, x+1, y+1) for x, y in zip(X[::2, ::2].ravel(), Y[::2, ::2].ravel()) if ground(x, y) < zd-.25]).buffer(1.2).intersection(dk); low = [q for q in shapely.get_parts(low) if q.area > 12]
for q in low:
    q = shapely.Polygon(q.exterior).simplify(.3); prism(m, ccw(np.asarray(q.exterior.coords)[:-1]), zd-.45, zd, (150, 128, 102), 'board', topcol=(158, 138, 112), topmat='board'); x0, y0, x1, y1 = q.bounds; rail(m, [(*c, zd) for c in np.asarray(q.exterior.coords) if ground(*c) < 1.5], (196, 60, 48), 'metal', 1.1, 2.4, 3)
    for e in np.arange(x0+1, x1, 5): [m.tube((e, n, -3), (e, n, zd-.4), .22, .22, (96, 84, 70), 'board', 7) for n in np.arange(y0+1, y1, 5) if q.contains(shapely.Point(e, n)) and ground(e, n) < 1.5]
deck = dk.buffer(-2.2); lamps = 0
for e in np.arange(493990, 494056, 9.):                                                          # lamps only where there is deck or quay to stand on
    for n in np.arange(5461866, 5461930, 9.):
        if lamps < 6 and deck.contains(shapely.Point(e, n)): lamps += 1; zf = max(zd, ground(e, n)); m.tube((e, n, zf), (e, n, zf+4.6), .07, .05, DARK, 'metal', 6); m.tube((e, n, zf+4.6), (e, n, zf+4.95), .2, .16, (255, 236, 200), 'warm', 8, True)
rep = mapped(F.xy(0, 5), F.xy(23, -6.5), F.xy(40, -7), (493920, 5461890), (493925, 5461946), (493955, 5461948), (493938, 5461925), (493965, 5461950))
card('lonsdale-quay', 'Lonsdale Quay Market and SeaBus terminal', 493990, 5461930, 210, {k: v for k, v in rep.items() if v.area < 9000}); smooth(m); called(m, red='paint'); m.write('lonsdale-quay', '493500_5461500')
