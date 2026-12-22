"""Building faces -> GLBs. LOD0 = lod2.2 roofs per 500 m leaf, LOD1 = lod1.2 blocks per 1500 m source tile. Run by build.py."""
import numpy as np
from pipeline.common.grid import OUT, LEAF, parse, leaves, corner, world
from pipeline.common import tiles
def mesh(items, name):
    e0, n0 = parse(name); P, N, U, C, F, I, k = [], [], [], [], [], [], 0
    for x, lod in items:
        base, bid, faces = x['ground'], x['bid'], x['lod'][lod]; rng = np.random.default_rng(bid); wall = (np.array([205, 200, 190])*rng.uniform(.6, 1.1)).clip(0, 255); roof = np.array([130, 130, 128])*rng.uniform(.6, 1.2)
        style = x['style']; kind = fh = 0                  # random grey only for a building with no style row
        if style is not None: wall, roof, kind, fh = style.wall_rgb, style.roof_rgb, style.style, min(round(float(style.floor_height)/.025), 255)
        for w, p, t, n in faces:
            q = p.copy()
            if w: q[q[:, 2] < base+.05, 2] -= 3  # sink wall feet so nothing floats on a slope
            tan = np.array([-n[1], n[0]]); tan = tan/(np.linalg.norm(tan) or 1)
            P.append(np.c_[q[:, 0]-e0, q[:, 2], -(q[:, 1]-n0)]); N.append(np.tile([n[0], n[2], -n[1]], (len(p), 1)))
            U.append(np.c_[(p[:, :2]-p[0, :2])@tan, q[:, 2]-base] if w else p[:, :2]-[e0, n0]); C.append(np.tile([*(wall if w else roof), 255], (len(p), 1))); F.append(np.tile([w, kind, bid % 251, fh], (len(p), 1))); I.append(t+k); k += len(p)
    if not P: return None
    return {'POSITION': np.concatenate(P).astype('f4'), 'NORMAL': (np.concatenate(N)*127).round().astype('i1'), 'TEXCOORD_0': np.concatenate(U).astype('f4'), 'COLOR_0': np.concatenate(C).astype('u1'), '_FACADE': np.concatenate(F).astype('u1'), 'indices': np.concatenate(I).astype('u4').ravel()}
def span(m, name): o = np.array(corner(name)); return m['POSITION'].min(0)+o, m['POSITION'].max(0)+o
def run(src, buildings, centres):
    """buildings: dicts from reconstruct.py. centres: bid -> footprint centroid, which picks the leaf."""
    out = OUT/'buildings'; e0, n0 = parse(src); kids = []; L = {n: [] for n in leaves(src)}
    for x in buildings:
        c = centres[x['bid']]; L[f'{e0+min(int((c.x-e0)//LEAF), 2)*LEAF}_{n0+min(int((c.y-n0)//LEAF), 2)*LEAF}'].append((x, '2.2'))
    tris = 0
    for n, items in L.items():
        if (m := mesh(items, n)) is None: continue
        tiles.glb(out/'0'/f'{n}.glb', [m], n); kids.append(tiles.node(*span(m, n), 0, f'0/{n}.glb')); tris += len(m['indices'])//3
    m = mesh([(x, '1.2') for x in buildings], src); tiles.glb(out/'1'/f'{src}.glb', [m], src); lo, hi = span(m, src)
    lo = np.min([lo]+[np.subtract(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0); hi = np.max([hi]+[np.add(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0)
    print(src, 'lod0 tris', tris, 'lod1 tris', len(m['indices'])//3)
    # 22 m keeps the real roofs out to about 2.5 km (800 px high window, 6 px target): the plain blocks look wrong long before that, and full detail is only ~90k triangles downtown
    return tiles.node(lo, hi, 22, f'1/{src}.glb', kids)
