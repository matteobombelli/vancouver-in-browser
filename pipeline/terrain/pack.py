"""The ground of a tile as meshes: level 0 = nine 500 m leaves on the 2.5 m nodes of pipeline.retaining.level, walls included; levels 1 and 2 = the whole tile, coarser.
Triangles are as large as the tolerance allows (pipeline/retaining/mesh.py). usage: python -m pipeline.terrain.pack SRC      after pipeline.retaining.level; pipeline.terrain.far makes level 3"""
import os, subprocess, sys, numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
import shapely
from pipeline.common.ground import DIR, dtm, level
from pipeline.retaining.mesh import active, triangles, turn, turned
from pipeline.common.grid import ROOT, SRC, LEAF, WORK, parse, leaves, corner
from pipeline.common import tiles
from pipeline.common.landmarks import over
from pipeline.water.mask import masks
from pipeline.water.ponds import ponds
from pipeline.water.rivers import bed
from pipeline.shoreworks.shore import decks, floats, walls, raster, openwater, wet, terrace
def shore(src):
    """Signed distance to the coast (+ in the sea), its gradient, the distance to land, and the sea as the masks have it (on an edge or corner that tiles share: where all of them do)."""
    w = masks(src)[0]; known = w.copy(); e0, n0 = parse(src); own, other = {-1: 0, 0: slice(None), 1: -1}, {-1: -1, 0: slice(None), 1: 0}
    for a, b in ((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b):
        t = f'{e0+a*SRC}_{n0+b*SRC}'
        if (WORK/'water'/f'{t}.npz').exists(): known[own[b], own[a]] &= masks(t)[0][other[b], other[a]]
    # decks on piles are meshes, not land, and nothing under a floating dock is land either
    w = wet(w, src) | (raster([p for p, _ in floats(src)[0]]) & (dtm(src) < 1.6)); off = distance_transform_edt(w) if w.any() else np.zeros(w.shape); on = distance_transform_edt(~w) if not w.all() else np.zeros(w.shape)
    sd = gaussian_filter(np.where(w, off-.5, .5-on) if w.any() else np.full(w.shape, -99.), 1.2); return sd, np.gradient(sd), off, known
def beds(src, G):
    """Where a lake or pond is, the height of its bed; elsewhere very high. Never below the drawn sea (0.29 m), or that would show in the low land around it, where a coarse triangle comes up from the bed."""
    e0, n0 = parse(src); B = np.full((SRC+1, SRC+1), 1e4)
    for p, level, pool in ponds(src):
        if not pool: B[raster([translate(p, -e0, -n0)])] = max(level-.9, .36)
    P = over(src)
    if P: k = raster([p.buffer(-.8) for p in P]); B[k] = np.maximum(G[k]-.6, .45)
    return np.minimum(B, bed(src, G))
def grid(G, S, step, Z, B, land=None):
    """Regular grid whose vertices near the coast are slid onto it; vertices in the sea are sunk below it. land: known heights of the nodes. -> x, y, height, normals of the land, True where a node was slid."""
    n = int(round(SRC/step))+1; x = np.arange(n)*step; X, Y = np.meshgrid(x, x)
    at = lambda A, X, Y: map_coordinates(A, [Y, X], order=1, mode='nearest')
    sd, (gy, gx), off, known = S; s, dx, dy = at(sd, X, Y), at(gx, X, Y), at(gy, X, Y)
    snap = np.abs(s) < .48*step; t = np.where(snap, s/np.maximum(dx*dx+dy*dy, .25), 0); mx, my = -t*dx, -t*dy; ex, ey = (X < .1) | (X > SRC-.1), (Y < .1) | (Y > SRC-.1)      # tile edges stay straight
    mx[ex] = 0; my[ey] = 0; k = np.minimum(1, .48*step/np.maximum(np.hypot(mx, my), 1e-9)); PX, PY = X+mx*k, Y+my*k
    sea = (s > 0) & ~snap; u = np.clip(at(off, PX, PY)/15, 0, 1); L = np.maximum(at(G, PX, PY), .45)
    if land is not None: L = np.where(snap, L, land)
    H = np.where(sea, -1-5*u*u*(3-2*u), L)
    # at a seawall: land beside it snaps just behind the wall at the top height, what is below it drops straight down there too
    Z, sw, (wy, wx), top, foot, ledge, deck, roof = Z; w, ux, uy = at(sw, X, Y), at(wx, X, Y), at(wy, X, Y); zone = at(Z, X, Y) > .2 if step < 5 else at(Z, X, Y) > .01
    high = zone & (np.abs(w) < .48*step); under = zone & (w >= .48*step) & (w < min(1.9*step, 1.5*step+2.5))          # one row of nodes, also across a cell's corner
    g2 = np.maximum(ux*ux+uy*uy, .25); t = np.where(high | under, (w+np.where(high, .5, .4))/g2, 0); t = np.where(under, np.minimum(t, (w+1)/np.sqrt(g2)), t); hx, hy = np.where(ex, X, X-t*ux), np.where(ey, Y, Y-t*uy)
    PX = np.where(high | under, hx, PX); PY = np.where(high | under, hy, PY); k = 1/np.sqrt(g2)
    H = np.where(high, at(top, PX, PY), np.where(under, np.where(s > 0, np.minimum(at(foot, PX+2*ux*k, PY+2*uy*k), .17), at(foot, PX+2*ux*k, PY+2*uy*k)), H)); low = (at(ledge, X, Y) > .2) & (w > -.1) & (H < 1.3)
    H = np.where(low, .17, H)      # the low shelf at a wall's foot dips just under the sea, or its edge shows as teeth
    i, j = (np.clip(np.round(v), 0, SRC).astype(int) for v in (PY, PX)); H = np.minimum(H, B[i, j])
    if step < 5:        # under a deck nothing stands, and nothing pokes up through the landmark's terrace
        H = np.where((at(deck, PX, PY) > .99) & ~high, np.minimum(H, -1.), H); H = np.minimum(H, at(roof, PX, PY))
    # on the tile's own edge what both tiles know: the ground where it is, or the sea; a slid shore or a wall's foot would be another one on the other side
    rim = ex | ey; low &= ~rim; wet_ = known[np.round(Y).astype(int), np.round(X).astype(int)]; PX, PY = np.where(rim, X, PX), np.where(rim, Y, PY); sea = np.where(rim, wet_, sea); H = np.where(rim, np.minimum(np.where(wet_, -1., np.maximum(at(G, X, Y), .45) if land is None else land), B[np.round(Y).astype(int), np.round(X).astype(int)]), H)
    gy, gx = np.gradient(at(G, PX, PY), step); Nn = np.stack([-gx, -gy, np.ones_like(H)], -1); return PX, PY, H, Nn/np.linalg.norm(Nn, axis=2)[..., None], snap | high | under | low, sea
def mesh(g, tol, must, cut=None, turns=None):
    """-> node triangles of an error-bounded mesh over grid()'s result, without the cells in `cut`."""
    X, Y, H, _, slid, sea = g; n = len(H)-1; t = np.where(sea, 6*tol.max(), tol); near = must | binary_dilation(slid, np.ones((3, 3)))
    T, C = triangles(active(H, t, near)); h = H.ravel()
    K = turned(H, C)
    if turns is not None: own = slid | sea; K = np.where(own[:-1, :-1] | own[:-1, 1:] | own[1:, 1:] | own[1:, :-1], K, turns)          # as the ground file has them; at the shore, where nodes moved, its own
    T = turn(T, C, K)
    return T if cut is None else T[(C < 0) | ~cut.ravel()[C]]
THICK, PROUD, SINK = .26, .05, .6          # of a wall, metres; how far it stands above the ground it holds; how deep its face goes into the ground at its foot
def solids(S, V, kind):
    """Walls as drawn: front, coping and back lip along every stretch -> corners (k, 4, 3), normals (k, 3), kind (k)."""
    turn = V[:, 0]+V[:, 1] < V[:, 2]+V[:, 3]; S = np.where(turn[:, None, None], S[:, ::-1], S); hi = np.where(turn[:, None], V[:, [3, 2]], V[:, :2]); lo = np.where(turn[:, None], V[:, [1, 0]], V[:, 2:])        # the high side on the left
    k = (hi-lo).max(1) > .15; S, hi, lo, kind = S[k], hi[k], lo[k], kind[k]; m = len(S)
    if not m: return np.zeros((0, 4, 3)), np.zeros((0, 3)), kind
    hi = np.maximum(hi, lo); d = S[:, 1]-S[:, 0]; d /= np.hypot(*d.T)[:, None]; n = np.c_[-d[:, 1], d[:, 0]]
    key, I = np.unique(np.round(S.reshape(-1, 2)*1000).astype('i8'), axis=0, return_inverse=True); I = I.reshape(-1, 2); starts, stops = (np.bincount(I[:, e], minlength=len(key)) for e in (0, 1)); chain = (starts == 1) & (stops == 1); M = np.zeros((len(key), 2)); np.add.at(M, I[:, 0], n); np.add.at(M, I[:, 1], n)
    ln = np.hypot(*M.T); chain &= ln > 1; M = M/np.maximum(ln, 1e-9)[:, None]; w = np.where(chain[I][..., None], M[I]/np.maximum((M[I]*n[:, None]).sum(-1), .5)[..., None], n[:, None])       # mitred where one stretch follows another
    out = np.where(chain[I], 0, .12)*[-1, 1]; P = S+d[:, None]*out[..., None]; stone = np.isin(kind, (1, 2)); up = hi+PROUD; f, c, b = P-w*.03, P-w*.03-w*(.035*stone)[:, None, None], P+w*(THICK-.03)
    Q = lambda a, za, b, zb: np.stack([np.c_[a[:, 0], za[:, 0]], np.c_[a[:, 1], za[:, 1]], np.c_[b[:, 1], zb[:, 1]], np.c_[b[:, 0], zb[:, 0]]], 1); N = np.c_[-n, np.zeros(m)]; flat = np.tile([0, 0, 1.], (m, 1)); s = stone
    return (np.concatenate([Q(f, lo-SINK, f, up), Q(c, up, b, hi+.02), Q(b, up*0+hi+.02, b, hi-.1)[:, [1, 0, 3, 2]], Q(c[s], up[s]-.07, c[s], up[s])]), np.concatenate([N, flat, -N, N[s]]), np.concatenate([kind+1, kind+17, kind+1, kind[s]+17]))
def pack(X, Y, Z, N, W, T, box, skirt, name):
    """One GLB's mesh from the triangles whose middle lies in the box (x0, y0, size), with a skirt round its rim."""
    x0, y0, size = box; mid = np.c_[X[T].mean(1), Y[T].mean(1)]; T = T[(mid[:, 0] >= x0) & (mid[:, 0] < x0+size) & (mid[:, 1] >= y0) & (mid[:, 1] < y0+size)]; use, I = np.unique(T, return_inverse=True); I = I.reshape(-1, 3)
    P = np.c_[X[use]-x0, Z[use], -(Y[use]-y0)]; Nn = np.c_[N[use][:, 0], N[use][:, 2], -N[use][:, 1]]; e = np.concatenate([I[:, :2], I[:, 1:], I[:, [2, 0]]]); q = lambda v: np.round(v, 3)
    rim = [(q(P[e[:, 0], a]) == v) & (q(P[e[:, 1], a]) == v) for a, v in ((0, 0), (0, size), (2, 0), (2, -size))]; e = e[np.any(rim, 0) & (W[use, 0][e] == 0).all(1)]; r, J = np.unique(e, return_inverse=True); J = J.reshape(-1, 2)+len(P); a, b = e.T; c, d = J.T
    return {'POSITION': np.r_[P, P[r]-[0, skirt, 0]].astype('f4'), 'NORMAL': (np.r_[Nn, Nn[r]]*127).round().astype('i1'), '_WALL': np.r_[np.c_[W[use], np.zeros(len(use))], np.zeros((len(r), 4))].astype('u1'), 'indices': np.r_[I, np.c_[a, c, b], np.c_[b, c, d]].astype('u4').ravel()}
def normals(X, Y, Z, T):
    P = np.c_[X, Y, Z]; f = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]]); N = np.stack([sum(np.bincount(T[:, k], f[:, a], len(P)) for k in range(3)) for a in range(3)], 1); return N/np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
def wallzone(G, src):
    """What grid() needs near seawalls: where they are, distance to them, and the heights above and below."""
    water = openwater(src); level = masks(src)[3] or .3
    T = terrace(src); W, _, sd = walls(G, water, level, T)
    lines = [LineString(Q) for Q, _, _ in W]; zone = raster(lines, 7)
    # land behind a wall takes that wall's own top height, so it never stands proud of the coping
    top = np.maximum(G, .45); P = [shapely.get_coordinates(shapely.segmentize(l, .5)) for l in lines]
    if not P: return zone.astype('f4'), sd, np.gradient(sd), top, np.where(water, -1., top), zone.astype('f4'), raster([p.buffer(-.3) for p, _ in decks(src)]).astype('f4'), np.where(raster([T[0]]), T[1]-.1, 1e4)
    V = np.concatenate(P); h = np.concatenate([np.interp([l.project(shapely.Point(p)) for p in v], np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))], t) for l, v, (Q, _, t) in zip(lines, P, W)])
    tip = np.concatenate([np.isin(np.arange(len(p)), [] if np.allclose(p[0], p[-1]) else [0, len(p)-1]) for p in P]); ledge = raster(lines, 10); i, j = np.nonzero(ledge); d, k = cKDTree(V).query(np.c_[j, i], workers=2)
    past = tip[k] & (d > 1.5); zone[i[past], j[past]] = ledge[i[past], j[past]] = False          # beyond a wall's end the shore is its own again
    top[i, j] = np.where(zone[i, j], h[k], top[i, j])
    deck = raster([p.buffer(-.3) for p, _ in decks(src)]).astype('f4'); roof = np.where(raster([T[0]]), T[1]-.1, 1e4)
    return zone.astype('f4'), sd, np.gradient(sd), top, np.where(water, -1., np.maximum(G, .45)), ledge.astype('f4'), deck, roof
def near(src, G, S, Z, B):
    """Level 0 of the whole tile -> flat arrays x, y, height, normal, (wall: 1-4 face, 17-20 coping | darkness of the corner, or height above the foot | 1 = ground, but no node of the grid), triangles."""
    L = level(src) or dict(nodes=None, must=np.zeros((601, 601), bool), tol=np.full((601, 601), .05), cut=None, turn=None, tri=np.zeros((0, 3, 3)))
    g = grid(G, S, 2.5, Z, B, L['nodes']); T = mesh(g, L['tol'], L['must'], L['cut'], L['turn']); X, Y, H, Nn, slid, sea = (v.reshape(-1, 3) if v.ndim == 3 else v.ravel() for v in g); shore = binary_dilation((slid | sea).reshape(601, 601), iterations=2).ravel(); W = np.zeros(len(X), 'u1'); deep = np.zeros(len(X), 'u1')
    c = L['tri'].reshape(-1, 3); node = np.isclose(c[:, 0] % 2.5, 0) & np.isclose(c[:, 1] % 2.5, 0); at = np.round(c[:, 1]/2.5).astype(int)*601+np.round(c[:, 0]/2.5).astype(int); node &= np.abs(H[at]-c[:, 2]) < .002          # the cells' own corners are the grid's
    u, inv = np.unique(np.round(c[~node]*1000).astype('i8'), axis=0, return_inverse=True); i = np.zeros(len(c), int); i[node] = at[node]; i[~node] = len(X)+inv.ravel(); n = len(X); X, Y, H, W = np.r_[X, u[:, 0]/1000], np.r_[Y, u[:, 1]/1000], np.r_[H, u[:, 2]/1000], np.r_[W, np.zeros(len(u), 'u1')]
    _, k = np.unique(u[:, :2], axis=0, return_inverse=True); k = k.ravel(); top = np.full(k.max()+1 if len(k) else 0, -1e9); np.maximum.at(top, k, u[:, 2]); own = np.r_[np.zeros(n, 'u1'), np.ones(len(u), 'u1')]; deep = np.r_[deep, (np.clip((top[k]-u[:, 2])/900, 0, 1)*255).astype('u1')]          # in the corner under a wall it is darker
    T = np.r_[T, i.reshape(-1, 3)]; N = normals(X, Y, H, T); N[:n][shore] = Nn[shore]          # land slope there, so a seawall's top edge isn't saw-toothed
    if 'wall' in L and len(L['wall']): Q, q, k = solids(L['wall'], L['side'], L['kind']); a = len(X)+np.arange(len(Q))[:, None]*4; foot = (np.clip(Q[:, :, 2]-Q[:, :, 2].min(1)[:, None], 0, 5.1)*50).ravel().astype('u1'); X, Y, H = (np.r_[v, Q[:, :, m].ravel()] for m, v in enumerate((X, Y, H))); N = np.r_[N, np.repeat(q, 4, 0)]; W = np.r_[W, np.repeat(k, 4)]; deep = np.r_[deep, foot]; own = np.r_[own, np.zeros(len(foot), 'u1')]; T = np.r_[T, a+[0, 1, 2], a+[0, 2, 3]]
    return X, Y, H, N, np.c_[W, deep, own], T
def far(src, H=None):
    """Heights of level 2's 12.5 m nodes, kept for pipeline.terrain.far; worked out if the tile was not packed yet."""
    f = DIR/'far'/f'{src}.npy'
    if H is None:
        if f.exists(): return np.load(f)
        G = dtm(src); H = grid(G, shore(src), 12.5, wallzone(G, src), beds(src, G))[2]
    f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix(f'.{os.getpid()}.npy'); np.save(t, H.astype('f4')); os.replace(t, f); return H
def run(src, out):
    if level(src) is None: raise SystemExit(f'{src}: no level file; run python -m pipeline.retaining.level {src} first')          # the mesh and what stands on it must split their cells alike
    G = dtm(src); S = shore(src); kids = []; Z = wallzone(G, src); B = beds(src, G); e0, n0 = parse(src); A = near(src, G, S, Z, B); count = []
    for n in leaves(src):
        m = pack(*A, (parse(n)[0]-e0, parse(n)[1]-n0, LEAF), 5, n); tiles.glb(out/'0'/f'{n}.glb', [m], n); o = np.array(corner(n)); count.append(len(m['indices'])//3); kids.append(tiles.node(m['POSITION'].min(0)+o, m['POSITION'].max(0)+o, 0, f'0/{n}.glb'))
    subprocess.run(['node', str(ROOT/'pipeline/streets/compress.mjs'), str(out/'0')], check=True)          # 16-bit positions, as the streets that lie on them
    o = np.array(corner(src)); b = np.array([k['boundingVolume']['box'] for k in kids]); lo, hi = (b[:, :3]-b[:, [3, 7, 11]]).min(0), (b[:, :3]+b[:, [3, 7, 11]]).max(0)
    for lod, step, tol, skirt, error in ((1, 6.25, .45, 20, 3), (2, 12.5, 1.5, 40, 20)):      # level 1 from 390 m to 2.6 km, level 2 beyond: about a pixel off
        g = grid(G, S, step, Z, B); M = len(g[0]); T = mesh(g, np.full((M, M), tol), np.zeros((M, M), bool)); X, Y, H, Nn = (v.reshape(-1, 3) if v.ndim == 3 else v.ravel() for v in g[:4])
        m = pack(X, Y, H, Nn, np.zeros((M*M, 3), 'u1'), T, (0, 0, SRC), skirt, src); tiles.glb(out/str(lod)/f'{src}.glb', [m], src); count.append(len(m['indices'])//3); lo = np.minimum(lo, m['POSITION'].min(0)+o-[0, 5, 0]); hi = np.maximum(hi, m['POSITION'].max(0)+o); kids = [tiles.node(lo, hi, error, f'{lod}/{src}.glb', kids)]
        if lod == 2: far(src, g[2])
    print('triangles: leaves', count[:9], 'level 1', count[9], 'level 2', count[10]); return kids[0]
if __name__ == '__main__': tiles.publish('terrain', sys.argv[1], lambda tmp: run(sys.argv[1], tmp))
