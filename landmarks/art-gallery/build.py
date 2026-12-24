"""Vancouver Art Gallery (750 Hornby), the former provincial courthouse: grey stone, columned portico and steps on Georgia Street with a lion on each side,
low central dome. usage: python landmarks/art-gallery/build.py
Local frame: u to Georgia Street (north-east), v to Hornby (north-west). Plan and heights measured from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'marine-building'))
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT, GLASSC

m = Model('art-gallery', 491227.10, 5458896.86, 45.2)
STONE, LIGHT, BASE, GRAN, ROOF, COPPER, RIB = (176, 172, 162), (206, 201, 188), (156, 152, 144), (138, 134, 128), (118, 114, 108), (104, 142, 126), (140, 172, 156)

def palace(a, b, z0=None, pitch=3.7, top=45.2, pil=True, rows=((35.9, 39.0), (40.2, 42.4))):
    """One front: rusticated ground storey, two tall storeys between pilasters, cornice and parapet. z0: start above a lower roof instead."""
    s = m.side(a, b); n = max(1, round((s.L-.6)/pitch))
    if z0 is None:
        g = [s.ground(t) for t in np.linspace(.2, s.L-.2, 9)]; lo, hi = min(g), float(np.median(g))
        s.windows([(hi+1.2, hi+3.4)], n, BASE, z0=lo-1.2, z1=34.9, pier=1.9, depth=.45, lit=.2)
        for z in (hi+.6, hi+1.6, hi+2.5, hi+3.4):   # the grooves of the rustication, as proud courses
            w = (s.L-1.9)/n
            for i in range(n+1): s.block(i*w+.02, i*w+1.88, z-.28, z+.28, .08, STONE, faces='ftb' if 0 < i < n else 'ftblr')
        s.band(34.7, 35.4, .25, LIGHT, t0=-.1, t1=s.L+.1)
        z0 = 35.1
    s.windows([r for r in rows if r[0] > z0+.3], n, STONE, z0=z0, z1=43.7, pier=1.7, depth=.4, mullion=LIGHT, sill=LIGHT, lit=.2)
    if pil:
        w = (s.L-1.7)/n
        for i in range(n+1):
            t = i*w+.85
            s.block(t-.42, t+.42, max(z0, 35.4), 43.0, .22, LIGHT, faces='flr'); s.block(t-.6, t+.6, 43.0, 43.6, .34, LIGHT, faces='flrtb')
    s.band(43.6, 44.2, .35, LIGHT, t0=-.15, t1=s.L+.15); s.band(44.2, 44.5, .75, LIGHT, t0=-.55, t1=s.L+.55)
    s.block(0, s.L, 44.5, top, .08, STONE, o0=-.45); s.block(-.05, s.L+.05, top, top+.25, .18, LIGHT, o0=-.55)
    return s

def pediment(a, b, z0, apex, depth, col=LIGHT, roof=ROOF, o=.35):
    """A triangular gable over the wall a-b with its roof running back `depth` m."""
    s = m.side(a, b); c = s.L/2; A = s.at; n = (*s.n, 0)
    m.tri(A(0, o-.2, z0), A(s.L, o-.2, z0), A(c, o-.2, apex-.3), STONE, WALL, n)
    s.block(-.3, s.L+.3, z0-.45, z0, o+.2, col, o0=-.2)
    for t0, t1 in ((-.3, c), (s.L+.3, c)):
        m.quad(A(t0, o+.15, z0), A(t1, o+.15, apex), A(t1, o+.15, apex+.4), A(t0, o+.15, z0+.4), col, WALL, n)
        m.quad(A(t0, o+.15, z0+.4), A(t1, o+.15, apex+.4), A(t1, o-depth, apex+.4), A(t0, o-depth, z0+.4), roof, WALL, (0, 0, 1))
        m.quad(A(t0, o+.15, z0), A(t1, o+.15, apex), A(t1, o-.2, apex), A(t0, o-.2, z0), col, WALL, (0, 0, -1))

# ---- the courthouse block
palace((7.5, -31.0), (40.0, -31.0))                    # Howe Street
palace((40.0, -31.0), (40.3, -8.2))                    # Georgia, both sides of the portico
palace((40.3, 8.2), (40.3, 30.8))
palace((40.3, 30.8), (7.3, 31.0))                      # Hornby
# towards the annex the walls start above the link's roof, but the link stands back from both streets: there they go down to the ground
palace((7.3, 31.0), (7.3, 26.0), pil=False); palace((7.3, 26.0), (7.4, 8.0), z0=42.8, pil=False)
palace((7.4, 8.0), (7.5, -23.5), z0=36.8, pil=False); palace((7.5, -23.5), (7.5, -31.0), pil=False)
m.cap(rect(7.5, 40.1, -30.9, 30.8), 44.45, ROOF)
for v0, v1 in ((-31.0, -8.0), (8.0, 31.0)):            # the two wings' pitched roofs and end pediments
    m.loft(rect(17.0, 30.8, v0+.3, v1-.3), 44.5, rect(23.8, 24.0, v0+.3, v1-.3), 48.9, ROOF, top=ROOF)
pediment((17.6, -31.0), (30.2, -31.0), 45.2, 48.8, 2.0)
pediment((30.2, 31.0), (17.6, 31.0), 45.2, 48.8, 2.0)
# the raised cross block and the dome over it
C = rect(9.0, 40.0, -8.2, 8.2)
for a, b in zip(C, C[1:]+C[:1]):
    s = m.side(a, b); s.windows([(45.6, 47.2)], max(1, round(s.L/4.2)), STONE, z0=44.4, z1=47.9, pier=2.4, depth=.35, lit=.15)
    s.band(47.7, 48.4, .4, LIGHT, t0=-.4, t1=s.L+.4)
m.loft(C, 48.4, rect(15, 34, -2.5, 2.5), 50.6, ROOF, top=ROOF)
c = (23.5, 0.0)
oct_ = [(c[0]+7.6*np.cos(a), c[1]+7.6*np.sin(a)) for a in (np.arange(8)+.5)*np.pi/4]
for a, b in zip(oct_, oct_[1:]+oct_[:1]):
    s = m.side(a, b); tc = s.L/2
    for x, y in ((0, tc-1.1), (tc+1.1, s.L)): s.panel(x, y, 48.4, 54.4, LIGHT)
    s.panel(tc-1.1, tc+1.1, 48.4, 50.6, LIGHT); s.arch_fill(tc, 1.1, 52.6, 54.4, LIGHT, n=8); s.reveal(tc, 1.1, 50.6, 52.6, 0, -.4, STONE, n=8)
    s.arched_glass(tc, 1.1, 50.6, 52.6, -.4, .2, n=8)
    for t in (.5, s.L-.5): s.block(t-.3, t+.3, 49.6, 54.3, .25, STONE, faces='flr')
    s.band(54.2, 55.1, .55, LIGHT, t0=-.22, t1=s.L+.22)
prof = [(7.4, 55.0), (6.8, 56.5), (5.6, 57.9), (3.9, 59.0), (1.9, 59.7), (.9, 59.9)]
m.revolve(c, prof, COPPER, METAL, seg=24)
for k in range(8):
    d = np.array((np.cos((k+.5)*np.pi/4), np.sin((k+.5)*np.pi/4))); e = np.array((-d[1], d[0]))*.2
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        a, b = c+d*(r0+.14), c+d*(r1+.14)
        m.quad((*(a-e), z0), (*(a+e), z0), (*(b+e), z1), (*(b-e), z1), RIB, METAL, out=(*d, .6))
m.revolve(c, [(1.1, 59.7), (1.0, 59.95), (.4, 60.05), (.1, 60.2)], COPPER, METAL, seg=10)

# ---- the Georgia Street portico: six Ionic columns, pediment, steps and lions
FLOOR = 33.7
def column(u, v):
    m.box(u-.75, u+.75, v-.75, v+.75, FLOOR, FLOOR+.45, LIGHT)
    m.revolve((u, v), [(.64, FLOOR+.45), (.62, FLOOR+.75), (.55, FLOOR+1.0), (.44, 42.3), (.5, 42.45)], LIGHT, seg=14)
    for d in (-.52, .52): m.box(u-.55, u+.55, v+d-.2, v+d+.2, 42.3, 42.8, LIGHT)
    m.box(u-.7, u+.7, v-.75, v+.75, 42.8, 43.15, LIGHT, bottom=True)
for v in (-7.2, -4.7, -1.75, 1.75, 4.7, 7.2): column(44.0, v)
m.box(39.9, 44.9, -8.3, 8.3, 28.8, FLOOR, BASE, top=GRAN)
m.box(39.9, 44.9, -8.3, 8.3, 43.15, 44.5, LIGHT, bottom=True)
pediment((44.6, -8.0), (44.6, 8.0), 45.0, 47.8, 5.5, o=.1)
m.box(40.2, 44.7, -8.0, 8.0, 44.4, 45.0, STONE)
back = m.side((40.3, -8.2), (40.3, 8.2))
back.panel(0, back.L, FLOOR, 43.3, STONE)
for i, t in enumerate((3.2, 8.2, 13.2)):
    r = 1.5 if i == 1 else 1.25
    back.arched_glass(t, r, FLOOR, 37.6, .05, .9, n=10); back.ring(t, r, 37.6, .35, .16, LIGHT, n=10); back.door(t, 2.3, FLOOR, 3.2, .06)
    back.block(t-1.1, t+1.1, 40.0, 42.4, .12, LIGHT); back.panel(t-.85, t+.85, 40.2, 42.2, GLASSC, .14, GLASS)
g = min(m.ground(49.5, v) for v in (-7, 0, 7))
N = int(np.ceil((FLOOR-g)/.19))
for k in range(N):   # the steps, from the portico floor down to the pavement
    u0 = 44.9+(N-1-k)*.32; z = g+(FLOOR-g)*(k+1)/N
    m.box(44.9 if k == 0 else 44.9, u0+.32, -7.6, 7.6, g-.8 if k == 0 else g+(FLOOR-g)*k/N, z, GRAN, top=(150, 146, 138))
end = 44.9+N*.32
def lion(u, v):
    """A stand-in: a lion lying on its plinth, head towards Georgia Street."""
    g = m.ground(u+1.5, v); top = g+2.3
    m.box(u-2.1, u+2.1, v-1.1, v+1.1, g-.6, top-.25, BASE); m.box(u-2.25, u+2.25, v-1.25, v+1.25, top-.25, top, LIGHT, bottom=True)
    L = (150, 146, 136)
    m.box(u-1.7, u+.5, v-.55, v+.55, top, top+.85, L)                    # body
    m.box(u-1.75, u-.65, v-.75, v+.75, top, top+.75, L)                  # haunches
    m.prism(rect(u+.2, u+1.0, v-.62, v+.62), top, top+1.35, L)           # chest and mane
    m.loft(rect(u+.25, u+1.1, v-.55, v+.55), top+1.35, rect(u+.45, u+1.05, v-.38, v+.38), top+1.95, L, top=L)
    m.box(u+1.0, u+1.45, v-.25, v+.25, top+1.25, top+1.62, L)           # muzzle
    for d in (-.38, .38): m.box(u+.9, u+1.95, v+d-.17, v+d+.17, top, top+.28, L)   # paws
    m.box(u-1.9, u-.9, v+.75, v+.95, top, top+.2, L)                     # tail
for v in (-9.75, 9.75): lion(47.6, v)

# ---- the west wing (the 1912 annex) on Hornby
palace((-5.8, 30.6), (-40.0, 31.0))
palace((-40.0, 31.0), (-40.2, 26.0), pil=False)
palace((-40.2, 26.0), (-44.7, 26.0), pil=False)
w = palace((-44.7, 26.0), (-45.0, 11.8))
palace((-45.0, 11.8), (-40.4, 11.9), pil=False)
palace((-40.4, 11.9), (-40.5, 6.4), pil=False)
palace((-40.5, 6.4), (-5.7, 6.6))
palace((-5.7, 6.6), (-5.8, 25.9), z0=42.6, pil=False); palace((-5.8, 25.9), (-5.8, 30.6), pil=False)
for p in (rect(-40.2, -5.8, 6.6, 30.8), rect(-44.8, -40.2, 11.9, 25.9)): m.cap(p, 44.45, ROOF)
m.loft(rect(-39.5, -6.5, 10.5, 27.0), 44.5, rect(-35, -11, 18.6, 18.9), 48.8, ROOF, top=ROOF)
m.loft(rect(-44.0, -36, 13.0, 25.0), 44.6, rect(-37, -36, 18.6, 19.0), 48.4, ROOF, top=ROOF)
pediment((-29.0, 6.5), (-17.0, 6.5), 45.2, 48.7, 10.0)
pediment((-17.0, 30.8), (-29.0, 30.8), 45.2, 48.7, 10.0)
for u in (-31.5, -15.5):
    m.revolve((u, 15.0), [(2.2, 46.0), (2.2, 49.6)], LIGHT, seg=12); m.revolve((u, 15.0), [(2.4, 49.6), (1.8, 50.6), (.2, 51.2)], COPPER, METAL, seg=12)
tc = w.L/2; zf = w.ground(tc, .5)
w.block(tc-2.4, tc+2.4, zf-.5, zf+5.0, .35, LIGHT, faces='flrt')
w.arched_glass(tc, 1.6, zf, zf+3.2, .37, .9, n=10); w.ring(tc, 1.6, zf+3.2, .4, .5, STONE, n=10); w.door(tc, 2.8, zf, 3.0, .38)

# ---- the low link between them, with the rounded bay on Howe Street, and the doors there and on Hornby
def link(a, b, top, rows=((31.7, 33.9), (35.4, 37.6), (39.0, 41.0))):
    s = m.side(a, b); n = max(1, round(s.L/3.6)); lo = min(s.ground(t) for t in np.linspace(.2, s.L-.2, 5))
    s.windows([r for r in rows if r[1] < top-.6], n, STONE, z0=lo-1.0, z1=top, pier=1.6, depth=.35)
    s.band(top-.4, top+.2, .25, LIGHT, t0=0, t1=s.L); return s
h = link((7.3, 26.0), (-5.8, 25.9), 42.8)
tc = h.L/2-.3; zf = h.ground(tc, .5)
h.block(tc-2.1, tc+2.1, zf-.4, zf+4.4, .25, LIGHT, faces='flrt'); h.door(tc-.95, 1.7, zf, 3.2, .26); h.door(tc+.95, 1.7, zf, 3.2, .26)
h.block(tc-2.6, tc+2.6, zf+3.8, zf+4.3, 1.6, GRAN, mat=METAL, faces='flrtb')
link((-5.3, 6.6), (-4.9, -21.7), 37.2)
link((-4.9, -21.7), (-2.4, -21.8), 37.2); link((5.6, -23.4), (7.5, -23.5), 37.2)
apse = [(-2.4, -21.8), (-1.7, -25.3), (1.0, -27.4), (3.9, -27.0), (5.6, -23.4)]
for a, b in zip(apse, apse[1:]): link(a, b, 35.6)
m.cap(apse, 35.5, ROOF)
m.cap([(-5.3, -21.7), (-2.4, -21.8), (5.6, -23.4), (7.5, -23.5), (7.4, 6.6), (-5.3, 6.6)], 37.0, ROOF)
m.cap(rect(-5.8, 7.3, 6.6, 26.0), 42.6, ROOF)
m.loft(rect(-3.5, 5.5, -17, 3), 37.0, rect(-.5, 2.5, -14, 0), 39.6, (112, 136, 148), GLASS, top=(122, 146, 156))

m.write('Vancouver Art Gallery', 110, ['3111e91c-d6a7-4d21-9ca4-4a55d212b038']+'''1c0aede9-5b2a-3848-9c5c-c4e40af03f59 25095e99-9bf2-364b-8eab-8118e84f6313 2bdca9ff-92ae-3992-ac18-c5ea65aed4c8 3dde8791-8774-3e7c-8754-2b6b75597a9e 4018dddc-affd-3cfb-9ff5-a48d41bd05dc 6762d34d-c7de-39b9-a2c3-09d410eba718 74c12520-4788-3571-98b1-816faacf1a76 960add4a-8022-3e7a-a286-0d9bd775f39a ae6d6c00-dcb3-39a7-bfba-9c5171bcf991 dd266a5c-2fcb-3cae-aaad-ad1e0a9fea2b f53d8818-cb99-3e80-a8ae-2abfb60eaa54 f6a7cca4-27d9-3dd3-b892-6ea8a45c9c95'''.split())
