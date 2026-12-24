"""python -m pipeline.pylons.check SRC [...]   Reads the published files, not the packer's memory: feet on the drawn ground, wires clear of ground and roofs, every wire held at both ends, also across the tiles' edges."""
import json, sys, numpy as np, shapely
from functools import lru_cache
from scipy.spatial import cKDTree
from pipeline.common import parts
from pipeline.common.grid import ORIGIN, OUT, SRC, parse
from pipeline.common.ground import height
from pipeline.common.scan import read
from pipeline.pylons.lines import tile
from pipeline.pylons.pack import AROUND, GUY, KINDS, LINE, POST, SHIELD, SLACK, STRING, T, THIN, W, floors, roofs

@lru_cache(None)
def tables(src):
    own = json.loads((OUT/'pylons/index.json').read_text())['tiles'].get(src)
    if not own: return np.zeros(0, T), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, W)
    b = (OUT/'pylons'/f'{src}.bin').read_bytes(); assert len(b) == own['towers']*T.itemsize+own['wires']*W.itemsize, f'{src}: size'; t = np.frombuffer(b, T, own['towers']); w = np.frombuffer(b, W, own['wires'], own['towers']*T.itemsize); return t, place(src, w['a']), place(src, w['b']), w
def place(src, p): x, _, z = parts.corner(src); p = p/100; return np.c_[p[:, 0]+x+ORIGIN[0], ORIGIN[1]-p[:, 2]-z, p[:, 1]]
def ground(P):
    T_ = np.array([tile(p) for p in P]); out = floors(P)
    for t in np.unique(T_):
        if t in AROUND: k = T_ == t; out[k] = height(t)(*P[k].T)
    return out

def roof(p): c = read((p[0]-1.5, p[1]-1.5, p[0]+1.5, p[1]+1.5)); return (c.z > p[2]+1.5).sum() > 4          # the scan has something over the wire here: it runs through, not over a lower part

def check(src):
    t, A, B, w = tables(src); bad = []
    if len(t):
        P = place(src, t['p']); kind = t['kind']; c, s = np.cos(t['yaw']/65536*2*np.pi), np.sin(t['yaw']/65536*2*np.pi); feet, at = [], []
        for i in range(len(t)):
            f = t['foot'][i]/20; off = [(-f, -f), (f, -f), (f, f), (-f, f)] if kind[i] in (KINDS['lattice'], KINDS['mast']) else [(v/10, 0) for v in t['posts'][i][:t['flags'][i] >> 1]] if kind[i] == KINDS['frame'] else [(t['arm'][i][0]['l']/-10., 0), (t['arm'][i][0]['r']/10, 0)] if kind[i] == KINDS['gantry'] else [(0, 0)]
            for j, (u, v) in enumerate(off): feet.append((P[i, 0]+u*c[i]+v*s[i], P[i, 1]-u*s[i]+v*c[i])); at.append(P[i, 2]+t['legs'][i][j]/10)
        d = np.array(at)-ground(np.array(feet)); n = int((np.abs(d) > .35).sum()); print(f'{src}: {len(t)} supports, {len(d)} feet, off the ground by {np.abs(d).max():.2f} m at most, {n} by over 0.35 m'); bad += ['feet']*int(n > 0)
    run = np.isin(w['type'], (LINE, THIN, SHIELD, SLACK)); q = np.linspace(0, 1, 41)
    if run.any():
        a, b, sag = A[run], B[run], w['sag'][run]/100; S = a[:, None]+(b-a)[:, None]*q[None, :, None]; S[:, :, 2] -= 4*sag[:, None]*q*(1-q); X = S.reshape(-1, 3); free = X[:, 2]-ground(X[:, :2]); r = free.reshape(S.shape[:2]).min(1)
        print(f'  {run.sum()} wires, lowest {r.min():.1f} m over the ground, {(r < 5.5).sum()} below 5.5 m', [tuple(int(v) for v in S[i, S[i, :, 2].argmin(), :2]) for i in np.flatnonzero(r < 5.5)[:3]]); bad += ['wire in the ground']*int(r.min() < 1)
        hit = set()
        for h in {tile(p) for p in X[:, :2]} & AROUND:
            tree, top = roofs(h)
            if len(top): i, j = tree.query(shapely.points(X[:, :2]), predicate='within'); m = X[i, 2] < top[j]; hit |= {(h, int(b_)) for a_, b_ in zip(i[m], j[m]) if roof(X[a_])}
        print('  through a building:', len(hit), [(h, *(int(v) for v in roofs(h)[0].geometries[j].centroid.coords[0]), round(float(roofs(h)[0].geometries[j].area)), round(float(roofs(h)[1][j]), 1)) for h, j in sorted(hit)[:4]]); bad += ['building']*bool(hit)
    line = np.isin(w['type'], (LINE, THIN))
    if line.any():                                             # what holds a wire is stored in the tile of its support, often another one than the wire's
        e, n = parse(src); hold = [np.zeros((0, 3))]; missing = set()
        E = np.r_[A[line], B[line]]
        for t_ in {f'{e+i*SRC}_{n+j*SRC}' for i in (-1, 0, 1) for j in (-1, 0, 1)}:
            _, a, b, v = tables(t_); k = np.isin(v['type'], (STRING, POST)); hold += [a[k], b[k]]
            if not len(v) and any(tile(p) == t_ for p in E[:, :2]): missing.add(t_)
        d = cKDTree(np.concatenate(hold)).query(E)[0]; known = np.array([tile(p) not in missing for p in E[:, :2]]); cross = np.array([tile(p) != src for p in E[:, :2]]); print(f'  {len(E)} wire ends, {cross.sum()} in another tile; not held within 3 cm: {(d[known] > .03).sum()}', f'(not built yet: {sorted(missing)})' if missing else ''); bad += ['ends']*int((d[known] > .03).any())
    return bad

if __name__ == '__main__':
    out = {s: b for s in sys.argv[1:] if (b := check(s))}; print('wrong:', out or 'nothing'); sys.exit(bool(out))
