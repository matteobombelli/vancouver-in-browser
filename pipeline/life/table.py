"""Named arrays in one small file, for what moves: write(layer, src, arrays, note) -> tiles/<layer>/SRC.bin, listed in tiles/<layer>/index.json with its note (small JSON). read(layer, src) -> the same dict.
File: 'LIFE', length of the header (u4), header as JSON {name: [type, items a row, byte offset, rows, 1 if stored as differences]} padded to 8, then the arrays, each starting at a multiple of 8. The viewer half is viewer/src/layers-lib/life/table.ts.
Types: i1 u1 i2 u2 i4 u4 f4. Use the smallest that holds the values. An array may be flat (n,) or have k columns (n, k).
Whole numbers are stored as differences from the row before (they wrap round) wherever that zips smaller; both readers undo it, nobody else need know."""
import json, zlib, numpy as np
from pipeline.common import parts
from pipeline.common.grid import OUT
TYPES = ('i1', 'u1', 'i2', 'u2', 'i4', 'u4', 'f4')
def zipped(a): return len(zlib.compress(a.tobytes(), 6))
def write(layer, src, arrays, note=None, head=None):
    if not arrays: return parts.publish(layer, src, b'', head or {})
    meta, body, at = {}, [], 0
    for k, a in arrays.items():
        a = np.ascontiguousarray(a); t = a.dtype.str[1:]; assert t in TYPES and a.ndim in (1, 2), (k, a.dtype, a.shape); a = a.astype('<'+t); wide = a.shape[1] if a.ndim == 2 else 1; meta[k] = [t, wide, at, len(a)]
        if t != 'f4' and len(a) > 1:
            d = a.copy(); d[1:] = a[1:]-a[:-1]
            if zipped(d) < zipped(a): a = d; meta[k].append(1)
        b = a.tobytes(); b += bytes(-len(b) % 8); body.append(b); at += len(b)
    h = json.dumps(meta, separators=(',', ':')).encode(); h += b' '*(-len(h) % 8)
    return parts.publish(layer, src, b'LIFE'+np.uint32(len(h)).tobytes()+h+b''.join(body), head or {}, note)
def read(layer, src):
    f = OUT/layer/f'{src}.bin'
    if not f.exists(): return {}
    b = f.read_bytes(); assert b[:4] == b'LIFE'; n = int(np.frombuffer(b, '<u4', 1, 4)[0]); out = {}
    for k, (t, w, at, rows, *d) in json.loads(b[8:8+n]).items(): a = np.frombuffer(b, '<'+t, w*rows, 8+n+at).reshape(rows, w); a = np.cumsum(a, 0, dtype=a.dtype) if d else a; out[k] = a if w > 1 else a[:, 0]
    return out
