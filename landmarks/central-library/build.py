"""Vancouver Central Library, Library Square: free-standing elliptical colonnade, inner glass box, glass concourse, federal office tower, roof garden.
usage: python landmarks/central-library/build.py
Local frame: x = E-491500, y = N-5458500, z = LiDAR height. u = NE and v = NW (the street grid). All sizes measured from the 2022 LiDAR."""
import json, struct, subprocess, sys, pathlib, numpy as np, shapely
from shapely.geometry import Polygon, LineString
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT
from pipeline.common.tiles import glb, compress
TILE = '491500_5458500'
STONE, GLASS, PLANT = 0, 1, 2
C = {'stone': (187, 143, 116), 'light': (203, 163, 136), 'base': (164, 121, 100), 'roof': (160, 148, 138), 'glass': (44, 58, 68), 'sky': (92, 118, 130), 'rib': (176, 170, 162), 'green': (88, 108, 56), 'bed': (110, 124, 62)}
tris = [[], [], []]
def quad(a, b, c, d, col, out, mat=STONE):
    """Flat quad a-b-c-d, wound so it faces along `out`."""
    p = np.array([a, b, c, d], float)
    if np.dot(np.cross(p[2]-p[0], p[3]-p[1]), out) < 0: p = p[::-1]
    for t in (p[[0, 1, 2]], p[[0, 2, 3]]):
        n = np.cross(t[1]-t[0], t[2]-t[0]); l = np.linalg.norm(n)
        if l > 1e-5: tris[mat].append((t, n/l, col))
def up(pts, z, col, mat=STONE):
    """Horizontal polygon (may be concave)."""
    for t in shapely.constrained_delaunay_triangles(Polygon(pts)).geoms:
        a, b, c = [(*p, z) for p in t.exterior.coords[:3]]; quad(a, b, c, c, col, (0, 0, 1), mat)
def walls(pts, z0, z1, col, mat=STONE, off=0.):
    """Vertical faces of a polygon given counter-clockwise; off pushes each face outwards."""
    pts = np.asarray(pts, float)
    for a, b in zip(pts, np.roll(pts, -1, 0)):
        d = b-a; n = np.array([d[1], -d[0]])/np.linalg.norm(d); a1, b1 = a+n*off, b+n*off
        quad((*a1, z0), (*b1, z0), (*b1, z1), (*a1, z1), col, (*n, 0), mat)
def prism(pts, z0, z1, col, mat=STONE, top=None, tmat=None): walls(pts, z0, z1, col, mat); up(pts, z1, top or col, mat if tmat is None else tmat)

# ---------------- curved screens
def spline(ctrl, step=.5):
    """Catmull-Rom through the control points, resampled every `step` metres."""
    p = np.array(ctrl, float); p = np.r_[[2*p[0]-p[1]], p, [2*p[-1]-p[-2]]]; out = []
    for i in range(1, len(p)-2):
        a, b, c, d = p[i-1:i+3]; t = np.linspace(0, 1, 40, endpoint=False)[:, None]
        out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3))
    q = np.r_[np.concatenate(out), [p[-2]]]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    n = max(2, round(s[-1]/step)); t = np.linspace(0, s[-1], n+1)
    return np.c_[np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])]
CENTRE = np.array([86.1, 60.2])
class Curve:
    """A wall's OUTER face; off > 0 goes inwards (towards CENTRE)."""
    def __init__(self, pts):
        self.p = np.asarray(pts, float); self.s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.p, axis=0), axis=1))]; self.L = self.s[-1]
    def at(self, s, off=0.):
        s = np.clip(s, 0, self.L); f = lambda t: np.array([np.interp(t, self.s, self.p[:, 0]), np.interp(t, self.s, self.p[:, 1])])
        d = f(min(s+.6, self.L))-f(max(s-.6, 0)); d /= np.linalg.norm(d); n = np.array([d[1], -d[0]])
        if np.dot(n, f(s)-CENTRE) < 0: n = -n
        return f(s)-n*off, n
def bar(cv, s0, s1, z0, z1, off, depth, col, top=False, bottom=False, sides=True, back=False):
    """A block following the wall from s0 to s1, its front at `off` and `depth` metres thick."""
    (a, na), (b, nb) = cv.at(s0, off), cv.at(s1, off); (c, _), (d, _) = cv.at(s1, off+depth), cv.at(s0, off+depth); n = (*(na+nb), 0); t = (*(b-a), 0)
    quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), col, n)
    if back: quad((*d, z0), (*c, z0), (*c, z1), (*d, z1), col, -np.array(n))
    if sides:
        quad((*a, z0), (*d, z0), (*d, z1), (*a, z1), col, -np.array(t)); quad((*b, z0), (*c, z0), (*c, z1), (*b, z1), col, t)
    if top: quad((*a, z1), (*b, z1), (*c, z1), (*d, z1), col, (0, 0, 1))
    if bottom: quad((*a, z0), (*b, z0), (*c, z0), (*d, z0), col, (0, 0, -1))
def column(cv, s, off, r, z0, z1, col):
    """Half-hexagon column, front at `off`."""
    (p, n) = cv.at(s, off+r); t = np.array([-n[1], n[0]])
    k = [p+t*r, p+t*r*.5+n*r*.9, p-t*r*.5+n*r*.9, p-t*r]
    for a, b in zip(k, k[1:]): quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), col, (*((a+b)/2-p), 0))
FLOORS = [34.0, 38.2, 42.4, 46.6, 50.8, 55.0]   # storey lines below the roof level
def screen(cv, z_open=None, glazed=True, base=21.0):
    """Colonnade: arcade to 34 m, five storeys to 55, then (z_open) two open storeys to the top."""
    nb = max(1, round(cv.L/5.4)); w = cv.L/nb; top = z_open or 55.3
    for i in range(nb+1):   # piers between bays
        s = i*w
        bar(cv, s-.75, s+.75, base, 33.2, -.15, 1.2, C['base'], back=not glazed)
        for ds in (-.45, .45): column(cv, s+ds, .05, .36, 34, top-.85, C['light'])
        bar(cv, s-.8, s+.8, 33.2, 34.0, -.25, 1.3, C['light'], top=True, bottom=True)
    for i in range(nb):
        s0, s1 = i*w, (i+1)*w; m = (s0+s1)/2
        for z in FLOORS[:-1]:
            if z > 34: bar(cv, s0, s1, z-.9, z, .25, .7, C['stone'], top=True, bottom=True, sides=False, back=not glazed)
        column(cv, m, .35, .3, 34, 54.1, C['stone'])
        for z in FLOORS[:-1]:   # capitals
            bar(cv, m-.5, m+.5, z+3.0, z+3.3, .3, .5, C['light'], bottom=True)
        bar(cv, s0, s1, 29.3, 29.8, .5, .5, C['base'], top=True, bottom=True, sides=False)
        column(cv, m, .4, .35, base, 33.3, C['base'])
        bar(cv, s0, s1, 33.3, 34.0, 0, 1.0, C['stone'], top=True, bottom=True, sides=False)
        bar(cv, s0, s1, 54.1, 55.2, 0, .9, C['light'], top=True, bottom=True, sides=False, back=True)
        if glazed:   # dark recess behind the openings
            (a, na), (b, _) = cv.at(s0, 1.45), cv.at(s1, 1.45); quad((*a, base), (*b, base), (*b, 54.6), (*a, 54.6), C['glass'], (*na, 0), GLASS)
        if z_open:
            column(cv, m, .2, .28, 55.2, z_open-.85, C['stone'])
            bar(cv, s0, s1, 59.4, 59.9, .1, .7, C['stone'], top=True, bottom=True, sides=False, back=True)
            bar(cv, s0, s1, z_open-.85, z_open, -.2, 1.25, C['light'], top=True, bottom=True, sides=False, back=True)
    return nb, w
def inner(cv, z_open, off=3.5, glazed=True, z0=55.0):
    """Second screen behind the first, joined to it by cross beams."""
    nb = max(1, round(cv.L/5.4)); w = cv.L/nb
    for i in range(nb+1):
        s = i*w
        bar(cv, s-.4, s+.4, z0, z_open-.8, off, .7, C['stone'], back=True)
        bar(cv, s-.45, s+.45, z_open-.75, z_open-.05, .9, off-.8, C['light'], bottom=True, top=True)
    for i in range(nb):
        s0, s1 = i*w, (i+1)*w
        bar(cv, s0, s1, z_open-.85, z_open, off-.1, .9, C['light'], top=True, bottom=True, sides=False, back=True)
        bar(cv, s0, s1, 59.4, 59.9, off, .7, C['stone'], top=True, sides=False, back=True)
        if glazed: column(cv, (s0+s1)/2, off+.1, .25, z0, z_open-.8, C['stone'])

# main ring: counter-clockwise from the south end; a slit at the west and another at the north
W = spline([(81.2, 16.4), (71.8, 16.8), (63.8, 19.3), (55.7, 25.0), (50.3, 32.5), (47.4, 40.8), (47.0, 47.0), (47.8, 51.8)])
N1 = spline([(48.6, 55.0), (51.7, 64.1), (56.9, 72.8), (63.1, 80.7), (71.1, 87.9), (80.2, 93.7), (86.2, 96.6), (91.9, 98.4)])
N2 = spline([(95.3, 99.3), (101.0, 100.0), (108.0, 99.1), (115.4, 96.2), (122.7, 90.1), (127.5, 82.8), (130.1, 74.0), (131.3, 65.5)])
for seg in (W, N1, N2):
    cv = Curve(seg); screen(cv, 64.45); inner(cv, 64.45)
for a, b in ((W, N1), (N1, N2)):   # glass behind the two slits
    (p, n), (q, _) = Curve(a).at(1e9, 1.45), Curve(b).at(0, 1.45); quad((*p, 21), (*q, 21), (*q, 54.6), (*p, 54.6), C['glass'], (*n, 0), GLASS)
    for z in FLOORS: quad((*p, z-.9), (*q, z-.9), (*q, z), (*p, z), C['stone'], (*n, 0))
# concourse wall: the ellipse unwinds along the south-east side, one screen with glass behind
SE = spline([(81.2, 6.0), (87.3, 7.3), (96.5, 10.3), (105.4, 16.1), (114.7, 22.9), (124.2, 32.6), (130.6, 41.6), (135.6, 51.3), (138.5, 59.6), (137.6, 66.0)])
screen(Curve(SE))
# the free tail at the south: two open screens 4.5 m apart
T = spline([(40.8, 8.7), (49.8, 5.5), (59.9, 3.8), (70.1, 3.9), (81.2, 5.8)])
cv = Curve(T); screen(cv, glazed=False)
for s in np.arange(0, cv.L+.1, cv.L/8):
    bar(cv, s-.4, s+.4, 21, 54.6, 3.7, .7, C['stone'], back=True)
    bar(cv, s-.45, s+.45, 54.2, 55.2, .7, 3.2, C['light'], top=True, bottom=True)
for i in range(8):
    s0, s1 = i*cv.L/8, (i+1)*cv.L/8
    for z in FLOORS: bar(cv, s0, s1, z-.7, z, 3.8, .55, C['stone'], top=True, sides=False, back=True)

# ---------------- roofs at 55: atrium glass inside the ring and over the concourse
inset = lambda seg, o: [Curve(seg).at(s, o)[0] for s in np.arange(0, Curve(seg).L, 3.0)]+[Curve(seg).at(1e9, o)[0]]
ring = inset(W, 3.8)+inset(N1, 3.8)+inset(N2, 3.8)
up(ring+[(131, 60), (81.5, 20)], 54.7, C['sky'], GLASS)
conc = inset(SE, .6)
up(conc+[(136, 66), (130.6, 65.5), (126, 66), (84, 23), (81.2, 17.2)], 54.75, C['sky'], GLASS)
uv = lambda u, v: (np.array([u-v, u+v])/2**.5)
area = Polygon(conc+[(136, 66), (130.6, 65.5), (126, 66), (84, 23), (81.2, 17.2)]).union(Polygon(ring+[(131, 60), (81.5, 20)]).buffer(0))
box_u = shapely.box(70, -44, 140, 4)
for u in np.arange(62, 185, 4.5):   # glazing ribs across the roofs
    line = LineString([uv(u, -80), uv(u, 30)]).intersection(area).difference(Polygon([uv(73, -41), uv(133, -41), uv(133, 0), uv(73, 0)]))
    for g in getattr(line, 'geoms', [line]):
        if g.length < 1: continue
        a, b = np.array(g.coords[0]), np.array(g.coords[-1]); d = (b-a)/g.length; s = np.array([-d[1], d[0]])*.2
        quad((*(a-s), 54.95), (*(b-s), 54.95), (*(b+s), 54.95), (*(a+s), 54.95), C['rib'], (0, 0, 1))
# concourse floor wall seen through the west entrance gap
walls([(81.2, 17.2), (126, 66), (125, 67), (80, 18)], 21, 54.6, C['glass'], GLASS)

# ---------------- the library block
def rect(u0, u1, v0, v1): return [uv(u0, v0), uv(u1, v0), uv(u1, v1), uv(u0, v1)]
def block(u0, u1, v0, v1, z1, roof=C['green'], z0=54.0, sides=(1, 1, 1, 1)):
    p = rect(u0, u1, v0, v1); walls(p, z0, z1, C['glass'], GLASS)
    for z in (55.6, 59.6, z1):
        if z0+.5 < z <= z1: walls(p, z-.8, z, C['stone'], off=.2)
    for a, b in zip(p, p[1:]+p[:1]):
        L = np.linalg.norm(b-a); d = (b-a)/L; n = np.array([d[1], -d[0]])
        for t in np.linspace(0, L, max(2, round(L/6)+1)):
            c = a+d*t; q = lambda o, k: ((*(c+d*k+n*o), z0), (*(c+d*k+n*o), z1))
            (l0, l1), (r0, r1) = q(.4, -.35), q(.4, .35); quad(l0, r0, r1, l1, C['stone'], (*n, 0))
    up(p, z1, roof, PLANT if roof == C['green'] else STONE)
def parapet(u0, u1, v0, v1, z, h=.7, w=.8):
    for r in ((u0, u1, v0, v0+w), (u0, u1, v1-w, v1), (u0, u0+w, v0+w, v1-w), (u1-w, u1, v0+w, v1-w)):
        walls(rect(*r), z, z+h, C['stone']); up(rect(*r), z+h, C['light'])
block(73.4, 134.3, -29, -7.9, 63.35); block(73.4, 82, -36, -29, 63.35)
block(82, 130, -40.3, -29, 59.05); block(80, 128, -7.9, 1.5, 59.05)
parapet(73.4, 134.3, -29, -7.9, 63.35, .25)
for u0, u1, v0, v1, z, col in [(84, 124, -22.6, -19.6, 63.9, C['bed']), (94, 99, -24.2, -19.2, 65.7, None)]:
    walls(rect(u0, u1, v0, v1), 63.35, z, C['roof'] if col else C['stone']); up(rect(u0, u1, v0, v1), z, col or C['roof'], PLANT if col else STONE)
def drum(u, v, r, z1, apex, z0=54.0, n=12):
    ang = np.arange(n)*2*np.pi/n; dirs = np.c_[np.cos(ang), np.sin(ang)]; o = uv(u, v); p = o+r*dirs
    walls(p, z0, z1-.7, C['stone']); walls(p, z1-.7, z1, C['light'], off=.15)
    for z in (55.4, 59.6):   # a window band per floor between the ribs
        if z+2 < z1: walls(p, z, min(z+2.8, z1-1.1), C['glass'], GLASS, off=.05)
    for d in dirs:
        c = o+(r+.25)*d; e = np.array([-d[1], d[0]])*.25
        quad((*(c-e), z0), (*(c+e), z0), (*(c+e), z1-.7), (*(c-e), z1-.7), C['light'], (*d, 0))
    for a, b in zip(p, np.roll(p, -1, 0)): quad((*a, z1), (*b, z1), (*o, apex), (*o, apex), C['roof'], (*((a+b)/2-o), 3))
for u in (83.4, 91.2, 99, 107.6, 116, 124): drum(u, -1.7, 3.7, 64.3, 67.0)
for u in (81.9, 90.5, 99, 107.5, 116, 125, 132.5): drum(u, -42.6, 2.3, 63.4, 63.9)
drum(129, -31.8, 4.6, 66.1, 66.2)

# ---------------- federal office tower: rounded corners, piers every 3 m, a glass band per floor
def rounded(pts, radius=2.5):
    p = np.array(pts, float); out = []
    for i, b in enumerate(p):
        a, c = p[i-1], p[(i+1) % len(p)]; da, dc = (a-b)/np.linalg.norm(a-b), (c-b)/np.linalg.norm(c-b)
        if np.dot(da, dc) < -.85: out.append(b); continue
        r = min(radius, np.linalg.norm(a-b)*.45, np.linalg.norm(c-b)*.45); s, e = b+da*r, b+dc*r
        out += [(1-t)**2*s+2*t*(1-t)*b+t*t*e for t in np.linspace(0, 1, 4)]
    return out
def facade(p, z0, z1, floor=4.0, pitch=3.0):
    p = np.asarray(p, float); walls(p, z0, z1, C['stone'])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]
    for i, (a, b) in enumerate(zip(p, np.roll(p, -1, 0))):
        L = np.linalg.norm(b-a); d = (b-a)/L; n = np.array([d[1], -d[0]])
        for z in np.arange(31, z1-2.5, floor):
            if z >= z0: quad((*(a+n*.08), z+.9), (*(b+n*.08), z+.9), (*(b+n*.08), z+3.3), (*(a+n*.08), z+3.3), C['glass'], (*n, 0), GLASS)
    for t in np.arange(0, s[-1], pitch):
        i = np.searchsorted(s, t, 'right')-1; a, b = p[i % len(p)], p[(i+1) % len(p)]; d = (b-a)/np.linalg.norm(b-a); n = np.array([d[1], -d[0]]); c = a+d*(t-s[i])
        k = [c-d*.45, c-d*.35+n*.45, c+d*.35+n*.45, c+d*.45]
        for q0, q1, o in zip(k, k[1:], (n-d, n, n+d)): quad((*q0, z0), (*q1, z0), (*q1, z1), (*q0, z1), C['light'], (*o, 0))
body = rounded([(139.4, 58.2), (146.5, 51.6), (177, 82.1), (146, 112.4), (139.4, 107), (134.2, 105.4), (137, 92), (137.9, 82), (137.2, 72), (134.2, 58.8)])
facade(body, 21, 93.2); up(body, 93.2, C['roof'])
def part(pts, z, r=2.0):
    p = rounded(pts, r); facade(p, 93.2, z, pitch=3.0); up(p, z, C['roof']); walls(p, z, z+.5, C['light'], off=.25)
part([(139.4, 58.2), (146.5, 51.6), (160, 65), (149, 76), (155, 84), (148, 90), (150, 96), (146, 99), (137.3, 90.5), (137.9, 82), (137.2, 72), (135.4, 61)], 104.3)
part([(139.2, 106.7), (146, 112.4), (155.5, 103), (148, 95.5)], 104.3)
prism([(144, 107.5), (146.5, 105), (149, 107.5), (146.5, 110)], 104.3, 109.2, C['stone'], top=C['roof'])
part([(143.1, 87.5), (156.9, 101.6), (165.6, 93), (162.5, 90), (161, 80), (162, 73.5), (166.3, 71.4), (155, 60.2), (143.1, 76.9), (147.5, 82.5)], 110.0, 1.5)
part([(162.5, 90), (165.6, 93), (177, 82.1), (167, 72), (161, 80)], 100.55)
prism([(142.3, 58), (146.3, 55), (149.3, 59), (145, 62.5)], 104.3, 109.8, C['stone'], top=C['roof'])
# link between the tower and the library
p = [(132.6, 55), (135.6, 52.6), (139, 57), (136, 59.5)]
walls(p, 21, 82.6, C['glass'], GLASS); up(p, 82.6, C['roof'])
for z in np.arange(31, 83, 4): walls(p, z, z+.6, C['stone'], off=.1)

# ---------------- write: local (x,y,z) -> tile-local world axes (x, z, -y)
world = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)
lin = lambda c: np.round(255*(((np.array(c)/255+.055)/1.055)**2.4)).astype('u1')   # glTF vertex colours are linear
prims = []
for m, parts in enumerate(tris):
    Pp = world(np.concatenate([p for p, _, _ in parts])).astype('f4')
    Nn = np.round(world(np.repeat(np.array([n for _, n, _ in parts]), 3, 0))*127).astype('i1')
    Cl = np.repeat(np.array([[*lin(c), 255] for _, _, c in parts], 'u1'), 3, 0)
    _, first, inv = np.unique(np.c_[Pp, Nn, Cl], axis=0, return_index=True, return_inverse=True)
    prims.append({'POSITION': Pp[first], 'NORMAL': Nn[first], 'COLOR_0': Cl[first], 'indices': inv.ravel().astype('u2' if len(first) < 65535 else 'u4'), 'material': m})
work = ROOT/'data/work/L3'; path = work/'glb/central-library.glb'
glb(path, prims, TILE, ['stone', 'glass', 'planting'])
np.save(work/'tris.npy', np.concatenate([p for parts in tris for p, _, _ in parts]))
compress(path.parent)
b = path.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])   # glb() has no roughness, so set it here
for mat, (rough, metal) in zip(j['materials'], [(.9, 0), (.12, .35), (.95, 0)]): mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
out = OUT/'landmarks/central-library.glb'; out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)
print(sum(len(p['indices']) for p in prims)//3, 'triangles,', round(out.stat().st_size/1024), 'KB')
subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], cwd=ROOT, check=True)
