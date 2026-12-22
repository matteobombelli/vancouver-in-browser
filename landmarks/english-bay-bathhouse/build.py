"""English Bay Bathhouse (1931): the long cream beach house tucked under the Beach Avenue promenade: doors and windows to the sand, the railed roof walk above.
usage: python landmarks/english-bay-bathhouse/build.py
2022 scan: sand 3.5 to 4.5 m, roof walk 7.8; outline from OSM. The face stands a little out from the outline so that the terrain stays behind it."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('wall', .85, 0, None), ('glass', .12, .35, (.5, .35, .15)), ('paint', .7, 0, None))
CREAM, TRIM, GREEN, GLASS, CONC, DOOR = (226, 214, 184), (240, 234, 216), (58, 112, 96), (60, 80, 92), (168, 164, 154), (44, 90, 80)
line = lambda y: 489606.6+.138*(y-5459217.6)-4.8        # the face, along the outline's west side
S, T = np.array([line(5459218), 5459218.0]), np.array([line(5459308), 5459308.0]); L = float(np.linalg.norm(T-S)); d = (T-S)/L; o = np.array([-d[1], d[0], 0])
a, b = T, S; o = np.array([(b-a)[1], -(b-a)[0], 0])/L                   # facing west
g = ground(489612, 5459261); BASE = 2.8; TOP = 8.1
P = lambda s, out, z: np.array([*(a+(b-a)*s/L+o[:2]*out), z])
def block(s0, s1, out, z0, z1, col, m='wall'):
    q = [P(s0, 0, z0), P(s1, 0, z0), P(s1, out, z0), P(s0, out, z0)]; h = np.array([0, 0, z1-z0]); cen = np.mean(q, 0)+h/2
    for i in range(4): M.quad(q[i], q[(i+1) % 4], q[(i+1) % 4]+h, q[i]+h, col, m, (q[i]+q[(i+1) % 4])/2+h/2-cen)
    M.quad(*[p+h for p in q], col, m, (0, 0, 1)); M.quad(*q, col, m, (0, 0, -1))
panel(M, a, b, o, 0, L, BASE, TOP, CREAM, 'wall')
M.quad(P(0, 0, TOP), P(L, 0, TOP), P(L, -5, TOP), P(0, -5, TOP), CONC, 'wall', (0, 0, 1))
for s, out in ((0, -d), (L, d)): M.quad(P(s, 0, BASE), P(s, -6, BASE), P(s, -6, TOP), P(s, 0, TOP), CREAM, 'wall', (*(d*(-1 if s else 1)*-1), 0))
block(0, L, .45, BASE, 4.5, CONC)                                              # plinth
block(0, L, .55, TOP-.95, TOP-.65, GREEN, 'paint'); block(0, L, .35, TOP-.65, TOP, TRIM)
pitch = L/22
for k in range(22):
    s = (k+.5)*pitch; block(k*pitch, k*pitch+.45, .28, 4.5, TOP-.95, TRIM)
    door = k % 4 == 1
    w, z0 = (1.6, 4.3) if door else (2.5, 5.25)
    panel(M, a, b, o, s-w/2-.12, s+w/2+.12, z0-.12, 6.72, GREEN, 'paint', .5 if door else .06)
    panel(M, a, b, o, s-w/2, s+w/2, z0, 6.6, DOOR if door else GLASS, 'paint' if door else 'glass', .53 if door else .09)
    if not door:
        for t in (-w/6, w/6): panel(M, a, b, o, s+t-.04, s+t+.04, z0, 6.6, TRIM, 'paint', .12)
block(L-.45, L, .28, 4.5, TOP-.95, TRIM)
for s0 in (L*.5-7, L*.5+4):                                                    # the two entrance bays step forward, with a taller pediment
    block(s0, s0+3, 1.1, BASE, TOP+.55, CREAM); block(s0-.15, s0+3.15, 1.25, TOP+.55, TOP+.85, GREEN, 'paint'); block(s0+.8, s0+2.2, .9, TOP+.85, TOP+1.3, TRIM)
    for z0, z1, col in ((4.2, 6.7, DOOR), (7.05, 7.7, GLASS)):
        M.quad(P(s0+.7, 1.13, z0), P(s0+2.3, 1.13, z0), P(s0+2.3, 1.13, z1), P(s0+.7, 1.13, z1), col, 'paint' if col == DOOR else 'glass', o)
# roof-walk railing
M.tube(P(0, .15, TOP+1.05), P(L, .15, TOP+1.05), .06, .06, GREEN, 'paint', 4)
M.tube(P(0, .15, TOP+.55), P(L, .15, TOP+.55), .035, .035, GREEN, 'paint', 3)
for s in np.arange(0, L+.1, 1.5): M.tube(P(s, .15, TOP), P(s, .15, TOP+1.05), .045, .045, GREEN, 'paint', 3)
save(M, 'english-bay-bathhouse', 'English Bay Bathhouse', 489613, 5459262, 95, ['9374438e-34f2-4492-b33b-8cb494dcdaae'])
