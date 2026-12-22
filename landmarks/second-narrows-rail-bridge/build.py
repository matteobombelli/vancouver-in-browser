"""Second Narrows Rail Bridge (1968): six through trusses and a 152 m lift span between two 72 m towers.
usage: python landmarks/second-narrows-rail-bridge/build.py      (every span, pier and tower measured in the 2022 scan; the lift span is drawn down, as for a train)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import mapped, smooth, bar, ground, rail, card
m = Mesh(('steel', .55, .35, None), ('cast', .9, 0, None), ('board', .9, 0, None), ('metal', .45, .5, None), ('glass', .08, .4, None), ('lamp', .5, 0, (1.0, .16, .1)))
STEEL, STEEL2, CONC, WOOD, RAIL, DARK = (126, 134, 134), (106, 114, 115), (158, 154, 145), (92, 82, 70), (120, 104, 92), (64, 70, 74)
A, B = np.array((498214.5, 5459985.)), np.array((498232.5, 5460672.)); F = Frame(m, *A, np.degrees(np.arctan2(*(B-A)))); END = float(np.hypot(*(B-A)))
deck = lambda t: float(np.interp(t, [0, 80, 155, 310, 384, 461, 538, 616, 680], [16.3, 16.1, 15.7, 15.4, 15.1, 14.5, 13.9, 13.3, 12.7]))
P = lambda t, o, z: F.at(t, o, z)
def span(t0, t1, high, w, n, crown=0., r=.3, slope=None):
    """A through truss: inclined end posts, `n` panels, floor beams, cross bracing on top. crown: how much the top chord rises towards the middle."""
    slope = slope or (t1-t0)/n; T = np.linspace(t0, t1, n+1); topz = lambda t: deck(t)+high+crown*(1-((t-(t0+t1)/2)/((t1-t0)/2-slope))**2)
    for o in (-w, w):
        for i, (a, b) in enumerate(zip(T, T[1:])):
            bar(m, P(a, o, deck(a)-1.4), P(b, o, deck(b)-1.4), r, STEEL, 'steel')
            if 0 < i < n-1: bar(m, P(a, o, topz(a)), P(b, o, topz(b)), r, STEEL, 'steel')
            if i == 0: bar(m, P(a, o, deck(a)-1.4), P(b, o, topz(b)), r, STEEL, 'steel')
            elif i == n-1: bar(m, P(a, o, topz(a)), P(b, o, deck(b)-1.4), r, STEEL, 'steel')
            else: up = i < n/2; bar(m, P(a, o, topz(a) if up else deck(a)-1.4), P(b, o, deck(b)-1.4 if up else topz(b)), r*.62, STEEL2, 'steel')
            if i: bar(m, P(a, o, deck(a)-1.4), P(a, o, topz(a)), r*.6, STEEL2, 'steel')
    for i, t in enumerate(T[1:-1]):
        z = topz(t); bar(m, P(t, -w, z), P(t, w, z), r*.6, STEEL2, 'steel'); bar(m, P(t, -w, z-1.7), P(t, w, z-1.7), r*.45, STEEL2, 'steel')
        for s in (-1, 1): bar(m, P(t, s*w, z-3.2), P(t, s*(w-1.6), z-1.7), r*.4, STEEL2, 'steel')
        if i < n-2: u = T[i+2]; bar(m, P(t, -w, z), P(u, w, topz(u)), r*.4, STEEL2, 'steel'); bar(m, P(t, w, z), P(u, -w, topz(u)), r*.4, STEEL2, 'steel')
    for t in T: F.box(t-.3, t+.3, -w, w, deck(t)-2.1, deck(t)-1.0, STEEL2, 'steel', bottom=True)
    for s in (-1.6, 1.6): m.quad(P(t0, s, deck(t0)-1.6), P(t1, s, deck(t1)-1.6), P(t1, s, deck(t1)-.35), P(t0, s, deck(t0)-.35), STEEL2, 'steel', (*(F.v*np.sign(s)), 0))
SP = [(17, 78, 10.4, 3.6, 8, 0), (82, 140, 11.6, 5.3, 8, 0), (326, 382, 11.2, 5.3, 7, 0), (387, 459.5, 10.4, 3.6, 10, 0), (463.5, 536.5, 10.4, 3.6, 10, 0), (540.5, 614, 10.4, 3.6, 10, 0), (618, 679, 10.4, 3.6, 8, 0)]
for t0, t1, h, w, n, c in SP: span(t0, t1, h, w, n, c)
L0, L1 = 157.5, 306.5; span(L0, L1, 11.6, 5.2, 16, 7.4, r=.36)
# ---- track: ties, rails and a walkway with railing down both sides, all the way across
for a, b in zip(np.arange(0, END, 40), [*np.arange(40, END, 40), END]):
    m.quad(P(a, -1.5, deck(a)-.18), P(b, -1.5, deck(b)-.18), P(b, 1.5, deck(b)-.18), P(a, 1.5, deck(a)-.18), WOOD, 'board', UP); m.quad(P(a, -1.5, deck(a)-.5), P(b, -1.5, deck(b)-.5), P(b, 1.5, deck(b)-.5), P(a, 1.5, deck(a)-.5), WOOD, 'board', (0, 0, -1))
    for s in (-.72, .72): bar(m, P(a, s, deck(a)-.06), P(b, s, deck(b)-.06), .07, RAIL, 'metal')
    m.quad(P(a, 1.7, deck(a)-.2), P(b, 1.7, deck(b)-.2), P(b, 2.9, deck(b)-.2), P(a, 2.9, deck(a)-.2), STEEL2, 'steel', UP); rail(m, [P(a, 2.9, deck(a)-.2), P(b, 2.9, deck(b)-.2)], STEEL2, 'steel', 1.1, 5, 1)
for t in np.arange(.6, END, 1.3): m.quad(P(t, -1.45, deck(t)-.14), P(t+.32, -1.45, deck(t)-.14), P(t+.32, 1.45, deck(t)-.14), P(t, 1.45, deck(t)-.14), (74, 66, 56), 'board', UP)
# ---- towers: four legs, the outer pair leaning in, braced panels, sheave house on top, counterweight inside
def tower(t_in, t_out, foot, head=72.6):
    s = np.sign(t_out-t_in); Z = [foot, 27.4, 38, 49, 60, head]; W = 5.6; out = lambda z: float(np.interp(z, [foot, 28, 62, head], [t_out+s*4.8, t_out+s*4.6, t_out, t_out]))
    for o in (-W, W):
        bar(m, P(t_in, o, foot), P(t_in, o, head), .5, STEEL, 'steel'); [bar(m, P(out(a), o, a), P(out(b), o, b), .42, STEEL, 'steel') for a, b in zip(Z, Z[1:])]
        for i, (a, b) in enumerate(zip(Z[1:], Z[2:])): bar(m, P(t_in, o, a), P(out(b), o, b), .2, STEEL2, 'steel'); bar(m, P(out(a), o, a), P(t_in, o, b), .2, STEEL2, 'steel'); bar(m, P(t_in, o, a), P(out(a), o, a), .26, STEEL2, 'steel')
    for i, (a, b) in enumerate(zip(Z[1:], Z[2:])):
        for f in (lambda z: t_in, out): bar(m, P(f(a), -W, a), P(f(b), W, b), .18, STEEL2, 'steel'); bar(m, P(f(a), W, a), P(f(b), -W, b), .18, STEEL2, 'steel'); bar(m, P(f(a), -W, a), P(f(a), W, a), .26, STEEL2, 'steel')
    a, b = sorted((t_in-s*1.2, t_out+s*1.0)); F.box(a, b, -6.6, 6.6, head-.6, head, STEEL2, 'steel', bottom=True); F.box(a+1.5, b-1.5, -4, 4, head, head+2.0, STEEL, 'steel', topcol=STEEL2); rail(m, [P(t, o, head) for t, o in ((a, -6.6), (b, -6.6), (b, 6.6), (a, 6.6), (a, -6.6))], STEEL, 'steel', 1.1, 2.6, 2)
    for o in (-5.2, 5.2): c = np.array(P(t_in+s*.9, o, head+1.1)); v = np.array((*F.v, 0)); m.tube(c-v*.35, c+v*.35, 2.3, 2.3, DARK, 'metal', 18, True); [bar(m, P(t_in-s*1.2, o+q, head+1), P(t_in-s*1.2, o+q, 28.5), .06, DARK, 'metal') for q in (-.3, 0, .3)]
    c = (t_in+t_out)/2; F.box(c-2.6, c+3.2, -4.6, 4.6, 52, 61, CONC, 'cast', bottom=True); F.box(t_out-s*0-2, t_out+2, -9.4, -6.6, head-3.2, head-.6, STEEL, 'steel', bottom=True) ; m.tube(P(c, 0, head+2), P(c, 0, head+4.2), .05, .05, DARK, 'metal', 4); m.tube(P(c, 0, head+4.2), P(c, 0, head+4.6), .2, .2, (255, 60, 40), 'lamp', 6, True)
tower(156.4, 143.6, 13.4); tower(308.4, 321.6, 13.0)
F.box(148, 153.5, -10.4, -6.2, 27.2, 30.2, STEEL, 'steel', bottom=True); F.box(147.9, 153.6, -10.5, -8, 28.3, 29.5, DARK, 'glass')                                                     # the operator's cabin on the south tower
# ---- piers
def pier(t, a, b, top_, fender=0.):
    F.box(t-a, t+a, -b, b, -5, top_, CONC, 'cast'); F.box(t-a-.5, t+a+.5, -b-.5, b+.5, top_-1.3, top_, (170, 166, 157), 'cast'); F.box(t-a-1.4, t+a+1.4, -b-1.6, b+1.6, -5, 4, (138, 133, 124), 'cast')
    if fender:
        for s in (-1, 1): [m.tube(P(t+q, s*(b+fender), -4), P(t+q, s*(b+fender), 5.5), .3, .3, WOOD, 'board', 6) for q in np.linspace(-a-2, a+2, 5)]; F.box(t-a-2.4, t+a+2.4, s*(b+fender)-.25, s*(b+fender)+.25, 2.6, 3.4, WOOD, 'board', bottom=True)
for t in (80, 384.5, 461.5, 538.5, 616): pier(t, 2.2, 5.2, deck(t)-2.2)
pier(143, 4.6, 8, 13.4, 5); pier(157, 2.4, 8, 13.4, 5); pier(308, 2.4, 8, 13.0, 5); pier(323, 4.6, 8, 13.0, 5)
F.box(-3, 17, -4.4, 4.4, 5, deck(5)-.5, CONC, 'cast'); F.box(679, 688, -4.6, 4.6, -1, deck(680)-.5, CONC, 'cast')
card('second-narrows-rail-bridge', 'Second Narrows Rail Bridge', *F.xy(END/2, 0), 720, mapped((498224, 5460292), (498220, 5460140))); smooth(m); m.write('second-narrows-rail-bridge', '498000_5460000')
