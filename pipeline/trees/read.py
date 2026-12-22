"""Where the trees stand, for the jobs that must keep out of their way. standing(src) -> (n, 4): map x, map y, crown radius, height.
Reads the published file, so run pipeline.trees.pack SRC first; a tile without trees (or not built yet) gives an empty array."""
import numpy as np
from pipeline.common.grid import OUT, ORIGIN, SRC, parse

REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('height', 'u1'), ('radius', 'u1'), ('kind', 'u1'), ('stem', 'u1')])
SCALE, H, RAD = 0.05, 0.5, 0.1     # metres a unit: position, height, crown radius
# kind: see kinds.py. stem: high 4 bits = trunk diameter, .05 m * 1.3 ** k; low 4 bits = bottom of the crown, k/20 of the height (files with kinds 0-6: nothing)
# x, z are counted from parts.corner(src) (west and NORTH edge), y from -10 m

def stem(dbh, base): return (np.clip(np.round(np.log(np.maximum(dbh, .05)/.05)/np.log(1.3)), 0, 15).astype(int) << 4) + np.clip(np.round(base*20), 0, 15).astype(int)
def trunk(r):
    """Trunk diameter (m) of records read with REC."""
    return np.where(r['kind'] >= 8, .05*1.3**(r['stem'] >> 4), r['height']*H*.03)

def standing(src):
    f = OUT/'trees'/f'{src}.bin'
    if not f.exists(): return np.zeros((0, 4))
    r = np.fromfile(f, REC); e0, n0 = parse(src)
    return np.c_[e0+r['x']*SCALE, n0+SRC-r['z']*SCALE, r['radius']*RAD, r['height']*H]
