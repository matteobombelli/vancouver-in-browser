"""One source tile: trees from the scan and the records, put where a tree can stand -> tiles/trees/<SRC>.bin, plus
tiles/trees_far/<SRC>.bin, the clumps seen from far away.   python -m pipeline.trees.pack SRC"""
import sys, json, time, numpy as np
from pipeline.common import parts
from pipeline.common.grid import WORK, SRC, ORIGIN, parse
from pipeline.streets.pack import Ground
from pipeline.trees.build import trees
from pipeline.trees.place import Land, place
from pipeline.trees.model import kinds
from pipeline.trees.kinds import NAMES
from pipeline.trees.read import REC, SCALE, H, RAD

CELL, Q = 12, 6                   # a clump stands for the trees of a 12 m square; its place is stored in 6 m steps
FAR = np.dtype([('x', 'u1'), ('z', 'u1'), ('y', 'u1'), ('what', 'u1')])   # what: conifer << 7 | radius-2 (3 bits) << 4 | height/3-1 (4 bits)

def clumps(x, z, y, h, r, conifer):
    """x east from the tile's west edge, z south from its north edge."""
    k = h > 4.5
    x, z, y, h, r, conifer = (a[k] for a in (x, z, y, h, r, conifer))
    key, at = np.unique((x//CELL).astype(int)*1000+(z//CELL).astype(int), return_inverse=True)
    w = r*r; W = np.bincount(at, w); mean = lambda a: np.bincount(at, a*w)/W
    # as much ground as the crowns cover, up to what one square can show
    radius = np.clip(np.sqrt(W)*.95, 2, 9); height = mean(h)
    rec = np.zeros(len(key), FAR)
    rec['x'] = np.clip(np.round(mean(x)/Q), 0, 255); rec['z'] = np.clip(np.round(mean(z)/Q), 0, 255)
    rec['y'] = np.clip(np.round(mean(y)+10), 0, 255)
    rec['what'] = (mean(conifer.astype(float)) > .5)*128 + np.clip(np.round(radius-2), 0, 7).astype(int)*16 + np.clip(np.round(height/3)-1, 0, 15).astype(int)
    return rec

def run(src):
    start = time.time(); e0, n0 = parse(src)
    t, recorded = trees(src)
    land = Land(src)
    t, lost = place(land, t)
    # a tree belongs to the tile it ends up in; both tiles of an edge work out the same margin
    inside = lambda e, n: (e >= e0) & (e < e0+SRC-SCALE) & (n > n0+SCALE) & (n <= n0+SRC)
    t = t[inside(t.e, t.n)].reset_index(drop=True); lost = lost[inside(lost.e0_, lost.n0_)]
    x, z = (t.e-e0).to_numpy(), (n0+SRC-t.n).to_numpy()
    y = Ground(src)(t[['e', 'n']].to_numpy())+.15*land.on_walk(t[['e', 'n']].to_numpy()) if len(t) else np.zeros(0)
    kind = kinds(t)
    rec = np.zeros(len(t), REC)
    rec['x'], rec['z'] = np.round(x/SCALE), np.round(z/SCALE); rec['y'] = np.clip(np.round((y+10)/SCALE), 0, 65535)
    rec['height'] = np.clip(np.round(t.height.astype(float)/H), 1, 255); rec['radius'] = np.clip(np.round(t.radius.astype(float)/RAD), 5, 255)
    rec['kind'] = kind; rec['seed'] = (rec['x'].astype('u4')*73856093 ^ rec['z'].astype('u4')*19349663) >> 7
    head = dict(scale=SCALE, units=dict(height=H, radius=RAD, kind=NAMES))
    size = parts.publish('trees', src, rec if len(rec) else b'', head)
    far = clumps(x, z, y, t.height.to_numpy(float), t.radius.to_numpy(float), np.isin(kind, [1, 6]))
    far_size = parts.publish('trees_far', src, far if len(far) else b'', dict(q=Q))
    moved = (t['shift'] > .1).to_numpy()
    stats = dict(recorded=recorded, detected=int((t.src == 'scan').sum()), added_from_records=int((t.src != 'scan').sum()), out=len(t),
                 moved=int(moved.sum()), moved_off_forbidden=int((moved & t.stuck).sum()), mean_shift=round(float(t['shift'][moved].mean()), 2) if moved.any() else 0,
                 dropped_no_ground=int(lost.stuck.sum()), dropped_crowded=int((~lost.stuck).sum()), conifers=int(np.isin(kind, [1, 6]).sum()),
                 clumps=len(far), bytes=size, far_bytes=far_size, seconds=round(time.time()-start))
    (WORK/'C2').mkdir(exist_ok=True); (WORK/'C2'/f'{src}.json').write_text(json.dumps(stats))
    print(src, stats)

if __name__ == '__main__': run(sys.argv[1])
