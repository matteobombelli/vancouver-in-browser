"""2010 Olympic Cauldron on Jack Poole Plaza: four leaning glass-and-steel crystals round an upright one, in a shallow round pool.
usage: python landmarks/olympic-cauldron/build.py
From the 2022 scan: axis at 491444.5, 5459630.1; central tip 9.8 m above the plaza; the four tips about 7.3 m up and 3.2 m out; feet about 4.6 m out."""
import pathlib, sys, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from kit import Mesh
from pipeline.common.ground import height

M = Mesh(('crystal', .12, .1, (.10, .25, .50)), ('steel', .35, .7, None), ('stone', .85, 0, None), ('water', .15, .1, None))
C = np.array([491444.5, 5459630.1]); G = float(height('490500_5458500')([C[0]], [C[1]])[0])
ICE = [(150, 190, 220), (122, 168, 206), (178, 210, 232)]; STEEL = (172, 180, 188); STONE = (112, 112, 112); WATER = (40, 62, 74)
P = lambda r, a, h: np.array([C[0]+r*np.cos(np.radians(a)), C[1]+r*np.sin(np.radians(a)), G+h])

def crystal(a, b, r0, r1, tip, twist=0):
    """A six-sided tapering column from a to b with a slanted point, steel ribs on its edges and steel bands round it."""
    w = b-a; w /= np.linalg.norm(w); x = np.cross(w, (1., 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x)
    D = [np.cos(q)*x+np.sin(q)*y for q in np.arange(6)*np.pi/3+twist]
    end = b+w*tip+D[0]*r1*.35
    at = lambda t, k: a+(b-a)*t+D[k % 6]*(r0+(r1-r0)*t)
    T = np.linspace(0, 1, 6)
    for k in range(6):
        for i, (s, t) in enumerate(zip(T[:-1], T[1:])):
            M.quad(at(s, k), at(s, k+1), at(t, k+1), at(t, k), ICE[(i+k) % 3], 'crystal', D[k]+D[(k+1) % 6])
        M.tri(at(1, k), at(1, k+1), end, ICE[k % 3], 'crystal', D[k]+D[(k+1) % 6])
        M.tube(at(0, k), at(1, k), .045, .035, STEEL, 'steel', 3); M.tube(at(1, k), end, .035, .02, STEEL, 'steel', 3)
        for t in T[1:]: M.tube(at(t, k)*1, at(t, k+1), .028, .028, STEEL, 'steel', 3)

crystal(P(0, 0, .1), P(0, 0, 8.6), .72, .42, 1.2)
for k, a in enumerate((70, 160, 255, 345)):
    side = P(.75, a+90, 0)-P(0, 0, 0)                                            # pinwheel, so the four pass each other and the centre
    foot, head = P(4.6, a+180, .1)+side, P(3.2, a, 7.0)+side*.6
    crystal(foot, head, .58, .34, .9, k*.3)
    M.tube(foot+[0, 0, -.2], foot+[0, 0, .45], .8, .72, STONE, 'stone', 8, True)
M.tube(P(0, 0, -.1), P(0, 0, .5), 1.1, 1.0, STONE, 'stone', 12, True)
# pool: a low stone kerb and still water a little above the paving
a = np.linspace(0, 360, 49)
for p, q in zip(a[:-1], a[1:]):
    o = P(1, p, 0)-P(0, 0, 0)
    M.quad(P(7.1, p, -.3), P(7.1, q, -.3), P(7.1, q, .36), P(7.1, p, .36), STONE, 'stone', o)
    M.quad(P(6.6, p, .36), P(6.6, q, .36), P(7.1, q, .36), P(7.1, p, .36), STONE, 'stone', (0, 0, 1))
    M.quad(P(6.6, p, .2), P(6.6, q, .2), P(6.6, q, .36), P(6.6, p, .36), STONE, 'stone', -o)
    M.tri(P(0, 0, .24), P(6.6, p, .24), P(6.6, q, .24), WATER, 'water', (0, 0, 1))
M.write('olympic-cauldron', '491000_5459500')
