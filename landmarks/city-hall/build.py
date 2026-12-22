"""Vancouver City Hall (453 W 12th): the pale stepped Moderne tower of 1936 with a neon clock on each of its four faces, the lower wings, and the
granite steps down the north lawn. usage: python landmarks/city-hall/build.py
From the 2022 scan (ground 43 m): outer blocks' roof 55 m, wings 61 m and 68 m, tower steps 83 / 85 / 88 m, penthouse 90 m, flagpole 102 m.
Plan from the OSM outline and parts. Frame: u east (-1.8 degrees), v north."""
import numpy as np, shapely
from l6 import Build, Frame, outline, UP

f = Frame(491711, 5456464.5, -1.8)
M = Build(491711, 5456464, ('stone', .85, 0, None), ('glass', .15, .35, None), ('lit', .6, 0, (.55, .4, .2)), ('neon', .5, 0, (1.6, .08, .04)),
          ('face', .6, 0, (.28, .27, .23)), ('tower', .85, 0, (.10, .095, .075)), ('metal', .4, .6, None))
W, W2, SH, ROOF, GL, GRAN, FR = (222, 219, 205), (233, 231, 219), (196, 192, 178), (150, 148, 140), (48, 60, 72), (150, 146, 138), (96, 110, 104)

ids = [i for i, _ in outline('2c17be02', '0b54056f', '13b50891', '2f54e6ee', '580d16d4', '7e0afcd7', 'b85c9029', 'ca42b556')]
base = outline('2c17be02')[0][1].simplify(.5); base = shapely.geometry.polygon.orient(base)
ring = [np.array(p) for p in base.exterior.coords[:-1]]
g0 = min(M.gz(p) for p in ring)-.5; G = 43.0

# ---- three storeys round the whole stepped outline
rows = [(G+1.0, G+3.0), (G+4.6, G+7.2), (G+8.5, G+10.8)]
M.walls(ring, g0, 54.9, rows, W, GL, bay=3.1, roof=ROOF, pier=1.35, depth=.3, lit=.18, mull=FR, span=SH)
for a, b in zip(ring, ring[1:]+ring[:1]):
    d = b-a; L = np.linalg.norm(d)
    if L < .3: continue
    d /= L; n = np.array([d[1], -d[0]])
    M.prism([a-d*.2-n*.3, a-d*.2+n*.2, b+d*.2+n*.2, b+d*.2-n*.3][::-1], 54.9, 55.8, W2)   # parapet
    M.prism([a, a+n*.1, b+n*.1, b][::-1], G+3.6, G+4.0, W2, top=True)

# ---- the wings step up towards the tower
def block(u0, u1, v0, v1, z0, z1, rows, bay=3.0, roof=ROOF, m='stone', cop=True, **k):
    k = {'pier': 1.2, 'depth': .3, 'lit': .18, 'mull': FR, 'span': SH} | k
    M.walls(f.rect(u0, u1, v0, v1), z0, z1, rows, W, GL, bay=bay, roof=roof, m=m, **k)
    if cop:
        for r in ((u0-.2, u1+.2, v0-.2, v0+.3), (u0-.2, u1+.2, v1-.3, v1+.2), (u0-.2, u0+.3, v0+.3, v1-.3), (u1-.3, u1+.2, v0+.3, v1-.3)):
            M.box(f, *r, z1-.1, z1+.6, W2, m)
for s in (-1, 1):
    u0, u1 = sorted((s*15.4, s*30.3)); block(u0, u1, -6.8, 7.6, 55, 60.7, [(56.3, 59.4)])
    u0, u1 = sorted((s*7.6, s*15.4)); block(u0, u1, -6.2, 6.9, 55, 67.6, [(56.3, 58.7), (60, 62.4), (63.7, 66.2)], bay=2.6)

# ---- the tower: shaft with recessed window strips between tall piers, then three set-backs
def face(a, b, z0, z1, strips, sw, m='tower'):
    """A tower face: plain stone with `strips` tall window slots, each sw wide, recessed, divided by dark spandrels per storey."""
    a, b = np.array(a), np.array(b); L = np.linalg.norm(b-a); d = (b-a)/L; n = np.array([d[1], -d[0]])
    at = lambda t, o, z: (*(a+d*t+n*o), z)
    def panel(t0, t1, za, zb, c, o=0., mm=m): M.quad(at(t0, o, za), at(t1, o, za), at(t1, o, zb), at(t0, o, zb), c, mm, (*n, 0))
    gap = (L-strips*sw)/(strips+1); t = 0.
    for i in range(strips+1):
        panel(t, t+gap, z0, z1, W); t += gap
        if i == strips: break
        for tt, sg in ((t, 1), (t+sw, -1)): M.quad(at(tt, -.5, z0), at(tt, 0, z0), at(tt, 0, z1), at(tt, -.5, z1), SH, m, (*(d*sg), 0))
        M.quad(at(t, -.5, z1), at(t+sw, -.5, z1), at(t+sw, 0, z1), at(t, 0, z1), SH, m, (0, 0, -1))
        z = z0
        while z < z1-.5:
            top = min(z+3.6, z1)
            panel(t, t+sw, z, min(z+1.0, top), FR, -.45)
            if top-z > 1.2:
                panel(t, t+sw, z+1.0, top, GL, -.5, 'glass')
                if M.rng.random() < .25: panel(t+.1, t+sw-.1, z+1.1, top-.1, (232, 200, 145), -.47, 'lit')
                panel(t+sw/2-.06, t+sw/2+.06, z+1.0, top, FR, -.43)
            z = top
        t += sw
core = (-7.7, 7.7, -9.0, 8.8)
u0, u1, v0, v1 = core; C = f.rect(*core)
for i, (a, b) in enumerate(zip(C, C[1:]+C[:1])):
    face(a, b, 55, 73.5, 3, 1.9)
    face(a, b, 73.5, 83.0, 0, 0)
M.cap(shapely.Polygon(C), 83, ROOF, 'tower')
# corner piers and the central bays standing proud, ending in steps
for u in (u0, u1):
    for v in (v0, v1): M.box(f, u-.55, u+.55, v-.55, v+.55, 55, 81.6, W2, 'tower')
for s, v, a in ((-1, v0, 'v'), (1, v1, 'v'), (-1, u0, 'u'), (1, u1, 'u')):   # a slightly projecting centre on each face, carrying the clock
    hw = 4.3
    r = (-hw, hw, min(v, v+s*.6), max(v, v+s*.6)) if a == 'v' else (min(v, v+s*.6), max(v, v+s*.6), -hw, hw)
    M.box(f, *r, 73.5, 84.0, W2, 'tower')
    for t in (-hw+.35, -1.45, 1.45, hw-.35):
        q = (t-.3, t+.3, min(v+s*.6, v+s*.95), max(v+s*.6, v+s*.95)) if a == 'v' else (min(v+s*.6, v+s*.95), max(v+s*.6, v+s*.95), t-.3, t+.3)
        M.box(f, *q, 65, 73.5 if abs(t) > 2 else 74.2, W2, 'tower')
    # the clock: a round pale face, dark rim, neon ring, hour bars and hands
    cz = 78.6; R = 3.0
    if a == 'v': c, right, out = f(0, v+s*.66, cz), f.d(-s, 0), f.d(0, s)
    else: c, right, out = f(v+s*.66, 0, cz), f.d(0, s), f.d(s, 0)
    P = lambda r, q, o=0.: c+right*(r*np.sin(q))+np.array(UP)*(r*np.cos(q))+out*o
    Q = np.arange(33)*2*np.pi/32
    for q0, q1 in zip(Q, Q[1:]):
        M.tri(P(0, 0, .08), P(R, q0, .08), P(R, q1, .08), (238, 236, 222), 'face', out)
        M.quad(P(R, q0, .2), P(R+.45, q0, .2), P(R+.45, q1, .2), P(R, q1, .2), (70, 74, 72), 'metal', out)
        M.quad(P(R-.02, q0, .26), P(R+.14, q0, .26), P(R+.14, q1, .26), P(R-.02, q1, .26), (214, 70, 52), 'neon', out)
    def bar(q, r0, r1, w, col, mm, o):
        d = right*np.sin(q)+np.array(UP)*np.cos(q); e = right*np.cos(q)-np.array(UP)*np.sin(q); p0, p1 = c+d*r0+out*o, c+d*r1+out*o
        M.quad(p0-e*w, p0+e*w, p1+e*w, p1-e*w, col, mm, out)
    for h in range(12):
        big = h % 3 == 0; bar(h*np.pi/6, R*(.66 if big else .74), R*.9, .17 if big else .09, (205, 60, 44), 'neon', .16)
    bar(np.radians(-60), -.3, R*.55, .17, (60, 40, 36), 'neon', .22); bar(np.radians(60), -.4, R*.82, .12, (60, 40, 36), 'neon', .25)
# the crown: set-backs at 83, 85 and 88 m
def tier(u0, u1, v0, v1, z0, z1, strips, col=W):
    r = f.rect(u0, u1, v0, v1)
    for a, b in zip(r, r[1:]+r[:1]): face(a, b, z0, z1, strips, .7)
    M.cap(shapely.Polygon(r), z1, ROOF, 'tower')
    for q in ((u0-.15, u1+.15, v0-.15, v0+.25), (u0-.15, u1+.15, v1-.25, v1+.15), (u0-.15, u0+.25, v0+.25, v1-.25), (u1-.25, u1+.15, v0+.25, v1-.25)): M.box(f, *q, z1-.1, z1+.35, W2, 'tower')
tier(-6.9, 6.9, -9.8, 9.3, 83, 85.0, 0)
tier(-6.0, 6.0, -8.7, 7.8, 85, 88.3, 5)
M.box(f, -2.4, 2.5, -5.7, 1.6, 88.3, 90.2, W2, 'tower')
M.revolve(f(2.6, -5)[:2], [(.16, 89), (.05, 102)], (190, 190, 186), 'metal', seg=5)
M.revolve(f(0, -1)[:2], [(.1, 90), (.04, 97)], (190, 190, 186), 'metal', seg=4)

# ---- the doors: tall north entrance bay, the south one on 12th
for s, v in ((1, 18.45), (-1, -19.1)):
    hw = 5.2 if s > 0 else 3.6
    if s > 0:
        M.box(f, -7.0, 7.0, 11.5, 18.2, 55.0, 59.2, W, top=ROOF)
        M.box(f, -7.2, 7.2, 18.0, 18.6, 58.9, 59.8, W2)
    vv = (v, v+.35) if s > 0 else (v-.35, v)
    for k in range(4):
        u = -hw+k*2*hw/3; M.box(f, u-.45, u+.45, *vv, G, G+10.5, W2)
    for k in range(3):
        u = -hw+(k+.5)*2*hw/3
        q = lambda du, z, o: f(u+du*s, v+s*o, z)
        M.quad(q(-1.1, G+.6, .06), q(1.1, G+.6, .06), q(1.1, G+4.2, .06), q(-1.1, G+4.2, .06), (80, 66, 44), 'metal', f.d(0, s))
        M.quad(q(-.9, G+.7, .1), q(.9, G+.7, .1), q(.9, G+3.4, .1), q(-.9, G+3.4, .1), (222, 190, 130), 'lit', f.d(0, s))
        M.quad(q(-1.1, G+5.0, .06), q(1.1, G+5.0, .06), q(1.1, G+10.0, .06), q(-1.1, G+10.0, .06), GL, 'glass', f.d(0, s))
    M.box(f, -hw-.6, hw+.6, *((v, v+.9) if s > 0 else (v-.9, v)), G+10.3, G+11.0, W2)

# ---- terrace steps at the door, and the flights down the north lawn
def flight(v0, v1, hw, z0, z1, n):
    """Steps falling from z0 at v0 to z1 at v1."""
    for k in range(n):
        a, b = v0+(v1-v0)*k/n, v0+(v1-v0)*(k+1)/n; z = z0+(z1-z0)*(k+1)/n
        M.box(f, -hw, hw, a, b, min(z, M.gz(f(0, (a+b)/2)))-.8, max(z, M.gz(f(0, (a+b)/2))+.12), GRAN, top=(170, 166, 156))
    for u in (-hw-.5, hw+.5):
        for k in range(4):
            a, b = v0+(v1-v0)*k/4, v0+(v1-v0)*(k+1)/4; z = z0+(z1-z0)*(k+.5)/4
            M.box(f, u-.5, u+.5, a, b, M.gz(f(u, b))-.8, max(z, M.gz(f(u, (a+b)/2)))+.7, (190, 186, 174))
flight(18.8, 22.5, 8.0, G+.65, M.gz(f(0, 22.5)), 5)
flight(31.0, 47.0, 5.0, M.gz(f(0, 31)), M.gz(f(0, 47)), 22)

M.save('city-hall', 'Vancouver City Hall', 110, ids)
