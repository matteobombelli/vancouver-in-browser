"""New Westminster Quay: the paddle steamer Samson V (1937) at her berth and the giant Tin Soldier on the esplanade. Length, beam, decks, wheelhouse, funnel and wheel of the ship and the soldier's height and shoulders are read off the 2022 scan;
uniform, rigging and windows are drawn from knowledge.  usage: python landmarks/new-westminster-quay/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions')); from shapes import ring, loft, ball, turn, box; import importlib.util, kit
q_ = importlib.util.spec_from_file_location('ports', pathlib.Path(__file__).resolve().parents[1]/'port-cranes/shapes.py'); P_ = importlib.util.module_from_spec(q_); q_.loader.exec_module(P_); Frame, prism, UP = P_.Frame, P_.prism, P_.UP
m = kit.Mesh(('painted', .7, 0, None), ('board', .9, 0, None), ('siding', .8, 0, None), ('glass', .1, .4, None), ('steel', .6, .3, None), ('cast', .9, 0, None), ('lamp', .5, 0, (1.5, 1.2, .8)))
WHITE, HULL, RED, DECK, GLASS, BLACK, MAST, TRIM = (236, 234, 226), (44, 44, 46), (168, 44, 36), (142, 126, 104), (56, 68, 76), (38, 38, 40), (170, 134, 88), (120, 44, 38)
# ---- Samson V: bow to the north-west, u runs aft
F = Frame(m, 506427.9, 5449644.8, 140.22); T = [(-20.5, .6), (-19, 2.2), (-16, 4.), (-12, 4.9), (-6, 5.1), (12, 5.1), (17, 4.7)]; f = lambda u: float(np.interp(u, *zip(*T))); S = np.linspace(-20.5, 17, 20)
for a, b in zip(S[:-1], S[1:]):
    for q in (-1, 1): m.quad(F.at(a, q*f(a)*.94, -.8), F.at(b, q*f(b)*.94, -.8), F.at(b, q*f(b), 1.55), F.at(a, q*f(a), 1.55), HULL, 'painted', (*(F.v*q), 0)); m.quad(F.at(a, q*f(a), 1.55), F.at(b, q*f(b), 1.55), F.at(b, q*f(b), 1.75), F.at(a, q*f(a), 1.75), WHITE, 'painted', (*(F.v*q), 0))
    m.quad(F.at(a, -f(a), 1.75), F.at(b, -f(b), 1.75), F.at(b, f(b), 1.75), F.at(a, f(a), 1.75), DECK, 'board', UP)
m.quad(F.at(17, -4.7, -.8), F.at(17, 4.7, -.8), F.at(17, 4.7, 1.75), F.at(17, -4.7, 1.75), HULL, 'painted', (*F.u, 0))
def windows(u0, u1, v, z0, z1, pitch, w=.8):
    for u in np.arange(u0+pitch/2, u1, pitch):
        for q in (-1, 1): m.quad(F.at(u-w/2, q*(v+.04), z0), F.at(u+w/2, q*(v+.04), z0), F.at(u+w/2, q*(v+.04), z1), F.at(u-w/2, q*(v+.04), z1), GLASS, 'glass', (*(F.v*q), 0))
def rail(u0, u1, v, z, h=1.):
    n = max(1, round((u1-u0)/2.2)); K = np.linspace(u0, u1, n+1)
    for q in (-1, 1):
        for k in (.5, 1.): m.tube(F.at(u0, q*v, z+h*k), F.at(u1, q*v, z+h*k), .03, .03, WHITE, 'steel', 4)
        for u in K: m.tube(F.at(u, q*v, z), F.at(u, q*v, z+h), .035, .035, WHITE, 'steel', 4)
F.box(-8, 15, -3.9, 3.9, 1.75, 3.95, WHITE, 'siding'); windows(-7, 14, 3.9, 2.5, 3.4, 2.1); F.box(-8.6, 16.2, -4.9, 4.9, 3.95, 4.12, DECK, 'board', True); [m.tube(F.at(u, q*4.75, 1.75), F.at(u, q*4.75, 3.95), .06, .06, WHITE, 'painted', 4) for u in np.arange(-8, 16.1, 3.) for q in (-1, 1)]
F.box(-7.2, 11, -3.2, 3.2, 4.12, 6.25, WHITE, 'siding'); windows(-6.6, 10.6, 3.2, 4.8, 5.75, 1.9); F.box(-8.4, 12.2, -4.9, 4.9, 6.25, 6.42, WHITE, 'painted', True, topcol=(120, 124, 122)); rail(-8.4, 16., 4.8, 4.12); [m.tube(F.at(u, q*4.75, 5.1), F.at(u, q*4.75, 6.25), .05, .05, WHITE, 'painted', 4) for u in np.arange(-8, 12.1, 3.) for q in (-1, 1)]
F.box(-7.9, -4.2, -2.5, 2.5, 6.42, 8.4, WHITE, 'siding'); F.box(-8.5, -3.8, -3., 3., 8.4, 8.62, TRIM, 'painted', True); windows(-7.8, -4.3, 2.5, 7.3, 8.15, 1.15, .9)
for v in np.arange(-2, 2.1, 1.): m.quad(F.at(-7.95, v-.42, 7.3), F.at(-7.95, v+.42, 7.3), F.at(-7.95, v+.42, 8.15), F.at(-7.95, v-.42, 8.15), GLASS, 'glass', (*(-F.u), 0))
F.box(-3, 2.4, -1.6, 1.6, 6.42, 7., WHITE, 'siding'); m.tube(F.at(.6, 0, 6.4), F.at(.6, 0, 11.6), .52, .52, BLACK, 'steel', 12, True); m.tube(F.at(.6, 0, 10.9), F.at(.6, 0, 11.2), .58, .58, RED, 'steel', 12)
for q in (-1, 1): F.box(3.2, 6.8, q*3.4-.75, q*3.4+.75, 6.9, 7.45, WHITE, 'painted', True)                 # two boats on the roof
for q in (-1, 1): m.tube(F.at(-17.6, q*2.2, 1.7), F.at(-19.2, 0, 12.6), .14, .1, MAST, 'steel', 6)          # the snag derrick on the bow, its boom and stays
m.tube(F.at(-17.8, 0, 2.6), F.at(-21.6, .8, 8.2), .16, .1, MAST, 'steel', 6); m.tube(F.at(-19.2, 0, 12.5), F.at(-21.6, .8, 8.2), .03, .03, BLACK, 'steel', 3); m.tube(F.at(-19.2, 0, 12.5), F.at(-8, 0, 8.6), .03, .03, BLACK, 'steel', 3); F.box(-13.5, -11, -1.3, 1.3, 1.75, 3., BLACK, 'steel')
R, H = 1.95, 1.75                                                                                           # the stern wheel: two rims, arms and paddles
for q in (-1, 0, 1):
    W = [(20.0+R*np.cos(a), H+R*np.sin(a)) for a in np.linspace(0, 2*np.pi, 13)]; [m.tube(F.at(u, q*3., z), F.at(x, q*3., y), .07, .07, RED, 'steel', 4) for (u, z), (x, y) in zip(W[:-1], W[1:])]; [m.tube(F.at(20., q*3., H), F.at(u, q*3., z), .05, .05, RED, 'steel', 4) for u, z in W[:-1]]
for a in np.linspace(0, 2*np.pi, 13)[:-1]:
    c, s = np.cos(a), np.sin(a); K = [F.at(20+r*c, v, H+r*s) for r, v in ((1.5, -3.1), (1.5, 3.1), (2.1, 3.1), (2.1, -3.1))]; [m.quad(*K, RED, 'board', (*(F.u*-s*g), c*g)) for g in (-1, 1)]
m.tube(F.at(20, -3.7, H), F.at(20, 3.7, H), .14, .14, BLACK, 'steel', 6); [F.box(16.5, 22.6, q*3.75-.2, q*3.75+.2, 1.35, 1.8, WHITE, 'painted', True) for q in (-1, 1)]; [m.tube(F.at(15.5, q*3.75, 4.6), F.at(22.4, q*3.75, 1.8), .06, .06, BLACK, 'steel', 4) for q in (-1, 1)]; F.box(16.2, 22.4, -3.6, 3.6, 3.75, 3.9, WHITE, 'painted', True)
for u in (-6, 0, 6, 11): m.quad(*[F.at(u+a, b, 3.93) for a, b in ((-.2, -4.6), (.2, -4.6), (.2, -4.3), (-.2, -4.3))], (255, 238, 208), 'lamp', (0, 0, -1))
# ---- the Tin Soldier, ten metres tall
E, N, G = 506512.6, 5449728.6, 3.5; A = 180.; X, Y = turn(A); at = lambda x, y, z: np.array([E, N, z])+X*x+Y*y; COAT, BLUE, SKIN, GOLD = (186, 34, 32), (30, 38, 66), (224, 180, 150), (206, 168, 72)        # Y is south, where he looks: shoulders lie east-west in the scan, and shrubs stand close on the north side
cyl = lambda x, y, z, rx, ry, n=12: ring(at(x, y, z), rx, ry, A, n)
loft(m, [cyl(0, 0, G-.6, 2.5, 2.1), cyl(0, 0, G+.45, 2.5, 2.1)], (150, 148, 142), 'cast'); loft(m, [cyl(0, 0, G+.45, 1.9, 1.5), cyl(0, 0, G+.75, 1.9, 1.5)], (58, 92, 60), 'painted')
for q in (-1, 1):
    loft(m, [cyl(q*.62, .18, G+.75, .5, .78), cyl(q*.62, .12, G+1.05, .48, .68), cyl(q*.62, 0, G+1.3, .42, .46), cyl(q*.6, 0, G+3.9, .56, .6)], BLUE, 'painted', cols=lambda k, i: BLACK if k < 2 else BLUE); m.tube(at(q*1.06, 0, G+1.3), at(q*1.17, 0, G+3.9), .06, .06, COAT, 'painted', 4)
    arm = [at(q*1.38, 0, G+7.1), at(q*1.58, .05, G+5.6), at(q*1.5, .3, G+4.3)]; m.tube(arm[0], arm[1], .4, .36, COAT, 'painted', 10, True); m.tube(arm[1], arm[2], .36, .32, COAT, 'painted', 10); m.tube(at(q*1.51, .28, G+4.5), at(q*1.49, .32, G+4.2), .35, .35, GOLD, 'painted', 10); ball(m, at(q*1.48, .34, G+3.95), .3, .3, .36, WHITE, 'painted', n=8, k=4); ball(m, at(q*1.25, 0, G+7.45), .52, .5, .2, GOLD, 'painted', n=10, k=4)
loft(m, [cyl(0, 0, G+3.5, 1.32, .95), cyl(0, 0, G+4.6, 1.14, .86), cyl(0, 0, G+4.9, 1.1, .84), cyl(0, 0, G+6.6, 1.36, .98), cyl(0, 0, G+7.35, 1.28, .86), cyl(0, 0, G+7.6, .6, .55)], COAT, 'painted', bottom=True, cols=lambda k, i: WHITE if k == 1 else COAT)
loft(m, [cyl(0, 0, G+7.55, .62, .58), cyl(0, 0, G+7.8, .6, .56)], GOLD, 'painted'); ball(m, at(0, .02, G+8.25), .72, .7, .72, SKIN, 'painted', n=12, k=8)
for i in range(6): z = G+5.1+i*.42; r = float(np.interp(z-G, (4.9, 6.6, 7.35), (.84, .98, .86))); [ball(m, at(q*.32, r*.985, z), .09, .07, .09, GOLD, 'painted', n=6, k=3) for q in (-1, 1)]
for a, b in ((-1, 1), (1, -1)): m.tube(at(a*.95, .55, G+7.35), at(b*.75, .72, G+5.), .1, .1, WHITE, 'painted', 4)
for q in (-1, 1): ball(m, at(q*.24, .66, G+8.36), .08, .06, .1, BLACK, 'painted', n=6, k=3)
ball(m, at(0, .73, G+8.18), .08, .09, .11, SKIN, 'painted', n=6, k=3); m.tube(at(-.26, .69, G+8.0), at(.26, .69, G+8.0), .05, .05, BLACK, 'painted', 4)
loft(m, [cyl(0, 0, G+8.55, .78, .76), cyl(0, 0, G+8.75, .8, .78), cyl(0, 0, G+9.95, .92, .9), cyl(0, 0, G+10.05, .9, .88)], BLACK, 'painted', bottom=True); loft(m, [cyl(0, .5, G+8.56, .62, .55), cyl(0, .5, G+8.62, .62, .55)], BLACK, 'painted', bottom=True); m.tube(at(0, .8, G+9.1), at(0, .88, G+9.7), .16, .16, GOLD, 'painted', 6, True); loft(m, [cyl(0, 0, G+8.6, .815, .795), cyl(0, 0, G+8.78, .82, .80)], GOLD, 'painted')
print({x[0]: len(t) for x, t in zip(m.mat, m.T)}); kit.card('new-westminster-quay', 'Tin Soldier and Samson V', 506465, 5449685, 130, covers=[[[round(float(c), 1) for c in F.xy(u, v)] for u, v in ((-22.5, -6), (23.5, -6), (23.5, 6), (-22.5, 6))]]); m.write('new-westminster-quay', '506000_5449500')
