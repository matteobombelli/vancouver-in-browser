"""SFU's Academic Quadrangle (Arthur Erickson and Geoffrey Massey, 1965): two floors of offices behind deep concrete fins, a square ring lifted on piers round a garden; with the Terry Fox statue, the stone ovoid and the slabs across the pond.
usage: python landmarks/sfu-academic-quadrangle/build.py      (outline, ledges and heights from the 2022 scan; spacing of fins and piers from general knowledge)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, lathe, card, mapped, grime
m = Mesh(('cast', .93, 0, None), ('glass', .1, .45, None), ('membrane', .95, 0, None), ('steel', .5, .4, None), ('grass', .95, 0, None), ('bronze', .45, .55, None), ('lamp', .5, 0, (1.3, 1.05, .7)), ('granite', .8, 0, None), ('warm', .5, 0, (.5, .4, .25)))
CONC, LIGHT, DARK, GLASS, ROOF, BRONZE = (172, 168, 158), (186, 182, 172), (138, 134, 126), (62, 74, 80), (146, 144, 138), (92, 78, 58)
O = Frame(None, 506073, 5458468, 13.35); C = O.xy(-1.15, -1.15); F = Frame(m, *C, 13.35)
H, I, R = 67.45, 53.15, 55.1                                                       # half sizes: outer face; inner face; the top floor set back behind a planted ledge
Z0, Z1, Z2, Z3 = 355.5, 359.3, 361.2, 363.25                                       # underside, upper floor, rim of the ledge, roof
def side(k, half, inner):
    """One face as f(t, o, z): t along it from the middle, o outwards; and its outward normal."""
    d = [(F.u, F.v), (F.v, -F.u), (-F.u, -F.v), (-F.v, F.u)][k]; s = -1 if inner else 1; n, a = d[0]*s, d[1]; o = F.o+d[0]*half
    return (lambda t, q, z: (*(o+a*t+n*q), z)), np.array(n), np.array(a)
def strip(A, n, t0, t1, q, z0, z1, col, mat='cast'): m.quad(A(t0, q, z0), A(t1, q, z0), A(t1, q, z1), A(t0, q, z1), col, mat, (*n, 0))
def flat(A, t0, t1, q0, q1, z, col, up=1, mat='cast'): m.quad(A(t0, q0, z), A(t1, q0, z), A(t1, q1, z), A(t0, q1, z), col, mat, (0, 0, up))
for k in range(4):
    A, n, a = side(k, H, False); b = .95; L = H                                    # --- outer face
    strip(A, n, -L, L, 0, Z0, Z0+.75, CONC); flat(A, -L, L, -b, 0, Z0+.75, LIGHT); strip(A, n, -L+b, L-b, -b, Z0+.75, 358.75, GLASS, 'glass')
    strip(A, n, -L, L, -.45, 358.75, 359.55, CONC); flat(A, -L, L, -b, -.45, 359.55, LIGHT); flat(A, -L, L, -b, -.45, 358.75, DARK, -1); strip(A, n, -L+b, L-b, -b, 359.55, 362.05, GLASS, 'glass')
    strip(A, n, -L, L, 0, 362.05, Z3, LIGHT); flat(A, -L, L, -b, 0, 362.05, DARK, -1); strip(A, n, -L+.9, L-.9, -.9, Z3, 363.8, CONC); strip(A, -n, -L+1.1, L-1.1, -1.15, Z3, 363.8, CONC); flat(A, -L+.9, L-.9, -1.15, -.9, 363.8, LIGHT)
    N = round(2*L/1.52)
    for i in range(N+1):
        t = min(max(-L+2*L*i/N, -L+.14), L-.14); w = .14; strip(A, n, t-w, t+w, .0, Z0+.75, 362.05, LIGHT)
        for s in (-1, 1): m.quad(A(t+s*w, -b, Z0+.75), A(t+s*w, 0, Z0+.75), A(t+s*w, 0, 362.05), A(t+s*w, -b, 362.05), CONC, 'cast', (*(a*s), 0))
    A, n, a = side(k, I, True); L = I                                              # --- face to the garden: the upper floor lies back behind a ledge with plants
    strip(A, n, -L, L, 0, Z0, Z0+.75, CONC); flat(A, -L-b, L+b, -b, 0, Z0+.75, LIGHT); strip(A, n, -L-b, L+b, -b, Z0+.75, 358.75, GLASS, 'glass'); strip(A, n, -L-b, L+b, -.45, 358.75, 359.55, CONC); flat(A, -L-b, L+b, -b, -.45, 358.75, DARK, -1)
    strip(A, n, -L-b, L+b, -.45, 359.55, 360.35, DARK); strip(A, n, -L, L, 0, 360.35, Z2, LIGHT); flat(A, -L, L, -.45, 0, 360.35, DARK, -1); flat(A, -L-.45, L+.45, -.45, 0, Z2, LIGHT); strip(A, -n, -L-.45, L+.45, -.45, 360.3, Z2, CONC); flat(A, -R, R, I-R, -.45, 360.75, (78, 98, 58), mat='grass')
    D, n2, a2 = side(k, R, True); strip(D, n2, -R, R, -.35, 360.2, 362.3, GLASS, 'glass'); strip(D, n2, -R, R, 0, 362.3, Z3, LIGHT); flat(D, -R, R, -.35, 0, 362.3, DARK, -1)
    for t in np.linspace(-R, R, 37): strip(D, n2, t-.09, t+.09, -.25, 360.2, 362.3, DARK)
    N = round(2*L/1.52)
    for i in range(N+1):
        t = min(max(-L+2*L*i/N, -L+.14), L-.14); w = .14; strip(A, n, t-w, t+w, 0, Z0+.75, 360.35, LIGHT)
        for s in (-1, 1): m.quad(A(t+s*w, -b, Z0+.75), A(t+s*w, 0, Z0+.75), A(t+s*w, 0, 360.35), A(t+s*w, -b, 360.35), CONC, 'cast', (*(a*s), 0))
ring = lambda a, b: shapely.Polygon([F.xy(*p) for p in ((-a, -a), (a, -a), (a, a), (-a, a))], [[F.xy(*p) for p in ((-b, -b), (b, -b), (b, b), (-b, b))]])
m.cap(ring(H, R), Z3, ROOF, 'membrane')
for t in shapely.get_parts(shapely.constrained_delaunay_triangles(ring(H, I))): m.tri(*[(x, y, Z0) for x, y in t.exterior.coords[:3]], DARK, 'cast', (0, 0, -1))
mid = (H+I)/2; beam = []
for k in range(4):                                                                 # deep beams under the floor, piers on the two lines they rest on, lamps between
    A, n, a = side(k, H, False); W = H-I; T = np.linspace(-I+1.5, I-1.5, 37)
    for i, t in enumerate(T):
        for s in (-1, 1): m.quad(A(t+s*.18, -W+.8, Z0-.7), A(t+s*.18, -.8, Z0-.7), A(t+s*.18, -.8, Z0), A(t+s*.18, -W+.8, Z0), CONC, 'cast', (*(a*s), 0))
        flat(A, t-.18, t+.18, -W+.8, -.8, Z0-.7, LIGHT, -1)
        if i % 3 == 0:
            for q in (-2.3, -W+2.3):
                g = ground(*A(t, q, 0)[:2])-.6; c = np.array(A(t, q, 0)[:2]); B = Frame(m, *c, np.degrees(np.arctan2(*n))); B.box(-1.15, 1.15, -.45, .45, g, Z0-.7, LIGHT, 'cast', top=False)
        elif i % 3 == 1: c = A(t+.9, -W/2, 0); B = Frame(m, *c[:2], 13.35); B.box(-.35, .35, -.35, .35, Z0-.16, Z0-.05, (255, 236, 200), 'lamp', bottom=True)
    for q in (-.8, -W+.8): strip(A, n if q > -2 else -n, -H+.8 if q > -2 else -I-.8, H-.8 if q > -2 else I+.8, q, Z0-.7, Z0, CONC)
for su in (-1, 1):                                                                 # stair towers in the corners, a glazed cafe in the north-east one
    for sv in (-1, 1):
        u, v = su*(mid+.3), sv*(mid+.3); g = ground(*F.xy(u, v))-.6; F.box(u-3.2, u+3.2, v-3.2, v+3.2, g, Z0, CONC, 'cast', top=False)
        for q in (-1, 1): F.box(u-1.1, u+1.1, v+q*3.24-.03, v+q*3.24+.03, g+.6, g+3.1, (52, 60, 64), 'glass', top=False)
u, v = mid+.2, mid-9.5; g = ground(*F.xy(u, v)); F.box(u-4.6, u+4.6, v-6, v+5.5, g-.3, Z0-.7, (70, 84, 88), 'glass', top=False); [F.box(u-4.66, u+4.66, w-.05, w+.05, g, Z0-.7, DARK, 'steel', top=False) for w in np.arange(v-6, v+5.6, 1.9)]
for e, n, a, b, h in ((506018, 5458505.5, 1.7, 5.4, .95), (506061, 5458530.5, 1.8, 2.2, 1.), (506140.5, 5458510.5, 2.8, 2.8, .85), (506121.5, 5458429.5, 1.9, 4.8, 2.1), (506112.5, 5458397, 2.8, 2.8, .85), (506033.5, 5458412.8, 2, 2, .8), (506004.5, 5458460.5, 1.8, 1.8, .7)): B = Frame(m, e, n, 13.35); B.box(-b, b, -a, a, Z3, Z3+h, (150, 152, 150), 'steel')
# --- in the garden: the zigzag of slabs over the pond, a stone ovoid, Terry Fox running
for i in range(9): u, v = -1.2-2.0*np.sin(i*1.9), -39.5+i*2.45; F.box(u-1.55, u+1.55, v-1.12, v+1.12, 348.9, 349.62, LIGHT, 'cast')
e, n = 506070.5, 5458477.9; g = ground(e, n); lathe(m, (e, n), [(.95, g-.3), (.95, g+.35)], CONC, 'cast', 10); m.cap(shapely.Point(e, n).buffer(.95, 3), g+.35, CONC, 'cast'); lathe(m, (e, n), [(.12, g+.35), (.55, g+.55), (.8, g+.95), (.72, g+1.4), (.45, g+1.8), (.02, g+2.0)], (74, 82, 66), 'granite', 14)
def runner(e, n, head, z, s=1.):
    """A runner in bronze: the left leg forward, the right one an artificial leg, arms bent, curly hair; a plain stand-in."""
    B = Frame(m, e, n, head); t = lambda a, b, r0, r1, c=BRONZE: m.tube(B.at(a[0]*s, a[1]*s, z+a[2]*s), B.at(b[0]*s, b[1]*s, z+b[2]*s), r0*s, r1*s, c, 'bronze', 7, True); P = (120, 104, 78)
    t((.34, -.1, .5), (.02, -.1, .93), .075, .1); t((.16, -.1, .06), (.34, -.1, .5), .05, .075); B.box(.1*s, .4*s, -.15*s, -.05*s, z+.02*s, z+.1*s, BRONZE, 'bronze')
    t((-.12, .1, .52), (.0, .1, .93), .07, .1); t((-.42, .1, .3), (-.12, .1, .52), .03, .04, P); B.box(-.52*s, -.38*s, .05*s, .15*s, z+.18*s, z+.42*s, BRONZE, 'bronze')
    t((-.01, 0, .86), (.0, 0, 1.0), .16, .17); t((.0, 0, 1.0), (.07, 0, 1.42), .16, .19); t((.07, 0, 1.42), (.09, 0, 1.56), .1, .06); lathe(m, B.xy(.12*s, 0), [(.03*s, z+1.52*s), (.1*s, z+1.6*s), (.115*s, z+1.7*s), (.09*s, z+1.8*s), (.02*s, z+1.84*s)], BRONZE, 'bronze', 9)
    for o, f in ((-.24, -1), (.24, 1)): t((.06, o, 1.4), (.06-.16*f, o*1.25, 1.14), .055, .05); t((.06-.16*f, o*1.25, 1.14), (.06+.14-.08*f, o*.95, 1.2), .045, .035)
e, n = 506111.6, 5458464.6; g = ground(e, n); B = Frame(m, e, n, 283); B.box(-.75, .75, -.55, .55, g-.4, g+.16, (120, 118, 114), 'granite'); runner(e, n, 283, g+.16, 1.05)
ids = [i for i, q in mapped((506012, 5458470)).items() if 5500 < q.area < 7500]; print(ids)
card('sfu-academic-quadrangle', 'SFU Academic Quadrangle', *C, 200, ids); smooth(m, mats=('bronze', 'granite')); grime(m, ('cast',), 120, .15, .92, 5, 3., .3); m.write('sfu-academic-quadrangle', leaf(*C))
