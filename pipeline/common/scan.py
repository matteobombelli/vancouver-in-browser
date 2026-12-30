"""The laser scan in small pieces: data/work/scan/E_N.npy, one per 500 m leaf, 12 bytes a point. Everything reads the scan through read().
usage: python -m pipeline.common.scan [SRC ...]   (splits the named source tiles, or every tile not done yet, the city's straight from the zip)"""
import sys, io, os, re, time, zipfile, numpy as np, laspy, shapely
from types import SimpleNamespace
from .grid import RAW, WORK, SRC, LEAF, parse, leaves
DIR, ZIP = WORK/'scan', RAW/'lidar2022/lidar2022.zip'
REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('i', '<u2'), ('c', 'u1'), ('lab', 'u1'), ('rn', 'u1'), ('nr', 'u1')])   # cm from the leaf corner and from -50 m
TALL = np.dtype([(k, '<u4' if k == 'z' else REC[k]) for k in REC.names])      # a leaf with something above 605 m, where two bytes end (the mountains)
FIELD = dict(classification='c', label='lab', intensity='i', return_number='rn', number_of_returns='nr')

def city():
    """Every source tile that is built: the City of Vancouver, UBC, North Vancouver and Richmond (common/region.json). Of the city alone: inside()."""
    from .region import region
    return region()

def inside():
    """Every source tile that touches the City of Vancouver, the ones its scan covers."""
    import geopandas as gpd
    b = gpd.read_parquet(WORK/'vec/city_city_boundary.parquet').union_all().buffer(100); shapely.prepare(b)
    have = sorted(set(re.findall(r'\d{6}_\d{7}', ' '.join(zipfile.ZipFile(ZIP).namelist()))))
    return [t for t in have if b.intersects(shapely.box(*parse(t), parse(t)[0]+SRC, parse(t)[1]+SRC))]

def split(src, las=None):
    """las: a file that is already unpacked (it is deleted afterwards); otherwise the tile comes from the city's zip."""
    if all((DIR/f'{l}.npy').exists() for l in leaves(src)): return 0
    t = time.time(); DIR.mkdir(parents=True, exist_ok=True); tmp = las or DIR/f'{src}.{os.getpid()}.las'; total = 0
    if not las:
        z = zipfile.ZipFile(ZIP)
        with z.open(next(n for n in z.namelist() if n.endswith(f'{src}.las'))) as a, open(tmp, 'wb') as b:
            while chunk := a.read(1 << 24): b.write(chunk)
    e0, n0 = parse(src); got = {l: [] for l in leaves(src)}
    with laspy.open(tmp) as f:
        for p in f.chunk_iterator(6_000_000):
            x, y = np.asarray(p.x)-e0, np.asarray(p.y)-n0; i, j = np.clip(x//LEAF, 0, 2).astype(int), np.clip(y//LEAF, 0, 2).astype(int); c = np.asarray(p.classification)
            for a in range(3):
                for b in range(3):
                    k = (i == a) & (j == b) & ~np.isin(c, (7, 8)); r = np.zeros(k.sum(), TALL)
                    for name, v in (('x', x[k]-a*LEAF), ('y', y[k]-b*LEAF), ('z', np.asarray(p.z)[k]+50)): r[name] = np.clip(np.round(v*100), 0, 65535 if name != 'z' else 2**31)
                    r['i'], r['c'], r['rn'], r['nr'] = np.asarray(p.intensity)[k], c[k], np.asarray(p.return_number)[k], np.asarray(p.number_of_returns)[k]
                    got[f'{e0+a*LEAF}_{n0+b*LEAF}'].append(r)
    for l, r in got.items():
        r = np.concatenate(r) if r else np.zeros(0, REC); r = r if len(r) and r['z'].max() > 65535 else r.astype(REC); total += len(r); np.save(DIR/f'.{l}.tmp.npy', r); os.replace(DIR/f'.{l}.tmp.npy', DIR/f'{l}.npy')
    tmp.unlink(); print(src, f'{total/1e6:.1f} M points, {time.time()-t:.0f}s', flush=True); return total

def read(src, margin=0, only=None):
    """Points of a source tile (or of the box (e0, n0, e1, n1)) with `margin` metres around it, where the scan exists: .x .y .z .classification .label
    .intensity .return_number .number_of_returns. label: 6 building, 5 other things over 2 m, 4 a deck and what is on it, 1 low, 2 ground, 9 water (0 until pipeline.common.labels has run).
    only: classes to keep (saves memory)."""
    e0, n0, e1, n1 = src if not isinstance(src, str) else (*parse(src), parse(src)[0]+SRC, parse(src)[1]+SRC)
    e0, n0, e1, n1 = e0-margin, n0-margin, e1+margin, n1+margin; out = []
    for a in range(int(e0//LEAF)*LEAF, int(np.ceil(e1)), LEAF):
        for b in range(int(n0//LEAF)*LEAF, int(np.ceil(n1)), LEAF):
            p = DIR/f'{a}_{b}.npy'
            if not p.exists(): continue
            r = np.load(p, mmap_mode='r'); k = np.ones(len(r), bool) if only is None else np.isin(r['c'], only)
            if a < e0 or a+LEAF > e1 or b < n0 or b+LEAF > n1: x, y = r['x']/100+a, r['y']/100+b; k &= (x >= e0) & (x < e1) & (y >= n0) & (y < n1)
            r = np.asarray(r[k]); out.append([r['x']/100+a, r['y']/100+b, r['z']/100-50, *(r[v].copy() for v in FIELD.values())]); del r, k
    kind = ['f8']*3+[REC[v] for v in FIELD.values()]
    def cat(i):       # the pieces of a field go as soon as it is whole, so that the points are never in memory twice
        v = np.concatenate([o[i] for o in out]) if out else np.zeros(0, kind[i])
        for o in out: o[i] = None
        return v
    return SimpleNamespace(**{k: cat(i) for i, k in enumerate(['x', 'y', 'z', *FIELD])})

if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    todo = sys.argv[1:] or city()
    with ProcessPoolExecutor(3) as pool: print(len(todo), 'tiles', f'{sum(pool.map(split, todo))/1e6:.0f} M points')
