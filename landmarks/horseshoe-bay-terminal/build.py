"""Horseshoe Bay ferry terminal: the large double-ended car ferry at berth 3 and the small one at berth 2 as the 2022 scan caught them, the lift gantries over the ramps, the wing walls that catch the bows and the covered gangways.
Sizes, decks, bridges, funnel and gantries are read off the scan; paint, windows, boats and rails are drawn from knowledge, without any name or badge. Piers, ramp decks and the walkway over the lanes are the pipeline's.
usage: python landmarks/horseshoe-bay-terminal/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes')); from shapes import *; import kit
WHITE, BLUE, DECK, DARK, GLASS, RAIL, ORANGE, GREY, TIMBER, STEEL = (238, 240, 240), (28, 62, 112), (112, 126, 122), (46, 50, 54), (52, 66, 76), (214, 218, 218), (206, 92, 40), (150, 154, 156), (98, 82, 66), (128, 134, 138)
m = Mesh(('painted', .6, .05, None), ('steel', .6, .2, None), ('glass', .1, .4, None), ('wood', .95, 0, None), ('lamp', .5, 0, (1.5, 1.35, 1.0)))
def body(F, f, z0, z1, u0, u1, col, step=4., top=None, w=lambda b: b, g=None):
    """Walls between two heights along the outline +-f(u) from u0 to u1 (g: the outline at the foot, if another), with a deck on top."""
    S = np.linspace(u0, u1, max(2, int(np.ceil((u1-u0)/step))+1)); g = g or f
    for a, b in zip(S[:-1], S[1:]):
        for q in (-1, 1): m.quad(F.at(a, q*g(a), z0), F.at(b, q*g(b), z0), F.at(b, q*f(b), z1), F.at(a, q*f(a), z1), col, 'painted', (*(F.v*q+F.u*q*0), .0))
        if top: m.quad(F.at(a, -f(a), z1), F.at(b, -f(b), z1), F.at(b, f(b), z1), F.at(a, f(a), z1), top, 'painted', UP)
    for s, q in ((u0, -1), (u1, 1)): m.quad(F.at(s, -g(s), z0), F.at(s, g(s), z0), F.at(s, f(s), z1), F.at(s, -f(s), z1), col, 'painted', (*(F.u*q), 0))
def windows(F, f, z0, z1, u0, u1, pitch=2.6, share=.62, col=GLASS, mat='glass'):
    for u in np.arange(u0+pitch/2, u1-pitch/2+.01, pitch):
        for q in (-1, 1): a, b = u-pitch*share/2, u+pitch*share/2; m.quad(F.at(a, q*(f(a)+.05), z0), F.at(b, q*(f(b)+.05), z0), F.at(b, q*(f(b)+.05), z1), F.at(a, q*(f(a)+.05), z1), col, mat, (*(F.v*q), 0))
def rail(F, f, z, u0, u1, step=4.):
    S = np.linspace(u0, u1, int((u1-u0)/step)+1)
    for a, b in zip(S[:-1], S[1:]):
        for q in (-1, 1): m.tube(F.at(a, q*f(a), z+1.05), F.at(b, q*f(b), z+1.05), .04, .04, RAIL, 'steel', 3); m.tube(F.at(a, q*f(a), z+.55), F.at(b, q*f(b), z+.55), .03, .03, RAIL, 'steel', 3); m.tube(F.at(a, q*f(a), z), F.at(a, q*f(a), z+1.05), .035, .035, RAIL, 'steel', 3)
def wheelhouse(F, u0, u1, half, z0, z1, q):
    """A bridge that looks along q: slanted windows in front, wings to the sides."""
    F.box(u0, u1, -half, half, z0, z1, WHITE, 'painted', topcol=DECK); a = u1 if q > 0 else u0; e = a+q*.06
    for v0, v1 in zip(np.linspace(-half+.3, half-.3, 9)[:-1], np.linspace(-half+.3, half-.3, 9)[1:]): m.quad(F.at(e, v0+.12, z1-1.5), F.at(e, v1-.12, z1-1.5), F.at(e, v1-.12, z1-.45), F.at(e, v0+.12, z1-.45), GLASS, 'glass', (*(F.u*q), 0))
    windows(F, lambda u: half, z1-1.5, z1-.45, u0+.3, u1-.3, 1.7, .8); F.box(u0-.3, u1+.3, -half-.4, half+.4, z1, z1+.18, WHITE, 'painted', True)
# ---- the big ship: 139 by 27 metres, the same at both ends
A = Frame(m, 480341.2, 5469384.6, 11.32); T = [(0, 13.4), (36, 13.4), (44, 12.4), (48, 11.3), (52, 10.3), (56, 9.), (60, 7.1), (64, 4.9), (67, 3.3), (69.5, 2.4)]; f = lambda u: float(np.interp(abs(u), *zip(*T))); slim = lambda u: f(u)*(.96 if abs(u) < 50 else .8)
body(A, f, 1.1, 7.5, -69.5, 69.5, WHITE, 3.4, DECK, g=lambda u: f(u)*(.985 if abs(u) < 50 else .9)); body(A, lambda u: f(u)*(.985 if abs(u) < 50 else .9), -1.5, 1.1, -69.5, 69.5, BLUE, 3.4, g=slim)
S = np.linspace(-66, 66, 40)
for a, b in zip(S[:-1], S[1:]):
    for q in (-1, 1): m.quad(A.at(a, q*(f(a)+.04), 6.9), A.at(b, q*(f(b)+.04), 6.9), A.at(b, q*(f(b)+.04), 7.35), A.at(a, q*(f(a)+.04), 7.35), BLUE, 'painted', (*(A.v*q), 0))
windows(A, f, 3.9, 5.7, -46, 46, 5.2, .62, DARK, 'painted')                                               # openings along the car deck
for s in (-1, 1):                                                                                         # the ends: a well with doors at car-deck height between two raised sides
    u0, u1 = sorted((s*47, s*57.5)); S = np.linspace(u0, u1, 4)
    for a, b in zip(S[:-1], S[1:]):
        for q in (-1, 1):
            i = 4.1; o = (f(a), f(b)); m.quad(A.at(a, q*i, 10.2), A.at(b, q*i, 10.2), A.at(b, q*o[1], 10.2), A.at(a, q*o[0], 10.2), DECK, 'painted', UP); m.quad(A.at(a, q*o[0], 7.5), A.at(b, q*o[1], 7.5), A.at(b, q*o[1], 10.2), A.at(a, q*o[0], 10.2), WHITE, 'painted', (*(A.v*q), 0)); m.quad(A.at(a, q*i, 7.5), A.at(b, q*i, 7.5), A.at(b, q*i, 10.2), A.at(a, q*i, 10.2), WHITE, 'painted', (*(-A.v*q), 0))
            m.tube(A.at(a, q*(o[0]-.1), 11.2), A.at(b, q*(o[1]-.1), 11.2), .04, .04, RAIL, 'steel', 3); m.tube(A.at(a, q*(o[0]-.1), 10.2), A.at(a, q*(o[0]-.1), 11.2), .04, .04, RAIL, 'steel', 3)
    e = s*57.5; [m.quad(A.at(e, q*4.1, 7.5), A.at(e, q*f(e), 7.5), A.at(e, q*f(e), 10.2), A.at(e, q*4.1, 10.2), WHITE, 'painted', (*(A.u*s), 0)) for q in (-1, 1)]; m.quad(A.at(s*47.02, -4.1, 7.5), A.at(s*47.02, 4.1, 7.5), A.at(s*47.02, 4.1, 10.2), A.at(s*47.02, -4.1, 10.2), DARK, 'painted', (*(A.u*s), 0))
    for a, b in zip((57.5, 61, 64.5, 67.5), (61, 64.5, 67.5, 69.5)):
        for q in (-1, 1): p = lambda u, z: A.at(s*u, q*f(u), z); m.quad(p(a, 7.5), p(b, 7.5), p(b, 8.6), p(a, 8.6), WHITE, 'painted', (*(A.v*q), 0)); m.quad(p(a, 7.5), p(b, 7.5), p(b, 8.6), p(a, 8.6), WHITE, 'painted', (*(-A.v*q), 0))
body(A, f, 7.5, 10.4, -47, 47, WHITE, 4.7, DECK); windows(A, f, 8.3, 9.5, -45, 45, 2.5); g = lambda u: f(u)-.5; body(A, g, 10.4, 13.05, -46, 46, WHITE, 4.6, DECK); windows(A, g, 11.1, 12.3, -44, 44, 2.5)
for u0, u1 in ((-47, -20), (-10, 9), (20, 47)): A.box(u0, u1, -7.4, 7.4, 13.05, 15.6, WHITE, 'painted', topcol=DECK); windows(A, lambda u: 7.4, 13.8, 14.9, u0+1, u1-1, 2.6)
for s in (-1, 1):
    u0, u1 = sorted((s*39, s*47.6)); wheelhouse(A, u0, u1, 7.4, 15.6, 17.3, s); m.tube(A.at(s*39.5, 0, 17.3), A.at(s*39.5, 0, 24), .16, .07, WHITE, 'steel', 5); m.tube(A.at(s*39.5, -1.8, 21.6), A.at(s*39.5, 1.8, 21.6), .08, .08, WHITE, 'steel', 4); A.box(s*39.5-.2, s*39.5+.2, -1.1, 1.1, 22.4, 22.7, GREY, 'steel', True)
    for q in (-1, 1): u0, u1 = sorted((s*43.4, s*46)); A.box(u0, u1, *sorted((q*7.4, q*12.2)), 15.3, 15.6, WHITE, 'painted', True)
P = [A.xy(u, v) for u, v in ((-6.5, -1.7), (-5.6, -2.5), (2.2, -2.5), (3.4, -1.2), (3.4, 1.2), (2.2, 2.5), (-5.6, 2.5), (-6.5, 1.7))]; prism(m, P, 15.6, 20.2, WHITE, 'painted'); prism(m, P, 20.2, 21.4, BLUE, 'painted', topcol=DARK); [m.tube(A.at(u, v, 21.4), A.at(u, v, 22.1), .28, .28, DARK, 'steel', 6, True) for u in (-3.8, -1.5) for v in (-.8, .8)]
rail(A, lambda u: g(u)-.15, 13.05, -46, 46)
for q in (-1, 1):                                                                                         # boats and raft canisters along the sun deck
    for u in (-31, 27):
        F = Frame(m, *A.xy(u, q*10.4), 11.32); p = lambda x, y, z: F.at(x, y, z); R = [(-3.9, 0), (-3., -1.2), (3., -1.2), (3.9, 0), (3., 1.2), (-3., 1.2)]; lo = [p(x*.8, y*.5, 14.0) for x, y in R]; hi = [p(x, y, 15.0) for x, y in R]; tp = [p(x*.85, y*.55, 15.8) for x, y in R]
        for i in range(6): j = (i+1) % 6; c = np.array(p(0, 0, 14.8)); m.quad(lo[i], lo[j], hi[j], hi[i], ORANGE, 'painted', (np.array(lo[i])+hi[j])/2-c); m.quad(hi[i], hi[j], tp[j], tp[i], ORANGE, 'painted', (np.array(hi[i])+tp[j])/2-c+(0, 0, .4))
        m.quad(tp[0], tp[1], tp[2], tp[3], ORANGE, 'painted', UP); m.quad(tp[0], tp[3], tp[4], tp[5], ORANGE, 'painted', UP); [m.tube(p(x, -q*1.7, 13.05), p(x, -q*1.2, 16.3), .1, .1, WHITE, 'steel', 4) for x in (-2.6, 2.6)]; [m.tube(p(x, -q*1.2, 16.3), p(x, q*.3, 16.4), .1, .1, WHITE, 'steel', 4) for x in (-2.6, 2.6)]
    for u in np.arange(-17, 18, 2.2): m.tube(A.at(u-.7, q*11.6, 13.6), A.at(u+.7, q*11.6, 13.6), .38, .38, WHITE, 'painted', 6, True)
for u in np.arange(-42, 43, 12.): [m.quad(*[A.at(u+a, q*(g(u)+.06), z) for a, z in ((-.25, 12.6), (.25, 12.6), (.25, 12.85), (-.25, 12.85))], (255, 246, 226), 'lamp', (*(A.v*q), 0)) for q in (-1, 1)]
# ---- the small ship: 96 by 21 metres, an open car deck with the cabin across its middle
B = Frame(m, *Frame(m, 480295.04, 5469332.37, 9.13).xy(3.5, 0), 11.7); T2 = [(0, 10.6), (26, 10.6), (34, 9.8), (40, 8.2), (44, 6.), (47, 3.6), (48, 2.8)]; h = lambda u: float(np.interp(abs(u), *zip(*T2))); dk = 1.4
body(B, h, .9, dk, -48, 48, WHITE, 4., DECK, g=h); body(B, h, -1.5, .9, -48, 48, BLUE, 4., g=lambda u: h(u)*.92); hh = lambda u: h(u)-.02
for a, b in zip(np.linspace(-45, 45, 24)[:-1], np.linspace(-45, 45, 24)[1:]):
    for q in (-1, 1):
        for d in (-1, 1): z = 9.7 if -23.5 < (a+b)/2 < 21 else 3.4; r = h if d > 0 else (lambda u: h(u)-.25); m.quad(B.at(a, q*r(a), dk), B.at(b, q*r(b), dk), B.at(b, q*r(b), z), B.at(a, q*r(a), z), WHITE, 'painted', (*(B.v*q*d), 0))
windows(B, h, 4.4, 6.8, -21.5, 19.5, 5.1, .66, DARK, 'painted')
for s in (-23.5, 20.5): m.quad(B.at(s, -10.6, 6.2), B.at(s, 10.6, 6.2), B.at(s, 10.6, 9.85), B.at(s, -10.6, 9.85), WHITE, 'painted', (*(B.u*np.sign(s)), 0)); m.quad(B.at(s, -10.3, dk), B.at(s, 10.3, dk), B.at(s, 10.3, 6.2), B.at(s, -10.3, 6.2), DARK, 'painted', (*(B.u*np.sign(s)), 0))
m.quad(B.at(-23.5, -10.6, 9.85), B.at(20.5, -10.6, 9.85), B.at(20.5, 10.6, 9.85), B.at(-23.5, 10.6, 9.85), DECK, 'painted', UP); windows(B, h, 7.9, 9.1, -22, 19.5, 2.4); rail(B, lambda u: 10.4, 9.85, -23.4, 20.4)
B.box(-13, 6, -7, 7, 9.85, 12.5, WHITE, 'painted', topcol=DECK); windows(B, lambda u: 7., 10.7, 11.8, -12, 5, 2.3); B.box(-9.6, 3.6, -4.8, 4.8, 12.5, 14.6, WHITE, 'painted', topcol=DECK); B.box(-8.5, 2.5, -4.8, 4.8, 14.6, 15.2, WHITE, 'painted'); wheelhouse(B, -8.5, -3.6, 4.8, 15.2, 17.1, -1); wheelhouse(B, -2.4, 2.5, 4.8, 15.2, 17.1, 1); m.tube(B.at(-3, 0, 17.1), B.at(-3, 0, 22.2), .14, .06, WHITE, 'steel', 5); m.tube(B.at(-3, -1.5, 20.6), B.at(-3, 1.5, 20.6), .07, .07, WHITE, 'steel', 4)
for q in (-1, 1): B.box(-16.5, -14, q*6.5-1, q*6.5+1, 9.85, 13.6, BLUE, 'painted', topcol=DARK); [m.tube(B.at(u-.7, q*9.4, 10.4), B.at(u+.7, q*9.4, 10.4), .38, .38, WHITE, 'painted', 6, True) for u in (9, 11.2, 13.4)]
# ---- the lift gantries over the ramps, sheaves and counterweights on top, and the wing walls either side of the bow
def gantry(F, u, v0, v1, top):
    for v in (v0, v1):
        for a in (-1.7, 1.7): F.box(u+a-.35, u+a+.35, v-.5, v+.5, -5, top-1.2, STEEL, 'steel')
        for z0, z1 in ((3.5, 8.), (8., top-1.4)): m.tube(F.at(u-1.7, v, z0), F.at(u+1.7, v, z1), .12, .12, STEEL, 'steel', 4); m.tube(F.at(u+1.7, v, z0), F.at(u-1.7, v, z1), .12, .12, STEEL, 'steel', 4)
        F.box(u-1.2, u+1.2, v-.9 if v < v1 else v-.3, v+.3 if v < v1 else v+.9, 6.2, 9.4, GREY, 'painted', True)
    F.box(u-2.2, u+2.2, v0-.9, v1+.9, top-1.2, top, STEEL, 'steel', True)
    for v in (v0+.4, v1-.4): F.box(u-.9, u+.9, v-.45, v+.45, top, top+1.1, GREY, 'steel'); [m.tube(F.at(u+a, v+(.9 if v < 0 else -.9), top-1.2), F.at(u+a, v+(.9 if v < 0 else -.9), 5.5 if top < 14 else 8.4), .05, .05, DARK, 'steel', 4) for a in (-.8, .8)]
    m.quad(F.at(u-.4, (v0+v1)/2-.6, top-1.22), F.at(u+.4, (v0+v1)/2-.6, top-1.22), F.at(u+.4, (v0+v1)/2+.6, top-1.22), F.at(u-.4, (v0+v1)/2+.6, top-1.22), (255, 244, 220), 'lamp', (0, 0, -1))
def wing(F, pts, z=5.4):
    """A fender wall: piles, a dark facing towards the ship, a cap."""
    for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
        L = np.hypot(c-a, d-b); n = max(1, round(L/1.6)); o = np.array(F.at(c, d, 0))-F.at(a, b, 0); t = np.array([o[1], -o[0], 0])/L; k = [np.array(F.at(a, b, 0))+o*i/n for i in range(n+1)]
        for p in k: m.tube(p+(0, 0, -5), p+(0, 0, z+.5), .25, .25, TIMBER, 'wood', 5, True)
        for q in (-1, 1): m.quad(k[0]+t*.32*q+(0, 0, .6), k[-1]+t*.32*q+(0, 0, .6), k[-1]+t*.32*q+(0, 0, z), k[0]+t*.32*q+(0, 0, z), DARK if q > 0 else TIMBER, 'wood', t*q)
        m.quad(k[0]-t*.32+(0, 0, z), k[-1]-t*.32+(0, 0, z), k[-1]+t*.32+(0, 0, z), k[0]+t*.32+(0, 0, z), TIMBER, 'wood', UP)
gantry(A, -78.6, -8.2, 6.6, 14.4); wing(A, ((-72.5, 6.2), (-66.5, 7.6), (-60, 10.4), (-55.5, 13.2))); wing(A, ((-55.5, -13.2), (-60, -10.4), (-66.5, -7.6), (-72.5, -6.2)))
C = Frame(m, 480295.04, 5469332.37, 9.13); gantry(C, -54, -8.4, 7.2, 14.4); wing(B, ((-52.5, 5.6), (-47.5, 6.8), (-43, 9.4), (-39, 12))); wing(B, ((-39, -12), (-43, -9.4), (-47.5, -6.8), (-52.5, -5.6)))
gantry(Frame(m, 480251.8, 5469248., 359.), 0, -8.6, 8.4, 12.8)
# ---- covered gangways for people on foot: a glazed tube on posts, and a lift tower at the ship's end
def gangway(p, q, z0, z1, half=1.5):
    p, q = np.array(p), np.array(q); L = np.hypot(*(q-p)); F = Frame(m, *p, np.degrees(np.arctan2(*(q-p)))); z = lambda u: z0+(z1-z0)*u/L; n = max(1, round(L/3.2)); S = np.linspace(0, L, n+1)
    for a, b in ((-half, half),):
        for z_, col, o in ((-.3, GREY, (0, 0, -1)), (0, GREY, UP), (2.75, WHITE, UP), (2.6, WHITE, (0, 0, -1))): m.quad(F.at(0, a, z(0)+z_), F.at(L, a, z(L)+z_), F.at(L, b, z(L)+z_), F.at(0, b, z(0)+z_), col, 'painted', o)
    for v in (-half, half):
        for a, b, col, mat in ((-.3, 1., WHITE, 'painted'), (1., 2.35, GLASS, 'glass'), (2.35, 2.75, WHITE, 'painted')): m.quad(F.at(0, v, z(0)+a), F.at(L, v, z(L)+a), F.at(L, v, z(L)+b), F.at(0, v, z(0)+b), col, mat, (*(F.v*np.sign(v)), 0))
        for s in S: m.tube(F.at(s, v*1.02, z(s)-.3), F.at(s, v*1.02, z(s)+2.75), .07, .07, WHITE, 'steel', 4)
    for s in np.arange(4, L, 13.): [m.tube(F.at(s, v, -5), F.at(s, v, z(s)-.3), .28, .28, STEEL, 'steel', 6) for v in (-1, 1)]
gangway(A.xy(-90, -14.4), A.xy(-60.5, -14.2), 10.2, 10.2); gangway(C.xy(-66, -12.4), C.xy(-36.5, -14.8), 11.6, 12.6)
for F, u, v, top in ((A, -65.5, -14.2, 21.6), (C, -41, -14.4, 18.2)):
    for a in (-1.5, 1.5): [F.box(u+a-.2, u+a+.2, v+b-.2, v+b+.2, 0 if b < 0 else 0, top-.4, STEEL, 'steel') for b in (-2., 2.)]
    F.box(u-2, u+2, v-2.4, v+2.4, top-.5, top, STEEL, 'steel', True)
print({x[0]: len(t) for x, t in zip(m.mat, m.T)})
hull = lambda F, f, L: [[round(float(c), 1) for c in F.xy(u, v)] for u, v in [(u, f(u)+1.5) for u in np.linspace(-L, L, 9)]+[(u, -f(u)-1.5) for u in np.linspace(L, -L, 9)]]
kit.card('horseshoe-bay-terminal', 'Horseshoe Bay Ferry Terminal', *A.xy(-20, -20), 230, covers=[hull(A, f, 70), hull(B, h, 48)]); m.write('horseshoe-bay-terminal', '480000_5469000')
