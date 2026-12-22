"""Builds what is left of the city: starts every step on a tile as soon as the steps it needs are done there (their .ok files, see city.py).
usage: python -m pipeline.follow [-j N] [--dry]      data/work/logs/follow.workers, if present, holds another N that is read again all the time"""
import sys, time, subprocess
from pipeline.common.grid import ROOT, WORK
from pipeline.common.scan import city
LOG = WORK/'logs'
NEEDS = {'ground.paint': ['buildings.build'], 'trees.pack': ['buildings.build'], 'names.build': ['buildings.build'], 'rooftops.pack': ['buildings.build'], 'balconies.pack': ['buildings.build'],
         'grass.pack': ['ground.paint', 'trees.pack'], 'furniture.pack': ['trees.pack', 'streets.pack'], 'wires.pack': ['furniture.pack'], 'covers.pack': ['furniture.pack'],
         'cars.pack': ['furniture.pack'], 'shops.pack': ['names.build', 'furniture.pack']}
HEAVY = {'trees.pack': 3, 'cars.pack': 3, 'ground.paint': 2, 'grass.pack': 3}     # at most so many of a kind at once (memory)
ok = lambda step, s: LOG/step/f'{s}.ok'
def main(a):
    N = int(a[a.index('-j')+1]) if '-j' in a else 4; T = city(); skip = [x[5:] for x in a if x.startswith('--no-')]; steps = {k: v for k, v in NEEDS.items() if k not in skip}
    for k in steps: (LOG/k).mkdir(parents=True, exist_ok=True)
    todo = [(k, s) for k in steps for s in T if not ok(k, s).exists()]; run, bad, t0, n0 = {}, [], time.time(), len(todo)
    print(n0, 'jobs', {k: sum(x[0] == k for x in todo) for k in steps}, flush=True)
    if '--dry' in a: return
    while todo or run:
        for j, (p, t) in list(run.items()):
            if p.poll() is None: continue
            del run[j]
            if p.returncode: bad.append(j); print('FAILED', *j, '|', ((LOG/j[0]/f'{j[1]}.txt').read_text().strip().splitlines() or ['no output'])[-1][:200], flush=True)
            else: ok(*j).touch()
        f = LOG/'follow.workers'; n = int(f.read_text()) if f.exists() else N
        for j in list(todo):
            if len(run) >= n: break
            if any(not ok(d, j[1]).exists() for d in steps[j[0]] + NEEDS[j[0]]):
                if any((d, j[1]) in bad for d in NEEDS[j[0]]): todo.remove(j); bad.append(j); print('SKIPPED', *j, flush=True)
                continue
            if sum(r[0] == j[0] for r in run) >= HEAVY.get(j[0], 9): continue
            todo.remove(j); run[j] = (subprocess.Popen(['nice', '-n', '5', sys.executable, '-W', 'ignore', '-m', f'pipeline.{j[0]}', j[1]], cwd=ROOT, stdout=open(LOG/j[0]/f'{j[1]}.txt', 'w'), stderr=subprocess.STDOUT), time.time())
        time.sleep(1)
    print(f'{n0-len(bad)} of {n0} ok in {time.time()-t0:.0f} s', flush=True)
if __name__ == '__main__': main(sys.argv[1:])
