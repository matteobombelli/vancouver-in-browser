"""Builds the region: starts every step on a tile as soon as the steps it needs are done there and, where it looks at them, on the tiles around (their .ok files, see city.py). Goes on past a failure.
usage: python -m pipeline.follow [SRC ...] [--from STEP[,STEP]] [-j N] [--no-STEP ...] [--dry]      without tiles: all of the region
       python -m pipeline.follow --before | --after [--no-STEP ...] [--dry]                  what runs once for the whole region, before the first and after the last tile
--from STEP builds that step and all that need it anew, on this run's tiles only; without it, what is done stays, unless something it needs was made after it. With a few tiles the ones around are not built.
-j: jobs at a time (default 4, or the number in data/work/logs/follow.workers, which is read again all the time). They take their turns from pipeline/__init__.py, so TURNS holds here too, and waiting for one is not in the times.
The longest chain goes first: of the jobs that could start, the one with the most seconds of work still behind it. No further job starts while less than a quarter of the memory is free, or while three run and the load of the last minute is above 16 (or the number in data/work/logs/follow.load, read again all the time): other work goes on beside it."""
import fcntl, functools, os, subprocess, sys, time, collections
from pipeline.common.grid import ROOT, WORK, OUT, SRC, parse
from pipeline.common.region import region
LOG = WORK/'logs'
NEEDS = {'airport.field': [], 'buildings.build': [], 'streets.ways': ['buildings.build', 'airport.field*'], 'streets.level': ['streets.ways'], 'retaining.level': ['streets.level'], 'buildings.pack': ['buildings.build', 'retaining.level', 'names.build'], 'terrain.pack': ['retaining.level'], 'water.pack': ['retaining.level'],
         'bridges.pack': ['retaining.level'], 'shoreworks.pack': ['bridges.pack'], 'rooftops.pack': ['buildings.pack'], 'balconies.pack': ['streets.ways', 'buildings.pack'], 'names.build': ['buildings.build'], 'trees.pack': ['streets.ways', 'retaining.level'],
         'streets.pack': ['streets.ways', 'retaining.level'], 'furniture.pack': ['trees.pack', 'streets.pack'], 'wires.pack': ['furniture.pack'], 'covers.pack': ['furniture.pack'], 'pylons.pack': ['retaining.level', 'buildings.build*'], 'shops.pack': ['names.build', 'furniture.pack', 'buildings.pack'],
         'interiors.pack': ['shops.pack'], 'yards.pack': ['shops.pack*', 'trees.pack*', 'covers.pack', 'wires.pack'], 'cars.pack': ['furniture.pack', 'ground.paint'], 'ground.paint': ['yards.pack'], 'ground.pack': ['ground.paint', 'trees.pack', 'buildings.pack'], 'grass.pack': ['ground.paint', 'trees.pack'],
         'lamplight.pack': ['furniture.pack*'], 'airport.pack': ['ground.pack'],
         'life.nature': ['streets.pack', 'wires.pack', 'shoreworks.pack', 'rooftops.pack', 'ground.paint', 'trees.pack']}          # 'x*' = also on the tiles around. buildings.build: shapes and style, from the scan; buildings.pack: their feet and `high` on the drawn ground, and the tiles
# never common.cuts: its false finds on steep streets were taken out of data/work/dtm/cuts.npy by hand and would come back
BEFORE = ['furniture.towns', 'names.towns', 'airport.planes', 'airport.models', 'viewer/tools/triangles.mjs', 'places.build']      # triangles: trees, furniture and cars read the landmarks as such; made here, or several jobs would write them at once
AFTER = ['trees.far', 'terrain.far', 'landmarks/writeall.py', 'viewer/tools/far.mjs', 'backdrop.build', 'places.build']      # the landmarks take their foot heights from the finished ground; every layer's own pack joins its tileset
HEAVY = {'trees.pack': 3, 'cars.pack': 3, 'ground.paint': 3, 'grass.pack': 3, 'buildings.build': 3}     # at most so many of a kind at once (memory: buildings.build takes 2.5 GB on a dense tile, cars.pack 3.8)
FREE, LOAD, LEAST = 25, 16, 3                                        # per cent of the memory; the load of the last minute, and the jobs that run whatever it is (some steps have several threads)
# seconds on a dense tile, to tell long chains from short ones; steps left out take a few seconds
COST = {'buildings.build': 150, 'cars.pack': 80, 'yards.pack': 72, 'streets.ways': 55, 'ground.paint': 52, 'retaining.level': 38, 'rooftops.pack': 31, 'airport.field': 30, 'ground.pack': 27, 'furniture.pack': 26, 'bridges.pack': 24, 'streets.pack': 50,
        'buildings.pack': 20, 'balconies.pack': 19, 'shops.pack': 17, 'terrain.pack': 17, 'trees.pack': 16, 'streets.level': 14, 'covers.pack': 13, 'shoreworks.pack': 12, 'grass.pack': 8}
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

def needs(k, s): return [(d.rstrip('*'), t) for d in NEEDS[k] for t in (around(s) if d[-1] == '*' else [s]) if applies(d.rstrip('*'), t)]
def undone(jobs, anew):
    """The jobs to run: never done, asked for anew, or older than something they need (or than what is about to be made)."""
    made = {x: ok(*x).stat().st_mtime for x in {*jobs, *(d for x in jobs for d in needs(*x))} if ok(*x).exists()}; out = set(); jobs = set(jobs)
    for k in in_order():
        for x in [x for x in jobs if x[0] == k]:
            if k in anew or x not in made or any(d in out or made.get(d, 0) > made[x] for d in needs(*x)): out.add(x)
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
def number(f, usual): f = LOG/f'follow.{f}'; t = f.read_text().strip() if f.exists() else ''; return float(t) if t else usual      # empty for a moment while it is written
def short(jobs):
    """What the machine is short of just now, or ''. The memory is looked up at most every 5 s."""
    if time.time()-_seen[0] > 5: _seen[:] = time.time(), int(subprocess.run(['memory_pressure'], capture_output=True, text=True).stdout.rsplit(':', 1)[-1].strip().rstrip('%'))
    return f'only {_seen[1]} % of the memory is free' if _seen[1] < FREE else f'the load is {os.getloadavg()[0]:.0f}' if jobs >= LEAST and os.getloadavg()[0] > number('load', LOAD) else ''

def once(steps, dry):
    bad = 0
    for s in steps:
        if dry: print(s); continue
        t = time.time(); r = subprocess.run(['node', s, *([str(OUT/'landmarks'), str(WORK/'landmarks')] if 'triangles' in s else [])] if s.endswith('.mjs') else [sys.executable, '-W', 'ignore', *([s] if s.endswith('.py') else ['-m', f'pipeline.{s}'])], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); bad += r.returncode != 0
        print('FAILED' if r.returncode else 'done', s, f'in {time.time()-t:.0f} s (with waiting) |', ' | '.join(r.stdout.strip().splitlines()[-3:])[-500:], flush=True)
    return bad

def main(a):
    value = lambda k: a[a.index(k)+1] if k in a else None; skip = [x[5:] for x in a if x.startswith('--no-')]; dry = '--dry' in a; first = [x for x in (value('--from') or '').split(',') if x]; j = value('-j')
    T = [x for i, x in enumerate(a) if not x.startswith('-') and (not i or a[i-1] not in ('-j', '--from'))] or region()
    if wrong := [x for x in [*skip, *first] if x not in [*NEEDS, *BEFORE, *AFTER]]+[s for s in T if s not in region()]: sys.exit(f'no such step or tile: {wrong}')
    if '--before' in a or '--after' in a: return once([s for s in (BEFORE if '--before' in a else AFTER) if s not in skip], dry)
    jobs = [(k, s) for k in NEEDS if k not in skip for s in T if applies(k, s)]; again = {k for f in first for k in later(f)}
    due = undone(jobs, again); todo = [x for x in jobs if x in due]; done = {(k, s) for k in NEEDS for s in T}-due
    print(len(todo), 'jobs', dict(collections.Counter(k for k, _ in todo)), flush=True)
    if dry: return 0
    for k, s in todo: (LOG/k).mkdir(parents=True, exist_ok=True); ok(k, s).unlink(missing_ok=True)         # so that a run that is broken off can be taken up without --from
    waits = {x: {d for d in needs(*x) if d in due} for x in todo}
    todo = order(todo, waits); run, bad, took, t0, n0, held = {}, set(), collections.defaultdict(list), time.time(), len(todo), collections.Counter()
    while todo or run:
        for x, (p, t, lock) in list(run.items()):
            if p.poll() is None: continue
            del run[x]; lock.close(); took[x[0]].append((time.time()-t, x[1]))
            if p.returncode: bad.add(x); print('FAILED', *x, '|', ((LOG/x[0]/f'{x[1]}.txt').read_text().strip().splitlines() or ['no output'])[-1][:200], flush=True)
            else: ok(*x).touch(); done.add(x)
        n = int(j or number('workers', 4))
        for x in list(todo):
            if waits[x] & bad: todo.remove(x); bad.add(x); print('SKIPPED', *x, flush=True); continue
            if len(run) >= n or not waits[x] <= done or sum(r[0] == x[0] for r in run) >= HEAVY.get(x[0], 99): continue
            if why := short(len(run)):
                k = why.split()[0]
                if not held[k]: print(f'{why}: no further job for now', flush=True)
                held[k] += .4; break
            if not (lock := turn()): break
            todo.remove(x); run[x] = (subprocess.Popen(['nice', '-n', '5', sys.executable, '-W', 'ignore', '-m', f'pipeline.{x[0]}', x[1]], cwd=ROOT, stdout=open(LOG/x[0]/f'{x[1]}.txt', 'w'), stderr=subprocess.STDOUT, env=dict(os.environ, PIPELINE_TURN=lock[1])), time.time(), lock[0])
        time.sleep(.4)
    for k in NEEDS:
        if took[k]: print(f'{k:16s} {len(took[k]):4d} tiles {sum(t for t, _ in took[k]):7.0f} s, slowest {max(took[k])[1]} {max(took[k])[0]:.0f} s')
    print(f'{n0-len(bad)} of {n0} ok in {time.time()-t0:.0f} s; work {sum(t for v in took.values() for t, _ in v):.0f} s; held back about {held['only']:.0f} s for want of memory, {held['the']:.0f} s because of the load', flush=True); return len(bad)
if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
