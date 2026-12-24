"""SFU's water tower on the top of Burnaby Mountain: a round concrete shaft, a square concrete crown and the aerials on it, from the 2022 scan.
usage: python landmarks/sfu-water-tower/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, lathe, card, mapped, grime
m = Mesh(('cast', .93, 0, None), ('membrane', .95, 0, None), ('steel', .5, .4, None), ('white', .5, 0, None), ('glass', .12, .4, None), ('beacon', .5, 0, (2.2, .12, .08)))
C = (506662, 5458527.4); F = Frame(m, *C, 13.7); g = ground(*C); LIGHT, CONC, DARK, STEEL = (190, 186, 176), (172, 168, 158), (128, 124, 116), (150, 154, 156); X = F.at
lathe(m, C, [(5.72, g-1), (5.72, 411.9)], LIGHT, 'cast', 40)
for z in np.arange(g+4.2, 410, 4.2): lathe(m, C, [(5.74, z), (5.78, z+.05), (5.78, z+.15), (5.74, z+.2)], CONC, 'cast', 40)              # joints of the lifts it was poured in
for a in range(8): t = np.radians(a*45+22.5); m.tube((C[0]+5.75*np.cos(t), C[1]+5.75*np.sin(t), g-.5), (C[0]+5.75*np.cos(t), C[1]+5.75*np.sin(t), 411.9), .3, .3, CONC, 'cast', 4)
F.box(-7.35, 7.35, -7.5, 7.5, 411.9, 415.2, LIGHT, 'cast', bottom=True, top=False); prism(m, [F.xy(*p) for p in ((-7.05, -7.2), (7.05, -7.2), (7.05, 7.2), (-7.05, 7.2))], 414.9, 415.05, CONC, 'cast', topcol=(150, 148, 142), topmat='membrane')
for u0, u1, v0, v1 in ((-7.35, 7.35, -7.5, -7.2), (-7.35, 7.35, 7.2, 7.5), (-7.35, -7.05, -7.2, 7.2), (7.05, 7.35, -7.2, 7.2)): F.box(u0, u1, v0, v1, 414.9, 415.85, LIGHT, 'cast')
for s in (-1, 1):                                                                 # shadow slots in the crown
    for t in np.linspace(-6, 6, 9): F.box(t-.42, t+.42, *sorted((s*7.44, s*7.53)), 412.5, 414.6, DARK, 'cast'); F.box(*sorted((s*7.29, s*7.38)), t-.42, t+.42, 412.5, 414.6, DARK, 'cast')
lathe(m, C, [(2.6, 415), (2.6, 418.8)], CONC, 'cast', 20); m.cap(shapely.Point(C).buffer(2.6, 5), 418.8, CONC, 'cast')
rng = np.random.default_rng(2)
for a in range(16):                                                              # aerials on a ring of posts, dishes, a whip in the middle
    t = np.radians(a*22.5+6); u, v = 6.5*np.cos(t), 6.5*np.sin(t); m.tube(X(u, v, 415), X(u, v, 418.4), .06, .06, STEEL, 'steel', 5); F.box(u+.1*np.cos(t)-.16, u+.1*np.cos(t)+.16, v+.1*np.sin(t)-.16, v+.1*np.sin(t)+.16, 416.4+rng.random()*.4, 418.3, (214, 216, 216), 'white')
R = [X(6.5*np.cos(t), 6.5*np.sin(t), 417.2) for t in np.linspace(0, 2*np.pi, 17)]
for a, b in zip(R, R[1:]): m.tube(a, b, .045, .045, STEEL, 'steel', 4)
for u, v, h in ((0, 0, 426.4), (1.5, -1.2, 424.6), (-1.6, 1.0, 422)): m.tube(X(u, v, 418.8), X(u, v, h), .07, .035, STEEL, 'steel', 5)
for u, v, r in ((-4.8, -6.9, .75), (5.6, 6.9, .6)):
    d = np.array([*(F.v*np.sign(v)), 0]); c = np.array(X(u, v, 416.7)); m.tube(c, c+d*.35, r, r*.92, (222, 224, 224), 'white', 14, True)
m.tube(X(0, 0, 426.3), X(0, 0, 426.7), .12, .12, (255, 60, 50), 'beacon', 6, True)
F.box(5.4, 6.3, -1.1, 1.1, g-.3, g+2.5, DARK, 'cast'); F.box(6.28, 6.34, -.8, .8, g, g+2.2, (70, 84, 92), 'steel')
ids = [i for i, a in mapped((506662.3, 5458528.4)).items() if a.area < 400]; print([i[:8] for i in ids])
card('sfu-water-tower', 'SFU water tower', *C, 62, ids, covers=[[list(np.round(F.xy(u, v), 1)) for u, v in ((-7.6, -7.8), (12, -7.8), (12, 7.8), (-7.6, 7.8))]]); smooth(m, mats=('cast', 'white', 'steel')); grime(m, ('cast',), 60, .2, .9, 8, 9., .5); m.write('sfu-water-tower', leaf(*C))
