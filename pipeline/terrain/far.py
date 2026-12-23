"""Terrain level 3: one mesh per 6 km block, used beyond 6 km, from the level 2 heights of the source tiles in it.
usage: python -m pipeline.terrain.far [E_N ...: only the blocks of these source tiles]      after pipeline.terrain.pack"""
import sys, shutil, os, time, numpy as np
from pipeline.common import tiles
from pipeline.common.grid import OUT, WORK, SRC, parse
from pipeline.retaining.mesh import active, triangles
from pipeline.terrain.pack import far, normals
STEP, TOL = 25, 3.                      # metres; a pixel at 6 km is 8 m
def block(e0, n0, names, out):
    m = SRC//STEP; k = tiles.BLOCK//SRC; M = m*k; H = np.full((M+1, M+1), -6.); known = np.zeros((M, M), bool)
    for s in names: e, n = parse(s); i, j = (n-n0)//STEP, (e-e0)//STEP; H[i:i+m+1, j:j+m+1] = far(s)[::2, ::2]; known[i:i+m, j:j+m] = True
    sea = H < 0; must = np.zeros(H.shape, bool)                                   # the coast keeps its line, and so does the edge of what is built
    c = sea[:-1, :-1]+0+sea[1:, :-1]+sea[:-1, 1:]+sea[1:, 1:]; c = (c > 0) & (c < 4)
    K = np.pad(known, 1); edge = K[:-1, :-1]+0+K[1:, :-1]+K[:-1, 1:]+K[1:, 1:]; must |= (edge > 0) & (edge < 4)
    for a in (0, 1):
        for b in (0, 1): must[a:M+a, b:M+b] |= c
    T, _ = triangles(active(H, np.where(sea, 2*TOL, TOL), must)); x = np.arange(M+1.)*STEP; X, Y = (v.ravel() for v in np.meshgrid(x, x)); Z = H.ravel()
    mid = np.c_[Y[T].mean(1), X[T].mean(1)]//STEP; T = T[known[tuple(mid.astype(int).T)]]; N = normals(X, Y, Z, T); use, I = np.unique(T, return_inverse=True); I = I.reshape(-1, 3)
    P = np.c_[X[use], Z[use], -Y[use]]; Nn = np.c_[N[use, 0], N[use, 2], -N[use, 1]]; e = np.concatenate([I[:, :2], I[:, 1:], I[:, [2, 0]]]); key = np.sort(e, 1)@[len(P), 1]; _, at, n = np.unique(key, return_index=True, return_counts=True); a, b = e[at[n == 1]].T          # a skirt hangs from every open edge
    r, J = np.unique(np.r_[a, b], return_inverse=True); c, d = J.reshape(2, -1)+len(P)
    m = {'POSITION': np.r_[P, P[r]-[0, 60, 0]].astype('f4'), 'NORMAL': (np.r_[Nn, Nn[r]]*127).round().astype('i1'), '_WALL': np.zeros((len(P)+len(r), 4), 'u1'), 'indices': np.r_[I, np.c_[a, c, b], np.c_[b, c, d]].astype('u4').ravel()}
    tiles.glb(out/f'{e0}_{n0}.glb', [m], f'{e0}_{n0}', extras={'bits': 16}); print(f'{e0}_{n0}: {len(names)} tiles, {len(m["indices"])//3} triangles, coast and edges {must.mean():.3f}')
def main(names):
    G = {}; key = lambda s: tuple(v//tiles.BLOCK*tiles.BLOCK for v in parse(s))
    for p in sorted((WORK/'nodes/terrain').glob('*.json')): G.setdefault(key(p.stem), []).append(p.stem)
    want = {key(s) for s in names} or set(G); tmp = WORK/'tmp'/f'far_{os.getpid()}'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    for b in want & set(G): block(*b, G[b], tmp)
    tiles.compress(tmp); dst = OUT/'terrain/3'; dst.mkdir(parents=True, exist_ok=True)
    for f in tmp.iterdir(): os.replace(f, dst/f.name)
    shutil.rmtree(tmp); tiles.join('terrain')
if __name__ == '__main__': t = time.time(); main(sys.argv[1:]); print(f'{time.time()-t:.0f} s')
