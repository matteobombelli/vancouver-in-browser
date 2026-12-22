"""Bare ground of a source tile from the scan's ground points, on nodes 1 m apart (row 0 = south, node [i, j] = SW corner + (j, i) metres).
Worked out with 64 m of the neighbours around it, so two tiles agree along their shared edge. Streets at the wrong level are put right (cuts.py). The rest is kept in data/work/dtm (delete it if this file changes)."""
import os, numpy as np
from functools import lru_cache
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from .grid import SRC, WORK, parse
from .scan import read
from .cuts import cut
PAD = 64
def raw(src):
    f = WORK/'dtm'/f'{src}.npy'
    if f.exists(): return np.load(f)
    e0, n0 = parse(src); N = SRC+1+2*PAD; p = read(src, PAD+1, only=(2,)); i = (p.y-n0).round().astype(int)+PAD; j = (p.x-e0).round().astype(int)+PAD
    k = (i >= 0) & (j >= 0) & (i < N) & (j < N); c = i[k]*N+j[k]; n = np.bincount(c, minlength=N*N); hole = (n == 0).reshape(N, N)
    g = (np.bincount(c, p.z[k], N*N)/np.maximum(n, 1)).reshape(N, N)
    if hole.all(): g[:] = 0.
    else: g = g[tuple(distance_transform_edt(hole, return_distances=False, return_indices=True))]
    g = np.where(hole, gaussian_filter(g, 4), g).astype('f4'); f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npy'); np.save(t, g); os.replace(t, f); return g
@lru_cache(4)
def fixed(src): return cut(src, raw(src), PAD)
def padded(src): return fixed(src)[0]
def lids(src):
    """-> (old ground, True where it was a deck over a street), without the margin."""
    return raw(src)[PAD:-PAD, PAD:-PAD], fixed(src)[1][PAD:-PAD, PAD:-PAD]
def dtm(src): return padded(src)[PAD:-PAD, PAD:-PAD].astype('f8')
def height(src):
    """-> f(x, y): ground height at map points up to 64 m outside the tile."""
    g = padded(src); e0, n0 = parse(src); return lambda x, y: map_coordinates(g, [np.asarray(y)-n0+PAD, np.asarray(x)-e0+PAD], order=1, mode='nearest')
