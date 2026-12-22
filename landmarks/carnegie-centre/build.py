"""Carnegie Community Centre (the 1903 library) at Main and Hastings: granite and sandstone, round-headed windows, and the domed
corner entrance on columns. Outlines from OSM, heights from the 2022 scan. usage: python landmarks/carnegie-centre/build.py"""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = Mesh(('stone', .92, 0, None), ('glass', .15, .35, None), ('copper', .55, .35, None), ('lit', .6, 0, (1., .72, .38)))
STONE, TRIM, BASE, GLASS, LIT, ROOF, COPPER, COPPER2 = (186, 170, 140), (220, 208, 182), (138, 128, 112), (48, 60, 72), (240, 204, 140), (110, 108, 102), (98, 140, 124), (78, 116, 104)
rng = np.random.default_rng(1903)
h = height('492000_5458500')
lit = lambda s=.3: (LIT, 3) if rng.random() < s else (GLASS, 1)
ids = []
def wing(prefix, top, col):
    i, g = outline(prefix); ids.append(i)
    x, y = np.array(g.exterior.coords).T; G = float(np.min(h(x, y)))
    g = g.simplify(1.0)
    prism(m, g, G-.8, top, col, topcol=ROOF)
    for a, d, n, l in edges(g, 1.5):
        block(m, a, d, n, -.15, l+.15, G-.4, G+1.8, .22, BASE)
        block(m, a, d, n, -.15, l+.15, G+6.3, G+6.9, .25, TRIM)
        block(m, a, d, n, -.45, l+.45, top-1.9, top-1.2, .6, TRIM)
        panel(m, a, d, n, 0, l, top-1.2, top, col, 0, .1); block(m, a, d, n, -.1, l+.1, top, top+.45, .18, TRIM)
        k = int((l-.6)//3.3)
        for j in range(max(k, 0)):
            tc = (l-k*3.3)/2+(j+.5)*3.3
            panel(m, a, d, n, tc-1.05, tc+1.05, G+2.3, G+5.3, TRIM, 0, .05); panel(m, a, d, n, tc-.85, tc+.85, G+2.5, G+5.1, *lit(.45), .1)
            panel(m, a, d, n, tc-.06, tc+.06, G+2.5, G+5.1, TRIM, 0, .13)
            arched(m, a, d, n, tc, 1.9, G+7.7, top-4.0, *lit(), TRIM, t=.3)
            panel(m, a, d, n, tc-.05, tc+.05, G+7.7, top-3.1, TRIM, 0, .12); panel(m, a, d, n, tc-.95, tc+.95, G+10.2, G+10.35, TRIM, 0, .12)
        for t in np.arange(0, l+.1, l/max(k, 1)):
            block(m, a, d, n, max(t-.3, 0), min(t+.3, l), G+6.9, top-1.9, .25, TRIM)                      # pilasters
    return G

wing('6c13d3e1', 26.6, STONE)
wing('83c0a7e1', 25.6, (172, 150, 126))
# the corner entrance: steps, a drum carried on columns, the copper dome and its lantern
c = np.array(outline('83ed5089')[1].centroid.coords[0]); G = float(h([c[0]], [c[1]])[0])
for k in range(4): cylinder(m, c, 5.6-k*.35, G-.5+k*.25, G-.25+k*.25, BASE, sides=16)
cylinder(m, c, 3.0, G+.5, G+7, STONE, sides=16)
for i in range(8):
    a = i*np.pi/4; p = c+4.2*np.array([np.cos(a), np.sin(a)])
    cylinder(m, p, .34, G+1.2, G+7, TRIM, sides=8); cylinder(m, p, .5, G+.5, G+1.2, TRIM, sides=8); cylinder(m, p, .52, G+6.5, G+7, TRIM, sides=8)
cylinder(m, c, 4.8, G+7, G+8, TRIM, sides=16)
cylinder(m, c, 4.2, G+8, 26.6, STONE, sides=16)
for i in range(8):
    a = np.array([np.cos(i*np.pi/4+np.pi/16*0), np.sin(i*np.pi/4)]); d = np.array([-a[1], a[0]]); o = c+a*4.2-d*1
    arched(m, o, d, a, 1, 1.5, G+9, 22.5, *lit(.6), TRIM, out=.12, seg=6, t=.22)
cylinder(m, c, 4.9, 26.6, 27.5, TRIM, sides=16)
cylinder(m, c, 4.0, 27.5, 28.4, STONE, sides=16)
R = [(4.3, 28.4), (4.15, 29.6), (3.65, 30.8), (2.85, 31.7), (1.8, 32.3), (.9, 32.5)]
for k, ((r0, z0), (r1, z1)) in enumerate(zip(R, R[1:])):
    for i in range(16):
        a0, a1 = i*np.pi/8, (i+1)*np.pi/8; P = lambda a, r, z: (c[0]+r*np.cos(a), c[1]+r*np.sin(a), z)
        m.quad(P(a0, r0, z0), P(a1, r0, z0), P(a1, r1, z1), P(a0, r1, z1), COPPER if i % 2 else COPPER2, 2, (np.cos((a0+a1)/2), np.sin((a0+a1)/2), .4))
cylinder(m, c, .95, 32.4, 33.4, TRIM, sides=8); cylinder(m, c, 1.15, 33.4, 33.6, COPPER, 2, sides=8, roof=.9)
m.tube((*c, 34.4), (*c, 35.4), .07, .03, COPPER, 2)

landmark('carnegie-centre', 'Carnegie Community Centre', 492720, 5458708, 45, ids+[outline('83ed5089')[0]])
m.write('carnegie-centre', leaf(492720, 5458708))
