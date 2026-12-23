"""Shared by the bridge landmarks (burrard, lions gate, granville, ironworkers).
Geometry is written in a bridge's own frame (s = metres along its axis, t = metres to the left of it, z = LiDAR height) and stored in map metres."""
import json, struct, subprocess, sys, pathlib, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, parse, LEAF, SRC
from pipeline.common.tiles import glb
CONCRETE, GLASS, STEEL, LAMP = 0, 1, 2, 3
tris = [[], [], [], []]   # per material: (map positions (n,3,3) as e, n, z; colour)

class Frame:
    def __init__(f, A, B):
        f.A = np.array(A, float); d = np.array(B, float)-f.A; f.L = float(np.linalg.norm(d)); f.d = d/f.L; f.n = np.array([-f.d[1], f.d[0]])
    def map(f, p):
        p = np.asarray(p, float); en = f.A+p[..., :1]*f.d+p[..., 1:2]*f.n; return np.concatenate([en, p[..., 2:]], -1)
    # ---- primitives
    def add(f, p, col, mat=CONCRETE):
        """p: (n,3,3) triangles in (s,t,z), counter-clockwise seen from outside."""
        p = np.asarray(p, float); p = p[np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1) > 1e-5]
        if len(p): tris[mat].append((f.map(p), col))
    def quad(f, a, b, c, d, col, mat=CONCRETE): f.add([[a, b, c], [a, c, d]], col, mat)
    def loft(f, lo, hi, col, mat=CONCRETE, top=None, caps=(False, True)):
        """Solid between two rings of equally many points (both counter-clockwise from above); caps = (bottom, top)."""
        k = len(lo)
        for i in range(k): j = (i+1) % k; f.quad(lo[i], lo[j], hi[j], hi[i], col, mat)
        for i in range(1, k-1):
            if caps[1]: f.add([[hi[0], hi[i], hi[i+1]]], top or col, mat)
            if caps[0]: f.add([[lo[0], lo[i+1], lo[i]]], col, mat)
    def box(f, s0, s1, t0, t1, z0, z1, col, mat=CONCRETE, top=None, caps=(False, True)):
        r = lambda z: [(s0, t0, z), (s1, t0, z), (s1, t1, z), (s0, t1, z)]; f.loft(r(z0), r(z1), col, mat, top, caps)
    def strut(f, a, b, w, col, mat=STEEL):
        """A square tube without end caps (8 triangles)."""
        a, b = np.array(a, float), np.array(b, float); d = (b-a)/np.linalg.norm(b-a)
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); u *= w/2/np.linalg.norm(u); v = np.cross(d, u)
        k = [u+v, v-u, -u-v, u-v]
        for i in range(4): f.quad(a+k[i], a+k[(i+1) % 4], b+k[(i+1) % 4], b+k[i], col, mat)
    def path(f, pts, w, col, mat=STEEL):
        for a, b in zip(pts[:-1], pts[1:]): f.strut(a, b, w, col, mat)
    def truss(f, s, t, top, bot, w, col, chord=None, posts=True):
        """One plane of a truss at lateral t: chords through top(s) and bot(s) at the panel points s, verticals, diagonals leaning to the middle."""
        chord = chord or w*1.5; mid = (s[0]+s[-1])/2; T = [(a, t, top(a)) for a in s]; B = [(a, t, bot(a)) for a in s]
        f.path(T, chord, col); f.path(B, chord, col)
        for i, a in enumerate(s):
            if posts and abs(top(a)-bot(a)) > .5: f.strut(B[i], T[i], w, col)
        for i in range(len(s)-1):
            a, b = (B[i], T[i+1]) if (s[i]+s[i+1])/2 < mid else (T[i], B[i+1]); f.strut(a, b, w, col)

def profile(table):
    s, z = zip(*table); return lambda x: float(np.interp(x, s, z))

def ground(e, n):
    """Bare ground at a map point; 0 where the scan has none."""
    from pipeline.common.ground import height
    src = f'{int(e//SRC)*SRC}_{int(n//SRC)*SRC}'
    if not (ROOT/'data/work/scan'/f'{int(e//LEAF)*LEAF}_{int(n//LEAF)*LEAF}.npy').exists(): return 0.
    return float(height(src)(np.array([e]), np.array([n]))[0])

def intrusions(f, z, lanes, centre=0., s0=-1e9, s1=1e9):
    """Count sample points of this bridge inside the traffic envelope: |t-centre| < lanes, 0.3 to 5 m over the deck z(s)."""
    P = np.concatenate([p for m in tris for p, _ in m]); w = np.random.default_rng(1).dirichlet((1, 1, 1), 60)
    q = np.einsum('ks,nsx->nkx', w, P).reshape(-1, 3); s = (q[:, :2]-f.A)@f.d; t = (q[:, :2]-f.A)@f.n-centre
    k = (s > max(s0, 0)) & (s < min(s1, f.L)) & (np.abs(t) < lanes); s, t, h = s[k], t[k], q[k, 2]
    h = h-np.array([z(a) for a in s]); bad = (h > .3) & (h < 5)
    if bad.any(): print('  in the lanes at s', np.unique(s[bad].round(-1))[:20], 't', np.percentile(t[bad], [0, 50, 100]).round(1))
    return int(bad.sum())

def write(slug, e, n, size, replaces=()):
    """Everything added so far -> the landmark GLB (tile = the leaf holding e, n) and landmark.json."""
    tile = f'{int(e//LEAF)*LEAF}_{int(n//LEAF)*LEAF}'; te, tn = parse(tile)
    lin = lambda c: np.round(255*(((np.array(c)/255+.055)/1.055)**2.4)).astype('u1'); prims = []; mats = []
    for m, parts in enumerate(tris):
        if not parts: continue
        p = np.concatenate([p for p, _ in parts]); P = np.stack([p[..., 0]-te, p[..., 2], -(p[..., 1]-tn)], -1)
        N = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True)
        P = P.reshape(-1, 3).astype('f4'); Nn = np.round(np.repeat(N, 3, 0)*127).astype('i1')
        Cl = np.concatenate([np.tile([*lin(c), 255], (len(q)*3, 1)) for q, c in parts]).astype('u1')
        _, first, inv = np.unique(np.c_[P, Nn, Cl], axis=0, return_index=True, return_inverse=True)
        idx = inv.ravel().astype('u2' if len(first) < 65536 else 'u4')
        prims.append({'POSITION': P[first], 'NORMAL': Nn[first], 'COLOR_0': Cl[first], 'indices': idx, 'material': len(mats)}); mats.append(m)
    path = ROOT/'data/work/L2/glb'/slug/f'{slug}.glb'      # a folder of its own: others may be written at the same time
    glb(path, prims, tile, [['concrete', 'glass', 'steel', 'lamp'][m] for m in mats])
    subprocess.run(['node', str(ROOT/'viewer/tools/compress.mjs'), str(path.parent)], check=True)
    b = path.read_bytes(); k = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+k])
    for m, mat in zip(mats, j['materials']):
        rough, metal = [(.92, 0), (.15, .35), (.6, .25), (.5, 0)][m]; mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
        if m == LAMP: mat['emissiveFactor'] = [1., .66, .3]
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+k:]
    out = OUT/'landmarks'/f'{slug}.glb'; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest); path.unlink()
    nt = sum(len(p['indices']) for p in prims)//3; print(slug, nt, 'triangles,', round(out.stat().st_size/1024), 'KB', tile)
    assert nt <= 25000 and out.stat().st_size <= 300*1024, 'over the limit'
    name = {'burrard-bridge': 'Burrard Bridge', 'lions-gate-bridge': 'Lions Gate Bridge', 'granville-bridge': 'Granville Street Bridge', 'ironworkers-memorial': 'Ironworkers Memorial Second Narrows Crossing'}[slug]
    (ROOT/'landmarks'/slug/'landmark.json').write_text(json.dumps({'name': name, 'e': round(e), 'n': round(n), 'size': size, 'replaces': list(replaces)})+'\n')
    subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], cwd=ROOT, check=True)
