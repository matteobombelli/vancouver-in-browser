"""roofer CityJSONSeq -> building GLBs. LOD0 = lod2.2 roofs per 500 m leaf, LOD1 = lod1.2 blocks per 1500 m source tile.
usage: python -m pipeline.buildings.pack SRC"""
import sys, json, numpy as np
from mapbox_earcut import triangulate_float64
from pipeline.common.grid import WORK, OUT, SRC, LEAF, parse, leaves, corner, world
from pipeline.common import tiles
def tri(rings):
    p = np.concatenate(rings); r = rings[0]; n = np.cross(r, np.roll(r, -1, 0)).sum(0); l = np.linalg.norm(n)
    if l < 1e-6: return None
    n /= l; a = int(np.argmax(abs(n))); q = np.delete(p, a, 1); t = triangulate_float64(q, np.cumsum([len(x) for x in rings]).astype('uint32')).reshape(-1, 3)
    if len(t) == 0: return None
    if np.dot(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]).sum(0), n) < 0: t = t[:, ::-1]
    return p, t, n
def buildings(path, lod):
    head = None
    for line in open(path):
        d = json.loads(line)
        if head is None: head = d['transform']; continue
        s = d.get('transform', head); V = np.array(d['vertices'], float).reshape(-1, 3)*s['scale']+s['translate']; at = {}; faces = []
        for o in d['CityObjects'].values():
            at |= o.get('attributes', {})
            for g in o.get('geometry', []):
                if g['lod'] != lod: continue
                for f, sv in zip(g['boundaries'][0], g['semantics']['values'][0]):
                    ty = g['semantics']['surfaces'][sv]['type']
                    if ty != 'GroundSurface' and (r := tri([V[x] for x in f])): faces.append((ty == 'WallSurface', *r))
        if faces: yield at, faces
def mesh(items, name):
    e0, n0 = parse(name); P, N, U, C, F, I, k = [], [], [], [], [], [], 0
    for at, faces in items:
        base = at['rf_h_ground']; rng = np.random.default_rng(at['bid']); wall = (np.array([205, 200, 190])*rng.uniform(.6, 1.1)).clip(0, 255); roof = np.array([130, 130, 128])*rng.uniform(.6, 1.2)
        for w, p, t, n in faces:
            q = p.copy()
            if w: q[q[:, 2] < base+.05, 2] -= 3  # sink wall feet so nothing floats on a slope
            tan = np.array([-n[1], n[0]]); tan = tan/(np.linalg.norm(tan) or 1)
            P.append(np.c_[q[:, 0]-e0, q[:, 2], -(q[:, 1]-n0)]); N.append(np.tile([n[0], n[2], -n[1]], (len(p), 1)))
            U.append(np.c_[(p[:, :2]-p[0, :2])@tan, q[:, 2]-base] if w else p[:, :2]-[e0, n0]); C.append(np.tile([*(wall if w else roof), 255], (len(p), 1))); F.append(np.tile([w, 0, at['bid'] % 251, 0], (len(p), 1))); I.append(t+k); k += len(p)
    if not P: return None
    return {'POSITION': np.concatenate(P).astype('f4'), 'NORMAL': (np.concatenate(N)*127).round().astype('i1'), 'TEXCOORD_0': np.concatenate(U).astype('f4'), 'COLOR_0': np.concatenate(C).astype('u1'), '_FACADE': np.concatenate(F).astype('u1'), 'indices': np.concatenate(I).astype('u4').ravel()}
def span(m, name): o = np.array(corner(name)); return m['POSITION'].min(0)+o, m['POSITION'].max(0)+o
def run(src, path):
    out = OUT/'buildings'; e0, n0 = parse(src); kids = []; L = {n: [] for n in leaves(src)}
    for at, f in buildings(path, '2.2'):
        c = np.concatenate([x[1] for x in f]).mean(0); n = f'{e0+int((c[0]-e0)//LEAF)*LEAF}_{n0+int((c[1]-n0)//LEAF)*LEAF}'
        if n in L: L[n].append((at, f))
    tris = 0
    for n, items in L.items():
        if (m := mesh(items, n)) is None: continue
        tiles.glb(out/'0'/f'{n}.glb', [m], n); kids.append(tiles.node(*span(m, n), 0, f'0/{n}.glb')); tris += len(m['indices'])//3
    m = mesh(buildings(path, '1.2'), src); tiles.glb(out/'1'/f'{src}.glb', [m], src); lo, hi = span(m, src)
    lo = np.min([lo]+[np.subtract(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0); hi = np.max([hi]+[np.add(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0)
    print(src, 'lod0 tris', tris, 'lod1 tris', len(m['indices'])//3)
    return tiles.node(lo, hi, 4, f'1/{src}.glb', kids)
if __name__ == '__main__':
    src = sys.argv[1]; r = run(src, WORK/'slice/rf_lo'/f'{src}.city.jsonl'); tiles.tileset(OUT/'buildings/tileset.json', r); tiles.compress(OUT/'buildings')
