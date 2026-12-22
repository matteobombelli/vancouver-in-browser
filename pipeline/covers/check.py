"""python -m pipeline.covers.check [SRC ...]   (default: every published tile): reads each tile's .bin and checks it against what is drawn, and that no built-up street goes without a manhole."""
import sys, json, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.common import parts
from pipeline.common.grid import OUT, ORIGIN, SRC, parse
from pipeline.covers.pack import Tile, samples, shape, SCALE

for src in sys.argv[1:] or sorted(json.loads((OUT/'covers/index.json').read_text())['tiles']):
    r, h = parts.read('covers', src)
    if not len(r): print(src, 'no covers'); continue
    cx, cy, cz = parts.corner(src); x, y, z = cx+SCALE*r['x'].astype(float), cy+SCALE*r['y'].astype(float), cz+SCALE*r['z'].astype(float)
    xy = np.c_[x+ORIGIN[0], ORIGIN[1]-z]; t = Tile(src); e0, n0 = parse(src); kind = np.array(h['units']['kind'])[r['kind']]
    outside = int(((xy[:, 0] < e0-.002) | (xy[:, 0] > e0+SRC+.002) | (xy[:, 1] < n0-.002) | (xy[:, 1] > n0+SRC+.002)).sum()); assert not outside, f'{outside} outside the tile'
    L = [dict(xy=p, kind=k, heading=float(a)*360/65536, w=w/50, l=l/50) for p, k, a, w, l in zip(xy, kind, r['heading'], r['w'], r['l'])]
    p, off = samples(L, 7); plane = y[:, None]+(off*np.c_[r['sx'], r['sn']][:, None]/200).sum(2)
    gap = plane+.005-t.surface(p.reshape(-1, 2)).reshape(plane.shape)
    drains = xy[kind == 'drain']; dist = t.kerb(drains)[0] if len(drains) else np.zeros(0)
    iron = [shape(i['xy'], i['kind'], i['heading'], i['w']-.01, i['l']-.01) for i in L if i['kind'] != 'patch']
    pa = [shape(i['xy'], i['kind'], i['heading'], i['w'], i['l']) for i in L if i['kind'] == 'patch']
    over = lambda S: 0 if not len(S) else int(sum(a < b for a, b in zip(*shapely.STRtree(S).query(S, predicate='intersects'))))
    solid = sum(len(t.solid.query(shapely.points(q), predicate="within")) > 0 for q in xy)
    print(src, 'pieces', len(r), 'outside the tile 0', {str(k): int((kind == k).sum()) for k in h['units']['kind']})
    print(f'  drains within 0.3 m of a drawn kerb: {int((dist <= .3).sum())} of {len(drains)} ({(dist <= .3).sum()/max(len(dist), 1):.1%})')
    print(f'  pieces >3 cm above/below the drawn surface: {int((np.abs(gap) > .03).any(1).sum())} (worst {gap.min()*1000:.0f}..{gap.max()*1000:.0f} mm)')
    print(f'  overlapping pairs: iron {over(iron)}, patches {over(pa)}   centres in a building or water: {solid}')
    st = t.load('city_public_streets'); st = st[~st.streetuse.eq('Rural')]; q = np.concatenate([shapely.get_coordinates(shapely.segmentize(shapely.intersection(g, shapely.box(e0, n0, e0+SRC, n0+SRC)), 25)) for g in st.geometry.values]+[np.zeros((0, 2))]); m = xy[kind == 'manhole']
    if len(q) > 100: near = (cKDTree(np.r_[m, np.zeros((1, 2))]).query(q)[0] < 110).mean(); print(f'  streets within 110 m of a manhole: {near:.0%}'); assert near > .8
