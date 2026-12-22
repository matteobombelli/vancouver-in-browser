"""The two wartime searchlight towers on Tower Beach below the museum: bare concrete, round to the sea, an open slot under the roof slab.
usage: python landmarks/point-grey-searchlight-towers/build.py      (Tower 2 measured in the 2022 scan, 6.9 x 6.7 x 7.8 m; Tower 1 stands under trees there and is given the same size)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, card
m = Mesh(('weathered', .95, 0, None), ('board', .9, 0, None))
CONC, CONC2, IN = (150, 146, 136), (128, 125, 117), (58, 57, 54)
def tower(e, n, head, g, H=7.8, W=6.9, D=6.7):
    F = Frame(m, e, n, head); r = W/2-.25; back = -D/2+.25; c = D/2-.25-r; T = np.linspace(-np.pi/2, np.pi/2, 13); ring = lambda k: [(back, -r-k), *[(c+(r+k)*np.cos(t), (r+k)*np.sin(t)) for t in T], (back, r+k)]; R = ring(0); I = [(u*.9 if u > 0 else u+.3, v*.9) for u, v in R]
    s0, s1 = g+5.0, g+7.0                                                                        # the slot for the light
    for i in range(len(R)):
        j = (i+1) % len(R); p, q = R[i], R[j]; d = np.subtract(q, p); L = np.hypot(*d); o = (d[1]/L, -d[0]/L); N = F.u*o[0]+F.v*o[1]; N = N if N@(np.array(F.xy(*np.add(p, q)/2))-np.array(F.xy(0, 0))) > 0 else -N; front = 1 <= i <= len(R)-3
        for z0, z1 in (((g-1.5, s0), (s1, g+H-.3)) if front else ((g-1.5, g+H-.3),)): m.quad(F.at(*p, z0), F.at(*q, z0), F.at(*q, z1), F.at(*p, z1), CONC, 'weathered', (*N, 0))
        a, b = I[i], I[j]; m.quad(F.at(*a, s0), F.at(*b, s0), F.at(*b, s1), F.at(*a, s1), IN, 'board', (*-N, 0)) if not front else m.quad(F.at(*p, s0), F.at(*q, s0), F.at(*b, s0), F.at(*a, s0), CONC2, 'weathered', UP)
        for z in (g+2.4, g+4.7): x = np.array((*N, 0))*.012; m.quad(np.array(F.at(*p, z))+x, np.array(F.at(*q, z))+x, np.array(F.at(*q, z+.05))+x, np.array(F.at(*p, z+.05))+x, CONC2, 'weathered', (*N, 0))
    m.cap(shapely.Polygon([F.xy(*x) for x in I]), s0, IN, 'board')
    for i in (3, 7, 11): u, v = R[i]; m.tube(F.at(u*.96, v*.96, s0), F.at(u*.96, v*.96, s1), .14, .14, CONC2, 'weathered', 6)
    O = ring(.3); prism(m, ccw([F.xy(*x) for x in O]), g+H-.35, g+H, CONC2, 'weathered'); [m.tri(F.at(0, 0, z), F.at(*q[i], z), F.at(*q[(i+1) % len(q)], z), col, 'weathered', (0, 0, -1)) for q, z, col in ((O, g+H-.35, CONC2), (I, s1, IN)) for i in range(len(q))]
    F.box(back-.03, back, -.55, .55, g+.1, g+2.2, IN, 'board')
tower(481338.65, 5457931.5, 314, 2.3); tower(480978.5, 5457612.5, 300, max(ground(480978.5, 5457612.5), 1.6))
card('point-grey-searchlight-towers', 'Searchlight Towers, Tower Beach', 481158, 5457772, 500); smooth(m); m.write('point-grey-searchlight-towers', '481000_5457500')
