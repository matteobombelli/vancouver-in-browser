"""The Vancouver Aquarium: the mapped building, its flat roofs stepped as the 2022 scan has them, glazing, and the entrance canopy at the mapped main door.
usage: python landmarks/vancouver-aquarium/build.py"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *
import geopandas as gpd
from scipy.ndimage import median_filter
from pipeline.common.scan import read

M = Mesh(('wall', .85, 0, None), ('roof', .8, 0, None), ('glass', .12, .35, (.35, .26, .13)), ('wood', .8, 0, None))
IDS = ['9b096bae-3cd4-42e7-921d-d6c57cd839f0', '7f28afb7-e7ad-4060-98b0-c1b67c2c2651', 'da9350eb-b912-4d16-a5be-980f97eccb91', '3472b315-d2f9-4c1c-9c2c-1145924f8eb0', '30e4e9ce-2e0f-47e9-bc8e-a08d417d7856']
B = gpd.read_parquet(WORK/'vec/osm_buildings.parquet').set_index('id').geometry
poly = shapely.union_all([B[i].buffer(.3, join_style=2) for i in IDS]).buffer(-.2, join_style=2)
e0, n0, e1, n1 = poly.bounds; g = ground((e0+e1)/2, (n0+n1)/2); p = read((e0, n0, e1, n1)); res = 1.5
ni, nj = int((e1-e0)/res)+1, int((n1-n0)/res)+1; i = ((p.x-e0)/res).astype(int); j = ((p.y-n0)/res).astype(int)
floor = float(np.median(p.z[p.classification == 2]))
H = np.zeros((ni, nj)); np.maximum.at(H, (i, j), np.minimum(p.z, floor+14))           # nothing here is higher: the rest is trees
H = median_filter(H, 5); STEP = 1.3; L = np.round((H-floor)/STEP).clip(2, 10).astype(int)
CONC, DARK, WOOD, GLASS, ROOFS = (196, 190, 178), (92, 98, 104), (156, 108, 66), (58, 100, 122), [(186, 188, 186), (168, 170, 170), (204, 204, 198), (150, 156, 158)]
done = shapely.Polygon()
for lv in range(10, 1, -1):
    ii, jj = np.nonzero(L == lv)
    if not len(ii): continue
    cells = shapely.union_all(shapely.box(e0+ii*res, n0+jj*res, e0+(ii+1)*res+.01, n0+(jj+1)*res+.01))
    area = cells.buffer(.8, join_style=2).buffer(-.8, join_style=2).intersection(poly).difference(done).simplify(1.1)
    area = shapely.union_all([q for q in shapely.get_parts(area) if q.geom_type == 'Polygon' and q.area > 14])
    if area.is_empty: continue
    done = done.union(area); top = floor+lv*STEP
    for q in shapely.get_parts(area): M.cap(q, top, ROOFS[lv % 4], 'roof')
    for a, b, o, Ln in walls(area):
        panel(M, a, b, o, 0, Ln, floor-.6, top, CONC, 'wall'); panel(M, a, b, o, 0, Ln, top-.55, top+.12, DARK, 'wall', .08)
rest = poly.difference(done.buffer(.1)).simplify(.8); top = floor+4
for q in shapely.get_parts(rest):
    if q.geom_type == 'Polygon' and q.area > 6: M.cap(q, top, ROOFS[1], 'roof')
for a, b, o, Ln in walls(rest): panel(M, a, b, o, 0, Ln, floor-.6, top, CONC, 'wall')
# ground floor glazing and cedar fins round the outside
for a, b, o, Ln in walls(poly.simplify(.6)):
    if Ln < 4: continue
    panel(M, a, b, o, .3, Ln-.3, floor+.3, floor+2.9, GLASS, 'glass', .15)
    for s in bays(Ln, 2.4, .3)[0]: panel(M, a, b, o, s-.07, s+.07, floor+.3, floor+2.9, DARK, 'wall', .2)
    panel(M, a, b, o, 0, Ln, floor+2.9, floor+3.7, WOOD, 'wood', .18)
# entrance: doors, and a broad timber canopy on posts at the mapped main door (490503, 5460790)
D = np.array([490503.0, 5460790.0]); a, b, o, Ln = min(walls(poly.simplify(.6)), key=lambda w: shapely.LineString([w[0], w[1]]).distance(shapely.Point(D)))
d = (b-a)/Ln; s = float(np.clip((D-a)@d, min(9, Ln/2), max(Ln-9, Ln/2))); c = a+d*s; z = g(*(c+o[:2]*3)); ang = np.degrees(np.arctan2(d[1], d[0]))
panel(M, a, b, o, s-5, s+5, z, z+3.6, GLASS, 'glass', .3)
for t in np.arange(-5, 5.1, 1.25): panel(M, a, b, o, s+t-.06, s+t+.06, z, z+3.6, (60, 64, 68), 'wall', .36)
box(M, c+o[:2]*3.6, 20, 8, z+4.4, z+4.95, ang, (196, 146, 92), 'wood', bottom=True)
box(M, c+o[:2]*3.6, 20.3, 8.3, z+4.95, z+5.15, ang, (80, 86, 90), 'roof')
for t in (-9, -3, 3, 9):
    q = c+d*t+o[:2]*6.6; M.tube((*q, z-.3), (*q, z+4.4), .26, .22, WOOD, 'wood', 8)
for t in np.arange(-9.5, 9.6, 1.9):
    q = c+d*t+o[:2]*3.6; box(M, q, .18, 7.8, z+4.15, z+4.4, ang, WOOD, 'wood', bottom=True, top=False)
print('floor', floor, 'roof max', floor+int(L.max())*STEP)
save(M, 'vancouver-aquarium', 'Vancouver Aquarium', 490462, 5460871, 160, IDS)
