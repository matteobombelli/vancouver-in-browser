"""Write GLB files and 3D Tiles tilesets. Geometry goes in tile-local world axes (x east, y up, z south)."""
import json, struct, subprocess, numpy as np
from .grid import ROOT, corner
CT = {'f4': 5126, 'u4': 5125, 'u2': 5123, 'u1': 5121, 'i1': 5120, 'i2': 5122}
def glb(path, prims, name, material_names=None, extras=None):
    """name: tile whose SW corner is the local origin. prims: list of dicts {attr: array, 'indices': array, 'material': int}. Integer colour/normal attributes are normalised. extras: small JSON the viewer finds in mesh.userData."""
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
    j = {'asset': {'version': '2.0', 'generator': 'vancouver'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'translation': list(corner(name)), **({'extras': extras} if extras else {})}], 'meshes': [{'primitives': out}],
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
def near(n, size=None):
    """`n`, but only drawn while something `size` metres across (default: its own width) is more than about 18 pixels wide."""
    c = np.array(n['boundingVolume']['box']); h = c[[3, 7, 11]]; return node(c[:3]-h, c[:3]+h, (size or 2*float(np.hypot(h[0], h[2])))/3, None, [n], 'ADD')
def within(n, metres):
    """`n`, but only loaded and drawn within this distance of the camera (core/tileset.ts turns 1 m of error into 130 m)."""
    c = np.array(n['boundingVolume']['box']); h = c[[3, 7, 11]]; return node(c[:3]-h, c[:3]+h, metres/130, None, [n], 'ADD')
def tileset(root):
    def short(n): b = n['boundingVolume']['box']; return {**n, 'boundingVolume': {'box': [round(v+(.05 if i in (3, 7, 11) else 0), 1) if v else 0 for i, v in enumerate(b)]}, 'geometricError': round(n['geometricError'], 2), **({'children': [short(c) for c in n['children']]} if n.get('children') else {})}      # centimetres in a box only make the list twice as long
    return json.dumps({'asset': {'version': '1.1', 'gltfUpAxis': 'Z'}, 'geometricError': root['geometricError']*2, 'root': short(root)}, separators=(',', ':'))
BLOCK, FAR = 6000, {'terrain': 46}     # layers with one merged, coarser mesh per 6 km block, OUT/<layer>/3/<the block's SW corner>.glb, and the metres of detail lost by drawing it (46 = used beyond 6 km). After writing one, call join(layer).
REACH = {'bridges': 20000}             # metres from which nothing of a layer is drawn, whatever its tiles say: a road deck is under a pixel wide there
def publish(layer, src, build):
    """build(tmp) writes this source tile's GLBs under tmp (same sub-folders as before: 0/E_N.glb ...) and returns its node, or None if there is nothing.
    They are compressed aside, moved into place, files of this tile that no longer exist are removed, and the layer's tileset.json is joined again."""
    import os, shutil
    from .grid import OUT, WORK, leaves
    tmp = WORK/'tmp'/f'{layer}_{src}_{os.getpid()}'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True); out = OUT/layer; out.mkdir(parents=True, exist_ok=True)
    n = build(tmp); files = [f.relative_to(tmp) for f in tmp.rglob('*.*')]
    if any(f.suffix == '.glb' for f in files): compress(tmp)
    for d in {f.parent for f in out.rglob('*.glb')}-({out/'3'} if layer in FAR else set()):      # a block's file may bear the name of the source tile in its corner
        for f in d.glob('*.glb'):
            if (f.stem == src or f.stem in leaves(src)) and f.relative_to(out) not in files: f.unlink()
    for f in out.glob('*/*.bin'):
        if (f.stem == src or f.stem in leaves(src)) and f.relative_to(out) not in files and f.parent.name not in ('far', 'dir'): f.unlink()
    for f in files: (out/f).parent.mkdir(parents=True, exist_ok=True); os.replace(tmp/f, out/f)
    shutil.rmtree(tmp); d = WORK/'nodes'/layer; d.mkdir(parents=True, exist_ok=True); p = d/f'{src}.json'
    if n is None: p.unlink(missing_ok=True)
    else: q = p.with_suffix(f'.{os.getpid()}'); q.write_text(json.dumps(n)); os.replace(q, p)
    join(layer); return sum((out/f).stat().st_size for f in files)
def join(layer):
    """All of a layer's nodes -> its lists. tileset.json names one list per 6 km block, block_<SW corner>.json, with the box and the longest range of what is in it; the viewer fetches a block's list when the camera comes that near (core/tileset.ts).
    A layer in FAR keeps everything in tileset.json: its coarsest shapes are drawn at any distance."""
    from .grid import OUT, WORK, lock
    held = lock(f'join_{layer}')      # noqa: kept until return, so two tiles finishing together both get in
    if layer == 'buildings': from pipeline.buildings.pack import skyline; skyline(OUT/layer, BLOCK)
    lists(layer, WORK/'nodes'/layer, OUT/layer)
def lists(layer, nodes, out):
    import os
    from .grid import parse
    G = {}
    for p in sorted(nodes.glob('*.json')): e, n = parse(p.stem); G.setdefault(f'{e//BLOCK*BLOCK}_{n//BLOCK*BLOCK}', []).append(json.loads(p.read_text()))
    if not G: return
    def put(f, text):      # whole or not at all, and only if it differs: others read it at this moment, and publish.mjs goes by its time
        if not f.exists() or f.read_text() != text: t = f.with_name(f'.{f.name}.{os.getpid()}'); t.write_text(text); os.replace(t, f)
    def over(ns): b = np.array([n['boundingVolume']['box'] for n in ns]); c, h = b[:, :3], b[:, [3, 7, 11]]; return (c-h).min(0), (c+h).max(0)
    def reach(n): return 1000 if n.get('content') else min(n['geometricError'], max(map(reach, n.get('children', ())), default=0))
    def block(name, ns):
        f = f'3/{name}.glb'
        if layer in FAR: return node(*over(ns), FAR[layer], f, ns) if (out/f).exists() else node(*over(ns), 1000, None, ns, 'ADD')
        far = min(max(map(reach, ns)), REACH.get(layer, 1e9)/130); put(out/f'block_{name}.json', tileset(node(*over(ns), far, None, ns, 'ADD'))); return node(*over(ns), far, f'block_{name}.json', refine='ADD')
    groups = [block(*g) for g in G.items()]; put(out/'tileset.json', tileset(node(*over(groups), 1000, None, groups, 'ADD')))
    for f in out.glob('block_*.json'):
        if f.stem[6:] not in G or layer in FAR: f.unlink()
