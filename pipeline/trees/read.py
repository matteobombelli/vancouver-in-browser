"""Where the trees stand, for the jobs that must keep out of their way. standing(src) -> (n, 4): map x, map y, crown radius, height.
Reads the published file, so run pipeline.trees.pack SRC first; a tile without trees (or not built yet) gives an empty array."""
import numpy as np
from pipeline.common.grid import OUT, ORIGIN, SRC, parse

REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('height', 'u1'), ('radius', 'u1'), ('kind', 'u1'), ('seed', 'u1')])
SCALE, H, RAD = 0.05, 0.5, 0.1     # metres a unit: position, height, crown radius
# x, z are counted from parts.corner(src) (west and NORTH edge), y from -10 m

def standing(src):
    f = OUT/'trees'/f'{src}.bin'
    if not f.exists(): return np.zeros((0, 4))
    r = np.fromfile(f, REC); e0, n0 = parse(src)
    return np.c_[e0+r['x']*SCALE, n0+SRC-r['z']*SCALE, r['radius']*RAD, r['height']*H]
