"""Writes the named landmarks (or all), each in a process of its own (several folders have a kit.py or shapes.py), six at a time; the viewer's index is made once at the end instead of after each. usage: python landmarks/writeall.py [slug ...]"""
import sys, json, pathlib, runpy, subprocess
from concurrent.futures import ThreadPoolExecutor
script = lambda s: pathlib.Path('landmarks/yvr-terminal/station.py' if s == 'yvr-station' else f'landmarks/{s}/build.py')
if sys.argv[1:2] == ['--one']:                                                     # one landmark, without the index
    run = subprocess.run; subprocess.run = lambda a, *k, **q: None if isinstance(a, list) and 'pipeline.common.landmarks' in a else run(a, *k, **q)
    f = script(sys.argv[2]); sys.argv = [str(f)]; sys.path[:0] = [str(f.parent)]; runpy.run_path(str(f), run_name='__main__'); sys.exit()
names = sys.argv[1:] or sorted(['yvr-station', *(p.parent.name for p in pathlib.Path('landmarks').glob('*/build.py'))])
def one(s):
    f = pathlib.Path(f'landmarks/{s}/landmark.json'); old = json.loads(f.read_text()) if f.exists() else {}
    r = subprocess.run([sys.executable, '-W', 'ignore', __file__, '--one', s], capture_output=True, text=True); out = (r.stderr if r.returncode else r.stdout).strip().splitlines()
    new = json.loads(f.read_text()) if f.exists() else {}
    if lost := {k: v for k, v in old.items() if k not in new}: (t := f.with_suffix('.tmp')).write_text(json.dumps(new | lost)); t.replace(f)      # notes made by hand (clear, decks) stay; in one move, others may be reading
    print('FAILED' if r.returncode else 'ok', s, '|', out[-1][:200] if out else '', flush=True); return r.returncode
with ThreadPoolExecutor(6) as pool: bad = [s for s, r in zip(names, pool.map(one, names)) if r]
r = subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks']).returncode; print(len(names)-len(bad), 'of', len(names), 'written; index', 'ok' if not r else 'FAILED', '; failed:', bad); sys.exit(bool(bad) or r)
