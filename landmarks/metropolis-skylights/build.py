"""The skylights on the roof of Metropolis at Metrotown: a glass dome on a round drum and barrel vaults along the malls, from the 2022 scan (positions, sizes, heights); bars and tint assumed.
usage: python landmarks/metropolis-skylights/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, card, lathe
m = Mesh(('pane', .22, .3, (.16, .13, .08)), ('steel', .5, .4, None), ('cast', .93, 0, None), ('membrane', .95, 0, None)); GLASS, BAR, WALL = (132, 160, 166), (214, 218, 218), (196, 192, 182); Z = 143.4; ROOF = []
def vault(c, head, L, w=5.1, high=3.45, k=10):
    F = Frame(m, *c, head); T = np.linspace(0, np.pi, k+1); A = [(-w*np.cos(t), Z+.35+(high-.35)*np.sin(t)) for t in T]; N = max(2, round(L/2.4)); U = np.linspace(-L/2, L/2, N+1); F.box(-L/2-.2, L/2+.2, -w-.2, w+.2, Z-.3, Z+.35, WALL, 'cast'); ROOF.append([[round(float(x), 1) for x in F.xy(a*(L/2+.5), b*(w+.5))] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for (v0, z0), (v1, z1), t in zip(A, A[1:], (T[:-1]+T[1:])/2): m.quad(F.at(-L/2, v0, z0), F.at(L/2, v0, z0), F.at(L/2, v1, z1), F.at(-L/2, v1, z1), GLASS, 'pane', (*(-F.v*np.cos(t)), np.sin(t)*1.4))
    for s in (-1, 1):
        for p, q in zip(A, A[1:]): m.tri(F.at(s*L/2, 0, Z+.35), F.at(s*L/2, *p), F.at(s*L/2, *q), GLASS, 'pane', (*(F.u*s), 0))
    for u in U:
        for p, q in zip(A, A[1:]): m.tube(F.at(u, p[0]*1.01, p[1]+.03), F.at(u, q[0]*1.01, q[1]+.03), .06, .06, BAR, 'steel', 4)
    for v, z in A[1:-1:2]: m.tube(F.at(-L/2, v*1.01, z+.03), F.at(L/2, v*1.01, z+.03), .045, .045, BAR, 'steel', 3)
for c, h, L in (((499902.4, 5452661.6), 80.6, 79.), ((500006.1, 5452680.2), 79.9, 43.), ((499832.8, 5452649.7), 82, 19.6), ((499819.3, 5452637.6), -6, 15.6)): vault(c, h, L)
D = (499963., 5452672.5); lathe(m, D, [(14.3, Z-.3), (14.3, Z+4.2), (14., Z+4.2), (14., Z+3.7)], WALL, 'cast', 48); lathe(m, D, [(14., Z+3.7), (6.2, Z+3.75)], (152, 150, 144), 'membrane', 48)
for a in range(24): t = np.radians(a*15); m.quad(*[(D[0]+14.32*np.sin(t+s*.09), D[1]+14.32*np.cos(t+s*.09), z) for s, z in ((-1, Z+.9), (1, Z+.9), (1, Z+3.), (-1, Z+3.))], GLASS, 'pane', (np.sin(t), np.cos(t), 0))
P = [(6.15*np.cos(b), Z+4.1+4.75*np.sin(b)) for b in np.linspace(0, np.pi/2-.02, 9)]; lathe(m, D, [(6.35, Z+3.6), (6.35, Z+4.1)], WALL, 'cast', 32); lathe(m, D, P, GLASS, 'pane', 32)
for a in range(16):
    t = a*np.pi/8
    for (r0, z0), (r1, z1) in zip(P, P[1:]): m.tube((D[0]+r0*1.01*np.sin(t), D[1]+r0*1.01*np.cos(t), z0+.03), (D[0]+r1*1.01*np.sin(t), D[1]+r1*1.01*np.cos(t), z1+.03), .06, .06, BAR, 'steel', 4)
for r, z in P[1:-2:2]: lathe(m, D, [(r+.09, z-.05), (r+.07, z+.07)], BAR, 'steel', 32)
lathe(m, D, [(.7, Z+8.75), (.7, Z+9.05), (.02, Z+9.3)], BAR, 'steel', 12)
ROOF.append([[round(float(x), 1) for x in q] for q in shapely.Point(D).buffer(14.6, quad_segs=6).exterior.coords[:-1]])   # for pipeline/rooftops: no units in here
card('metropolis-skylights', 'Metropolis skylights', 499920, 5452665, 220, roof=ROOF); smooth(m, 40, ('pane', 'cast')); m.write('metropolis-skylights', leaf(499920, 5452665))
