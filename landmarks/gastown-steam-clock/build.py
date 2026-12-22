"""The Gastown steam clock at Water and Cambie: bronze pedestal with its glass window, four dials, whistles and a gilded ball.
Position from the 2022 scan (the clock's top stands 10 m above sea level, 4.3 m over the pavement).
usage: python landmarks/gastown-steam-clock/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = Mesh(('bronze', .45, .6, None), ('glass', .15, .4, None), ('dial', .6, 0, (1., .86, .55)), ('lamp', .5, 0, (1., .7, .35)))
BRONZE, DARK, GOLD, STONE, FACE, BLACK = (84, 66, 46), (44, 38, 32), (196, 154, 70), (132, 122, 112), (240, 232, 210), (20, 18, 16)
E, N = 492085.3, 5459076.9
F = Frame(m, E, N, 20)
g = float(height('492000_5458500')([E], [N])[0])+.12
box = lambda a, z0, z1, col, mat=0: F.box(-a, a, -a, a, g+z0, g+z1, col, mat, bottom=True)
fr = lambda z0, a0, z1, a1, col, mat=0: frustum(F, 0, 0, g+z0, a0, a0, g+z1, a1, a1, col, mat)
box(.62, 0, .14, STONE); box(.52, .14, .3, DARK); fr(.3, .46, .55, .38, BRONZE); box(.36, .55, 1.05, BRONZE)
# the glass case of the weights and ball chain
box(.28, 1.05, 2.15, (70, 92, 100), 1)
for i in (-1, 1):
    for j in (-1, 1): F.box(i*.31-.05, i*.31+.05, j*.31-.05, j*.31+.05, g+1.05, g+2.15, BRONZE)
F.tube((0, 0, g+1.1), (0, 0, g+2.1), .07, GOLD)
for z in (1.3, 1.62, 1.94): box(.1, z, z+.09, GOLD)
box(.37, 2.15, 2.3, GOLD); fr(2.3, .34, 2.62, .28, BRONZE); box(.3, 2.62, 2.72, GOLD); fr(2.72, .32, 2.86, .5, BRONZE)
# the head with four dials
box(.47, 2.86, 3.72, BRONZE)
for i in (-1, 1):
    for j in (-1, 1): F.tube((i*.47, j*.47, g+2.86), (i*.47, j*.47, g+3.72), .06, GOLD); F.box(i*.47-.07, i*.47+.07, j*.47-.07, j*.47+.07, g+3.72, g+3.86, GOLD)
zc = g+3.29
for k in range(4):
    a = np.radians(90*k); n = np.array([np.cos(a), np.sin(a)]); t = np.array([-n[1], n[0]])
    def P(x, y, o): return F.at(*(n*o+t*x), zc+y)
    def disc(r, o, col, mat, sides=16):
        for i in range(sides):
            p, q = 2*np.pi*i/sides, 2*np.pi*(i+1)/sides
            m.tri(P(0, 0, o), P(r*np.cos(p), r*np.sin(p), o), P(r*np.cos(q), r*np.sin(q), o), col, mat, np.subtract(P(0, 0, o+1), P(0, 0, o)))
    disc(.37, .478, GOLD, 0); disc(.32, .485, FACE, 2)
    def hand(ang, L, w):
        d = np.array([np.sin(ang), np.cos(ang)]); s = np.array([d[1], -d[0]])*w
        m.quad(P(*(-s-d*.05), .495), P(*(s-d*.05), .495), P(*(d*L+s*.4), .495), P(*(d*L-s*.4), .495), BLACK, 0, np.subtract(P(0, 0, 1), P(0, 0, 0)))
    hand(np.radians(-58), .2, .022); hand(np.radians(58), .29, .016)
    for h in range(12): b = h*np.pi/6; c = np.array([np.sin(b), np.cos(b)])*.27; m.quad(P(c[0]-.012, c[1]-.02, .49), P(c[0]+.012, c[1]-.02, .49), P(c[0]+.012, c[1]+.02, .49), P(c[0]-.012, c[1]+.02, .49), BLACK, 0, np.subtract(P(0, 0, 1), P(0, 0, 0)))
box(.54, 3.72, 3.8, DARK); fr(3.8, .5, 4.02, .24, BRONZE)
# whistles: one at each corner and the big one in the middle, under a gilded ball
for i in (-1, 1):
    for j in (-1, 1):
        c = F.xy(i*.27, j*.27); cylinder(m, c, .055, g+3.8, g+4.2, GOLD, sides=8, roof=.06)
cylinder(m, (E, N), .1, g+4.02, g+4.36, BRONZE, sides=10); cylinder(m, (E, N), .14, g+4.36, g+4.42, GOLD, sides=10)
for z0, r0, z1, r1 in ((4.42, .05, 4.5, .12), (4.5, .12, 4.6, .12), (4.6, .12, 4.7, .03)):
    m.tube((E, N, g+z0), (E, N, g+z1), r0, r1, GOLD, 0, sides=8)
m.tube((E, N, g+4.7), (E, N, g+4.95), .02, .01, GOLD)
for i in (-1, 1): F.box(i*.6-.09, i*.6+.09, -.09, .09, g+2.66, g+2.9, (255, 226, 160), 3, bottom=True); F.tube((i*.34, 0, g+2.66), (i*.6, 0, g+2.68), .025, DARK)

landmark('gastown-steam-clock', 'Gastown Steam Clock', E, N, 8, [])
m.write('gastown-steam-clock', leaf(E, N))
