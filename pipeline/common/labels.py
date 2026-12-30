"""Fills `label` in data/work/scan: 6 building, 5 other things over 2 m, 4 the deck of a bridge or guideway and what stands on it, 1 low, 2 ground, 9 water. Run by pipeline.buildings.build, once a tile's footprints exist.
usage: python -m pipeline.common.labels SRC"""
import sys, numpy as np, rasterio.features as rf
from rasterio.transform import from_origin
from .grid import WORK, parse, leaves
from .scan import DIR
from .footprints import footprints
R = .5
def run(src):
    s = np.load(WORK/'G5'/f'{src}_scan.npz'); g = s['g'].ravel(); N = len(s['g']); x0, y1 = float(s['x0']), float(s['y1']); at = lambda x, y: np.clip(((y1-y)/R).astype(int), 0, N-1)*N+np.clip(((x-x0)/R).astype(int), 0, N-1)
    fp = footprints(src).geometry.buffer(.5, join_style='mitre'); T = from_origin(x0, y1, R, R)
    # outlines are walls: the eaves reach half a metre further
    B = (rf.rasterize(fp, out_shape=(N, N), transform=T, dtype='uint8') if len(fp) else np.zeros((N, N), 'u1')).ravel() > 0
    from pipeline.buildings.footprints import overhead
    _, rim, deck, _ = overhead(src); rim, deck = rim.ravel(), deck.ravel()
    for l in leaves(src):
        a, b = parse(l); r = np.load(DIR/f'{l}.npy', mmap_mode='r+'); c = np.asarray(r['c']); k = at(r['x']/100+a, r['y']/100+b); high = (c == 0) & (r['z']/100-50-g[k] > 2)
        r['lab'] = np.where(c != 0, c, np.where(high & rim[k] & (r['z']/100-50 > deck[k]-2.5), 4, np.where(high & B[k], 6, np.where(high, 5, 1)))); r.flush()
if __name__ == '__main__': run(sys.argv[1])
