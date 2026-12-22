"""Check a point layer: python -m pipeline.check.bins viewer/public/tiles/<layer>/<file>.json
Header: {"file","count","stride","fields":[[name,numpy dtype,offset]...],"origin":[x,y,z],"scale":s}. x,y,z fields are world = origin + scale*value."""
import sys, json, pathlib, numpy as np
from pipeline.common.grid import SLICE, SRC, parse, world
p = pathlib.Path(sys.argv[1]); h = json.loads(p.read_text()); b = (p.parent/h['file']).read_bytes()
assert len(b) == h['count']*h['stride'], f"size {len(b)} != {h['count']}*{h['stride']}"
d = np.frombuffer(b, np.dtype({'names': [f[0] for f in h['fields']], 'formats': [f[1] for f in h['fields']], 'offsets': [f[2] for f in h['fields']], 'itemsize': h['stride']}))
w = {k: h['origin'][i]+h['scale']*d[k].astype(float) for i, k in enumerate('xyz')}; e, n = parse(SLICE); x0, _, z1 = world(e, n, 0)
inside = (w['x'] >= x0-1) & (w['x'] <= x0+SRC+1) & (w['z'] <= z1+1) & (w['z'] >= z1-SRC-1)
print('count', h['count'], 'KB', len(b)//1024, 'inside slice %.1f%%' % (100*inside.mean()), 'y range %.1f..%.1f' % (w['y'].min(), w['y'].max())); assert inside.mean() > .99
for f in h['fields'][3:]: print(' ', f[0], d[f[0]].min(), d[f[0]].max())
