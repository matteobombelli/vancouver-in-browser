"""The red W of Woodward's: brick stair tower, steel lattice mast and the neon letter, to the 2022 scan's profile (roof 36.5 m,
mast from 46.5, top of the W 74.6). usage: python landmarks/woodwards-w/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *

m = Mesh(('brick', .92, 0, None), ('steel', .5, .5, None), ('neon', .5, 0, (1.5, .01, .01)), ('lit', .6, 0, (1., .72, .38)))
E, N = 492191.4, 5458844.7
F = Frame(m, E, N, 16)
BRICK, TRIM, STEEL, RED, GLASS = (156, 90, 66), (206, 190, 160), (96, 98, 102), (224, 36, 30), (52, 62, 74)
F.box(-5, 5, -5, 5, 34, 45.6, BRICK); F.box(-5.35, 5.35, -5.35, 5.35, 45.6, 46.5, TRIM, bottom=True); F.box(-5.2, 5.2, -5.2, 5.2, 41.2, 41.7, TRIM, bottom=True)
R = [F.xy(-5, -5), F.xy(5, -5), F.xy(5, 5), F.xy(-5, 5)]
windows(m, R, 36.5, 41.2, 5, 2.6, 1.2, 2.4, GLASS, 0, (240, 204, 140), 3, .3, frame=TRIM); windows(m, R, 41.7, 45.6, 5, 2.6, 1.2, 2., GLASS, 0, (240, 204, 140), 3, .2, frame=TRIM, sill=.7)
# the mast: four legs curving in, cross-braced every level
levels = [(46.5, 4.1), (50.8, 2.7), (54.5, 2.1), (57.8, 1.75), (61.2, 1.5), (64.5, 1.35), (68.4, 1.25)]
C = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
for (z0, a), (z1, b) in zip(levels, levels[1:]):
    for i, (x, y) in enumerate(C):
        x2, y2 = C[(i+1) % 4]
        F.tube((x*a, y*a, z0), (x*b, y*b, z1), .13, STEEL, 1)
        F.tube((x*b, y*b, z1), (x2*b, y2*b, z1), .07, STEEL, 1)
        F.tube((x*a, y*a, z0), (x2*b, y2*b, z1), .05, STEEL, 1); F.tube((x2*a, y2*a, z0), (x*b, y*b, z1), .05, STEEL, 1)
F.box(-2.1, 2.1, -2.1, 2.1, 68.4, 68.7, STEEL, 1, bottom=True)
for x, y in C: F.tube((x*2, y*2, 68.7), (x*2, y*2, 69.7), .05, STEEL, 1)
for i, (x, y) in enumerate(C): F.tube((x*2, y*2, 69.7), (C[(i+1) % 4][0]*2, C[(i+1) % 4][1]*2, 69.7), .05, STEEL, 1)
F.tube((0, 0, 68.7), (0, 0, 69.6), .2, STEEL, 1)
# the letter: broad strokes with serifs, a red slab seen from both sides
W = Frame(m, E, N, 16)
def stroke(a, b, w):
    q = [(a[0]-w/2, a[1]), (a[0]+w/2, a[1]), (b[0]+w/2, b[1]), (b[0]-w/2, b[1])]; c = np.mean(q, 0)
    for v, s in ((-.28, -1), (.28, 1)): m.quad(*[W.at(u, v, z) for u, z in q], RED, 2, (*(W.v*s), 0))
    for p, r in zip(q, q[1:]+q[:1]):
        out = np.add(p, r)/2-c; m.quad(W.at(p[0], -.28, p[1]), W.at(r[0], -.28, r[1]), W.at(r[0], .28, r[1]), W.at(p[0], .28, p[1]), (150, 20, 18), 2, (*(W.u*out[0]), out[1]))
for a, b, w in (((-2.55, 74.6), (-1.35, 69.5), 1.0), ((-1.35, 69.5), (0, 73.6), .5), ((0, 73.6), (1.35, 69.5), 1.0), ((1.35, 69.5), (2.55, 74.6), .5)): stroke(a, b, w)
for u, z, w in ((-2.55, 74.4, 1.7), (2.55, 74.4, 1.4), (0, 73.4, 1.3)): stroke((u, z), (u, z+.35), w)

ids = [outline(i)[0] for i in ('21ea6d59', '4998f337')]
landmark('woodwards-w', "Woodward's W", E, N, 40, ids)
m.write('woodwards-w', leaf(E, N))
