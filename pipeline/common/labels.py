"""Fills `label` in data/work/scan: 6 building, 5 other things over 2 m, 1 low, 2 ground, 9 water. Run by pipeline.buildings.build, once a tile's footprints exist.
usage: python -m pipeline.common.labels SRC"""
import sys, numpy as np, rasterio.features as rf
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt
from .grid import SRC, LEAF, parse, leaves
from .scan import DIR, read
from .footprints import footprints
R, M = .5, 20
def run(src):
    e0, n0 = parse(src); N = int((SRC+2*M)/R); y1 = n0+SRC+M; f = read(src, M); at = lambda x, y: np.clip(((y1-y)/R).astype(int), 0, N-1)*N+np.clip(((x-e0+M)/R).astype(int), 0, N-1)
    g = np.full(N*N, np.inf, 'f4'); m = f.classification == 2; np.minimum.at(g, at(f.x[m], f.y[m]), f.z[m]); g = g.reshape(N, N)
    if m.any(): g = g[tuple(distance_transform_edt(~np.isfinite(g), return_distances=False, return_indices=True))]
    g = np.where(np.isfinite(g), g, 0).ravel(); fp = footprints(src).geometry; T = from_origin(e0-M, y1, R, R)
    B = (rf.rasterize(fp, out_shape=(N, N), transform=T, dtype='uint8') if len(fp) else np.zeros((N, N), 'u1')).ravel() > 0
    for l in leaves(src):
        a, b = parse(l); r = np.load(DIR/f'{l}.npy', mmap_mode='r+'); c = np.asarray(r['c']); k = at(r['x']/100+a, r['y']/100+b); high = (c == 0) & (r['z']/100-50-g[k] > 2)
        r['lab'] = np.where(c != 0, c, np.where(high & B[k], 6, np.where(high, 5, 1))); r.flush()
if __name__ == '__main__': run(sys.argv[1])
