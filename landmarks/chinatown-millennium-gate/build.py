"""The Chinatown Millennium Gate over West Pender at Taylor Street: four red columns, painted beams and three golden tiled roofs.
Position and heights from the 2022 scan (columns 10.4 and 4 m either side of the middle, ridges near 19.5 and 17.5 m).
usage: python landmarks/chinatown-millennium-gate/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *

m = Mesh(('paint', .6, .05, None), ('lamp', .6, 0, (1., .5, .2)))
RED, GOLD, TILE, GREEN, BLUE, STONE, WHITE, RIDGE = (172, 38, 30), (216, 170, 60), (214, 158, 48), (44, 122, 98), (40, 74, 140), (168, 162, 150), (226, 220, 204), (70, 116, 86)
F = Frame(m, 492343.4, 5458662.6, 16)            # u runs across the street
G = 5.2
for u in (-10.2, -4.0, 4.0, 10.2):
    big = abs(u) < 5; top = 17.3 if big else 15.8
    frustum(F, u, 0, G-.2, .85, 1.1, G+.5, .8, 1.05, STONE); frustum(F, u, 0, G+.5, .62, .75, G+2, .55, .65, WHITE)   # plinths and drum stones
    for s in (-1, 1): frustum(F, u, s*.95, G+.5, .3, .28, G+1.7, .2, .2, STONE)                                        # guardian stones
    cylinder(m, F.xy(u, 0), .38, G+2, top, RED, sides=10)
    for z in (G+2, G+2.4, top-2.2): cylinder(m, F.xy(u, 0), .43, z, z+.18, GOLD, sides=10)

def beam(u0, u1, z0, z1, col, d=.36):
    F.box(u0, u1, -d, d, z0, z1, col, bottom=True)

def panelled(u0, u1, z, cols):
    """Two lintels with a painted board between them, its bays framed in gold."""
    beam(u0, u1, z, z+.55, RED, .4); beam(u0, u1, z+.55, z+.7, GOLD, .42); beam(u0, u1, z+.7, z+2.0, GREEN, .28); beam(u0, u1, z+2.0, z+2.15, GOLD, .42); beam(u0, u1, z+2.15, z+2.65, RED, .4)
    k = max(3, int((u1-u0)/1.3)); w = (u1-u0)/k
    for i in range(k):
        for s in (-1, 1):
            a = u0+i*w+.12
            F.box(a, a+w-.24, s*.3-.02, s*.3+.02, z+.85, z+1.85, cols[i % len(cols)])
            F.box(a+.16, a+w-.4, s*.33-.02, s*.33+.02, z+1.15, z+1.55, GOLD)
    for i in range(k+1): F.box(u0+i*w-.06, u0+i*w+.06, -.34, .34, z+.7, z+2.0, GOLD)

panelled(-3.65, 3.65, G+7.4, [BLUE, RED, BLUE])
for a, b in ((-9.85, -4.35), (4.35, 9.85)): panelled(a, b, G+6.6, [BLUE, GREEN])
# the name board in the middle: a dark tablet in a gold frame
F.box(-1.7, 1.7, -.5, .5, G+10.1, G+11.4, GOLD, bottom=True)
for s in (-1, 1): F.box(-1.45, 1.45, s*.5-.03, s*.5+.03, G+10.3, G+11.2, BLUE)
def brackets(u0, u1, z0, z1):
    """Stacked bracket sets under a roof."""
    beam(u0, u1, z0, z0+.25, GREEN, .45)
    for u in np.arange(u0+.35, u1-.2, .72):
        frustum(F, u, 0, z0+.25, .14, .4, z1-.35, .2, .75, BLUE); frustum(F, u, 0, z1-.35, .28, .85, z1, .3, 1.05, GOLD)
    beam(u0, u1, z1, z1+.3, RED, 1.0)
brackets(-4.2, 4.2, G+10.6 if False else G+11.4, G+12.3)
for a, b in ((-10.4, -4.4), (4.4, 10.4)): brackets(a, b, G+9.25, G+10.6)
chinese_roof(F, -5.6, 5.6, 0, 2.3, G+12.6, G+14.4, 1.7, TILE, GREEN, RIDGE, n=12)
for a, b in ((-11.7, -4.5), (4.5, 11.7)): chinese_roof(F, a, b, 0, 1.9, G+10.9, G+12.4, 1.5, TILE, GREEN, RIDGE, n=8)
F.tube((0, 0, G+14.5), (0, 0, G+15.3), .2, GOLD)
for u in (-6.9, -1.8, 1.8, 6.9):                                                              # red lanterns, lit at night
    z = G+(7.4 if abs(u) < 3 else 6.6)
    frustum(F, u, 0, z-1.0, .22, .22, z-.65, .42, .42, RED, 1, top=False); frustum(F, u, 0, z-.65, .42, .42, z-.3, .22, .22, RED, 1)
    F.tube((u, 0, z-.3), (u, 0, z), .03, GOLD)

landmark('chinatown-millennium-gate', 'Chinatown Millennium Gate', 492343, 5458663, 30,
         ['7abbd3d7-dcb5-4412-843a-22085c08e433', 'b089faac-e43f-4904-ac13-a74974142cfb', 'fae79f90-a511-4a47-a610-2397e0851cec'])
m.write('chinatown-millennium-gate', leaf(492343, 5458663))
