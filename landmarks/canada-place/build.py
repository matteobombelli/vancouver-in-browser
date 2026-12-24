"""Canada Place: five fabric sails, the ship-like pier building, the prow and the Pan Pacific tower. All numbers measured on the 2022 scan.
usage (from the repo root): uv run python landmarks/canada-place/build.py
Modelled in the pier's own frame: u = metres along the pier (to the north-east), v = metres to its north-west, h = height."""
import json, pathlib, shutil, struct, subprocess, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from pipeline.common.grid import ROOT, OUT, parse, corner
from pipeline.common import tiles

SLUG, TILE, ORIGIN = 'canada-place', '491500_5459500', (491740, 5459445)
AXIS = np.arctan2(207, 420)

def rgb(r, g, b): return (np.array([r, g, b])/255)**2.2*255          # vertex colours are linear in glTF
WHITE, FABRIC, MAST, CABLE = rgb(228, 228, 224), rgb(244, 244, 240), rgb(246, 246, 246), rgb(190, 192, 194)
GLASS, GLASS_HOTEL, SKIRT = rgb(98, 122, 138), rgb(92, 110, 116), rgb(150, 164, 172)
DECK, ROOF, ROOF_LOW, DOME = rgb(168, 162, 150), rgb(176, 178, 178), rgb(196, 196, 190), rgb(120, 140, 146)

P, N, C = [], [], []                                                 # triangle soup in (u, v, h)
def tri(a, b, c, col, out=None, n=None):
    a, b, c = np.array(a, float), np.array(b, float), np.array(c, float)
    f = np.cross(b-a, c-a); l = np.linalg.norm(f)
    if l < 1e-7: return
    if out is None: out = np.sum(n, 0) if n is not None else f
    if np.dot(f, out) < 0:
        b, c, f = c, b, -f
        if n is not None: n = [n[0], n[2], n[1]]
    P.extend([a, b, c]); N.extend([f/l]*3 if n is None else n); C.extend([col]*3)
def quad(a, b, c, d, col, out=None): tri(a, b, c, col, out); tri(a, c, d, col, out)

def cap(poly, h, col):
    for p in shapely.get_parts(poly):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
            tri(*[(x, y, h) for x, y in t.exterior.coords[:3]], col, out=(0, 0, 1))

def ring(poly): return np.array(shapely.geometry.polygon.orient(poly).exterior.coords)

def wall(poly, z0, z1, bands=(), col=WHITE, glass=GLASS, bay=0.0, pier=0.6):
    """Vertical sides of `poly`; bands = [(low, high)] heights of strip windows, broken by white piers every `bay` metres."""
    R = ring(poly)
    for a, b in zip(R[:-1], R[1:]):
        d = b-a; L = np.hypot(*d); out = (d[1], -d[0], 0)
        if L < .05: continue
        at = lambda s, z: (*(a+d*s/L), z)
        z = z0
        for lo, hi in bands:
            quad(at(0, z), at(L, z), at(L, lo), at(0, lo), col, out)
            n = max(1, int(round(L/bay))) if bay else 1; w = L/n; g = pier/2 if bay and L > 2 else 0
            for k in range(n):
                s0, s1 = k*w+g, (k+1)*w-g
                if g:
                    quad(at(k*w, lo), at(s0, lo), at(s0, hi), at(k*w, hi), col, out)
                    quad(at(s1, lo), at((k+1)*w, lo), at((k+1)*w, hi), at(s1, hi), col, out)
                quad(at(s0, lo), at(s1, lo), at(s1, hi), at(s0, hi), glass, out)
            z = hi
        quad(at(0, z), at(L, z), at(L, z1), at(0, z1), col, out)

def rail(poly, h, col=WHITE):
    """A thin white handrail band just inside a roof edge, seen from both sides."""
    q = poly.buffer(-.4, join_style='mitre')
    for p in shapely.get_parts(q):
        R = ring(p)
        for a, b in zip(R[:-1], R[1:]):
            d = b-a; o = np.array([d[1], -d[0], 0])
            for s in (1, -1): quad((*a, h+.85), (*b, h+.85), (*b, h+1.15), (*a, h+1.15), col, o*s)
            L = np.hypot(*d)
            for k in range(int(L//7)+1):
                m = a+d*(k*7/max(L, 1e-3))
                for s in (1, -1): quad((*(m-d/L*.08), h), (*(m+d/L*.08), h), (*(m+d/L*.08), h+.9), (*(m-d/L*.08), h+.9), col, o*s)

def block(pts, z0, z1, bands=(), roof=ROOF, rails=True, **kw):
    q = shapely.Polygon(pts)
    wall(q, z0, z1, bands, **kw); cap(q, z1, roof)
    if rails: rail(q, z1)
    return q

# ---------------- pier: promenade deck at 16 m, sides carried down to 2 m ----------------
t = np.linspace(-1, 1, 9)
prow = [(466+10*np.cos(a*np.pi/2), -.5+10.5*np.sin(a*np.pi/2)) for a in t]          # rounded north-east end
deck = [(34, -59), (-56, 50), (-55, 61), (-48, 63), (-26, 63), (-21, 56.5), (10, 58), (64, 59), (147, 62), (291, 66), (302, 62), (425, 26),
        *prow[::-1], (431, -12), (334, -16), (248, -18), (208, -23), (122, -26), (70, -27), (41, -52)]
block(deck, 2, 16, bands=[(6, 8.6), (11, 13.6)], roof=DECK, bay=12, pier=.7)
for h in (9.6, 14.7):                                                              # projecting white deck edges
    q = shapely.Polygon(deck).buffer(.7, join_style='mitre'); wall(q, h, h+.6); cap(q.difference(shapely.Polygon(deck)), h+.6, WHITE)

# ---------------- the white "ship": three stepped decks under the sails ----------------
block([(108, -25), (113, -22), (181, -19), (237, -15), (292, -14), (300, -2), (300, 41), (291, 55), (274, 58), (180, 56), (148, 54), (93, 53), (64, 52), (53, 56), (53, 44), (100, 40), (100, -25)],
      16, 21.25, bands=[(17.2, 19.9)], bay=12, pier=.4, roof=ROOF_LOW)
block([(108, -20), (113, -18), (181, -16.5), (237, -13), (290, -12), (297, -1), (297, 40), (287, 42), (286, 50), (255, 53), (192, 52), (148, 50), (116, 49), (101, 50), (101, -20)],
      21.25, 24.75, bands=[(22, 23.9)], bay=12, pier=.4, roof=ROOF_LOW)
block([(108, -15), (126, -12), (172, -11), (214, -9), (256, -7), (289, -5), (300, 2), (300, 28), (289, 30), (287, 44), (275, 47), (127, 45), (120, 46), (96, 43), (96, -15)],
      24.75, 29.25, bands=[(25.8, 28.1)], bay=8, pier=.35, roof=ROOF)

# ---------------- prow decks ----------------
block([(292, -16), (340, -16), (350, -10), (371, -8), (373, -5), (404, -4), (409, 2), (410, 9), (405, 16), (391, 21), (392, 26), (372, 34), (362, 35), (328, 47), (315, 48), (305, 45), (297, 56), (290, 55)],
      16, 21.25, bands=[(17.2, 19.9)], bay=12, pier=.4, roof=ROOF_LOW)
block([(294, -5), (394, -3), (404, 2), (404, 9), (394, 15), (353, 29), (327, 36), (318, 20), (305, 22), (294, 30)], 21.25, 24.75, bands=[(22, 23.9)], bay=12, pier=.4, roof=ROOF_LOW)
block([(314, -1), (399, 1), (403, 4), (402, 10), (380, 18), (354, 26), (333, 33), (326, 34), (320, 18), (312, 15)], 24.75, 26.25, roof=ROOF, rails=False)

# ---------------- five sails ----------------
def tab(x, pairs): return np.interp(x, *zip(*pairs))
S_R = [0, .03, .05, .1, .15, .2, .25, .3, .4, .5]; Z_R = [54.6, 51.5, 50, 47.6, 45.6, 44.1, 42.9, 41.9, 40.7, 40.1]
def z_ridge(s): return np.interp(np.minimum(s, 1-s), S_R, Z_R)
EDGE = [(0, 54.6), (.03, 45), (.07, 36), (.11, 31.5), (.2, 32), (.3, 33.5), (.4, 35.3), (.5, 36), (.6, 36.6), (.7, 36.5), (.8, 35.8), (.9, 35.5), (.95, 40), (1, 54.6)]
OUTER = [(0, 54.6), (.06, 36), (.1, 31), (.3, 30.5), (.7, 30.5), (.85, 30.5), (.94, 34), (1, 54.6)]      # first sail's open side, towards the hotel
LAST = [(0, 54.6), (.04, 42), (.1, 33), (.2, 31), (.5, 30.5), (.7, 34), (.85, 38), (1, 54.6)]        # last sail's open side, towards the prow
HALF = 8.9
def mast_a(i): return np.array([138.9+24.25*i, 42.7+.87*i])
def mast_b(i): return np.array([189.3+24.25*i, -7.6+.92*i])
# t samples crowd towards the masts, where the fabric bends hardest
T = (lambda x: np.r_[x, (1-x)[::-1][1:]])(np.array([0, .015, .035, .06, .09, .125, .17, .23, .3, .38, .44, .5]))
Q = np.array([-1, -.75, -.5, -.3, -.12, 0, .12, .3, .5, .75, 1])

def sail(i):
    A, B = mast_a(i), mast_b(i); d = (B-A)/np.linalg.norm(B-A); side = np.array([-d[1], d[0]])     # +side: towards the prow
    G = np.zeros((len(T), len(Q), 3))
    for j, s in enumerate(T):
        zr = z_ridge(s); half = HALF*min(1, max(min(s, 1-s), 0)/.2)**.75
        for k, q in enumerate(Q):
            w, p = half, .9
            if q >= 0: ze = tab(s, LAST) if i == 4 else tab(s, EDGE); w, p = (half*1.5, 1.5) if i == 4 else (half, p)
            else: ze = tab(s, OUTER) if i == 0 else tab(1-s, EDGE)
            G[j, k] = (*(A+(B-A)*s+side*w*q), zr+(min(ze, zr)-zr)*abs(q)**p)
    # smooth normals; the ridge column is split so it stays a crisp fold
    for part in (slice(0, 6), slice(5, 11)):
        g = G[:, part]; fn = np.zeros_like(g)
        for j in range(len(T)-1):
            for k in range(g.shape[1]-1):
                f = np.cross(g[j+1, k+1]-g[j, k], g[j, k+1]-g[j+1, k]); f = f if f[2] >= 0 else -f
                for jj, kk in ((j, k), (j+1, k), (j, k+1), (j+1, k+1)): fn[jj, kk] += f
        fn /= np.maximum(np.linalg.norm(fn, axis=2, keepdims=True), 1e-9)
        fn[[0, -1]] = fn[[1, -2]]
        for j in range(len(T)-1):
            for k in range(g.shape[1]-1):
                for I in ([(j, k), (j+1, k), (j+1, k+1)], [(j, k), (j+1, k+1), (j, k+1)]):
                    tri(*[g[x] for x in I], FABRIC, n=[fn[x] for x in I])
                    tri(*[g[x]-fn[x]*.25 for x in I], FABRIC, n=[-fn[x] for x in I])         # underside, a hand's breadth below
    # edge cables, and the glazing that closes the gap between fabric edge and roof
    for k, out in ((0, -side), (-1, side)):
        for j in range(len(T)-1):
            a, b = G[j, k], G[j+1, k]
            tube(a, b, .16, .16, CABLE, 3)
            inner = .06 < T[j] < .92
            if inner and min(a[2], b[2]) > 29.4:
                o = (*out, 0); ia, ib = a-[*(out*.3), .15], b-[*(out*.3), .15]
                quad((ia[0], ia[1], 29.25), (ib[0], ib[1], 29.25), ib, ia, SKIRT, o)
    for j in range(1, len(T)-2): tube(G[j, 5]+[0, 0, .15], G[j+1, 5]+[0, 0, .15], .2, .2, MAST, 3)     # ridge seam
    for M, sign in ((A, -1), (B, 1)):
        base, tip = np.array([*M, 24.75]), np.array([*M, 56.2])
        tube(base, tip, .62, .28, MAST, 8)
        away = d*sign
        for spread in (-5, 5):                                                       # back stays
            tube(tip-[0, 0, .6], np.array([*(M+away*9+side*spread), 29.3 if sign < 0 else 24.8]), .11, .11, CABLE, 3)

def tube(a, b, r0, r1, col, sides):
    a, b = np.array(a, float), np.array(b, float); w = b-a; l = np.linalg.norm(w)
    if l < 1e-3: return
    w /= l; x = np.cross(w, (0, 0, 1) if abs(w[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x)
    D = [np.cos(q)*x+np.sin(q)*y for q in np.arange(sides)*2*np.pi/sides]
    for p, q in zip(D, D[1:]+D[:1]):
        A, B, Cc, E = a+p*r0, a+q*r0, b+q*r1, b+p*r1
        tri(A, B, Cc, col, n=[p, q, q]); tri(A, Cc, E, col, n=[p, q, p])

for i in range(5): sail(i)

# ---------------- domed round end behind the last sail ----------------
def revolve(c, profile, sides, col):
    """profile = [(radius, height)] from the outside in; col = one per step."""
    a = np.arange(sides+1)*2*np.pi/sides
    for (r0, z0), (r1, z1), cc in zip(profile[:-1], profile[1:], col):
        nr, nz = z1-z0, r0-r1; L = np.hypot(nr, nz); nr, nz = nr/L, nz/L
        for p, q in zip(a[:-1], a[1:]):
            V = lambda t, r, z: (c[0]+r*np.cos(t), c[1]+r*np.sin(t), z)
            n = lambda t: np.array((nr*np.cos(t), nr*np.sin(t), nz))
            tri(V(p, r0, z0), V(q, r0, z0), V(q, r1, z1), cc, n=[n(p), n(q), n(q)])
            if r1 > 0: tri(V(p, r0, z0), V(q, r1, z1), V(p, r1, z1), cc, n=[n(p), n(q), n(p)])
revolve((284, 10), [(16.6, 24.75), (16.6, 30), (16.6, 32.6), (17.2, 33), (16, 37.3), (11, 39.4), (5, 40.7), (0, 41.2)], 32, [WHITE, GLASS, WHITE, WHITE, FABRIC, FABRIC, FABRIC])
for k in range(16):                                                                 # posts in its glazing and seams on the cap
    a = k*np.pi/8; V = lambda r, z: (284+r*np.cos(a), 10+r*np.sin(a), z)
    for p, q in [((16.7, 30), (16.7, 32.6)), ((16.1, 37.4), (11, 39.5)), ((11, 39.5), (5, 40.8)), ((5, 40.8), (0, 41.3))]: tube(V(*p), V(*q), .14, .14, CABLE, 3)

# ---------------- Pan Pacific hotel ----------------
def floors(z0, z1, h=3.15, glass=1.55):
    n = max(1, int(round((z1-z0)/h))); s = (z1-z0)/n
    return [(z0+k*s+(s-glass), z0+(k+1)*s-.15) for k in range(n)]
H = dict(glass=GLASS_HOTEL, roof=ROOF)
block([(12, -2), (12, 11), (11, 45), (17, 47), (85, 50), (89, 48), (99, 36), (104, 30), (119, 9), (125, 3), (126, -3), (121, -11), (109, -12), (109, -25), (37, -27), (31, -18), (14, -3)],
      16, 39.8, bands=floors(17, 39), bay=8, pier=.9, **H)
block([(17, 0), (18, 13), (17, 47), (84, 49.5), (93, 41), (104, 29), (117, 12), (124, 5), (125, -5), (120, -10), (108, -12), (108, -25), (37, -26.5)],
      39.8, 43.6, bands=floors(39.8, 43.6), bay=8, pier=.9, **H)
block([(17, 1), (17, 13), (23, 13), (23, 47), (80, 48), (92, 34), (105, 18), (113, 4), (113, -7), (108, -11), (95, -12), (94, -25), (44, -27), (28, -8), (24, -1)],
      43.6, 51.4, bands=floors(43.6, 51.4), bay=8, pier=.9, **H)
block([(18, -1), (16, 11), (22, 16), (23, 47), (83, 49), (95, 36), (106, 20), (115, 11), (119, 4), (119, -6), (115, -11), (101, -13), (100, -25), (44, -27), (39, -17), (24, -1)],
      43.6, 47, bands=floors(43.6, 47), bay=8, pier=.9, rails=False, **H)
block([(26, 22), (40, 22), (40, 45), (26, 45)], 51.4, 54, roof=ROOF, rails=False)
block([(14, -8), (3, -7), (-4, 0), (-6, 8), (-3, 15), (4, 19), (14, 20)], 16, 21.25, bands=[(17.2, 19.9)], bay=5, pier=.4, roof=ROOF_LOW)
block([(14, -6), (6, -4), (2, 2), (2, 11), (6, 15), (14, 16)], 21.25, 24, roof=ROOF_LOW)
# tower: its rounded east end steps back twice
def tower(end): return [(35, -17), (33, -12), (20, 4), (20, 12), (24, 13), (25, 19), (54, 20), (65, 7)] + end + [(72, -13), (64, -14), (63, -16)]
block(tower([(95, 8), (100, 8), (104, 6), (107, 1), (107, -7), (105, -10), (95, -13)]), 51.4, 57.6, bands=floors(51.4, 57.6), bay=5.5, pier=.5, **H)
block(tower([(95, 8), (100, 6), (103, 1), (103, -6), (100, -11), (95, -13)]), 57.6, 72.2, bands=floors(57.6, 72.2), bay=5.5, pier=.5, rails=False, **H)
block(tower([(91, 8), (96, 6), (99, 1), (99, -7), (92, -13)]), 72.2, 92, bands=floors(72.2, 92), bay=5.5, pier=.5, rails=False, **H)
block([(39, -16), (28, -2), (25, -1), (24, 11), (27, 14), (38, 17), (53, 17), (61, 6), (92, 7), (98, 2), (99, -4), (96, -10), (92, -12), (45, -13.5), (43, -16)], 92, 94.4, roof=ROOF)
revolve((44.5, 4.5), [(9.4, 94.4), (9.4, 96), (9.4, 101.6), (9, 102.8), (7, 105), (3.5, 106.1), (0, 106.6)], 24, [WHITE, GLASS_HOTEL, WHITE, DOME, DOME, DOME])
for k in range(12):                                                                 # ribs of the round top
    a = k*np.pi/6; V = lambda r, z: (44.5+r*np.cos(a), 4.5+r*np.sin(a), z)
    for p, q in zip([(9.1, 102.9), (7, 105.15), (3.5, 106.25)], [(7, 105.15), (3.5, 106.25), (0, 106.75)]): tube(V(*p), V(*q), .16, .16, MAST, 3)
block([(84, -7), (91, -7), (91, 2), (84, 2)], 94.4, 99.5, roof=ROOF, rails=False)

# ---------------- write ----------------
def mesh():
    """-> (positions in tile-local world axes, world-axis normals, colours)"""
    R = np.array([[np.cos(AXIS), -np.sin(AXIS), 0], [np.sin(AXIS), np.cos(AXIS), 0], [0, 0, 1]])          # (u, v, h) -> (east, north, h)
    W = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])                                                      # -> x east, y up, z south
    e0, n0 = parse(TILE)
    pos = (np.array(P)@R.T+[ORIGIN[0]-e0, ORIGIN[1]-n0, 0])@W.T
    return pos, np.array(N)@R.T@W.T, np.array(C)

MATS = [('white', .75, 0, None), ('glass', .12, .35, None), ('sails', .7, 0, (.15, .155, .18))]            # name, roughness, metalness, light at night

if __name__ == '__main__':
    pos, nrm, col = mesh(); prims = []
    like = lambda *cs: np.any([np.abs(col-c).max(1) < .01 for c in cs], 0)
    which = np.where(like(GLASS, GLASS_HOTEL), 1, np.where(like(FABRIC), 2, 0)).reshape(-1, 3)[:, 0].repeat(3)
    for k in range(3):
        rows = np.c_[pos.round(3), (nrm*127).round(), col.round()][which == k]
        u, I = np.unique(rows, axis=0, return_inverse=True)
        prims.append({'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': np.c_[u[:, 6:], np.full(len(u), 255)].astype('u1'), 'indices': I.ravel().astype('u4'), 'material': k})
    tmp = ROOT/'data/work/L1/glb/canada-place'; shutil.rmtree(tmp, ignore_errors=True)        # a folder of its own: others are being built beside it
    tiles.glb(tmp/f'{SLUG}.glb', prims, TILE, [m[0] for m in MATS]); tiles.compress(tmp)
    b = (tmp/f'{SLUG}.glb').read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])        # glb() has no roughness or light
    for mat in j['materials']:
        _, rough, metal, light = next(m for m in MATS if m[0] == mat['name']); mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
        if light: mat['emissiveFactor'] = list(light)
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
    out = OUT/'landmarks'/f'{SLUG}.glb'; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest); shutil.rmtree(tmp)
    print(len(pos)//3, 'triangles', [len(p['indices'])//3 for p in prims], round(out.stat().st_size/1024), 'KB')
    subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], check=True, cwd=ROOT)
