"""Burrard Bridge: the two Art Deco towers with galleries over the road, the steel trusses, stone piers, balustrades, lamps and end braziers.
The deck itself is the generic bridges step's. usage: python landmarks/burrard-bridge/build.py. Heights and stations from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from kit import *

F = Frame((489537, 5457841), (490314, 5458222))   # the mapped centreline, s = 0 at the Kitsilano end
Z = profile([(0, 16.3), (50, 17.3), (100, 18.8), (150, 20.3), (200, 21.8), (250, 23.3), (300, 24.8), (350, 26.3), (400, 27.8), (450, 29.3), (500, 30.8),
             (550, 32.0), (573, 32.6), (600, 31.9), (650, 30.7), (700, 29.2), (750, 27.7), (800, 26.2), (865, 24.3)])   # road surface
STONE, DARKSTONE, TRIM, SHADE, GLAZE = (190, 181, 160), (146, 137, 120), (212, 204, 184), (112, 105, 92), (40, 46, 52)
STEELC, RAILC, IRON = (86, 100, 96), (196, 188, 170), (62, 66, 64)
TOWERS = (524.5, 621.)

def arch(s0, s1, t0, t1, spring, crown, top, col, seg=10):
    """Wall across the bridge from t0 to t1 with an elliptical arch opening under it."""
    T = np.linspace(t0, t1, seg+1); u = (2*T-(t0+t1))/(t1-t0); H = spring+(crown-spring)*np.sqrt(np.maximum(1-u*u, 0))
    for a, b, ha, hb in zip(T[:-1], T[1:], H[:-1], H[1:]):
        F.quad((s0, b, hb), (s0, a, ha), (s0, a, top), (s0, b, top), col); F.quad((s1, a, ha), (s1, b, hb), (s1, b, top), (s1, a, top), col)
        F.quad((s0, a, ha), (s0, b, hb), (s1, b, hb), (s1, a, ha), SHADE)

for c in TOWERS:
    d = Z(c)
    for side in (-1, 1):
        tb = lambda s0, s1, t0, t1, z0, z1, col, **k: F.box(c+s0, c+s1, *sorted((side*t0, side*t1)), z0, z1, col, **k)
        tb(-5.2, 5.2, 11.6, 16.2, 6, d-8, STONE)                                   # shaft under the deck, stepping in as it rises
        tb(-4.8, 4.8, 12.0, 15.8, d-8, d-.6, STONE, top=TRIM)
        tb(-4.4, 4.4, 12.9, 15.5, d-.6, 43.8, STONE)                               # pylon beside the road
        tb(-4.7, 4.7, 12.8, 15.8, d+1.1, d+1.7, TRIM, caps=(True, True))
        tb(-3.7, 3.7, 12.9, 15.2, 43.8, 45.6, STONE, top=TRIM)                     # stepped crown
        tb(-2.4, 2.4, 13.2, 14.8, 45.6, 46.8, TRIM)
        for off in (-3.0, 0, 3.0):                                                 # flutes on the outer face
            tb(off-.45, off+.45, 15.5, 15.85, d+1.7, 44.6, TRIM)
        for off in (-1.5, 1.5):                                                    # tall slits
            tb(off-.3, off+.3, 15.5, 15.56, d+3, d+10, GLAZE, mat=GLASS)
            tb(off-.3, off+.3, 15.8, 15.86, 12, d-11, GLAZE, mat=GLASS)
        for end in (-1, 1):                                                        # fins and slits on the two road faces
            for t in (13.4, 14.9): tb(min(end*4.4, end*4.65), max(end*4.4, end*4.65), t-.22, t+.22, d+1.7, 44.2, TRIM)
            tb(min(end*4.4, end*4.47), max(end*4.4, end*4.47), 13.9, 14.4, d+3, d+10, GLAZE, mat=GLASS)
        # corner haunch under the gallery, outside the traffic lanes
        t0, t1 = side*12.9, side*9.9
        for end in (-1, 1):
            a, b, e = (c+end*3.1, t0, d+4.2), (c+end*3.1, t1, d+6.3), (c+end*3.1, t0, d+6.3)
            F.add([[a, b, e] if (end*side > 0) else [a, e, b]], STONE)
        F.quad(*[(c+s, t, z) for s, t, z in ([(-3.1, t0, d+4.2), (-3.1, t1, d+6.3), (3.1, t1, d+6.3), (3.1, t0, d+4.2)][::1 if side > 0 else -1])], SHADE)
    # gallery over the road
    g0 = d+6.3
    F.box(c-3.1, c+3.1, -12.9, 12.9, g0, 43.4, STONE, caps=(True, False))
    F.box(c-3.6, c+3.6, -13.0, 13.0, g0, g0+.6, TRIM, caps=(True, True))
    F.box(c-3.7, c+3.7, -13.0, 13.0, 43.4, 44.2, TRIM, caps=(True, True))
    F.box(c-3.2, c+3.2, -13.0, 13.0, 44.2, 45.0, STONE, top=DARKSTONE)
    for side in (-1, 1): F.box(c-3.6, c+3.6, *sorted((side*9.2, side*12.9)), 45.0, 46.3, STONE, top=TRIM)
    F.box(c-3.4, c+3.4, -3.0, 3.0, 45.0, 45.8, TRIM)
    for end in (-1, 1):
        face = lambda o0, o1, t0, t1, z0, z1, col, mat=CONCRETE: F.box(*sorted((c+end*o0, c+end*o1)), t0, t1, z0, z1, col, mat)
        for t in np.arange(-10.5, 10.6, 2.1): face(3.1, 3.16, t-.55, t+.55, g0+1.3, 42.3, GLAZE, GLASS)
        for t in np.arange(-11.55, 11.6, 2.1): face(3.1, 3.4, t-.22, t+.22, g0+.6, 43.4, TRIM)
        face(3.1, 3.45, -12.9, 12.9, 42.5, 42.9, TRIM)
    # between the pylons under the road: a tall arch
    arch(c-3.2, c+3.2, -12, 12, 14, d-7, d-1.6, STONE)
    # stone pier in the water with pointed ends
    ring = lambda z, hs, ht: [(c-hs, -ht+4, z), (c, -ht, z), (c+hs, -ht+4, z), (c+hs, ht-4, z), (c, ht, z), (c-hs, ht-4, z)]
    F.loft(ring(-5, 8.4, 24), ring(3, 8.0, 23.4), DARKSTONE, top=STONE)
    F.loft(ring(3, 6.6, 20), ring(6.6, 6.2, 19.4), STONE, top=TRIM)

# ---- central through truss: top chord as the scan measured it, a shallow chord under the road
a, b = 529.0, 616.6; S = np.linspace(a, b, 11)
top = profile([(529, 31.9), (537, 39.7), (546, 43), (555, 45), (564, 45.8), (582, 45.8), (591, 45), (600, 43), (609, 39.7), (616.6, 32.1)])
low = lambda s: Z(s)-5.8
for t in (-11.0, 11.0):
    F.truss(list(S), t, top, lambda s: Z(s)-.2, .42, STEELC, chord=.75)
    F.truss(list(S), t, lambda s: Z(s)-1.3, low, .42, STEELC, chord=.7)
for s in S[1:-1]:
    F.strut((s, -11, top(s)), (s, 11, top(s)), .4, STEELC); F.strut((s, -11, low(s)), (s, 11, low(s)), .4, STEELC)
    z = max(top(s)-3.0, Z(s)+6.2)                                        # sway frame, well over the traffic
    if top(s)-Z(s) > 9:
        F.strut((s, -11, z), (s, 11, z), .3, STEELC); F.strut((s, -11, z), (s, 0, top(s)), .25, STEELC); F.strut((s, 11, z), (s, 0, top(s)), .25, STEELC)
for i, (p, q) in enumerate(zip(S[1:-2], S[2:-1])): F.strut((p, -11 if i % 2 else 11, top(p)), (q, 11 if i % 2 else -11, top(q)), .25, STEELC)
for side in (-1, 1):   # the deck is wider through this span than the generic one
    for p, q in zip(S[:-1], S[1:]):
        t0, t1 = sorted((side*11.7, side*13.2)); F.quad((p, t0, Z(p)+.12), (q, t0, Z(q)+.12), (q, t1, Z(q)+.12), (p, t1, Z(p)+.12), (168, 165, 156))
        F.quad(*[(x, side*13.2, h) for x, h in ([(p, Z(p)-1.4), (q, Z(q)-1.4), (q, Z(q)+.12), (p, Z(p)+.12)][::-side])], STONE)

# ---- deck trusses flanking it, on stone piers
for s0, s1 in [(372, 448), (448, 520), (626, 698), (698, 773)]:
    S = list(np.linspace(s0, s1, 9))
    for t in (-10.6, 10.6): F.truss(S, t, lambda s: Z(s)-1.3, lambda s: Z(s)-7.4, .45, STEELC, chord=.7)
    for s in S[::2]: F.strut((s, -10.6, Z(s)-7.4), (s, 10.6, Z(s)-7.4), .35, STEELC); F.strut((s, -10.6, Z(s)-7.4), (s, 10.6, Z(s)-1.3), .3, STEELC)
for s in (372, 448, 698, 773):
    d = Z(s); g = min(ground(*F.map((s, t, 0))[:2]) for t in (-9, 9)); foot = min(g, 0)-4 if g < 1.5 else g-.5
    for side in (-1, 1):
        r = lambda z, hs, t0, t1: [(s-hs, min(side*t0, side*t1), z), (s+hs, min(side*t0, side*t1), z), (s+hs, max(side*t0, side*t1), z), (s-hs, max(side*t0, side*t1), z)]
        F.loft(r(foot, 3.0, 6.2, 12.8), r(d-7.6, 2.2, 7.4, 11.8), STONE, top=TRIM)
    F.box(s-1.9, s+1.9, -11.8, 11.8, d-9, d-7.4, TRIM, caps=(True, True))
    arch(s-1.2, s+1.2, -7.6, 7.6, max(g, 0)+4, max(g, 0)+9, d-9, STONE, 8)
    if g < 1.5: F.box(s-4.6, s+4.6, -15, 15, -4, 3, DARKSTONE, top=STONE)

# ---- balustrade, lamps
for side in (-1, 1):
    ss = np.arange(2., 864, 2.4); out = lambda s: 13.15 if 529 < s < 616.6 else 11.95
    for s in ss:
        if any(abs(s-c) < 4.6 for c in TOWERS): continue
        t = side*out(s); F.box(s-.3, s+.3, t-.16, t+.16, Z(s)+.05, Z(s)+1.15, RAILC, caps=(False, False))
    R = np.arange(0., 866, 12)
    for p, q in zip(R[:-1], np.minimum(R[1:], 865)):
        t = side*out((p+q)/2); F.strut((p, t, Z(p)+1.3), (q, t, Z(q)+1.3), .42, TRIM, CONCRETE)
    for s in np.arange(45., 850, 30):
        if any(abs(s-c) < 12 for c in TOWERS): continue
        t = side*out(s); d = Z(s)
        F.box(s-.35, s+.35, t-.35, t+.35, d, d+2.0, STONE); F.strut((s, t, d+2), (s, t, d+4.6), .26, IRON)
        F.box(s-.34, s+.34, t-.34, t+.34, d+4.6, d+5.3, (240, 220, 170), LAMP, caps=(True, True))

# ---- end pylons carrying the braziers
def octagon(s, t, z, r): return [(s+r*np.cos(k*np.pi/4+np.pi/8), t+r*np.sin(k*np.pi/4+np.pi/8), z) for k in range(8)]
for s in (22, 846):
    for side in (-1, 1):
        t = side*13.7; d = Z(s); g = ground(*F.map((s, t, 0))[:2])-.6
        F.box(s-1.7, s+1.7, t-1.5, t+1.5, g, d+2.2, STONE, top=TRIM)
        F.box(s-1.2, s+1.2, t-1.1, t+1.1, d+2.2, d+6.0, STONE, top=TRIM)
        for off in (-.6, .6): F.box(s+off-.2, s+off+.2, t-1.25, t+1.25, d+2.2, d+6.3, TRIM)
        F.loft(octagon(s, t, d+6.3, .5), octagon(s, t, d+7.3, 1.35), IRON, STEEL, caps=(True, True))     # the bowl
        F.loft(octagon(s, t, d+7.3, 1.05), octagon(s, t, d+8.5, .15), (255, 170, 80), LAMP, caps=(False, True))

print('in lanes:', intrusions(F, Z, 9.6))
# the mapped "buildings" at the towers (the generic buildings step would fill the road under the galleries)
write('burrard-bridge', 489926, 5458032, 900, ['7d18d52b-d17c-47f5-aa9a-b9c22289bc55', '5bb7104f-3697-4bd1-aac7-b2bcb020548a'])
