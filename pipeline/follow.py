"""Builds the region: starts every step on a tile as soon as the steps it needs are done there and, where it looks at them, on the tiles around (their .ok files, see city.py). Goes on past a failure.
usage: python -m pipeline.follow [SRC ...] [--from STEP] [-j N] [--no-STEP ...] [--dry]      without tiles: all of the region
       python -m pipeline.follow --before | --after [--no-STEP ...] [--dry]                  what runs once for the whole region, before the first and after the last tile
--from STEP builds that step and all that need it anew, on this run's tiles only; without it, what is done stays. With a few tiles the ones around are taken as they are.
-j: jobs at a time (default 4, or the number in data/work/logs/follow.workers, which is read again all the time). They take their turns from pipeline/__init__.py, so TURNS holds here too, and waiting for one is not in the times.
The longest chain goes first: of the jobs that could start, the one with the most seconds of work still behind it. No further job starts while less than a quarter of the memory is free."""
import fcntl, functools, os, subprocess, sys, time, collections
from pipeline.common.grid import ROOT, WORK, SRC, parse
from pipeline.common.region import region
LOG = WORK/'logs'
NEEDS = {'airport.field': [], 'buildings.build': [], 'streets.ways': ['buildings.build', 'airport.field*'], 'streets.level': ['streets.ways'], 'retaining.level': ['streets.level'], 'terrain.pack': ['retaining.level'], 'water.pack': ['retaining.level'],
         'bridges.pack': ['retaining.level'], 'shoreworks.pack': ['bridges.pack'], 'rooftops.pack': ['buildings.build'], 'balconies.pack': ['streets.ways', 'retaining.level'], 'names.build': ['buildings.build'], 'trees.pack': ['streets.ways', 'retaining.level'],
         'streets.pack': ['streets.ways', 'retaining.level'], 'furniture.pack': ['trees.pack', 'streets.pack'], 'wires.pack': ['furniture.pack'], 'covers.pack': ['furniture.pack'], 'shops.pack': ['names.build', 'furniture.pack'],
         'interiors.pack': ['shops.pack'], 'yards.pack': ['shops.pack*', 'trees.pack*'], 'cars.pack': ['furniture.pack', 'yards.pack'], 'ground.paint': ['yards.pack'], 'ground.pack': ['ground.paint', 'trees.pack'], 'grass.pack': ['ground.paint', 'trees.pack'],
         'lamplight.pack': ['furniture.pack*'], 'airport.pack': ['ground.pack']}          # 'x*' = also on the tiles around
# never common.cuts: its false finds on steep streets were taken out of data/work/dtm/cuts.npy by hand and would come back
BEFORE = ['furniture.towns', 'names.towns', 'airport.planes', 'airport.models', 'places.build']
AFTER = ['terrain.far', 'backdrop.build', 'common.landmarks', 'viewer/tools/far.mjs', 'places.build']      # every layer's own pack joins its tileset
HEAVY = {'trees.pack': 3, 'cars.pack': 3, 'ground.paint': 2, 'grass.pack': 3, 'buildings.build': 3}     # at most so many of a kind at once (memory: buildings.build takes 2.5 GB on a dense tile)
FREE = 25                                                            # per cent of the memory
# seconds on a dense tile, to tell long chains from short ones; steps left out take a few seconds
COST = {'buildings.build': 150, 'cars.pack': 80, 'streets.ways': 55, 'retaining.level': 36, 'airport.field': 30, 'ground.paint': 30, 'furniture.pack': 25, 'bridges.pack': 24, 'streets.pack': 24, 'rooftops.pack': 22, 'yards.pack': 22, 'ground.pack': 17,
        'streets.level': 14, 'balconies.pack': 13, 'covers.pack': 13, 'shops.pack': 13, 'trees.pack': 11}
ok = lambda step, s: LOG/step/f'{s}.ok'
around = lambda s: [f'{parse(s)[0]+i*SRC}_{parse(s)[1]+j*SRC}' for i in (-1, 0, 1) for j in (-1, 0, 1)]

@functools.lru_cache(None)
def field():
    from pipeline.airport.field import osm
    return osm()[2]
def applies(step, s):
    """The airport's steps know only its own tiles, and pack those with its approach lights."""
    import shapely
    return not step.startswith('airport.') or shapely.dwithin(shapely.box(*parse(s), parse(s)[0]+SRC, parse(s)[1]+SRC), field(), 700 if step == 'airport.pack' else 0)

def later(step):
    """A step and all that need it, however far down."""
    out = {step}
    while more := {k for k, v in NEEDS.items() if k not in out and any(d.rstrip('*') in out for d in v)}: out |= more
    return out

def turn():
    """A free turn of pipeline/__init__.py, or None. Its lock goes when the file is closed; the step itself then does not wait."""
    n = int(os.environ.get('TURNS', 4)); (WORK/'tmp').mkdir(parents=True, exist_ok=True)
    if not n: return open(os.devnull), '0'
    for i in range(n):
        f = open(WORK/'tmp'/f'turn{i}.lock', 'w')
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f, str(i)
        except OSError: f.close()

def order(jobs, waits):
    """Jobs, the one with the longest chain of work behind it first. A tile's share of the seconds goes by its number of buildings."""
    import geopandas as gpd, numpy as np
    b = gpd.read_parquet(WORK/'vec/osm_buildings.parquet', columns=['geometry']).geometry.bounds.to_numpy(); n = collections.Counter(map(tuple, (b[:, :2]//SRC*SRC).astype(int))); then = collections.defaultdict(list); rank = {}
    for x in jobs: [then[d].append(x) for d in waits[x]]
    place = {k: i for i, k in enumerate(in_order())}
    for x in sorted(jobs, key=lambda x: -place[x[0]]): rank[x] = COST.get(x[0], 5)*(.2+min(n[parse(x[1])]/800, 1.5))+max((rank[y] for y in then[x]), default=0)
    return sorted(jobs, key=lambda x: -rank[x])
def in_order():
    """The steps so that each comes after all it needs."""
    out = []
    while len(out) < len(NEEDS): out += [k for k in NEEDS if k not in out and all(d.rstrip('*') in out for d in NEEDS[k])]
    return out

_seen = [0., 100]
def free():
    """Per cent of the memory that is free, looked up at most every 5 s."""
    if time.time()-_seen[0] > 5: _seen[:] = time.time(), int(subprocess.run(['memory_pressure'], capture_output=True, text=True).stdout.rsplit(':', 1)[-1].strip().rstrip('%'))
    return _seen[1]

def once(steps, dry):
    bad = 0
    for s in steps:
        if dry: print(s); continue
        t = time.time(); r = subprocess.run(['node', s] if s.endswith('.mjs') else [sys.executable, '-W', 'ignore', '-m', f'pipeline.{s}'], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); bad += r.returncode != 0
        print('FAILED' if r.returncode else 'done', s, f'in {time.time()-t:.0f} s (with waiting) |', ' | '.join(r.stdout.strip().splitlines()[-3:])[-500:], flush=True)
    return bad

def main(a):
    value = lambda k: a[a.index(k)+1] if k in a else None; skip = [x[5:] for x in a if x.startswith('--no-')]; dry = '--dry' in a; first = value('--from'); j = value('-j')
    T = [x for i, x in enumerate(a) if not x.startswith('-') and (not i or a[i-1] not in ('-j', '--from'))] or region()
    if wrong := [x for x in [*skip, first] if x and x not in [*NEEDS, *BEFORE, *AFTER]]+[s for s in T if s not in region()]: sys.exit(f'no such step or tile: {wrong}')
    if '--before' in a or '--after' in a: return once([s for s in (BEFORE if '--before' in a else AFTER) if s not in skip], dry)
    here = set(T); jobs = [(k, s) for k in NEEDS if k not in skip for s in T if applies(k, s)]; again = later(first) if first else set()
    done = {(k, s) for k in NEEDS for s in T if ok(k, s).exists() and not (k in again and k not in skip)}; todo = [x for x in jobs if x not in done]
    print(len(todo), 'jobs', dict(collections.Counter(k for k, _ in todo)), flush=True)
    if dry: return 0
    for k, s in todo: (LOG/k).mkdir(parents=True, exist_ok=True); ok(k, s).unlink(missing_ok=True)         # so that a run that is broken off can be taken up without --from
    waits = {x: {(d.rstrip('*'), t) for d in NEEDS[x[0]] for t in (around(x[1]) if d[-1] == '*' else [x[1]]) if t in here and d.rstrip('*') not in skip and applies(d.rstrip('*'), t)} for x in todo}
    todo = order(todo, waits); run, bad, took, t0, n0, short = {}, set(), collections.defaultdict(list), time.time(), len(todo), 0
    while todo or run:
        for x, (p, t, lock) in list(run.items()):
            if p.poll() is None: continue
            del run[x]; lock.close(); took[x[0]].append((time.time()-t, x[1]))
            if p.returncode: bad.add(x); print('FAILED', *x, '|', ((LOG/x[0]/f'{x[1]}.txt').read_text().strip().splitlines() or ['no output'])[-1][:200], flush=True)
            else: ok(*x).touch(); done.add(x)
        f = LOG/'follow.workers'; n = int(j or (f.read_text() if f.exists() else 4))
        for x in list(todo):
            if waits[x] & bad: todo.remove(x); bad.add(x); print('SKIPPED', *x, flush=True); continue
            if len(run) >= n or not waits[x] <= done or sum(r[0] == x[0] for r in run) >= HEAVY.get(x[0], 99): continue
            if free() < FREE:
                if not short: print(f'only {free()} % of the memory is free: no further job for now', flush=True)
                short += 1; break
            if not (held := turn()): break
            todo.remove(x); run[x] = (subprocess.Popen(['nice', '-n', '5', sys.executable, '-W', 'ignore', '-m', f'pipeline.{x[0]}', x[1]], cwd=ROOT, stdout=open(LOG/x[0]/f'{x[1]}.txt', 'w'), stderr=subprocess.STDOUT, env=dict(os.environ, PIPELINE_TURN=held[1])), time.time(), held[0])
        time.sleep(.4)
    for k in NEEDS:
        if took[k]: print(f'{k:16s} {len(took[k]):4d} tiles {sum(t for t, _ in took[k]):7.0f} s, slowest {max(took[k])[1]} {max(took[k])[0]:.0f} s')
    print(f'{n0-len(bad)} of {n0} ok in {time.time()-t0:.0f} s; work {sum(t for v in took.values() for t, _ in v):.0f} s; held back for want of memory about {short*.4:.0f} s', flush=True); return len(bad)
if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
