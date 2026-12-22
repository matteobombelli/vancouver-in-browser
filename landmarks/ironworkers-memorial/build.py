"""Ironworkers Memorial Second Narrows Crossing and, beside it, the rail lift bridge. usage: python landmarks/ironworkers-memorial/build.py
The scan shows nothing above the road deck but lamp posts, so the great cantilever truss hangs under it. The road deck is drawn here too
(landmark.json "decks" keeps pipeline/bridges off it). The rail deck is the generic step's."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]/'burrard-bridge'))
from kit import *

DECK = True
# the deck's centre line, fitted to the scan (mapped line shifted 5.8 m west at the south end, 8.6 m east at the north end)
A, B = np.array((498103, 5459874.)), np.array((498068, 5461197.)); n0 = np.array([-(B-A)[1], (B-A)[0]])/np.linalg.norm(B-A)
F = Frame(A+n0*5.8, B-n0*8.6)
Z = profile([(0, 49), (60, 50.9), (120, 53.9), (180, 56.9), (240, 59.8), (300, 61.9), (360, 62.2), (420, 60.9), (480, 58.1), (540, 55.1), (600, 52.1), (660, 49.1),
             (720, 46.1), (780, 43.1), (840, 40.1), (900, 37.1), (960, 34.1), (1020, 31.1), (1080, 28.1), (1140, 25), (1200, 22.1), (1260, 19.2), (1323, 16)])
STEELC, DARK, CONC, STONE, ROAD = (118, 138, 128), (88, 106, 98), (178, 173, 160), (150, 146, 136), (108, 108, 108)
ANCHOR0, PIER0, PIER1, ANCHOR1 = 33., 175., 508., 650.
def ring(s, t, z, ls, lt): return [(s-ls/2, t-lt/2, z), (s+ls/2, t-lt/2, z), (s+ls/2, t+lt/2, z), (s-ls/2, t+lt/2, z)]

# ---- cantilever truss: bottom chord dipping deep over the two main piers
depth = profile([(ANCHOR0, 11), (105, 18), (PIER0, 34), (250, 19), (295, 14), (388, 14), (433, 19), (PIER1, 34), (580, 20), (ANCHOR1, 12)])
S = list(np.r_[np.linspace(ANCHOR0, PIER0, 10)[:-1], np.linspace(PIER0, PIER1, 21)[:-1], np.linspace(PIER1, ANCHOR1, 10)])
top, bot = lambda s: Z(s)-2.0, lambda s: Z(s)-2.0-depth(s)
for t in (-10.0, 10.0):
    F.truss(S, t, top, bot, .8, STEELC, chord=1.5)
    for i, (a, b) in enumerate(zip(S[:-1], S[1:])):     # second diagonals where the truss is deep
        if depth((a+b)/2) > 20: F.strut((a, t, (top(a)+bot(a))/2), (b, t, (top(b)+bot(b))/2), .55, STEELC)
for i, s in enumerate(S):
    F.strut((s, -10, bot(s)), (s, 10, bot(s)), .6, DARK)
    if i % 2 == 0: F.strut((s, -10, bot(s)), (s, 10, top(s)), .45, DARK); F.strut((s, 10, bot(s)), (s, -10, top(s)), .45, DARK)
for a, b in zip(S[:-1], S[1:]): F.strut((a, -10, bot(a)), (b, 10, bot(b)), .4, DARK)

# ---- approach spans north of the cantilever: shallow deck trusses on tapered piers
piers = [725, 800, 875, 950, 1025, 1100, 1175, 1248]
for a, b in zip([ANCHOR1]+piers[:-1], piers):
    P = list(np.linspace(a, b, 7))
    for t in (-10.0, 10.0): F.truss(P, t, top, lambda s: Z(s)-8.5, .45, STEELC, chord=.8)
def pier(s, head, ls, lt):
    g = min(ground(*F.map((s, t, 0))[:2]) for t in (-10, 10)); low = -5 if g < 1.5 else g-1
    for t in (-9.5, 9.5): F.loft(ring(s, t, low, ls*1.3, lt*1.3), ring(s, t, head-1.6, ls, lt), CONC, caps=(False, False))
    F.box(s-ls*.55, s+ls*.55, -12.5, 12.5, head-1.6, head, CONC, caps=(True, True))
    F.box(s-ls*.3, s+ls*.3, -9.5, 9.5, max(g, 0)+(head-max(g, 0))*.5, max(g, 0)+(head-max(g, 0))*.5+2, CONC, caps=(True, True))
for s in piers: pier(s, Z(s)-8.5, 3.4, 4.0)
for s, ls in ((ANCHOR0, 5), (PIER0, 9), (PIER1, 9), (ANCHOR1, 5.5)): pier(s, bot(s), ls, ls)
for s in (PIER0, PIER1, ANCHOR1):   # pointed footings in the water
    hexa = lambda z, hs, ht: [(s-hs, -ht+6, z), (s, -ht, z), (s+hs, -ht+6, z), (s+hs, ht-6, z), (s, ht, z), (s-hs, ht-6, z)]
    F.loft(hexa(-5, 9, 19), hexa(7.5 if s != PIER0 else 11, 8, 18), STONE, top=CONC)

# ---- road deck, fascia, parapets, median, lamps
if DECK:
    R = np.linspace(0, F.L, 67)
    for p, q in zip(R[:-1], R[1:]):
        P = lambda t, o=0: (p, t, Z(p)+o); Q = lambda t, o=0: (q, t, Z(q)+o)
        F.quad(P(-13.3, -.1), Q(-13.3, -.1), Q(13.3, -.1), P(13.3, -.1), ROAD)
        for t in (-10.6, -.9, .9, 10.6):
            col = (214, 170, 44) if abs(t) < 2 else (222, 222, 216); F.quad(P(t-.08, -.06), Q(t-.08, -.06), Q(t+.08, -.06), P(t+.08, -.06), col)
        for side in (-1, 1):
            e = side*13.5
            F.quad(*[P(e, -1.6), Q(e, -1.6), Q(e, .95), P(e, .95)][::-side], DARK)
            F.quad(*[P(e-side*.4, -.1), Q(e-side*.4, -.1), Q(e-side*.4, .95), P(e-side*.4, .95)][::side], CONC)
            F.quad(*[P(e-side*.4, .95), Q(e-side*.4, .95), Q(e, .95), P(e, .95)][::-side], CONC)
        for side in (-1, 1):   # median barrier
            F.quad(*[P(side*.25, -.1), Q(side*.25, -.1), Q(side*.25, .8), P(side*.25, .8)][::-side], CONC)
        F.quad(P(-.25, .8), Q(-.25, .8), Q(.25, .8), P(.25, .8), CONC)
        F.quad(P(13.5, -1.6), Q(13.5, -1.6), Q(-13.5, -1.6), P(-13.5, -1.6), DARK)
    for s in np.arange(40., F.L-20, 45):
        for t in (-13.1, 13.1):
            F.strut((s, t, Z(s)), (s, t, Z(s)+8), .3, DARK); F.strut((s, t, Z(s)+8), (s, t*.86, Z(s)+8.4), .26, DARK)
            F.box(s-.45, s+.45, t*.86-.3, t*.86+.3, Z(s)+8.15, Z(s)+8.45, (240, 220, 170), LAMP, caps=(True, True))
print('in lanes:', intrusions(F, Z, 10.5))

# ---- the rail lift bridge: two lift towers, the lift span down on them, through trusses either side (track deck is the generic one)
G = Frame((498214, 5460003), (498233, 5460665))
RZ = profile([(0, 16), (150, 15.6), (300, 15), (450, 14), (662, 13)])
RAILC, RCONC = (84, 92, 96), (166, 162, 150)
def through(a, b, panels, top, t, w):
    """A through truss with sloped end posts."""
    P = list(np.linspace(a, b, panels+1)); T = lambda s: RZ(s)-1.2 if s in (P[0], P[-1]) else RZ(s)+top(s)
    for x in (-t, t): G.truss(P, x, T, lambda s: RZ(s)-1.2, w, RAILC, chord=w*1.6)
    for s in P[1:-1]:
        G.strut((s, -t, T(s)), (s, t, T(s)), w, RAILC)
    for i, (p, q) in enumerate(zip(P[1:-2], P[2:-1])): G.strut((p, -t if i % 2 else t, T(p)), (q, t if i % 2 else -t, T(q)), w*.8, RAILC)
through(60, 128, 8, lambda s: 11.5, 5.2, .5)
through(143, 288, 14, lambda s: 13+8*(1-((s-215.5)/72.5)**2), 5.2, .6)      # the lift span, down
through(302, 367, 8, lambda s: 11.5, 5.2, .5)
for a, b in ((367, 443), (443, 519), (519, 595), (595, 662)): through(a, b, 8, lambda s: 10, 3.2, .42)
for c in (135.5, 295.0):   # lift towers: four raking legs, braced, a machinery deck with the sheaves on top
    d = RZ(c); H = [d-2, d+12, d+25, d+38, d+48, 71.0]
    hs = profile([(H[0], 8.0), (H[2], 6.0), (71, 4.2)]); ht = 6.0
    for a, b in zip(H[:-1], H[1:]):
        for t in (-ht, ht):
            for e in (-1, 1): G.strut((c+e*hs(a), t, a), (c+e*hs(b), t, b), .9, RAILC)
            G.strut((c-hs(a), t, a), (c+hs(b), t, b), .42, RAILC); G.strut((c+hs(a), t, a), (c-hs(b), t, b), .42, RAILC)
            G.strut((c-hs(b), t, b), (c+hs(b), t, b), .5, RAILC)
        for e in (-1, 1):
            G.strut((c+e*hs(b), -ht, b), (c+e*hs(b), ht, b), .5, RAILC)
            if a > d+10: G.strut((c+e*hs(a), -ht, a), (c+e*hs(b), ht, b), .35, RAILC); G.strut((c+e*hs(a), ht, a), (c+e*hs(b), -ht, b), .35, RAILC)
    G.box(c-5.4, c+5.4, -ht-.6, ht+.6, 71, 72.2, RAILC, STEEL, caps=(True, True))
    for t in (-4.2, 4.2):   # sheave wheels
        oct_ = [(c+1.2*np.cos(k*np.pi/4), 73.3+1.2*np.sin(k*np.pi/4)) for k in range(8)]
        for (s0, z0), (s1, z1) in zip(oct_, oct_[1:]+oct_[:1]): G.strut((s0, t, z0), (s1, t, z1), .55, RAILC)
for s in (60, 128, 143, 288, 302, 367, 443, 519, 595):
    g = ground(*G.map((s, 0, 0))[:2]); low = -5 if g < 1.5 else g-1; w = 6.6 if s <= 367 else 4.4
    G.loft(ring(s, 0, low, 4.6, w*2+1.4), ring(s, 0, RZ(s)-3.6, 3.4, w*2), RCONC, top=CONC, caps=(False, True))
    G.box(s-1.4, s+1.4, -w*.8, w*.8, RZ(s)-3.6, RZ(s)-1.4, RCONC)
print('rail in lane:', intrusions(G, RZ, 2.6))

write('ironworkers-memorial', 498150, 5460450, 1400)
