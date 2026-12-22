"""The trees as seen from 2 km on: one record for the trees of a 24 m square, standing where the tree nearest to their middle does (so never in the water), all tiles of a 6 km block in one file, tiles/trees_far/<block>.bin.
Made from the tree files alone:   python -m pipeline.trees.far [SRC ...]   (their blocks; every block without a name). pipeline.trees.pack calls it.
A file = 16 x u32, how many records each of the 4 x 4 tiles has (west to east, then south to north), then the records."""
import sys, os, json, numpy as np
from pipeline.common.grid import OUT, SRC, parse, lock
from pipeline.trees.read import REC, SCALE, H, RAD
from pipeline.trees.kinds import conifer
CELL, Q, BLOCK = 24, 6, 6000           # a clump's place is stored in 6 m steps
FAR = np.dtype([('x', 'u1'), ('z', 'u1'), ('y', 'u1'), ('what', 'u1')])   # what: conifer << 7 | (radius-2)/1.5 << 4 | height/4-1

def clumps(r):
    r = r[r['height']*H > 4.5]; x, z = r['x']*SCALE, r['z']*SCALE; rad = r['radius']*RAD; h = r['height']*H; w = rad*rad
    key, at = np.unique((x//CELL).astype(int)*1000+(z//CELL).astype(int), return_inverse=True); W = np.bincount(at, w); mean = lambda a: np.bincount(at, a*w)/W
    rec = np.zeros(len(key), FAR); byte = lambda a, hi=255: np.clip(np.round(a), 0, hi).astype(int)
    if not len(key): return rec
    off = np.hypot(x-mean(x)[at], z-mean(z)[at]); order = np.lexsort((off, at)); one = order[np.r_[True, np.diff(at[order]) > 0]]
    rec['x'], rec['z'], rec['y'] = byte(x[one]/Q), byte(z[one]/Q), byte(r['y'][one]*SCALE)      # y from -10 m
    # as much ground as the crowns cover, up to what one square can show; and nearly as tall as the tallest
    rec['what'] = (mean(conifer(r['kind']).astype(float)) > .5)*128 + byte((np.sqrt(W)*.95-2)/1.5, 7)*16 + byte((.5*mean(h)+.5*np.maximum.reduceat(h[np.argsort(at, kind='stable')], np.r_[0, np.cumsum(np.bincount(at))[:-1]]))/4-1, 15)
    return rec

def block(name):
    e0, n0 = parse(name); out = OUT/'trees_far'; out.mkdir(parents=True, exist_ok=True); held = lock(f'far_{name}'); got = []
    for j in range(4):
        for i in range(4):
            f = OUT/'trees'/f'{e0+i*SRC}_{n0+j*SRC}.bin'; got.append(clumps(np.fromfile(f, REC)) if f.exists() else np.zeros(0, FAR))
    n = np.array([len(g) for g in got], '<u4'); f = out/f'{name}.bin'
    if n.sum(): t = out/f'.{name}.{os.getpid()}'; t.write_bytes(n.tobytes()+b''.join(g.tobytes() for g in got)); os.replace(t, f)
    else: f.unlink(missing_ok=True)
    held = lock('far_index'); t = out/f'.index.{os.getpid()}'
    t.write_text(json.dumps(dict(q=Q, block=BLOCK, blocks=sorted(p.stem for p in out.glob('*_*.bin') if all(int(v) % BLOCK == 0 for v in p.stem.split('_')))))); os.replace(t, out/'index.json')
    return int(n.sum())
of = lambda src: '_'.join(str(v//BLOCK*BLOCK) for v in parse(src))

if __name__ == '__main__':
    names = sorted({of(s) for s in sys.argv[1:] or [p.stem for p in (OUT/'trees').glob('*_*.bin')]}); n = [block(b) for b in names]
    print(len(names), 'blocks', sum(n), 'clumps', sum(n)*4//1024, 'KB')
