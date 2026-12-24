"""Swangard Stadium, Central Park: the covered grandstand on the west side (roof of the 2022 scan), four floodlight masts, goals and the hammer cage. Seats' colours, trusses and rooms behind are invented.
usage: python landmarks/swangard-stadium/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, lathe, card, mapped, grime
m = Mesh(('cast', .93, 0, None), ('sheet', .5, .25, None), ('steel', .5, .4, None), ('paint', .55, .05, None), ('glass', .12, .4, None), ('lamp', .5, 0, (2.4, 2.3, 2.1)), ('membrane', .95, 0, None), ('warm', .6, 0, (1.2, .95, .6)))
CONC, GREEN, STEEL, WHITE, DARK, SEAT = (172, 168, 160), (48, 92, 72), (128, 134, 136), (222, 224, 222), (52, 58, 60), ((44, 78, 128), (52, 90, 142))
C = (498370.05, 5453112.2); F = Frame(m, *C, -5.83); L = 47.4; G = 121.8; X = F.at; R = [(-13.4, 134.3), (-10.5, 133.85), (-3, 133.8), (3, 134.15), (13, 134.95)]
for (a, za), (b, zb) in zip(R, R[1:]):                                             # the folded roof, its underside and edge
    m.quad(X(-L-.6, a, za), X(L+.6, a, za), X(L+.6, b, zb), X(-L-.6, b, zb), (196, 200, 200), 'sheet', (*(F.v*(za-zb)), b-a)); m.quad(X(-L-.6, a, za-.35), X(L+.6, a, za-.35), X(L+.6, b, zb-.35), X(-L-.6, b, zb-.35), (150, 156, 156), 'sheet', (*(-F.v*(za-zb)), a-b))
    for s in (-1, 1): m.quad(X(s*(L+.6), a, za-.6), X(s*(L+.6), b, zb-.6), X(s*(L+.6), b, zb+.08), X(s*(L+.6), a, za+.08), GREEN, 'sheet', (*(F.u*s), 0))
for (v, z), s in ((R[0], -1), (R[-1], 1)): m.quad(X(-L-.6, v, z-.75), X(L+.6, v, z-.75), X(L+.6, v, z+.08), X(-L-.6, v, z+.08), GREEN, 'sheet', (*(F.v*s), 0))
rows, d, r, v0, z0 = 15, .82, .43, 10.4, 122.6                                      # the seats: 15 rows up from the front walk
F.box(-L, L, v0, 12.4, 119.8, 122.1, CONC, 'cast', topcol=(158, 156, 150)); F.box(-L, L, v0-rows*d-.9, v0-rows*d, 120.8, z0+rows*r+1.05, CONC, 'cast')
for i in range(rows):
    v, z = v0-i*d, z0+i*r; m.quad(X(-L, v, z-r), X(L, v, z-r), X(L, v, z), X(-L, v, z), CONC, 'cast', (*F.v, 0)); m.quad(X(-L, v-d, z), X(L, v-d, z), X(L, v, z), X(-L, v, z), (160, 158, 152), 'cast', UP)
    if i:
        for a in range(7): u0 = -L+1.3+a*(2*L-1.2)/7; F.box(u0, u0+(2*L-1.2)/7-1.3, v-d+.1, v-d+.5, z+.3, z+.4, SEAT[(a+i//5) % 2], 'paint'); m.quad(X(u0, v-d+.12, z+.4), X(u0+(2*L-1.2)/7-1.3, v-d+.12, z+.4), X(u0+(2*L-1.2)/7-1.3, v-d+.06, z+.78), X(u0, v-d+.06, z+.78), SEAT[(a+i//5) % 2], 'paint', (*F.v, .2))
top_ = z0+(rows-1)*r; ve = v0-rows*d
for s in (-1, 1):                                                                  # its closed ends
    P = [(12.4, 119.8), (12.4, 122.1), (v0, z0), (ve, top_), (ve, 119.8)]
    for a, b in zip(P[1:], P[2:]): m.tri(X(s*L, *P[0]), X(s*L, *a), X(s*L, *b), CONC, 'cast', (*(F.u*s), 0))
F.box(-L, L, -11.4, ve-.9, 121., 125.2, (188, 184, 174), 'cast', topcol=(150, 148, 142))
for u in np.arange(-43, 44, 7.8): F.box(u-1.6, u+1.6, -11.48, -11.4, 121.9, 124.3, (GREEN if int(u) % 3 else DARK), 'paint')                      # shutters of the rooms behind
F.box(-12, 12, -7.6, -3.4, 129.6, 132.6, WHITE, 'sheet'); F.box(-11.6, 11.6, -3.42, -3.34, 130.4, 131.9, DARK, 'glass')                      # press box under the roof
T = np.linspace(-L+1, L-1, 10)
for u in T:                                                                        # columns, a truss on every one, lamps
    m.tube(X(u, -10.9, 121), X(u, -10.9, 133.6), .22, .22, GREEN, 'steel', 6); m.tube(X(u, 1.2, 126.8), X(u, 1.2, 133.7), .2, .2, GREEN, 'steel', 6)
    m.tube(X(u, -12.8, 132.4), X(u, 12.4, 133.4), .1, .1, GREEN, 'steel', 4)
    for v in np.linspace(-11.5, 11, 9): z = np.interp(v, *zip(*R))-.35; zb = 132.4+(v+12.8)*1/25.2; m.tube(X(u, v-1.3, zb), X(u, v, z), .05, .05, GREEN, 'steel', 3); m.tube(X(u, v, z), X(u, v+1.3, zb), .05, .05, GREEN, 'steel', 3)
for u in (T[:-1]+T[1:])/2: F.box(u-1.2, u+1.2, 5.6, 5.9, 133.8, 133.95, (255, 236, 205), 'warm', bottom=True)
for v, z0_ in ((-10.9, 133.3), (1.2, 133.5)): m.tube(X(-L+1, v, z0_), X(L-1, v, z0_), .13, .13, GREEN, 'steel', 4)
for z in (122.65, 123.15): m.tube(X(-L, 12.3, z), X(L, 12.3, z), .04, .04, STEEL, 'steel', 4)
LAMPS = []
for e, n in ((498484.4, 5453183.4), (498379.7, 5453173.1), (498496.6, 5453062.3), (498391.4, 5453052.2)):   # floodlights, turned to the field
    g = ground(e, n); h = np.degrees(np.arctan2(498440-e, 5453118-n)); A = Frame(m, e, n, h); m.tube((e, n, g-.5), (e, n, 145.6), .42, .2, (176, 180, 180), 'steel', 8)
    for k, z in enumerate((142.4, 143.7, 145.0)):
        A.box(-.12, .12, -2.3, 2.3, z-.08, z+.08, STEEL, 'steel', bottom=True)
        for v in (-1.9, -.95, 0, .95, 1.9): m.quad(A.at(.5, v-.36, z-.28), A.at(.5, v+.36, z-.28), A.at(.3, v+.36, z+.4), A.at(.3, v-.36, z+.4), (255, 252, 240), 'lamp', (*A.u, -.3)); m.quad(A.at(.16, v-.36, z-.28), A.at(.16, v+.36, z-.28), A.at(.16, v+.36, z+.4), A.at(.16, v-.36, z+.4), DARK, 'steel', (*(-A.u), 0))
    LAMPS.append([e, n, 144.])
Q = Frame(m, 498439.6, 5453118.2, -5.83)
for s in (-1, 1):                                                                  # goals
    g = ground(*Q.xy(s*52, 0)); a = [Q.at(s*52, v, z) for v, z in ((-3.66, g), (-3.66, g+2.44), (3.66, g+2.44), (3.66, g))]; [m.tube(p, q, .06, .06, WHITE, 'paint', 5) for p, q in zip(a, a[1:])]; [m.tube(Q.at(s*52, v, g+2.44), Q.at(s*54, v, g), .03, .03, WHITE, 'paint', 3) for v in (-3.66, 3.66)]
c = (498394, 5453214.4); g = ground(*c)
for i in range(11): t = np.radians(i*30+15); p = (c[0]+4.4*np.sin(t), c[1]+4.4*np.cos(t)); m.tube((*p, g-.2), (*p, g+5.4), .05, .05, STEEL, 'steel', 4); i and m.tube((*o, g+5.3), (*p, g+5.3), .03, .03, STEEL, 'steel', 3); o = p
ids = [i for i, q in mapped((498371.7, 5453113.1)).items() if q.area > 1000]; print([i[:8] for i in ids])
S = [list(np.round(F.xy(*q), 1)) for q in ((-L-1, -14), (L+1, -14), (L+1, 13.6), (-L-1, 13.6))]
card('swangard-stadium', 'Swangard Stadium', 498425, 5453118, 190, ids, covers=[S], lights=LAMPS); grime(m, ('cast',), 60, .15, .92, 4, 3., .3); m.write('swangard-stadium', leaf(498425, 5453118))
