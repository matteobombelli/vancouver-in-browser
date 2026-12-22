"""Dr. Sun Yat-Sen Classical Chinese Garden: the white wall with its grey tile coping and moon gates, the halls and pavilions under
curved tile roofs, the covered walk, the jade pond with its limestone rocks and the zig-zag bridge.
Outlines from OSM, eave heights from the 2022 scan; the planting and rocks are placed by seed.
usage: python landmarks/sun-yat-sen-garden/build.py"""
import sys, pathlib, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from pipeline.common.ground import height

m = Mesh(('plaster', .9, 0, None), ('tile', .7, .05, None), ('water', .08, .3, None), ('lamp', .6, 0, (1., .6, .28)))
WALL, TILE, COPE, WOOD, RED, PAVE, STONE, ROCK, JADE, PINE, BAMBOO = (232, 230, 222), (72, 76, 78), (58, 62, 66), (94, 52, 36), (132, 46, 34), (170, 166, 156), (146, 140, 128), (112, 112, 104), (58, 100, 74), (46, 84, 52), (108, 142, 62)
ground = height('492000_5458500'); G = lambda x, y: float(ground([x], [y])[0])
rng = np.random.default_rng(1986)
B = gpd.read_parquet(ROOT/'data/work/vec/osm_buildings.parquet').cx[492410:492480, 5458510:5458580]
get = lambda i: B[B.id.str.startswith(i)].iloc[0]

def wall(a, b, gates=(), h=3.3):
    """White wall with tile coping from a to b; gates: metres along for round moon gates."""
    a, b = np.array(a, float), np.array(b, float); d = b-a; L = np.linalg.norm(d); d /= L; F = Frame(m, *a, np.degrees(np.arctan2(d[0], d[1])))
    z = G(*(a+b)/2); R = 1.25; spans = [0]+[x for g in gates for x in (g-R, g+R)]+[L]
    for u0, u1 in zip(spans[::2], spans[1::2]):
        k = max(1, int((u1-u0)//4))
        for i in range(k):                                                                     # in short lengths, so it follows the ground
            p, q = u0+(u1-u0)*i/k, u0+(u1-u0)*(i+1)/k; z = G(*(a+d*(p+q)/2))
            F.box(p, q, -.22, .22, z-.3, z+.5, STONE); F.box(p, q, -.18, .18, z+.5, z+h, WALL)
            for s in (-1, 1): m.quad(F.at(p, s*.5, z+h), F.at(q, s*.5, z+h), F.at(q, 0, z+h+.42), F.at(p, 0, z+h+.42), TILE, 1, (*(F.v*s), .8))
            F.tube((p, 0, z+h+.45), (q, 0, z+h+.45), .1, COPE, 1)
            if i % 2 == 1:                                                                     # leaking windows
                for s in (-1, 1):
                    F.box((p+q)/2-.55, (p+q)/2+.55, s*.18-.02, s*.18+.02, z+1.35, z+2.35, COPE)
                    for t in (-.18, .18): F.box((p+q)/2+t-.04, (p+q)/2+t+.04, s*.21-.015, s*.21+.015, z+1.4, z+2.3, WALL, top=False)
    for g in gates:
        z = G(*(a+d*g)); n = 16; c = z+1.25; A = np.linspace(-.42*np.pi, 1.42*np.pi, n+1)
        P = [(g+R*np.cos(x), c+R*np.sin(x)) for x in A]
        for s in (-1, 1):
            out = (*(F.v*s), 0)
            for (u0, z0), (u1, z1), x0, x1 in zip(P, P[1:], A, A[1:]):
                e = lambda u, zz, x: (np.clip(g+(u-g)*9, g-R, g+R), np.clip(c+(zz-c)*9, z-.1, z+h))     # out to the square opening
                q0, q1 = e(u0, z0, x0), e(u1, z1, x1)
                m.quad(F.at(u0, s*.18, z0), F.at(u1, s*.18, z1), F.at(q1[0], s*.18, q1[1]), F.at(q0[0], s*.18, q0[1]), WALL, 0, out)
                m.quad(F.at(g+(u0-g)*.9, s*.22, c+(z0-c)*.9), F.at(g+(u1-g)*.9, s*.22, c+(z1-c)*.9), F.at(u1, s*.22, z1), F.at(u0, s*.22, z0), COPE, 1, out)
        for s in (-1, 1): m.quad(F.at(g-R, s*.5, z+h), F.at(g+R, s*.5, z+h), F.at(g+R, 0, z+h+.42), F.at(g-R, 0, z+h+.42), TILE, 1, (*(F.v*s), .8))
        F.tube((g-R, 0, z+h+.45), (g+R, 0, z+h+.45), .1, COPE, 1)

def pavilion(poly, eave, rise, closed, lift=.9):
    """Columns (and lattice walls if closed) on a stone plinth under a swept tile roof, over an outline's rectangle."""
    r = np.array(poly.minimum_rotated_rectangle.exterior.coords[:4]); e1, e2 = r[1]-r[0], r[2]-r[1]
    if np.linalg.norm(e2) > np.linalg.norm(e1): e1, e2 = e2, e1
    L, W = np.linalg.norm(e1), np.linalg.norm(e2); c = r.mean(0); F = Frame(m, *c, np.degrees(np.arctan2(e1[0], e1[1]))); z = G(*c)
    a, b = L/2-.7, max(W/2-.7, 1.)
    F.box(-L/2+.2, L/2-.2, -W/2+.2, W/2-.2, z-.4, z+.35, STONE, topcol=PAVE)
    nu, nv = max(1, int(round(2*a/2.6))), max(1, int(round(2*b/2.6)))
    pts = [(u, v) for u in np.linspace(-a, a, nu+1) for v in (-b, b)]+[(u, v) for u in (-a, a) for v in np.linspace(-b, b, nv+1)[1:-1]]
    for u, v in pts: cylinder(m, F.xy(u, v), .14, z+.35, z+eave, RED, sides=6)
    for u0, u1, v0, v1 in ((-a, a, -b, -b), (-a, a, b, b), (-a, -a, -b, b), (a, a, -b, b)):
        F.box(u0-.07, u1+.07, v0-.07, v1+.07, z+eave-.45, z+eave-.1, WOOD, bottom=True)
        F.box(u0-.05, u1+.05, v0-.05, v1+.05, z+eave-.8, z+eave-.72, RED, bottom=True)
        if not closed: F.box(u0-.05, u1+.05, v0-.05, v1+.05, z+.8, z+.95, RED, bottom=True)
    if closed:
        F.box(-a+.15, a-.15, -b+.15, b-.15, z+.35, z+1.2, WOOD)
        F.box(-a+.18, a-.18, -b+.18, b-.18, z+1.2, z+eave-.8, (255, 196, 110), 3)                   # paper-lined lattice, warm at night
        for u in np.arange(-a+.6, a-.4, .65):
            for s in (-1, 1): F.box(u-.04, u+.04, s*(b-.15)-.03, s*(b-.15)+.03, z+1.2, z+eave-.8, WOOD, top=False)
        for v in np.arange(-b+.6, b-.4, .65):
            for s in (-1, 1): F.box(s*(a-.15)-.03, s*(a-.15)+.03, v-.04, v+.04, z+1.2, z+eave-.8, WOOD, top=False)
    else:
        F.box(-.12, .12, -.12, .12, z+eave-.75, z+eave-.35, (255, 196, 110), 3, bottom=True)
    chinese_roof(F, -L/2-.45, L/2+.45, 0, W/2+.45, z+eave, z+eave+rise, lift, TILE, WOOD, COPE, 1, n=max(4, min(10, int(L/1.6))))

def rock(x, y, s, h, col=ROCK):
    z = G(x, y)-.2; k = 6; a = rng.random()*6
    ring = lambda r, zz: [(x+r*s*np.cos(a+i*6.283/k)*(.7+.6*rng.random()), y+r*s*np.sin(a+i*6.283/k)*(.7+.6*rng.random()), z+zz) for i in range(k)]
    R = [ring(1, 0), ring(.75, h*.55), ring(.35, h)]
    c = tuple(int(v*(.85+.25*rng.random())) for v in col)
    for p, q in zip(R, R[1:]):
        for i in range(k): m.quad(p[i], p[(i+1) % k], q[(i+1) % k], q[i], c, 0, np.subtract(p[i], (x, y, z-.5)))
    for i in range(k): m.tri(R[2][i], R[2][(i+1) % k], (x, y, z+h*1.08), c, 0, UP)

def pine(x, y, h):
    z = G(x, y); m.tube((x, y, z), (x+.3, y, z+h*.55), .18, .1, WOOD)
    for dx, dy, zz, r in ((.7, .2, h*.55, 1.3), (-.5, -.4, h*.75, 1.1), (.2, .3, h*.95, .9)):
        cylinder(m, (x+dx, y+dy), r, z+zz-.25, z+zz, PINE, sides=8, roof=.45, turn=zz)
def bamboo(x, y):
    z = G(x, y)
    for i in range(5):
        a, b = x+rng.uniform(-.8, .8), y+rng.uniform(-.8, .8); h = rng.uniform(2.8, 4.6)
        m.tube((a, b, z), (a+rng.uniform(-.3, .3), b+rng.uniform(-.3, .3), z+h), .04, .03, (150, 156, 88), sides=3)
        for t in (.7, 1.): m.tube((a-.35, b, z+h*t-.2), (a+.35, b, z+h*t), .16, .02, BAMBOO, sides=3)

# the enclosing wall: entry from the courtyard on the north, a moon gate east to the park pond
x0, x1, y0, y1 = 492418.0, 492464.6, 5458520.0, 5458571.0
wall((x0, y1), (x1, y1), gates=(26,)); wall((x1, y1), (x1, y0), gates=(19, 40)); wall((x1, y0), (x0, y0)); wall((x0, y0), (x0, y1))
# halls, pavilions and covered walks: (id, eave height, roof rise, walled, sweep)
ids = []
for i, eave, rise, closed, lift in (('deedc29a', 3.9, 1.7, True, .7), ('e4efe0e8', 3.8, 1.8, True, .9), ('d7bda6bb', 4.0, 2.0, True, 1.1), ('021eac1b', 3.6, 1.6, True, .9),
                                    ('34772196', 3.3, 1.5, False, 1.1), ('de535136', 3.6, 1.6, False, 1.1), ('cc9fe14b', 3.3, 1.7, False, 1.2), ('8b2d9f75', 3.0, 1.0, False, .5),
                                    ('93ad5d59', 3.0, 1.0, False, .5), ('798f30cf', 3.0, 1.0, False, .6), ('3eeb9e29', 3.2, 1.4, False, 1.0), ('fbf1a0ad', 3.1, 1.2, False, .9)):
    r = get(i); ids.append(r.id); pavilion(r.geometry, eave, rise, closed, lift)
# the jade pond, its rim of limestone and the zig-zag bridge
pond = shapely.Polygon([(492431, 5458536), (492438, 5458532), (492447, 5458535), (492449, 5458541), (492452, 5458547), (492447, 5458555), (492437, 5458556), (492433, 5458550), (492436, 5458545)])
zw = G(492442, 5458545)+.25
m.cap(pond, zw, JADE, 2)
ring = pond.exterior
for t in np.arange(0, ring.length, 1.25):
    p = ring.interpolate(t+rng.uniform(-.3, .3)); rock(p.x, p.y, rng.uniform(.5, .9), rng.uniform(.4, 1.0))
for x, y in ((492433, 5458534), (492434.5, 5458535), (492449.5, 5458553)):
    for _ in range(3): rock(x+rng.uniform(-.8, .8), y+rng.uniform(-.8, .8), rng.uniform(.6, 1.0), rng.uniform(1.8, 3.2), (128, 126, 116))
for p, q in zip([(492434.5, 5458546), (492439, 5458545), (492441, 5458548.5), (492445.5, 5458547.5)], [(492439, 5458545), (492441, 5458548.5), (492445.5, 5458547.5), (492449.5, 5458549)]):
    d = np.subtract(q, p); l = np.linalg.norm(d); F = Frame(m, *p, np.degrees(np.arctan2(d[0], d[1])))
    F.box(-.3, l+.3, -.7, .7, zw+.2, zw+.42, STONE, bottom=True)
    for s in (-.66, .66): F.box(-.3, l+.3, s-.04, s+.04, zw+.85, zw+.93, RED, bottom=True)
    for u in np.arange(0, l+.1, l/3): 
        for s in (-.66, .66): F.box(u-.06, u+.06, s-.06, s+.06, zw+.42, zw+.93, RED)
for x, y, h in ((492427, 5458541, 4.5), (492455, 5458560, 5), (492429, 5458559, 4), (492461, 5458527, 4.5), (492443, 5458528, 3.8)): pine(x, y, h)
for x, y in ((492421, 5458537), (492421, 5458546), (492421.5, 5458558), (492461.5, 5458545), (492461.5, 5458549), (492437, 5458522.5), (492447, 5458523), (492432, 5458568), (492448, 5458567)): bamboo(x, y)

if __name__ == '__main__':
    landmark('sun-yat-sen-garden', 'Dr. Sun Yat-Sen Classical Chinese Garden', 492442, 5458546, 70, ids)
    m.write('sun-yat-sen-garden', leaf(492442, 5458546))
