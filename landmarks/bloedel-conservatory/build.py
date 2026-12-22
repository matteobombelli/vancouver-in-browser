"""Bloedel Conservatory, on top of Queen Elizabeth Park: the triodetic dome of clear bubble panels on its aluminium frame, and the ring of flat
canopies round the plaza beside it. usage: python landmarks/bloedel-conservatory/build.py
From the 2022 scan: floor 125 m, dome rim 21.5 m in radius at 127.5 m, a spherical cap of radius 26.8 m up to the lantern at 139.4 m; six plaza
covers about 3.5 m wide at 129.9 m. The panels are drawn opaque and pale (no see-through materials here); at night they glow from the planting lights."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, outline, UP

E, N = 491720.0, 5454371.0; R, ZC, RIM = 26.8, 111.5, 127.5
M = Build(E, N, ('panel', .12, .45, (.16, .13, .07)), ('frame', .45, .5, None), ('concrete', .9, 0, None), ('door', .6, 0, (.7, .55, .3)), ('cover', .7, 0, None))
C = np.array([E, N, ZC])

# ---- the dome: a geodesic cap, every triangle a slightly domed bubble
h, r = 1/np.sqrt(5), 2/np.sqrt(5); a = np.arange(5)*2*np.pi/5
V = np.array([(0, 0, 1)]+[(r*np.cos(t), r*np.sin(t), h) for t in a]+[(r*np.cos(t+np.pi/5), r*np.sin(t+np.pi/5), -h) for t in a])
F = [f for k in range(5) for j in [(k+1) % 5] for f in ((0, 1+k, 1+j), (1+k, 6+k, 1+j), (1+j, 6+k, 6+j))]
K, ids, P, tri, rimz = 13, {}, [], [], (RIM-ZC)/R
def vert(p):
    p = p/np.linalg.norm(p)
    if p[2] < rimz: p = np.r_[p[:2]/np.linalg.norm(p[:2])*np.sqrt(1-rimz**2), rimz]     # pull the edge down onto the rim circle
    k = tuple(p.round(5))
    if k not in ids: ids[k] = len(P); P.append(p)
    return ids[k]
for f in F:
    a, b, c = V[list(f)]
    if max(a[2], b[2], c[2]) < rimz: continue
    g = lambda i, j: a+(b-a)*i/K+(c-a)*j/K
    for i in range(K):
        for j in range(K-i):
            for t in [((i, j), (i+1, j), (i, j+1))]+([((i+1, j), (i+1, j+1), (i, j+1))] if i+j < K-1 else []):
                q = [vert(g(*x)) for x in t]
                if max(P[i][2] for i in q) > rimz+.001: tri.append(q)
P = np.array(P); at = lambda i, d=0.: C+P[i]*(R+d)
edges = set()
TINT = [(160, 196, 210), (180, 210, 218), (142, 178, 198), (196, 220, 224)]
for n, t in enumerate(tri):
    m = P[t].mean(0); m /= np.linalg.norm(m); top = C+m*(R+.28); col = TINT[M.rng.integers(4)]
    for i, j in zip(t, t[1:]+t[:1]):
        M.tri(at(i), at(j), top, col, 'panel', m); edges.add(tuple(sorted((i, j))))
for i, j in sorted(edges): M.tube(at(i, .1), at(j, .1), .085, .085, (214, 218, 220), 'frame', 3)

c = (E, N); rr = R*np.sqrt(1-rimz**2)
M.revolve(c, [(rr+.55, 124.0), (rr+.55, 127.2), (rr+.75, 127.2), (rr+.75, 127.6), (rr-.1, 127.6)], (174, 170, 160), 'concrete', seg=56)
M.revolve(c, [(rr+.6, 126.2), (rr+.6, 126.5)], (120, 118, 112), 'concrete', seg=56)
# the lantern at the crown
apex = ZC+R
M.revolve(c, [(2.0, apex-.15), (2.0, apex+.5), (1.6, apex+.7), (.3, apex+1.1)], (206, 210, 212), 'frame', seg=16)

# ---- the glazed entrance, on the plaza side (south)
f = Frame(E, N, -12); v0, v1 = -rr-5.0, -rr+2.0; z0 = M.gz(f(0, v0))-.3
M.box(f, -4.6, 4.6, v0, v1, z0, z0+3.9, (196, 200, 198), 'frame', top=(150, 156, 158))
M.box(f, -5.2, 5.2, v0-.7, v1, z0+3.9, z0+4.4, (226, 228, 226), 'frame')
for u in np.arange(-4.0, 4.1, 1.6):
    q = lambda du, z: f(u+du, v0-.04, z)
    M.quad(q(-.7, z0+.4), q(.7, z0+.4), q(.7, z0+3.4), q(-.7, z0+3.4), (150, 180, 170), 'door', f.d(0, -1))

# ---- the plaza covers: flat white roofs on posts, round the fountains
for x, y, ang, L in ((491714, 5454325.5, 41, 11), (491706, 5454305, 83, 13), (491700, 5454286, 178, 20),
                     (491763, 5454324.5, 161, 11), (491773, 5454313, 108, 17), (491771, 5454290, 62, 17)):
    f = Frame(x, y, ang); zt = 129.9
    M.box(f, -L/2, L/2, -1.8, 1.8, zt-.3, zt, (228, 229, 224), 'cover'); M.quad(f(-L/2, -1.8, zt-.3), f(L/2, -1.8, zt-.3), f(L/2, 1.8, zt-.3), f(-L/2, 1.8, zt-.3), (182, 184, 180), 'cover', (0, 0, -1))
    for u in np.linspace(-L/2+.8, L/2-.8, int(L//5)+1):
        for v in (-1.3, 1.3):
            p = f(u, v); M.tube((*p[:2], M.gz(p)-.3), (*p[:2], zt-.3), .09, .09, (120, 124, 126), 'frame', 4)

M.save('bloedel-conservatory', 'Bloedel Conservatory', 140, [i for i, _ in outline('5808a03c')])
