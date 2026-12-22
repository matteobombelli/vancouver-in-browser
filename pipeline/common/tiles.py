"""Write GLB files and 3D Tiles tilesets. Geometry goes in tile-local world axes (x east, y up, z south)."""
import json, struct, subprocess, numpy as np
from .grid import ROOT, corner
CT = {'f4': 5126, 'u4': 5125, 'u2': 5123, 'u1': 5121, 'i1': 5120, 'i2': 5122}
def glb(path, prims, name, material_names=None):
    """name: tile whose SW corner is the local origin. prims: list of dicts {attr: array, 'indices': array, 'material': int}. Integer colour/normal attributes are normalised."""
    buf, views, acc, out = bytearray(), [], [], []
    def add(a, target, norm=False, mm=False):
        a = np.ascontiguousarray(a); w = 1 if a.ndim == 1 else a.shape[1]; pad = -(a.itemsize*w) % 4 if target == 34962 else 0
        if pad: a = np.pad(a.reshape(len(a), w), ((0, 0), (0, pad//a.itemsize)))
        while len(buf) % 4: buf.append(0)
        v = {'buffer': 0, 'byteOffset': len(buf), 'byteLength': a.nbytes, 'target': target}
        if target == 34962: v['byteStride'] = a.itemsize*(w+pad//a.itemsize)
        views.append(v); buf.extend(a.tobytes())
        c = {'bufferView': len(views)-1, 'componentType': CT[a.dtype.str[1:]], 'count': len(a), 'type': {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4'}[w]}
        if norm: c['normalized'] = True
        if mm: c['min'], c['max'] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(c); return len(acc)-1
    nm = 1
    for p in prims:
        at = {k: add(v, 34962, norm=k in ('NORMAL', 'COLOR_0') and v.dtype.kind in 'iu', mm=k == 'POSITION') for k, v in p.items() if k not in ('indices', 'material')}
        m = p.get('material', 0); nm = max(nm, m+1); out.append({'attributes': at, 'indices': add(p['indices'], 34963), 'material': m})
    names = material_names or [f'm{i}' for i in range(nm)]
    j = {'asset': {'version': '2.0', 'generator': 'vancouver'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'translation': list(corner(name))}], 'meshes': [{'primitives': out}],
         'materials': [{'name': n, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 1}} for n in names], 'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': acc}
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); buf.extend(b'\0'*(-len(buf) % 4))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack('<III', 0x46546C67, 2, 12+8+len(js)+8+len(buf))+struct.pack('<II', len(js), 0x4E4F534A)+js+struct.pack('<II', len(buf), 0x004E4942)+bytes(buf))
def compress(directory):
    """Meshopt-compress every .glb under a directory, in place."""
    subprocess.run(['node', str(ROOT/'viewer/tools/compress.mjs'), str(directory)], check=True)
def box(lo, hi):
    c, h = (np.add(lo, hi)/2).tolist(), (np.subtract(hi, lo)/2).tolist(); return {'box': [*c, h[0], 0, 0, 0, h[1], 0, 0, 0, h[2]]}
def node(lo, hi, error, uri=None, children=(), refine='REPLACE'):
    """lo/hi are WORLD coordinates (min, max). error = metres of detail lost if drawing stops here."""
    t = {'boundingVolume': box(lo, hi), 'geometricError': error, 'refine': refine}
    if uri: t['content'] = {'uri': uri}
    if children: t['children'] = list(children)
    return t
def tileset(path, root):
    path.write_text(json.dumps({'asset': {'version': '1.1', 'gltfUpAxis': 'Z'}, 'geometricError': root['geometricError']*2, 'root': root}, separators=(',', ':')))
