"""Brock Commons Tallwood House, UBC (2017): eighteen storeys of mass timber behind pale wood-grain panels, dark window strips and two metal-clad cores.
usage: python landmarks/brock-commons-tallwood/build.py      (outline and roof from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, curtain, mapped, card
m = Mesh(('panels', .55, .1, None), ('glass', .08, .4, None), ('dark', .45, .4, None), ('membrane', .9, 0, None), ('cedar', .7, 0, None), ('cast', .9, 0, None), ('warm', .6, 0, (1.0, .78, .5)))
C, HEAD = (481718.82, 5457446.28), 62; F = Frame(m, *C, HEAD)
WOOD, WOOD2, DARK, DARK2, STEEL, GLASS, ROOF, CONC, SOFFIT = (216, 182, 124), (206, 171, 112), (60, 66, 74), (74, 80, 88), (134, 137, 140), (98, 130, 138), (120, 120, 116), (166, 163, 156), (176, 116, 62)
U, V, TOP = 28.3, 7.65, 142.0; g = min(ground(*F.xy(u, v)) for u in (-30, 0, 30) for v in (-9, 9)); FL0 = 91.4; ST = (140.75-FL0)/17
S = {'S': (F.xy(-U, V), F.u, F.v, 2*U), 'N': (F.xy(U, -V), -F.u, -F.v, 2*U), 'E': (F.xy(U, V), -F.v, F.u, 2*V), 'W': (F.xy(-U, -V), F.v, -F.u, 2*V)}
F.box(-U, U, -V, V, FL0, 140.7, DARK, 'dark', bottom=True, topcol=ROOF)
for k, (a, d, n, L) in S.items():
    a = np.array(a); block(m, a, d, n, -.6, L+.6, 140.6, TOP, .6, DARK, 'dark', -.5); block(m, a, d, n, 0, L, FL0-.25, FL0+.1, .12, DARK, 'dark')     # crown with its small overhang, belt over the ground floor
    if k in 'SN': bays = 20; w = L/bays; skip = [(12.2, 18.8), (37.9, 44.3)] if k == 'S' else []; glassy = [i*w for i in range(bays+1)]
    else: w = L/6; bays = 6; skip = []; glassy = [0, w*1.5, w*2.5, w*3.5, w*4.5, L]
    hit = lambda t0, t1: any(t0 < q1 and t1 > q0 for q0, q1 in skip); gw = .62 if k in 'SN' else .75
    for i, (x, y) in enumerate(zip(glassy, glassy[1:])):                                     # wood-grain panels between the window strips
        t0, t1 = x+gw, y-gw
        if not hit(t0, t1) and (k in 'SN' or i in (0, 4)):
            panel(m, a, d, n, t0, t1, FL0+.1, 140.6, WOOD, 'panels', .08); panel(m, a, d, n, (t0+t1)/2-.02, (t0+t1)/2+.02, FL0+.1, 140.6, WOOD2, 'panels', .09)
    for j in range(17):
        z = FL0+j*ST
        for t0, t1 in ([(0, L)] if not skip else [(0, skip[0][0]), (skip[0][1], skip[1][0]), (skip[1][1], L)]): panel(m, a, d, n, t0, t1, z-.03, z+.05, DARK, 'dark', .1)
        for t in glassy:
            if hit(t-gw, t+gw): continue
            t0, t1 = max(.02, t-gw+.05), min(L-.02, t+gw-.05); panel(m, a, d, n, t0, t1, z+.5, z+ST-.35, GLASS, 'glass', .09)
            if t1-t0 > .8: panel(m, a, d, n, t0+(t1-t0)*.62, t0+(t1-t0)*.62+.07, z+.5, z+ST-.35, DARK, 'dark', .12)
# the two cores on the south front; the western one rises over the roof
a, d, n, L = S['S']; a = np.array(a); F.box(-16.3, -9.6, 1.0, V+.35, g-1, 145.1, STEEL, 'dark', topcol=ROOF); block(m, a, d, n, 37.9, 44.3, g-1, TOP+.1, .18, DARK2, 'dark', -1)
for z in np.arange(FL0, 145, ST): block(m, a, d, n, 12.0, 18.7, z, z+.05, .37, DARK2, 'dark', .3); block(m, a, d, n, 37.9, 44.3, z, z+.05, .2, DARK, 'dark', .1)
for t in np.arange(13.1, 18.7, 1.12): panel(m, a, d, n, t, t+.05, g, 145.1, DARK2, 'dark', .37)
F.box(-8, 6, -3, 3, 140.7, 143.4, STEEL, 'dark', topcol=ROOF)
# ground floor: glass between concrete piers, canopies with timber soffits all along both sides
for k, (a, d, n, L) in S.items():
    a = np.array(a)-n*1.2+d*1.2*0; curtain(m, a, d, n, 1.2, L-1.2, g-.6, FL0, (86, 108, 112), DARK, 1.9, [g+2.9], wide=.09, bmat='dark')
    for t in np.arange(1.2, L-.9, L/round(L/5.7)): block(m, a, d, n, t-.3, t+.3, g-1, FL0, 1.1, CONC, 'cast')
    if k in 'SN':
        block(m, a, d, n, 0, L, g+3.55, g+3.85, 4.4, DARK, 'dark', .1); A = lambda t, o, z: (*(a+d*t+n*o), z); m.quad(A(0, .1, g+3.53), A(L, .1, g+3.53), A(L, 4.4, g+3.53), A(0, 4.4, g+3.53), SOFFIT, 'cedar', (0, 0, -1))
        for t in np.arange(2.9, L, 5.7): m.tube(A(t, 3.9, g+3.85), A(t, 1.3, g+5.0), .04, .04, DARK, 'dark', 4); m.quad(A(t-.8, 2.2, g+3.51), A(t+.8, 2.2, g+3.51), A(t+.8, 2.6, g+3.51), A(t-.8, 2.6, g+3.51), (255, 236, 200), 'warm', (0, 0, -1))
a, d, n, L = S['N']; a = np.array(a)-n*1.2; block(m, a, d, n, L/2-1.6, L/2+1.6, g, g+2.7, .2, DARK, 'dark'); [panel(m, a, d, n, L/2+t-.65, L/2+t+.65, g+.05, g+2.6, (120, 140, 140), 'glass', .24) for t in (-.75, .75)]
card('brock-commons-tallwood', 'Brock Commons Tallwood House', *C, 80, mapped(C)); smooth(m); m.write('brock-commons-tallwood', '481500_5457000')
