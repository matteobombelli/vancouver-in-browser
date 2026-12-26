"""Takes away the few parked cars that stand where others have to drive through (about one in a hundred ways into a back lane leads through one): python -m pipeline.cars.clear SRC [SRC ...] [--dry]
So do those that were just driving out of a back lane when the scan was made: they stand on the sidewalk's crossing, or on a median. Runs after life.roads, which has already led its lanes round parked cars wherever there is room. Only the car goes; its file keeps its time stamp, since the lanes need not be made again for it. The tile as it was stays in data/work/cars/whole with the same stamp: lanes built again later go by that one (life.lanes.parked)."""
import sys, os, json, numpy as np, shapely
from PIL import Image
from pipeline.common import parts
from pipeline.common.grid import OUT, SRC, WORK, parse
from pipeline.life import table
from pipeline.cars.pack import HEAD, SIZE, footprint
from pipeline.cars.check import load
NEAR, LEVEL = .75, 1.8         # a lane's line this close to the car runs through it; on another level (deck, car park) it doesn't
def lines(src):
    """All that is driven on in and round a tile: segments (n, 2, 2) in map metres, and their height."""
    e, n = parse(src); S, H = [], []
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            q = f'{e+i*SRC}_{n+j*SRC}'; t = table.read('roads', q)
            if not t: continue
            p = np.array([e+i*SRC+SRC/2, n+j*SRC+SRC/2])+t['xz']*[.05, -.05]; y = t['y']*.025-50; a = np.arange(len(p)-1); a = a[~np.isin(a+1, t['first'][1:-1])]
            a = a[(np.abs((p[a]+p[a+1])/2-[e+SRC/2, n+SRC/2]) < SRC/2+40).all(1)]; S.append(np.stack([p[a], p[a+1]], 1)); H.append((y[a]+y[a+1])/2)
    return (np.concatenate(S), np.concatenate(H)) if S else (np.zeros((0, 2, 2)), np.zeros(0))
def leaving(src, C, place):
    """Cars of a back lane whose middle is where it crosses a sidewalk."""
    from pipeline.ground.paint import NAMES
    f = WORK/f'G3/class/{src}.png'; out = place == 'lane'
    if not f.exists() or not out.any(): return out & False
    Image.MAX_IMAGE_PIXELS = None; a = np.array(Image.open(f)); k = len(a)/SRC; e, n = parse(src); at = lambda v: np.clip((v*k).astype(int), 0, len(a)-1); return out & (a[at(n+SRC-C[:, 1]), at(C[:, 0]-e)] == NAMES.index('apron'))
def run(src, dry=False):
    if not (OUT/f'cars/{src}.bin').exists(): return print(src, 'no cars')
    rec, C, y, D, kind, inv, place, _, _, L = load(src); s, h = lines(src)
    if not len(rec) or not len(s): return print(src, 'nothing to clear')
    box = np.array([footprint(c, d, l, SIZE[k][1]) for c, d, l, k in zip(C, D, L, kind)]); i, j = shapely.STRtree(box).query(shapely.linestrings(s), predicate='dwithin', distance=NEAR); out = np.zeros(len(rec), bool); out[j[np.abs(h[i]-y[j]) < LEVEL]] = True; mouth = leaving(src, C, np.asarray(place)) & ~out; out |= mouth
    print(src, f'{out.sum()} of {len(rec)} parked cars stand where others drive or walk ({mouth.sum()} at the mouth of a back lane; {(out & ~inv).sum()} of them seen in photos)', {p: int((out & (place == p)).sum()) for p in np.unique(place[out])}, [f'{a:.0f},{b:.0f}' for a, b in C[out][:4]] if dry else '')
    if out.any() and not dry:
        f, k = OUT/f'cars/{src}.bin', WORK/f'cars/whole/{src}.bin'; t = f.stat(); stamp = t.st_atime_ns, t.st_mtime_ns
        if not k.exists() or k.stat().st_mtime_ns != t.st_mtime_ns: k.parent.mkdir(parents=True, exist_ok=True); k.write_bytes(f.read_bytes()); os.utime(k, ns=stamp)          # not when some are gone already
        parts.publish('cars', src, rec[~out], HEAD, parts.read('cars', src)[1]['tiles'].get(src)); os.utime(f, ns=stamp)
if __name__ == '__main__':
    for s in [a for a in sys.argv[1:] if a[0] != '-']: run(s, '--dry' in sys.argv)
