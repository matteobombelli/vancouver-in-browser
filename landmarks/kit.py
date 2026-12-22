"""Small mesh kit shared by olympic-cauldron, bc-place, science-world and rogers-arena.
Everything is modelled in map coordinates: (east, north, height) metres. write() turns it into the viewer's GLB."""
import json, pathlib, shutil, struct, subprocess, sys, numpy as np, shapely
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, parse
from pipeline.common import tiles

class Mesh:
    def __init__(s, *materials):
        """materials: (name, roughness, metalness, emissive rgb or None)"""
        s.mat = materials; s.name = [m[0] for m in materials]; s.T = [[] for _ in materials]
    def tri(s, a, b, c, col, m=0, out=None):
        """out: a direction the face must look towards; without it, counter-clockwise from outside."""
        a, b, c = (np.asarray(p, float) for p in (a, b, c)); f = np.cross(b-a, c-a); l = np.linalg.norm(f)
        if l < 1e-7: return
        if out is not None and np.dot(f, out) < 0: b, c, f = c, b, -f
        s.T[s.name.index(m) if isinstance(m, str) else m].append((a, b, c, f/l, col))
    def quad(s, a, b, c, d, col, m=0, out=None): s.tri(a, b, c, col, m, out); s.tri(a, c, d, col, m, out)
    def tube(s, a, b, r0, r1, col, m=0, sides=4, cap=False):
        a, b = np.asarray(a, float), np.asarray(b, float); w = b-a; l = np.linalg.norm(w)
        if l < 1e-3: return
        w /= l; x = np.cross(w, (0, 0, 1) if abs(w[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x)
        D = [np.cos(q)*x+np.sin(q)*y for q in (np.arange(sides)+.5)*2*np.pi/sides]
        for p, q in zip(D, D[1:]+D[:1]):
            o = p+q; s.quad(a+p*r0, a+q*r0, b+q*r1, b+p*r1, col, m, o)
            if cap: s.tri(b, b+p*r1, b+q*r1, col, m, w)
    def cap(s, poly, h, col, m=0):
        for p in shapely.get_parts(poly):
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
                s.tri(*[(x, y, h) for x, y in t.exterior.coords[:3]], col, m, (0, 0, 1))
    def write(s, slug, tile):
        e0, n0 = parse(tile); lin = lambda c: np.round(255*(np.asarray(c)/255.)**2.2)
        prims, names, mats = [], [], []
        for (name, rough, metal, emit), T in zip(s.mat, s.T):
            if not T: continue
            P = np.array([t[:3] for t in T]).reshape(-1, 3); P = np.c_[P[:, 0]-e0, P[:, 2], n0-P[:, 1]]
            Nn = np.repeat(np.array([t[3] for t in T]), 3, 0); Nn = np.c_[Nn[:, 0], Nn[:, 2], -Nn[:, 1]]
            Cl = lin(np.repeat(np.array([t[4] for t in T]), 3, 0))
            u, I = np.unique(np.c_[P.round(3), np.round(Nn*127), Cl], axis=0, return_inverse=True)
            prims.append({'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': np.c_[u[:, 6:], np.full(len(u), 255)].astype('u1'),
                          'indices': I.ravel().astype('u4' if len(u) > 65535 else 'u2'), 'material': len(names)})
            names.append(name); mats.append((rough, metal, emit))
        tmp = ROOT/'data/work/L1/glb'/slug; shutil.rmtree(tmp, ignore_errors=True)
        tiles.glb(tmp/f'{slug}.glb', prims, tile, names); tiles.compress(tmp)
        b = (tmp/f'{slug}.glb').read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])     # glb() has no roughness or emission
        for mat, (rough, metal, emit) in zip(j['materials'], mats):
            mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
            if emit: mat['emissiveFactor'] = list(emit)
        js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
        out = OUT/'landmarks'/f'{slug}.glb'; out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)
        shutil.rmtree(tmp)
        print(slug, sum(len(p['indices']) for p in prims)//3, 'triangles,', round(out.stat().st_size/1024), 'KB')
        subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], check=True, cwd=ROOT)
