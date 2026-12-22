"""Harbour Centre (555 W Hastings): tower, glass lifts, stem, saucer lookout, mast and podium. usage: python landmarks/harbour-centre/build.py
Built in a local frame: u = 46 deg from east (NE), v = 90 deg further (NW), origin on the saucer axis, z = LiDAR height. All sizes measured from the 2022 LiDAR."""
import json, struct, subprocess, sys, pathlib, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, parse
from pipeline.common.tiles import glb
E, N, A, TILE = 491841.59, 5459108.73, np.radians(46.0), '491500_5459000'
CONCRETE, GLASS, METAL = 0, 1, 2
C = {'wall': (178, 171, 158), 'light': (196, 190, 178), 'roof': (146, 142, 136), 'glass': (44, 56, 66), 'lift': (70, 96, 108), 'metal': (150, 154, 158), 'mull': (120, 112, 100), 'white': (205, 205, 205), 'red': (168, 62, 50)}
tris = [[], [], []]   # per material: (positions (n,3,3), normals (n,3,3), colour)
def add(p, col, mat=CONCRETE, n=None):
    """p: (n,3,3) triangles, counter-clockwise seen from outside."""
    p = np.asarray(p, float)
    if n is None:
        keep = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1) > 1e-6; p = p[keep]
        if not len(p): return
        n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]); n = np.repeat((n/np.linalg.norm(n, axis=1, keepdims=True))[:, None], 3, 1)
    tris[mat].append((p, n, col))
def quad(a, b, c, d, col, mat=CONCRETE): add([[a, b, c], [a, c, d]], col, mat)
def prism(poly, z0, z1, col, mat=CONCRETE, top=None, cap=True, bottom=False):
    """poly: CCW (u,v); z1: number or one height per corner (sloped top)."""
    z1 = np.broadcast_to(z1, len(poly))
    for i in range(len(poly)):
        j = (i+1) % len(poly); a, b = poly[i], poly[j]
        quad((*a, z0), (*b, z0), (*b, z1[j]), (*a, z1[i]), col, mat)
    T = [(*p, h) for p, h in zip(poly, z1)]
    for i in range(1, len(poly)-1):
        if cap: add([[T[0], T[i], T[i+1]]], top or col, mat)
        if bottom: add([[(*poly[0], z0), (*poly[i+1], z0), (*poly[i], z0)]], col, mat)
def box(u0, u1, v0, v1, z0, z1, col, mat=CONCRETE, **k): prism([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z0, z1, col, mat, **k)
def revolve(r0, z0, r1, z1, col, mat=CONCRETE, seg=64):
    """One band of a surface of revolution from (r0,z0) to (r1,z1); outward is to the right of that direction, as for a profile drawn bottom to top."""
    t = np.linspace(0, 2*np.pi, seg+1); c, s = np.cos(t), np.sin(t)
    ring = lambda r, z: np.c_[r*c, r*s, np.full(seg+1, z)]
    a, b = ring(r0, z0), ring(r1, z1); l = np.hypot(r1-r0, z1-z0); nr, nz = (z1-z0)/l, -(r1-r0)/l
    nm = np.c_[nr*c, nr*s, np.full(seg+1, nz)]
    for keep, idx in ((r0 > 0, ((a, 0), (a, 1), (b, 1))), (r1 > 0, ((a, 0), (b, 1), (b, 0)))):
        if keep: add(np.stack([q[o:o+seg] for q, o in idx], 1), col, mat, np.stack([nm[o:o+seg] for _, o in idx], 1))
def profile(pts, seg=64):
    for (r0, z0), (r1, z1, col, mat) in zip([p[:2] for p in pts], pts[1:]): revolve(r0, z0, r1, z1, col, mat, seg)
def strut(a, b, w, col, mat=METAL):
    a, b = np.array(a, float), np.array(b, float); d = (b-a)/np.linalg.norm(b-a)
    s = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); s *= w/2/np.linalg.norm(s); t = np.cross(d, s)
    k = [s+t, t-s, -s-t, s-t]
    for i in range(4): quad(a+k[i], a+k[(i+1) % 4], b+k[(i+1) % 4], b+k[i], col, mat)

# ---- tower: 36 m square, ledge tops every 3.65 m
U0, U1, V0, V1 = -5.2, 30.6, -18.2, 18.0
box(U0+.45, U1-.45, V0+.45, V1-.45, 26, 123.4, C['glass'], GLASS, cap=False)
for z in np.arange(1.75+3.65*11, 121, 3.65): box(U0, U1, V0, V1, z-1.35, z, C['wall'], top=C['light'], bottom=True)
for i in range(9):   # piers, 8 bays a side
    w = .65 if 0 < i < 8 else 1.3
    u = np.clip(U0+(U1-U0)*i/8-w/2, U0-.08, U1-w+.08); v = np.clip(V0+(V1-V0)*i/8-w/2, V0-.08, V1-w+.08)
    for vv in (V0-.08, V1-.45): box(u, u+w, vv, vv+.53, 26, 123.4, C['wall'], cap=False)
    if 0 < i < 8:
        for uu in (U0-.08, U1-.45): box(uu, uu+.53, v, v+w, 26, 123.4, C['wall'], cap=False)
# top band, parapet walk, sunken roof and plant room
for b in [(U0, U1, V0, V0+2.6), (U0, U1, V1-2.6, V1), (U0, U0+1, V0+2.6, V1-2.6), (U1-3, U1, V0+2.6, V1-2.6)]: box(*b, 121.2, 126.6, C['wall'], top=C['roof'])
box(U0+1, U1-3, V0+2.6, V1-2.6, 121.2, 122.4, C['roof'])
box(11, 27, -10, 11, 122.4, 127.0, C['wall'], top=C['roof'])
for u in (U0-.1, U1+.1): box(u-.05, u+.05, V0+.6, V1-.6, 123.3, 123.9, C['glass'], GLASS)
for v in (V0-.1, V1+.1): box(U0+.6, U1-.6, v-.05, v+.05, 123.3, 123.9, C['glass'], GLASS)
# glass lifts up the south-west face into the saucer
box(-7.4, -4.9, -3.5, 3.7, 27, 142.5, C['lift'], GLASS)
for v in (-3.5, .1, 3.7): box(-7.55, -7.2, v-.18, v+.18, 27, 142.5, C['light'])
for z in np.arange(1.75+3.65*7, 142, 3.65): box(-7.5, -5.0, -3.6, 3.8, z-.25, z, C['metal'], METAL, bottom=True)

# ---- stem and saucer
revolve(6.0, 122.4, 6.0, 140.2, C['wall'])
for t in np.arange(8)*np.pi/4+np.pi/8: strut((6*np.cos(t), 6*np.sin(t), 122.4), (6*np.cos(t), 6*np.sin(t), 140.2), .8, C['light'], CONCRETE)
profile([(5.8, 139.8), (13.6, 144.3, C['wall'], CONCRETE), (14.0, 144.9, C['light'], CONCRETE), (18.7, 148.7, C['glass'], GLASS), (19.5, 149.1, C['light'], CONCRETE),
         (19.5, 149.6, C['light'], CONCRETE), (19.25, 149.6, C['light'], CONCRETE), (19.25, 150.7, C['glass'], GLASS), (19.55, 150.7, C['light'], CONCRETE),
         (19.55, 151.25, C['light'], CONCRETE), (19.0, 151.25, C['light'], CONCRETE), (17.6, 150.4, C['roof'], CONCRETE), (9.3, 153.1, C['light'], CONCRETE),
         (9.3, 154.7, C['wall'], CONCRETE), (9.05, 154.7, C['wall'], CONCRETE), (9.05, 157.3, C['glass'], GLASS), (9.4, 157.3, C['light'], CONCRETE),
         (9.4, 159.2, C['light'], CONCRETE), (8.8, 159.2, C['light'], CONCRETE), (8.8, 158.3, C['wall'], CONCRETE), (0, 158.3, C['roof'], CONCRETE)])
for n, seg_, w in [(48, (14.0, 144.9, 18.7, 148.7), .22), (48, (19.25, 149.6, 19.25, 150.7), .18), (32, (9.05, 154.7, 9.05, 157.3), .22)]:   # mullions
    r0, z0, r1, z1 = seg_
    for t in np.arange(n)*2*np.pi/n: strut(((r0+.05)*np.cos(t), (r0+.05)*np.sin(t), z0), ((r1+.05)*np.cos(t), (r1+.05)*np.sin(t), z1), w, C['mull'])
for t in np.arange(16)*np.pi/8: strut((5.9*np.cos(t), 5.9*np.sin(t), 139.8), (13.6*np.cos(t), 13.6*np.sin(t), 144.25), .45, C['light'], CONCRETE)   # ribs under the bowl

# ---- mast: tapered pole in a three-legged lattice, three antenna platforms
profile([(.6, 158.3), (.42, 176, C['white'], METAL), (.25, 186, C['red'], METAL), (.1, 189.05, C['white'], METAL)], seg=10)
leg = lambda z, k: (np.interp(z, [158.3, 182], [2.2, .55])*np.cos(k*2.094+.5), np.interp(z, [158.3, 182], [2.2, .55])*np.sin(k*2.094+.5), z)
Z = np.linspace(158.3, 182, 9)
for k in range(3):
    strut(leg(158.3, k), leg(182, k), .22, C['metal'])
    for i, (a, b) in enumerate(zip(Z[:-1], Z[1:])): strut(leg(a, k), leg(b, k+1), .1, C['metal']); strut(leg(b, k), leg(b, k+1), .1, C['metal'])
for z, r, h in [(167, 2.1, .9), (175, 2.1, 1.6), (181, 1.9, 1.5)]:
    profile([(0, z-h/2), (r, z-h/2, C['metal'], METAL), (r, z+h/2, C['white'], METAL), (0, z+h/2, C['metal'], METAL)], seg=16)
for k in range(6):
    t = k*np.pi/3+.3; p = (5.5*np.cos(t), 5.5*np.sin(t)); strut((*p, 158.3), (*p, 163 if k % 2 else 161), .18, C['white'])
for r, z1 in [(4.2, 159.6)]: profile([(r, 158.3), (r, z1, C['wall'], CONCRETE), (0, z1, C['roof'], CONCRETE)], seg=32)

# ---- podium (ground falls from 19 m to 12 m towards the north-east, so walls start at 11)
def windows(u0, u1, v0, v1, zs, sides='NSEW'):
    for z in zs:
        for s, b in [('S', (u0+1, u1-1, v0-.08, v0)), ('N', (u0+1, u1-1, v1, v1+.08)), ('W', (u0-.08, u0, v0+1, v1-1)), ('E', (u1, u1+.08, v0+1, v1-1))]:
            if s in sides: box(*b, z, z+1.8, C['glass'], GLASS)
box(-5.2, 55.4, -23, 23.4, 11, 38.3, C['wall'], top=C['roof'])
windows(-5.2, 55.4, -23, 23.4, [19.5, 23.5, 27.5, 31.5], 'NSE')
prism([(34, -23), (55, -23), (55, 23.4), (34, 23.4)], 38.3, [43, 40, 40, 43], C['wall'], top=C['roof'])
box(34.5, 52, -22.5, 23, 42.9, 43.05, C['roof'])
for v0, v1 in [(-18.2, -4.3), (4.5, 18.1)]:   # sloped glass atrium on the south-west side
    box(-25.2, -5.2, v0, v1, 11, 27, C['wall'], top=C['roof'])
    for poly, z in [([(-25.2, v0), (-12, v0), (-12, v1), (-25.2, v1)], [27, 39.4, 39.4, 27]), ([(-12, v0), (-5.2, v0), (-5.2, v1), (-12, v1)], [39.4]*4)]:
        prism(poly, 27, z, C['wall'], cap=False); quad(*[(*p, h) for p, h in zip(poly, z)], C['lift'], GLASS)
    for v in np.linspace(v0, v1, 5): strut((-25.2, v, 27.1), (-12, v, 39.5), .3, C['light'], CONCRETE); strut((-12, v, 39.5), (-5.2, v, 39.5), .3, C['light'], CONCRETE)
    windows(-25.2, -5.2, v0, v1, [19.5, 23.5], 'W')
box(-25.2, -5.2, -4.3, 4.5, 11, 27.6, C['wall'], top=C['roof'])
windows(-25.2, -5.2, -4.3, 4.5, [19.5, 23.5], 'W')
box(-24.5, -5.2, 18.1, 24, 11, 24.2, C['wall'], top=C['roof'])
windows(-24.5, -5.2, 18.1, 24, [19], 'NW')

# ---- write: local (u,v,z) -> tile-local world axes
R = np.array([[np.cos(A), -np.sin(A)], [np.sin(A), np.cos(A)]]); te, tn = parse(TILE)
def world(p, offset=True):
    en = p[..., :2] @ R.T
    if offset: en = en+[E-te, N-tn]
    return np.stack([en[..., 0], p[..., 2], -en[..., 1]], -1)
lin = lambda c: np.round(255*(((np.array(c)/255+.055)/1.055)**2.4)).astype('u1')   # glTF vertex colours are linear
prims = []
for m, parts in enumerate(tris):
    P = np.concatenate([world(p).reshape(-1, 3) for p, _, _ in parts]).astype('f4')
    Nn = np.round(np.concatenate([world(n, False).reshape(-1, 3) for _, n, _ in parts])*127).astype('i1')
    Cl = np.concatenate([np.tile([*lin(c), 255], (len(p)*3, 1)) for p, _, c in parts]).astype('u1')
    _, first, inv = np.unique(np.c_[P, Nn, Cl], axis=0, return_index=True, return_inverse=True)
    prims.append({'POSITION': P[first], 'NORMAL': Nn[first], 'COLOR_0': Cl[first], 'indices': inv.astype('u2').ravel(), 'material': m})
work = ROOT/'data/work/L11/glb'; path = work/'harbour-centre.glb'
glb(path, prims, TILE, ['concrete', 'glass', 'metal'])
np.save(work.parent/'tris.npy', np.concatenate([p for parts in tris for p, _, _ in parts]))
subprocess.run(['node', str(ROOT/'viewer/tools/compress.mjs'), str(work)], check=True)
b = path.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])   # glb() has no roughness, so set it here
for mat, (rough, metal) in zip(j['materials'], [(.92, 0), (.12, .35), (.45, .6)]): mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
out = OUT/'landmarks/harbour-centre.glb'; out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)
print(sum(len(p['indices']) for p in prims)//3, 'triangles,', round(out.stat().st_size/1024), 'KB')
subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], cwd=ROOT, check=True)
