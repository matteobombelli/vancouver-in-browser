"""Richmond City Hall: an eight-storey glass tower with stone ends, a long low wing beside a water garden and a round meeting house. Plan and heights from the map and the scan, facades from knowledge.
usage: .venv/bin/python landmarks/richmond-city-hall/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
X = lambda x: 489900+x/6; Y = lambda y: 5445680-y/6; R = lambda x0, y0, x1, y1: shapely.box(X(x0), Y(y1), X(x1), Y(y0))
STONE, PALE, GLASS, FRAME, ZINC = (196, 184, 160), (214, 211, 203), (70, 96, 102), (158, 164, 166), (132, 138, 140)
m = Mesh(('glass', .12, .35, None), ('steel', .45, .4, None), ('cast', .9, 0, None), ('membrane', .9, 0, None), ('lamp', .5, 0, (1.4, 1.3, 1.1)), ('glass', .12, .35, (.3, .25, .18)), ('granite', .85, 0, None), ('oak', .7, 0, None)); HALL = 5; g = ground(489985, 5445618)
fl = lambda z0, z1, n, sill=.9: [(z0+(z1-z0)*i/n+sill, z0+(z1-z0)*(i+1)/n-.35) for i in range(n)]
block(m, R(445, 172, 625, 325), g-.4, 32, [(g+.3, g+4.6), *fl(g+5, 31.2, 7)], PALE, GLASS, 1.5, .1, .6, deep=.15, gmat='glass')             # office floors
block(m, R(397, 272, 450, 328), g-.4, 36.1, [(g+.3, g+4.6), *fl(g+5, 35.3, 8)], STONE, GLASS, 3, 1.1, .6, mat='granite')                       # stone-faced core and south side
block(m, R(450, 325, 624, 358), g-.4, 36.1, [(g+.3, g+4.6), *fl(g+5, 35.3, 8, .5)], ZINC, GLASS, 1.5, .1, .5, mat='steel')
block(m, R(390, 175, 445, 272), g-.4, 19.9, [(g+.3, g+4.6), *fl(g+5, 19.2, 4)], STONE, GLASS, 3, .9, .7, mat='granite')
box = R(452, 198, 600, 326); C = list(shapely.geometry.polygon.orient(box).exterior.coords)[:4]; h = lambda y: 38.9+(y-Y(326))/(Y(198)-Y(326))*2.5                                              # glass top under a tilted roof
for i in range(4):
    a, b = C[i], C[(i+1) % 4]; n = (b[1]-a[1], a[0]-b[0], 0); m.quad((*a, 31), (*b, 31), (*b, h(b[1])-.5), (*a, h(a[1])-.5), GLASS, HALL, n)
    for t in np.linspace(0, 1, 9): x, y = a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t; m.tube((x, y, 31), (x, y, h(y)-.5), .09, .09, FRAME, 'steel', 4)
o = box.buffer(1.6, join_style='mitre').bounds; surf(m, lambda u, v: (o[0]+(o[2]-o[0])*u, o[1]+(o[3]-o[1])*v, h(o[1]+(o[3]-o[1])*v)), 1, 1, .45, (188, 190, 188), (196, 160, 112), ZINC)
m.tube((X(655), Y(295), 36), (X(655), Y(295), 44.3), .12, .06, FRAME, 'steel', 6); block(m, R(600, 280, 658, 308), 35, 36.6, (), ZINC, para=0, mat='steel')                        # the fin that reaches out over No. 3 Road
A = shapely.Polygon([(X(390), Y(176)), (X(560), Y(136)), (X(628), Y(138)), (X(628), Y(176))]); block(m, A, 11.4, 12.1, (), ZINC, para=0, mat='steel', rmat='membrane'); [m.tube((X(x), Y(y), g-.3), (X(x), Y(y), 11.4), .22, .22, FRAME, 'steel', 8) for x, y in ((430, 170), (490, 156), (550, 142), (618, 144))]
# the low wing: two long bars under tilted roofs, a box with stairs and lifts
long_ = R(18, 350, 575, 398); block(m, long_, g-.4, 12.5, [(g+.5, g+4.2), (g+5.3, 11.4)], STONE, GLASS, 4.2, .7, .4, mat='granite')
wing = R(115, 398, 475, 488); w = wing.bounds; roof = lambda y: 13.5-(y-w[1])/(w[3]-w[1])*1.3; block(m, wing, g-.4, 11.2, [(g+.4, g+4.4), (g+5.2, 11)], PALE, GLASS, 3, .16, 0, gmat=HALL)
for x in (w[0], w[2]): m.quad((x, w[1], 11.2), (x, w[3], 11.2), (x, w[3], roof(w[3])), (x, w[1], roof(w[1])), PALE, 'cast', (1 if x > w[0] else -1, 0, 0))
m.quad((w[0], w[1], 11.2), (w[2], w[1], 11.2), (w[2], w[1], 13.4), (w[0], w[1], 13.4), GLASS, HALL, (0, -1, 0)); surf(m, lambda u, v: (w[0]-1.2+(w[2]-w[0]+2.4)*u, w[1]-1.8+(w[3]-w[1]+1.8)*v, roof(w[1]-1.8+(w[3]-w[1]+1.8)*v)+.05), 1, 1, .4, (176, 180, 178), (196, 160, 112), ZINC)
block(m, R(75, 390, 150, 455), g-.4, 17.1, [(g+.5, g+3)], STONE, GLASS, 0, 0, .8, mat='granite')
# the round meeting house in the pond, with its colonnade
c = (X(500), Y(470)); lathe(m, c, [(9.6, g-.4), (9.6, 8.7)], GLASS, HALL, 32); lathe(m, c, [(13.2, 7.0), (13.2, 7.6), (9.6, 7.9)], ZINC, 'steel', 32); lathe(m, c, [(9.6, 6.98), (13.2, 6.98)], (196, 160, 112), 'oak', 32); lathe(m, c, [(9.9, 8.3), (9.9, 8.9), (0, 9.3)], (176, 180, 178), 'membrane', 32)
for a in np.arange(24)*np.pi/12: p = (c[0]+12.6*np.cos(a), c[1]+12.6*np.sin(a)); m.tube((*p, g-.6), (*p, 7), .2, .2, PALE, 'cast', 8); q = (c[0]+9.68*np.cos(a), c[1]+9.68*np.sin(a)); m.tube((*q, g-.4), (*q, 8.6), .08, .08, FRAME, 'steel', 4)
for x in range(140, 470, 24): m.quad(*[(X(x+dx), w[1]-1.2+dy, roof(w[1])-.42) for dx, dy in ((-4, 0), (4, 0), (4, .2), (-4, .2))], (255, 246, 230), 'lamp', (0, 0, -1))
card('richmond-city-hall', 'Richmond City Hall', 489955, 5445622, 110, list(outlines('382c1a92'))); m.write('richmond-city-hall', '489000_5445000')
