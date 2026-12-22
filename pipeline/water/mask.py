"""1 m land/water mask of a source tile, on the node grid terrain uses (row 0 = south, node [i, j] = corner + (j, i) metres)."""
import numpy as np, laspy
from scipy import ndimage as nd
from pipeline.common.grid import RAW, SRC, parse
MIN_AREA = 50
def big(m, n):
    """Drop connected blobs of m smaller than n cells."""
    lab, _ = nd.label(m, np.ones((3, 3))); keep = np.bincount(lab.ravel()) >= n; keep[0] = False; return keep[lab]
def masks(src):
    """-> water, pier (bool grids; pier cells are also water), deck height grid, sea level."""
    e0, n0 = parse(src); N = SRC+1; f = laspy.read(RAW/'slice_las'/f'{src}.las'); c = np.asarray(f.classification); z = np.asarray(f.z)
    i = np.clip((np.asarray(f.y)-n0).round().astype(int), 0, N-1); j = np.clip((np.asarray(f.x)-e0).round().astype(int), 0, N-1)
    g = np.zeros((N, N), bool); g[i[c == 2], j[c == 2]] = True
    w9 = np.zeros((N, N), bool); sea = (c == 9) & (z < .8); w9[i[sea], j[sea]] = True
    y, x = np.ogrid[-3:4, -3:4]; land = nd.binary_closing(np.pad(g, 4, 'edge'), x*x+y*y <= 9)[4:-4, 4:-4] & ~(w9 & ~g)
    # water = what isn't land AND holds a real body of sea returns (pools and courtyards don't)
    lab, n = nd.label(~land); hits = np.bincount(lab[w9], minlength=n+1); hits[0] = 0; water = (hits >= 500)[lab]
    water = big(water, MIN_AREA); water = ~big(~water, MIN_AREA)
    low = np.full((N, N), np.inf); m = (c == 0) & (z < 1.6) & (z > .4); np.minimum.at(low, (i[m], j[m]), z[m])
    pier = big(nd.binary_closing(np.isfinite(low)) & (nd.distance_transform_edt(water) > 3), 120)  # > 3 m out: not the seawall's own edge
    return water, pier, low, float(np.median(z[sea])) if sea.any() else None
