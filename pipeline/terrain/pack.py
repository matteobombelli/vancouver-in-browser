"""Ground points -> terrain GLBs (LOD0: 500 m leaves at 2.5 m spacing, LOD1: source tile at 12.5 m). usage: python -m pipeline.terrain.pack SRC"""
import sys, numpy as np, laspy
from scipy.ndimage import distance_transform_edt, gaussian_filter
from pipeline.common.grid import RAW, OUT, SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
def dtm(src, r=1.0):
    e0, n0 = parse(src); N = int(SRC/r)+1; f = laspy.read(RAW/'slice_las'/f'{src}.las'); c = np.asarray(f.classification); m = (c == 2) | (c == 9)
    i = np.clip(((np.asarray(f.y)[m]-n0)/r).round().astype(int), 0, N-1); j = np.clip(((np.asarray(f.x)[m]-e0)/r).round().astype(int), 0, N-1); z = np.asarray(f.z)[m]
    s = np.zeros((N, N)); k = np.zeros((N, N)); np.add.at(s, (i, j), z); np.add.at(k, (i, j), 1); g = np.where(k > 0, s/np.maximum(k, 1), np.nan)
    ix = distance_transform_edt(np.isnan(g), return_distances=False, return_indices=True); hole = np.isnan(g); g = g[tuple(ix)]; return np.where(hole, gaussian_filter(g, 4), g)
def grid(G, name, step, size, skirt):
    e0, n0 = parse(name); n = int(round(size/step))+1; H = G; x = np.arange(n)*step; X, Y = np.meshgrid(x, x); P = np.stack([X, H, -Y], -1).reshape(-1, 3)
    gy, gx = np.gradient(H, step); Nn = np.stack([-gx, np.ones_like(H), gy], -1).reshape(-1, 3); Nn /= np.linalg.norm(Nn, axis=1)[:, None]
    a = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel(); I = np.c_[a, a+1, a+n+1, a, a+n+1, a+n]
    ring = np.r_[np.arange(n), np.arange(1, n)*n+n-1, (n-1)*n+np.arange(n-2, -1, -1), np.arange(n-2, 0, -1)*n]; k = len(ring); base = len(P); S = P[ring]-[0, skirt, 0]; q = np.roll(np.arange(k), -1)
    J = np.r_[np.c_[ring, base+np.arange(k), ring[q]], np.c_[ring[q], base+np.arange(k), base+q]]
    return {'POSITION': np.r_[P, S].astype('f4'), 'NORMAL': (np.r_[Nn, Nn[ring]]*127).round().astype('i1'), 'indices': np.r_[I.reshape(-1, 3), J].astype('u4').ravel()}
def run(src):
    G = dtm(src); e0, n0 = parse(src); out = OUT/'terrain'; kids = []
    from scipy.ndimage import map_coordinates
    samp = lambda name, step, size: map_coordinates(G, np.meshgrid(np.arange(int(round(size/step))+1)*step+parse(name)[1]-n0, np.arange(int(round(size/step))+1)*step+parse(name)[0]-e0, indexing='ij'), order=1, mode='nearest')
    for n in leaves(src):
        m = grid(samp(n, 2.5, LEAF), n, 2.5, LEAF, 5); tiles.glb(out/'0'/f'{n}.glb', [m], n); o = np.array(corner(n)); kids.append(tiles.node(m['POSITION'].min(0)+o, m['POSITION'].max(0)+o, 0, f'0/{n}.glb'))
    m = grid(samp(src, 12.5, SRC), src, 12.5, SRC, 20); tiles.glb(out/'1'/f'{src}.glb', [m], src); o = np.array(corner(src)); return tiles.node(m['POSITION'].min(0)+o-[0, 5, 0], m['POSITION'].max(0)+o, 3, f'1/{src}.glb', kids)
if __name__ == '__main__': tiles.tileset(OUT/'terrain/tileset.json', run(sys.argv[1])); tiles.compress(OUT/'terrain')
