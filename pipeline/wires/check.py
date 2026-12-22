"""python -m pipeline.wires.check [SRC]   (reads the packed .bin, not the packer's memory)"""
import sys, json, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import OUT, ORIGIN, SLICE
from pipeline.wires.pack import Tile, furniture_poles, CONTACT, SPAN, POWER, PHONE, DROP

src = sys.argv[1] if len(sys.argv) > 1 else SLICE
h = json.loads((OUT/'wires/wires.json').read_text())['tiles'][src]; b = (OUT/'wires'/f'{src}.bin').read_bytes()
V = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('type', 'u1'), ('next', 'u1')]), h['vertices'])
Q = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('kind', 'u1'), ('yaw', 'u1'), ('h', 'u1'), ('pad', 'u1')]), h['poles'], h['vertices']*8)
def mapxyz(p): w = np.array(h['origin'])+h['scale']*p.astype(float); return np.c_[w[:, 0]+ORIGIN[0], ORIGIN[1]-w[:, 2], w[:, 1]]
P, t = mapxyz(V['p']), Tile(src)
i = np.flatnonzero(V['next']); A, B, typ = P[i], P[i+1], V['type'][i]
# contact wire height over the drawn road, sampled along every segment
u = np.linspace(0, 1, 9)[:, None, None]; c = typ == CONTACT; S = (A[c]+(B[c]-A[c])*u).reshape(-1, 3)
dz = S[:, 2]-t.G(S[:, :2])
print(f'contact height above road: min {dz.min():.2f} max {dz.max():.2f}, outside 5.3-5.8: {int(((dz < 5.3) | (dz > 5.8)).sum())} of {len(S)} samples')
hit = np.unique(t.coret.query(shapely.linestrings(np.stack([A[:, :2], B[:, :2]], 1)), predicate='intersects')[0])
print('segments through a building footprint (0.15 m wall allowance):', len(hit), {int(k): int((typ[hit] == k).sum()) for k in np.unique(typ[hit])}, 'of', len(A))
d0 = B[:, :2]-A[:, :2]; d0 /= np.maximum(np.hypot(*d0.T), 1e-9)[:, None]
pair = c[:-1] & c[1:] & (i[1:] == i[:-1]+1)
ang = np.degrees(np.arccos(np.clip((d0[:-1]*d0[1:]).sum(1), -1, 1)))[pair]
print(f'contact kinks over 25 deg: {int((ang > 25).sum())} (largest {ang.max():.1f})')
starts = np.r_[0, np.flatnonzero(V['next'] == 0)[:-1]+1]; ends = np.flatnonzero(V['next'] == 0)
F, _ = furniture_poles(); poles = cKDTree(np.r_[F, mapxyz(Q['p'])[:, :2]]); edge = shapely.STRtree(shapely.boundary(t.fp))
def held(p, r): return poles.query(p)[0] < r or len(edge.query(shapely.Point(p), predicate='dwithin', distance=.4)) > 0
for name, types, r in (('span wires', [SPAN], .4), ('power and telephone spans', [POWER, PHONE], 1.3), ('service drops (pole end)', [DROP], .4)):
    k = [(s, e) for s, e in zip(starts, ends) if V['type'][s] in types]
    pts = [s for s, _ in k]+([] if types == [DROP] else [e for _, e in k])
    print(f'{name}: {len(k)}, ends without an anchor: {sum(not held(P[v, :2], r) for v in pts)}')
road = shapely.contains_xy(t.closed, *mapxyz(Q['p'])[:, :2].T)
print(f'poles added here: {len(Q)} (wood {int((Q["kind"] == 0).sum())}, transformers {int((Q["kind"] == 1).sum())}, steel {int((Q["kind"] == 2).sum())}); in a carriageway: {int(road.sum())}')
hang = cKDTree(P[i[typ == 2], :2]); d = hang.query(S[:, :2])[0]
print(f'contact wire to nearest hanger: median {np.median(d):.1f} m, over 25 m (a span over 50 m) {100*(d > 25).mean():.1f} %, worst {d.max():.0f} m')
