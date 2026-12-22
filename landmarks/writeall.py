"""Writes the named landmarks (or all) in one go; the viewer's index is made once at the end instead of after each. usage: python landmarks/writeall.py [slug ...]"""
import sys, pathlib, runpy, subprocess, traceback, io, contextlib
sys.path[:0] = ['.', 'landmarks']; import kit
ALL = sorted(p.parent.name for p in pathlib.Path('landmarks').glob('*/build.py'))
names = sys.argv[1:] or ALL; run = subprocess.run; bad = []; index = lambda a: isinstance(a, list) and 'pipeline.common.landmarks' in a
subprocess.run = lambda a, *k, **q: None if index(a) else run(a, *k, **q)
for s in names:
    sys.argv = [f'landmarks/{s}/build.py']
    try: runpy.run_path(sys.argv[0], run_name='__main__')
    except Exception: bad.append(s); print('FAILED', s, traceback.format_exc().strip().splitlines()[-1])
subprocess.run = run; r = run([sys.executable, '-m', 'pipeline.common.landmarks']).returncode; print(len(names)-len(bad), 'of', len(names), 'written; index', 'ok' if not r else 'FAILED', '; failed:', bad); sys.exit(bool(bad) or r)
