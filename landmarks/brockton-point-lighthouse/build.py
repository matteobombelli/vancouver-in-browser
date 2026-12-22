"""Brockton Point lighthouse: the white square tower with its red band, gallery and red-roofed lantern, on the arched base that the seawall path runs under.
usage: python landmarks/brockton-point-lighthouse/build.py
2022 scan: path 4.0 m, deck on the arches 7.8, gallery floor 12.9 (rail 13.8), lantern roof 15.7; tower centre 491495.0, 5460911.5."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('paint', .7, 0, None), ('glass', .15, .3, (1.3, 1.1, .7)), ('lamp', .4, 0, (3.0, 2.6, 1.6)))
E, N = 491495.0, 5460911.5; A = -14.0; u, v = turn(A); PATH, DECK, GAL, TOP = 4.0, 7.8, 12.9, 15.7
WHITE, RED, STONE, DARK = (236, 234, 228), (176, 44, 38), (178, 172, 160), (58, 58, 60)
P = lambda x, y, z: np.array([E, N, 0.])+u*x+v*y+(0, 0, z)

# base: four corner piers and a pointed-round arch in each side, the path passing through
H = 3.3; W = 1.15; R = H-W; SPRING = DECK-.55-R*.9
for sx in (1, -1):
    for sy in (1, -1): box(M, P(sx*(H-W/2), sy*(H-W/2), 0), W, W, 0.0, DECK-.5, A, WHITE)
for k in range(4):
    d, s = turn(A+90*k); c = np.array([E, N, 0.])
    at = lambda t, z, off: c+d*(H+off)+s*t+(0, 0, z)
    t = np.linspace(-R, R, 13); arch = SPRING+np.sqrt(np.maximum(R*R-t*t, 0))*.9
    for off, out in ((0, d), (-W*.6, -d)):
        for i in range(12): M.quad(at(t[i], arch[i], off), at(t[i+1], arch[i+1], off), at(t[i+1], DECK-.5, off), at(t[i], DECK-.5, off), WHITE, 0, out)
    for i in range(12):
        M.quad(at(t[i], arch[i], 0), at(t[i+1], arch[i+1], 0), at(t[i+1], arch[i+1], -W*.6), at(t[i], arch[i], -W*.6), STONE, 0, (0, 0, -1))
        M.quad(at(t[i], arch[i]-.02, .08), at(t[i+1], arch[i+1]-.02, .08), at(t[i+1], arch[i+1]+.3, .08), at(t[i], arch[i]+.3, .08), RED, 0, d)
# the deck: red edge, white rail
box(M, (E, N), 2*H+.5, 2*H+.5, DECK-.5, DECK-.2, A, RED, bottom=True)
box(M, (E, N), 2*H+.3, 2*H+.3, DECK-.2, DECK, A, STONE)
def rail(h, z, step, col, rise=1.0):
    for k in range(4):
        d, s = turn(A+90*k); c = np.array([E, N, z])+d*h
        M.tube(c-s*h+(0, 0, rise), c+s*h+(0, 0, rise), .055, .055, col, 0, 4)
        M.tube(c-s*h+(0, 0, rise*.55), c+s*h+(0, 0, rise*.55), .035, .035, col, 0, 3)
        for t in np.arange(-h, h-.1, step): M.tube(c+s*t, c+s*t+(0, 0, rise), .04, .04, col, 0, 3)
rail(H+.1, DECK, 1.1, WHITE)
# tower shaft, slightly tapered, with the red band
def sq(h, z): return [P(x*h, y*h, z) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
for z0, z1, h0, h1, col in ((DECK, 10.0, 1.55, 1.50, WHITE), (10.0, 11.1, 1.50, 1.475, RED), (11.1, GAL, 1.475, 1.43, WHITE)):
    loft(M, [sq(h0, z0), sq(h1, z1)], col, top=False)
for k in range(4):
    d, s = turn(A+90*k); c = np.array([E, N, 0.])+d*1.56
    for z, w, h in ((8.7, .5, .9),) if k % 2 else ((8.0, .9, 1.8), (11.6, .45, .7)):
        M.quad(c-s*w/2+(0, 0, z), c+s*w/2+(0, 0, z), c+s*w/2+(0, 0, z+h), c-s*w/2+(0, 0, z+h), DARK if h < 1 else RED, 'glass' if h < 1 else 0, d)
# gallery, lantern, roof
box(M, (E, N), 4.1, 4.1, GAL-.25, GAL, A, RED, bottom=True)
rail(2.0, GAL, .8, RED, .9)
lan = lambda r, z: ring((E, N, z), r, r, A+22.5, 8)
loft(M, [lan(1.15, GAL), lan(1.15, 13.5)], WHITE, top=False)
loft(M, [lan(1.08, 13.5), lan(1.08, 14.9)], (120, 150, 165), 'glass', top=False)
for q in lan(1.12, 13.5): M.tube(q, q+(0, 0, 1.4), .05, .05, WHITE, 0, 4)
ball(M, (E, N, 14.2), .38, .38, .5, (255, 232, 170), 'lamp', n=6, k=3)
loft(M, [lan(1.45, 14.9), lan(1.4, 15.05), lan(.75, 15.45), lan(.12, TOP)], RED, bottom=True)
ball(M, (E, N, TOP+.12), .16, .16, .18, DARK, n=6, k=3)
save(M, 'brockton-point-lighthouse', 'Brockton Point Lighthouse', E, N, 16, ['0620348e-863f-44a1-8033-bc4db0204135'])
