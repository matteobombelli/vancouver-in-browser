"""Dominion Building (207 West Hastings): red brick and yellow terracotta on a wedge lot, curved mansard roof with dormers. usage: python landmarks/dominion-building/build.py
Local frame: u north-east, v north-west; Hastings Street is the -u face, Cambie Street the diagonal. Heights measured from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'marine-building'))
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT, GLASSC

m = Model('dominion-building', 492024.19, 5458919.29, 45.0)
BRICK, DARK, TERRA, TRIM, STONE, ROOF, RIB = (152, 68, 50), (128, 58, 44), (208, 172, 116), (226, 200, 150), (150, 136, 116), (120, 62, 50), (168, 96, 76)
P = [(-18.1, -21.8), (-15.2, -24.0), (12.0, -8.7), (11.0, 5.8), (2.8, 5.7), (2.7, 2.2), (-7.3, 2.1), (-7.3, 5.5), (-17.8, 5.3)]
FRONTS = (8, 0, 1)   # Hastings, the cut corner, Cambie
floors = [(z+.75, z+2.65) for z in 21.5+3.22*np.arange(7)]
for i, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
    s = m.side(a, b); front = i in FRONTS; n = max(1, round(s.L/(3.3 if front else 3.9)))
    if s.L < 4:   # the cut corner and the notch
        if front: s.windows([(s.ground(s.L/2)+.6, s.ground(s.L/2)+3.9), (17.6, 20.3)], 1, TERRA, z0=8.5, z1=21.5, pier=.7); s.band(21.2, 22.0, .35, TRIM, t0=-.1, t1=s.L+.1); s.band(46.8, 47.3, .8, TRIM, t0=-.1, t1=s.L+.1); s.band(50.0, 50.7, .65, TRIM, t0=-.1, t1=s.L+.1)
        s.windows(floors, 1, BRICK, z0=21.5 if front else 8.5, z1=44.2, pier=.7)
        s.windows([(44.6, 46.4), (47.8, 49.7)], 1, TERRA, z0=44.2, z1=50.3, pier=.7); continue
    if front:
        g = [s.ground(t) for t in np.linspace(.2, s.L-.2, 7)]; base = float(np.median(g))
        door = n-2 if i == 8 else -1
        # shopfronts: stone piers, wide glass, a fascia, then the first floor
        w = (s.L-.8)/n
        k = max(1, round(n/3)); base = max(g)   # floors above are level; each few bays of shopfront sit on their own bit of pavement
        for j in range(k):
            t0, t1 = s.L*j/k, s.L*(j+1)/k; gs = [s.ground(t) for t in np.linspace(t0+.1, t1-.1, 4)]
            s.windows([(max(gs)+.25, base+3.9)], n//k if j else n-(k-1)*(n//k), STONE, t0, t1, z0=min(gs)-1.2, z1=base+4.9, pier=.8, depth=.5, lit=.6, mullion=(40, 34, 30), pierc=STONE)
        s.block(.05, s.L-.05, base+3.95, base+4.75, .16, (58, 44, 36))
        s.windows([(min(base+5.6, 18.6), 20.3)], n, TERRA, z0=base+4.9, z1=21.5, pier=1.0, mullion=TRIM, lit=.3)
        if door >= 0:   # the Hastings entrance: an arched terracotta porch
            tc = .4+w*(door+.5); zf = s.ground(tc)
            s.panel(tc-1.5, tc+1.5, zf-.4, zf+4.9, TERRA, .02)
            s.arched_glass(tc, 1.0, zf, zf+3.2, .05, .9, n=8); s.door(tc, 1.8, zf, 2.7, .06)
            s.ring(tc, 1.0, zf+3.2, .45, .25, TRIM, n=10)
            for t in (tc-1.55, tc+1.55): m.revolve(s.at(t, .3, 0)[:2], [(.22, zf-.2), (.2, zf+3.2)], TRIM, seg=8); s.block(t-.3, t+.3, zf+3.2, zf+3.6, .55, TRIM, faces='flrtb')
            s.block(tc-2.0, tc+2.0, zf+4.7, zf+5.2, .55, TRIM, faces='flrtb')
    else: s.panel(0, s.L, 8.5, 21.5, BRICK)
    s.windows(floors, n, BRICK, z0=21.5, z1=44.2, pier=1.35 if front else 2.2, end=1.5 if front else 1.8, span=BRICK, mullion=TRIM if front else None, lit=.2, sill=TERRA if front else None)
    w = (s.L-2*(1.5 if front else 1.8)+(1.35 if front else 2.2))/n
    if front:
        for t in (0, s.L-.75):   # terracotta quoins up the corners
            for z in np.arange(22.0, 43.5, 1.1): s.block(t+.02, t+.73, z, z+.55, .07, TERRA, faces='flrtb')
    # the eighth floor and the attic, all terracotta
    s.windows([(44.7, 46.5)], n, TERRA, z0=44.2, z1=47.0, pier=1.2, mullion=TRIM)
    s.windows([(47.9, 49.7)], n*2 if front else n, TERRA, z0=47.0, z1=50.3, pier=.75, end=1.0)
    s.band(21.2, 22.0, .35, TRIM, t0=-.1, t1=s.L+.1); s.band(43.9, 44.4, .25, TRIM, t0=-.05, t1=s.L+.05)
    if front:
        s.band(46.8, 47.3, .8, TRIM, t0=-.3, t1=s.L+.3); s.band(50.0, 50.7, .65, TRIM, t0=-.2, t1=s.L+.2)
        for t in np.linspace(.6, s.L-.6, n*2+1): s.block(t-.18, t+.18, 46.2, 46.85, .65, TERRA, faces='flrb')
    else: s.band(46.8, 47.3, .2, TRIM); s.band(50.0, 50.5, .2, TRIM)

# ---- the curved mansard
R = [(-18.0, -18.6), (-12.6, -22.4), (11.9, -8.6), (11.0, 3.8), (-17.8, 3.8)]
m.cap(P, 50.3, (110, 100, 92))
rings = [(.1, 50.4), (.25, 52.2), (.65, 54.2), (1.4, 56.0), (2.5, 57.4), (3.6, 58.1)]
for (d0, z0), (d1, z1) in zip(rings, rings[1:]): m.loft(inset(R, d0), z0, inset(R, d1), z1, ROOF, METAL)
top = inset(R, 3.6); m.prism(top, 58.1, 58.6, RIB, METAL, top=(96, 84, 78))
for k in range(len(R)):   # rolls on the roof's corners
    pts = [(np.array(inset(R, d-.12)[k]), z) for d, z in rings]
    out = pts[0][0]-np.mean(R, 0); out /= np.linalg.norm(out); e = np.array((-out[1], out[0]))*.2
    for (a, za), (b, zb) in zip(pts, pts[1:]): m.quad((*(a-e), za), (*(a+e), za), (*(b+e), zb), (*(b-e), zb), RIB, METAL, out=(*out, .6))
for a, b in ((R[4], R[0]), (R[1], R[2]), (R[2], R[3]), (R[3], R[4])):
    s = m.side(a, b); n = max(2, round(s.L/5.0))
    for k in range(n):
        t = s.L*(k+.5)/n
        big = abs(k-(n-1)/2) < .6
        s.gablet(t, 2.6 if big else 1.7, 50.7, 53.6 if big else 52.9, 55.0 if big else 53.9, -.25, 2.4, TRIM, RIB, lit=.3)
m.box(-13.5, -3.5, -10, -2.5, 58.0, 61.4, (120, 104, 92), top=(110, 104, 96))
for u, v in ((-15, 1), (6, -3)): m.box(u, u+1.4, v-.6, v+.6, 55, 60.2, BRICK, top=TRIM)

# ---- the low wing behind, on Cambie Street
A = [(12.0, -8.7), (19.0, -4.7), (18.8, 20.4), (10.9, 19.8), (11.0, 5.8)]
for i, (a, b) in enumerate(zip(A[:4], A[1:])):
    s = m.side(a, b); n = max(1, round(s.L/3.6)); g = [s.ground(t) for t in np.linspace(.2, s.L-.2, 5)]; base = float(np.median(g))
    s.windows([(base+.5, base+3.6), (base+4.8, base+6.9), (17.6, 19.7)], n, STONE if i < 1 else BRICK, z0=min(g)-1.2, z1=21.0, pier=1.2, depth=.3)
    s.band(20.6, 21.4, .25, TRIM, t0=0, t1=s.L)
m.cap(A, 21.0, (110, 104, 96))

m.write('Dominion Building', 70, ['387992c6-f643-4d91-a4e1-bf167a9f7dfb', '0a0ac970-893b-364a-a3ac-ca16b6c7a8ca', '82397f14-69fe-32cf-9ecd-77c1f2ebd453', 'd11062bd-70c0-38ad-a044-c1e3e35a7dc3'])
