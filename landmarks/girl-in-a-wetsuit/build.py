"""Girl in a Wetsuit (Elek Imredy, 1972): a simple stand-in, a bronze figure seated on her boulder in the water off the seawall, mask pushed up, flippers on.
usage: python landmarks/girl-in-a-wetsuit/build.py     (2022 scan: water 0.5 m, boulder and figure to 2.2)"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('rock', .95, 0, None), ('bronze', .45, .35, None))
E, N = 490847.0, 5461104.3; A = 100.0; u, v = turn(A)        # she looks out over the water, northwards
ROCK = [(96, 90, 80), (80, 76, 70), (110, 102, 88)]; B, D, F = (92, 96, 74), (62, 66, 52), (44, 52, 46)
rng = np.random.default_rng(3)
ball(M, (E, N, .25), 1.6, 1.35, .9, ROCK[0], 'rock', A, 10, 5, .12, 1, cols=lambda k, i: (52, 50, 40) if k < 3 else ROCK[(k+i) % 3])
for dx, dy, r in ((1.3, .7, .55), (-1.1, -.9, .65), (-.6, 1.2, .5), (.9, -1.1, .45)):
    ball(M, (E+dx, N+dy, .25), r, r*.8, r*.65, ROCK[1], 'rock', dx*70, 7, 3, .2, int(r*100))
S = 1.1                                                      # seat height
P = lambda x, y, z: np.array([E, N, S])+u*x+v*y+(0, 0, z)
def limb(pts, radii, col=B):
    for a, b, r0, r1 in zip(pts, pts[1:], radii, radii[1:]):
        M.tube(P(*a), P(*b), r0, r1, col, 'bronze', 6); ball(M, P(*b), r1, r1, r1, col, 'bronze', n=6, k=3)
ball(M, P(-.15, 0, .13), .22, .2, .15, B, 'bronze', A, 10, 5)
limb([(-.16, 0, .15), (-.08, 0, .45), (-.12, 0, .7)], (.16, .14, .17))                                        # back and chest
limb([(-.11, 0, .72), (-.08, 0, .86)], (.065, .06))
ball(M, P(-.06, 0, .97), .12, .11, .135, B, 'bronze', A, 8, 5)
ball(M, P(-.11, 0, .99), .13, .125, .13, D, 'bronze', A, 8, 4)                                              # wet hair
M.tube(P(.055, -.08, 1.04), P(.055, .08, 1.04), .035, .035, F, 'bronze', 6, True)                              # mask on forehead
for sy in (1, -1):
    limb([(-.1, sy*.11, .12), (.36, sy*.15, .31), (.62, sy*.17, -.08)], (.1, .075, .05))                       # legs, knees up
    f = [P(.58, sy*.12, -.07), P(.58, sy*.22, -.07), P(1.08, sy*.3, -.22), P(1.08, sy*.1, -.22)]               # flippers
    M.quad(*f, F, 'bronze', (0, 0, 1)); M.quad(*[q-(0, 0, .03) for q in f], F, 'bronze', (0, 0, -1))
    limb([(-.12, sy*.2, .66), (-.3, sy*.27, .38), (-.42, sy*.25, .05)], (.065, .05, .035))                     # arms propped behind
save(M, 'girl-in-a-wetsuit', 'Girl in a Wetsuit', E, N, 5)
