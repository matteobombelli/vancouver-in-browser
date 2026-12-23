"""python -m pipeline.wires.check SRC [...]   (reads the published .bin, not the packer's memory)"""
import sys, json, numpy as np, shapely
from scipy.spatial import cKDTree
from pipeline.common import parts
from pipeline.common.grid import OUT, ORIGIN, SRC
from pipeline.wires.pack import Tile, furniture_poles, CONTACT, SPAN, POWER, PHONE, DROP

def check(src):
    f = OUT/'wires'/f'{src}.bin'
    if not f.exists(): print(src, 'no wires'); return
    h = json.loads((OUT/'wires/index.json').read_text()); own = h['tiles'][src]; b = f.read_bytes()
    V = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('type', 'u1'), ('next', 'u1')]), own['vertices'])
    Q = np.frombuffer(b, np.dtype([('p', '<u2', 3), ('kind', 'u1'), ('yaw', 'u1'), ('h', 'u1'), ('flags', 'u1')]), own['poles'], own['vertices']*8)
    cx, cy, cz = parts.corner(src); origin = np.array([cx-h['pad'], cy, cz-h['pad']])
    def mapxyz(p): w = origin+h['scale']*p.astype(float); return np.c_[w[:, 0]+ORIGIN[0], ORIGIN[1]-w[:, 2], w[:, 1]]
    P, t = mapxyz(V['p']), Tile(src)
    i = np.flatnonzero(V['next']); A, B, typ = P[i], P[i+1], V['type'][i]
    inside = lambda q, m=.05: (q[:, 0] >= t.e0-m) & (q[:, 0] <= t.e0+SRC+m) & (q[:, 1] >= t.n0-m) & (q[:, 1] <= t.n0+SRC+m)
    out = dict(poles=int((~inside(mapxyz(Q['p'])[:, :2])).sum()), contact=int((~(inside(A[:, :2]) & inside(B[:, :2])) & (typ == CONTACT)).sum()),
               lines=int((~inside((A+B)[:, :2]/2, 1.1) & np.isin(typ, [POWER, PHONE])).sum()), drops=int((~inside(A[:, :2]) & (typ == DROP)).sum()),
               span_wires=int((~inside((A+B)[:, :2]/2, 40) & (typ == SPAN)).sum()))
    print(src, 'outside its own tile:', out); assert not any(out.values())
    F, _ = furniture_poles(t)
    # contact wire height over the drawn road, sampled along every segment
    u = np.linspace(0, 1, 9)[:, None, None]; c = typ == CONTACT; S = (A[c]+(B[c]-A[c])*u).reshape(-1, 3)
    dz = S[:, 2]-t.G(S[:, :2])
    if len(S): print(f'contact height above road: min {dz.min():.2f} max {dz.max():.2f}, outside 5.3-5.8: {int(((dz < 5.3) | (dz > 5.8)).sum())} of {len(S)} samples')
    hit = np.unique(t.coret.query(shapely.linestrings(np.stack([A[:, :2], B[:, :2]], 1)), predicate='intersects')[0])
    tall = np.unique(t.tall.query(shapely.linestrings(np.stack([A[:, :2], B[:, :2]], 1)), predicate='intersects')[0]); tall = tall[typ[tall] != DROP]
    print('wires through a building of 9 m or more (service drops apart):', len(tall), 'of', len(A))
    print('segments through a building footprint (0.15 m wall allowance):', len(hit), {int(k): int((typ[hit] == k).sum()) for k in np.unique(typ[hit])}, 'of', len(A))
    d0 = B[:, :2]-A[:, :2]; d0 /= np.maximum(np.hypot(*d0.T), 1e-9)[:, None]
    pair = c[:-1] & c[1:] & (i[1:] == i[:-1]+1)
    ang = np.degrees(np.arccos(np.clip((d0[:-1]*d0[1:]).sum(1), -1, 1)))[pair]
    print(f'contact kinks over 25 deg: {int((ang > 25).sum())} (largest {ang.max(initial=0):.1f})')
    starts = np.r_[0, np.flatnonzero(V['next'] == 0)[:-1]+1]; ends = np.flatnonzero(V['next'] == 0)
    poles = cKDTree(np.r_[F, mapxyz(Q['p'])[:, :2], np.zeros((1, 2))]); edge = shapely.STRtree(shapely.boundary(t.fp))
    def held(p, r): return not inside(p[None])[0] or poles.query(p)[0] < r or len(edge.query(shapely.Point(p), predicate='dwithin', distance=.4)) > 0
    for name, types, r in (('span wires', [SPAN], .4), ('power and telephone spans', [POWER, PHONE], 1.3), ('service drops (pole end)', [DROP], .4)):
        k = [(s, e) for s, e in zip(starts, ends) if V['type'][s] in types]
        pts = [s for s, _ in k]+([] if types == [DROP] else [e for _, e in k])
        print(f'{name}: {len(k)}, ends without an anchor: {sum(not held(P[v, :2], r) for v in pts)}')
    wood = mapxyz(Q['p'])[:, :2]; road = shapely.contains_xy(t.closed, *wood.T); drive = shapely.contains_xy(t.drive.buffer(-.02), *wood.T)
    filled = int(((Q['flags'] & 1 > 0) & (Q['kind'] == 0)).sum())
    print(f'poles added here: {len(Q)} (wood {int((Q["kind"] == 0).sum())} of which filled in {filled}, transformers {int((Q["kind"] == 1).sum())}, steel {int((Q["kind"] == 2).sum())}); in a carriageway: {int(road.sum())}; on a lane\'s driving surface: {int(drive.sum())}')
    assert not road.any() and not drive.any()
    st = t.load('towns_streets'); st = st[st.wired.fillna(False).astype(bool)]; p = np.concatenate([shapely.get_coordinates(shapely.segmentize(shapely.intersection(g, shapely.box(t.e0, t.n0, t.e0+SRC, t.n0+SRC)), 20)) for g in st.geometry.values]+[np.zeros((0, 2))])
    if len(p) > 50:                                                   # the towns' older streets: poles all along
        near = (cKDTree(np.r_[F, wood, np.zeros((1, 2))]).query(p)[0] < 50).mean(); print(f'streets with overhead wires in the towns: {near:.0%} of their length within 50 m of a pole'); assert near > .8
    if not (typ == 2).any(): return
    hang = cKDTree(P[i[typ == 2], :2]); d = hang.query(S[:, :2])[0]
    print(f'contact wire to nearest hanger: median {np.median(d):.1f} m, over 25 m (a span over 50 m) {100*(d > 25).mean():.1f} %, worst {d.max():.0f} m')

for s in sys.argv[1:]: check(s)
