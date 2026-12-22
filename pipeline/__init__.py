"""At most four steps work at the same time on this computer, whoever starts them; the others wait here for a turn. More would only push each other out of memory.
A step's own helpers belong to its turn. TURNS=8 raises the limit (a quiet machine), TURNS=0 lifts it."""
import os, sys, time
def _turn(limit):
    a = sys.orig_argv; step = a[a.index('-m')+1] if '-m' in a[:-1] else ''
    if not limit or not step.startswith('pipeline.') or 'PIPELINE_TURN' in os.environ or step in ('pipeline.city', 'pipeline.follow', 'pipeline.whole') or 'fetch' in step: return
    import fcntl, pathlib
    tmp = pathlib.Path(__file__).resolve().parents[1]/'data/work/tmp'; tmp.mkdir(parents=True, exist_ok=True); t = time.time(); said = False
    while True:
        for i in range(limit):
            f = open(tmp/f'turn{i}.lock', 'w')
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError: f.close(); continue
            os.environ['PIPELINE_TURN'] = str(i); globals()['_held'] = f; return
        if time.time()-t > 15 and not said: said = True; print(f'({step} waits for a turn: {limit} other steps are at work)', file=sys.stderr, flush=True)
        time.sleep(.4)
for _k in ('OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '2')
try: _turn(int(os.environ.get('TURNS', 4)))
except (ImportError, ValueError): pass
