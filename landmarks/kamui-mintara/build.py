"""Kamui Mintara, "Playground of the Gods" (Ainu carvers Nuburi Toko and Shusei Toko, 1990), Burnaby Mountain Park, AS STAND-INS ONLY. The poles are the work of
particular carvers with a meaning of their own; nothing here copies a carving, figure, face or sign. Each is a plain weathered post where the 2022 scan has one, of the height
it has there, with turned rings; the figures on top are plain rounded bodies of a bird, a bear or a whale. Which figure sits on which pole is not known here: that is invented.
usage: python landmarks/kamui-mintara/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, lathe, card
m = Mesh(('carved', .9, 0, None), ('granite', .9, 0, None), ('steel', .5, .4, None)); W, D, P, S = (150, 128, 104), (112, 92, 74), (168, 148, 124), (128, 126, 120)
rng = np.random.default_rng(7)
def blob(c, a, r1, r2, k=W, sides=10, squash=1., n=6):
    """A rounded body from end to end along `a` (its half length), radii r1 (across) and r2 (up)."""
    c, a = np.array(c, float), np.array(a, float); L = np.linalg.norm(a); d = a/L; s = np.cross(d, (0, 0, 1)) if abs(d[2]) < .9 else np.array([1., 0, 0]); s = s/np.linalg.norm(s); t = np.cross(s, d)
    R = [[c+d*L*np.cos(i*np.pi/n)+(s*r1*np.cos(j*2*np.pi/sides)+t*r2*np.sin(j*2*np.pi/sides))*np.sin(i*np.pi/n)**squash for j in range(sides)] for i in range(n+1)]
    for i in range(n):
        for j in range(sides): p = [R[i][j], R[i][(j+1) % sides], R[i+1][(j+1) % sides], R[i+1][j]]; m.quad(*map(tuple, p), k, 'carved', tuple(np.mean(p, 0)-c))
def bird(c, h, s=1.):
    x, y, z = c; f = np.array([np.sin(np.radians(h)), np.cos(np.radians(h)), 0]); g = np.array([f[1], -f[0], 0]); b = lambda u, v, w: np.array(c)+f*u*s+g*v*s+np.array([0, 0, w*s])
    blob(b(0, 0, .42), (0, 0, .46*s), .3*s, .27*s, W); blob(b(.05, 0, .92), (0, 0, .2*s), .21*s, .2*s, P); m.tube(tuple(b(.2, 0, .92)), tuple(b(.36, 0, .84)), .06*s, .01, D, 'carved', 5)
    for q in (-1, 1): blob(b(-.06, q*.27, .42), f*-.1*s+np.array([0, 0, .36*s]), .07*s, .17*s, D, 8)
def bear(c, h, s=1.):
    f = np.array([np.sin(np.radians(h)), np.cos(np.radians(h)), 0]); g = np.array([f[1], -f[0], 0]); b = lambda u, v, w: np.array(c)+f*u*s+g*v*s+np.array([0, 0, w*s])
    blob(b(-.05, 0, .5), f*.6*s+np.array([0, 0, .05*s]), .27*s, .3*s, D); blob(b(.62, 0, .66), f*.26*s, .19*s, .19*s, D); blob(b(.86, 0, .6), f*.13*s, .09*s, .08*s, W, 7, 1, 4)
    for u in (-.38, .3):
        for v in (-.16, .16): m.tube(tuple(b(u, v, -.02)), tuple(b(u, v, .42)), .11*s, .12*s, D, 'carved', 7)
    for v in (-.13, .13): blob(b(.55, v, .85), (0, 0, .07*s), .06*s, .05*s, D, 6, 1, 3)
def pole(e, n, h, top=None, r=.27, head=200, s=1.):
    g = ground(e, n); H = h-{'bird': 1.12*s, 'bear': .95*s}.get(top, 0); Q = [(r*1.12, g-.9), (r*1.12, g+.25)]; z = .25
    while z < H-1.2:                                                               # turned rings at uneven steps
        k = .55+rng.random()*.75; f = 1-.22*z/H; Q += [(r*f*1.04, g+z), (r*f*.98, g+z+k-.16), (r*f*.8, g+z+k-.1), (r*f*.8, g+z+k)]; z += k
    Q += [(r*.8, g+z+.05), (r*.76, g+H-.12), (r*.9, g+H-.1), (r*.9, g+H), (.01, g+H)]
    lathe(m, (e, n), Q, [W, P, (142, 122, 102)][int(rng.integers(3))], 'carved', 10); lathe(m, (e, n), [(.44, g-1.), (.44, g+.06), (.01, g+.08)], S, 'granite', 12)
    if top: {'bird': bird, 'bear': bear}[top]((e, n, g+H), head, s)
    return g
def beam(a, b, r=.17, k=W): m.tube(a, b, r, r*.92, k, 'carved', 10, True)
for e, n, h, t, hd in ((504627.6, 5458927.1, 9.8, 'bird', 215), (504630.2, 5458928.7, 8.5, 'bear', 215), (504627.3, 5458936.5, 5.1, 'bird', 120), (504632.5, 5458945.2, 4.9, 'bird', 200), (504636.3, 5458951.3, 9.9, 'bird', 215), (504648.1, 5458949.2, 9.3, 'bear', 215), (504649.5, 5458951.6, 9.1, 'bird', 215),
                       (504652.4, 5458959.1, 7.9, 'bear', 215), (504653.4, 5458960.5, 10.1, 'bird', 215), (504665.5, 5458973.9, 7.5, 'bird', 215), (504668.7, 5458959.3, 7.7, 'bear', 215), (504667.3, 5458948.3, 10., 'bird', 215), (504664.4, 5458939.3, 10., 'bear', 215), (504664.3, 5458927.4, 9.9, 'bird', 215), (504639.8, 5458937.1, 3.0, 'bird', 90)): pole(e, n, h, t, head=hd)
A = [(504675.0, 5458947.6, 9.8, 'bird'), (504677.7, 5458950.5, 10., 'bear'), (504680.2, 5458951.9, 6.4, None), (504682.3, 5458953.8, 9.6, 'bird'), (504686.7, 5458956.4, 10., 'bird')]; G = [pole(e, n, h, t, head=215) for e, n, h, t in A]
for i, j, z in ((0, 1, 6.5), (2, 3, 6.2), (3, 4, 6.4)):                              # the linked row: beams between the tall poles, a small figure on each
    a, b = np.array(A[i][:2]), np.array(A[j][:2]); d = (b-a)/np.hypot(*(b-a)); za, zb = G[i]+z, G[j]+z; beam((*(a-d*.5), za), (*(b+d*.5), zb)); beam((*a, za-3.4), (*b, zb-3.4), .11); c = (a+b)/2; h = np.degrees(np.arctan2(*d))
    if j != 1: bird((*c, (za+zb)/2+.14), h+90, .5)
c = np.array([504629.35, 5458940.85]); g = ground(*c); lathe(m, c, [(.3, g+3.6), (.34, g+4.1), (.3, g+4.55), (.01, g+4.65)], D, 'carved', 12)      # four arms on legs
for a, z in ((76, 3.75), (346, 3.85), (256, 4.05), (166, 4.05)):
    d = np.array([np.sin(np.radians(a)), np.cos(np.radians(a))]); p, q = c+d*2.2, c+d*3.1; beam((*(c+d*.1), g+4.3), (*q, g+z)); m.tube((*p, ground(*p)-.9), (*p, g+z+.1), .16, .14, W, 'carved', 9); blob((*q, g+z+.05), (*(d*.36), .06), .2, .2, D, 8)
a, b = np.array([504643.0, 5458923.8]), np.array([504662.3, 5458919.3]); L = np.hypot(*(b-a)); d = (b-a)/L; hz = lambda s: np.interp(s, [0, 8.5, 20], [6.05, 3.35, 1.15]); Z = lambda s: ground(*(a+d*s))+hz(s); v = np.array([d[1], -d[0]])
for s0, s1 in ((0, 8.5), (8.5, L)): beam((*(a+d*s0), Z(s0)), (*(a+d*s1), Z(s1)), .27, W)   # the long leaning trunk with a whale's back and fin on it, over a cross beam
for s in (1.5, 4, 10.5, 13, 15.5, 18): lathe(m, a+d*s, [(.3, Z(s)-.34), (.34, Z(s)-.3), (.34, Z(s)+.3), (.3, Z(s)+.34), (.01, Z(s)+.35)], D, 'carved', 10)
blob((*(a+d*5.4), Z(5.4)+.35), (*(d*2.1), Z(7.5)-Z(5.4)), .42, .5, D, 12, .8, 8); f = a+d*5.2
for w in (-1, 1): m.tri((*(f-d*.4+v*w*.05), Z(4.8)+.7), (*(f+d*.55+v*w*.05), Z(5.7)+.7), (*(f+d*.35), Z(5.2)+1.6), D, 'carved', (*(v*w), .1))
x = a+d*8.4; beam((*(x-v*2.3), ground(*x)+2.75), (*(x+v*2.3), ground(*x)+2.75), .16)
for w in (-1.7, 1.7): p = x+v*w; m.tube((*p, ground(*p)-.9), (*p, ground(*x)+2.75), .17, .15, W, 'carved', 9)
for s in (1.2, 19.): p = a+d*s; m.tube((*p, ground(*p)-.9), (*p, Z(s)-.1), .19, .17, W, 'carved', 9)
card('kamui-mintara', 'Kamui Mintara (Playground of the Gods)', 504657, 5458943, 80, []); smooth(m); m.write('kamui-mintara', leaf(504657, 5458943))
