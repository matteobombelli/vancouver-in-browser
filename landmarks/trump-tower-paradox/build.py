"""The twisting tower at 1161 West Georgia (Paradox, built as Trump Tower): a rounded triangle that turns about 33 degrees between
the foot and the crown. Plan from OSM, the twist measured in the 2022 scan. usage: python landmarks/trump-tower-paradox/build.py"""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = TOWER()
C = np.array((490983.8, 5459341.7)); G = float(height('490500_5458500')([C[0]], [C[1]])[0]); TOP = 218.
plan = ccw(outline('0ef4e787')[1].simplify(.5))-C

def ring(z):
    a = np.radians(np.clip((195-z)*.22, 0, 33)); R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return C+plan@R.T

storeys(m, ring, G+9, TOP-4, 3.3, (92, 128, 152), (214, 216, 214), .55, out=.3)
p = ring(TOP); prism(m, p, TOP-4, TOP, (70, 100, 124), 1, topcol=(120, 122, 122))
for a, d, n, l in edges(p): block(m, a, d, n, -.1, l+.1, TOP-.7, TOP+.2, .35, (220, 222, 220))
prism(m, ring(G), G-1, G+9, (44, 56, 66), 1, topcol=(150, 150, 146))
ids = [outline('ddb9516e')[0]]
import geopandas as gpd
P = gpd.read_parquet(ROOT/'data/work/vec/osm_building_parts.parquet', columns=['id', 'geometry']).cx[490940:491020, 5459310:5459390]
body = outline('ddb9516e')[1].buffer(1)
ids += sorted(P.id[body.contains(P.geometry.representative_point())])
for k, top in (('a586f8ee', 47), ('dfbef208', 46)):                                          # the podium beside the tower
    q = outline(k)[1]; prism(m, q, G-1, top, (168, 170, 172), topcol=(130, 130, 126)); windows(m, q, G+1, top-1, 4, 4.5, 3.2, 2.6, (60, 80, 96), 1, (236, 204, 150), 3, .15)
landmark('trump-tower-paradox', 'Paradox tower (1161 West Georgia)', 490984, 5459342, 160, ids)
m.write('trump-tower-paradox', leaf(490984, 5459342))
