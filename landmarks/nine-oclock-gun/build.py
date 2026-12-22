"""The Nine O'Clock Gun: the black muzzle-loader in its little stone-and-iron house on the Stanley Park seawall, aimed at downtown.
usage: python landmarks/nine-oclock-gun/build.py
2022 scan: path 2.85 m, roof eaves 7.2, peak 8.0, about 4.5 m square; OSM outline centre and firing direction (150 degrees)."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('stone', .9, 0, None), ('iron', .5, .35, None), ('roof', .7, 0, None))
E, N = 491456.1, 5460594.2; A = -60.0; u, v = turn(A)        # A: the muzzle's heading, compass 150
STONE, CAP, IRON, BLACK, WOOD, ROOF, TRIM = (150, 144, 132), (186, 180, 168), (44, 56, 50), (26, 26, 28), (96, 40, 30), (150, 62, 48), (222, 214, 190)
Z = 2.85; H = 2.05; FLOOR = Z+.9; EAVE, PEAK = 7.0, 8.0
box(M, (E, N), 2*H+.4, 2*H+.4, 0.0, FLOOR-.15, A, STONE, top=False)
box(M, (E, N), 2*H+.6, 2*H+.6, FLOOR-.15, FLOOR, A, CAP, bottom=True)
c = np.array([E, N, 0.])
for k in range(4):
    d, s = turn(A+90*k); corner = c+(d+s)*H
    box(M, corner, .42, .42, FLOOR, EAVE-.45, A, STONE)
    box(M, corner, .55, .55, EAVE-.45, EAVE-.3, A, CAP, bottom=True)
    a, b = c+d*H-s*(H-.2), c+d*H+s*(H-.2)
    for z in (FLOOR+.2, FLOOR+1.5, EAVE-.65): M.tube(a+(0, 0, z), b+(0, 0, z), .04, .04, IRON, 'iron', 4)
    for t in np.linspace(0, 1, 17)[1:-1]:
        p = a+(b-a)*t; M.tube(p+(0, 0, FLOOR), p+(0, 0, EAVE-.45), .022, .022, IRON, 'iron', 3)
box(M, (E, N), 2*H+.5, 2*H+.5, EAVE-.3, EAVE, A, TRIM, bottom=True)
hip(M, (E, N), 2*H, 2*H, A, EAVE, PEAK, ROOF, 'roof', over=.55)
M.tube((E, N, PEAK-.1), (E, N, PEAK+.35), .09, .03, IRON, 'iron', 5, True)
# carriage and barrel
P = lambda x, y, z: c+u*x+v*y+(0, 0, z)
for sy in (.36, -.36):
    box(M, P(-.15, sy, 0), 1.5, .14, FLOOR+.28, FLOOR+.62, A, WOOD, 'stone')
    box(M, P(-.35, sy, 0), .7, .12, FLOOR+.62, FLOOR+.85, A, WOOD, 'stone')
    for x in (.35, -.65):
        M.tube(P(x, sy*1.2, FLOOR+.24), P(x, sy*1.55, FLOOR+.24), .24, .24, BLACK, 'iron', 10, True)
        M.tube(P(x, sy*1.55, FLOOR+.24), P(x, sy*1.25, FLOOR+.24), .24, .24, BLACK, 'iron', 10, True)
box(M, P(-.15, 0, 0), 1.2, .7, FLOOR+.2, FLOOR+.4, A, WOOD, 'stone', bottom=True)
z = FLOOR+.9
for x0, x1, r0, r1 in ((-1.05, -.92, .08, .16), (-.92, -.82, .16, .27), (-.82, -.25, .27, .25), (-.25, .5, .23, .19), (.5, 1.3, .18, .14), (1.3, 1.45, .18, .18)):
    M.tube(P(x0, 0, z+x0*.04), P(x1, 0, z+x1*.04), r0, r1, BLACK, 'iron', 10)
ball(M, P(-1.12, 0, z-.045), .09, .09, .09, BLACK, 'iron', n=6, k=3)
m = ring((0, 0, 0), .1, .1, 0, 10)
for i in range(10):
    a0, a1 = m[i], m[(i+1) % 10]; f = lambda q, s: P(1.451, 0, z+1.45*.04)+v*q[0]*s+(0, 0, q[1]*s)
    M.quad(f(a0, 1.0), f(a1, 1.0), f(a1, 1.8), f(a0, 1.8), BLACK, 'iron', u)
    M.tri(P(1.44, 0, z+.058), f(a0, 1.0), f(a1, 1.0), (4, 4, 4), 'iron', u)
for sy in (.21, -.21): M.tube(P(-.3, sy*.6, z-.02), P(-.3, sy*1.8, z-.02), .08, .08, BLACK, 'iron', 6, True)
save(M, 'nine-oclock-gun', "Nine O'Clock Gun", E, N, 8, ['79f56df5-1482-46d5-ad54-eb340377ddcb'])
