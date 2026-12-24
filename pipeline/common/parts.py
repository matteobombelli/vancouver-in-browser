"""Point layers (cars, poles, covers ...): one <SRC>.bin of fixed-size records per source tile, one index.json that says how to read them.
The viewer half is viewer/src/core/parts.ts, which fetches the tiles near the camera only."""
import json, os, numpy as np
from .grid import OUT, WORK, parse, lock, ORIGIN, SRC
def put(f, text): t = f.with_name(f'.{f.name}.{os.getpid()}'); t.write_text(text); os.replace(t, f)      # whole or not at all: other tiles read these files at the same time
def publish(layer, src, rec, head, tile=None):
    """rec: structured array (or bytes). head: the same for every tile (units, scale, kinds ...). tile: what only this tile needs (small JSON), e.g. sign names."""
    out = OUT/layer; out.mkdir(parents=True, exist_ok=True); meta = WORK/'parts'/layer; meta.mkdir(parents=True, exist_ok=True)
    if rec is None: put(meta/f'{src}.json', json.dumps(tile)); put(meta/'head', json.dumps(head)); return join(layer)      # notes only, no records
    b = rec if isinstance(rec, bytes) else rec.tobytes()
    if hasattr(rec, 'dtype') and rec.dtype.names: head = {'stride': rec.itemsize, 'fields': [[k, rec.dtype[k].str, rec.dtype.fields[k][1]] for k in rec.dtype.names], **head}
    if b: t = out/f'.{src}.{os.getpid()}'; t.write_bytes(b); os.replace(t, out/f'{src}.bin')
    else: (out/f'{src}.bin').unlink(missing_ok=True)
    m = meta/f'{src}.json'
    if b: put(m, json.dumps(tile or {}))
    else: m.unlink(missing_ok=True)
    if 'fields' in head or not (meta/'head').exists() or 'fields' not in json.loads((meta/'head').read_text()): put(meta/'head', json.dumps(head))      # a tile without a record (open water) does not know the fields
    join(layer); return len(b)
def join(layer):
    held = lock(f'join_{layer}'); meta = WORK/'parts'/layer; t = OUT/layer/f'.index.{os.getpid()}'
    t.write_text(json.dumps({**json.loads((meta/'head').read_text()), 'tiles': {f.stem: json.loads(f.read_text()) for f in sorted(meta.glob('*.json'))}}, separators=(',', ':'))); os.replace(t, OUT/layer/'index.json')
def corner(src):
    """Where a tile's own coordinates start in the world: x of its west edge, height -10, z of its NORTH edge. Store offsets from here in few bytes."""
    e, n = parse(src); return e-ORIGIN[0], -10, ORIGIN[1]-n-SRC
def up(y):
    """Heights are 16 bits of centimetres from -10 m, so they end at 645 m. A tile with something higher takes this many whole metres off all of them, and says so in its own note as `up` (raised); for all others it is 0."""
    y = np.asarray(y, float); k = max(int(y.min())-5, 0) if len(y) and y.max() > 640 else 0; assert not len(y) or y.max()-k < 645, f'heights from {y.min():.0f} to {y.max():.0f} m do not fit'; return k
def raised(k): return {'up': k} if k else {}
def lift(h, src): return h['tiles'].get(src, {}).get('up', 0)
def read(layer, src):
    """-> (records, index.json), for checks and for steps that build on another layer."""
    h = json.loads((OUT/layer/'index.json').read_text()); f = OUT/layer/f'{src}.bin'
    dt = np.dtype({'names': [a[0] for a in h['fields']], 'formats': [a[1] for a in h['fields']], 'offsets': [a[2] for a in h['fields']], 'itemsize': h['stride']})
    return np.fromfile(f, dt) if f.exists() else np.zeros(0, dt), h
