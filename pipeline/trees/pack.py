"""One source tile: trees from the scan and the records, put where a tree can stand -> tiles/trees/<SRC>.bin, and
its block of the far trees (far.py).   python -m pipeline.trees.pack SRC"""
import sys, json, time, numpy as np
from pipeline.common import parts
from pipeline.common.grid import WORK, SRC, ORIGIN, parse
from pipeline.streets.pack import Ground
from pipeline.trees.build import trees
from pipeline.trees.place import Land, TALL, place
from pipeline.trees.fixed import fixed
from pipeline.trees.model import kinds, stems
from pipeline.trees import far
from pipeline.trees.kinds import KINDS, FIRST, conifer
from pipeline.trees.read import REC, SCALE, H, RAD, stem

def run(src):
    start = time.time(); e0, n0 = parse(src)
    t, recorded, masts = trees(src); clock = [time.time()-start]
    land = Land(src)
    clock.append(time.time()-start); scan = t; t, lost = place(land, t); t = fixed(t, (e0-30, n0-30, e0+SRC+30, n0+SRC+30), scan); clock.append(time.time()-start)
    # a tree belongs to the tile it ends up in; both tiles of an edge work out the same margin
    inside = lambda e, n: (e >= e0) & (e < e0+SRC-SCALE) & (n > n0+SCALE) & (n <= n0+SRC)
    t = t[inside(t.e, t.n)].reset_index(drop=True); lost = lost[inside(lost.e0_, lost.n0_)]
    x, z = (t.e-e0).to_numpy(), (n0+SRC-t.n).to_numpy()
    y = Ground(src)(t[['e', 'n']].to_numpy())+.15*land.on_walk(t[['e', 'n']].to_numpy()) if len(t) else np.zeros(0)
    kind = kinds(t) if len(t) else np.zeros(0, int); dbh, base = stems(t, kind) if len(t) else (np.zeros(0), np.zeros(0)); fir = conifer(kind)
    dbh, base = (np.where(np.isfinite(f), f, v) for f, v in ((t.fix_d.to_numpy(float), dbh), (t.fix_base.to_numpy(float), base)))
    if len(t): base = np.where((t.deck < t.radius) & (t.height >= TALL) & fir, np.maximum(base, np.minimum(24/t.height.astype(float), .6)), base) # above a treetop walk, not through it
    # the scan sees each crown only down to where it meets the next: in a wood the boughs reach on into each other
    if len(t): t['radius'] = np.minimum(t.radius.astype(float)*np.where(t.wood, np.where(fir, 1.22, 1.1), 1), t.room)
    rec = np.zeros(len(t), REC)
    rec['x'], rec['z'] = np.round(x/SCALE), np.round(z/SCALE); rec['y'] = np.clip(np.round((y+10)/SCALE), 0, 65535)
    rec['height'] = np.clip(np.round(t.height.astype(float)/H), 1, 255); rec['radius'] = np.clip(np.round(t.radius.astype(float)/RAD), 5, 255)
    rec['kind'] = kind; rec['stem'] = stem(dbh, base)
    head = dict(scale=SCALE, units=dict(height=H, radius=RAD, kind=[FIRST, KINDS]))
    size = parts.publish('trees', src, rec if len(rec) else b'', head)
    far.block(far.of(src))
    moved = (t['shift'] > .1).to_numpy()
    stats = dict(recorded=recorded, detected=int((t.src == 'scan').sum()), added_from_records=int(t.src.isin(['young', 'hidden']).sum()), understorey=int((t.src == 'under').sum()), masts=masts, out=len(t),
                 moved=int(moved.sum()), moved_off_forbidden=int((moved & t.stuck).sum()), mean_shift=round(float(t['shift'][moved].mean()), 2) if moved.any() else 0,
                 dropped_no_ground=int(lost.stuck.sum()), dropped_crowded=int((~lost.stuck).sum()), conifers=int(fir.sum()),
                 bytes=size, seconds=[round(c) for c in [*clock, time.time()-start]])
    (WORK/'C2').mkdir(exist_ok=True); (WORK/'C2'/f'{src}.json').write_text(json.dumps(stats))
    print(src, stats)

if __name__ == '__main__': run(sys.argv[1])
