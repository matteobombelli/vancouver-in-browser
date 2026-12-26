"""What streets/pack.py paints on one source tile, as numbers: painted(src) -> dict(lines, bars, cross). Kept in data/work/life/roads/painted; python -m pipeline.life.painted SRC makes it ahead of those who read it (20 to 30 s on a dense tile).
lines: one dict a painted line: name (or the way's id), cls, g (map metres, runs like the map), s (stations), c (true centre, to the left of g), W (width there), hw, at (lane centres off the line g, each an array over s; [] where no lanes are painted),
       lo, hi (outer edges of what is driven on, off g), one (one-way?), quiet (no lines between kerb and middle), bike [(centre of a painted bicycle lane off g, nan where there is none; for both directions?)], lanes (motorways: they have no kerb)
bars:  stop bars: number of the line, distance along it, direction of the traffic it stops (1 with g)          cross: painted crosswalks, polygons"""
import fcntl, os, pickle, sys, numpy as np
from functools import lru_cache
from pathlib import Path
from pipeline.common.grid import WORK
DIR = WORK/'life/roads'
def kept(what, src, files, make):
    """make(), or what it gave the last time if nothing it depends on has changed since. Of several processes that want it one makes it, the others wait. make() must not ask for others of the same kind."""
    f = DIR/what/f'{src}.pkl'; good = lambda: f.exists() and all(p.stat().st_mtime < f.stat().st_mtime for p in files if p.exists())
    if not good():
        f.parent.mkdir(parents=True, exist_ok=True); (DIR/'lock').mkdir(exist_ok=True)
        with open(DIR/'lock'/f'{what}.{src}', 'w') as l:
            fcntl.flock(l, fcntl.LOCK_EX)
            if not good(): out = make(); t = f.with_suffix(f'.{os.getpid()}'); t.write_bytes(pickle.dumps(out)); os.replace(t, f); return out
    return pickle.loads(f.read_bytes())
def make(src):
    from pipeline.streets.pack import highway, paint, vectors
    from pipeline.streets.ways import of
    load, r = vectors(src); W = of(src)
    if not len(r): return dict(lines=[], bars=[], cross=[])
    lines, bars, cross = paint(load, r, W.road, W.closed, plan=True); no = {id(l): i for i, l in enumerate(lines)}; out = []
    for l in lines:
        at, lo, hi, one, quiet = getattr(l, 'lay', ([], -l.W/2, l.W/2, None, True)); arr = lambda v: np.asarray(np.broadcast_to(v, l.s.shape)+l.c, 'f8')
        if l.cls != 'motorway': out.append(dict(name=l.name, cls=l.cls, g=l.g, s=l.s, c=l.c, W=l.W, hw=l.hw, at=[arr(a) for a in at], lo=arr(lo), hi=arr(hi), one=one, quiet=quiet, lanes=0, bike=[(np.where(on, l.c+sd*(l.W/2-bw/2-.2), np.nan), two) for sd, bw, two, on in getattr(l, 'bike', [])]))
        else: no[id(l)] = None; continue
        no[id(l)] = len(out)-1
    for l in highway(r, plan=True): out.append(dict(name=None, cls='motorway', g=l.g, s=l.s, c=l.c, W=np.full(len(l.s), 2*l.half), hw=l.half, at=[np.full(len(l.s), l.half-2*l.half*(k+.5)/l.lanes) for k in range(l.lanes)], lo=np.full(len(l.s), -l.half), hi=np.full(len(l.s), l.half), one=True, quiet=False, lanes=l.lanes, bike=[]))
    return dict(lines=out, bars=[(no[id(l)], float(d), int(w)) for l, d, w in bars if no[id(l)] is not None], cross=cross)
@lru_cache(12)
def painted(src): here = Path(__file__); return kept('painted', src, [here, here.parents[1]/'streets/pack.py', WORK/'ways'/f'{src}.parquet', WORK/'vec/osm_roads.parquet'], lambda: make(src))
if __name__ == '__main__': from pipeline.life.painted import painted as p; print(len(p(sys.argv[1])['lines']), 'painted lines')
