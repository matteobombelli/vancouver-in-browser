"""Ground points -> terrain GLBs (LOD0: 500 m leaves at 2.5 m spacing, LOD1: source tile at 12.5 m, LOD2: at 25 m). usage: python -m pipeline.terrain.pack SRC"""
import sys, numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
import shapely
from pipeline.common.ground import dtm
from pipeline.common.grid import SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
from pipeline.water.mask import masks
from pipeline.water.ponds import ponds
from pipeline.shoreworks.shore import decks, floats, walls, raster, openwater, wet, terrace
def shore(src):
    """Signed distance to the coast (+ in the sea), its gradient, and the distance to land."""
    w = masks(src)[0]
    # decks on piles are meshes, not land, and nothing under a floating dock is land either
    w = wet(w, src) | (raster([p for p, _ in floats(src)[0]]) & (dtm(src) < 1.6)); off = distance_transform_edt(w) if w.any() else np.zeros(w.shape); on = distance_transform_edt(~w) if not w.all() else np.zeros(w.shape)
    sd = gaussian_filter(np.where(w, off-.5, .5-on) if w.any() else np.full(w.shape, -99.), 1.2); return sd, np.gradient(sd), off
def beds(src):
    """Where a lake or pond is, the height of its bed; elsewhere very high."""
    e0, n0 = parse(src); B = np.full((SRC+1, SRC+1), 1e4)
    for p, level, pool in ponds(src):
        if not pool: B[raster([translate(p, -e0, -n0)])] = level-.9
    return B
def grid(G, S, name, src, step, size, skirt, Z, B):
    """Regular grid whose vertices near the coast are slid onto it; vertices in the sea are sunk below it."""
    e0, n0 = parse(name); o = np.array([n0-parse(src)[1], e0-parse(src)[0]]); n = int(round(size/step))+1; x = np.arange(n)*step; X, Y = np.meshgrid(x, x)
    at = lambda A, X, Y: map_coordinates(A, [Y+o[0], X+o[1]], order=1, mode='nearest')
    sd, (gy, gx), off = S; s, dx, dy = at(sd, X, Y), at(gx, X, Y), at(gy, X, Y)
    # leaves share these fields, so both sides of a leaf edge move alike; only the source tile's outer edge stays put
    snap = np.abs(s) < .48*step; t = np.where(snap, s/np.maximum(dx*dx+dy*dy, .25), 0); mx, my = -t*dx, -t*dy
    gX, gY = X+o[1], Y+o[0]; mx[(gX < .1) | (gX > SRC-.1)] = 0; my[(gY < .1) | (gY > SRC-.1)] = 0; k = np.minimum(1, .48*step/np.maximum(np.hypot(mx, my), 1e-9)); PX, PY = X+mx*k, Y+my*k  # tile edges stay straight
    sea = (s > 0) & ~snap; u = np.clip(at(off, PX, PY)/15, 0, 1); L = np.maximum(at(G, PX, PY), .45); H = np.where(sea, -1-5*u*u*(3-2*u), L)
    # at a seawall: land beside it snaps just behind the wall at the top height, what is below it drops straight down there too
    Z, sw, (wy, wx), top, foot, ledge, deck, roof = Z; w, ux, uy = at(sw, X, Y), at(wx, X, Y), at(wy, X, Y); zone = at(Z, X, Y) > .2 if step < 5 else at(Z, X, Y) > .01
    high = zone & (np.abs(w) < .48*step); under = zone & (w >= .48*step) & (w < 1.5*step+2.5)
    g2 = np.maximum(ux*ux+uy*uy, .25); t = np.where(high | under, (w+np.where(high, .5, .4))/g2, 0)
    hx, hy = X-t*ux, Y-t*uy
    hx = np.where((gX < .1) | (gX > SRC-.1), X, hx); hy = np.where((gY < .1) | (gY > SRC-.1), Y, hy)
    PX = np.where(high | under, hx, PX); PY = np.where(high | under, hy, PY); k = 1/np.sqrt(g2)
    H = np.where(high, at(top, PX, PY), np.where(under, at(foot, PX+2*ux*k, PY+2*uy*k), H))
    H = np.where((at(ledge, X, Y) > .2) & (w > -.1) & (H < 1.3), .17, H)      # the low shelf at a wall's foot dips just under the sea, or its edge shows as teeth
    i, j = (np.clip(np.round(v), 0, SRC).astype(int) for v in (PY+o[0], PX+o[1])); H = np.minimum(H, B[i, j])
    if step < 5:        # under a deck nothing stands, and nothing pokes up through the landmark's terrace
        H = np.where((at(deck, PX, PY) > .99) & ~high, np.minimum(H, -1.), H); H = np.minimum(H, at(roof, PX, PY))
    gy, gx = np.gradient(at(G, PX, PY), step); Nn = np.stack([-gx, np.ones_like(H), gy], -1).reshape(-1, 3); Nn /= np.linalg.norm(Nn, axis=1)[:, None]  # land slope, so a wall's top edge isn't saw-toothed
    P = np.stack([PX, H, -PY], -1).reshape(-1, 3)
    a = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel(); h = H.ravel()
    # quads split SW-NE, except on a steep step, where the split follows the step or its edge comes out as teeth
    Q4 = np.stack([h[a], h[a+1], h[a+n], h[a+n+1]]); flip = (np.ptp(Q4, 0) > 2) & (np.abs(Q4[1]-Q4[2]) < np.abs(Q4[0]-Q4[3]))
    I = np.where(flip[:, None], np.c_[a, a+1, a+n, a+1, a+n+1, a+n], np.c_[a, a+1, a+n+1, a, a+n+1, a+n])
    ring = np.r_[np.arange(n), np.arange(1, n)*n+n-1, (n-1)*n+np.arange(n-2, -1, -1), np.arange(n-2, 0, -1)*n]; k = len(ring); base = len(P); Q = P[ring]-[0, skirt, 0]; q = np.roll(np.arange(k), -1)
    J = np.r_[np.c_[ring, base+np.arange(k), ring[q]], np.c_[ring[q], base+np.arange(k), base+q]]
    return {'POSITION': np.r_[P, Q].astype('f4'), 'NORMAL': (np.r_[Nn, Nn[ring]]*127).round().astype('i1'), 'indices': np.r_[I.reshape(-1, 3), J].astype('u4').ravel()}
def wallzone(G, src):
    """What grid() needs near seawalls: where they are, distance to them, and the heights above and below."""
    water = openwater(src); level = masks(src)[3] or .3
    T = terrace(src); W, _, sd = walls(G, water, level, T)
    lines = [LineString(Q) for Q, _, _ in W]; zone = raster(lines, 7)
    # land behind a wall takes that wall's own top height, so it never stands proud of the coping
    top = np.maximum(G, .45); P = [shapely.get_coordinates(shapely.segmentize(l, .5)) for l in lines]
    if not P: return zone.astype('f4'), sd, np.gradient(sd), top, np.where(water, -1., top), zone.astype('f4'), raster([p.buffer(-.3) for p, _ in decks(src)]).astype('f4'), np.where(raster([T[0]]), T[1]-.1, 1e4)
    V = np.concatenate(P); h = np.concatenate([np.interp([l.project(shapely.Point(p)) for p in v], np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))], t) for l, v, (Q, _, t) in zip(lines, P, W)])
    i, j = np.nonzero(zone); top[i, j] = h[cKDTree(V).query(np.c_[j, i], workers=2)[1]]
    deck = raster([p.buffer(-.3) for p, _ in decks(src)]).astype('f4'); roof = np.where(raster([T[0]]), T[1]-.1, 1e4)
    return zone.astype('f4'), sd, np.gradient(sd), top, np.where(water, -1., np.maximum(G, .45)), raster(lines, 10).astype('f4'), deck, roof
def run(src, out):
    G = dtm(src); S = shore(src); kids = []; Z = wallzone(G, src); B = beds(src)
    for n in leaves(src):
        m = grid(G, S, n, src, 2.5, LEAF, 5, Z, B); tiles.glb(out/'0'/f'{n}.glb', [m], n); o = np.array(corner(n)); kids.append(tiles.node(m['POSITION'].min(0)+o, m['POSITION'].max(0)+o, 0, f'0/{n}.glb'))
    o = np.array(corner(src)); lo = np.min([np.subtract(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0); hi = np.max([np.add(k['boundingVolume']['box'][:3], np.array(k['boundingVolume']['box'])[[3, 7, 11]]) for k in kids], 0)
    for lod, step, skirt, error in ((1, 12.5, 20, 3), (2, 25, 40, 20)):      # LOD1 out to about 2.5 km, LOD2 beyond
        m = grid(G, S, src, src, step, SRC, skirt, Z, B); tiles.glb(out/str(lod)/f'{src}.glb', [m], src); lo = np.minimum(lo, m['POSITION'].min(0)+o-[0, 5, 0]); hi = np.maximum(hi, m['POSITION'].max(0)+o)
        kids = [tiles.node(lo, hi, error, f'{lod}/{src}.glb', kids)]
    return kids[0]
if __name__ == '__main__': tiles.publish('terrain', sys.argv[1], lambda tmp: run(sys.argv[1], tmp))
