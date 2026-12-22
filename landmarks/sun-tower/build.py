"""Sun Tower (128 West Pender): brick base block, hexagonal shaft, bracketed cornice, green dome and cupola. usage: python landmarks/sun-tower/build.py
Local frame: u at 53 deg from east, v 90 deg further (towards Beatty Street). Heights, the hexagon and the dome profile measured from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'marine-building'))
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT, GLASSC

m = Model('sun-tower', 492112.94, 5458699.03, 53.3)
BRICK, SPAN, CREAM, TERRA, BASE, GREEN, RIB, ROOFG = (178, 126, 92), (158, 108, 78), (222, 208, 178), (204, 184, 150), (190, 174, 144), (82, 148, 122), (142, 188, 164), (138, 134, 126)

def cornice(poly, z, out, h, col=CREAM):
    big = inset(poly, -out)
    m.loft(poly, z, big, z+h*.5, col); m.loft(big, z+h*.5, big, z+h, col, top=col)

# ---- the eight-storey block
P = [(-18.2, -11.7), (18.2, -11.7), (11.0, 8.2), (-15.0, 11.7)]
for i, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
    s = m.side(a, b); n = max(3, round(s.L/3.6))
    low = min(s.ground(t) for t in np.linspace(.2, s.L-.2, 7))
    if i in (1, 2):   # Pender and Beatty Street fronts
        s.arcade(0, s.L, n, min(1.35, s.L/n*.36), float(np.median([s.ground(t) for t in np.linspace(1, s.L-1, 7)]))+4.3, 17.2, BASE, doors=(n-1,) if i == 1 else (), ring=(.32, CREAM), share=.35)
        if i == 1:   # the doorway at the corner of Pender and Beatty
            tc = s.L/n*(n-.5); g = s.ground(tc)
            for t in (tc-1.75, tc+1.75): s.block(t-.3, t+.3, g-.4, g+5.0, .35, CREAM, faces='flrt')
            s.block(tc-2.2, tc+2.2, g+6.0, g+6.6, .6, CREAM, faces='flrtb')
    else: s.windows([(low+1.6, low+3.8), (13.4, 15.8)], n, BASE, z0=low-1.2, z1=17.2, pier=1.7)
    s.windows([(z+.9, z+2.8) for z in (17.3, 20.7, 24.1, 27.5)], n, BRICK, z0=17.2, z1=30.8, pier=1.45, span=BRICK, mullion=CREAM, lit=.22, sill=CREAM)
    s.windows([(31.7, 33.9), (35.1, 38.1)], n, TERRA, z0=30.8, z1=40.4, pier=1.3, span=TERRA, mullion=BASE)
    s.band(16.9, 17.6, .35, CREAM); s.band(30.5, 31.2, .45, CREAM)
    for t in np.arange(1, n): s.block(t*s.L/n-.25, t*s.L/n+.25, 38.6, 40.3, .45, CREAM, faces='flrb')   # brackets
cornice(P, 40.2, .8, .9)
m.loft(P, 41.0, P, 41.9, TERRA); m.loft(inset(P, .4), 41.9, inset(P, .4), 41.0, TERRA); m.cap(P, 41.0, ROOFG)
m.box(-15, -9, -6, 3, 41, 44.5, TERRA, top=ROOFG)

# ---- the hexagonal shaft
H = [(-5.9, .3), (-2.0, -8.5), (7.4, -10.0), (13.6, -1.2), (9.5, 8.4), (.8, 9.6)]
C = np.mean(H, 0)
for a, b in zip(H, H[1:]+H[:1]):
    s = m.side(a, b)
    s.windows([(z+.8, z+2.7) for z in (41.2, 44.3, 47.7, 51.1, 54.5)]+[(58.6, 60.0), (60.7, 62.7)], 3, BRICK, z0=40.9, z1=64.2, pier=1.0, end=1.35, span=SPAN, mullion=CREAM, lit=.22)
    s.band(57.6, 58.4, .25, CREAM, t0=-.1, t1=s.L+.1)
    for t in (.45, s.L-.45): s.block(t-.4, t+.4, 40.9, 64.2, .16, TERRA, o0=-.05, faces='flr')
    for t in np.linspace(1.0, s.L-1.0, 5):   # the brackets under the great cornice
        s.block(t-.3, t+.3, 61.9, 64.3, .5, CREAM, faces='flrb'); s.block(t-.2, t+.2, 63.2, 64.3, 1.0, CREAM, o0=.45, faces='flrb')
cornice(H, 64.2, 1.3, 1.1)
T = [tuple(C+(np.array(p)-C)*.91) for p in H]
for a, b in zip(T, T[1:]+T[:1]):
    s = m.side(a, b); w = s.L/3
    for i in range(3):
        a0, tc = w*i, w*(i+.5)
        for x, y in ((a0, tc-.85), (tc+.85, a0+w)): s.panel(x, y, 65.3, 69.6, CREAM)
        s.panel(tc-.85, tc+.85, 65.3, 66.2, CREAM); s.arch_fill(tc, .85, 68.2, 69.6, CREAM, n=6); s.reveal(tc, .85, 66.2, 68.2, 0, -.35, TERRA, n=6)
        s.arched_glass(tc, .85, 66.2, 68.2, -.35, .25, n=6)
cornice(T, 69.6, .5, .6)
# ---- dome, dormers, ribs, cupola
prof = [(9.3, 70.2), (8.9, 71.6), (8.0, 73.2), (6.7, 74.7), (5.0, 76.1), (3.4, 77.3), (2.9, 77.9)]
m.revolve(C, prof, GREEN, METAL, seg=24)
for p in T:
    d = (np.array(p)-C)/np.linalg.norm(np.array(p)-C); side_ = np.array((-d[1], d[0]))*.22
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        a, b = C+d*(r0+.14), C+d*(r1+.14)
        m.quad((*(a-side_), z0), (*(a+side_), z0), (*(b+side_), z1), (*(b-side_), z1), RIB, METAL, out=(*d, .5))
for a, b in zip(T, T[1:]+T[:1]):   # a small dormer on each face of the dome
    mid = (np.array(a)+b)/2; d = (mid-C)/np.linalg.norm(mid-C); e = np.array((-d[1], d[0]))
    p0, p1 = C+d*8.9-e*1.0, C+d*8.9+e*1.0
    m.side(p0, p1).gablet(1.0, 2.0, 70.4, 72.2, 73.4, 0, 2.2, CREAM, GREEN)
m.revolve(C, [(3.4, 77.7), (3.4, 78.6), (2.0, 78.6)], CREAM, seg=16)
m.revolve(C, [(1.7, 78.6), (1.7, 82.0)], (60, 72, 80), GLASS, seg=8)
for k in range(8):
    t = k*np.pi/4+np.pi/8; p = C+2.55*np.array((np.cos(t), np.sin(t))); m.revolve(p, [(.26, 78.6), (.24, 81.9)], CREAM, seg=6)
m.revolve(C, [(1.7, 81.9), (3.1, 81.9), (3.3, 82.7), (2.6, 82.7)], CREAM, seg=16)
m.revolve(C, [(2.6, 82.7), (2.3, 83.9), (1.5, 84.8), (.5, 85.3), (.45, 85.5), (.1, 86.1)], GREEN, METAL, seg=16)

m.write('Sun Tower', 90, ['a1b57c90-9526-4942-b886-7f0d621d80fe', '19f8a850-03cc-356d-919f-add3e010f1ac', 'a02d2a29-5ba6-34e2-92b5-270ecba7305f', 'b749b4e2-a27a-35b1-b45b-d38eb5306292'])
