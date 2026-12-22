"""Granville Island: the neon sign over the way in under the bridge, the Public Market's coloured corrugated sheds with their big letters, and the six
Ocean Concrete silos painted as giants. usage: python landmarks/granville-island/build.py
From the 2022 scan: ground 3.7 m, shed eaves 8 to 10 m and ridges 12 to 13 m, silos 3.5 m in radius up to 27.6 m, batching tower 31 m.
The giants are NOT a copy of OSGEMEOS' mural "Giants": only coloured faces and clothes in broad shapes, made up here. The sign is a stand-in too:
its place on Anderson Street and its shape are approximate."""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, outline, UP

M = Build(490200, 5457650, ('wall', .7, .15, None), ('roof', .5, .35, None), ('glass', .12, .35, None), ('lit', .6, 0, (.8, .6, .3)),
          ('red', .5, 0, (2.0, .1, .05)), ('white', .5, 0, (1.1, 1.05, .9)), ('blue', .5, 0, (.15, .5, 1.6)), ('paint', .75, 0, (.06, .055, .05)), ('steel', .45, .6, None))
GL, TRIM, DARK = (58, 76, 88), (226, 224, 214), (56, 60, 64)

# ---------------- the market sheds
def shade(c, k): return tuple(int(min(255, v*k)) for v in c)

def corrugated(a, b, z0, z1, col, door=True):
    """A corrugated wall from a to b: ribs in two shades, a shop front of glass at the foot, a row of windows under the eaves."""
    a, b = np.array(a), np.array(b); L = np.linalg.norm(b-a)
    if L < .5: return
    d = (b-a)/L; n = np.array((d[1], -d[0]))
    def panel(t0, t1, za, zb, c, o=0., m='wall'): M.quad((*(a+d*t0+n*o), za), (*(a+d*t1+n*o), za), (*(a+d*t1+n*o), zb), (*(a+d*t0+n*o), zb), c, m, (*n, 0))
    k = max(1, round(L/.7))
    for i in range(k): panel(L*i/k, L*(i+1)/k, z0, z1, shade(col, 1. if i % 2 else .84))
    bays = int(L//4)
    for i in range(bays):
        t = (L-bays*4)/2+i*4+.6; g = M.gz(a+d*t)
        if door:
            lit = M.rng.random() < .6
            panel(t, t+2.8, g+.1, min(g+3.2, z1-.4), (236, 204, 140) if lit else GL, .06, 'lit' if lit else 'glass')
            panel(t-.15, t+2.95, g+3.2, g+3.5, TRIM, .12)
            panel(t+1.36, t+1.44, g+.1, g+3.2, TRIM, .09)
        if z1-g > 6: panel(t+.3, t+2.5, z1-1.7, z1-.6, GL, .06, 'glass')
    panel(0, L, z1-.3, z1+.15, TRIM, .1)

def gable(f, u0, u1, v0, v1, eave, ridge, col, roof):
    """A pitched roof with its ridge along u, over a rectangle, and the two end walls."""
    vm = (v0+v1)/2
    for v, s in ((v0-.4, -1), (v1+.4, 1)):
        M.quad(f(u0-.3, v, eave), f(u1+.3, v, eave), f(u1+.3, vm, ridge), f(u0-.3, vm, ridge), roof, 'roof', f.d(0, s, 1.5))
        for u in np.arange(u0+.6, u1, 1.4):
            M.quad(f(u-.07, v, eave+.06), f(u+.07, v, eave+.06), f(u+.07, vm, ridge+.06), f(u-.07, vm, ridge+.06), shade(roof, 1.25), 'roof', f.d(0, s, 1.5))
    for u, s in ((u0, -1), (u1, 1)):
        M.tri(f(u, v0, eave), f(u, v1, eave), f(u, vm, ridge-.05), col, 'wall', f.d(s, 0))
    M.box(f, u0-.35, u1+.35, vm-.2, vm+.2, ridge-.05, ridge+.2, TRIM, 'roof')

def shed(prefix, col, eave, roof, gables=()):
    poly = shapely.geometry.polygon.orient(outline(prefix)[0][1].simplify(.7)); c = np.array(poly.centroid.coords)[0]
    ring = [np.array(p) for p in poly.exterior.coords[:-1]]
    for a, b in zip(ring, ring[1:]+ring[:1]): corrugated(a, b, min(M.gz(a), M.gz(b))-.4, eave, col)
    M.cap(poly, eave, shade(roof, .9), 'roof')
    return [gable(Frame(*c, ang), u0, u1, v0, v1, e, r, col, roof) for ang, u0, u1, v0, v1, e, r in gables], Frame(*c, 39.6)

MUSTARD, RED, BLUE, TEAL, ORANGE, SAGE = (214, 164, 62), (164, 62, 48), (82, 118, 146), (62, 128, 118), (206, 116, 58), (138, 156, 110)
GREY, GREEN, RUST = (132, 138, 140), (84, 122, 104), (150, 88, 68)
_, fn = shed('c8d6df06', MUSTARD, 8.0, GREY, [(39.7, -35.4, 26, -12.5, 13.4, 8.0, 12.9), (39.7, 26, 44.5, -3.8, 6.2, 8.0, 11.8)])
_, fw = shed('82cf004c', RED, 8.8, GREY, [(39.5, -16, -3.5, -11.3, 12, 8.8, 12.0), (39.5, -3.5, 14.8, -2.5, 4, 8.8, 11.7)])
shed('be2c00c6', BLUE, 9.3, GREEN)
shed('520f11d8', TEAL, 8.6, RUST, [(39.6, -16.8, 19, -10.9, 1.5, 8.6, 12.8), (39.6, -16.8, 19, 1.5, 13.7, 8.6, 12.6)])
shed('4ff3001c', ORANGE, 9.9, GREEN, [(39.5, -15.6, 15.6, -7.6, 7.6, 9.9, 12.4)])
shed('c4962fc2', SAGE, 8.6, RUST, [(91, 9, 27.5, -15, 20.5, 8.6, 11.8)])

def sign(centre, out, text, h, z):
    """A white-lettered red board standing proud of a wall, facing `out`."""
    out = np.array(out)/np.linalg.norm(out); right = np.cross(UP, out); c = np.array((*centre[:2], 0)); W = (len(text)*6-1)*h/7/2+.7
    q = lambda t, zz, o: c+right*t+out*o+(0, 0, zz)
    M.quad(q(-W, z-.5, 0), q(W, z-.5, 0), q(W, z+h+.5, 0), q(-W, z+h+.5, 0), (150, 36, 32), 'wall', out)
    M.quad(q(-W, z-.5, -.12), q(W, z-.5, -.12), q(W, z+h+.5, -.12), q(-W, z+h+.5, -.12), DARK, 'wall', -out)
    M.text(q(0, z, 0), right, text, h, (244, 240, 228), 'white', depth=.08)

sign(fn(-12, 14.2), fn.d(0, 1), 'PUBLIC MARKET', 2.0, 9.2)        # to the north-west, over the parking
sign(fw(-16.9, .3), fw.d(-1, 0), 'PUBLIC MARKET', 1.6, 7.0)       # to the south-west, over the street
sign(fn(45.0, 1.2), fn.d(1, 0), 'MARKET', 1.6, 7.0)               # to the water

# ---------------- the neon sign at the way in
f = Frame(490031, 5457473, 49-90)           # u across Anderson Street, v along it (into the island)
g = M.gz(f(0, 0)); HW = 9.0
for s in (-1, 1):
    for du in (-.45, .45): M.tube(f(s*HW+du, 0, g-.5), f(s*HW+du, 0, g+8.6), .16, .16, (60, 66, 72), 'steel', 6)
    for z in np.arange(g+.8, g+8.4, 1.2): M.tube(f(s*HW-.45, 0, z), f(s*HW+.45, 0, z+1.0), .07, .07, (60, 66, 72), 'steel', 4)
    M.box(f, s*HW-.8, s*HW+.8, -.6, .6, g-.5, g+.5, (150, 146, 138), 'wall')
M.box(f, -HW-.6, HW+.6, -.2, .2, g+5.7, g+7.9, (26, 40, 66), 'wall')
for s in (-1, 1):
    right = f.d(-s, 0); out = np.cross(right, UP)
    M.text(f(0, s*.2, g+6.15), right, 'GRANVILLE ISLAND', 1.25, (255, 92, 70), 'red', depth=.07)
    for z, col, m in ((g+5.85, (90, 180, 255), 'blue'), (g+7.75, (90, 180, 255), 'blue')): M.tube(f(-HW-.3, s*.27, z), f(HW+.3, s*.27, z), .07, .07, col, m, 4)
arc = [(HW*np.cos(t), g+8.1+2.3*np.sin(t)) for t in np.linspace(0, np.pi, 19)]
for (u0, z0), (u1, z1) in zip(arc, arc[1:]):
    M.tube(f(u0, 0, z0), f(u1, 0, z1), .2, .2, (26, 40, 66), 'steel', 4)
    for v in (-.24, .24): M.tube(f(u0, v, z0), f(u1, v, z1), .08, .08, (255, 92, 70), 'red', 3)
    M.tube(f(u1, 0, g+7.9), f(u1, 0, z1), .06, .06, (60, 66, 72), 'steel', 3)

# ---------------- the six silos, painted as giants
SIL = [(490317.1, 5457656.6), (490321.7, 5457650.7), (490326.3, 5457645.0), (490331.2, 5457639.1), (490336.0, 5457633.2), (490341.2, 5457627.4)]
R, TOP, G = 3.7, 29.2, 3.6      # a little fat and tall, to cover generic drums left where no id lists them
SKIN = [(238, 190, 62), (240, 196, 72), (232, 178, 56), (240, 200, 80), (236, 186, 60), (238, 192, 68)]
CAP = [(196, 52, 48), (42, 108, 176), (112, 62, 140), (38, 140, 96), (228, 110, 40), (206, 64, 120)]
SHIRT = [(40, 132, 168), (206, 74, 52), (232, 190, 60), (132, 72, 150), (60, 148, 84), (226, 108, 150)]
LEGS = [(62, 70, 128), (86, 128, 72), (172, 60, 70), (60, 104, 150), (130, 90, 60), (58, 62, 72)]
def band(c, z0, z1, col, r=R, a0=0., a1=2*np.pi, seg=24, m='paint'):
    k = max(1, int(np.ceil((a1-a0)/(2*np.pi)*seg)))
    for i in range(k):
        p, q = a0+(a1-a0)*i/k, a0+(a1-a0)*(i+1)/k; P = lambda t, z: (c[0]+r*np.cos(t), c[1]+r*np.sin(t), z)
        M.quad(P(p, z0), P(q, z0), P(q, z1), P(p, z1), col, m, (np.cos((p+q)/2), np.sin((p+q)/2), 0))
def patch(c, ang, x, z, rx, rz, col, lift, n=10):
    """An oval painted on the silo facing `ang`: x metres sideways, at height z."""
    P = lambda dx, zz: (c[0]+(R+lift)*np.cos(ang+dx/R), c[1]+(R+lift)*np.sin(ang+dx/R), zz)
    o = (np.cos(ang+x/R), np.sin(ang+x/R), 0)
    ring = [P(x+rx*np.cos(t), z+rz*np.sin(t)) for t in np.arange(n)*2*np.pi/n]
    for a, b in zip(ring, ring[1:]+ring[:1]): M.tri(P(x, z), a, b, col, 'paint', o)
for k, c in enumerate(SIL):
    seg = 24
    band(c, G-.6, 4.8, (60, 50, 44)); band(c, 4.8, 12.0, LEGS[k]); band(c, 12.0, 12.7, (48, 40, 36))
    for i, z in enumerate(np.arange(12.7, 18.4, .95)): band(c, z, min(z+.95, 18.4), SHIRT[k] if i % 2 == 0 else tuple((np.array(SHIRT[k])*.6+90).astype(int).tolist()))
    band(c, 18.4, 24.4, SKIN[k]); band(c, 24.4, TOP, CAP[k]); band(c, 24.4, 25.0, (236, 232, 222), R+.04)
    M.cap(shapely.Point(c).buffer(R, 6), TOP, (166, 164, 156), 'wall')
    for ang in (np.radians(219), np.radians(39)):                           # a face toward the island and one toward the water
        for s in (-1, 1):
            patch(c, ang, s*1.15, 22.5, .72, .62, (244, 242, 232), .03); patch(c, ang, s*1.0+.1*(k % 3-1), 22.4, .3, .32, (30, 26, 28), .06)
            patch(c, ang, s*1.15, 23.45, .8, .16, (100, 62, 40), .04)
            patch(c, ang, s*1.95, 20.9, .5, .3, (228, 132, 80), .03)
            patch(c, ang, s*1.6, 7.0 if k % 2 else 6.6, .55, 1.8, tuple(int(v*.7) for v in LEGS[k]), .03)    # knees
            patch(c, ang, s*1.2, 4.3, 1.0, .7, (44, 34, 30), .05)                                             # shoes
        patch(c, ang, 0, 21.0, .34, .8, (210, 140, 52), .05)
        patch(c, ang, 0, 19.5, 1.15 if k % 2 else .8, .42 if k % 2 else .62, (150, 48, 40), .05); patch(c, ang, 0, 19.72 if k % 2 else 19.5, .9 if k % 2 else .45, .14 if k % 2 else .32, (244, 240, 230) if k % 2 else (84, 24, 24), .08)
        patch(c, ang, 0, 15.6, 1.3, .7, SKIN[k], .05); patch(c, ang, 0, 26.4, .55, .55, (240, 236, 224), .03)
# the batching tower, the conveyor to the silos and the walkway along their tops
tc = (490318.3, 5457612.9)
M.revolve(tc, [(5.15, 3.2), (5.15, 28.5), (.6, 31.6)], (150, 148, 140), 'steel', seg=16)
for a in np.arange(4)*np.pi/2+.5: M.tube((tc[0]+4*np.cos(a), tc[1]+4*np.sin(a), 3.4), (tc[0]+4*np.cos(a), tc[1]+4*np.sin(a), 18), .3, .3, (110, 112, 112), 'steel', 4)
M.tube((*tc, 29.0), (*SIL[3], 30.0), .7, .7, (112, 118, 122), 'steel', 4, cap=True)
M.tube((*SIL[0], 30.2), (*SIL[5], 30.2), .5, .5, (112, 118, 122), 'steel', 4, cap=True)
for c in SIL: M.tube((*c, TOP), (*c, 30.2), .25, .25, (112, 118, 122), 'steel', 4)

M.save('granville-island', 'Granville Island', 420, [i for i, _ in outline('c8d6df06', '82cf004c', 'be2c00c6', '520f11d8', '4ff3001c', 'c4962fc2')]
       +['city:%d' % i for i in (46202, 46204, 46205, 46206, 46207)])    # the silos as the 2015 city footprints have them
