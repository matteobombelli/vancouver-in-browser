"""Burnaby Village Museum, Deer Lake: the carousel in its eight-sided glass pavilion, the small 1920s main street with its false fronts, the interurban tram barn, schoolhouse, church and
houses around. Outlines from OSM set on the 2022 scan, eaves, ridges and fronts from the scan; colours, windows, doors and the plain horses are invented. Signs are blank.
usage: python landmarks/burnaby-village-museum/build.py"""
import sys, pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes')]
from shapes import *
from kit import smooth, ground, lathe, card, mapped
import houses; m = houses.m = Mesh(*houses.KINDS); from houses import *; m = houses.m

ids = lambda *P: [i for i, q in mapped(*P).items() if q.area < 800]; R = []
# --- the main street, 5454064 to 5454108: a long block on the east side, four buildings on the west
prism(m, [(502369.7, 5454068.4), (502386, 5454068.3), (502386.1, 5454103.2), (502369.7, 5454103.3)], 23.4, 28.6, CREAM, 'board', topcol=(150, 148, 142), topmat='membrane'); prism(m, [(502380, 5454103.2), (502388.6, 5454103.2), (502388.6, 5454110), (502380, 5454110)], 23.4, 27.9, BROWN, 'board', topcol=(130, 128, 122), topmat='membrane')
for n0, n1, top, col, tr, sh, aw in ((68.4, 74., 29.6, WHITE, GREEN, 'flat', None), (74., 79.8, 29.6, BLUE, WHITE, 'flat', (86, 112, 140)), (79.8, 85.2, 28.95, RED, GOLD, 'step', None), (85.2, 90.6, 30.1, OCHRE, WHITE, 'step', (150, 60, 50)), (90.6, 97.6, 29.5, GREEN, CREAM, 'flat', (80, 110, 84)), (97.6, 103.3, 29.2, CREAM, BROWN, 'flat', None)): front((502369.6, 5454000+(n0+n1)/2), 270, n1-n0-.06, 25.0, top, col, tr, sh, aw)
for n in np.arange(71, 103, 5.3): Wall((502386.05, 5454000+n), 90).window(0, 25.1, 1.1, 1.5)
house((502377.9, 5454061.1), 89.8, 18, 7.3, 3.8, 5.45, GREY, z=24.6, skip=(1,)); front((502368.9, 5454061.1), 270, 7.4, 24.9, 29.9, (178, 170, 156), DARK, 'flat')                      # the bank's front on the hall
house((502353.1, 5454103.1), 90.6, 14.1, 9.4, 3.7, 5.8, (176, 160, 132), z=25.25, skip=(0,)); front((502360.2, 5454103.1), 90, 9.4, 25.15, 31.1, (176, 160, 132), WHITE, 'gable')
house((502353.6, 5454096.4), 90.1, 15.4, 5.7, 3.5, 4.3, GREEN, z=25.2, skip=(0, 2, 3)); front((502361.35, 5454096.4), 90, 5.8, 25.15, 30.2, GREEN, CREAM, 'step', (150, 60, 50))
house((502352.4, 5454087.8), 90.6, 15.6, 9.5, 3.8, 5.4, (168, 164, 154), z=25.3, skip=(0,)); g_ = front((502360.25, 5454087.8), 90, 9.5, 25.15, 31.8, (168, 164, 154), RED, 'gable')
house((502352.9, 5454071.6), 89.4, 15, 9.8, 3.4, 5.4, BROWN, z=25.2, skip=(0,)); A = Wall((502360.45, 5454071.6), 89.4); A.rect(-4.9, 4.9, 25, 28.6, .1, BROWN, 'board'); m.tri(A.at(-4.9, .1, 28.6), A.at(4.9, .1, 28.6), A.at(0, .1, 31.3), BROWN, 'board', (*A.n, 0)); A.rect(-1.7, 1.7, 25.1, 28.2, .14, (60, 50, 42), 'wood'); [A.window(t, 26, 1., 1.4) for t in (-3.4, 3.4)]
for e0, e1, n0, n1 in ((502367.2, 502369.6, 5454068.4, 5454103.3), (502360.3, 502362.6, 5454083, 5454107.8)): prism(m, [(e0, n0), (e1, n0), (e1, n1), (e0, n1)], 23.9, 25.24, (138, 122, 102), 'wood')      # boardwalks
for e, n in ((502366.4, 5454072), (502363.4, 5454082), (502366.4, 5454090), (502363.4, 5454108), (502366.4, 5454104)):                                                                              # globe lamps
    g = ground(e, n); lathe(m, (e, n), [(.16, g-.1), (.14, g+.5), (.07, g+.6), (.06, g+3.1), (.1, g+3.15)], (40, 52, 46), 'steel', 8); lathe(m, (e, n), [(.05, g+3.15), (.19, g+3.3), (.19, g+3.45), (.03, g+3.62)], (255, 240, 205), 'lamp', 10); R.append([e, n, round(g+3.4, 1)])
house((502372.3, 5454051.5), 0, 7.6, 6.2, 4.0, 4.4, OCHRE, z=24.2, door=(3, 0)); house((502339.8, 5454064.7), 177.8, 15.2, 8.9, 2.9, 3.8, BROWN, z=25.6, rmat='membrane', windows=False); house((502346.9, 5454061.9), 137.8, 8, 4.4, 2.1, 2.8, CEDAR, z=25.5, windows=False)
house((502351, 5454049.4), 134.2, 6.6, 4., 2.1, 3.4, (126, 98, 70), z=25.8, mat='wood', door=(0, 0), skip=(2, 3)); house((502335.4, 5454090.5), .9, 12.4, 6., 2.9, 4.2, CEDAR, z=26.8, windows=False)
# --- around it: dry goods, sheet metal works, schoolhouse with its belfry, church, houses
house((502397.5, 5454088.1), 109.3, 11.2, 7.4, 3.0, 5.1, CREAM, z=22.8, skip=(1,)); front((502392.2, 5454089.95), 289.3, 7.6, 23., 27.9, CREAM, GREEN, 'flat', (80, 110, 84)); house((502397., 5454078.6), 106.6, 7.9, 5.9, 2.3, 3.7, GREY, z=22.7, door=(1, 0))
F, g, _ = house((502401.8, 5454100.6), 109.1, 15.3, 8.8, 4.2, 7.3, WHITE, hip=4.6, z=23, door=(1, 0), trim=GREEN); F.box(-3.4, -2, -.7, .7, g+6.2, g+8.2, WHITE, 'board', top=False); [m.tri(F.at(-2.7+a*.95, b*.95, g+8.15), F.at(-2.7+c*.95, d*.95, g+8.15), F.at(-2.7, 0, g+9.4), CEDAR, 'shingle', (*(F.u*(a+c)+F.v*(b+d)), 1)) for a, b, c, d in ((1, 1, 1, -1), (1, -1, -1, -1), (-1, -1, -1, 1), (-1, 1, 1, 1))]
[Wall(F.xy(-2.7+u, v), 109.1+a).rect(-.4, .4, g+7.1, g+7.95, .02, (50, 54, 56), 'paint') for u, v, a in ((.7, 0, 0), (-.7, 0, 180), (0, .7, 90), (0, -.7, -90))]
F, g, _ = house((502394, 5454134.8), 46.8, 8.9, 5.9, 3.4, 6.9, WHITE, z=22.8, skip=(1,)); F.box(-6.2, -4.45, -1.1, 1.1, g-.4, g+7.2, WHITE, 'board', top=False); Wall(F.xy(-6.2, 0), 226.8).door(0, g+.3, 1.2, 2.3); [m.tri(F.at(-5.32+a*1.05, b*1.3, g+7.15), F.at(-5.32+c*1.05, d*1.3, g+7.15), F.at(-5.32, 0, g+10.4), CEDAR, 'shingle', (*(F.u*(a+c)+F.v*(b+d)), .5)) for a, b, c, d in ((1, 1, 1, -1), (1, -1, -1, -1), (-1, -1, -1, 1), (-1, 1, 1, 1))]
F, g, W = house((502414.4, 5454127.8), 9.5, 10.1, 5.8, 3.8, 6.0, (188, 176, 142), z=21.8, door=(3, 0)); F, g, W = house((502348.7, 5454129.6), 115.5, 13.4, 11.4, 4.1, 7.8, (122, 128, 108), hip=3.4, over=1.1, z=25.5, trim=CREAM, door=(2, 0)); q = W[2]; q.box(-4.4, 4.4, g-.4, g+.35, 0, 2.6, (150, 140, 126), 'wood'); [q.box(t-.16, t+.16, g+.35, g+3.6, 2.2, 2.5, CREAM, 'paint') for t in (-4.2, -1.4, 1.4, 4.2)]; q.box(-4.6, 4.6, g+3.6, g+3.95, -.2, 2.8, CEDAR, 'shingle', True); F.box(2.4, 3.2, 1.2, 2., g+5.5, g+9, RED, 'brick')
house((502400.3, 5454158.1), 127.4, 9.5, 3.5, 2.8, 4.0, RED, z=22.8, over=.8, trim=CREAM, door=(3, 0)); house((502344.6, 5454189.4), 90.6, 10., 9.4, 3.5, 5.3, CEDAR, hip=4.7, z=25.9, windows=False, mat='wood'); house((502342.4, 5454113.4), 25.5, 12.4, 8.8, 3.6, 6., (150, 130, 106), z=25.8, door=(2, 0))
# --- the interurban barn with the car's front in its open door
F = Frame(m, 502378, 5454167.9, 124.5); g = 23.; u0, u1 = -10.8, 10.8
F.box(u0, u1, -5.7, 2.4, g-.6, g+6.6, (128, 60, 46), 'board', top=False); F.box(u0, u1, 2.4, 5.9, g-.6, g+3.4, (128, 60, 46), 'board', top=False); r = (-1.65, g+7.95)
for v0, z0 in ((-6.2, g+6.35), (2.9, g+6.35)): m.quad(F.at(u0-.5, v0, z0), F.at(u1+.5, v0, z0), F.at(u1+.5, *r), F.at(u0-.5, *r), SLATE, 'membrane', (*(F.v*(v0-r[0])*.2), 1))
m.quad(F.at(u0-.5, 2.4, g+4.7), F.at(u1+.5, 2.4, g+4.7), F.at(u1+.5, 6.4, g+3.2), F.at(u0-.5, 6.4, g+3.2), SLATE, 'membrane', (*(F.v*.3), 1))
for s, u in ((-1, u0), (1, u1)):
    m.tri(F.at(u, -5.7, g+6.6), F.at(u, 2.4, g+6.6), F.at(u, r[0], g+7.9), (128, 60, 46), 'board', (*(F.u*s), 0)); m.quad(F.at(u, 2.4, g+3.4), F.at(u, 5.9, g+3.4), F.at(u, 2.4, g+4.65), F.at(u, 2.4, g+4.65), (128, 60, 46), 'board', (*(F.u*s), 0)); A = Wall(F.xy(u, -1.65), 124.5 if s > 0 else 304.5)
    A.rect(-2.2, 2.2, g, g+5.2, .05, (36, 34, 32), 'paint'); [A.box(a, b, g, g+5.2, .06, .16, (206, 196, 170), 'board') for a, b in ((-4.3, -2.2), (2.2, 4.0))]
    A.box(-1.35, 1.35, g+.9, g+2.1, .06, 1.1, (52, 78, 60), 'paint', True); A.box(-1.35, 1.35, g+2.1, g+3.5, .06, .95, (52, 78, 60), 'paint'); [A.rect(t-.36, t+.36, g+2.2, g+3.2, .98, (66, 78, 84), 'glass') for t in (-.86, 0, .86)]; A.box(-1.3, 1.3, g+3.5, g+3.85, .06, .8, (150, 146, 136), 'paint'); A.box(-.14, .14, g+3.55, g+3.8, .8, .95, (255, 240, 205), 'lamp')
    for t in (-.72, .72): A.box(t-.04, t+.04, g-.1, g+.1, 0, 9, (96, 92, 88), 'steel')
for v, h, a, zz in ((-5.7, 1, 34.5, 2.4), (5.9, 1, 214.5, 1.1)): [Wall(F.xy(u, v), a).window(0, g+zz, 1.5, 1.7) for u in np.linspace(-8.4, 8.4, 6)]
# --- the carousel pavilion: eight sides, 19.5 m across, glass between posts (left out so that one sees in), roof from 31.3 up to 36.4, and the low wing behind
C = (502358.2, 5454210.4); g = 24.2; K = [np.radians(22.5+45*k) for k in range(8)]; X = lambda r, t, z: (C[0]+r*np.sin(t), C[1]+r*np.cos(t), z); ro = 9.75/np.cos(np.pi/8)
prism(m, [X(ro, t, 0)[:2] for t in K], g-1.2, g+.12, (176, 170, 160), 'concrete')
for i in range(8):
    a, b = K[i], K[(i+1) % 8]; b = b if b > a else b+2*np.pi; n = (np.sin((a+b)/2), np.cos((a+b)/2)); m.quad(X(ro+.7, a, 31.0), X(ro+.7, b, 31.0), X(1.7, b, 35.6), X(1.7, a, 35.6), (98, 120, 112), 'membrane', (*n, 1.5)); m.quad(X(ro+.7, a, 30.85), X(ro+.7, b, 30.85), X(1.7, b, 35.4), X(1.7, a, 35.4), (196, 176, 140), 'wood', (-n[0], -n[1], -1.5))
    m.quad(X(1.7, a, 35.6), X(1.7, b, 35.6), X(1.7, b, 36.1), X(1.7, a, 36.1), WHITE, 'paint', (*n, 0)); m.tri(X(2., a, 36.05), X(2., b, 36.05), X(0, 0, 36.8), (98, 120, 112), 'membrane', (*n, 2)); m.quad(X(ro+.72, a, 30.6), X(ro+.72, b, 30.6), X(ro+.72, b, 31.05), X(ro+.72, a, 31.05), WHITE, 'paint', (*n, 0))
    m.tube(X(ro-.15, a, g), X(ro-.15, a, 31.2), .2, .2, WHITE, 'paint', 6); m.tube(X(ro, a, 31.1), X(1.7, a, 35.65), .12, .1, (176, 140, 96), 'wood', 4)
    for z, w in ((g+.45, .3), (g+3., .08), (30.4, .18)): m.tube(X(ro-.12, a, z), X(ro-.12, b, z), w/2+.03, w/2+.03, WHITE, 'paint', 4)
    for k in range(1, 6): p, q = np.array(X(ro-.12, a, g)), np.array(X(ro-.12, b, g)); c = p+(q-p)*k/6; m.tube(tuple(c), (c[0], c[1], 30.5), .045, .045, WHITE, 'paint', 4)
prism(m, [(502345.4, 5454219.6), (502365., 5454219.6), (502365, 5454229.5), (502345.3, 5454229.5)], 23, 29.5, (178, 170, 150), 'board', topcol=(150, 152, 150), topmat='membrane'); prism(m, [(502345.4, 5454200.4), (502349.6, 5454200.4), (502349.6, 5454219.6), (502345.4, 5454219.6)], 24.5, 28.6, (178, 170, 150), 'board', topcol=(150, 152, 150), topmat='membrane')
[Wall((e, 5454229.5), 0).window(0, 25.2, 1.6, 2.) for e in np.arange(502347.5, 502364, 3.2)]; [Wall((502345.35, n), 270).window(0, 26.6, 1.4, 1.5) for n in (5454203, 5454207, 5454211, 5454215, 5454223, 5454226.5)]
z = g+.12; lathe(m, C, [(6.1, z), (6.1, z+.42), (.9, z+.42)], (150, 116, 80), 'wood', 32); lathe(m, C, [(6.3, z+4.1), (6.3, z+4.85)], (196, 60, 52), 'paint', 16); lathe(m, C, [(6.25, z+4.1), (.5, z+4.0)], CREAM, 'paint', 16); lathe(m, C, [(6.35, z+4.85), (.6, z+5.5)], (222, 206, 170), 'paint', 16); lathe(m, C, [(1.7, z+.4), (1.7, z+4.1)], (214, 190, 130), 'paint', 12)
for i in range(32): t = i*np.pi/16; F = Frame(m, *X(6.34, t, 0)[:2], np.degrees(t)); F.box(-.07, .07, -.07, .07, z+4.4, z+4.54, (255, 232, 180), 'lamp', bottom=True)
for i in range(16): t = (i+.5)*np.pi/8; F = Frame(m, *X(6.36, t, 0)[:2], np.degrees(t)); F.box(-.02, .02, -.75, .75, z+4.18, z+4.36, GOLD, 'paint'); F.box(-.02, .02, -.75, .75, z+4.6, z+4.76, GOLD, 'paint')
def horse(c, z, head, col, s=1.):
    """A plain little horse: body, neck, head, legs, saddle."""
    F = Frame(m, *c, head); T = lambda a, b, r0, r1, k=col, n=6: m.tube(F.at(a[0]*s, a[1]*s, z+a[2]*s), F.at(b[0]*s, b[1]*s, z+b[2]*s), r0*s, r1*s, k, 'paint', n, True)
    T((-.42, 0, .92), (.42, 0, .95), .2, .21); T((.36, 0, 1.0), (.68, 0, 1.45), .16, .1); T((.6, 0, 1.45), (.92, 0, 1.25), .1, .06); T((-.42, 0, 1.), (-.66, 0, .5), .06, .03, (60, 48, 40), 3); T((-.12, 0, 1.0), (.14, 0, 1.02), .23, .23, ((166, 44, 44), (48, 84, 130), (52, 110, 76))[int(c[0]*7) % 3])
    for u, k in ((-.36, -.2), (.36, .22)): [T((u, v, .85), (u+k, v, .2), .07, .04, col, 3) for v in (-.12, .12)]
    m.tube(F.at(.02*s, 0, z-.3), F.at(.02*s, 0, z+3.7), .025, .025, GOLD, 'paint', 4)
COL = [(232, 226, 212), (120, 78, 50), (44, 40, 38), (176, 140, 96), (150, 148, 144)]
for j, r in enumerate((5.35, 4.2, 3.1)):
    for i in range(12): t = (i+.33*j)*np.pi/6; horse(X(r, t, 0)[:2], z+.5+.22*((i+j) % 3), np.degrees(t)+90, COL[(i*3+j) % 5], 1-.08*j)
[R.append([*map(lambda v: round(v, 1), X(4, t, 0)[:2]), 28.5]) for t in (0, 2.1, 4.2)]
P = [(502346, 5454062), (502353, 5454103), (502345, 5454189), (502402, 5454100.6), (502353.6, 5454096.4), (502378, 5454168), (502414, 5454128), (502393.5, 5454135), (502378, 5454061), (502397.5, 5454088), (502400, 5454158), (502340, 5454064), (502353, 5454071), (502352.4, 5454088), (502351, 5454049.4), (502372.3, 5454051.5), (502378, 5454086), (502348.7, 5454129.6), (502335.4, 5454090.5), (502397, 5454078.6), (502356, 5454216), (502342.4, 5454113.4)]
card('burnaby-village-museum', 'Burnaby Village Museum', 502374, 5454132, 210, ids(*P), lights=R); smooth(m, mats=('paint', 'steel')); m.write('burnaby-village-museum', leaf(502374, 5454132))
