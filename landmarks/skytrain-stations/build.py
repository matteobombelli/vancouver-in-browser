"""The SkyTrain stations of Burnaby and New Westminster, Burquitlam, and four of Vancouver's own, Expo and Millennium Line. The parts are in landmarks/skytrain.py; here is what makes each station itself. t: metres along the track, v: to its right.
Roofs, hoops, towers and platforms stand where the scan has them; what it cannot see (stairs inside, columns, glass, colours, benches, lamps) is INVENTED after the real stations' looks.
usage: .venv/bin/python landmarks/skytrain-stations/build.py [slug ...]   -> one landmark a station (landmark.json in landmarks/<slug>)"""
import pathlib, subprocess, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from skytrain import *; from scipy.interpolate import CubicSpline
span = lambda a, b, step: np.linspace(a, b, max(2, round((b-a)/step)+1))
def furnish(s, k, v, h, seats=3, step=6.):
    """Benches and strip lights along platform k at v; h(t, v): height of the lamps."""
    t0, t1 = s.plats[k][:2]; s.lamps(t0+3, t1-3, v, h, step)
    for t in np.linspace(t0+9, t1-9, seats): s.bench(t, v)

def brentwood():
    """2002: two shells of ribs and timber boards under metal, glass down to the platforms' edge, high over Lougheed Highway; the ticket hall is a bridge across the road underneath."""
    d = np.array([.9987, -.05]); n = np.array([d[1], -d[0]]); T0, T1 = -40.5, 41.5; W = lambda t: 13.35-3.7*(t/35)**2                                 # half the plan's width
    s = Station(*(np.array([499881., 457070.+5e6])+n*1.1), d, (-2.7, 2.7), 55.6, (-66, 66), [(T0, T1, -9, -4.15), (T0, T1, 4.15, 9)], turn=-.027); s.guideway(); F = lambda t, v=0: s.floor(t)
    s.posts((-58, -28, 2, 30, 60), (0,), head=(-4.2, 4.2), r=1.05, sides=16, deep=1.6)
    T = np.linspace(T0, T1, 25); u = np.array([-1, -.975, -.94, -.88, -.8, -.7, -.55, -.38, -.2, -.07, .07, .2, .38, .55, .7, .8, .88, .94, .975, 1]); V = lambda t: u*W(t)
    R = s.roof(T, V, (lambda t, v: np.where(abs(v) > W(t)-1.6, 57.6, 59.8), 62.8), stiff=(.5, .005), crease=((), (9, 10))); print('  roof', round(R.miss, 3), R.Z.round(1)[[0, 6, 12, 18, 24]][:, ::3].tolist())
    a, b = 5, 14; R.draw(.34, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'), cols=[(a, b)])                                                              # boards and metal over the platforms
    n_ = len(T)
    for i in range(n_-1):                                                                                                                                # glass over the shoulders, down to the platforms' edge
        for J in ((0, 1, 2, 3, 4, 5), (19, 18, 17, 16, 15, 14)):
            f = -1 if J[0] == 0 else 1; P = [[(T[k], R.W[k, j], R.Z[k, j]) for j in J] for k in (i, i+1)]
            for x in range(5):
                q = [P[0][x], P[1][x], P[1][x+1], P[0][x+1]]; s.quad(q, GLASS, 'hall', (0, f, .8)); s.quad([(p[0], p[1]-f*.06, p[2]-.05) for p in q], CLEAR, 'glass', (0, -f, -.8))
            lo = [(T[k], f*W(T[k]), F(T[k])-.1) for k in (i, i+1)]; s.quad([lo[0], lo[1], P[1][0], P[0][0]], GLASS, 'hall', (0, f, 0)); s.quad([(p[0], p[1]-f*.06, p[2]) for p in (lo[0], lo[1], P[1][0], P[0][0])], CLEAR, 'glass', (0, -f, 0))
            for x in (0, 2, 4): s.tube(P[0][x], P[1][x], .045, FRAME, sides=4)
            s.tube((T[i], f*W(T[i]), F(T[i])+1.1), (T[i+1], f*W(T[i+1]), F(T[i+1])+1.1), .045, FRAME, sides=4)
    for k, t in enumerate(T):                                                                                                                            # the ribs: glued timber on a steel foot, bent over each platform to the beams between the tracks
        t = min(max(t, T0+.15), T1-.15)
        for J in ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (19, 18, 17, 16, 15, 14, 13, 12, 11, 10)):
            f = -1 if J[0] == 0 else 1; P = [(t, f*(W(t)-.3), F(t)-.6)]+[(t, R.W[k, j]-f*(.32 if x < 3 else .2 if x < 5 else 0), R.Z[k, j]-(.1 if x < 2 else .3 if x < 4 else .55)) for x, j in enumerate(J)]
            for x, (p, q) in enumerate(zip(P[:-1], P[1:])): s.tube(p, q, .19 if x else .15, WOOD if x else FRAME, 'oak' if x else 'steel', 4)
            s.tube((t, f*(W(t)+.06), F(t)-.1), (t, f*(W(t)+.06), R.Z[k, J[0]]), .06, FRAME, sides=4)
    for x in (9, 10): [s.tube((T[i], R.W[i, x], R.Z[i, x]-.55), (T[i+1], R.W[i+1, x], R.Z[i+1, x]-.55), .2, FRAME, sides=6) for i in range(n_-1)]
    for t in T[2:-1:4]:                                                                                                                                  # slim steel trees between the tracks carry the valley
        [s.tube((t, 0, s.bed(t)+.5), (t+x, f*.07*W(t), R(t+x, f*.07*W(t))-.6), .1, WHITE, r1=.07) for x in (-1.6, 1.6) for f in (-1, 1)]
    for i in range(n_-1):                                                                                                                                # platforms with bent outer edges, tapering slab below
        t0, t1 = T[i], T[i+1]; m = (t0+t1)/2; hole = -11 < m < 9.5
        for f in (-1, 1):
            c, w0, w1 = f*4.15, f*(W(t0)-.05), f*(W(t1)-.05); z0, z1 = F(t0), F(t1)
            if hole: s.quad([(t0, c, z0), (t1, c, z1), (t1, f*7.2, z1), (t0, f*7.2, z0)], FLOOR, 'sidewalk', (0, 0, 1)); s.quad([(t0, f*10., z0), (t1, f*10., z1), (t1, w1, z1), (t0, w0, z0)], FLOOR, 'sidewalk', (0, 0, 1)); s.quad([(t0, f*7.2, z0-.5), (t1, f*7.2, z1-.5), (t1, f*10., z1-.5), (t0, f*10., z0-.5)], UNDER, 'cast', (0, 0, 1)) if m > 6 else None
            else: s.quad([(t0, c, z0), (t1, c, z1), (t1, w1, z1), (t0, w0, z0)], FLOOR, 'sidewalk', (0, 0, 1))
            s.quad([(t0, c, z0-1), (t1, c, z1-1), (t1, c, z1), (t0, c, z0)], EDGE, 'cast', (0, -f, 0)); s.quad([(t0, c+f*.12, z0+.012), (t1, c+f*.12, z1+.012), (t1, c+f*.72, z1+.012), (t0, c+f*.72, z0+.012)], YELLOW, 'paint', (0, 0, 1))
            s.quad([(t0, w0, z0-.6), (t1, w1, z1-.6), (t1, w1, z1), (t0, w0, z0)], EDGE, 'cast', (0, f, 0)); lo = lambda v, w, z: z-1.7+1.1*(v-4.6)/(f*w-4.6)
            for x, y in ((4.6, 7.2), (10., None)) if hole else ((4.6, None),): y0, y1 = (f*w0, f*w1) if y is None else (y, y); s.quad([(t0, f*y0, lo(y0, w0, z0)), (t1, f*y1, lo(y1, w1, z1)), (t1, f*x, lo(x, w1, z1)), (t0, f*x, lo(x, w0, z0))], CONC, 'cast', (0, f*.2, -1))
            if hole: [s.quad([(t0, f*v, lo(v, w0, z0)), (t1, f*v, lo(v, w1, z1)), (t1, f*v, z1), (t0, f*v, z0)], EDGE, 'cast', (0, k*f, 0)) for v, k in ((7.2, 1), (10., -1))]
            s.quad([(t0, c, z0-1.7), (t1, c, z1-1.7), (t1, f*4.6, z1-1.7), (t0, f*4.6, z0-1.7)], UNDER, 'cast', (0, 0, -1))
        for f in () if hole else (-1, 1): s.quad([(t0, f*4.6, z0-1.72), (t0, f*(W(t0)-.1), z0-.62), (t0, f*(W(t0)-.4), z0-.95), (t0, f*4.6, z0-2.5)], UNDER, 'cast', (-1, 0, 0)); s.quad([(t0+.35, f*4.6, z0-1.72), (t0+.35, f*(W(t0)-.1), z0-.62), (t0+.35, f*(W(t0)-.4), z0-.95), (t0+.35, f*4.6, z0-2.5)], UNDER, 'cast', (1, 0, 0)); s.quad([(t0, f*(W(t0)-.4), z0-.95), (t0+.35, f*(W(t0)-.4), z0-.95), (t0+.35, f*4.6, z0-2.5), (t0, f*4.6, z0-2.5)], UNDER, 'cast', (0, 0, -1))
    for t, x in ((T0, -1), (T1, 1)):                                                                                                                     # screens at the open ends
        for f in (-1, 1): s.glaze((t, f*4.4), (t, f*(W(t)-.2)), F(t), F(t)+2.4, 1.4, rows=(1.1,)); s.quad([(t, f*4.15, F(t)-1.7), (t, f*(W(t)-.05), F(t)-.6), (t, f*(W(t)-.05), F(t)), (t, f*4.15, F(t))], EDGE, 'cast', (x, 0, 0))
    lamp = lambda t, v: R(t, v)-.75
    for f in (-1, 1):
        s.lamps(T0+4, T1-4, f*6.4, lamp, 6.8); [s.bench(t, f*8.8) for t in (-33, -25, 18, 26, 33)]
        s.glaze((9.6, f*7.2), (-11, f*7.2), F, lambda t, v: F(t)+1.1, 2.4, mat='glass'); s.glaze((-11, f*10), (9.6, f*10), F, lambda t, v: F(t)+1.1, 2.4, mat='glass'); s.glaze((-11, f*7.2), (-11, f*10), F, F(0)+1.1, 1.4, mat='glass')
        s.lift(14.5, f*9.2, F(14)+2.6, 50.4)                                                                                                              # over the platform it is a glass box, below it a shaft to the ticket hall
    # the ticket hall across the highway
    m0, m1, z0, z1 = -20., -6.5, 47.7, 50.7; v0, v1 = -20.6, 19.6; s.box3(m0, m1, v0, v1, z0-.9, z0, CONC, top=FLOOR); s.box3(m0-.5, m1+.5, v0, v1, z1-.35, z1, FRAME, 'metal', top=PALE); s.flat(m0, m1, v0, v1, z1-.37, z1-.37, WOOD, 'oak', -1)
    for t, x in ((m0, 1), (m1, -1)): s.wall(*(((t, v0), (t, v1)) if x > 0 else ((t, v1), (t, v0))), z0, z1-.35, [(t, v, z0, 2.9) for v in (-8.65, 8.65) if x < 0], bay=2.5, rows=(1.1,)); s.tube((t, v0, z0-.5), (t, v1, z0-.5), .3, FRAME)
    s.lamps(m0+1, m1-1, 0, lambda t, v: z1-.5, 4.5); s.hall(-16.2, -12, -20.4, -9.5, 53.6, z1, over=.15, band=.3, roof=ZINC, col=FRAME)
    for f in (-1, 1):                                                                                                                                    # stairs from the hall up to the platforms, in glass
        s.ways(m1, z0, 8.5, F(8)-.02, *((7.4, 9.9) if f > 0 else (-9.9, -7.4))); s.box3(8.5, next(t for t in T if t > 8.5), *sorted((f*7.2, f*10)), F(9)-.48, F(9), CONC, top=FLOOR)
        a, b = (7.3, 10.) if f > 0 else (-10., -7.3); lo = lambda t, v: float(np.interp(t, (m1, 8.5), (z0-.5, F(8)-.6))); s.slope(-6.5, -1, a, b, [(-6.5, 51.6), (-1, F(0)-1.8)], lo, FRAME, .15, 'lr', under=FRAME); [s.glaze(*(((-1, v), (8.6, v)) if v == b else ((8.6, v), (-1, v))), lo, lambda t, v: F(t)-.6, 2.4, both=False) for v in (a, b)]; s.quad([(m1, a, z0-.5), (8.6, a, F(8)-.6), (8.6, b, F(8)-.6), (m1, b, z0-.5)], UNDER, 'cast', (0, 0, -1))
    s.hall(-28, 0, -28.6, -20.7, 54.3, roof=PALE, col=PALE, rows=(2.7, 5.6, 8.2)); s.hall(-20.5, -6, 19.4, 24.6, 51., roof=PALE, col=PALE, rows=(2.7, 5.4)); s.door(-13.2, -20.55, 0, -1, z0); s.door(-13.2, 19.3, 0, 1, z0)          # out into the two stair houses
    s.box3(-17.6, -10., -45.5, -28.6, 50.5, 51., CONC, top=FLOOR); s.box3(-18, -9.6, -45.5, -28.4, 54.95, 55.3, FRAME, 'metal', top=PALE); [s.glaze(*(((t, -45.5), (t, -28.6)) if k else ((t, -28.6), (t, -45.5))), 51., 54.95, 2.8, rows=(1.1,)) for t, k in ((-17.4, 1), (-10.2, 0))]      # covered way to the mall's upper street
    for t in (m0+2, m1-2): [s.tube((t, v, s.g(t, v)-1), (t, v, z0-.85), .45, CONC, 'cast', 10) for v in (-19.6, 18.6, 0)]
    return s, 'Brentwood Town Centre station', 'fa16c4a8 70270eb5 23ecdab6 315621f8 b46461bb', {}

def expo(e, n, d, tracks, bed, sp, plat, roof, hoops, hv, htop, holes=(), hdeep=.62, low=False):
    """1985, one platform between the tracks: a flat roof hung under white steel hoops that go right over both tracks, glass between their feet."""
    s = Station(e, n, d, tracks, bed, sp, [plat]); s.guideway(low=low, walk=False); s.platform(0, holes=holes); t0, t1, v0, v1, z = roof; ends = hoops[0], hoops[-1]
    s.box3(t0, t1, v0, v1, z-.4, z, WHITE, 'metal', top=PALE); c = (plat[2]+plat[3])/2; s.lamps(max(t0, plat[0])+1, min(t1, plat[1])-1, c-1.4, lambda t, v: z-.45, 5.); s.lamps(max(t0, plat[0])+1, min(t1, plat[1])-1, c+1.4, lambda t, v: z-.45, 5.)
    for t in hoops:
        s.hoop(t, *hv, htop, s.bed(t)-.5, deep=hdeep); [s.tube((t, v, z-.1), (t, v, htop-hdeep), .06) for v in (v0+.8, v1-.8)]
        if not any(a-1 < t < b+1 for a, b, *_ in holes) and plat[0] < t < plat[1]: s.tube((t, c, s.floor(t)), (t, c, z-.3), .13)
    for v, f in ((hv[0]+.3, 1), (hv[1]-.3, -1)):
        s.glaze(*(((ends[0], v), (ends[1], v)) if f < 0 else ((ends[1], v), (ends[0], v))), lambda t, w: s.bed(t)+.8, lambda t, w: s.bed(t)+3.8, 2.5, rows=(1.4,), mat='glass'); s.tube((ends[0], v-f*.3, z-1.1), (ends[1], v-f*.3, z-1.1), .07)
    for t in np.arange(plat[0]+8, plat[1]-5, 12): any(a-2 < t < b+2 for a, b, *_ in holes) or s.bench(t, c)
    return s

def patterson():
    s = expo(499075, 5453003, (.8186, -.5744), (-4.15, 6.05), 136.2, (-58, 78), (-31, 52, -2.8, 4.7), (-21, 42.5, -2.8, 5, 141.), range(-19, 42, 10), (-6.5, 8.3), 142., holes=[(-30.5, -21, -.4, 2.4, 'b'), (43, 51.5, -.5, 2.6, 'a')])
    s.posts((-52, -32, -12, 21, 41, 66), (-4.15, 6.05), head=(-5.6, 7.5), r=.65, deep=1.1); F = s.floor
    s.box3(42.5, 52.2, -.8, 2.9, 140.85, 141.2, WHITE, 'metal', top=PALE); s.hall(-30.8, -21, -.7, 2.7, 139.9, F(-26), band=.3, over=.1, open_='b', roof=ZINC)                                   # over the two stairs
    s.hall(-41, -30, -3, 5, 133.3, roof=PALE, col=PALE, wells=[s.down(-21.2, -1, -.2, 2.2, lobby=129.1)], floor=129.1, doors=(('a', 1, 129.1),))
    s.hall(30, 55, -4.6, 6.6, 133.4, roof=PALE, col=PALE, wells=[s.down(43.2, 1, -.3, 2.4)], floor=129.6, doors=(('b', 1.05, 130., 3.2),))          # the stair ends just outside
    for v0, v1 in ((-7.2, -4.7), (6.7, 9.1)): s.box3(32, 47, v0, v1, 133.15, 133.4, WHITE, 'metal'); [s.tube((t, v0+.3 if v0 < 0 else v1-.3, s.g(t, v0)-.3), (t, v0+.3 if v0 < 0 else v1-.3, 133.2), .08) for t in (33, 39.5, 46)]
    s.lift(27, 1, F(27)+2.6); return s, 'Patterson station', 'cbf04b4a 0a619a3b 2565d4da', {}

def royaloak():
    s = expo(500846, 5451920, (.9528, -.3036), (-3.35, 5.75), 138.4, (-78, 60), (-51, 33, -2., 4.4), (-31.5, 31.5, -3, 5, 143.1), range(-30, 31, 10), (-6.8, 8.8), 144., holes=[(-50, -35, 0., 2.8, 'b'), (14, 26, -.2, 2.6, 'b')]); F = s.floor
    s.posts((-68, -46, -27, 2, 33, 52), (-3.35, 5.75), head=(-5, 7.4), r=.65, deep=1.1)
    s.slope(-50.5, -34.5, -.4, 3.2, [(-50.5, 142.2), (-40, 142.4), (-34.5, 142.9)], lambda t, v: F(t), WHITE, .3, sides='lra', under=PALE); s.zigzag(-51, -1, 0, 2.8)
    s.hall(-50, -33, -2.6, 4.9, 134.6, roof=PALE, col=PALE, wells=[s.down(-35.2, -1, .2, 2.6, -48.2, 130.72)], floor=130.72, doors=(('a', 1.4),))
    s.hall(8, 31, -2.6, 6.8, 135.3, roof=PALE, col=PALE, wells=[s.down(26, -1, 0, 2.4, 12, 130.45)], floor=130.45, doors=(('a', 1.2),)); s.box3(12, 30, 7.1, 9.3, 135., 135.3, WHITE, 'metal'); [s.tube((t, 9, s.g(t, 9)-.3), (t, 9, 135.1), .08) for t in (13, 21, 29)];
    s.lift(31, 1.2, F(31)+2.6); return s, 'Royal Oak station', '07ba9712 e6eea83d', {}

def edmonds():
    """At street level: the tracks lie on the ground, a glass bridge over them joins the platforms, roofs under low hoops."""
    s = Station(502971, 5451038, (.43, -.9029), (-.4, 3.8), 93.2, (-34, 64), [(-23, 58, -5.4, -1.75), (-23, 58, 5.15, 8.1)]); s.line = s.line+[0, .16]; s.ends = [[(v, z+.12) for v, z in e] for e in s.ends]; s.guideway(low=True, skip=()); F = s.floor
    z = lambda t, v: 97.05
    s.sides(z, gaps=(((-23, 5),), ((-19, 2),)), wind=2.2, seats=4, lit=(-22, 34))
    for q in [(-23, 35, -5.4, -1.), *pieces(-23, 35, 4.4, 8.2, [(-17, .6, 6.2, 9.4)])]: s.box3(*q, 97.15, 97.5, WHITE, 'metal', top=PALE)
    for t in (-21, 3.5, 13.5, 23.5, 33.5): s.hoop(t, -6.2, 9., 98.6, s.g(t, -6.2)-.3, turn=1.1, deep=.55); [s.tube((t, v, 97.4), (t, v, 98.1), .05) for v in (-4.6, -1.8, 5.2, 7.4)]
    for f, v0, v1, k in ((-1, -5.4, -5.45, 0), (1, 8.1, 8.15, 1)): s.side(-23, 58, v0, min(s.g(t, v0) for t in (-20, 0, 20, 40, 58))-.4, F(0)-.5, CONC, 'cast', f)
    s.box3(-10.6, -6.6, -19.2, 11.4, 100.9, 101.2, WHITE, 'metal', top=PALE); s.box3(-10.6, -6.6, -19, 11.3, 97.35, 97.7, CONC, top=FLOOR)                                          # the bridge over the tracks
    for t, k, a, b in ((-10.5, 1, -19, 11.2), (-6.7, -1, -6., 6.3), (-6.7, -1, 9.3, 11.2), (-6.7, -1, -19, -9.)): s.glaze(*(((t, a), (t, b)) if k > 0 else ((t, b), (t, a))), 97.7, 100.9, 2.4, rows=(1.1,))
    s.glaze((-6.7, -19), (-10.5, -19), 97.7, 100.9, 2., rows=(1.1,)); s.lamps(-9.8, -7.4, -13, lambda t, v: 100.8, 2.4); s.lamps(-9.8, -7.4, 0, lambda t, v: 100.8, 2.4)
    s.slope(-14.5, -10.6, -9.2, -5.6, [(-14.5, 98.9), (-10.6, 101.1)], lambda t, v: F(t), ZINC, .25); s.slope(-6.6, -2.8, -9.2, -5.6, [(-6.6, 101.1), (-2.8, 98.8)], lambda t, v: F(t), ZINC, .25); s.ways(2, F(2), -6.6, 97.7, -8.9, -6.1)
    s.slope(-17, -10.6, 6.2, 9.4, [(-17, 101.), (-10.6, 101.1)], lambda t, v: s.g(t, v)-.4, ZINC, .25, 'lra'); s.slope(-6.6, .6, 6.2, 9.4, [(-6.6, 101.1), (-4.5, 101), (.6, 97.6)], lambda t, v: s.g(t, v)-.4, ZINC, .25, 'lr'); s.ways(.4, F(0), -6.6, 97.7, 6.4, 9.2)
    s.hall(-23.6, -14, -16.6, -5.7, 98.3, roof=PALE, col=PALE); house = [(-14, -16), (-10.5, -20), (-1.6, -28.2), (5.6, -21.6), (-.5, -15.4), (-.5, -10.4), (3.8, -6), (-14, -6)]
    g = min(s.g(*p) for p in house)-.4; s.m.cap(shapely.Polygon([s.A(*p) for p in house]), 97.5, PALE, 'membrane')
    for a, b in zip(house, house[1:]+house[:1]): s.glaze(b, a, g, 97.1, 2.6, rows=(3.,), both=False); s.quad([(*a, 97.05), (*b, 97.05), (*b, 97.55), (*a, 97.55)], WHITE, 'metal', (b[1]-a[1], a[0]-b[0], 0))
    s.box3(-14, 3.8, -6, -5.4, F(0)-.5, F(0), CONC, top=FLOOR); s.door(-1.5, -6, 0, -1, h=2.3); s.door(-8.6, -18.9, 0, -1, 97.7); return s, 'Edmonds station', '301e6035 5b3850d9', {}

def beside(e, n, d, tracks, bed, sp, end, dz=0., stairs=True):
    """1985, a platform on each side; the middle of the roofs is open to the sky under the hoops, stairs and halls stand in glass beside the platforms. 22nd Street and Nanaimo are twins: Nanaimo stands dz metres higher."""
    s = Station(e, n, d, tracks, bed, sp, [(-21, end, -5.7, tracks[0]-1.35), (-21, end, tracks[1]+1.35, 6.9)]); s.guideway(); F = s.floor; s.posts((-36, -15, 6, 27, 48, 74), tracks, head=(-5.4, 6.6), r=.7)
    s.sides(lambda t, v: 55.8+dz, gaps=(((-21, 12.2),), ((-21, 12.2),)), wind=3.2, seats=4, lit=(-20, 41))
    for a, b, x, y, u, w in ((-21, 12, -10.3, -2.6, 3.3, 10.8), (12, 41.5, -5.7, -2.6, 3.3, 6.9)):
        for v0, v1 in ((x, y), (u, w)): s.box3(a, b, v0, v1, 55.9+dz, 56.3+dz, WHITE, 'metal', top=PALE)
    for t in range(-20, 41, 10): s.hoop(t, *((-10.9, 11.4) if t < 12 else (-6.4, 7.4)), 57.4+dz, s.g(t, 0)-.3 if t < 12 else F(t)-1.5, turn=1.4); [s.tube((t, v, 56.2+dz), (t, v, 56.85+dz), .06) for v in (-4.6, -3, 3.8, 5.6)]
    for f, o, i in ((-1, -10, -5.7), (1, 10.5, 6.9)):
        g = lambda t, v: s.g(t, v)-.3; a, b = sorted((o, i)); y = max(s.g(t, v) for t in np.arange(-2, 9) for v in (a+.3, (a+b)/2, b-.3))+.06; foot = max(-11+(F(-11)-y)/.68, -3); q = min(max(foot+2.4, 2.2), 7.2); s.wall(*(((12, o), (-21, o)) if f < 0 else ((-21, o), (12, o))), g, 55.9+dz, [(q, o)], y, bay=2.5, rows=(3, 6), both=False)
        for t, k in ((-21, 0), (12, 1)): s.glaze(*(((t, a), (t, b)) if k == 0 else ((t, b), (t, a))), g, 55.9+dz, 2.2, rows=(3, 6), both=False)
        s.box3(-21, -11, a, b, F(-16)-.55, F(-16), CONC, top=FLOOR); s.box3(8, 12, a, b, F(10)-.55, F(10), CONC, top=FLOOR); s.glaze((-11, i), (8, i), F(0)-1, F(0)+1.2, 2.4, mat='glass'); s.lift(10, (o+i)/2, F(10)+2.6)
        s.ways(foot, y, -11, F(-11), *((o+.35, o+3.55) if f < 0 else (o-3.5, o-.3))); s.box3(foot-.6, 11.9, a, b, y-.5, y, CONC, top=FLOOR, bottom=False); d = y-s.g(q, o+f)          # a level floor in the house, on the side where the ground falls a few steps down along the wall
        if d > .3: s.box3(q-1.4, q+1.4, *sorted((o, o+f*2.3)), y-d-.8, y, CONC, top=FLOOR); e = q+1.4+(y-s.g(q+4, o+f*1.3))/.6; s.flight(e, s.g(e, o+f*1.3)+.03, q+1.4, y, *sorted((o+f*.3, o+f*2.3))); [s.glaze(p, r, y, y+1.1, 1.4, mat='glass') for p, r in (((q-1.35, o+f*2.25), (q+1.4, o+f*2.25)), ((q-1.35, o), (q-1.35, o+f*2.25)))]
        if stairs: s.zigzag(end, 1, *((-5.7, -3.3) if f < 0 else (4.1, 6.9)))
    return s
def twentysecond(): return beside(503714, 5449695, (.9321, .3621), (-1.85, 2.6), 51.85, (-44, 86), 62), '22nd Street station', '592124ce', {}

def newwest():
    """The platforms of 1985 inside the shopping centre that was built round them: its roofs (drawn with the buildings) cover the west half, the old hoops stand free in the east."""
    s = Station(506359, 5449845, (.7717, .6359), (-2.45, 1.85), 16.1, (-58, 58), [(-37, 45, -6.4, -3.8), (-37, 45, 3.2, 6.1)]); s.guideway(); s.posts((-50, -30, -10, 12, 34, 50), (-2.45, 1.85), head=(-6, 5.6), r=.7); F = s.floor
    s.sides(lambda t, v: 20.1 if t > -5 else 20., gaps=(((-21.3, -18.7),), ((-21.3, -18.7), (3, 9))), wind=2.3, seats=4, lit=(-36, 34)); s.door(-20, -6.35, 0, -1); s.door(-20, 6.05)          # into the shopping centre
    for v0, v1 in ((-6.5, -2.9), (2.9, 6.4)): s.box3(-6, 35, v0, v1, 20.15, 20.5, WHITE, 'metal', top=PALE); s.box3(-37, -6, v0, v1, 20.05, 20.3, WHITE, 'metal', top=PALE)
    for t in range(-6, 36, 10): s.hoop(t, -6.9, 6.8, 21.2, F(t)-1.3, turn=1.2, deep=.5); [s.tube((t, v, 20.4), (t, v, 20.8), .06) for v in (-5, -3.4, 3.4, 5)]
    for t in range(-34, -8, 6): [s.tube((t, v, F(t)), (t, v, 20.1), .1) for v in (-5.9, 5.6)]
    s.lift(6, 7.4, 19.5); return s, 'New Westminster station', 'ed2cc95f', {}

def columbia():
    """Under the street: only the house over the stairs, the roofs either side of the cut and the glass stairs show."""
    s = Station(506840, 5450228, (.8087, .5883), (-2.2, 2.2), 17., (-46, 30), [(-48, 30, -5.5, -3.7), (-48, 30, 3.7, 5.5)]); g = s.low(-10, 10.5, -7.5, 6)-.4
    s.hall(-10, 10.5, -7.5, 6, 27.2, g, roof=PALE, col=CONC, rows=(2.7, 5.4), band=.7); s.box3(2, 11, 5.9, 8, 26.7, 27.2, CONC, top=PALE); [s.tube((t, 7.7, s.g(t, 7.7)-.4), (t, 7.7, 26.8), .1) for t in (2.4, 6.5, 10.6)]
    s.slope(10.6, 21, 4.6, 8, [(10.6, 26.2), (21, 26)], None, ZINC, .25, 'lr'); s.box3(10.6, 15, -7, 4.6, 25.4, 25.7, ZINC, 'metal'); s.glaze((15, 4.6), (15, -7), lambda t, v: s.g(t, v)-.3, 25.4, 2.4, rows=(2.6,))
    for v0, v1 in ((-10.7, -3.6), (2.6, 9.8)): z = max(22.3, max(s.g(t, v) for t in (-33, -26, -19) for v in (v0, (v0+v1)/2, v1))+.1); s.box3(-33, -10.5, v0, v1, min(z-.5, s.low(-33, -11, v0, v1)-.4), z, CONC, top=PALE, bottom=False); s.glaze((-33, v0), (-33, v1), z, z+1.1, 2.4, mat='glass'); s.glaze((-33, v0 if v0 < 0 else v1), (-10.5, v0 if v0 < 0 else v1), z, z+1.1, 2.4, mat='glass')
    s.nodeck = True; return s, 'Columbia station', 'bbdada73', {}

def gilmore():
    """2002: a row of small vaults over each platform, tied by a steel beam over the tracks at every joint; glass lift towers and stair houses either side."""
    s = Station(499026, 5456915, (.734, .6792), (-3.8, 1.2), 28.2, (-76, 60), [(-46, 34.5, -9, -5.15), (-46, 34.5, 2.55, 6.4)]); s.guideway(); F = s.floor; s.posts((-62, -46, -21, 4, 27, 48), (-1.3,), head=(-8.4, 5.8), r=1., sides=14, deep=1.5)
    J = np.arange(-46, 34.1, 5.); T = np.array([a+x for a in J[:-1] for x in (0, 1.25, 2.5, 3.75)]+[34.]); h = lambda t: 32.6+.42*np.sin(np.pi*(((t+46) % 5)/5))
    for v0, v1 in ((-9.1, -3.8), (.8, 6.5)): surf(s.m, lambda u, w: s.A(T[round(u*(len(T)-1))], v0+w*(v1-v0), h(T[round(u*(len(T)-1))])+.02), len(T)-1, 1, .16, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    for t in J:
        s.tube((t, -9, 32.42), (t, 6.4, 32.42), .15)
        for o, i in ((-8.3, -5.9), (5.7, 3.3)): s.tube((t, o, F(t)), (t, o, 32.3), .12); s.tube((t, o, 30.7), (t, i, 32.3), .07)
    for v in (-8.3, -4.3, 1.4, 5.7): s.tube((-46, v, 32.5), (34, v, 32.5), .1)
    s.sides(lambda t, v: 32.2, gaps=(((-42, -36.6), (-11, 0)), ((-42, -36.6), (-11, 0))), seats=5)
    for f, a, b in ((-1, -13.6, -9), (1, 6.4, 10.9)):
        s.lift(-39.2, -11.2 if f < 0 else 8.5, 34.2, w=2.2, l=2.2); s.wing([(-34, 25.4), (-23, 25.4), (-11, 32.6), (0, 32.6)], a, b, -9, -21, lobby=22.3, doors=(('a', (a+b)/2),))
        s.box3(-60, -44, *((-10, -5) if f < 0 else (2.5, 7)), 25.75, 26., ZINC, 'metal'); v = -8.4 if f < 0 else 4.9; s.ways(-58, s.g(-58, v)+.05, -46, 22.3, v-1.4, v+1.4); [s.tube((t, w, s.g(t, w)-.4), (t, w, 25.8), .1) for t in (-59, -52) for w in ((-9.6, -5.4) if f < 0 else (2.9, 6.6))]
        o = -10.4 if f < 0 else 7.9; s.flight(34.4, F(34), 20, 24.4, o-.75, o+.75); s.box3(18.4, 20, o-.75, o+2.5 if f > 0 else o+.75, 24.2, 24.4, CONC); s.box3(33, 34.6, o-.8, o+1.5 if f < 0 else o+.8, F(34)-.2, F(34), CONC); s.box3(18.6, 19.4, o-.3, o+.3, s.g(19, o)-.5, 24.2, CONC)
    s.hall(-46, -20, -13.4, 10.7, 25.45, roof=PALE, col=CONC, rows=(3, 6), over=.1, floor=22.3, doors=(('a', -8.4, 22.3, 3.), ('a', 4.9, 22.3, 3.), ('b', -11.3, 22.4, 4.2), ('b', 8.65, 22.4, 4.2))); return s, 'Gilmore station', 'f8736466', {'extra_decks': [((-24, -50), (8, -6))]}      # a mapped footbridge into the tower beside it: the scan has only the tower's top there, so it would stand 100 m high

def holdom():
    """2002: one round roof of boards over both tracks, with eight raised lights along its crest."""
    s = Station(501304, 5456885, (.9938, -.1112), (-2.35, 2.8), 26.2, (-76, 64), [(-50.5, 39, -8.1, -3.7), (-50.5, 39, 4.15, 8.7)]); s.guideway(); F = s.floor; s.posts((-64, -44, -24, -4, 16, 36, 54), (.3,), head=(-7.8, 8.4), r=1., sides=14, deep=1.5)
    R = s.roof(span(-51, 39.5, 10), [-8.4, -8, -7.3, -6.2, -4.6, -2.4, .4, 3.2, 5.4, 7., 8.1, 8.8, 9.1], (29.6, 33.6), (.6, .02)); print('  roof', round(R.miss, 3), R.Z.round(1)[4].tolist()); R.draw(.3, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    B = np.arange(-49, 39, 5.); R.ribs(B, .42, .13, WHITE, 'steel')
    for t in B: [s.tube((t, v, F(t)), (t, v, R(t, v)-.4), .13) for v in (-7.9, 8.5)]
    for t in (-38.5, -28.5, -18.5, -8.5, 1.5, 11.5, 21.5, 31.5):
        P = [(t+1.7*np.cos(q), .4+1.4*np.sin(q)) for q in np.radians(np.arange(22.5, 360, 45))]; z = 35.1-(t+38)*.004
        for a, b in zip(P, P[1:]+P[:1]): s.quad([(*a, R(*a)-.1), (*b, R(*b)-.1), (*b, z-.2), (*a, z-.2)], GLASS, 'hall', (a[0]+b[0]-2*t, a[1]+b[1]-.8, 0)); s.quad([(*a, z-.2), (*b, z-.2), (*b, z), (*a, z)], WHITE, 'metal', (a[0]+b[0]-2*t, a[1]+b[1]-.8, 0)); s.tube((*a, R(*a)), (*a, z), .06)
        s.m.cap(shapely.Polygon([s.A(*p) for p in P]), z, PALE, 'membrane')
    s.sides(lambda t, v: R(t, v)-.5, gaps=(((0, 13),), ((0, 13),)), seats=5)
    for a, b in ((-12.4, -8.3), (8.8, 13.2)): s.wing([(0, 30.2), (13, 29.3), (16.5, 28.9), (20, 28.2), (23, 27.3), (26, 26.2), (29, 24.9), (32.6, 23.3)], a, b, 11, 28, doors=(('b', (a+b)/2),))
    s.hall(16, 38, -8.3, 8.8, 23.9, roof=PALE, col=CONC); [s.zigzag(-50.5, -1, *v) for v in ((-8, -5.2), (5.7, 8.5))]; s.lift(36, -5.9, F(36)+2.5); s.lift(36, 6.5, F(36)+2.5)
    return s, 'Holdom station', '4dd4605c', {}

def sperling():
    """2002: a long roof folded like open wings over the west half, a lower flat one over the east."""
    s = Station(502626, 5456269, (.9888, -.1494), (-1., 3.9), 27.6, (-66, 76), [(-39.5, 51, -7.4, -2.35), (-39.5, 51, 5.25, 9.8)]); s.guideway(); F = s.floor; s.posts((-60, -30, -10, 12, 34, 56, 70), (1.45,), head=(-6.8, 9.3), r=1., sides=14, deep=1.5)
    H = lambda t: float(np.interp(t, (-41, -3, 11.5), (35.2, 33.5, 34.2)))
    for a, b in ((-41, -3), (-3, 11.5)): s.box3(a, b, -8, 10.6, (H(a)-.45, H(b)-.45), (H(a), H(b)), FRAME, 'steel', top=PALE); s.flat(a, b, -7.9, 10.5, H(a)-.46, H(b)-.46, WOOD, 'oak', -1)
    s.box3(10.5, 51.5, -7.4, 9.8, 32.3, 32.7, FRAME, 'steel', top=PALE); s.flat(10.6, 51.4, -7.3, 9.7, 32.29, 32.29, WOOD, 'oak', -1); h = lambda t, v=0: H(t)-.5 if t < 10.6 else 32.25
    for t in [*np.arange(-38.5, 10, 6.), *np.arange(14, 51, 6.)]:
        s.tube((t, -7.6, h(t)-.18), (t, 10., h(t)-.18), .19, WOOD, 'oak', 4)
        for v, f in ((-6.4, -1), (8.9, 1)): s.tube((t, v, F(t)), (t, v, h(t)-1.6), .15); [s.tube((t, v, h(t)-1.6), (t, v+x, h(t)-.3), .09) for x in (-1.2*f*f, 1.2, -f*3.4)]
    s.sides(h, gaps=(((-22.4, -17.6), (-3, 6)), ((-22.4, -17.6), (-3, 6))), seats=5)
    for a, b, l in ((-11.5, -7.5, -11.), (9.9, 14, 14.2)): s.wing([(-20, 25.4), (-13, 25.4), (-2.5, 31.7), (6, 31.7)], a, b, -1, -16, doors=(('l' if a < 0 else 'r', -16.95, 1.9),)); s.lift(-20, l if l > 0 else -9.6, 32.7, w=1.9, l=2.)
    s.hall(-24, -8, -7.3, 9.7, 25.4, roof=PALE, col=CONC); s.flight(45.5, F(45), 28, s.g(28, -8.2), -9.1, -7.6); s.box3(45.5, 47.5, -9.1, -7.3, F(46)-.3, F(46), CONC); s.tube((46.5, -8.8, s.g(46, -9)-.5), (46.5, -8.8, F(46)-.3), .15)
    return s, 'Sperling–Burnaby Lake station', 'aee0da57', {}

def lakecity():
    """2003: a tilted plane of boards on leaning posts, cut on the skew, floats over the west end; low roofs and a three-cornered porch in the east."""
    s = Station(504440, 5455762, (.9899, -.1417), (-2.7, 2.1), 60.4, (-70, 72), [(-45, 44, -8.2, -4.05), (-45, 44, 3.45, 7.8)]); s.guideway(); F = s.floor; s.posts((-60, -40, -20, 0, 20, 44, 64), (-.3,), head=(-7.6, 7.3), r=1., sides=14, deep=1.5)
    C = np.array([[(-35, -9.7, 68.1), (-50, 10, 70.)], [(17, -9.7, 66.75), (11.5, 8.6, 68.4)]], float)
    for i in (0, 1):
        for j in (0, 1): t, v = C[i, j, :2]; k = (abs(s.t-t+np.sign(-t)*-2.) < 2) & (abs(s.v-v+np.sign(v)*1.5) < 1.2) & (s.z > 66) & (s.z < 71); C[i, j, 2] = np.median(s.z[k]) if k.sum() > 5 else C[i, j, 2]
    P = lambda u, w: (C[0, 0]*(1-u)+C[1, 0]*u)*(1-w)+(C[0, 1]*(1-u)+C[1, 1]*u)*w; Q = lambda u, w: (lambda p: s.A(*p))(P(u, w)); surf(s.m, Q, 10, 4, .42, PALE, WOOD, FRAME); print('  corners', C[:, :, 2].round(2).tolist())
    for u in np.linspace(.03, .97, 11): a, b = P(u, .02), P(u, .98); s.tube((a[0], a[1], a[2]-.6), (b[0], b[1], b[2]-.6), .2, WOOD, 'oak', 4)
    for u in np.linspace(.08, .92, 6):
        for w, v, x in ((.13, -7.7, 1), (.83, 7.3, -1)): p = P(u, w); t = p[0]; [s.tube((t, v, F(t)), (t+k, p[1]+x*.8, P(min(max(u+k/52, 0), 1), w)[2]-.6), .11) for k in (-1.8, 1.8)]
    for t0, t1, v0, v1 in ((17, 44, -8.4, -2.7), (11.5, 44, 1.2, 7.9), (-46, -36, -9, -2.6)): s.box3(t0, t1, v0, v1, 65., 65.3, WHITE, 'metal', top=PALE); [s.tube((t, -7.8 if v0 < 0 else 7.3, F(t)), (t, -7.8 if v0 < 0 else 7.3, 65.1), .11) for t in np.arange(t0+1.5, t1, 5.)]
    for t in np.arange(19, 40, 5.): s.tube((t, -2.8, 65.1), (t, 1.3, 65.1), .1)
    s.sides(lambda t, v: 64.9 if t > 17 else 65.4, lit=(-34, 43), gaps=(((6.5, 16),), ((6.5, 16),)), seats=5)
    for a, b in ((-12.9, -8.3), (7.9, 12.2)): s.wing([(6.5, 65.3), (15.5, 65.3), (38, 58.4), (41, 58.4)], a, b, 14, 34, doors=(('b', (a+b)/2),))
    tri = [(38, -13.3), (58.7, -20.6), (45.9, 11.4), (38, 12.2)]; zt = lambda t, v: 58.2+max(0, -v-6)*.115; T_ = [(*p, zt(*p)) for p in tri]; g = lambda t, v: s.g(t, v)-.3
    for a, b, c in ((0, 1, 3), (1, 2, 3)): s.m.tri(*[s.A(*T_[k]) for k in (a, b, c)], PALE, 'membrane', (0, 0, 1)); s.m.tri(*[np.array(s.A(*T_[k]))-(0, 0, .4) for k in (a, b, c)], WOOD, 'oak', (0, 0, -1))
    for a, b in zip(T_, T_[1:]+T_[:1]): s.quad([(a[0], a[1], a[2]-.4), (b[0], b[1], b[2]-.4), b, a], FRAME, 'steel', (b[1]-a[1], a[0]-b[0], 0))
    for a, b, *p in (((38, -12.6), (49.5, -12.6)), ((49.5, -12.6), (45.3, 11), *[(lerp(49.5, 45.3, x), lerp(-12.6, 11, x)) for x in (.14, .8)]), ((45.3, 11), (38, 11.6))): s.wall(b, a, g, lambda t, v: zt(t, v)-.4, [(*q, s.g(*q)) for q in p], bay=2.5, rows=(2.7,), both=False)
    [s.tube((t, v, g(t, v)), (t, v, zt(t, v)-.4), .14) for t, v in ((56.5, -19), (51, -17.2))]; return s, 'Lake City Way station', '38761b64', {}

def production():
    """2002: a roof like a wave, high on the mountain side and falling over both tracks to a turned-up edge, cut across by a glass box."""
    s = Station(505959, 5455631, (.9789, -.2042), (-5.9, 5.2), 48.45, (-72, 70), [(-43, 46, -4.5, 3.8)]); s.guideway(walk=False); F = s.floor; s.platform(0, holes=[(-28, -14, -1.8, 1.1, 'b'), (16, 28, -1.8, 1.1, 'b')]); s.posts((-46, -26, -10, 12, 30, 48, 62), (-5.4, 4.7), head=(-7.8, 7.1), r=.75, deep=1.3)
    R = s.roof(np.r_[-45.5, -44.3, span(-42.5, 42, 9), 43.7, 45], [-9.7, -9, -8.2, -7.2, -6.4, -5.3, -3.8, -2, 0, 2.6, 5.2, 7.4, 8.8, 9.7, 10.8], (lambda t, v: np.interp(v, (-9, -4, 0, 9, 11), (56.4, 55.7, 54.9, 53.6, 53.6)), lambda t, v: np.interp(v, (-9, -4, 0, 9, 11), (59., 57.6, 56.6, 55.4, 55.9))), (.3, .01)); print('  roof', round(R.miss, 3), R.Z.round(1)[5].tolist()); R.draw(.35, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    B = np.arange(-41, 43, 6.); R.ribs(B, .5, .17, WHITE, 'steel')
    for t in B:
        if not (-29 < t < -13 or 15 < t < 30): z = R(t, -.4)-.5; s.tube((t, -.4, F(t)), (t, -.4, z-3.2), .2); [s.tube((t, -.4, z-3.2), (t, v, R(t, v)-.45), .11) for v in (-7, -3.4, 2.8, 6.6)]
        else: [s.tube((t, v, F(t)), (t, v*2.2, R(t, v*2.2)-.45), .13) for v in (-3.3, 2.6)]
    for v0, v1, z0, z1 in ((-10, 13, 59.9, 56.8),):                                                                                                      # the box over the lifts
        for t, k in ((-3.8, -1), (8.8, 1)):
            for a, b in zip(np.linspace(v0, v1, 9)[:-1], np.linspace(v0, v1, 9)[1:]): h = lambda v: lerp(z0, z1, (v-v0)/(v1-v0)); s.quad([(t, a, R(t, a)-.2), (t, b, R(t, b)-.2), (t, b, h(b)), (t, a, h(a))], GLASS, 'hall', (k, 0, 0)); s.tube((t, b, R(t, b)), (t, b, h(b)), .05, FRAME, sides=4)
        for v, k, z in ((v0, -1, z0), (v1, 1, z1)): s.glaze(*(((8.8, v), (-3.8, v)) if k < 0 else ((-3.8, v), (8.8, v))), R(0, v)-.5, z, 2.1, both=False)
        s.quad([(-4., v0-.2, z0), (9., v0-.2, z0), (9., v1+.2, z1), (-4., v1+.2, z1)], ZINC, 'metal', (0, 0, 1)); s.quad([(-4., v0-.2, z0-.15), (9., v0-.2, z0-.15), (9., v1+.2, z1-.15), (-4., v1+.2, z1-.15)], WOOD, 'oak', (0, 0, -1)); [s.quad([(t, v0-.2, z0-.15), (t, v1+.2, z1-.15), (t, v1+.2, z1), (t, v0-.2, z0)], FRAME, 'steel', (k, 0, 0)) for t, k in ((-4, -1), (9, 1))]; [s.quad([(-4, v, z-.15), (9, v, z-.15), (9, v, z), (-4, v, z)], FRAME, 'steel', (0, k, 0)) for v, k, z in ((v0-.2, -1, z0), (v1+.2, 1, z1))]
    s.lift(2.4, -.4, F(2)+2.8, w=1.4, l=1.6); h = lambda t, v: R(t, v)-.8; [s.lamps(-40, 42, v, h, 6.) for v in (-3, 2.2)]; [s.bench(t, -.4) for t in (-38, -9, 9, 33, 41)]
    for t in (-43, 46): s.glaze((t, -4.2), (t, 3.5), F(t), F(t)+1.15, 1.6, mat='glass')
    z = 41.97; s.hall(-38, -7, -12.6, 6.9, 46.1, roof=PALE, col=CONC, rows=(3,), wells=[s.down(-14, -1, -1.6, .9, -26.6, z)], floor=z, doors=(('l', -35.5),)); s.hall(-4, 15.5, -8.2, 6, 46., roof=PALE, col=CONC, rows=(3,), open_='b', wells=[s.down(28, -1, -1.6, .9, 14, z)], floor=z, doors=(('l', 0),)); [s.glaze((15.5, a), (15.5, b), s.low(-4, 15.5, -8.2, 6)-.3, 45.5, rows=(3.3,), both=False) for a, b in ((6, 1.1), (-1.8, -8.2))]          # the second stair clear of the column at 12, whose head shut it; s.zigzag(46, 1, .8, 3.6)
    return s, 'Production Way–University station', '91cbe0e8 c32edc8a', {}

def lougheed():
    """2002, where the lines part: a white tent-like roof with four masts over the platform in the middle, a plain one over the third track's platform beside it."""
    s = Station(507509, 5455081, (.7676, -.6409), (-7.7, -4., 5.35), 50.1, (-112, 92), [(-69.5, 46, -14.6, -9.05), (-72.5, 49.5, -2.65, 4.)], reach=128); s.guideway(); F = s.floor; s.platform(0, holes=[(-68.5, -58, -14.2, -11.4, 'b')]); s.platform(1, holes=[(-64, -53, -.8, 2.1, 'b'), (30, 41, -.8, 2.1, 'b')])
    s.posts((-102, -84, -68, -44, -16, 6, 28, 50, 72, 86), (-7.7, 1.5), head=(-9.6, 7.2), r=.9, sides=12, deep=1.3); s.posts((-58, -16, 8, 30), (-13.2,), top=s.bed(0)-1.9, head=(-14.4, -7), r=.5)
    e = lambda t: max(.02, min(1., (t+103.5)/13, (79.5-t)/13))**.6; c = 1.15; V = lambda t: c+np.array([-1, -.8, -.6, -.4, -.24, -.12, 0, .12, .24, .4, .6, .8, 1])*6.2*e(t); T = np.array(sorted({*np.linspace(-103.4, -90, 5), -87.5, *np.linspace(-84, 64, 28), -62.5, -12.5, 37.5, 67, 71, 75, 79.4}))
    R = s.roof(T, V, (55.2, lambda t, v: 58.9+3.4*np.exp(-abs(v-c)/2)), (.12, .03), crease=((), (6,))); print('  roof', round(R.miss, 3), R.Z.round(1)[:, 6].tolist()); R.draw(.22, (226, 228, 226), WHITE, WHITE, ('membrane', 'metal', 'steel')); B = np.arange(-86, 68, 7.5); R.ribs(B, .4, .11, WHITE, 'steel')
    for t, z in ((-87.5, 62.6), (-62.5, 63.9), (-12.5, 64.6), (37.5, 63.4), (67, 63.2)):
        inside = -72 < t < 49; s.tube((t, c, F(t) if inside else s.bed(t)-1.9), (t, c, z), .24, r1=.09); [s.tube((t, c, z-.7), (t+x, c+y, R(t+x, c+y)+.05), .03, FRAME, sides=3) for x in (-9, 9) for y in (-3.6, 3.6)]
    for t in B:
        if -72 < t < 49 and not (-66 < t < -51 or 28 < t < 43): z = R(t, c)-.6; s.tube((t, c, F(t)), (t, c, z-2.6), .15); [s.tube((t, c, z-2.6), (t, c+x, R(t, c+x)-.42), .09) for x in (-3.8, 3.8)]
        elif -72 < t < 49: [s.tube((t, v, F(t)), (t, w, R(t, w)-.42), .12) for v, w in ((-.95, -2.8), (2.25, 4.9))]
    q = lambda t, v: 54.8+(v+14.3)*.13+(-t-10)*.004; s.quad([(-74, -14.5, q(-74, -14.5)), (48.5, -14.5, q(48.5, -14.5)), (48.5, -7.2, q(48.5, -7.2)), (-74, -7.2, q(-74, -7.2))], PALE, 'membrane', (0, 0, 1)); s.quad([(-74, -14.5, q(-74, -14.5)-.35), (48.5, -14.5, q(48.5, -14.5)-.35), (48.5, -7.2, q(48.5, -7.2)-.35), (-74, -7.2, q(-74, -7.2)-.35)], WHITE, 'metal', (0, 0, -1))
    for v, f in ((-14.5, -1), (-7.2, 1)): s.side(-74, 48.5, v, (q(-74, v)-.35, q(48.5, v)-.35), (q(-74, v), q(48.5, v)), WHITE, 'steel', f)
    for t in np.arange(-70, 46, 7.5): s.tube((t, -13.8, F(t)), (t, -13.8, q(t, -13.8)-.3), .12); s.tube((t, -13.8, 53.2), (t, -8, q(t, -8)-.4), .08)
    s.screen(-57, 33, -14.45, 2.3, rows=(1.1,)); s.lamps(-68, 44, -11.6, lambda t, v: q(t, v)-.45, 7.5); [s.lamps(-68, 46, c+x, lambda t, v: R(t, v)-.6, 7.5) for x in (-2, 2)]; [s.bench(t, -13.4) for t in (-48, -32, -8, 8, 24)]; [s.bench(t, c+.2) for t in (-44, -30, 3, 18)]
    s.hall(-72, -60, -19, -14.6, 55.3, F(-66), roof=PALE, col=WHITE, band=.3, over=.1); s.hall(34.5, 47, -21.4, -14.6, 54.7, roof=PALE, col=WHITE, rows=(3, 6, 9), open_='rb'); s.box3(34.5, 47, -21.3, -14.6, F(40)-.5, F(40), CONC, top=FLOOR); s.box3(-95, -73, -19, -9.3, 50.3, 51., CONC, top=FLOOR); [s.tube((t, v, s.g(t, v)-.5), (t, v, 50.4), .4, CONC, 'cast', 8) for t in (-92, -77) for v in (-17.6, -10.6)]; s.glaze((-73, -19), (-95, -19), 51., 52.1, 2.4, mat='glass')
    s.slope(47, 62, -21.4, -14.6, [(47, 54.6), (62, 51.)], lambda t, v: float(np.interp(t, (47, 62), (49.5, 47))), ZINC, .25, 'lrb'); s.ways(61, 47.6, 47, F(46), -19.6, -16.4); s.slope(62, 78, -20.5, -14.6, [(62, 50.6), (78, 48.6)], None, ZINC, .25, 'lr')
    s.hall(8, 44, -6.5, 7, 47.4, roof=PALE, col=CONC, rows=(3,), wells=[s.down(41, -1, -.6, 1.9, 26, max(43.4, s.g(26, 0)))]); s.hall(-73, -52, -14.6, 7, 47.8, roof=PALE, col=CONC, rows=(3,), wells=[s.down(-53, -1, -.6, 1.9, -68, 41.75), s.down(-58.2, -1, -14, -11.6)], doors=(('a', .65, 41.75), ('b', 4.5, 41.75))); s.box3(-73, -52, -1.2, 7, 40.4, 41.75, CONC, top=FLOOR, bottom=False)
    return s, 'Lougheed Town Centre station', 'd29d9fba', {}

def burquitlam():
    """2016: flat roofs on steel frames over each platform, higher ones over the entrances."""
    s = Station(508014, 5456516, (.6528, .7576), (-1.95, 3.25), 116.1, (-92, 46), [(-67.5, 17, -7.6, -3.3), (-67.5, 17, 4.6, 9.4)]); s.guideway(); F = s.floor; s.posts((-78, -58, -38, -18, 2, 22, 38), (.65,), head=(-7.2, 9), r=.95, sides=14, deep=1.5)
    for v0, v1 in ((-8.3, -1.1), (2.8, 10.1)): s.box3(-68, -17, v0, v1, 120.55, 120.95, WHITE, 'metal', top=PALE); s.flat(-67.9, -17, v0+.1, v1-.1, 120.54, 120.54, WOOD, 'oak', -1)
    for v0, v1 in ((-13.6, -5.2), (6.2, 14.6)): s.box3(-17, 18, v0, v1, 122.05, 122.5, WHITE, 'metal', top=PALE); s.flat(-16.9, 17.9, v0+.1, v1-.1, 122.04, 122.04, WOOD, 'oak', -1)
    for t in np.arange(-65.5, 17, 5.5):
        z = 120.55 if t < -17 else 122.05
        for v, x in ((-7.2, 2.6), (9., -2.6)): s.tube((t, v, F(t)), (t, v, z), .13); s.tube((t, v, z-1.5), (t, v+x, z), .08)
        if t < -17: s.tube((t, -1.2, 120.6), (t, 2.9, 120.6), .1)
    s.sides(lambda t, v: 120.45 if t < -17 else 121.9, gaps=(((2.3, 16.7),), ((2.3, 16.7),)), seats=5)
    for a, b, k in ((-13.4, -7.6, 'r'), (9.4, 14.4, 'l')): s.hall(-16.5, 17.5, a, b, 122.04, roof=PALE, col=WHITE, band=.3, over=0, rows=(3, 6, 9), open_=k); s.ways(-14, s.g(-14, a)+.1, 2, F(2), a+.5, a+3.7); s.box3(2, 17, a, b, F(8)-.5, F(8), CONC, top=FLOOR)
    s.hall(17.6, 26, -7, 7, 113.2, roof=PALE, col=CONC); [s.zigzag(-67.5, -1, *v) for v in ((-7.4, -4.6), (6.4, 9.2))]; return s, 'Burquitlam station', '4ad38f0a 8fd23a02', {}

def sapperton():
    """1989: roofs like open butterfly wings with the valley over the tracks, and a tall glass hall over the stairs, reached by a footbridge from the hospital's side."""
    s = Station(508049, 5452427, (.6098, .7926), (-3.55, 1.3), 17., (-90, 56), [(-65.5, 18, -8.9, -4.9), (-65.5, 18, 2.65, 6.7)]); s.guideway(); F = s.floor; s.posts((-80, -56, -36, -12, 8, 30, 46), (-3.55, 1.3), head=(-8.4, 6.2), r=.75, deep=1.3)
    R = s.roof(span(-66, -1, 13), [-9.9, -9, -7.5, -6, -4.5, -3.3, -2.4, -1.7, -1.1, -.5, .4, 1.4, 2.6, 4, 5.6, 6.8, 7.5], (lambda t, v: 20.2+abs(v+1.1)*.12, 23.4), (1., .03), crease=((), (8,))); print('  roof', round(R.miss, 3), R.Z.round(1)[2].tolist()); R.draw(.25, ZINC, WHITE, FRAME, ('metal', 'metal', 'steel'), cols=[(0, 6), (10, 16)])
    for i in range(len(R.T)-1):                                                                                                                          # the valley over the tracks is glass
        for j in range(6, 10): q = [(R.T[x], R.W[x, y], R.Z[x, y]-.06) for x, y in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))]; s.quad(q, GLASS, 'hall', (0, 0, 1)); s.quad([(a, b, c-.06) for a, b, c in q], CLEAR, 'glass', (0, 0, -1))
    B = np.arange(-63.5, -2, 6.); R.ribs(B, .36, .1, WHITE, 'steel')
    for t in B: [(s.tube((t, o, F(t)), (t, o, R(t, o)-.3), .14), s.tube((t, o, 20.), (t, i, R(t, i)-.35), .09)) for o, i in ((-7.9, -4.6), (5.8, 2.4))]
    for v in (-9.8, -1.1, 7.4): s.tube((-66, v, R(-66, v)-.15), (-1, v, R(-1, v)-.15), .1)
    s.sides(lambda t, v: 20.4 if t < -1 else 26., gaps=(((-1.5, 18),), ((-1.5, 18),)), seats=5, lamp=6., ends='a')
    s.box3(-1.5, 33.5, -13.5, 11.7, 26.4, 26.8, WHITE, 'metal', top=PALE); [s.quad([(0, v, 26.8), (32.5, v, 26.8), (32.5, -1.1, 27.5), (0, -1.1, 27.5)], GLASS, 'hall', (0, f, 1)) for v, f in ((-3.6, -1), (1.4, 1))]; [s.m.tri(s.A(t, -3.6, 26.8), s.A(t, 1.4, 26.8), s.A(t, -1.1, 27.5), WHITE, 'metal', (*(s.d*f), 0)) for t, f in ((0, -1), (32.5, 1))]; g = lambda t, v: s.g(t, v)-.4                                       # the hall
    for a, b, *p in (((33, -13), (-1, -13), (31, -13, 21.5, 3.6)), ((-1, 11.3), (33, 11.3))): s.wall(a, b, g, 26.4, p, bay=2.9, rows=(4, 8, 12, 16), both=False)          # open to the footbridge
    for t, k in ((-1, 0), (33, 1)):
        for a, b, z in ((-13, -8.9, 17.4), (-8.9, -6.4, 17.4 if k else F(t)+2.7), (4., 6.7, 17.4 if k else F(t)+2.7), (6.7, 11.3, 17.4)): s.glaze(*(((t, a), (t, b)) if k == 0 else ((t, b), (t, a))), z, 26.4, 2.4, rows=(4, 8), both=False)      # the freight tracks run through below, the platforms go in under the glass
        s.glaze(*(((t, -6.4), (t, 4.)) if k == 0 else ((t, 4.), (t, -6.4))), 21.6, 26.4, 2.6, rows=(2.4,), both=False)
    s.box3(28.8, 33, -13, 11.3, 21.2, 21.5, CONC, top=FLOOR); s.box3(-1, 28.8, -12.9, -8.9, 17.45, 18., CONC, top=FLOOR); s.box3(-1, 28.8, 6.7, 11.2, 17.45, 18., CONC, top=FLOOR); s.ways(18, F(18), 28.8, 21.5, -8.8, -5.8); s.ways(18, F(18), 28.8, 21.5, 3.4, 6.4); [s.tube((t, v, g(t, v)), (t, v, 26.5), .22) for t in (6, 15, 24) for v in (-12.4, 10.7)]
    s.box3(29, 33, -21, -13, 21.1, 21.5, CONC, top=FLOOR); s.box3(28.8, 33.2, -21, -13.5, 24.8, 25.1, WHITE, 'metal', top=PALE); [s.glaze(*(((t, -21), (t, -13)) if k else ((t, -13), (t, -21))), 21.5, 24.8, 2.4, rows=(1.1,)) for t, k in ((29.1, 1), (32.9, 0))]; s.lift(31, -23.1, 25.1, w=2, l=2); s.door(31, -20.95, 0, -1, 21.5)          # the bridge goes on to the hospital, but nothing is drawn there: a lift tower, invented
    [s.zigzag(-65.5, -1, *v) for v in ((-8.8, -6.2), (3.6, 6.4))]
    return s, 'Sapperton station', 'a9f54066', {'across': [(-90, 0, -7., 6.8), (-4, 36, -21., 11.5), (16, 56, -7., 6.8)]}

def braid():
    """1989: one roof pitched to one side over both tracks, on frames that reach out past it; a lower terrace and porch towards the bus loop."""
    s = Station(508536, 5453376, (.1506, -.9886), (-1.4, 3.6), 17.4, (-90, 46), [(-62.5, 15.5, -7.4, -2.75), (-62.5, 15.5, 4.95, 7.9)]); s.guideway(); F = s.floor; s.posts((-80, -56, -28, -10, 12, 36), (-1.4, 3.6), head=(-7, 7.6), r=.75, deep=1.3)
    R = s.roof(span(-63.5, 21.5, 17), [-8., -5, -2, 1.9, 3., 6, 9.], (22.2, 26.4), (2., .3)); print('  roof', round(R.miss, 3), R.Z.round(1)[2].tolist()); R.draw(.35, ZINC, WHITE, FRAME, ('metal', 'metal', 'steel'), cols=[(0, 3), (4, 6)]); s.quad([(a, b, R(a, b)-.1) for a, b in ((-63.5, 1.9), (21.5, 1.9), (21.5, 3.), (-63.5, 3.))], GLASS, 'hall', (0, 0, 1)); s.quad([(a, b, R(a, b)-.14) for a, b in ((-63.5, 1.9), (21.5, 1.9), (21.5, 3.), (-63.5, 3.))], GLASS, 'hall', (0, 0, -1))
    for t in np.arange(-60.5, 20, 5.):
        s.tube((t, -10, R(t, -8)-.1), (t, 9.2, R(t, 9)-.6), .16); s.tube((t, -6.9, F(t) if t < 15 else 17), (t, -6.9, R(t, -6.9)-.5), .15); s.tube((t, 7.4, F(t) if t < 15 else 17), (t, 7.4, R(t, 7.4)-.5), .15); s.tube((t, -10, R(t, -8)-.15), (t, -6.9, 21.8), .08); s.tube((t, 7.4, 21), (t, 4.6, R(t, 4.6)-.5), .08)
    s.tube((-63.5, 9.1, R(-60, 9)-.4), (21.5, 9.1, R(20, 9)-.4), .18, FRAME); s.sides(lambda t, v: R(t, v)-.8, gaps=(((4.2, 15.5),), ((-19, 12),)), seats=5)
    y = [s.g(t, -9)+.08 for t in (-14, 18)]; s.hall(-14, 18, -11, -7.4, 21.6, roof=PALE, col=PALE, rows=(3, 6, 9), open_='r', floor=y, doors=(('l', -12.6),)); s.ways(-11, lerp(*y, 3/32), 4, F(4), -10.8, -7.8); s.box3(4, 17.8, -10.9, -7.4, F(10)-.5, F(10), CONC, top=FLOOR); tri = [(-19, 8), (-19, 11.6), (8.2, 21.6), (11.8, 11.8), (12.5, 8)]; z = 21.4; s.m.cap(shapely.Polygon([s.A(*p) for p in tri]), z, PALE, 'membrane'); g = lambda t, v: s.g(t, v)-.4
    s.m.cap(shapely.Polygon([s.A(*p) for p in tri]), (y := s.g(12, 10)+.07), FLOOR, 'cast')
    for a, b in zip(tri, tri[1:]+tri[:1]): s.quad([(*a, z-.45), (*b, z-.45), (*b, z), (*a, z)], PALE, 'cast', (b[1]-a[1], a[0]-b[0], 0)); a[1] == b[1] == 8 or s.glaze(b, a, y+2.6 if a == tri[3] else g, z-.45, 2.6, rows=(3, 6, 9), both=True)          # open at the foot of the stair, under the porch
    low = [(-28, 9.4), (-19.2, 12), (8.6, 22.4), (16, 26.5), (20.5, 9.4), (12.8, 9.4), (12, 12), (8.6, 22)]; zl = lambda t: float(np.interp(t, (-28, 21), (15.7, 18.3)))
    for P in ([(-28, 9.4), (15, 26), (8.4, 21.8), (-19.2, 11.8)], [(8.4, 21.8), (15, 26), (21, 9.4), (12.6, 9.4)]): Q = [(*p, zl(p[0])) for p in P]; s.quad(Q, ZINC, 'metal', (0, 0, 1)); s.quad([(a, b, c-.3) for a, b, c in Q], WHITE, 'metal', (0, 0, -1)); [s.quad([(*a[:2], a[2]-.3), (*b[:2], b[2]-.3), b, a], FRAME, 'steel', ((a[0]+b[0])/2-3, (a[1]+b[1])/2-14, 0)) for a, b in zip(Q[:2], Q[1:3])]
    for t, v in ((-22, 11.6), (-10, 16.2), (2, 20.8), (14, 25), (17.5, 18), (19.8, 11)): s.tube((t, v, g(t, v)), (t, v, zl(t)-.2), .14)
    s.ways(11.7, y, -10, F(-10), 9., 12.); s.box3(-18, -10, 7.9, 12, F(-14)-.5, F(-14), CONC, top=FLOOR); s.lift(-15.5, 9.6, F(-15)+2.7); [s.zigzag(-62.5, -1, *v) for v in ((-7.2, -4.5), (5.1, 7.8))]
    return s, 'Braid station', '381e0761', {}

def metrotown():
    """Rebuilt 2018 round the platform of 1985: the hoops stay in the middle, and at each end a long house with a swept glass light stands over the new stairs."""
    s = Station(499719, 5452561, (.8198, -.5726), (-2.4, 6.7), 143.2, (-118, 114), [(-50, 53, -1, 5.3)], reach=130); s.guideway(walk=False); F = s.floor; s.platform(0); s.posts((-108, -84, -65, -39, -19, 1, 21, 41, 67, 84, 104), (-2.4, 6.7), head=(-3.8, 8.1), r=.65, deep=1.1); c = 2.15
    s.box3(-40, 42, -1.6, 6.5, 147.6, 148., WHITE, 'metal', top=PALE); H = range(-39, 42, 10)
    for t in H: s.hoop(t, -5., 9.9, 148.8, s.bed(t)-.6, turn=1.2, deep=.55); s.tube((t, c, F(t)), (t, c, 147.7), .13)
    for v, f in ((-4.7, 1), (9.6, -1)): s.glaze(*(((-39, v), (41, v)) if f < 0 else ((41, v), (-39, v))), lambda t, w: s.bed(t)+.8, lambda t, w: s.bed(t)+3.4, 2.5, rows=(1.3,), mat='glass')
    for t0, t1, K, zc, e0, e1, g0 in ((-102.5, -42, (-99, -93, -87, -79, -71, -65.5, -60, -52, -44), (148.9, 146.3, 145., 146.6, 149., 151.2, 151.9, 151., 148.9), -50, -73, None), (42, 100, (46, 52, 58, 64, 70, 77, 84, 90, 96), (148.9, 150.7, 151.3, 150.8, 149., 146.5, 145., 146.2, 148.9), 53, 70, 134.1)):
        for v0, v1 in ((-4.1, -.8), (5.3, 8.7)): s.box3(t0, t1, v0, v1, 147.4, 147.9, PALE, 'metal', top=PALE)
        for a, b in ((t0, min(K)), (max(K), t1)): s.box3(a, b, -.8, 5.3, 147.4, 147.9, PALE, 'metal', top=PALE)
        for v, f in ((-.8, -1), (5.3, 1)): s.side(min(K), max(K), v, 147.9, 149., WHITE, 'steel', f)
        T = np.linspace(min(K), max(K), 17); Z = CubicSpline(K, zc)(T); m = lambda i, w: (T[i], c+w*3.05, lerp(149., Z[i], 1-abs(w)**1.35))                    # the light: its middle line sweeps from a ridge down to a keel
        for i in range(16):
            for a, b in ((-1, -.5), (-.5, 0), (0, .5), (.5, 1)): q = [m(i, a), m(i+1, a), m(i+1, b), m(i, b)]; s.quad(q, GLASS, 'hall', (0, 0, 1)); s.quad([(p[0], p[1], p[2]-.05) for p in q], CLEAR, 'glass', (0, 0, -1))
            for w in (-1, 0, 1): s.tube(m(i, w), m(i+1, w), .09 if w == 0 else .07, WHITE, sides=4)
        for i in range(0, 17): [s.tube(m(i, a), m(i, b), .05, WHITE, sides=4) for a, b in ((-1, -.5), (-.5, 0), (0, .5), (.5, 1))]
        for t in np.arange(t0+2, t1, 6.4):
            for v in (-4.3, 8.9): s.tube((t, v, s.bed(t)-.4), (t, v, 147.5), .13)
            s.tube((t, -4.3, 147.25), (t, 8.9, 147.25), .12) if not min(K)+1 < t < max(K)-1 else [s.tube((t, a, 147.25), (t, b, 147.25), .12) for a, b in ((-4.3, -.8), (5.3, 8.9))]
        for v, f in ((-4.3, 1), (8.9, -1)): s.glaze(*(((t0+2, v), (t1-2, v)) if f < 0 else ((t1-2, v), (t0+2, v))), lambda t, w: s.bed(t)+.8, lambda t, w: s.bed(t)+2.3, 3.2, mat='glass')
        x = 1 if e1 > e0 else -1; g = s.g(e1, c)+.12 if g0 is None else g0; far = t1-4 if x > 0 else t0+4; gf = s.g(far, c)+.12 if g0 is None else g0; s.box3(*sorted((e1-x*.5, far)), -.9, 5.4, *((np.array((g, gf)[::x])-k) for k in (.5, 0)), CONC, top=FLOOR, bottom=False); s.ways(e1, g, e0+x*3, F(e0), 2.2, 4.4); s.ways(e1, g, e0+x*3, F(e0), -.4, 1.8); s.box3(*sorted((e0, e0+x*3)), -1, 5.3, F(e0)-.5, F(e0), CONC, top=FLOOR)
        lo = lambda t, v: float(np.interp(t*x, ((e0+x*3)*x, e1*x), (F(e0)-.7, g-.3)))                                                        # glass from the stair up to the roof, between it and the tracks
        for v, f in ((-.9, -1), (5.4, 1)): p, q = (e0+x*.2, v), (far, v); s.wall(*((p, q) if (x > 0) == (f > 0) else (q, p)), lambda t, w: lo(t, w) if t*x < e1*x else s.g(t, w)-.3, 147.4, [(e1+x*8, v)][:f > 0], gf, bay=3.2, rows=(3., 6., 9.))
        a, b = sorted((e1+x*1.5, far)); out = e1+x*8; s.box3(out-1.6, out+1.6, 5.4, 8.9, gf-.5, gf, CONC, top=FLOOR, bottom=False); s.wall(*(((far, -.9), (far, 5.4)) if x < 0 else ((far, 5.4), (far, -.9))), lambda t, v: s.g(t, v)-.3, 147.4, [(far, c)], gf, bay=2.1, rows=(3., 6., 9.)); zr = s.bed(a)-2.3
        for u, w, k in ((-4.6, -.9, -1), (5.4, 8.8, 1)): s.box3(a, b, u, w, zr-.3, zr, PALE, 'cast', bottom=True); o = u if k < 0 else w; s.wall(*(((b, o), (a, o)) if k < 0 else ((a, o), (b, o))), lambda t, v: s.g(t, v)-.3, zr-.3, [(out, o)][:k > 0], gf, bay=2.6, rows=(2.7, 5.4), both=False)
        s.bench(e0-x*6, c)
    s.hall(-35, 0, -3, 7.2, 137.8, roof=PALE, col=CONC, rows=(3,)); [s.lamps(-38, 40, v, lambda t, w: 147.55, 6.) for v in (.2, 4.1)]; [s.bench(t, c) for t in (-24, -14, -4, 6, 16, 26, 36)]; s.lift(-10, c, F(-10)+2.6, 137.); s.lift(12, c, F(12)+2.6)
    # the footbridge across the bus loop to the mall
    arc = [(66.4+3.8*k/6, 140.7+.85*np.sin(np.pi*k/6)) for k in range(7)]; w0, w1 = -54.5, -4.9; s.box3(66.4, 70.2, w0, w1, 137.4, 137.8, CONC, top=FLOOR)
    for (a, z0), (b, z1) in zip(arc[:-1], arc[1:]): s.quad([(a, w0, z0), (b, w0, z1), (b, w1, z1), (a, w1, z0)], ZINC, 'metal', (0, 0, 1)); s.quad([(a, w0, z0-.1), (b, w0, z1-.1), (b, w1, z1-.1), (a, w1, z0-.1)], WHITE, 'metal', (0, 0, -1))
    for t, k in ((66.4, 1), (70.2, 0)): s.glaze(*(((t, w0), (t, w1)) if k else ((t, w1), (t, w0))), 137.8, 140.7, 3.3, rows=(1.1,))
    [s.tube((68.3, v, s.g(68, v)-.8), (68.3, v, 137.5), .5, CONC, 'cast', 10) for v in (-16, -34, -52)]
    return s, 'Metrotown station', 'fbe3a4dc 38f4acd8 7a67e94e 50f2c7a3', {'extra_decks': [((68.3, -6), (68.3, -54))]}

# ---- Vancouver's own that the same parts fit
def nanaimo(): d = np.array([.8433, -.5375]); o = np.array([495925, 5455077.])+d*21+np.array([d[1], -d[0]])*7.725; return beside(*o, d, (-1.93, 2.68), 67.48, (-44, 82), 60, 15.63, False), 'Nanaimo station', '4f92aefe', {}

def joyce():
    s = expo(497691, 5453956, (.846, -.5332), (-4.75, 4.35), 104.85, (-76, 92), (-47.5, 45.5, -3.4, 3.), (-48, 45.5, -4.2, 4.1, 109.6), range(-35, 26, 10), (-7.4, 7.3), 110.3, holes=[(-42, -30, -1.4, 1.2, 'b')]); F = s.floor; s.posts((-64, -48, -22, 10, 34, 58, 80), (-4.75, 4.35), head=(-6.4, 6), r=.65, deep=1.1)
    for v, f in ((-7., 1), (6.9, -1)): s.tube((-46, v, 108.5), (46, v, 108.5), .13)
    s.hall(-45, -17, -3.9, 3.9, 101.95, roof=PALE, col=PALE, wells=[s.down(-30.2, -1, -1.2, 1., -42, 98.02)], floor=98.02, doors=(('l', -43.5), ('r', -43.5))); s.box3(37, 41, -2, 1.5, 109.6, 110.7, WHITE, 'metal', top=PALE)
    for v0, v1 in ((-7.8, -4.1), (4.1, 8.2)): s.box3(-42, -26, v0, v1, 101.7, 102., WHITE, 'metal'); [s.tube((t, v0+.3 if v0 < 0 else v1-.3, s.g(t, v0)-.3), (t, v0+.3 if v0 < 0 else v1-.3, 101.8), .08) for t in (-41, -34, -27)]
    s.hall(20, 91, -7.7, 5.8, 101.3, roof=PALE, col=PALE, wells=[(45.5, F(45), 62, 97.42, -2.6, 1.7)], floor=97.42, doors=(('l', 65),)); s.ways(62, 97.42, 45.5, F(45), -2.4, 1.5); s.slope(45.5, 65.5, -2.9, 2., [(45.5, 110.), (65.5, 110.4)], lambda t, v: float(np.interp(t, (45.5, 55), (F(45)-.6, 101.2))), WHITE, .3, 'lrb', under=PALE, rows=(3, 6)); s.lift(28, -.2, F(28)+2.6)
    return s, 'Joyce–Collingwood station', '24271cc0 30c1a706 3a914d3b e6adce2a', {}

def blades(e, n, d, bed, sp, plats, L, R_, zr, hall, wells, floors, doors):
    """2002, by one hand: two long roofs bent like blades, high over the tracks and falling to the streets, their outer edges swelling where the stairs are. L, R_: the outer edges' plan [(t, v), ...]; wells: the stairs in the platforms; floors: under them, one for each platform (t0, t1, v0, v1, z); doors: as for hall()."""
    s = Station(e, n, d, (-3.02, 1.88), bed, sp, plats); s.guideway(); F = s.floor; s.posts([t for t in np.arange(sp[0]+8, sp[1]-4, 23)], (-.57,), head=(-7.6, 6.6), r=1., sides=14, deep=1.5); s.R = []
    for P, i in ((L, -2.2), (R_, .8)):
        t0, t1 = P[0][0], P[-1][0]; o = lambda t, P=P: float(np.interp(t, *zip(*P))); V = lambda t, i=i, o=o: np.sort(i+(o(t)-i)*np.array([0, .14, .3, .46, .62, .78, .92, 1.])); T = np.array(sorted({*np.linspace(t0, t1, 18), *[p[0] for p in P]})); z = lambda t, v: zr-.0118*(abs(v+.6)-1.5)**2
        q = s.roof(T, V, (lambda t, v: z(t, v)-1., lambda t, v: z(t, v)+.9), (.6, .05)); print('  roof', round(q.miss, 3), q.Z.round(1)[8].tolist()); q.draw(.28, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel')); s.R.append(q); B = np.arange(np.ceil(t0+2.5), t1-1.5, 5.); q.ribs(B, .4, .12, WOOD, 'oak')
        for t in B:
            v = i+(-3.4 if i < 0 else 3.6); w = o(t); k = lerp(F(t), q(t, v), .5)
            u = next((x-.2 if i < 0 else y+.2 for a, b, x, y, _ in wells[i > 0] if a-.4 < t < b+1.6), v+(-1.6 if i < 0 else 1.6))          # beside a stairwell, not before it
            if any(a < t < b for a, b, *_ in plats): s.tube((t, u, F(t)), (t, u, k), .15); [s.tube((t, u, k), (t, x, q(t, x)-.45), .09) for x in (lerp(i, w, .1), lerp(i, w, .82))]
    s.sides(lambda t, v: (s.R[0] if v < 0 else s.R[1])(t, v)-.6, seats=5, holes=wells); s.hall(*hall, bed-2., roof=PALE, col=CONC, rows=(3,), wells=[s.down(b-.2, -1, v0+.15, v1-.15, b-13.5, q[4]) for w, q in zip(wells, floors) for a, b, v0, v1, _ in w], doors=doors); [s.box3(*q[:4], q[4]-1.2, q[4], CONC, top=FLOOR, bottom=False) for q in floors]
    return s
def rupert(): return blades(497594, 5456438, (.9197, .3925), 34.15, (-52, 90), [(-14.5, 66, -9.4, -4.37), (-27, 56.5, 3.23, 8.3)], [(-19, -5), (-16, -10), (-13, -13.5), (21, -13.5), (25.5, -11.6), (63, -11.6), (67, -9.5), (69, -5)], [(-29, 4.5), (-27, 8), (-22.5, 12.2), (10, 12.2), (14, 10), (53, 10), (56, 8), (58, 4.5)], 40.5, (-13, 24, -9.2, 8.1), (((6, 17, -8.9, -6.6, 'b'),), ((-6, 5, 5.5, 7.8, 'b'),)), ((-13, 10, -9.2, -5.5, 27.95), (-13, 6, 3, 8.1, 26.75)), (('l', .6, 27.95), ('r', -11.2, 26.75))), 'Rupert station', '5ccd11df', {'across': (-10., 9.)}
def renfrew(): return blades(496709, 5456242, (.9792, .2028), 38.1, (-78, 64), [(-53, 32, -9, -4.37), (-44, 40.5, 3.23, 7.6)], [(-57, -9.6), (-40, -11), (-20, -12.3), (0, -13.7), (12, -13.8), (32, -12.5), (34, -8)], [(-47, 3), (-45, 8.2), (-20, 10.6), (0, 12.2), (18, 13), (43, 12), (43.8, 6)], 44.2, (-4, 28, -8.8, 7.4), (((10, 21, -8.6, -6.4, 'b'),), ((10, 21, 5., 7.2, 'b'),)), ((-4, 28, -8.8, -.5, 31.), (-4, 28, -.5, 7.4, 31.)), (('l', 4.9, 31.), ('r', 4.9, 31.))), 'Renfrew station', '3bb50f48', {'across': (-10., 9.)}

# ---- the seven that were missing (24 December 2026)
def bent(s, pts, v0, v1, thick, col, mat, under=None, umat=None):
    """A sheet bent along the track through pts = [(t, z), ...], level from v0 to v1: glass roofs, arches."""
    under, umat = under or col, umat or mat
    for (a, y), (b, z) in zip(pts[:-1], pts[1:]):
        s.quad([(a, v0, y), (b, v0, z), (b, v1, z), (a, v1, y)], col, mat, (0, 0, 1)); s.quad([(a, v0, y-thick), (b, v0, z-thick), (b, v1, z-thick), (a, v1, y-thick)], under, umat, (0, 0, -1))
        for v, f in ((v0, -1), (v1, 1)): s.quad([(a, v, y-thick), (b, v, z-thick), (b, v, z), (a, v, y)], FRAME, 'steel', (0, f, 0))
    for (t, z), f in ((pts[0], -1), (pts[-1], 1)): s.quad([(t, v0, z-thick), (t, v1, z-thick), (t, v1, z), (t, v0, z)], FRAME, 'steel', (f, 0, 0))
def low(s, v0, v1, t0=None, t1=None):
    """The card's "over" for tracks that lie on the ground: the terrain keeps below them."""
    return [[[round(float(x), 1) for x in s.A(t, v)] for t, v in ((a, v0), (b, v0), (b, v1), (a, v1))] for a, b in [(s.span[0] if t0 is None else t0, s.span[1] if t1 is None else t1)]]

def stadium():
    """1985, where the line comes out of its tunnel beside the viaduct: a platform between the first two tracks and one beside the third, flat roofs under hoops. In the west all lies under the square on Beatty Street, with a glass vault over the stairs and the entrance house."""
    s = Station(492055, 5458516, (.7079, -.7063), (-6.25, 3.45, 7.85), 10.3, (-60, 84), [(-40, 51, -4.85, 2.05), (-28, 52, 9.25, 13.3)]); s.guideway(); F = s.floor; z = lambda t: 14.97+.005*t; H = np.arange(-19.6, 51, 10.)
    s.posts((-14, 6, 26, 46, 68), (-6.25, 5.65), head=(-7.6, 10.4), r=.7); s.platform(0); s.platform(1); [s.glaze((t, a), (t, b), F(t), F(t)+1.15, 2, mat='glass') for t, a, b in ((-39.9, -4.7, 1.9), (50.9, -4.7, -3.4), (50.9, .9, 1.9))]
    for v0, v1, a, b in ((-5.5, 2.9, 0, -.4), (8.4, 13.4, 0, -.4), (-8.9, -7.7, -.15, -.4)): s.box3(-24.6, 51.6, v0, v1, (z(-24.6)+b, z(51.6)+b), (z(-24.6)+a, z(51.6)+a), WHITE, 'metal', top=PALE)
    for t in H: s.hoop(t, -8.7, 14.2, 16.8, 9.8, turn=1.3, deep=.6); [s.tube((t, v, z(t)-.1), (t, v, 16.3), .06) for v in (-5, 2., 9, 13)]; -28 < t < 43 and s.tube((t, -1.4, F(t)), (t, -1.4, z(t)-.3), .13); s.tube((t, 12.4, F(t)), (t, 12.4, z(t)-.3), .13)
    s.glaze((50, -8.4), (-20, -8.4), lambda t, v: s.bed(t)+.8, lambda t, v: s.bed(t)+3.9, 2.5, rows=(1.4,), mat='glass'); s.screen(-28, 50.6, 13.2, 2.6, rows=(1.1,))
    for v in (-3.6, .8, 11.2): s.lamps(-23, 50, v, lambda t, w: z(t)-.45, 6.)
    for t in (-14, -3, 8, 19, 30): s.bench(t, -1.4+1.1); s.bench(t+4, 12.2)
    # down to the street at the east end: a covered stair from the middle platform, an open one from the other
    s.slope(51.8, 84.5, -3.4, .9, [(51.8, 15.1), (54., 14.7), (65.4, 8.45), (67.5, 7.9), (84.5, 7.85)], lambda t, v: max(s.g(t, v)-.3, float(np.interp(t, (50, 68), (F(50)-.6, 3.6)))), ZINC, .25, 'lr', under=FRAME, rows=(1.1,)); s.glaze((84.5, .9), (84.5, -3.4), s.g(84.5, -1)+2.5, 7.6, 2.); y = np.array([s.g(62, -1)+.1, s.g(84, -3.4)+.1]); s.box3(62, 84.5, -3.37, .87, y-.5, y, CONC, top=FLOOR, bottom=False); s.ways(66, lerp(*y, 4/22.5), 50.5, F(50)-.02, -2.85, .35)
    s.flight(52, F(52), 68.5, s.g(69, 12)+.02, 10.9, 13.2)
    for v0, v1 in ((-8.5, -4), (1.3, 9.4)): s.quad([(-58.8, v, z_) for v, z_ in ((v0, F(-58.8)-1.), (v1, F(-58.8)-1.), (v1, F(-58.8)+3.7), (v0, F(-58.8)+3.7))], (14, 15, 17), 'cast', (1, 0, 0))          # the dark mouths of the tunnel in the wall that common/levels.json puts there
    # the square over the tracks, the glass that comes down from it to the roofs, the vault
    for a, b, v0, v1 in ((-58, -52, -9.2, 14.8), (-52, -43.2, 3, 14.8), (-52, -49.5, -9.2, -4.6), (-43.2, -39.2, -4.6, 14.8), (-39.2, -34.8, -4.6, 1.6), (-39.2, -34.8, 9., 14.8), (-34.8, -31, -4.6, 14.8)): s.box3(a, b, v0, v1, 18.6, 19.3, CONC, top=FLOOR)
    for v, a, b in ((-4.7, -31, -49.4), (1.7, -39.1, -34.9), (8.9, -39.1, -34.9), (14.7, -31, -43.2)): s.glaze((a, v), (b, v), 19.3, 20.4, 2.4, mat='glass')      # railings round the openings over the tracks
    for t in (-39.1, -34.9): s.glaze((t, 1.7), (t, 8.9), 19.3, 20.4, 2.4, mat='glass')
    C = [(-31, 19.6), (-29., 19.35), (-27.5, 18.8), (-26.3, 17.95), (-25.4, 16.9), (-24.8, 15.6), (-24.5, 14.95)]; bent(s, C, -9.2, 13.6, .06, GLASS, 'hall', CLEAR, 'glass'); [s.tube((a, v, y+.04), (b, v, x+.04), .06, WHITE, sides=4) for v in np.linspace(-9.1, 13.5, 10) for (a, y), (b, x) in zip(C[:-1], C[1:])]
    V = [(-51.8, 22.1), (-50.4, 22.4), (-49, 22.85), (-47.6, 23.25), (-46.2, 22.95), (-44.8, 22.6), (-43.4, 22.2)]; bent(s, V, -5.4, 14.9, .06, GLASS, 'hall', CLEAR, 'glass'); [s.tube((a, v, y), (b, v, x), .08, WHITE, sides=4) for v in np.linspace(-5.3, 14.8, 9) for (a, y), (b, x) in zip(V[:-1], V[1:])]
    for a, b in (((-52, 14.7), (-52, -5.3)), ((-43.2, -5.3), (-43.2, 14.7)), ((-43.2, 14.7), (-52, 14.7)), ((-52, -5.3), (-43.2, -5.3))): s.wall(a, b, 19.45, 22.2, [(-47.6, 14.7)] if a[1] == b[1] == 14.7 else [], 19.3, bay=2.5, rows=(2.6,), both=True)
    for k in (0, 1): s.box3(-49, -46.2, 14.8+k*.45, 15.25+k*.45, 18.2, 19.1-k*.2, CONC, top=FLOOR)          # out of the vault and three steps down to the square
    s.ways(-34, F(-34), -49, 19.3, -2.6, .6); s.box3(-52, -49, -4.6, 3, 18.6, 19.3, CONC, top=FLOOR)      # up through the opening under the vault; with less than 2 m under the square it would be shut; 1.9 m wide, so that two abreast keep clear of the rails
    # the entrance house on Beatty Street
    s.box3(-66.6, -57.9, -10.2, 8.4, (26.4, 22.9), (26.85, 23.35), WHITE, 'metal', top=PALE); g = lambda t, v: s.g(t, v)-.3; top = lambda t, v: 26.3-(t+66.4)*.41
    s.glaze((-58.4, -9.8), (-65.9, -9.8), g, top, 2.5, rows=(3, 5.5), both=False); s.glaze((-65.9, 8.2), (-58.4, 8.2), g, top, 2.5, rows=(3, 5.5), both=False); s.glaze((-58.4, 8.2), (-58.4, -9.8), 19.3, 23.7, 2.5, rows=(3,), both=False)
    s.hall(-94.4, -66.4, -10.7, -4.6, 24.25, roof=PALE, rows=(3,), over=.1); s.hall(-94.4, -66.4, -4.6, .1, 24.3, roof=PALE, rows=(3,), over=.1); s.hall(-84, -66.4, .1, 6.4, 22.35, roof=PALE, rows=(3,), over=.1)
    s.quad([(-94.4, -4.2, 26.05), (-66.5, -4.2, 26.05), (-66.5, .2, 24.35), (-94.4, .2, 24.35)], PALE, 'metal', (0, .4, 1)); s.side(-94.4, -66.5, -4.2, 24.2, 26.05, GLASS, 'hall', -1); [s.m.tri(*[s.A(t, v, y) for v, y in ((-4.2, 24.3), (.2, 24.3), (-4.2, 26.05))], PALE, 'steel', (*(s.d*f), 0)) for t, f in ((-94.4, -1), (-66.5, 1))]
    return s, 'Stadium–Chinatown station', 'e28d9b82', {'across': (-9.2, 14.6)}

def mainstreet():
    """Made new 2011-14 on the old viaduct: one long roof with a raised light along its middle over the platform, white louvres above both tracks, a glass hall under the east end."""
    s = Station(492705, 5457825, (.9663, -.2573), (-3.15, 5.65), 11.65, (-52.5, 104), [(-47.6, 80, -1.75, 4.25)], turn=-.0062); s.guideway(walk=False); F = s.floor; z = lambda t: 15.99+.0046*t; c = 1.25
    s.posts((-44, -24, -4, 16, 36, 56, 76), (-3.15, 5.65), head=(-4.6, 7.1), r=.7); s.posts((94,), (-2.1,), r=.7); s.posts((94,), (6.6,), r=.7); s.platform(0, holes=[(-34, -26, .3, 2.6, 'a'), (59.5, 73, -.1, 2.6, 'a')])
    for v0, v1, k in ((-3.9, .1, 0), (2.4, 6.4, 0)): s.box3(-50.4, 86.3, v0, v1, (z(-50.4)-.35, z(86.3)-.35), (z(-50.4)-.12, z(86.3)-.12), WHITE, 'metal', top=PALE)
    s.box3(-50.4, 86.3, .1, 2.4, (z(-50.4)-.05, z(86.3)-.05), (z(-50.4)+.1, z(86.3)+.1), GLASS, 'hall'); s.flat(-50.4, 86.3, .1, 2.4, z(-50.4)-.06, z(86.3)-.06, CLEAR, 'glass', -1); [s.side(-50.4, 86.3, v, (z(-50.4)-.35, z(86.3)-.35), (z(-50.4)+.12, z(86.3)+.12), FRAME, 'steel', f) for v, f in ((.1, -1), (2.4, 1), (.1, 1), (2.4, -1))]
    for f, i, o, lo in ((-1, -4.5, -5.9, 13.2), (1, 6.75, 8.6, 14.6)):                                                                                              # louvres: a flat strip over the track's outer edge, then slats down the side
        a, b = -50, 71 if f < 0 else 71; s.box3(a, b, *sorted((i, i+f*.85)), (z(a)+.55, z(b)+.55), (z(a)+.75, z(b)+.75), WHITE, 'metal')
        for k in range(4): v = lerp(i+f*.75, o, k/3); h = lerp(15.6, lo, (k/3)**1.5)-15.99; s.box3(a, b, *sorted((v, v+f*.28)), (z(a)+h-.05, z(b)+h-.05), (z(a)+h, z(b)+h), WHITE, 'metal')
        for t in np.arange(a+2, b, 7.5): s.tube((t, i-f*.6, z(t)-.2), (t, i+f*.3, z(t)+.55), .08); s.tube((t, i+f*.3, z(t)+.55), (t, o, z(t)+lo-16.1), .08); s.tube((t, o, z(t)+lo-16.1), (t, o-f*.2, s.bed(t)+.7), .08)
    for t in np.arange(-46, 84, 6.5): s.tube((t, -3.7, z(t)-.5), (t, 6.2, z(t)-.5), .13); -35 < t < -25 or 58 < t < 74 or [s.tube((t, c, F(t)), (t, c, z(t)-1.6), .13)]+[s.tube((t, c, z(t)-1.6), (t, c+x, z(t)-.5), .08) for x in (-1.9, 1.9)]
    [s.lamps(-46, 80, v, lambda t, w: z(t)-.6, 6.5) for v in (-1., 3.5)]; [s.bench(t, c) for t in (-42, -20, -7, 6, 19, 32, 45)]; s.glaze((-47.5, -1.6), (-47.5, 4.1), F(-47), F(-47)+1.15, 1.6, mat='glass')
    s.hall(80.3, 83.4, -1.35, 4.1, 17.65, s.bed(82)-.4, roof=PALE, col=WHITE, band=.4, over=.45, rows=(3,))
    s.box3(80, 86, -1.35, 4.2, F(82)-.5, F(82), CONC, top=FLOOR); s.hall(86, 91.2, -.9, 4.4, 9.35, roof=PALE, col=PALE, over=.1)
    for v0, v1, t0, t1, zz in ((-8.8, -6.9, 50, 71, 8.55), (9.4, 11.4, 43.5, 81, 8.5)): s.box3(t0, t1, v0, v1, zz-.3, zz, WHITE, 'metal', top=PALE); [s.tube((t, (v0+v1)/2+(.6 if v0 > 0 else -.6), s.g(t, v0)-.3), (t, (v0+v1)/2+(.6 if v0 > 0 else -.6), zz-.2), .1) for t in np.arange(t0+1.5, t1, 6)]
    s.hall(43.5, 77, -6.3, 9.3, 10.45, roof=PALE, col=WHITE, band=.4, over=.1, rows=(3.,), wells=[s.down(59.7, 1, .1, 2.4, 73.5, 5.05)], floor=5.05, doors=(('b', 1.25),))
    s.hall(-49.4, -28.8, 8.6, 11.6, 9., roof=PALE, col=PALE, rows=(2.7,), over=.1); s.hall(-28.7, -6.5, 8.6, 13.5, 9.6, roof=PALE, col=PALE, rows=(2.7,), over=.1); s.down(-33.8, 1, .5, 2.4, -22, s.g(-22, 1)+.1 if s.g(-22, 1) < 6 else 4.6)
    return s, 'Main Street–Science World station', 'b0802709', {'across': (-6.5, 9.)}

def twentyninth():
    """1985, in a cutting beside the street: the platform between the tracks under hoops, a hall with two wings over its west end at the level of the street, small lights over the open part, a stair house on the footbridge in the east."""
    s = expo(496668, 5454598, (.8428, -.5383), (-4.85, 5.2), 85.1, (-68, 68), (-45.5, 48, -3.45, 3.8), (-22.6, 17.6, -4., 4.4, 89.72), range(-14, 17, 10), (-7.2, 7.5), 90.6, holes=[(-34, -25.5, -1.1, 1.7, 'b'), (46.5, 48, -.1, 2.4, 'b')], low=True); F = s.floor; fl = 89.8
    for v0, v1 in ((-14.1, -7.2), (7.4, 14.2)): s.hall(-43.4, -35.6, v0, v1, 93.2, fl, band=.35, over=.15, roof=PALE, col=WHITE, open_='r' if v0 < 0 else 'l', doors=(('l' if v0 < 0 else 'r', -39.5, fl),)); s.box3(-43.4, -35.6, v0, v1, fl-.8, fl, CONC, top=FLOOR)
    s.hall(-45.8, -22.3, -7.2, 7.4, 94.72, fl, band=.4, over=.1, roof=PALE, col=WHITE, open_='lr', rows=(3,)); [s.glaze(*((a, v), (b, v)) if v > 0 else ((b, v), (a, v)), fl, 94.3, 2.6, rows=(3,), both=True) for a, b in ((-45.8, -43.4), (-35.6, -22.3)) for v in (-7.2, 7.4)]; [s.quad([(-43.4, v, 93.1), (-35.6, v, 93.1), (-35.6, v, 94.35), (-43.4, v, 94.35)], GLASS, 'hall', (0, f, 0)) for v, f in ((-7.2, -1), (7.4, 1))]
    for a, b, v0, v1 in ((-45.8, -34, -7.2, 7.4), (-34, -26.5, -7.2, -1.1), (-34, -26.5, 1.7, 7.4), (-26.5, -22.3, -7.2, 7.4)): s.box3(a, b, v0, v1, fl-.6, fl, CONC, top=FLOOR)
    for v in (-1.1, 1.7): s.glaze((-34, v), (-26.5, v), fl, fl+1.1, 2.4, mat='glass')
    s.glaze((-26.5, -1.1), (-26.5, 1.7), fl, fl+1.1, 1.4, mat='glass'); s.ways(-25.7, F(-26), -34, fl, -1., 1.6); s.lift(-38.5, .3, fl+2.6, F(-38)); [s.lamps(-44, -24, v, lambda t, w: 94.2, 5.) for v in (-4, 4)]
    for t in (-44, -34, -24): s.hoop(t, -7.7, 7.9, 95.65, fl-1, turn=1.4)
    s.hall(-55.6, -45.9, -1.7, 2.2, 91.25, F(-50)-1.4, band=.5, over=.05, roof=PALE, col=PALE, rows=(3,), open_='b')                                                                                       # a plant room between the tracks
    for t in np.arange(18.6, 38, 3.1):                                                                                                                                      # small gabled lights
        for v0, v1, z0, z1, f in ((-2.05, .22, 88.9, 89.62, -1), (.22, 2.5, 89.62, 88.9, 1)): q = [(t, v0, z0), (t+2.3, v0, z0), (t+2.3, v1, z1), (t, v1, z1)]; s.quad(q, GLASS, 'hall', (0, f*.3, 1)); s.quad([(a, b, z-.05) for a, b, z in q], CLEAR, 'glass', (0, -f*.3, -1)); [s.tube((x, v0, z0), (x, v1, z1), .05, sides=4) for x in (t, t+2.3)]
    [s.tube((18.4, v, z), (38.4, v, z), .07) for v, z in ((-2.05, 88.85), (.22, 89.6), (2.5, 88.85))]; [s.tube((t, .22, F(t)), (t, .22, 89.55), .11) for t in (22, 28.2, 34.4)]
    s.box3(38.5, 44.4, -2.9, 2.7, 88.9, 89.17, WHITE, 'metal', top=PALE); s.box3(44.4, 47.8, -11.2, 9.8, 88.8, 89.12, CONC, top=FLOOR); [s.glaze((t, a), (t, b), 89.1, 90.2, 2.2, mat='glass') for t, a, b in ((44.5, -11.1, 9.7), (47.7, -11.1, -2.9), (47.7, 2.7, 9.7))]; [s.box3(45, 47.2, v-.4, v+.4, s.g(46, v)-1, 88.5, CONC, bottom=False) for v in (-8.2, 8.4)]
    s.box3(47.8, 56.5, -2.9, .1, 88.6, 89.1, CONC, top=FLOOR); s.box3(54.6, 56.5, .1, 2.6, 88.6, 89.1, CONC, top=FLOOR); s.ways(47.6, F(48), 54.6, 89.1, .15, 2.4); g = s.low(48, 56, -2.8, 2.6)-.3
    s.slope(47.8, 56.6, -2.8, 2.6, [(47.8, 92.72), (51.2, 92.6), (52.8, 92.), (54.3, 91.25), (56.6, 91.2)], lambda t, v: 89.1, WHITE, .3, 'lrb', under=PALE, rows=(1.1,)); [s.side(47.8, 56.6, v, g, 89.1, PALE, 'cast', f) for v, f in ((-2.8, -1), (2.6, 1))]; s.quad([(56.6, -2.8, g), (56.6, 2.6, g), (56.6, 2.6, 89.1), (56.6, -2.8, 89.1)], PALE, 'cast', (1, 0, 0))
    return s, '29th Avenue station', '47038930 9d02ce2e 7eaebae0', {'across': (-12., 11.), 'over': low(s, -7.3, 7.7)}

def commercial():
    """Expo Line, 1985: the old platform between the tracks under hoops, beside it the one of 2019 under a higher tilted roof; covered ways over Broadway to the escalators, under an arched and a swept roof, and to the bridge over the cutting."""
    s = Station(494977, 5456566, (.0062, 1.), (-11., .3), 41.14, (-62, 119), [(-42.7, 39.3, -9.6, -1.1), (-44, 39.3, 1.7, 11.1)]); s.bends = {0: [(39, -11), (66, -10.8), (100, -11), (112, -11.4)], 1: [(39, .3), (52, .45), (75, .6), (88, .55), (100, .2), (112, -.5)]}; s.guideway(); F = s.floor; fl = F(0)
    s.posts((-56, -36, -16, 4, 24, 44, 62, 76, 92, 110), (-11.,), head=(-12.6, -9.4), r=.8); s.posts((-56, -36, -16, 4, 24, 44, 62, 76, 92, 110), (.6,), head=(-1.2, 2.2), r=.8); [s.tube((t, v, s.g(t, v)-1), (t, v, fl-.5), .5, CONC, 'cast', 10) for t, *V in ((-36, -3, 4.8), (-16, -5.4, 7.6), (4, -5.4, 7.6), (24, -5.4, 7.6)) for v in V]
    s.platform(0, holes=[(-41, -30, -6.4, -4.2, 'b')]); s.platform(1, holes=[(-40, -29, 6.2, 9., 'b')])
    s.box3(-43.8, 39.4, -10.35, -.8, 45.4, 45.8, WHITE, 'metal', top=PALE); H = range(-43, 38, 10)
    for t in H: s.hoop(t, -13.5, -1.3, 46.75, s.bed(t)-.4, turn=1.3, deep=.55); [s.tube((t, v, 45.7), (t, v, 46.3), .06) for v in (-9.4, -2)]; -42 < t < -29 or s.tube((t, -5.3, fl), (t, -5.3, 45.5), .13)
    s.glaze((37, -13.3), (-43, -13.3), lambda t, v: s.bed(t)+.8, lambda t, v: s.bed(t)+3.6, 2.5, rows=(1.4,), mat='glass'); q = lambda v: 47.18+(v+.6)*.052
    s.quad([(-45, -.65, q(-.65)), (39.6, -.65, q(-.65)), (39.6, 11.6, q(11.6)), (-45, 11.6, q(11.6))], PALE, 'membrane', (0, 0, 1)); s.quad([(-45, -.65, q(-.65)-.4), (39.6, -.65, q(-.65)-.4), (39.6, 11.6, q(11.6)-.4), (-45, 11.6, q(11.6)-.4)], WOOD, 'oak', (0, 0, -1))
    for v, f in ((-.65, -1), (11.6, 1)): s.side(-45, 39.6, v, q(v)-.4, q(v), FRAME, 'steel', f)
    for t, f in ((-45, -1), (39.6, 1)): s.quad([(t, -.65, q(-.65)-.4), (t, 11.6, q(11.6)-.4), (t, 11.6, q(11.6)), (t, -.65, q(-.65))], FRAME, 'steel', (f, 0, 0))
    for t in np.arange(-42.5, 39, 6.7): s.tube((t, -.5, q(-.5)-.6), (t, 11.3, q(11.3)-.6), .16); s.tube((t, 10.3, fl), (t, 10.3, q(10.3)-.5), .17); s.tube((t, 10.3, fl+3), (t, 6.4, q(6.4)-.6), .1)
    s.glaze((-44, 11.), (39.3, 11.), fl, lambda t, v: q(11)-.5, 2.7, rows=(1.1, 3.)); [s.glaze((t, a), (t, b), fl, fl+1.15, 1.8, mat='glass') for t, a, b in ((-43.9, 2.2, 11), (-42.6, -9., -1.7))]
    for v, h in ((-7.6, 45.3), (-3, 45.3), (4.4, 46.6), (8.6, 46.7)): s.lamps(-41, 38, v, lambda t, w, h=h: h, 6.)
    for t in (-24, -14, -4, 6, 16, 26): s.bench(t, -6.4); s.bench(t+3, 9.9)
    s.box3(-45.2, -43.8, -8, 9, 38.6, 39., CONC); s.lift(-26, -5.2, fl+2.6); s.lift(-24, 9.2, fl+2.6)
    s.hall(-44, -28, -8, 9.4, 38.6, roof=PALE, col=PALE, rows=(3,), wells=[s.down(-30.2, -1, -6.2, -4.4, -42.7, 34.4), s.down(-29.2, -1, 6.4, 8.8, -42.2, 34.75)], doors=(('a', -5.3, 34.4), ('a', 7.6, 34.75))); [s.box3(-44, -28, *q, y-1, y, CONC, top=FLOOR, bottom=False) for *q, y in ((-8, .5, 34.4), (.5, 9.4, 34.75))]
    # the ways over Broadway
    way = lambda t0, t1, v0, v1, z, sides='lr': (s.box3(t0, t1, v0+.25, v1-.25, fl-.7, fl, CONC, top=FLOOR), s.slope(t0, t1, v0+.2, v1-.2, [(t0, z), (t1, z)], lambda t, v: fl, WHITE, .35, sides, under=PALE, rows=(1.1,)))
    way(39.6, 68.2, -7.5, -2.75, 45.58); way(39.6, 71, 3.45, 10.1, 45.45)
    for v0, v1, k in ((-7.4, -2.8, 0), (3.5, 10, 1)): c = (v0+v1)/2; [(s.tube((t, c, s.g(t, c)-1), (t, c, fl-1.5), .6, CONC, 'cast', 10), s.box3(t-.6, t+.6, v0+.4, v1-.4, fl-1.55, fl-.65, CONC)) for t in (43, 66)]
    P = [(71, 3.45, 10.1), (84, 3.45, 11.9), (99, 3.45, 14.3), (117.6, 3.45, 14.3)]                                                                                                   # wider and wider towards the bridge over the cutting
    for (a, i, o), (b, j, u) in zip(P[:-1], P[1:]):
        s.quad([(a, i, 45.45), (b, j, 45.45), (b, u, 45.45), (a, o, 45.45)], PALE, 'membrane', (0, 0, 1)); s.quad([(a, i, 45.05), (b, j, 45.05), (b, u, 45.05), (a, o, 45.05)], WOOD, 'oak', (0, 0, -1)); s.quad([(a, i, fl), (b, j, fl), (b, u, fl), (a, o, fl)], FLOOR, 'sidewalk', (0, 0, 1)); s.quad([(a, i, fl-.7), (b, j, fl-.7), (b, u, fl-.7), (a, o, fl-.7)], UNDER, 'cast', (0, 0, -1))
        for v0, v1, f in ((i, j, -1), (o, u, 1)): s.quad([(a, v0, 45.05), (b, v1, 45.05), (b, v1, 45.45), (a, v0, 45.45)], WHITE, 'steel', (0, f, 0)); s.quad([(a, v0, fl-.7), (b, v1, fl-.7), (b, v1, fl), (a, v0, fl)], EDGE, 'cast', (0, f, 0)); s.glaze(*(((a, v0+.1), (b, v1+.1)) if f < 0 else ((a, v0-.1), (b, v1-.1))), fl, 45.05, 2.6, rows=(1.1,))
    s.glaze((117.5, 14.2), (117.5, 3.5), fl, 45.05, 2.6, rows=(1.1,)); s.hall(107.6, 112.2, 3.9, 8.7, 47.2, 45.4, roof=PALE, col=PALE, band=.4, over=0.); s.lamps(41, 116, 6.7, lambda t, v: 45., 7.); s.lamps(41, 67, -5.1, lambda t, v: 45.1, 6.); [s.tube((t, v, s.g(t, v)-1), (t, v, fl-.65), .55, CONC, 'cast', 10) for t, v in ((84, 7.8), (100, 6), (100, 12.6)) if s.g(t, v) < 39]; [s.tube((116, v, 37.5), (116, v, fl-.65), .45, CONC, 'cast', 10) for v in (6, 12)]
    # the arch over the escalators, the swept roof over the hall and the west track
    A = [(68.2, 45.55), (71, 46.55), (74, 47.3), (77, 47.65), (80, 47.7), (83, 47.5), (86, 47.1), (89, 46.45), (92, 45.45), (95, 43.95), (98, 42.2), (100.6, 39.6)]; bent(s, A, -7.9, -1.6, .3, ZINC, 'metal', WOOD, 'oak'); h = lambda t: float(np.interp(t, *zip(*A)))
    lo = lambda t, v: float(np.interp(t, (72, 97, 101), (fl-.6, 37.9, 37.9)))
    for f, v in ((-1, -7.7), (1, -1.75)): [s.glaze(*(((a, v), (b, v)) if f > 0 else ((b, v), (a, v))), lo, lambda t, w: max(h(t)-.3, lo(t, w)+.12), 2.6, rows=(1.1,), both=True) for a, b in zip((68.2, 77, 86, 95), (77, 86, 95, 100.6))]
    s.box3(68.2, 72.2, -7.5, -1.8, fl-.6, fl, CONC, top=FLOOR); s.ways(96.5, 38.4, 72, fl, -6.9, -4.6); s.flight(96.5, 38.4, 72, fl, -4.4, -2.2, esc=True); s.box3(96.5, 106.6, -7.6, -1.7, 37.9, 38.4, CONC, top=FLOOR)
    a_, b_ = (lambda v: 62.9+(-7.6-v)*.52), (lambda v: 105.4+(-7.6-v)*.52); Vs = np.array([-22.6, -20.5, -18, -15.5, -13, -10.5, -7.6]); Zs = np.interp(Vs, (-22.6, -20.5, -18, -15.5, -13, -10.5, -7.6), (44.0, 45.1, 46.4, 47.3, 47.95, 48.3, 48.55))
    surf(s.m, lambda u, w: (lambda v, y: s.A(lerp(a_(v), b_(v), u), v, y))(Vs[round(w*6)], Zs[round(w*6)]), 6, 6, .35, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    for u in np.linspace(.04, .96, 8):
        p = [(lerp(a_(v), b_(v), u), v, y-.5) for v, y in zip(Vs, Zs)]; [s.tube(x, y, .17, WOOD, 'oak', 4) for x, y in zip(p[:-1], p[1:])]
        t, v = p[0][0]-.3, -21.9; s.tube((t, v, s.g(t, v)-.4), (t, v, 44.2), .18); t = p[-1][0]; s.tube((t, -8.3, s.g(t, -8.3)-.4), (t, -8.3, 47.9), .2); s.tube((t, -8.3, 45.5), (t-.0, -11., 47.7), .1)
    e = [(75, -21.7), (109, -21.7), (105.6, -13.9), (71.4, -13.9)]; hz = lambda t, v: float(np.interp(v, Vs, Zs))-.4                                                                              # its glass hall stands beside the track
    for a, b in zip(e, e[1:]+e[:1]): s.glaze(b, a, lambda t, v: s.g(t, v)-.3, hz, 2.7, rows=(3, 6, 9), both=False)
    return s, 'Commercial–Broadway station (Expo Line)', '51df141f 1bc4e42b 9db4d5cb cf58ec11 ffda8be2 8b77b4b8', {'across': (-13.6, 11.)}

def commercialmill():
    """Millennium Line, 2002, on a shelf in the Grandview Cut: roofs folded in a V, the hall as a bridge above the tracks, and the glass bridge from it over the freight track to the Expo Line."""
    s = Station(495022, 5456687, (.8518, -.5238), (-6.5, 5.1), 26.08, (-46.5, 72), [(-44.6, 56.5, -5.1, 3.7)]); s.guideway(low=True, walk=False); F = s.floor; s.side(-46.5, 72, 7.38, 14.5, (s.bed(-46.5), s.bed(72)), CONC, 'cast', 1); s.platform(0, holes=[(-22, -8, -2.2, .6, 'a'), (10, 21, -2.2, .6, 'b')])
    N = [-6.1, -5, -3.6, -2.7, -1.6, -.4, 1., 3., 5., 6.8, 8.3]; Z = np.interp(N, (-6.1, -5, -3.6, -2.7, -1.6, -.4, 1., 3., 5., 6.8, 8.3), (37.4, 37.2, 36.65, 36.5, 36.7, 37.15, 37.5, 37.85, 38., 38., 37.85))
    L = [-8.3, -6.8, -5.2, -3.8, -3., -2., -.8, .8, 2.2, 4., 6.3]; Y = np.interp(L, (-8.3, -6.8, -5.2, -3.8, -3., -2., -.8, .8, 2.2, 4., 6.3), (31.75, 31.65, 31.3, 30.9, 30.7, 30.85, 31.3, 31.7, 31.97, 32.07, 32.1)); k = .0025
    edge = lambda t: float(np.interp(t, (-23.31, -23.29, -7, 8.7), (8.3, 7.75, 7.75, 4.)))                                                                            # the roof of the hall is cut off askew
    for a, b in ((-45.6, -23.32), (-23.28, -7), (-7, 8.7)): surf(s.m, lambda u, w: (lambda t, v: s.A(t, v, float(np.interp(v, N, Z))+k*t))(lerp(a, b, u), min(N[round(w*10)], edge(lerp(a, b, u))-(10-round(w*10))*.01)), 2, 10, .35, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    surf(s.m, lambda u, w: s.A(lerp(8.7, 43.1, u), L[round(w*10)], Y[round(w*10)]+k*lerp(8.7, 43.1, u)), 4, 10, .35, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel'))
    s.box3(-2.5, 8.7, 4.9, 6.4, 31.65, 32.05, WHITE, 'metal', top=ZINC); hz = lambda t, v: float(np.interp(v, N, Z))+k*t-.4; lz = lambda t, v: float(np.interp(v, L, Y))+k*t-.4; fl = 31.55
    for t in np.arange(-43.5, 8, 6.5): p = [(t, min(v, edge(t)), hz(t, min(v, edge(t)))-.1) for v in N]; [s.tube(x, y, .14, WOOD, 'oak', 4) for x, y in zip(p[:-1:2], p[2::2])]
    for t in np.arange(11, 43, 5.2):
        p = [(t, v, lz(t, v)-.1) for v in L]; [s.tube(x, y, .14, WOOD, 'oak', 4) for x, y in zip(p[:-1:2], p[2::2])]; 9 < t < 22 or (s.tube((t, -.7, F(t)), (t, -.7, 29.4), .16), [s.tube((t, -.7, 29.4), (t, v, lz(t, v)-.1), .09) for v in (-3.9, 2.5)])
    # the hall: a floor above the tracks with holes for the stairs, glass round it
    for a, b, v0, v1 in ((-45.4, -23, -7.8, 8.1), (-23, -22, -7.8, 7.7), (-22, -8, -7.8, -2.3), (-22, -8, .7, 7.7), (-8, 8.6, -7.8, 3.4)): s.box3(a, b, v0, v1, fl-.75, fl, CONC, top=FLOOR)
    for y, c, u in ((fl, FLOOR, 1), (fl-.75, CONC, -1)): s.m.tri(*[s.A(*p, y) for p in ((-8, 3.4), (8.6, 3.4), (-8, 7.7))], c, 'cast', (0, 0, u))
    s.quad([(-8, 7.7, fl-.75), (8.6, 3.4, fl-.75), (8.6, 3.4, fl), (-8, 7.7, fl)], CONC, 'cast', (.25, 1, 0))
    for a, b in (((8.5, -5.9), (-45.4, -5.9)), ((-45.4, -5.9), (-45.4, 8.)), ((-45.4, 8.), (-38.9, 8.)), ((-23.9, 7.6), (-8, 7.6)), ((-8, 7.6), (8.5, 3.3)), ((8.5, 3.3), (8.5, -5.9))): s.glaze(a, b, fl, hz, 2.7, rows=(1.1, 3.), both=True)
    for v in (-2.2, .6): s.glaze((-22, v), (-8, v), fl, fl+1.1, 2.4, mat='glass')
    s.ways(-22, F(-22), -8, fl, -2.2, .5); s.lift(-28, -.8, fl+2.7, F(-28)); [s.box3(t-.6, t+.6, v-.35, v+.35, s.bed(t)-2.5, fl-.75, CONC, bottom=False) for t in (-44, -34, -5, 7) for v in (-.8,)]; [s.lamps(-44, 8, v, lambda t, w: hz(t, w)-.3, 6.) for v in (-4, 4.5)]; [s.lamps(9, 43, v, lambda t, w: lz(t, w)-.3, 6.) for v in (-3.6, 2.2)]; [s.lamps(-43, 8, v, lambda t, w: fl-.82, 6.) for v in (-3.6, 2.2)]
    for t in (-38, -4, 26, 33, 40): s.bench(t, -.7)
    [s.tube((t, v, s.g(t, v)-.8), (t, v, fl-.7), .4, CONC, 'cast', 8) for t, v in ((-42, 7.6), (-24, 7.6), (-9, 7.3))]
    # over the freight track to the Expo Line
    s.box3(-38.8, -23.9, 8.1, 39, fl-.9, fl, CONC, top=FLOOR); s.box3(-38.9, -23.8, 8.3, 39.2, 37.1, 37.55, WHITE, 'metal', top=PALE); [s.glaze(a, b, fl, 37.1, 2.7, rows=(1.1, 3.), both=True) for a, b in (((-38.8, 39), (-38.8, 8.3)), ((-23.9, 8.3), (-23.9, 39)))]; s.lamps(-38, -24, 16, lambda t, v: 37.05, 5.); s.lamps(-38, -24, 28, lambda t, v: 37.05, 5.)
    s.glaze((-23.9, 39), (-38.8, 39), fl, 37.1, 2.7, rows=(1.1, 3.), both=True); s.door(-31.4, 38.9, 0, 1, fl)          # invented: the way on to the Expo Line
    for v in (17.6, 27): [s.tube((t, v, s.g(t, v)-1.), (t, v, fl-.85), .6, CONC, 'cast', 10) for t in (-36.5, -26)]
    # stair towers at both ends, the footbridge to the street in the east
    s.hall(-52.3, -45.6, -3.1, 1.1, 35.65, s.bed(-49)-.2, roof=PALE, col=WHITE, band=.35, over=.1, rows=(3, 6))
    s.hall(53.4, 59.6, -3., .5, 34.05, F(56)-.4, roof=PALE, col=WHITE, band=.35, over=.05, rows=(3, 5.5)); s.box3(56.9, 59.6, -12.8, -3., 30.95, 31.3, CONC, top=FLOOR); [s.glaze((t, -12.8), (t, -3.1), 31.3, 32.4, 2.4, mat='glass') for t in (57, 59.5)]; s.box3(56.9, 59.6, -6.9, -3., 33.4, 33.6, WHITE, 'metal'); s.hall(59.6, 67.6, -3.7, 1.1, 30.2, F(63)-1.1, roof=PALE, col=PALE, band=.35, over=.05)
    return s, 'Commercial–Broadway station (Millennium Line)', 'a9e21056 28797ee2', {'across': (-9., 7.6), 'over': low(s, -9.2, 7.3)}

def vcc():
    """2006, the end of the line: over the south platform a long arch along the track, over the other a flat roof with turned-up edges behind a high glass wall; the hall beside it lies askew under a wing of a roof."""
    s = Station(494257, 5457008, (.9718, -.2357), (-2.1, 2.9), 13.42, (-60, 76), [(-42.4, 41., -8.6, -3.5), (-42.4, 41., 4.3, 7.9)], turn=.008); s.rise = .75; s.guideway(); F = s.floor; s.posts((-34, -14, 6, 26), (.4,), head=(-7.8, 7.2), r=1., sides=14, deep=1.5); s.posts((-54, 46, 64), (.8,), head=(-3.2, 4.8), r=1., sides=14, deep=1.5)
    a = lambda t: 20.93-.00123*(t-1.5)**2+(.0002*max(0, abs(t-1.5)-30)**2); T = np.linspace(-42.6, 41.6, 19); bent(s, [(t, a(t)) for t in T], -9.05, -.85, .32, ZINC, 'metal', WOOD, 'oak'); z = lambda t: 18.62+.0052*t
    for v0, v1, h in ((2.45, 3.3, .32), (3.3, 7.1, 0.), (7.1, 8.35, .38)): s.box3(-42.6, 41.4, v0, v1, (z(-42.6)+h-.3, z(41.4)+h-.3), (z(-42.6)+h, z(41.4)+h), WHITE, 'metal', top=PALE)
    B = np.arange(-41, 41, 10.)
    for t in np.arange(-41, 41, 5.): s.tube((t, -8.2, F(t)), (t, -8.2, a(t)-.3), .15); s.tube((t, -8.2, a(t)-2.4), (t, -4.2, a(t)-.35), .1); s.tube((t, -8.9, a(t)-.45), (t, -1., a(t)-.45), .13, WOOD, 'oak', 4); s.tube((t, 7.7, F(t)), (t, 7.7, z(t)), .15); s.tube((t, 2.6, z(t)-.4), (t, 7.9, z(t)-.4), .11)
    for t in B: s.tube((t, -1.6, 17.95), (t, 3.2, 18.1), .12); s.tube((t, -1.6, 17.95), (t, -4.2, a(t)-.4), .09)
    s.sides(lambda t, v: a(t)-.5 if v < 0 else z(t)-.35, gaps=(((-13.2, -4), (12, 19.6)), ((-42, 41),)), seats=5); [s.glaze((a, 8.), (b, 8.), lambda t, v: F(t)-.1, lambda t, v: z(t)-.1, 2.5, rows=(1.1, 2.6)) for a, b in ((-42.3, 15.), (18.6, 41))]
    [s.zigzag(-42.4, -1, *v) for v in ((-7.7, -4.9), (4.6, 7.4))]
    s.hall(-13.3, 19.7, -11.7, -8.7, 17.55, roof=PALE, col=CONC, rows=(3, 6), over=.1, open_='r'); s.box3(-13.4, -9.2, -11.8, -8.8, 17.5, 18.45, PALE, 'cast'); s.box3(-13.2, -4, -11.6, -8.6, F(-9)-.4, F(-9), CONC, top=FLOOR); s.box3(12, 19.6, -11.6, -8.6, F(16)-.4, F(16), CONC, top=FLOOR); s.ways(-3, s.g(0, -10)+.1, 12, F(12)-.02, -11.5, -8.9); s.lift(-9.5, -10.2, F(-9)+2.7)
    # the hall askew: a wing that is low by the stairs and rises to both ends, and a flat box beside the platform
    out = lambda t: 21.9-(t+20.5)*.226; 
    X = np.array([(-20.5, 12.1, 14.1), (-13.6, 11.5, 13.5), (-13.5, 11.2, 13.4), (-8, 10.85, 12.6), (-4, 10.75, 12.1), (0, 11.9, 11.6), (4, 13.4, 12.3), (8, 14.8, 13.7), (12, 16.2, 15.6), (16, 17.3, 16.6), (24.2, 17.6, 17.5)])      # t, height inside, height at the oblique front
    R = Roof(s, X[:, 0], np.array([(10.7 if t < -13.55 else 8.3, out(t)) for t in X[:, 0]]), X[:, 1:], 0.); R.draw(.35, ZINC, WOOD, FRAME, ('metal', 'oak', 'steel')); o = lambda t, v: R(t, v)-.4
    s.box3(4, 24.2, 8.35, 11.6, 17.65, 18.05, WHITE, 'metal', top=PALE); s.glaze((4, 11.5), (22, 11.5), lambda t, v: R(t, v)-.1, 17.65, 2.6, both=True); s.glaze((4.1, 8.4), (4.1, 11.5), lambda t, v: R(t, v)-.1, 17.65, 1.6, both=True)
    P = [(t, out(t)-.4) for t in np.linspace(-20.1, 23.8, 9)]
    for p, q in zip(P[:-1], P[1:]): s.glaze(p, q, lambda t, v: s.g(t, v)-.3, o, 2.6, rows=(2.7,), both=False)
    s.glaze((-20.1, 10.9), (-20.1, out(-20.1)-.4), lambda t, v: s.g(t, v)-.3, o, 2.5, rows=(2.7,), both=False); s.glaze((23.8, out(23.8)-.4), (23.8, 8.5), lambda t, v: s.g(t, v)-.3, o, 2.5, rows=(2.7, 5.4, 8), both=False)
    s.ways(3, s.g(3, 10)+.1, 15, F(15)-.02, 8.5, 11.2); s.box3(15, 24, 7.9, 11.4, F(18)-.5, F(18), CONC, top=FLOOR); s.lift(20, 9.8, F(20)+2.7)
    return s, 'VCC–Clark station', '75b203f0 e0ed49ca', {'across': (-9.4, 9.)}

def marine():
    """Canada Line, 2009, high beside Cambie Street: a roof over each platform and a see-through one over the tracks between them, a metre higher; halls and shops of the towers around it reach under the line."""
    s = Station(491470, 5450770, (.026, .9997), (9.35, 14.05), 19.9, (-60, 60), [(-26.5, 15.8, 2.2, 7.85), (-26.5, 15.8, 15.55, 21.3)]); s.rise, s.off = .95, 1.5; s.guideway(); F = lambda t: s.bed(t)+1.; s.floor = lambda t: s.bed(t)+1.; z = lambda t: 25.26+.0098*t
    s.posts((-20, -5, 10), (11.7,), head=(4, 19.4), r=1., sides=14, deep=1.5); s.posts((-48, -34, 27, 44), (11.7,), head=(8.2, 15.2), r=1., sides=14, deep=1.5)
    for v0, v1 in ((-.8, 7.6), (15.9, 23.6)): s.box3(-27.2, 16.4, v0, v1, (z(-27.2)-.35, z(16.4)-.35), (z(-27.2), z(16.4)), WHITE, 'metal', top=PALE); s.flat(-27.1, 16.3, v0+.1, v1-.1, z(-27.1)-.36, z(16.3)-.36, WOOD, 'oak', -1)
    y = lambda t: 26.1+.0099*t; q = [(-38.7, y(-38.7)), (27.8, y(27.8))]; bent(s, q, 7.3, 15.8, .06, GLASS, 'glass', CLEAR, 'glass'); [bent(s, [(a, y(a)+.15), (b, y(b)+.15)], v0, v1, .06, GLASS, 'glass', CLEAR, 'glass') for a, b, v0, v1 in ((-30.3, -27.1, -.3, 4), (-35.4, -27.1, 15.8, 18.5), (-35.4, -27.1, 21.6, 23.4), (16.4, 25.4, 15.8, 19.))]
    for t, v0, v1 in ((-30, 7.3, -.2), (-27.4, 7.3, -.2), (-35.2, 15.8, 23.3), (-30.5, 15.8, 23.3), (-27.4, 15.8, 23.3), (17, 15.8, 18.9), (21, 15.8, 18.9), (25, 15.8, 18.9)): s.tube((t, v0, y(t)-.05), (t, v1, y(t)+.02), .09)          # what holds the four small panes: made up
    for t, v in ((-30, .1), (-27.4, .1), (-30.5, 22.8), (-27.4, 22.8)): s.tube((t, v, F(-24)), (t, v, y(t)), .12)
    for t in np.linspace(-38.6, 27.7, 21): s.tube((t, 7.3, y(t)-.12), (t, 15.8, y(t)-.12), .08)
    for v in (7.3, 11.55, 15.8): s.tube((-38.7, v, y(-38.7)-.1), (27.8, v, y(27.8)-.1), .11)
    for t in np.arange(-24.5, 15.5, 5.6): [(s.tube((t, v, F(t)), (t, v, z(t)-.3), .17), s.tube((t, v, F(t)+2.6), (t, w, z(t)-.4), .1), s.tube((t, w, z(t)-.1), (t, w, y(t)-.1), .08), s.tube((t, v0, z(t)-.45), (t, v1, z(t)-.45), .14)) for v, w, v0, v1 in ((3.4, 7.3, -.6, 7.4), (19.9, 15.9, 16., 23.4))]
    for t in (-38, -32, 21.5, 27.5): [s.tube((t, v, s.bed(t)-.2), (t, v, y(t)-.1), .14) for v in (7., 16.3)]
    s.sides(lambda t, v: z(t)-.5, gaps=(((-26, -20), (8, 15.5)), ((-26, -20), (8, 15.5))), seats=4)
    # stairs and lifts at both ends, down to the street and to the terrace in the south
    g = lambda t, v: s.g(t, v)-.3; s.hall(-30.4, -26.6, 1.6, 7.6, 12.55, roof=PALE, col=CONC, over=.1); s.box3(-36, -26, 15.8, 23.4, 12.9, 13.5, CONC, top=FLOOR); s.box3(-36, -26, 15.8, 23.4, s.low(-36, -26, 16, 23)-.4, 12.9, CONC, bottom=False); s.glaze((-36, 23.3), (-36, 15.9), 13.5, 14.6, 2.4, mat='glass')
    s.box3(-31, -20, -.6, 2.2, F(-24)-.5, F(-24), CONC, top=FLOOR); s.box3(-31, -20, 21.3, 23.4, F(-24)-.5, F(-24), CONC, top=FLOOR)
    s.ways(-5.5, s.g(-5, 1)+.05, -20, F(-20), -.5, 2.1); s.glaze((-3, -.7), (-27, -.7), g, lambda t, v: z(t)-.35, 2.6, rows=(3., 8.5, 10.), both=True); s.glaze((-27, -.7), (-27, 6.4), g, lambda t, v: z(t)-.35, 2.4, rows=(3., 8.5, 10.), both=False); s.glaze((-3, 2.2), (-3, -.7), g, lambda t, v: F(t)-.5, 2.4, rows=(3.,), both=False)
    s.lift(-23.4, .8, F(-23)+2.6); s.lift(-23.4, 22.3, F(-23)+2.6)
    s.hall(-3, 16.3, -.6, 7.2, 16.9, roof=PALE, col=CONC, rows=(3,), over=0.); s.ways(-6, s.g(-6, 22)+.05, -20, F(-20), 21.4, 23.3) if s.g(-6, 22) < 15 else None
    s.hall(16.4, 29.3, 4.5, 7.4, 18.9, roof=PALE, col=CONC, rows=(3,), over=0.); s.box3(16.4, 28.4, 1.9, 4.5, 16.6, 16.95, ZINC, 'metal'); s.box3(16.4, 30.5, 4.35, 4.75, 18.9, 19.85, PALE, 'cast')
    E = [(16.4, 15.9), (16.4, 23.4), (39.5, 23.4), (36.8, 15.9)]; Y = (18.8, 18.65, 19.5, 19.5); s.quad([(*p, y) for p, y in zip(E, Y)], PALE, 'membrane', (0, 0, 1))
    for a, b, i, j in zip(E, E[1:]+E[:1], Y, Y[1:]+Y[:1]): s.glaze(b, a, g, 18.2, 2.6, rows=(3,), both=False); s.quad([(*a, 18.15), (*b, 18.15), (*b, j), (*a, i)], CONC, 'cast', (b[1]-a[1], a[0]-b[0], 0))
    return s, 'Marine Drive station', '6ffa0dec', {'across': (-1., 24.)}

ALL = {'patterson-station': patterson, 'metrotown-station': metrotown, 'royal-oak-station': royaloak, 'edmonds-station': edmonds, '22nd-street-station': twentysecond, 'new-westminster-station': newwest, 'columbia-station': columbia, 'sapperton-station': sapperton, 'braid-station': braid,
       'gilmore-station': gilmore, 'brentwood-station': brentwood, 'holdom-station': holdom, 'sperling-station': sperling, 'lake-city-way-station': lakecity, 'production-way-station': production, 'lougheed-station': lougheed, 'burquitlam-station': burquitlam,
       'joyce-station': joyce, 'nanaimo-station': nanaimo, 'rupert-station': rupert, 'renfrew-station': renfrew,
       'stadium-station': stadium, 'main-street-station': mainstreet, 'commercial-station': commercial, 'commercial-millennium-station': commercialmill, '29th-avenue-station': twentyninth, 'vcc-clark-station': vcc, 'marine-drive-station': marine}
if __name__ == '__main__':
    run = subprocess.run; index = [sys.executable, '-m', 'pipeline.common.landmarks']; subprocess.run = lambda a, *k, **q: None if a == index else run(a, *k, **q)                    # the viewer's index once at the end, not after each station
    for slug, f in ALL.items():
        if sys.argv[1:] and slug not in sys.argv[1:]: continue
        s, name, ids, more = f(); s.finish(slug, name, list(outlines(*ids.split())), **more)
    subprocess.run = run; run(index, check=True, cwd=ROOT)
