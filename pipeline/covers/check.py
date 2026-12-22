"""python -m pipeline.covers.check   (every tile that has a part): reads covers.bin and checks it against what is drawn."""
import json, numpy as np, shapely
from pipeline.common.grid import OUT, ORIGIN, SRC
from pipeline.covers.pack import PARTS, Tile, samples, shape

h = json.loads((OUT/'covers/covers.json').read_text()); b = (OUT/'covers'/h['file']).read_bytes(); assert len(b) == h['count']*h['stride']
d = np.frombuffer(b, np.dtype({'names': [f[0] for f in h['fields']], 'formats': [f[1] for f in h['fields']], 'offsets': [f[2] for f in h['fields']], 'itemsize': h['stride']}))
x, y, z = (h['origin'][i]+h['scale']*d[k].astype(float) for i, k in enumerate('xyz'))
XY = np.c_[x+ORIGIN[0], ORIGIN[1]-z]
for f in sorted(PARTS.glob('*.npy')):
    t = Tile(f.stem); m = np.flatnonzero(t.mine(XY)); r = d[m]; xy = XY[m]; kind = np.array(h['units']['kind'])[r['kind']]
    L = [dict(xy=p, kind=k, heading=float(a)*360/65536, w=w/50, l=l/50) for p, k, a, w, l in zip(xy, kind, r['heading'], r['w'], r['l'])]
    p, off = samples(L, 7); plane = y[m][:, None]+(off*np.c_[r['sx'], r['sn']][:, None]/200).sum(2)
    gap = plane+.005-t.surface(p.reshape(-1, 2)).reshape(plane.shape)
    drains = xy[kind == 'drain']; dist = t.kerb(drains)[0]
    iron = [shape(i['xy'], i['kind'], i['heading'], i['w']-.01, i['l']-.01) for i in L if i['kind'] != 'patch']
    pa = [shape(i['xy'], i['kind'], i['heading'], i['w'], i['l']) for i in L if i['kind'] == 'patch']
    over = lambda S: int(sum(a < b for a, b in zip(*shapely.STRtree(S).query(S, predicate='intersects'))))
    solid = sum(len(t.solid.query(shapely.points(q), predicate="within")) > 0 for q in xy)
    print(f.stem, 'pieces', len(m), {str(k): int((kind == k).sum()) for k in h['units']['kind']})
    print(f'  drains within 0.3 m of a drawn kerb: {int((dist <= .3).sum())} of {len(drains)} ({(dist <= .3).mean():.1%})')
    print(f'  pieces >3 cm above/below the drawn surface: {int((np.abs(gap) > .03).any(1).sum())} (worst {gap.min()*1000:.0f}..{gap.max()*1000:.0f} mm)')
    print(f'  overlapping pairs: iron {over(iron)}, patches {over(pa)}   centres in a building or water: {solid}')
