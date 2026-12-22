"""Aberdeen Centre, Richmond: a mall with a curving skin of coloured glass panes, shop windows below, an egg-shaped hall on the roof. Plan from the map, heights and the roof shapes from the scan; the pattern of the colours is invented.
usage: .venv/bin/python landmarks/aberdeen-centre/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
P = lambda s: shapely.Polygon([(490150+x/5, 5448010-y/5) for x, y in (map(float, q.split(',')) for q in s.split())])      # places on the shaded scan, five units a metre
EGG = P('462,365 470,320 500,280 540,258 600,250 650,260 700,290 745,330 790,380 820,430 832,480 825,510 790,535 740,550 690,552 630,540 580,522 520,490 480,440 465,400'); ARM = P('312,455 400,510 430,530 545,595 568,525 655,545 600,670 520,745 480,780 400,770 372,728 455,688 280,570'); NE = P('585,245 700,205 835,190 870,220 885,270 870,320 795,385 740,325 690,285 650,258')
WHITE, FRAME, GLASS, SHOP = (218, 219, 216), (170, 176, 178), (72, 98, 106), (54, 66, 72)
PANE = [(176, 204, 204), (150, 190, 196), (196, 212, 206), (112, 166, 184), (206, 214, 208), (134, 186, 176)]; HOT = [(226, 168, 62), (222, 126, 58), (232, 202, 92), (108, 172, 112), (74, 134, 178)]
m = Mesh(('glass', .14, .3, None), ('steel', .45, .4, None), ('cast', .9, 0, None), ('membrane', .85, 0, None), ('lamp', .5, 0, (1.4, 1.3, 1.1)), ('glass', .12, .35, (.34, .29, .2))); rng = np.random.default_rng(7)
MAP = outlines('30fdc941'); body = shapely.geometry.polygon.orient(max(shapely.get_parts(shapely.union_all(list(MAP.values()))), key=lambda p: p.area)); TOP, SKY = 16.6, 5.5; g = min(ground(*c) for c in body.exterior.coords)
m.cap(body, TOP-.5, (176, 178, 174), 'membrane'); s = 0.; C = np.array(shapely.segmentize(body.simplify(.1), 5).exterior.coords)
for a, b in zip(C[:-1], C[1:]):
    d = b-a; L = np.hypot(*d); d /= L; n = np.array([d[1], -d[0]]); plain = a[0] < 490212 and b[0] < 490212; q = lambda t0, t1, u, v, col, mat, o=0., s=1: m.quad((*(a+d*t0+n*o), u), (*(a+d*t1+n*o), u), (*(a+d*t1+n*o), v), (*(a+d*t0+n*o), v), col, mat, (*(n*s), 0))
    if plain: q(0, L, g-.4, TOP, WHITE, 'cast'); q(0, L, TOP-.5, TOP, WHITE, 'cast', -.25, -1); continue
    q(0, L, g-.4, SKY-.9, SHOP, 5, -.3); q(0, L, SKY-.9, SKY, WHITE, 'steel', .35); m.quad((*a, SKY), (*b, SKY), (*(b+n*.35), SKY), (*(a+n*.35), SKY), WHITE, 'steel', (0, 0, 1)); m.quad((*(a-n*.3), SKY-.9), (*(b-n*.3), SKY-.9), (*(b+n*.35), SKY-.9), (*(a+n*.35), SKY-.9), WHITE, 'steel', (0, 0, -1))
    if s % 10 < L: m.tube((*(a-n*.1), g-.4), (*(a-n*.1), SKY-.9), .3, .3, WHITE, 'cast', 8)
    k = max(1, round(L/1.65)); H = np.linspace(SKY, TOP-.35, 6)
    for i in range(k):
        for j in range(5):
            x = s+L*(i+.5)/k; f = np.sin(x/13+j*.55)+.7*np.sin(x/5.1-j*.9); c = HOT[int(abs(np.sin(x/29+j*.2))*4.99)] if f > 1.05 else PANE[rng.integers(6)] if f > -.6 else GLASS; q(L*i/k+.03, L*(i+1)/k-.03, H[j]+.03, H[j+1]-.03, tuple(int(v*rng.uniform(.94, 1.04)) for v in c), 'glass', .06)
    q(0, L, SKY, TOP, FRAME, 'steel'); q(0, L, TOP-.35, TOP, WHITE, 'steel', .1); q(0, L, TOP-.5, TOP, WHITE, 'steel', -.2, -1); m.quad((*(a-n*.2), TOP), (*(b-n*.2), TOP), (*(b+n*.1), TOP), (*(a+n*.1), TOP), WHITE, 'steel', (0, 0, 1)); s += L
block(m, ARM.intersection(body.buffer(-.8)).difference(EGG), TOP-.6, 18.5, ((17.0, 17.9),), WHITE, GLASS, 4, .3, .25, (196, 198, 194), mat='steel', gmat=5)
block(m, NE.intersection(body.buffer(-.8)).difference(EGG), TOP-.6, 18.65, ((17.0, 18.0),), WHITE, GLASS, 4, .3, .25, (196, 198, 194), mat='steel', gmat=5)
egg = shapely.segmentize(EGG, 4).simplify(.2); block(m, egg, TOP-.6, 22.3, ((17.2, 21.2),), (206, 208, 204), GLASS, 3.2, .22, .25, (204, 206, 202), mat='steel', gmat=5)
c = np.array([490302.5, 5447915.5]); lathe(m, c, [(6.5, 22.05), (4.5, 22.7), (2.2, 23.2), (0, 23.4)], (200, 202, 198), 'membrane', 16)
for r in terraces(body, 0, least=9):                       # plant on the roof
    if 16.9 < r[1] < 20.6 and r[0].area < 40 and not r[0].buffer(1).intersects(shapely.union_all([EGG, ARM, NE]).buffer(-1.5)): block(m, r[0].minimum_rotated_rectangle.buffer(-.4), TOP-.5, r[1]+.2, (), (168, 172, 172), para=0, mat='steel')
card('aberdeen-centre', 'Aberdeen Centre', 490266, 5447905, 170, list(MAP)); m.write('aberdeen-centre', '489000_5446500')
