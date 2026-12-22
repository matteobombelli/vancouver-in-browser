"""Prospect Point lookout: the railed timber deck at the cliff edge above the First Narrows, with its flagpole, viewers, and the S.S. Beaver cairn.
usage: python landmarks/prospect-point-lookout/build.py
Lowden's Lookout from OSM; the deck is set at the cliff edge the 2022 scan shows, about 9 m north-west of that point. Its exact plan is a stand-in."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('wood', .9, 0, None), ('stone', .95, 0, None), ('paint', .6, 0, None))
C = np.array([489650.6, 5462331.0]); A = 39.0; u, v = turn(A); g = ground(*C); Z = g(489656.6, 5462325.6)+.15
P = lambda x, y, z=0: np.array([*C, Z+z])+u*x+v*y                       # x along the edge, y out over the drop
PLAN = [(-8, -3.5), (8, -3.5), (8, 1.5), (4.5, 4.2), (-4.5, 4.2), (-8, 1.5)]
WOOD, BEAM, RAIL, STONE = (158, 124, 90), (96, 72, 52), (74, 58, 44), (146, 140, 128)
deck = shapely.Polygon([P(*p)[:2] for p in PLAN])
M.cap(deck, Z, WOOD, 'wood')
for a, b, o, L in walls(deck): panel(M, a, b, o, 0, L, Z-.45, Z, BEAM, 'wood')
for t in shapely.get_parts(shapely.constrained_delaunay_triangles(deck)): M.tri(*[(x, y, Z-.45) for x, y in t.exterior.coords[:3]], BEAM, 'wood', (0, 0, -1))
for x in np.arange(-7.2, 7.5, .9): M.quad(P(x, -3.5, .005), P(x+.04, -3.5, .005), P(x+.04, 1.6, .005), P(x, 1.6, .005), BEAM, 'wood', (0, 0, 1))
for x, y in ((-7.5, 1.3), (-4.3, 3.8), (0, 3.9), (4.3, 3.8), (7.5, 1.3), (-7.5, -2.5), (7.5, -2.5)):
    q = P(x, y); foot = min(g(*q[:2]), Z-.5)-.4
    box(M, q[:2], .34, .34, foot, Z-.4, A, BEAM, 'wood')
    if foot < Z-2: M.tube((*q[:2], foot+.4), (*P(x*.6, 0)[:2], Z-.45), .1, .1, BEAM, 'wood', 4)
edge = [PLAN[i] for i in (1, 2, 3, 4, 5, 0)]
for (x0, y0), (x1, y1) in zip(edge, edge[1:]):
    a, b = P(x0, y0), P(x1, y1); L = np.linalg.norm(b-a)
    M.tube(a+(0, 0, 1.1), b+(0, 0, 1.1), .09, .09, RAIL, 'wood', 4)
    for z in (.3, .55, .8): M.tube(a+(0, 0, z), b+(0, 0, z), .025, .025, (150, 154, 156), 'paint', 3)
    for t in np.linspace(0, 1, int(L//1.7)+2): q = a+(b-a)*t; box(M, q[:2], .14, .14, Z, Z+1.1, A, RAIL, 'wood')
for x in (-3, 2.5):                                                     # coin viewers
    q = P(x, 3.3); M.tube(q, q+(0, 0, 1.15), .08, .07, (70, 96, 104), 'paint', 6)
    M.tube(q+v*-.3+(0, 0, 1.3), q+v*.3+(0, 0, 1.3), .2, .24, (110, 150, 160), 'paint', 8, True)
q = P(-6.5, -2.6); M.tube(q, q+(0, 0, 11), .12, .07, (226, 228, 230), 'paint', 8, True)        # flagpole and flag
for x0, x1, col in ((0, .8, (196, 30, 36)), (.8, 2.4, (240, 240, 238)), (2.4, 3.2, (196, 30, 36))):
    f = [q+u*x0+(0, 0, 9.2), q+u*x1+(0, 0, 9.2), q+u*x1+(0, 0, 10.9), q+u*x0+(0, 0, 10.9)]
    M.quad(*f, col, 'paint', v); M.quad(*f, col, 'paint', -v)
for s_ in (1, -1):
    m = q+u*1.6+v*.03*s_+(0, 0, 10.05); d_ = [m+u*.55, m+(0, 0, .6), m-u*.55, m-(0, 0, .6)]
    M.quad(*d_, (196, 30, 36), 'paint', v*s_)
e, n = 489619.7, 5462297.6; z = ground(e, n)(e, n); rng = np.random.default_rng(1888)          # S.S. Beaver cairn
for k, (r, h) in enumerate(((1.25, .35), (1.05, .9), (.85, 1.45), (.66, 1.95), (.45, 2.4))):
    for i in range(int(3+r*5)):
        t = i*2*np.pi/int(3+r*5)+k; ball(M, (e+np.cos(t)*r*.6, n+np.sin(t)*r*.6, z+h-.15), r*.55, r*.55, .34, tuple(int(c*rng.uniform(.82, 1.12)) for c in STONE), 'stone', i*50, 6, 3, .2, k*10+i)
M.quad((e-.35, n-.86, z+.9), (e+.35, n-.86, z+.9), (e+.35, n-.72, z+1.5), (e-.35, n-.72, z+1.5), (92, 104, 82), 'paint', (0, -1, .2))
save(M, 'prospect-point-lookout', 'Prospect Point lookout', *C, 40)
