"""The furniture other jobs hang things on. poles(src) -> structured array, one row per pole of that source tile:
kind ('lamp', 'post', 'signal', 'beacon'), x, y (map metres), z (ground height under it), heading (compass degrees the arm
or front points), height (m), arm (signal mast arm length, m; 0 for the others).
Reads the published file, so run pipeline.furniture.pack SRC first; a tile without furniture gives an empty array."""
import json, numpy as np
from pipeline.common import parts
from pipeline.common.grid import OUT, ORIGIN, SRC, parse

KINDS = ['lamp', 'post', 'signal', 'beacon', 'hydrant', 'bench', 'bus_stop', 'waste_basket', 'bicycle_parking', 'bollard', 'post_box',
         'meter', 'paystation', 'mapstand', 'drinking', 'washroom', 'panel', 'cart', 'art', 'shelter', 'bench_stop', 'bin_stop', 'dock', 'dock_post',
         'billboard', 'vending', 'atm', 'planter', 'fence', 'handrail', 'gate', 'line_bollard', 'infoboard', 'basin', 'newsbox', 'stop_sign',
         'oneway_sign', 'noparking_sign', 'disabled_sign', 'grate', 'cctv', 'blade', 'phase', 'soffit']
# soffit: a lamp on the underside of a deck: y is up there, height is how far it hangs above the ground
# one record: x, z from parts.corner(src) less PAD m (west, NORTH edge), y from -10 m (+ `up` in the tile's note)
REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('kind', 'u1'), ('heading', 'u1'), ('height', 'u1'), ('seed', 'u1')])
SCALE, SY, H, PAD = 0.025, 0.01, 0.1, 32

def records(src):
    """-> (kind names, x, y map metres, z height, heading degrees, height m, seed) of every record of the tile."""
    f = OUT/'furniture'/f'{src}.bin'
    r = np.fromfile(f, REC) if f.exists() else np.zeros(0, REC); e0, n0 = parse(src)
    return (np.array(KINDS)[r['kind']], e0-PAD+r['x']*SCALE, n0+SRC+PAD-r['z']*SCALE, r['y']*SY-10+(parts.lift(json.loads((OUT/'furniture/index.json').read_text()), src) if len(r) else 0),
            r['heading']*(360/256), r['height']*H, r['seed'])

def poles(src):
    kind, x, y, z, heading, height, seed = records(src)
    m = np.isin(kind, ['lamp', 'post', 'signal', 'beacon'])
    out = np.zeros(int(m.sum()), [('kind', 'U7'), ('x', 'f8'), ('y', 'f8'), ('z', 'f4'), ('heading', 'f4'), ('height', 'f4'), ('arm', 'f4')])
    for k, v in zip(('kind', 'x', 'y', 'z', 'heading', 'height'), (kind, x, y, z, heading, height)): out[k] = v[m]
    out['arm'] = np.where(kind[m] == 'signal', seed[m]*0.1, 0)
    return out
