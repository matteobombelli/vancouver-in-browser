"""The Birds (Myfanwy MacLeod, 2010): two house sparrows about 5 m tall in Olympic Village Square. usage: python landmarks/olympic-village-birds/build.py
Positions from the map (the two artwork points), ground 4.8 m from the scan. A stand-in in simple shapes, not a copy of the sculptures."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame

M = Build(492266, 5457631, ('paint', .55, .15, (.05, .045, .04)))
BROWN, DARK, CREAM, GREY, BLACK, RUFOUS, BEAK, LEG = (150, 112, 76), (84, 62, 46), (216, 200, 170), (148, 142, 134), (34, 30, 28), (150, 78, 46), (92, 84, 74), (196, 140, 110)
def egg(f, c, r, pitch, colour, seg=18, rings=12):
    """Ellipsoid radii r = (along, across, up), its long axis raised by `pitch`; colour(unit point) per face."""
    a = np.radians(pitch)
    def at(t, p):
        q = np.array((np.cos(t)*np.cos(p), np.sin(t)*np.cos(p), np.sin(p))); x, y, z = q*r
        return f(c[0]+x*np.cos(a)-z*np.sin(a), c[1]+y, c[2]+x*np.sin(a)+z*np.cos(a)), q
    T, P = np.linspace(0, 2*np.pi, seg+1), np.linspace(-np.pi/2, np.pi/2, rings+1)
    for t0, t1 in zip(T, T[1:]):
        for p0, p1 in zip(P, P[1:]):
            v = [at(t0, p0), at(t1, p0), at(t1, p1), at(t0, p1)]; mid = at((t0+t1)/2, (p0+p1)/2)
            out = mid[0]-f(*c); M.quad(*[x[0] for x in v], colour(mid[1]), 0, out)

def sparrow(e, n, heading, male):
    f = Frame(e, n, heading); g = M.gz((e, n)); f.o[2] = g
    def body(q):
        x, y, z = q
        if z < -.15: return CREAM if male else (206, 192, 166)
        if male and x > .55 and z < .45: return BLACK                                  # the bib
        if z > .2 and x < .5: return DARK if int((y+1)*6) % 2 else BROWN               # streaked back
        return GREY if male else (170, 146, 116)
    def head(q):
        x, y, z = q
        if male and (z > .55): return GREY
        if male and abs(y) > .45 and x < .3 and z > -.1: return RUFOUS
        if male and x > .5 and z < .15: return BLACK
        if not male and abs(y) > .5 and 0 < z < .35: return CREAM
        return BROWN if z > -.25 else CREAM
    egg(f, (0, 0, 2.5), (1.95, 1.3, 1.35), 24, body)
    egg(f, (1.45, 0, 3.95), (.98, .9, .9), 0, head)
    base = [f(2.25, y, z) for y, z in ((-.3, 4.0), (0, 4.3), (.3, 4.0), (0, 3.62))]; tip = f(3.0, 0, 3.82)
    for a, b in zip(base, base[1:]+base[:1]): M.tri(a, b, tip, BEAK, 0, (a+b+tip)/3-f(2.2, 0, 3.95))
    for s in (-1, 1):
        egg(f, (2.0, s*.68, 4.18), (.14, .09, .14), 0, lambda q: BLACK, 8, 5)
        egg(f, (-.35, s*1.17, 2.55), (1.55, .28, .72), 18, lambda q: CREAM if .1 < q[2] < .42 and q[0] > 0 else DARK if q[2] < 0 else BROWN, 14, 8)
        for k in range(3):                                                             # the long wing feathers
            M.tri(f(-1.1, s*(1.2-.1*k), 2.6-.22*k), f(-1.0, s*(1.3-.1*k), 2.2-.22*k), f(-2.5-.15*k, s*(.75-.15*k), 1.7-.2*k), DARK if k % 2 else BROWN, 0, f.d(0, s, .2))
        hip, knee, foot = f(-.1, s*.55, 1.35), f(-.35, s*.6, .7), f(.15, s*.62, .14)
        M.tube(hip, knee, .2, .13, LEG, 0, 6); M.tube(knee, foot, .13, .13, LEG, 0, 6)
        for du, dv in ((.85, 0), (.65, .42), (.65, -.42), (-.6, 0)): M.tube(foot, f(.15+du, s*.62+dv, .08), .11, .05, LEG, 0, 5, cap=True)
    for y0, y1, z, col in ((-.55, .55, 2.1, DARK), (-.4, .4, 1.98, BROWN)):           # the tail
        a, b, c, d = f(-1.45, y0*.6, z), f(-1.45, y1*.6, z), f(-3.3, y1, z-.55), f(-3.3, y0, z-.55)
        M.quad(a, b, c, d, col, 0, (0, 0, 1)); M.quad(a-(0, 0, .12), b-(0, 0, .12), c-(0, 0, .12), d-(0, 0, .12), col, 0, (0, 0, -1))
        M.quad(d, c, c-(0, 0, .12), d-(0, 0, .12), col, 0, f.d(-1, 0))
sparrow(492257, 5457631, 10, True)
sparrow(492275, 5457631, 165, False)
M.save('olympic-village-birds', 'The Birds, Olympic Village', 30, [])
