"""Runs one step on many source tiles, several at a time, and says what failed.
usage: python -m pipeline.city STEP [SRC ...] [-j N] [--missing]      e.g.  python -m pipeline.city buildings.build -j 4
Without tiles: every tile of the region (pipeline.common.region); --town nv: only those of city, ubc, nv or ri. --missing: only those whose last run of this step failed or never happened. Logs: data/work/logs/STEP/SRC.txt"""
import sys, subprocess, time, resource
from concurrent.futures import ThreadPoolExecutor
from pipeline.common.grid import ROOT, WORK
from pipeline.common.region import region, town
def main(a):
    j = int(a[a.index('-j')+1]) if '-j' in a else 3; missing = '--missing' in a; only = a[a.index('--town')+1] if '--town' in a else None; pos = [x for i, x in enumerate(a) if not x.startswith('-') and (not i or a[i-1] not in ('-j', '--town'))]
    if not pos: sys.exit('usage: python -m pipeline.city STEP [SRC ...] [-j N] [--missing] [--town city|ubc|nv|ri]      all steps in order: python -m pipeline.follow')
    step, names = pos[0], pos[1:] or [s for s in region() if only in (None, town(s))]
    logs = WORK/'logs'/step; logs.mkdir(parents=True, exist_ok=True); ok = lambda s: (logs/f'{s}.ok').exists(); names = [s for s in names if not (missing and ok(s))]; T = time.time()
    def one(s):
        t = time.time(); (logs/f'{s}.ok').unlink(missing_ok=True)
        with open(logs/f'{s}.txt', 'w') as f: r = subprocess.run([sys.executable, '-W', 'ignore', '-m', f'pipeline.{step}', s, *[x for x in a if x.startswith('--') and x not in ('--missing', '--town')]], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
        if not r: (logs/f'{s}.ok').touch()
        return s, r, time.time()-t
    with ThreadPoolExecutor(j) as pool: out = list(pool.map(one, names))
    bad = [s for s, r, _ in out if r]; slow = sorted(out, key=lambda x: -x[2])[:3]
    print(f'{step}: {len(out)-len(bad)} of {len(out)} ok in {time.time()-T:.0f} s; slowest', ', '.join(f'{s} {t:.0f} s' for s, _, t in slow))
    for s in bad: print('FAILED', s, '|', ((logs/f'{s}.txt').read_text().strip().splitlines() or ['no output'])[-1][:200])
    sys.exit(bool(bad))
if __name__ == '__main__': main(sys.argv[1:])
