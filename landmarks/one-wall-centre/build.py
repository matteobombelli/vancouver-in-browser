"""One Wall Centre: the slim elliptical tower in two glasses, dark below and paler above, with its crown.
Plan from OSM, height from the 2022 scan. usage: python landmarks/one-wall-centre/build.py"""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = TOWER()
poly = outline('64d79911')[1]; c = np.array(poly.centroid.coords[0])
q = np.array(poly.exterior.coords[:-1])-c; w, v = np.linalg.eigh(np.cov(q.T)); u = v[:, 1]; s = np.array([-u[1], u[0]])
a, b = np.abs(q@u).max(), np.abs(q@s).max()
t = np.linspace(0, 2*np.pi, 33)[:-1]
ring = c+np.outer(a*np.cos(t), u)+np.outer(b*np.sin(t)*(1+.12*np.cos(t)**2), s)                       # a pointed oval
ring = ccw(ring)
G = float(height('490500_5458500')([c[0]], [c[1]])[0]); TOP = 180.5; SPLIT = G+(TOP-G)*.62
storeys(m, lambda z: ring, G+8, TOP-4, 3., lambda z: (30, 40, 52) if z < SPLIT else (104, 138, 158), (120, 132, 142), .2, out=.06, bay=3.5, share=.1)
prism(m, ring, G-1, G+8, (36, 44, 52), 1, top=False)
prism(m, ring, TOP-4, TOP, (130, 164, 184), 1, topcol=(120, 124, 126))
for p, d, n, l in edges(ring): block(m, p, d, n, -.05, l+.05, TOP-.5, TOP+.3, .25, (200, 204, 206))
prism(m, shapely.Polygon(ring).buffer(-4), TOP, TOP+2, (110, 116, 120), 2)
m.tube((*c, TOP+2), (*c, TOP+8), .2, .08, (200, 204, 206), 2); m.tube((*c, TOP+8), (*c, TOP+8.6), .35, .35, (220, 40, 30), 4)
ids = [outline(k)[0] for k in ('7374e79a', '64d79911', '7ac38b8c', 'f4045676')]
landmark('one-wall-centre', 'One Wall Centre', c[0], c[1], 130, ids)
m.write('one-wall-centre', leaf(*c))
