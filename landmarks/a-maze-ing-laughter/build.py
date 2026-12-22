"""A-maze-ing Laughter at Morton Park (Yue Minjun): SIMPLE STAND-INS for the fourteen laughing bronzes, about 2.6 m: stylised torso, big head, shut eyes,
wide grin and arms in a few different poses. Not a copy of the sculptures.
usage: python landmarks/a-maze-ing-laughter/build.py     (places: the 2022 scan's figure-sized returns in and just south of the mapped circle)"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('bronze', .38, .45, None))
BRONZE, LIGHT, DARK, LINE, TEETH = (122, 84, 66), (142, 100, 78), (86, 64, 54), (46, 28, 20), (214, 188, 150)
SPOTS = [(489675.3, 5459436.0), (489678.3, 5459439.9), (489675.9, 5459438.6), (489676.7, 5459432.6), (489678.8, 5459431.5), (489681.1, 5459430.9), (489679.3, 5459434.9),
         (489680.7, 5459437.6), (489683.6, 5459433.6), (489684.4, 5459437.7), (489685.0, 5459426.3), (489683.9, 5459423.4), (489687.4, 5459422.4), (489691.2, 5459422.7)]
g = ground(489680, 5459435)
def figure(e, n, face, pose, scale):
    f, s_ = turn(face); o = np.array([e, n, g(e, n)-.02])
    lean, squat = ((0, 0), (-.28, 0), (.3, .12), (0, .3), (-.12, .05))[pose % 5]
    def P(x, y, z):                                                       # x forward, y to the side, z up; bends at the hips
        h = max(z-1.0, 0); return o+(f*(x+lean*h)+s_*y+np.array([0, 0, z-squat*min(z, 1.0)]))*scale
    def limb(pts, radii, col):
        for p, q, r0, r1 in zip(pts, pts[1:], radii, radii[1:]): M.tube(P(*p), P(*q), r0*scale, r1*scale, col, 0, 4)
    for sy in (1, -1):
        limb([(.02, sy*.2, .02), (squat*.9, sy*.27, .55+squat*.2), (0, sy*.17, 1.12)], (.1, .13, .19), DARK)
        box(M, P(.12, sy*.2, 0)[:2], .42*scale, .2*scale, o[2], o[2]+.14*scale, face, DARK)
    ball(M, P(0, 0, 1.12), .28*scale, .3*scale, .24*scale, DARK, 0, face, 6, 3)
    loft(M, [ring(P(0, 0, z), rx*scale, ry*scale, face, 8) for z, rx, ry in ((1.18, .2, .25), (1.5, .22, .28), (1.75, .25, .37), (1.9, .15, .25))], BRONZE, 0, False, True)
    H = 2.25; c = P(.02, 0, H); ball(M, c, .33*scale, .31*scale, .39*scale, LIGHT, 0, face, 8, 5)
    def on(y, z, out=1.015):                                              # a point on the face
        q = max(1-(y/.31)**2-(z/.39)**2, 0)**.5; return c+(f*.33*q*out+s_*y*out+np.array([0, 0, z*out]))*scale
    def stripe(pts, w, col, out=1.04):
        for p, q in zip(pts, pts[1:]): M.quad(on(p[0], p[1]-w, out), on(q[0], q[1]-w, out), on(q[0], q[1]+w, out), on(p[0], p[1]+w, out), col, 0, f)
    for sy in (1, -1):
        stripe([(sy*.04, .07), (sy*.105, .12), (sy*.17, .07)], .013, LINE, 1.05)          # eyes screwed shut in an arch
        ball(M, c+(s_*sy*.32-np.array([0, 0, .02]))*scale, .05*scale, .05*scale, .09*scale, LIGHT, 0, face, 4, 2)
    ys = np.linspace(-.22, .22, 5); curve = (ys/.22)**2
    for y0, y1, k0, k1 in zip(ys, ys[1:], curve, curve[1:]):
        lo, hi = lambda k: -.25+.17*k, lambda k: -.08+.01*k
        M.quad(on(y0, lo(k0), 1.05), on(y1, lo(k1), 1.05), on(y1, hi(k1), 1.05), on(y0, hi(k0), 1.05), LINE, 0, f)
        M.quad(on(y0, hi(k0)-.045, 1.09), on(y1, hi(k1)-.045, 1.09), on(y1, hi(k1), 1.09), on(y0, hi(k0), 1.09), TEETH, 0, f)
    stripe([(-.06, -.03), (0, -.0), (.06, -.03)], .018, BRONZE, 1.08)                       # nose
    ARMS = ([(.05, .62, 1.55), (.3, .75, 2.0)], [(-.25, .55, 1.6), (-.05, .35, 1.25)], [(.3, .5, 1.45), (.45, .12, 1.35)],
            [(.25, .55, 1.5), (.3, .3, 2.2)], [(.1, .6, 1.95), (.15, .5, 2.6)])[pose % 5]
    for sy in (1, -1):
        pts = [(0, sy*.34, 1.76)]+[(x, sy*y, z) for x, y, z in ARMS]
        limb(pts, (.11, .08, .065), BRONZE)
        q = P(*pts[-1]); box(M, q[:2], .14*scale, .14*scale, q[2]-.07*scale, q[2]+.07*scale, face, LIGHT)
rng = np.random.default_rng(14); mid = np.mean(SPOTS[:10], 0)
for k, (e, n) in enumerate(SPOTS):
    out = np.degrees(np.arctan2(n-mid[1], e-mid[0]))
    figure(e, n, out+rng.uniform(-55, 55), k*3 % 5, rng.uniform(.96, 1.04))
save(M, 'a-maze-ing-laughter', 'A-maze-ing Laughter', 489681, 5459432, 22)
