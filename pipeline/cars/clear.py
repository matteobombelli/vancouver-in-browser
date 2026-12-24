"""Takes away the few parked cars that stand where others have to drive through (about one in a hundred ways into a back lane leads through one): python -m pipeline.cars.clear SRC [SRC ...] [--dry]
Runs after life.roads, which has already led its lanes round parked cars wherever there is room. Only the car goes; its file keeps its time stamp, since the lanes need not be made again for it."""
import sys, os, json, numpy as np, shapely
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
def run(src, dry=False):
    if not (OUT/f'cars/{src}.bin').exists(): return print(src, 'no cars')
    rec, C, y, D, kind, inv, place, _, _, L = load(src); s, h = lines(src)
    if not len(rec) or not len(s): return print(src, 'nothing to clear')
    box = np.array([footprint(c, d, l, SIZE[k][1]) for c, d, l, k in zip(C, D, L, kind)]); i, j = shapely.STRtree(box).query(shapely.linestrings(s), predicate='dwithin', distance=NEAR); out = np.zeros(len(rec), bool); out[j[np.abs(h[i]-y[j]) < LEVEL]] = True
    print(src, f'{out.sum()} of {len(rec)} parked cars stand where others drive ({(out & ~inv).sum()} of them seen in photos)', {p: int((out & (place == p)).sum()) for p in np.unique(place[out])}, [f'{a:.0f},{b:.0f}' for a, b in C[out][:4]] if dry else '')
    if out.any() and not dry:
        f = OUT/f'cars/{src}.bin'; t = f.stat(); parts.publish('cars', src, rec[~out], HEAD, parts.read('cars', src)[1]['tiles'].get(src)); os.utime(f, ns=(t.st_atime_ns, t.st_mtime_ns))
if __name__ == '__main__':
    for s in [a for a in sys.argv[1:] if a[0] != '-']: run(s, '--dry' in sys.argv)
