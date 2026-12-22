"""1 m land/water mask of a source tile, on the node grid terrain uses (row 0 = south, node [i, j] = corner + (j, i) metres).
Kept in data/work/water (delete it if this file changes)."""
import os, numpy as np
from scipy import ndimage as nd
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import SRC, WORK, parse
MIN_AREA, PAD = 50, 100      # PAD: metres of the neighbours looked at, so the coast runs straight across tile edges
def big(m, n):
    """Drop connected blobs of m smaller than n cells."""
    lab, _ = nd.label(m, np.ones((3, 3))); keep = np.bincount(lab.ravel()) >= n; keep[0] = False; return keep[lab]
def masks(src):
    """-> water, pier (bool grids; pier cells are also water), deck height grid, sea level at the time of the scan (0.29, the harbour's, where there is no sea)."""
    f = WORK/'water'/f'{src}.npz'
    if not f.exists():
        f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npz'); r = find(src); np.savez_compressed(t, water=r[0], low=r[1].astype('f4'), level=np.nan if r[2] is None else r[2]); os.replace(t, f)
    r = np.load(f); w = r['water']; level = float(r['level'])
    return w, np.zeros_like(w), r['low'], .29 if np.isnan(level) else level     # docks and decks are real meshes now (pipeline/shoreworks); nothing is drawn from the pier mask
def find(src):
    e0, n0 = parse(src); N = SRC+1+2*PAD; e0 -= PAD; n0 -= PAD; f = scan_read(src, PAD); c = np.asarray(f.classification); z = np.asarray(f.z)
    i = np.clip((np.asarray(f.y)-n0).round().astype(int), 0, N-1); j = np.clip((np.asarray(f.x)-e0).round().astype(int), 0, N-1)
    g = np.zeros((N, N), bool); g[i[c == 2], j[c == 2]] = True
    w9 = np.zeros((N, N), bool); sea = (c == 9) & (z < .8); w9[i[sea], j[sea]] = True
    y, x = np.ogrid[-3:4, -3:4]; land = nd.binary_closing(np.pad(g, 4, 'edge'), x*x+y*y <= 9)[4:-4, 4:-4] & ~(w9 & ~g)
    # water = what isn't land AND holds a real body of sea returns (pools and courtyards don't)
    lab, n = nd.label(~land); hits = np.bincount(lab[w9], minlength=n+1); hits[0] = 0; water = (hits >= 500)[lab]
    water = big(water, MIN_AREA); water = ~big(~water, MIN_AREA)
    low = np.full((N, N), np.inf); m = (c == 0) & (z < 1.6) & (z > .4); np.minimum.at(low, (i[m], j[m]), z[m])
    cut = lambda a: a[PAD:-PAD, PAD:-PAD]
    return cut(water), cut(low), float(np.median(z[sea])) if sea.any() else None
