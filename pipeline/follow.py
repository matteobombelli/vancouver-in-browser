"""Builds the region: starts every step on a tile as soon as the steps it needs are done there and, where it looks at them, on the tiles around (their .ok files, see city.py). Goes on past a failure.
usage: python -m pipeline.follow [SRC ...] [--from STEP[,STEP]] [--first SRC[,SRC]] [-j N] [--no-STEP ...] [--dry]      without tiles: all of the region
       python -m pipeline.follow --before | --after [--no-STEP ...] [--dry]                  what runs once for the whole region, before the first and after the last tile
--from STEP builds that step and all that need it anew, on this run's tiles only; without it, what is done stays, unless something it needs was made after it.
A step that has made the very same files again (MADE) does not make the ones after it run: its .ok then holds the time of its last real change beside that of the run. After a change of code use --from (or delete the .ok AND the .was, an .ok set aside by a run that was broken off). With a few tiles the ones around are not built.
What moves hangs on the tiles too. A lane knows the lanes of the next tiles by their number, so life.lanes makes a tile's lanes (a bicycle path on a long bridge reads the decks along all of it, so two rings of tiles), life.roads numbers them once those of the tiles around are there, and all are published together: life.publish runs once, after the last life.roads; then life.over (which lanes a crossing goes over) and cars.clear, which read what is published.
With a few tiles these three are left to a run without tiles if lanes around have to be built as well. Trains, boats, aircraft and the places of sounds belong to --after.
-j: jobs at a time (default 4, or the number in data/work/logs/follow.workers, which is read again all the time). They take their turns from pipeline/__init__.py, so TURNS holds here too, and waiting for one is not in the times.
The tiles of --first go before all others. Among the rest the longest chain goes first: of the jobs that could start, the one with the most seconds of work still behind it. No further job starts while less than a quarter of the memory is free (macOS), or while three run and the load of the last minute is above 16 (or the number in data/work/logs/follow.load, read again all the time): other work goes on beside it.
Of the steps that need much memory only a few run at once (HEAVY). On Linux it goes by what each step takes instead (GB): one starts only if, with all that the running ones will still want, 2 GB stay free (or the number in data/work/logs/follow.spare)."""
import fcntl, functools, glob, hashlib, os, subprocess, sys, time, collections
from pipeline.common.grid import ROOT, WORK, OUT, SRC, parse
from pipeline.common.region import region
LOG = WORK/'logs'
NEEDS = {'airport.field': [], 'common.ramps': [], 'buildings.build': ['~common.ramps*'], 'streets.ways': ['common.ramps*', 'buildings.build', 'airport.field*'], 'streets.level': ['streets.ways'], 'retaining.level': ['streets.level'], 'buildings.pack': ['buildings.build', 'retaining.level', 'names.build'], 'terrain.pack': ['retaining.level'], 'water.pack': ['retaining.level'],
         'bridges.build': ['retaining.level'], 'life.painted': ['streets.ways'], 'bridges.pack': ['bridges.build*', 'life.painted**'], 'shoreworks.pack': ['bridges.pack'], 'rooftops.pack': ['buildings.pack'], 'balconies.pack': ['streets.ways', 'buildings.pack'], 'names.build': ['buildings.build'], 'trees.pack': ['streets.ways', 'retaining.level'],
         'streets.pack': ['streets.ways', 'retaining.level'], 'furniture.pack': ['trees.pack', 'streets.pack', 'bridges.build**'], 'wires.pack': ['furniture.pack'], 'covers.pack': ['furniture.pack'], 'pylons.pack': ['retaining.level', 'buildings.build*'], 'shops.pack': ['names.build', 'furniture.pack', 'buildings.pack'],
         'interiors.pack': ['shops.pack'], 'yards.pack': ['shops.pack*', 'trees.pack*', 'covers.pack', 'wires.pack'], 'cars.pack': ['furniture.pack', 'ground.paint', 'bridges.build*'], 'ground.paint': ['yards.pack'], 'ground.pack': ['ground.paint', 'trees.pack', 'buildings.pack'], 'grass.pack': ['ground.paint', 'trees.pack'],
         'lamplight.pack': ['furniture.pack*', 'bridges.build*'], 'airport.pack': ['ground.pack'],
         'life.nature': ['streets.pack', 'wires.pack', 'shoreworks.pack', 'rooftops.pack', 'ground.paint', 'trees.pack'], 'life.lanes': ['cars.pack*', 'bridges.pack**', '~life.walks*'], 'life.roads': ['life.lanes*'], 'life.publish': ['life.roads'], 'life.walks': ['cars.pack*', 'shoreworks.pack*', 'terrain.pack*'],
         'life.over': ['life.walks', 'life.roads*', '~life.publish'], 'cars.clear': ['cars.pack', 'life.roads*', '~life.publish']}
# 'x*' = also on the tiles around, 'x**' = and on those around them: a tile's lanes hold the numbers of its neighbours' lanes, which hang on the tiles round those. '~x' = comes after it, but is not too old when x is newer (a lane ends before the crossing that life.walks has laid there). buildings.build: shapes and style, from the scan; buildings.pack: their feet and `high` on the drawn ground, and the tiles
ONCE, ALL = {'life.publish'}, 'region'                               # runs once, after its need is done on every tile, under this name instead of a tile's
CALL = {'bridges.build': ['bridges.pack', '--decks'], 'bridges.pack': ['bridges.pack', '--lines'], 'life.lanes': ['life.roads', '--lanes'], 'life.roads': ['life.roads', '--number'], 'life.publish': ['life.roads', '--publish'], 'life.over': ['life.walks', '--over']}          # steps that are another module's first or second task: a bridge's lanes hang on the decks and the streets around it
KNOWN = {'common.ramps': 'streets.ways'}                             # ran by hand before it stood here: counts as done where the other has run and it has no log itself, or the whole region would be built again
# never common.cuts: its false finds on steep streets were taken out of data/work/dtm/cuts.npy by hand and would come back
BEFORE = ['furniture.towns', 'names.towns', 'airport.planes', 'airport.models', 'viewer/tools/triangles.mjs', 'places.build', 'life.timetable']      # triangles: trees, furniture and cars read the landmarks as such; made here, or several jobs would write them at once. timetable: only when a new one is there, then --from life.roads,life.walks for the whole region, and --after
AFTER = ['trees.far', 'terrain.far', 'landmarks/writeall.py', 'viewer/tools/far.mjs', 'backdrop.build', 'places.build', 'life.sounds', 'life.rides']      # the landmarks take their foot heights from the finished ground; every layer's own pack joins its tileset. sounds: from the map alone; rides: 15 to 20 minutes
SWEEP = {'life.walks'}                                                 # from the south-west to the north-east: a tile takes over what its west and south neighbours worked out, or has to do that itself
HEAVY = {'trees.pack': 3, 'cars.pack': 4, 'ground.paint': 3, 'grass.pack': 3, 'buildings.build': 3, 'life.lanes': 5}     # at most so many of a kind at once (macOS)
# most memory of a step on a dense tile, in GB, with its helpers; the others stay under OTHER. What a run sees takes their place (usual), and is printed at the end
GB, OTHER = {'yards.pack': 2, 'cars.pack': 2.2, 'bridges.build': 1.8, 'bridges.pack': 1.3, 'life.walks': 1.5, 'buildings.build': 2, 'retaining.level': 2, 'ground.paint': 1.8, 'rooftops.pack': 2.1, 'life.lanes': 1.3, 'life.roads': .5, 'furniture.pack': 1.4, 'streets.pack': 1.3}, 1.
FREE, LOAD, LEAST = 25, 16, 3                                        # per cent of the memory; the load of the last minute, and the jobs that run whatever it is (some steps have several threads)
# seconds on a dense tile, to tell long chains from short ones; steps left out take a few seconds
COST = {'buildings.build': 150, 'cars.pack': 80, 'yards.pack': 72, 'streets.ways': 55, 'ground.paint': 52, 'retaining.level': 38, 'rooftops.pack': 31, 'airport.field': 30, 'ground.pack': 27, 'furniture.pack': 26, 'bridges.build': 65, 'bridges.pack': 30, 'life.painted': 25, 'streets.pack': 50,
        'buildings.pack': 20, 'balconies.pack': 19, 'shops.pack': 17, 'terrain.pack': 17, 'trees.pack': 16, 'streets.level': 14, 'covers.pack': 13, 'shoreworks.pack': 12, 'grass.pack': 8,
        'life.lanes': 60, 'life.roads': 3, 'life.walks': 90}
ok, log, was = (lambda step, s: LOG/step/f'{s}.ok'), (lambda step, s: LOG/step/f'{s}.txt'), (lambda step, s: LOG/step/f'{s}.was')
# all that a step writes for a tile, as far as others read it. Only steps listed here can end as "the same again"; a new file of theirs belongs in here
layer = lambda k: [OUT/k/'{}.bin', WORK/'parts'/k/'{}.json']
MADE = {'furniture.pack': layer('furniture'), 'wires.pack': layer('wires'), 'covers.pack': layer('covers'), 'shops.pack': [*layer('shops'), OUT/'shops/{}.png', WORK/'C6/{}.npz', WORK/'C6/{}_fronts.pkl'], 'yards.pack': [*layer('yards'), WORK/'yards/{}_ground.parquet'],
        'ground.paint': [WORK/'G3'/k for k in ('paint/{}.png', 'class/{}.png', 'weather/{}.png', 'stats/{}.json')]}
def digest(k, s):
    """What the files of a step hold for a tile, or None where that isn't known."""
    F = [str(f).format(s) for f in MADE.get(k, [])]; return [hashlib.md5(open(f, 'rb').read()).hexdigest() if os.path.exists(f) else '' for f in F] or None
def changed(p):
    """When what a step made last changed. An .ok that was touched by hand counts as changed then."""
    at = p.stat().st_mtime; v = p.read_text().split(); return float(v[0]) if len(v) == 2 and abs(float(v[1])-at) < 2 else at
around = lambda s, n=1: [f'{parse(s)[0]+i*SRC}_{parse(s)[1]+j*SRC}' for i in range(-n, n+1) for j in range(-n, n+1)]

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
    while more := {k for k, v in NEEDS.items() if k not in out and any(d.strip('~*') in out for d in v)}: out |= more
    return out

def needs(k, s, wait=False):
    """The jobs that must not be newer than this one; wait: and those it only comes after."""
    return [(d, t) for x in NEEDS[k] if wait or x[0] != '~' for d in [x.strip('~*')] for t in ([ALL] if d in ONCE else region() if s == ALL else around(s, x.count('*'))) if applies(d, t)]
def undone(jobs, anew, out=()):
    """The jobs to run: never done, asked for anew, or older than something they need (or than what is about to be made: that, and `out`)."""
    made = {x: ok(*x).stat().st_mtime for x in jobs if ok(*x).exists()}; new = {x: changed(ok(*x)) for x in {d for x in jobs for d in needs(*x)} if ok(*x).exists()}; out = set(out); jobs = set(jobs)
    made |= {(k, s): 0 for k, s in jobs if k in KNOWN and (k, s) not in made and log(KNOWN[k], s).exists() and not log(k, s).exists()}
    for k in in_order():
        for x in [x for x in jobs if x[0] == k]:
            if k in anew or x not in made or any(d in out or new.get(d, 0) > made[x] for d in needs(*x)): out.add(x)
    return out

def apart(due):
    """Tiles outside this run whose lanes have to be built before all can be published."""
    return sorted(s for k, s in undone([(k, s) for k in ('life.lanes', 'life.roads') for s in region()], (), due)-due if k == 'life.roads')

def call(k, s): m, *more = CALL.get(k, [k]); return [f'pipeline.{m}', *more, *([] if s == ALL else [s])]
def turn():
    """A free turn of pipeline/__init__.py, or None. Its lock goes when the file is closed; the step itself then does not wait."""
    n = int(os.environ.get('TURNS', 4)); (WORK/'tmp').mkdir(parents=True, exist_ok=True)
    if not n: return open(os.devnull), '0'
    for i in range(n):
        f = open(WORK/'tmp'/f'turn{i}.lock', 'w')
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f, str(i)
        except OSError: f.close()

def order(jobs, waits, early=()):
    """Jobs, the one with the longest chain of work behind it first. A tile's share of the seconds goes by its number of buildings."""
    import geopandas as gpd, numpy as np
    b = gpd.read_parquet(WORK/'vec/osm_buildings.parquet', columns=['geometry']).geometry.bounds.to_numpy(); n = collections.Counter(map(tuple, (b[:, :2]//SRC*SRC).astype(int))); then = collections.defaultdict(list); rank = {}
    for x in jobs: [then[d].append(x) for d in waits[x]]
    place = {k: i for i, k in enumerate(in_order())}
    for x in sorted(jobs, key=lambda x: -place[x[0]]): rank[x] = COST.get(x[0], 5)*(1 if x[1] == ALL else .2+min(n[parse(x[1])]/800, 1.5))+max((rank[y] for y in then[x]), default=1e6*(x[1] in early))
    out = sorted(jobs, key=lambda x: -rank[x])
    for k in SWEEP: at = [i for i, x in enumerate(out) if x[0] == k]; [out.__setitem__(i, x) for i, x in zip(at, sorted((out[i] for i in at), key=lambda x: (x[1] not in early, sum(parse(x[1])))))]
    return out
def in_order():
    """The steps so that each comes after all it needs."""
    out = []
    while len(out) < len(NEEDS): out += [k for k in NEEDS if k not in out and all(d.strip('~*') in out for d in NEEDS[k])]
    return out

_seen = [0., 100]
def number(f, usual): f = LOG/f'follow.{f}'; t = f.read_text().strip() if f.exists() else ''; return float(t) if t else usual      # empty for a moment while it is written
def free():
    """Per cent of the memory that is free, as macOS says it."""
    return int(subprocess.run(['memory_pressure'], capture_output=True, text=True).stdout.rsplit(':', 1)[-1].strip().rstrip('%'))
def memory(run, seen):
    """GB each running job holds now, helpers and all (shared pages counted once); seen: the most each has held."""
    kids = collections.defaultdict(list)
    for p in glob.glob('/proc/[0-9]*/stat'):
        try: kids[int(open(p).read().rsplit(')', 1)[1].split()[1])].append(int(p.split('/')[2]))
        except (OSError, IndexError): pass
    def held(p):
        try: own = next(int(l.split()[1]) for l in open(f'/proc/{p}/smaps_rollup') if l.startswith('Pss:'))/2**20
        except (OSError, StopIteration): own = 0
        return own+sum(map(held, kids[p]))
    now = {x: held(p.pid) for x, (p, *_) in run.items()}
    for x, g in now.items(): seen[x] = max(seen.get(x, 0), g)
    return now
def usual(k, run, seen):
    """What a job of this kind takes, in GB: the table's figure, and once five have ended in this run the average of the most each took (dense and empty tiles even out)."""
    ended = [g for x, g in seen.items() if x[0] == k and x not in run]
    return max(sum(ended)/len(ended), .3) if len(ended) > 4 else GB.get(k, OTHER)
def room(run, seen):
    """GB left for more jobs, once all that run have what they usually take."""
    now = memory(run, seen); free = int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1])/2**20
    return free-sum(max(usual(x[0], run, seen)-g, 0) for x, g in now.items() if seen[x] < .9*usual(x[0], run, seen))-number('spare', 2)
def short(jobs):
    """What the machine is short of just now, or ''. The memory is looked up at most every 5 s."""
    if sys.platform != 'linux' and time.time()-_seen[0] > 5: _seen[:] = time.time(), free()
    return f'only {_seen[1]} % of the memory is free' if _seen[1] < FREE else f'the load is {os.getloadavg()[0]:.0f}' if jobs >= LEAST and os.getloadavg()[0] > number('load', LOAD) else ''

def same():
    """True if no timetable has come since the last was read: the same one written again would make every tile number its lanes again."""
    f = WORK/'vec/gtfs_lines.parquet'; return f.exists() and all(os.stat(z).st_ctime < f.stat().st_mtime for z in glob.glob(str(ROOT/'data/raw/translink_gtfs_*/google_transit.zip')))
def once(steps, dry):
    bad = 0
    for s in steps:
        if s == 'life.timetable' and same(): print(s, 'left out: no new one'); continue
        if dry: print(s); continue
        t = time.time(); r = subprocess.run(['node', s, *([str(OUT/'landmarks'), str(WORK/'landmarks')] if 'triangles' in s else [])] if s.endswith('.mjs') else [sys.executable, '-W', 'ignore', *([s] if s.endswith('.py') else ['-m', f'pipeline.{s}'])], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); bad += r.returncode != 0
        print('FAILED' if r.returncode else 'done', s, f'in {time.time()-t:.0f} s (with waiting) |', ' | '.join(r.stdout.strip().splitlines()[-3:])[-500:], flush=True)
    return bad

def main(a):
    value = lambda k: a[a.index(k)+1] if k in a else None; skip = [x[5:] for x in a if x.startswith('--no-')]; dry = '--dry' in a; first = [x for x in (value('--from') or '').split(',') if x]; early = (value('--first') or '').split(','); j = value('-j')
    T = [x for i, x in enumerate(a) if not x.startswith('-') and (not i or a[i-1] not in ('-j', '--from', '--first'))] or region()
    if wrong := [x for x in [*skip, *first] if x not in [*NEEDS, *BEFORE, *AFTER]]+[s for s in T if s not in region()]: sys.exit(f'no such step or tile: {wrong}')
    if '--before' in a or '--after' in a: return once([s for s in (BEFORE if '--before' in a else AFTER) if s not in skip], dry)
    if 'life.publish' in skip: skip += later('life.publish')
    jobs = [(k, s) for k in NEEDS if k not in skip for s in ([ALL] if k in ONCE else T) if applies(k, s)]; again = {k for f in first for k in later(f)}
    due = undone(jobs, again)
    if ('life.publish', ALL) in due and (far := apart(due)): due = {x for x in due if x[0] not in later('life.publish')}; print('left out:', *[k for k in NEEDS if k in later('life.publish')], f'| {len(far)} tiles outside this run need their lanes built first:', *far[:9], *['...'][:len(far) > 9], flush=True)
    todo = [x for x in jobs if x in due]; done = {(k, s) for k in NEEDS for s in T}-due
    print(len(todo), 'jobs', dict(collections.Counter(k for k, _ in todo)), flush=True)
    if dry: return 0
    for k, s in todo:                                             # .ok set aside: so that a run that is broken off can be taken up without --from
        (LOG/k).mkdir(parents=True, exist_ok=True); log(k, s).touch()
        if k in again: ok(k, s).unlink(missing_ok=True); was(k, s).unlink(missing_ok=True)
        elif ok(k, s).exists(): os.replace(ok(k, s), was(k, s))
    def stands(x):
        """Nothing it needs has really changed since it was made."""
        return was(*x).exists() and not any(ok(*d).exists() and changed(ok(*d)) > was(*x).stat().st_mtime for d in needs(*x))
    waits = {x: {d for d in needs(*x, wait=True) if d in due} for x in todo}
    todo = order(todo, waits, early); run, bad, took, t0, n0, held, seen, lin, late = {}, set(), collections.defaultdict(list), time.time(), len(todo), collections.Counter(), {}, sys.platform == 'linux', {}; must, before, spared = set(), {}, collections.Counter()
    while todo or run:
        for x, (p, t, lock) in list(run.items()):
            if p.poll() is None: continue
            del run[x]; lock.close(); took[x[0]].append((time.time()-t, x[1]))
            if p.returncode: bad.add(x); print('FAILED', *x, '|', ((LOG/x[0]/f'{x[1]}.txt').read_text().strip().splitlines() or ['no output'])[-1][:200], flush=True)
            else:
                a, now = before.pop(x, None), time.time(); ok(*x).write_text(f'{changed(was(*x))} {now}' if a and a == digest(*x) else ''); os.utime(ok(*x), (now, now)); was(*x).unlink(missing_ok=True); done.add(x)
        n = int(j or number('workers', 4)); left, tight = None, False; wait = (LOG/'follow.hold').read_text().split() if (LOG/'follow.hold').exists() else []          # steps that shall not start for now, named in that file
        for x in list(todo):
            if x[0] in wait: continue
            if waits[x] & bad: todo.remove(x); bad.add(x); print('SKIPPED', *x, flush=True); continue
            if waits[x] <= done and x not in must:
                if stands(x): os.replace(was(*x), ok(*x)); todo.remove(x); done.add(x); spared[x[0]] += 1; continue
                must.add(x)
            if len(run) >= n or not waits[x] <= done or not lin and sum(r[0] == x[0] for r in run) >= HEAVY.get(x[0], 99): continue
            if why := short(len(run)):
                k = why.split()[0]
                if not held[k]: print(f'{why}: no further job for now', flush=True)
                held[k] += .4; break
            if lin and run:                                           # a smaller job may go before one that doesn't fit; after a minute only if others of its kind are running
                if left is None: left = room(run, seen)
                if (g := usual(x[0], run, seen)) > left:
                    tight = True; late.setdefault(x, time.time())
                    if time.time()-late[x] > 60 and not any(r[0] == x[0] for r in run): break
                    continue
                left -= g
            if not (lock := turn()): break
            if was(*x).exists(): before[x] = digest(*x)
            todo.remove(x); late.pop(x, 0); run[x] = (subprocess.Popen(['nice', '-n', '5', sys.executable, '-W', 'ignore', '-m', *call(*x)], cwd=ROOT, stdout=open(LOG/x[0]/f'{x[1]}.txt', 'w'), stderr=subprocess.STDOUT, env=dict(os.environ, PIPELINE_TURN=lock[1])), time.time(), lock[0])
        held['only'] += .4*tight; time.sleep(.4)
    for k in NEEDS:
        if took[k]: print(f'{k:16s} {len(took[k]):4d} tiles {sum(t for t, _ in took[k]):7.0f} s, slowest {max(took[k])[1]} {max(took[k])[0]:.0f} s'+(f', at most {max(g for x, g in seen.items() if x[0] == k):.1f} GB' if lin and any(x[0] == k for x in seen) else ''))
    if spared: print('not needed after all, since what they hang on came out the same:', dict(spared))
    print(f'{n0-len(bad)} of {n0} ok in {time.time()-t0:.0f} s; work {sum(t for v in took.values() for t, _ in v):.0f} s; held back about {held['only']:.0f} s for want of memory, {held['the']:.0f} s because of the load', flush=True); return len(bad)
if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
