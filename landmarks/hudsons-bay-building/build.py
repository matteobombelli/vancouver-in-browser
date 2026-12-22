"""The Hudson's Bay store at Georgia and Granville: cream terracotta, a colonnade of giant Corinthian columns over the shop floors,
cornices and balustrade. Outline from OSM, heights from the 2022 scan. usage: python landmarks/hudsons-bay-building/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = Mesh(('terracotta', .75, 0, None), ('glass', .12, .35, None), ('metal', .5, .4, None), ('lit', .6, 0, (1., .74, .42)))
CREAM, TRIM, SHADE, BASE, GLASS, LIT, DARK, ROOF, GREEN = (224, 210, 180), (238, 228, 204), (196, 180, 150), (150, 138, 120), (46, 58, 70), (245, 214, 156), (46, 42, 38), (130, 126, 118), (36, 70, 58)
rng = np.random.default_rng(1913)
h = height('490500_5458500')
i, g = outline('619c239b'); ids = [i]
x, y = np.array(g.exterior.coords).T; G = float(np.min(h(x, y)))
prism(m, g, G-1, 63.2, CREAM, topcol=ROOF)
lit = lambda s: (LIT, 3) if rng.random() < s else (GLASS, 1)
for a, d, n, l in edges(g, 1.):
    gz = float(h([(a+d*l/2)[0]], [(a+d*l/2)[1]])[0])
    block(m, a, d, n, -.15, l+.15, G-.6, gz+.9, .2, BASE)
    block(m, a, d, n, -.5, l+.5, 41.6, 42.8, .8, TRIM)                                      # cornice over the shop floors
    block(m, a, d, n, -.45, l+.45, 55.6, 56.4, .9, TRIM); panel(m, a, d, n, 0, l, 56.4, 57.3, SHADE, 0, .1); block(m, a, d, n, -.5, l+.5, 57.3, 58.1, 1.0, TRIM)
    block(m, a, d, n, -.8, l+.8, 62.0, 62.9, 1.25, TRIM)                                    # crowning cornice
    block(m, a, d, n, -.2, l+.2, 63.2, 63.5, .2, TRIM); block(m, a, d, n, -.2, l+.2, 64.4, 64.7, .2, TRIM)
    for t in np.arange(.6, l, 1.6): block(m, a, d, n, t-.2, t+.2, 63.5, 64.4, .05, CREAM, inn=-.2)
    k = int(l//5.1)
    if k < 1: continue
    w = l/k
    for j in range(k):
        tc = (j+.5)*w
        panel(m, a, d, n, tc-w/2+.55, tc+w/2-.55, gz+.9, G+6.2, *lit(.75), .08)                # display windows
        panel(m, a, d, n, tc-.07, tc+.07, gz+.9, G+6.2, DARK, 2, .11); panel(m, a, d, n, tc-w/2+.55, tc+w/2-.55, G+5.0, G+5.2, DARK, 2, .11)
        block(m, a, d, n, tc-w/2+.3, tc+w/2-.3, G+6.3, G+6.6, 1.5, GREEN)                      # canopy
        panel(m, a, d, n, tc-w/2+.7, tc+w/2-.7, G+7.6, 40.6, TRIM, 0, .05); panel(m, a, d, n, tc-w/2+.9, tc+w/2-.9, G+7.8, 40.4, *lit(.3), .1)
        panel(m, a, d, n, tc-.07, tc+.07, G+7.8, 40.4, TRIM, 0, .13)
        for z in (43.6, 47.7, 51.8):                                                           # three floors between the columns
            panel(m, a, d, n, tc-1.6, tc+1.6, z, z+3.0, *lit(.25), .08); panel(m, a, d, n, tc-.55, tc-.45, z, z+3.0, TRIM, 0, .11); panel(m, a, d, n, tc+.45, tc+.55, z, z+3.0, TRIM, 0, .11)
            panel(m, a, d, n, tc-1.7, tc+1.7, z+3.1, z+3.8, SHADE, 0, .07)
        arched(m, a, d, n, tc, 2.4, 58.6, 60.4, *lit(.25), TRIM, t=.25)
    for j in range(k+1):                                                                       # the giant order
        t = min(max(j*w, .7), l-.7); p = a+d*t+n*.55; F = Frame(m, *p, np.degrees(np.arctan2(d[0], d[1])))
        block(m, a, d, n, t-.7, t+.7, G+6.6, 41.6, .35, CREAM)
        F.box(-.75, .75, -.75, .75, 42.8, 43.7, TRIM, bottom=True)
        cylinder(m, p, .58, 43.7, 53.9, TRIM, sides=10)
        frustum(F, 0, 0, 53.9, .5, .5, 55.2, .85, .85, SHADE); F.box(-.9, .9, -.9, .9, 55.2, 55.6, TRIM, bottom=True)
for p, top in (('51f9a9f3', 70.5), ('b9455171', 73.5)):
    i, q = outline(p); ids.append(i); prism(m, q, 63, top, SHADE, topcol=ROOF)
    windows(m, q, 64, top-.5, 3.5, 5, 2, 2, GLASS, 1, LIT, 3, .15, rng)

landmark('hudsons-bay-building', "Hudson's Bay building", 491495, 5458867, 110, ids)
m.write('hudsons-bay-building', leaf(491495, 5458867))
