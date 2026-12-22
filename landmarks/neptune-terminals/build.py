"""Neptune Terminals: three long potash sheds, black coal heaps with their stackers, the conveyors to the berths and two bulk carriers.
usage: python landmarks/neptune-terminals/build.py      (sheds from the map; ridges, conveyors, heaps and ships from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, top, bar, gallery, heap, mapped, card
m = Mesh(('hull', .6, .1, None), ('coal', .95, 0, None), ('lamp', .5, 0, (1.0, .8, .5)), ('sheet', .6, .1, None), ('metal', .45, .4, None), ('cast', .9, 0, None), ('glass', .08, .4, None))
WHITE, GREY, ROOF, BLUE, YEL, COAL, CONC = (212, 212, 206), (166, 172, 174), (188, 190, 186), (58, 92, 134), (214, 172, 52), (38, 38, 40), (190, 187, 178)
M = lambda x, y: (495960+x/2, 5461620-y/2)                      # places read off the half-metre height map
# ---- the sheds: steep roofs nearly to the ground on low concrete walls, the feed conveyor house along the ridge
def shed(q, eave):
    r = shapely.minimum_rotated_rectangle(q); c = np.asarray(r.exterior.coords)[:-1]; a = c[1]-c[0]; b = c[2]-c[1]; (a, b) = (a, b) if np.hypot(*a) > np.hypot(*b) else (b, a); L, W = np.hypot(*a), np.hypot(*b); o = np.asarray(r.centroid.coords[0]); F = Frame(m, *o, np.degrees(np.arctan2(*(a/L))))
    z = [top(*F.xy(t*L, 0), 3, 85) for t in (-.3, -.1, .1, .3)]; H = float(np.median([x for x in z if x]))-2.4; g = min(ground(*F.xy(u*L/2, v*W/2)) for u in (-1, 1) for v in (-1, 1)); a, b = L/2-1, W/2-1; eave += g; run = np.hypot(b, H-eave)
    for s in (-1, 1):
        N = (*(F.v*s*(H-eave)/run), b/run); m.quad(F.at(-a, s*b, eave), F.at(a, s*b, eave), F.at(a, 0, H), F.at(-a, 0, H), ROOF, 'sheet', N); F.box(-a, a, *sorted((s*b, s*(b-.5))), g-1, eave, CONC, 'cast')
        for t in np.arange(-a+7, a, 7.): P = lambda k, d: np.array(F.at(t+d, s*b*(1-k), eave+(H-eave)*k))+np.array(N)*.06; m.quad(P(0, 0), P(0, .22), P(1, .22), P(1, 0), (168, 172, 170), 'sheet', N)
        for f in ((s*a, -b), (s*a, b)): m.tri(F.at(s*a, -b, eave), F.at(s*a, b, eave), F.at(s*a, 0, H), WHITE, 'sheet', (*(F.u*s), 0)); break
        F.box(*sorted((s*a, s*(a-.5))), -b, b, g-1, eave, CONC, 'cast'); F.box(*sorted((s*(a+.05), s*a)), -5, 5, g, g+7, (92, 98, 104), 'metal'); F.box(*sorted((s*(a+.6), s*a)), -.5, .5, g+8, g+8.4, (255, 220, 160), 'lamp')
    F.box(-a, a, -2.3, 2.3, H-1.6, H+2.2, GREY, 'sheet', topcol=WHITE); return F, a, H
S1, S2, S3 = (shed(next(iter(mapped(p, least=5000).values())), 2.6) for p in ((496499, 5461451), (496478, 5461344), (496639, 5461466)))
# ---- coal: five heaps in the rail loop
for b, k in (((496108, 5461395, 496185, 5461470), None), ((496180, 5461442, 496246, 5461526), None), ((496238, 5461350, 496306, 5461424), None), ((496250, 5461464, 496352, 5461588), shapely.Polygon([M(*p) for p in ((590, 180), (850, 60), (880, 130), (770, 300), (600, 320))])), ((496130, 5461290, 496245, 5461405), shapely.Point(496190, 5461348).buffer(56))):
    heap(m, b, COAL, 'coal', 5., 1.4, 14., k)
def stacker(a, b, piv, boomcol=YEL):
    """A boom on a travelling portal, counterweight behind, stay cables over a mast."""
    a, b, c = (np.array(M(*q)) for q in (a, b, piv)); za, zb = top(*a, 4) or 18, top(*b, 4) or 20; zc = za+(zb-za)*np.hypot(*(c-a))/np.hypot(*(b-a)); T = Frame(m, *c, np.degrees(np.arctan2(*(b-a)))); g = ground(*c); gallery(m, [(*a, za), (*b, zb)], 2.6, 2.6, roof=GREY, leg=boomcol, open_=True, stands=False)
    for u in (-5, 5):
        for v in (-5, 5): bar(m, T.at(u, v, g), T.at(u*.35, v*.35, zc-3), .4, BLUE, 'metal')
    T.box(-6, 6, -5.6, -4.4, g, g+1.6, BLUE, 'metal'); T.box(-6, 6, 4.4, 5.6, g, g+1.6, BLUE, 'metal'); T.box(-2.4, 2.4, -2.4, 2.4, zc-4, zc+1.5, BLUE, 'sheet', bottom=True, topcol=GREY); m.tube(T.at(0, 0, zc), T.at(0, 0, zc+9), .4, .25, boomcol, 'metal', 6)
    for q, z in ((a, za), (b, zb)): bar(m, T.at(0, 0, zc+9), (*(c+(q-c)*.85), zc+(z-zc)*.85), .09, (90, 94, 98), 'metal')
    L = np.hypot(*(b-c)); T.box(L*.86, L*.98, -1.8, 1.8, zb-3.6, zb-.4, (120, 124, 124), 'cast', bottom=True)
stacker((450, 525), (527, 352), (500, 412)); stacker((795, 318), (830, 172), (818, 225)); stacker((930, 268), (860, 142), (884, 185))
# ---- conveyors, transfer towers, ship loaders
G = lambda *p, **k: gallery(m, [M(*q[:2]) if len(q) == 2 else (*M(*q[:2]), q[2]) for q in p], **{'col': GREY, 'roof': ROOF, 'mat': 'sheet', 'leg': BLUE} | k)
G((28, 548), (165, 605), w=5, h=4); G((165, 605), (345, 497, 9), w=5, h=3.4); G((60, 560), (145, 640), (240, 665)); G((240, 665), (165, 740), (122, 782), open_=True, span=60)
G((28, 548), (95, 710), w=4, h=3.4, open_=True, span=60)
G((755, 570), (610, 725)); G((610, 725), (480, 780)); G((480, 780), (505, 900), open_=True, span=60); G((610, 725), (645, 855)); G((645, 855), (540, 915), open_=True, span=60); G((610, 725), (758, 682)); G((715, 692), (750, 790), (778, 935))
G((758, 570), (862, 705), w=6, h=4.4); G((850, 790), (938, 900), open_=True); G((895, 850), (778, 935)); G((1015, 122), (1350, 65)); G((1350, 65), (1510, 150)); G((1220, 420), (1290, 565)); G((1290, 565), (1180, 640)); G((1262, 440), (1350, 480), (1505, 358)); G((1190, 428), (1262, 392), w=4)
def tower(x, y, r, head=55.):
    e, n = M(x, y); z = (top(e, n, 4, 80) or 18)+.6; g = ground(e, n); T = Frame(m, e, n, head); T.box(-r, r, -r, r, max(g-.5, z-13), z, WHITE, 'sheet', bottom=True, topcol=GREY); T.box(-r-.03, r+.03, -r-.03, r+.03, z-3.6, z-2.4, (84, 104, 114), 'glass', top=False); T.box(-.5, .5, -r-.4, -r, z-5.4, z-5, (255, 210, 150), 'lamp', bottom=True)
    if z-13 > g: [bar(m, T.at(u, v, g-.5), T.at(u, v, z-13), .3, BLUE, 'metal') for u in (-r+.4, r-.4) for v in (-r+.4, r-.4)]
for t in ((30, 548, 4), (163, 604, 6, 30), (145, 638, 3.4), (760, 572, 7), (610, 724, 5.5), (482, 780, 3), (645, 856, 3.4), (778, 936, 5), (862, 700, 5), (1350, 66, 4.6), (1218, 422, 4.4), (1352, 480, 4.4), (1290, 562, 3)): tower(*t)
for q in mapped((496231, 5461272), (496696, 5461430), (496625, 5461333)).values(): z = top(*q.centroid.coords[0], 6, 60) or 10; prism(m, np.asarray(q.exterior.coords)[:-1], ground(*q.centroid.coords[0])-1, z, WHITE, 'sheet', topcol=ROOF)
for x, y in ((1203, 636), (1245, 606), (1226, 668), (1252, 656), (1270, 642), (1235, 685)): e, n = M(x, y); z = top(e, n, 3) or 14; m.tube((e, n, 3), (e, n, z), 5.3, 5.3, WHITE, 'cast', 16); m.tube((e, n, z), (e, n, z+1.6), 5.4, .6, GREY, 'sheet', 14, True)
# ---- ships of the day at both berths
def berth(a, b, wide): a, b = np.array(a, float), np.array(b, float); d = (b-a)/np.hypot(*(b-a)); n = np.array([d[1], -d[0]])*wide/2; return [tuple(a+n), tuple(a-n), tuple(b-n), tuple(b+n)]
ship(m, berth((495826, 5461312), M(262, 862), 36), (44, 48, 58), cargo=False, bow=1, low=8); ship(m, berth(M(312, 845), M(738, 1058), 36), (112, 42, 38), cargo=False, bow=-1, low=9)
rep = mapped((496499, 5461451), (496478, 5461344), (496639, 5461466), (496231, 5461272), (496696, 5461430), (496625, 5461333), (496001, 5461339), (496034, 5461300), (496710, 5461439), (496573, 5461418)); card('neptune-terminals', 'Neptune Terminals', 496330, 5461350, 720, rep, covers=plan(m)); grime(m, ('cast', 'sheet'), 240, .8); grime(m, ('hull',), 70, .7, .92); smooth(m); smooth(m, 60, ('coal',), True); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand'); m.write('neptune-terminals', '496000_5461000')
