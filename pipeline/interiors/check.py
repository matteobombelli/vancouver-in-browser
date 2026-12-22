"""Are the rooms where they can be?  python -m pipeline.interiors.check SRC   Reads what the browser reads. Fails if a room leaves its building, two rooms overlap, a door or window lies outside its wall, or a name does not decode."""
import sys, json, numpy as np, pandas as pd, shapely
from pipeline.common.grid import OUT, WORK, parse
from pipeline.common.footprints import footprints
from pipeline.common.ground import height

def records(src):
    """-> (records, map easting of each room's left front corner, names, head)"""
    head = json.load(open(OUT/'interiors'/'index.json')); raw = open(OUT/'interiors'/f'{src}.bin', 'rb').read()
    rec = np.frombuffer(raw, np.dtype(dict(names=[f[0] for f in head['fields']], formats=[f[1] for f in head['fields']], offsets=[f[2] for f in head['fields']], itemsize=head['stride'])), count=head['tiles'][src]['n'])
    names, p = [], len(rec)*head['stride']
    for n in rec['name'].tolist(): names.append(raw[p:p+n].decode()); p += n
    assert p == len(raw), f'{len(raw)-p} bytes too many'
    e0, n0 = parse(src); return rec, e0-head['pad']+rec['x']/1000, names, head

def run(src):
    rec, e, names, head = records(src); e0, n0 = parse(src); bad = []
    yaw = rec['yaw']/65536*2*np.pi; c, s = np.cos(yaw), np.sin(yaw); W, D, H, y = rec['w']/100, rec['d']/100, rec['h']*.03, rec['y']/100-10
    # the browser's axes: x east, z south; the tile's own north edge is at n0 + 1500
    north = n0+1500+head['pad']-rec['z']/1000; at = lambda x, d: np.stack([e+x*c-d*s, north+x*s+d*c], -1)
    quad = np.stack([at(0*W, 0*D), at(W, 0*D), at(W, D), at(0*W, D)], 1); box = shapely.polygons(quad); foot = footprints(src); tree = shapely.STRtree(foot.geometry.to_numpy())
    own = shapely.unary_union(foot.geometry.to_numpy()[np.unique(tree.query(shapely.box(*shapely.total_bounds(box)), predicate='intersects'))]).buffer(.12); out = shapely.area(shapely.difference(shapely.buffer(box, -.05, join_style='mitre'), own))
    for i in np.flatnonzero(out > .25): bad.append(('leaves its building by %.1f m2' % out[i], i))
    ins = shapely.STRtree(shapely.buffer(box, -.04, join_style='mitre')); a, b = ins.query(ins.geometries, predicate='intersects')
    for i, j in zip(a, b):
        if i < j and shapely.area(shapely.intersection(ins.geometries[i], ins.geometries[j])) > .1 and min(y[i]+H[i], y[j]+H[j])-max(y[i], y[j]) > .3: bad.append(('overlaps room %d %s' % (j, names[j]), i))
    door = rec['dkind'] > 0; dx, dw = rec['dx']/100, rec['dw']*.02
    for i in np.flatnonzero(door & ((dx-dw/2 < -.1) | (dx+dw/2 > W+.1))): bad.append(('door outside the wall', i))
    for i in np.flatnonzero((rec['n'] > 0) & (rec['px']/100 > W)): bad.append(('window outside the wall', i))
    front = at(np.where(door, dx, W/2), 0*D-.6); step = y-height(src)(front[:, 0], front[:, 1])-.15; steep = door & (np.abs(step) > .55)
    left = pd.read_parquet(WORK/'I1'/f'{src}_left.parquet'); shops = left[(left['rank'] < 2) & (left.name != '')]
    print(f'{src}: {len(rec)} rooms, {len(rec)*head["stride"]/1024:.0f} KB; door sills more than 0.55 m off the ground {steep.sum()} ({(steep & (rec["dkind"] == 4)).sum()} of them homes with steps); named shops without a room {len(shops)}: {shops.why.value_counts().to_dict()}')
    for what, i in bad[:25]: print(f'  BAD {i} {head["kinds"][rec["kind"][i]]} "{names[i]}" at {at(W/2, 0*D)[i].round(1)}: {what}')
    print('FAILED' if bad else 'passed', len(bad), 'faults'); return bool(bad)

if __name__ == '__main__': sys.exit(run(sys.argv[1]))
