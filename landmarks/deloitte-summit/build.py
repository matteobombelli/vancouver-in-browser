"""Deloitte Summit at 410 West Georgia: glass cubes of four storeys stacked off-centre, each in a heavy frame.
Outline from OSM, top from the 2022 scan. usage: python landmarks/deloitte-summit/build.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = TOWER()
C = np.array((491572., 5458645.)); G = float(height('490500_5458500')([C[0]], [C[1]])[0]); TOP = 119.6
F = Frame(m, *C, 45)
FRAME, GLASS, DARK = (206, 208, 206), (74, 114, 112), (40, 48, 54)
rect = lambda u, v, a, b: ccw([F.xy(u-a, v-b), F.xy(u+a, v-b), F.xy(u+a, v+b), F.xy(u-a, v+b)])
rng = np.random.default_rng(410)

base = G+12
prism(m, outline('2fbc2526')[1], G-1, base, DARK, 1, topcol=(130, 130, 126))
shift = [(1.6, -1.2), (-2.2, 1.8), (2.4, 1.6), (-1.6, -2.2), (2.0, -1.4), (-.6, .8)]
step = (TOP-base)/len(shift)
for k, (du, dv) in enumerate(shift):
    z0, z1 = base+k*step, base+(k+1)*step
    r = rect(du, dv, 16.5, 14.5)
    prism(m, rect(0, 0, 13, 11), z0, z0+1.8, DARK, 1, top=False)                             # the shadow gap between cubes
    storeys(m, lambda z: r, z0+1.8, z1, (step-1.8)/4, GLASS if k % 2 else (92, 132, 140), (150, 160, 162), .18, out=.05, bay=3.3, share=.12, rng=rng)
    m.cap(shapely.Polygon(r), z0+1.8, (110, 112, 112), 0); m.cap(shapely.Polygon(r), z1, (130, 132, 128), 0)
    for a, d, n, l in edges(r):
        for za, zb in ((z0+1.8, z0+2.7), (z1-.9, z1)): block(m, a, d, n, -.6, l+.6, za, zb, .6, FRAME)
        for t in (0, l/2, l): block(m, a, d, n, t-.45, t+.45, z0+2.7, z1-.9, .6, FRAME)
prism(m, rect(0, 0, 8, 7), TOP, TOP+3, (150, 154, 156), 2)
ids = [outline('2fbc2526')[0]]
landmark('deloitte-summit', 'Deloitte Summit', 491572, 5458645, 90, ids)
m.write('deloitte-summit', leaf(491572, 5458645))
