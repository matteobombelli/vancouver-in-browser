"""Ladner Clock Tower, UBC Main Mall: a 38 m shaft of ribbed concrete, belfry slots, four lit clock faces, on its small terrace.
usage: python landmarks/ladner-clock-tower/build.py      (size, turn and heights from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, local, outlines, card
m = Mesh(('weathered', .92, 0, None), ('dark', .8, 0, None), ('dial', .5, 0, (1.0, .92, .74)), ('granite', .85, 0, None))
CONC, PALE, SHADE, DARK = (172, 163, 146), (188, 180, 164), (140, 132, 118), (58, 56, 52)
HEAD = 332; c = local((481546.5, 5457208.5), HEAD)[1]((.22, -1.88)); F = Frame(m, *c, HEAD); G = ground(*c); TOP, R = 124.45, 2.2
F.box(-4.6, 4.6, -4.6, 4.6, G-1, G+.35, (150, 146, 138), 'granite'); F.box(-3.4, 3.4, -3.4, 3.4, G+.35, G+.7, (160, 156, 146), 'granite')
for a in range(4):
    S = Frame(m, *c, HEAD+90*a)                                            # u out of this side, v along it
    for s in (-1, 1):                                                      # corner piers, notched
        S.box(R-.75, R, s*(R-.42)-.42, s*(R-.42)+.42, G, 119.3, CONC, 'weathered', top=False)
        S.box(R-.95, R-.22, s*(R-1.0)-.16, s*(R-1.0)+.16, G, 119.3, SHADE, 'weathered', top=False)
    S.box(R-1, R-.12, -.86, .86, G, 115.2, PALE, 'weathered')              # the middle panel in lifts, a joint between each
    for z in np.arange(G+2.4, 115, 2.4): S.box(R-.2, R-.115, -.86, .86, z, z+.07, DARK, 'dark', top=False)
    S.box(R-1.4, R-.9, -1.2, 1.2, 115, 119.6, DARK, 'dark')                # belfry: tall slots between fins
    for v in np.linspace(-1.1, 1.1, 6): S.box(R-.95, R-.06, v-.1, v+.1, 115.0, 119.4, CONC, 'weathered', top=False)
    S.box(R-.9, R+.04, -1.3, 1.3, 114.6, 115.2, CONC, 'weathered', bottom=True)
    q = np.linspace(0, 2*np.pi, 33); P = lambda r, t, o: S.at(R+.12+o, -r*np.sin(t), 121.75+r*np.cos(t)); N = (*S.u, 0)
    for t0, t1 in zip(q, q[1:]):
        m.tri(P(0, 0, .04), P(1.42, t0, .04), P(1.42, t1, .04), (246, 243, 232), 'dial', N)
        m.quad(P(1.42, t0, .1), P(1.42, t1, .1), P(1.62, t1, .1), P(1.62, t0, .1), SHADE, 'weathered', N)
    def bar(t, r0, r1, w, o=.07):
        d = np.array([-np.sin(t), np.cos(t)]); e = np.array([d[1], -d[0]])*w/2; A = lambda r, s: S.at(R+.12+o, *(np.array([0, 121.75])+d*r+e*s)); m.quad(A(r0, -1), A(r1, -1), A(r1, 1), A(r0, 1), (24, 24, 26), 'dark', N)
    for h in range(12): bar(h*np.pi/6, 1.02 if h % 3 else .95, 1.33, .1 if h % 3 else .16)
    bar(np.radians(95), -.2, .8, .13, .09); bar(np.radians(60), -.25, 1.2, .09, .1)      # ten past three
F.box(-R-.12, R+.12, -R-.12, R+.12, 119.3, TOP, CONC, 'weathered', bottom=True, topcol=SHADE); F.box(-R+.35, R-.35, -R+.35, R-.35, TOP, TOP+.12, DARK, 'dark')
card('ladner-clock-tower', 'Ladner Clock Tower', *c, 14, outlines('9a07057b')); smooth(m); m.write('ladner-clock-tower', '481500_5457000')
