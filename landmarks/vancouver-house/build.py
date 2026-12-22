"""Vancouver House by the Granville bridge: a triangle at the foot (cut back from the bridge) that widens storey by storey into a
rectangle. Top corners from OSM, the growth of the north-east face measured in the 2022 scan (8 m at 60 m up, 16 at 91, 23 at 122, full
from 150). usage: python landmarks/vancouver-house/build.py"""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = TOWER()
N, W, S, E = (np.array(p, float)+(490000, 5458000) for p in ((476, 52), (446, 21), (467, 1), (497, 32)))
G = float(height('490500_5457000')([(N[0]+S[0])/2], [(N[1]+S[1])/2])[0]); TOP = 168.6
FRAME, GLASS = (196, 192, 184), (58, 74, 88)

def ring(z):
    f = max(np.clip((z-30)/120, 0, 1), .02)
    e, s = N+(E-N)*f, S
    return ccw([tuple(N), tuple(W), tuple(s), tuple(e)])

rng = np.random.default_rng(493)
fh = 3.15
for k, z in enumerate(np.arange(G+7, TOP-3, fh)):
    p = ring(z+fh/2)
    prism(m, p, z, z+fh, GLASS, 1, top=False)
    for a, d, n, l in edges(p, 1.):
        panel(m, a, d, n, 0, l, z, z+.45, FRAME, 0, .12)
        bay = 5.0; t = (k % 2)*bay/2                                                   # boxed frames, staggered every storey
        while t+.5 < l:
            block(m, a, d, n, t, t+.5, z+.45, z+fh, .45, FRAME)
            if rng.random() < .1 and t+bay < l: panel(m, a, d, n, t+.7, t+bay-.2, z+.7, z+fh-.25, (236, 204, 150), 3, .08)
            t += bay
    m.cap(shapely.Polygon(p), z, FRAME, 0)
p = ring(TOP); prism(m, p, TOP-3.2, TOP, FRAME, 0, topcol=(120, 120, 116))
prism(m, shapely.Polygon(p).buffer(-6, join_style=2), TOP, TOP+2.5, (150, 152, 150), 2)
# the lobby under the point of the triangle
prism(m, ring(G), G-1, G+7, (40, 52, 62), 1, top=False)
for q in ring(G): m.tube((*q, G), (*q, G+7), .6, .6, FRAME, 0, sides=8)

ids = [outline('6a46a83e')[0], outline('2cff1823')[0]]
landmark('vancouver-house', 'Vancouver House', 490472, 5458026, 130, ids)
m.write('vancouver-house', leaf(490472, 5458026))
