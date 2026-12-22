"""Pacific Central Station, 1150 Station Street: the 1919 brick and stone front with its tall arched central bay, end pavilions,
the hall behind and the neon PACIFIC CENTRAL sign. Outline from OSM, heights from the 2022 scan.
usage: python landmarks/pacific-central-station/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *

m = Mesh(('brick', .92, 0, None), ('glass', .15, .35, None), ('metal', .55, .3, None), ('lit', .6, 0, (1., .72, .38)), ('neon', .5, 0, (1.6, .12, .08)))
BRICK, STONE, DARKSTONE, GLASS, LIT, ROOF, STEEL = (166, 108, 78), (214, 202, 176), (142, 132, 116), (50, 62, 74), (240, 204, 140), (118, 112, 106), (70, 72, 76)
rng = np.random.default_rng(1919)
G = 4.6
box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
lit = lambda share=.22: (LIT, 3) if rng.random() < share else (GLASS, 1)

def bays(poly, top, pitch=4.3, arch_floor=False):
    prism(m, poly, G-1, top, BRICK, topcol=ROOF)
    for a, d, n, l in edges(poly, 2.5):
        block(m, a, d, n, -.15, l+.15, G-.5, G+1.3, .18, DARKSTONE)                                  # granite base
        block(m, a, d, n, -.15, l+.15, G+6.2, G+6.9, .25, STONE)                                     # string course
        block(m, a, d, n, -.4, l+.4, top-2.0, top-1.3, .55, STONE)                                   # cornice
        panel(m, a, d, n, 0, l, top-1.3, top-.1, STONE, 0, .08); block(m, a, d, n, -.1, l+.1, top-.1, top+.35, .15, STONE)
        k = int(l//pitch); t0 = (l-k*pitch)/2
        for i in range(k):
            tc = t0+(i+.5)*pitch
            arched(m, a, d, n, tc, 2.3, G+1.6, G+4.4, *lit(.4), STONE)                              # ground floor
            z = G+7.6
            while z+2.4 < top-2.2:
                panel(m, a, d, n, tc-1.05, tc+1.05, z-.3, z+2.6, STONE, 0, .05); panel(m, a, d, n, tc-.85, tc+.85, z, z+2.3, *lit(), .1)
                panel(m, a, d, n, tc-.06, tc+.06, z, z+2.3, STONE, 0, .13); block(m, a, d, n, tc-1.2, tc+1.2, z-.45, z-.25, .25, STONE)
                z += 3.9
        for t in np.arange(0, l+.1, l/max(1, k)):
            if .5 < t < l-.5: continue
            block(m, a, d, n, max(t-.6, 0), min(t+.6, l), G+1.3, top-2, .2, STONE)                     # corner quoins

bays(box(492862, 5457844, 492878, 5457940), 21.6)
bays(box(492861.2, 5457844, 492878, 5457856), 24.2, 3.8)
bays(box(492861.2, 5457928, 492878, 5457940), 24.2, 3.8)
prism(m, box(492877, 5457845, 492896, 5457939), G-1, 20, BRICK, topcol=ROOF)
windows(m, box(492877, 5457845, 492896, 5457939), G+2, 19, 4.4, 4.3, 1.8, 2.6, GLASS, 1, LIT, 3, .2, rng, frame=STONE)
prism(m, box(492895, 5457846, 492907, 5457938), G-1, 10.4, BRICK, topcol=ROOF)
windows(m, box(492895, 5457846, 492907, 5457938), G, 9.6, 4, 4, 2, 2.6, GLASS, 1, LIT, 3, .2, rng)
# the central bay: three great arched windows between columns, under a pediment
C = box(492856.5, 5457883.5, 492880, 5457900.5)
prism(m, C, G-1, 25.6, BRICK, topcol=ROOF)
for a, d, n, l in edges(C, 3):
    block(m, a, d, n, -.15, l+.15, G-.5, G+1.3, .18, DARKSTONE); block(m, a, d, n, -.5, l+.5, 22.2, 23.3, .7, STONE); panel(m, a, d, n, 0, l, 23.3, 25.6, STONE, 0, .08)
    block(m, a, d, n, -.2, l+.2, 25.5, 26.0, .25, STONE)
    if n[0] < -.9:
        for i in (-1, 0, 1):
            arched(m, a, d, n, l/2+i*5, 3.4, G+5.2, G+13.6, *lit(1. if i == 0 else .6), STONE, t=.4)
            for z in (G+7.5, G+9.6, G+11.7): panel(m, a, d, n, l/2+i*5-1.7, l/2+i*5+1.7, z, z+.12, STEEL, 2, .14)
            panel(m, a, d, n, l/2+i*5-.07, l/2+i*5+.07, G+5.2, G+15.2, STEEL, 2, .15)
            panel(m, a, d, n, l/2+i*5-1.6, l/2+i*5+1.6, G, G+3.6, *lit(1.), .1)                      # doors
            panel(m, a, d, n, l/2+i*5-.08, l/2+i*5+.08, G, G+3.6, STEEL, 2, .15)
        for t in (l/2-7.6, l/2-2.5, l/2+2.5, l/2+7.6):
            p = a+d*t+n*.55; cylinder(m, p, .55, G+4.6, 21.4, STONE, sides=10)
            for z0, z1, r in ((G+4, G+4.6, .75), (21.4, 22.2, .8)): cylinder(m, p, r, z0, z1, STONE, sides=8)
        block(m, a, d, n, 0, l, G+3.9, G+4.6, 1.3, STONE)                                            # canopy over the doors
    else:
        for i in range(int(l//5)): arched(m, a, d, n, (i+.5)*l/int(l//5), 2.2, G+8, G+13, *lit(), STONE)
# pediments on the west and east faces and the roof between them
for x, s in ((492856.4, -1), (492880.1, 1)):
    m.tri((x, 5457883.5, 26), (x, 5457900.5, 26), (x, 5457892, 29.3), STONE, 0, (s, 0, 0))
    cylinder(m, (x+s*.02, 5457892), .1, 27, 27.1, DARKSTONE)
for y0, s in ((5457883.5, -1), (5457900.5, 1)): m.quad((492856.4, y0, 26), (492880.1, y0, 26), (492880.1, 5457892, 29.3), (492856.4, 5457892, 29.3), (100, 122, 108), 2, (0, s, 1))
# the neon sign on its frame, reading from the park to the west
F = Frame(m, 492855.6, 5457892, 180)                                          # u runs south, so the letters read left to right from the west
W = 15*1.72-.5
for u in np.arange(-W/2, W/2+.1, W/6): F.tube((u, 1.4, 25.6), (u, 0, 29.6), .09, STEEL, 2); F.tube((u, .15, 25.6), (u, .15, 32), .08, STEEL, 2)
for z in (29.5, 32.0): F.tube((-W/2-.3, .15, z), (W/2+.3, .15, z), .09, STEEL, 2)
text(F, 'PACIFIC CENTRAL', -W/2, 29.7, 2.1, -.05, (236, 70, 52), 4, pitch=1.72)

ids = [outline(i)[0] for i in ('27bae6d9', '76fb3d7a', 'f2b2f60b', 'db1ae02d', '46732b45', 'dc6fcc91', '3b6ac7df', 'a4ecf3fa', 'd3bb40c6', 'ebabef4b', '719015e2')]
landmark('pacific-central-station', 'Pacific Central Station', 492880, 5457892, 120, ids)
m.write('pacific-central-station', leaf(492880, 5457892))
