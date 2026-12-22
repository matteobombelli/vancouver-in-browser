"""Rogers (BC) Sugar refinery at the foot of Rogers Street: the brick filter house and its towers, the long 1890s brick range by the tracks,
the two white sugar silos, sheds and conveyors. Outlines from OSM, heights from the 2022 scan.
usage: python landmarks/rogers-sugar/build.py"""
import sys, pathlib, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *

m = Mesh(('brick', .92, 0, None), ('glass', .15, .35, None), ('metal', .55, .3, None), ('lit', .6, 0, (1., .72, .38)), ('beacon', .5, 0, (1.5, .05, .02)))
BRICK, BRICK2, TRIM, GLASS, LIT = (152, 74, 56), (136, 62, 48), (214, 200, 176), (52, 64, 76), (238, 204, 140)
SHED, ROOF, SILO, STEEL = (176, 178, 174), (92, 92, 94), (228, 228, 222), (118, 122, 126)
rng = np.random.default_rng(1890)
B = gpd.read_parquet(ROOT/'data/work/vec/osm_buildings.parquet').cx[493950:494160, 5458900:5459080]
one = lambda i: B[B.id.str.startswith(i)].iloc[0]
ids = [one(i).id for i in ('008430bd', '16746f0d', '242c956d', '9748e258', '8a492c99', 'e1fecc96')]
G = 3.4

def brick(poly, top, floor=4.2, bay=3.6, w=1.7, h=2.4, col=BRICK, base=G, roof=ROOF, share=.18):
    prism(m, poly, base-1.5, top, col, topcol=roof)
    windows(m, poly, max(base, G), top-1.2, floor, bay, w, h, GLASS, 1, LIT, 3, share, rng, frame=TRIM)
    for a, d, n, l in edges(poly, 1):
        block(m, a, d, n, -.3, l+.3, top-.7, top+.6, .35, BRICK2)                               # cornice and parapet
        panel(m, a, d, n, 0, l, top-1.15, top-.75, TRIM, 0, .06)
        for t in np.arange(0, l+.1, l/max(1, round(l/7.2))):                                   # pilasters
            block(m, a, d, n, max(t-.35, 0), min(t+.35, l), base, top-1.1, .22, BRICK2)

box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

# the low part of the filter house under the towers, then the towers
brick(one('008430bd').geometry, 19)
brick(box(494029.6, 5458985, 494058, 5459019), 46.2, base=19, bay=3.5, w=1.5)
brick(box(494029, 5458964, 494081, 5458982), 45.5, base=19, bay=3.5, w=1.5)
brick(box(494036, 5458970, 494050, 5458981), 50.5, base=45.5, floor=3.6)
# the 1890s range along the railway and its two taller ends
brick(one('9748e258').geometry, 23.6, floor=4.6, bay=4.1, w=1.9, h=2.9, base=5)
brick(box(494014.5, 5458933, 494048.5, 5458943.5), 33.4, base=23.6, floor=4.6, bay=3.4)
brick(box(494087, 5458944, 494116.5, 5458966), 31.8, base=23.6, floor=4)
for x in np.arange(494018, 494046, 5.5): m.tube((x, 5458938, 33.4), (x, 5458938, 35.2), .9, .9, STEEL, 2, sides=6, cap=True)
# warehouse and raw-sugar shed
for i, top, col in (('8a492c99', 16.6, BRICK), ('e1fecc96', 25.3, SHED)):
    g = one(i).geometry; prism(m, g, 2, top, col, topcol=ROOF if i == '8a492c99' else (150, 152, 150))
    windows(m, g, 4, 12, 5, 6, 2.2, 2.4, GLASS, 1, LIT, 3, .08, rng)
    for a, d, n, l in edges(g, 4): block(m, a, d, n, -.2, l+.2, top-.5, top+.5, .3, BRICK2 if col == BRICK else STEEL)
prism(m, box(494103, 5459060, 494117, 5459082), 25.3, 32.8, SHED, topcol=ROOF)
# white silos with their caps and the bridge into the house
for i in ('16746f0d', '242c956d'):
    c = one(i).geometry.centroid; cylinder(m, (c.x, c.y), 6.4, 2.5, 46.4, SILO, 0, sides=18)
    cylinder(m, (c.x, c.y), 6.7, 46.4, 47.7, (190, 192, 188), 2, sides=18, roof=1.)
    for z in (14, 25, 36): cylinder(m, (c.x, c.y), 6.5, z, z+.35, (186, 188, 186), 0, sides=18)
Frame(m, 494018, 5458990, 90).box(-3, 13, -2.5, 2.5, 36, 40, STEEL, 2, bottom=True)
def gallery(p, q, w=3, h=2.8):
    p, q = np.array(p, float), np.array(q, float); d = q-p; s = np.array([d[1], -d[0], 0])/np.linalg.norm(d[:2])*w/2; up = np.array([0, 0, h])
    for k in (-1, 1): m.quad(p+s*k, q+s*k, q+s*k+up, p+s*k+up, STEEL, 2, s*k)
    m.quad(p+s+up, q+s+up, q-s+up, p-s+up, SHED, 2, (0, 0, 1)); m.quad(p+s, q+s, q-s, p-s, ROOF, 2, (0, 0, -1))
    for f in (.2, .5, .8):
        c = p+d*f
        m.tube((c[0], c[1], G), c, .3, .3, ROOF, 2)
gallery((494026, 5458986, 31), (494026, 5458943, 31))
gallery((494045, 5459016, 27), (494098, 5459058, 21))
# a few roof tanks and vents
for c, r, z, h in (((494038, 5459008), 3, 46.2, 3.5), ((494050, 5458995), 2.2, 46.2, 2.5), ((494070, 5458972), 2.5, 45.5, 3)):
    cylinder(m, c, r, z, z+h, STEEL, 2, sides=10, roof=.8)

landmark('rogers-sugar', 'Rogers Sugar refinery', 494070, 5458975, 200, ids)
m.write('rogers-sugar', leaf(494070, 5458975))
