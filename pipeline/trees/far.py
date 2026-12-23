"""The trees as seen from 2 km on: one record for the trees of a 24 m square, standing where the tree nearest to their middle does (so never in the water), all tiles of a 6 km block in one file, tiles/trees_far/<block>.bin.
Made from the tree files and the drawn ground:   python -m pipeline.trees.far [SRC ...]   (their blocks; every block without a name). pipeline.trees.pack calls it.
A file = 16 x u32, one for each of the 4 x 4 tiles (west to east, then south to north), then the records. The u32: how many records, 1 << 15 = nothing but these stands there, so they show from close by too
(outside the region: pipeline.backdrop.clumps), lowest height / 10 m << 16, metres a step of `y` - 1 << 24."""
import sys, os, json, numpy as np
from pipeline.common.grid import OUT, ORIGIN, SRC, WORK, parse, lock
from pipeline.common.ground import PAD, padded
from pipeline.trees.read import REC, SCALE, H, RAD
from pipeline.trees.kinds import conifer
from scipy.ndimage import map_coordinates
CELL, Q, BLOCK = 24, 6, 6000           # a clump's place is stored in 6 m steps
OUTSIDE = WORK/'D8/clumps'              # one file a tile outside the region: its u32, its records
FAR = np.dtype([('x', 'u1'), ('z', 'u1'), ('y', 'u1'), ('what', 'u1')])   # what: conifer << 7 | (radius-2)/1.5 << 4 | height/4-1
byte = lambda a, hi=255: np.clip(np.round(a), 0, hi).astype(int)

def shaken(rec, src):
    """Where the viewer draws the records: it shakes them off the 6 m steps (groves() in viewer/src/layers-lib/trees/data.ts), and on a slope that counts."""
    e0, n0 = parse(src); M = 0xffffffff; i = np.arange(1, len(rec)+1, dtype=np.uint64); a = (i*73856093 & M) ^ ((e0-ORIGIN[0] & M)*19349663 & M) ^ (ORIGIN[1]-n0-SRC & M)
    a ^= a >> np.uint64(16); a = a*0x7feb352d & M; a ^= a >> np.uint64(15); a = a*0x846ca68b & M; a ^= a >> np.uint64(16)
    return [np.clip(rec[k]*float(Q)+(a >> np.uint64(s) & np.uint64(255))/255*5-2.5, 0, SRC-.1) for k, s in (('x', 0), ('z', 8))]
def pack(rec, src, ground, alone=False):
    """Fills in the heights, from ground(x, z) in the tile (z counted from its north edge) -> the u32 of the tile, its records."""
    if not len(rec): return 0, rec
    y = np.maximum(ground(*shaken(rec, src))+10, 0); base = int(min(y.min()//10, 255)); step = int(max(np.ceil((y.max()-base*10)/255), 1))
    rec['y'] = byte((y-base*10)/step); return len(rec) | alone << 15 | base << 16 | step-1 << 24, rec

def clumps(src):
    f, out = OUT/'trees'/f'{src}.bin', OUTSIDE/f'{src}.bin'
    if not f.exists() and out.exists(): b = out.read_bytes(); return int.from_bytes(b[:4], 'little'), np.frombuffer(b, FAR, offset=4)
    r = np.fromfile(f, REC) if f.exists() else np.zeros(0, REC)
    r = r[r['height']*H > 4.5]; x, z = r['x']*SCALE, r['z']*SCALE; rad = r['radius']*RAD; h = r['height']*H; w = rad*rad
    key, at = np.unique((x//CELL).astype(int)*1000+(z//CELL).astype(int), return_inverse=True); W = np.bincount(at, w); mean = lambda a: np.bincount(at, a*w)/W
    rec = np.zeros(len(key), FAR)
    if not len(key): return 0, rec
    off = np.hypot(x-mean(x)[at], z-mean(z)[at]); order = np.lexsort((off, at)); one = order[np.r_[True, np.diff(at[order]) > 0]]
    rec['x'], rec['z'] = byte(x[one]/Q), byte(z[one]/Q)
    # as much ground as the crowns cover, up to what one square can show; and nearly as tall as the tallest
    rec['what'] = (mean(conifer(r['kind']).astype(float)) > .5)*128 + byte((np.sqrt(W)*.95-2)/1.5, 7)*16 + byte((.5*mean(h)+.5*np.maximum.reduceat(h[np.argsort(at, kind='stable')], np.r_[0, np.cumsum(np.bincount(at))[:-1]]))/4-1, 15)
    g = padded(src); return pack(rec, src, lambda x, z: map_coordinates(g, [SRC-z+PAD, x+PAD], order=1, mode='nearest'))

def block(name, out=OUT/'trees_far'):
    e0, n0 = parse(name); out.mkdir(parents=True, exist_ok=True); held = lock(f'far_{name}'); got = []
    for j in range(4):
        for i in range(4):
            t = f'{e0+i*SRC}_{n0+j*SRC}'; got.append(clumps(t))
    f = out/f'{name}.bin'; n = sum(len(r) for _, r in got)
    if n: t = out/f'.{name}.{os.getpid()}'; t.write_bytes(np.array([h for h, _ in got], '<u4').tobytes()+b''.join(r.tobytes() for _, r in got)); os.replace(t, f)
    else: f.unlink(missing_ok=True)
    held = lock('far_index'); t = out/f'.index.{os.getpid()}'
    t.write_text(json.dumps(dict(q=Q, block=BLOCK, blocks=sorted(p.stem for p in out.glob('*_*.bin') if all(int(v) % BLOCK == 0 for v in p.stem.split('_')))))); os.replace(t, out/'index.json')
    return n
of = lambda src: '_'.join(str(v//BLOCK*BLOCK) for v in parse(src))

if __name__ == '__main__':
    names = sorted({of(s) for s in sys.argv[1:] or [p.stem for d in (OUT/'trees', OUTSIDE) for p in d.glob('*_*.bin')]}); n = [block(b) for b in names]
    print(len(names), 'blocks', sum(n), 'clumps', sum(n)*4//1024, 'KB')
