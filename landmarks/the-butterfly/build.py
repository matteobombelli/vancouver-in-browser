"""The Butterfly (1019 Nelson): round lobes wrapped in white fluted balconies. The 2022 scan shows it half built (lobes at 140 m
above sea level), so the plan is the scan-mapped lobes and the height is the mapped 178.6 m. usage: python landmarks/the-butterfly/build.py"""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = TOWER()
G = float(height('490500_5458500')([490800], [5458797])[0]); TOP = G+172
parts = [outline(k)[1] for k in ('7b24acb6', '3bafd3d5', '42a1e13c', '6e20cbbe', 'e18d05e1')]
body = shapely.union_all(parts).buffer(.6).buffer(-.6).simplify(.55)
ring = ccw(body); c = np.array(body.centroid.coords[0])
WHITE, GLASS = (232, 232, 228), (66, 86, 100)
storeys(m, lambda z: ring, G+12, TOP, 3.2, GLASS, WHITE, .75, out=.55, bay=3., share=.1)
prism(m, ring, TOP, TOP+1.2, WHITE, topcol=(150, 150, 146))
# the flutes: white pipes up the face of each lobe, stopping at different heights like organ pipes
line = shapely.LinearRing(ring)
for i, t in enumerate(np.arange(0, line.length, 7.2)):
    q = np.array(line.interpolate(t).coords[0]); n = q-c; n /= np.linalg.norm(n); q = q+n*.75
    z = TOP+(1.5, 5, 3)[i % 3]
    m.tube((*q, G+8), (*q, z), .42, .42, WHITE, 0, sides=5, cap=True)
# each lobe's own crown and the core on top
for k, h in zip(parts[1:], (4, 7, 3, 5)):
    prism(m, shapely.Polygon(k).buffer(-1.2), TOP+1.2, TOP+1.2+h, WHITE, topcol=(150, 150, 146))
prism(m, ring, G-1, G+12, (48, 60, 70), 1, topcol=WHITE)
for a, d, n, l in edges(ring): block(m, a, d, n, -.2, l+.2, G+10.6, G+12, 1.4, WHITE)
ids = [outline(k)[0] for k in ('7b24acb6', '3bafd3d5', '42a1e13c', '6e20cbbe', 'e18d05e1', '27b09a59')]
landmark('the-butterfly', 'The Butterfly', 490800, 5458797, 140, ids)
m.write('the-butterfly', leaf(490800, 5458797))
