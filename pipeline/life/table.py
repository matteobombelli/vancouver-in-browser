"""Named arrays in one small file, for what moves: write(layer, src, arrays, note) -> tiles/<layer>/SRC.bin, listed in tiles/<layer>/index.json with its note (small JSON). read(layer, src) -> the same dict.
File: 'LIFE', length of the header (u4), header as JSON {name: [type, items a row, byte offset, rows, how it is stored]} padded to 8, then the arrays, each starting at a multiple of 8. The viewer half is viewer/src/layers-lib/life/table.ts.
Types: i1 u1 i2 u2 i4 u4 f4. Use the smallest that holds the values. An array may be flat (n,) or have k columns (n, k).
How: 0 or left out = as it is. 1 = differences from the row before (they wrap round; whole numbers only). 2 = the bytes apart: the first byte of every row, then the second of every row ..., so that like stands beside like.
3 = differences, folded so that small ones are small numbers whatever their sign (0, -1, 1, -2, 2 ... -> 0, 1, 2, 3, 4 ...), then the bytes apart. Each array takes the way that zips smallest; both readers undo it, nobody else need know."""
import json, zlib, numpy as np
from pipeline.common import parts
from pipeline.common.grid import OUT
TYPES = ('i1', 'u1', 'i2', 'u2', 'i4', 'u4', 'f4')
def shortest(a):
    """-> size zipped, how, bytes, of the best way to store an array"""
    apart = lambda v: np.frombuffer(v.tobytes(), 'u1').reshape(len(v), -1).T.tobytes(); out = [(0, a.tobytes())]
    if len(a) > 1:
        out.append((2, apart(a)))
        if a.dtype.kind != 'f': d = a.copy(); d[1:] = a[1:]-a[:-1]; i = d.view(f'<i{a.itemsize}'); out += [(1, d.tobytes()), (3, apart((i << 1) ^ (i >> 8*a.itemsize-1)))]
    return min((len(zlib.compress(b, 6)), how, b) for how, b in out)
def write(layer, src, arrays, note=None, head=None):
    if not arrays: return parts.publish(layer, src, b'', head or {})
    meta, body, at = {}, [], 0
    for k, a in arrays.items():
        a = np.ascontiguousarray(a); t = a.dtype.str[1:]; assert t in TYPES and a.ndim in (1, 2), (k, a.dtype, a.shape); a = a.astype('<'+t); wide = a.shape[1] if a.ndim == 2 else 1; _, how, b = shortest(a); meta[k] = [t, wide, at, len(a)]+[how]*(how > 0); b += bytes(-len(b) % 8); body.append(b); at += len(b)
    h = json.dumps(meta, separators=(',', ':')).encode(); h += b' '*(-len(h) % 8)
    return parts.publish(layer, src, b'LIFE'+np.uint32(len(h)).tobytes()+h+b''.join(body), head or {}, note)
def read(layer, src):
    f = OUT/layer/f'{src}.bin'
    if not f.exists(): return {}
    b = f.read_bytes(); assert b[:4] == b'LIFE'; n = int(np.frombuffer(b, '<u4', 1, 4)[0]); out = {}
    for k, (t, w, at, rows, *how) in json.loads(b[8:8+n]).items():
        a = np.frombuffer(b, '<'+t, w*rows, 8+n+at); how = sum(how)
        if how & 2: a = np.frombuffer(np.frombuffer(a.tobytes(), 'u1').reshape(-1, rows).T.tobytes(), a.dtype)
        if how == 3: u = a.view(f'<u{a.itemsize}'); a = ((u >> 1) ^ (0-(u & 1))).view(a.dtype)
        a = a.reshape(rows, w); a = np.cumsum(a, 0, dtype=a.dtype) if how & 1 else a; out[k] = a if w > 1 else a[:, 0]
    return out
