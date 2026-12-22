"""Building faces -> GLBs. Run by build.py. Four levels: 0 = real roofs, one file per 500 m leaf; 1 to 3 = one file per 1500 m source tile:
1 (from 1.3 km): real roofs for tall buildings, blocks for big ones, a plain house shape for houses; 2 (from 2.6 km): blocks and boxes;
3 (from 3.4 km): boxes for what stands above the trees or is very large. Houses are then a pixel or two: their roofs are in the ground picture (ground/pack.py).
_FACE (int16, cm): where the wall starts along u, its width (0 = too small for windows), its top, and `high`. _GROUND (int16, cm): the pavement at the wall's left and right end.
_EAVE (uint8, level 0 only): top of the wall at its left and at its right end, 255 = as high as its top; how far along the highest point is, 255 = the whole width. All 0 = flat along the top, or no simple gable.
All heights are above the building's base (the lowest ground around it); `high` is the pavement on the building's highest side: its floors are level, so they are counted from there."""
import numpy as np, shapely
from pipeline.common.grid import OUT, LEAF, parse, leaves, corner
from pipeline.common.ground import height
from pipeline.common import tiles
from pipeline.buildings.reconstruct import prism
NEAR, FAR, SKYLINE = 10, 20, 26          # metres of detail lost by drawing level 1, 2 or 3; 1 m = 130 m of distance

def pavement(b, H):
    """-> per face of the real roofs, the ground 1.5 m outside its two ends (above the base), and `high`."""
    walls = [(k, p, n) for k, (w, p, t, n) in enumerate(b['lod']['2.2']) if w and np.hypot(*n[:2]) > .5]; out = {}
    if not walls: return out, 0.
    ends = []
    for k, p, n in walls:
        q = np.array([-n[1], n[0]])/np.hypot(*n[:2]); u = p[:, :2]@q; o = p[0, :2]+np.outer([0, .25, .5, .75, 1], q)*(u.max()-u.min())+q*(u.min()-u[0]); ends.append(o+np.array(n[:2])/np.hypot(*n[:2])*1.5)
    g = H(*np.concatenate(ends).T).reshape(-1, 5)-b['ground']; x = np.linspace(-.5, .5, 5); slope = g@x/(x@x); mid = g.mean(1)
    for (k, p, n), s, m in zip(walls, slope, mid): out[k] = (m-s/2, m+s/2)
    wide = np.array([np.ptp(p[:, :2]@np.array([-n[1], n[0]])) for _, p, n in walls]); low = np.array([p[:, 2].min() < b['ground']+1 for _, p, n in walls])
    k = low & (wide > 1); return out, float(np.clip(np.percentile(np.repeat(np.maximum(*np.array([mid-slope/2, mid+slope/2]))[k], np.maximum(wide[k].astype(int), 1)), 92), 0, 12)) if k.any() else 0.

def house(g, base, eave, ridge):
    """A box on the smallest rectangle round the outline, with a hipped roof if there is anything to it."""
    r = shapely.get_coordinates(shapely.geometry.polygon.orient(g.minimum_rotated_rectangle))[:4]; k = np.sqrt(np.clip(g.area/max(g.minimum_rotated_rectangle.area, 1), .5, 1)); r = r.mean(0)+(r-r.mean(0))*k
    if np.linalg.norm(r[1]-r[0]) < np.linalg.norm(r[2]-r[1]): r = np.roll(r, -1, 0)      # long side first
    at = lambda q, z: np.array([*q, z]); F = []; quad = np.array([[0, 1, 2], [0, 2, 3]])
    def add(wall, *p): p = np.array(p); n = np.cross(p[1]-p[0], p[-1]-p[0]); F.append((wall, p, quad if len(p) == 4 else quad[:1], n/np.linalg.norm(n)))
    for a, b in zip(r, np.roll(r, -1, 0)): add(True, at(a, base), at(b, base), at(b, eave), at(a, eave))
    if ridge-eave < .8: add(False, *[at(q, eave) for q in r]); return F
    d = (r[1]-r[0])/np.linalg.norm(r[1]-r[0]); half = np.linalg.norm(r[2]-r[1])/2; L = np.linalg.norm(r[1]-r[0]); c = (r[0]+r[3])/2; i = min(half, L/2-.1); a, b = at(c+d*i, ridge), at(c+d*(L-i), ridge); q = [at(x, eave) for x in r]
    add(False, q[0], q[1], b, a); add(False, q[2], q[3], a, b); add(False, q[1], q[2], b); add(False, q[3], q[0], a); return F

def gable(u, v, t):
    """Height of a wall's top at its left and right end (255 = its top) and where its highest point is (255 = its right end), if its top is two straight slopes; else zeros."""
    u = u-u.min(); W = u.max(); top = v.max(); a, b = v[u < .03].max(), v[u > W-.03].max(); k = float(u[v > top-.03].mean())
    if top-min(a, b) < .5: return 0, 0, 0
    x = np.linspace(.02, .98, 17)*W; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); ua, ub, va, vb = u[e[:, 0]], u[e[:, 1]], v[e[:, 0]], v[e[:, 1]]; e = np.abs(ub-ua) > 1e-4
    s = (x[:, None]-ua[e])/(ub-ua)[e]; real = np.where((s >= 0) & (s <= 1), va[e]+s*(vb-va)[e], -99).max(1); simple = np.interp(x, [0, k, W] if 0 < k < W else [0, W], [a, top, b] if 0 < k < W else [a, b])
    return np.round(np.clip([a/top, b/top, k/W], 0, 1)*255) if np.abs(real-simple).max() < .4 else (0, 0, 0)

def mesh(items, name, fine=16):
    """items: (building, faces, its pavement or None). fine: steps per metre of the wall coordinates (round binary fractions pack small)."""
    e0, n0 = parse(name); P, N, U, C, F, A, G, E, I, k = [], [], [], [], [], [], [], [], [], 0; cm = lambda *v: np.clip(np.round(np.array(v)*100), -32000, 32000)
    for x, faces, ground in items:
        base, bid = x['ground'], x['bid']; rng = np.random.default_rng(bid); wall = (np.array([205, 200, 190])*rng.uniform(.6, 1.1)).clip(0, 255); roof = np.array([130, 130, 128])*rng.uniform(.6, 1.2)
        style = x['style']; kind = fh = 0; look = 255 if style is None else int(getattr(style, 'look', 255))                  # random grey only for a building with no style row
        if style is not None: wall, roof, kind, fh = style.wall_rgb, style.roof_rgb, style.style, min(round(float(style.floor_height)/.025), 255)
        if not kind: h, r = max(f[1][:, 2].max() for f in faces)-base, (bid*.6180339887) % 1; kind = (2 if r < .55 else 1 if r < .77 else 3) if h > 35 else (2 if r < .4 else 3 if r < .68 else 4) if h > 13 else (5 if r < .58 else 4 if r < .78 else 6 if r < .9 else 3)
        sides, high = ground or ({}, 0.)
        for i, (w, p, t, n) in enumerate(faces):
            q = p.copy()
            if w: q[q[:, 2] < base+.05, 2] -= 3  # sink wall feet so nothing floats on a slope
            tan = np.array([-n[1], n[0]]); tan = tan/(np.linalg.norm(tan) or 1); g = sides.get(i, (0., 0.)); v = q[:, 2]-base
            u = (p[:, :2]-p[0, :2])@tan; wide = np.ptp(u); wide = 0 if not w or wide < 1.8 or v.max()-max(v.min(), 0) < 2.5 else wide
            P.append(np.c_[q[:, 0]-e0, q[:, 2], -(q[:, 1]-n0)]); N.append(np.tile([n[0], n[2], -n[1]], (len(p), 1)))
            U.append(np.c_[u, v] if w else p[:, :2]-[e0, n0]); C.append(np.tile([*(wall if w else roof), look], (len(p), 1))); F.append(np.tile([w, kind, bid % 251, fh], (len(p), 1))); I.append(t+k); k += len(p)
            A.append(np.tile(cm(u.min(), wide, v.max(), high) if w else np.zeros(4), (len(p), 1))); G.append(np.tile(cm(*g), (len(p), 1))); E.append(np.tile([*(gable(u, v, np.asarray(t)) if wide and ground else (0, 0, 0)), 0], (len(p), 1)))
    if not P: return None
    m = {'POSITION': np.concatenate(P).astype('f4'), 'NORMAL': (np.concatenate(N)*127).round().astype('i1'), 'TEXCOORD_0': (np.round(np.concatenate(U)*fine)/fine).astype('f4'), 'COLOR_0': np.concatenate(C).astype('u1'), '_FACADE': np.concatenate(F).astype('u1'), '_FACE': np.concatenate(A).astype('i2')}
    if any(g for *_, g in items): m['_GROUND'], m['_EAVE'] = np.concatenate(G).astype('i2'), np.concatenate(E).astype('u1')      # far levels do without
    return m | {'indices': np.concatenate(I).astype('u4').ravel()}

def span(m, name): o = np.array(corner(name)); return m['POSITION'].min(0)+o, m['POSITION'].max(0)+o
def run(src, buildings, fp, out=OUT/'buildings'):
    """buildings: dicts from reconstruct.py. fp: the table of build.py, indexed by bid (outline, roof heights). -> (tile node, {bid: high})"""
    e0, n0 = parse(src); kids = []; L = {n: [] for n in leaves(src)}; H = height(src); high = {}
    for x in buildings:
        c = fp.geometry[x['bid']].centroid; i, j = (int(np.clip(v//LEAF, 0, 2)) for v in (c.x-e0, c.y-n0)); g = pavement(x, H); high[x['bid']] = g[1]; L[f'{e0+i*LEAF}_{n0+j*LEAF}'].append((x, x['lod']['2.2'], g))
    tris = 0
    for n, items in L.items():
        if (m := mesh(items, n, 128)) is None: continue
        tiles.glb(out/'0'/f'{n}.glb', [m], n); kids.append(tiles.node(*span(m, n), 0, f'0/{n}.glb')); tris += len(m['indices'])//3
    near, far, sky = [], [], []
    for x in buildings:
        r = fp.loc[x['bid']]; g = max(shapely.get_parts(r.geometry), key=lambda q: q.area); base, top = x['ground'], r.roof_max; low = r.roof_min if np.isfinite(r.roof_min) else top-1; tall = top-base
        if not np.isfinite(top) or tall < 1: continue
        small = r.geometry.area < 400 and tall < 14; eave = min(max(low, base+.55*tall), top)
        if r.geometry.area >= 45: near.append((x, x['lod']['2.2'] if tall > 20 else house(g, base, eave, top) if small else x['lod']['1.2'], None))
        if r.geometry.area >= 60:
            if small: far.append((x, house(g, base, (eave+top)/2, 0), None))
            elif tall > 20: far.append((x, x['lod']['1.2'], None))
            else: q = g.simplify(2.5); far.append((x, prism(q, base, (eave+top)/2), None))
        if tall > 14 or r.geometry.area > 900:
            q = g.simplify(3 if tall > 35 else 5); box = g.minimum_rotated_rectangle; top3 = top if tall > 35 else (eave+top)/2
            sky.append((x, prism(q, base, top3) if len(q.exterior.coords) > 5 and g.area < .82*box.area else house(g, base, top3, 0), None))
    for lod, items, error in ((1, near, NEAR), (2, far, FAR), (3, sky, SKYLINE)):
        if (m := mesh(items, src)) is None:
            if lod == 3 and kids: b = np.array(kids[0]['boundingVolume']['box']); h = b[[3, 7, 11]]; kids = [tiles.node(b[:3]-h, b[:3]+h, error, None, kids)]      # nothing stands out here
            continue
        tiles.glb(out/str(lod)/f'{src}.glb', [m], src); boxes = [np.array(k['boundingVolume']['box']) for k in kids]; lo, hi = span(m, src)
        lo = np.min([lo]+[b[:3]-b[[3, 7, 11]] for b in boxes], 0); hi = np.max([hi]+[b[:3]+b[[3, 7, 11]] for b in boxes], 0); print('level', lod, 'tris', len(m['indices'])//3); kids = [tiles.node(lo, hi, error, f'{lod}/{src}.glb', kids)]
    print(src, 'level 0 tris', tris); lo, hi = [np.array(f([b[:3]+s*b[[3, 7, 11]] for b in (np.array(k['boundingVolume']['box']) for k in kids)], 0)) for f, s in ((np.min, -1), (np.max, 1))]
    return kids[0] if len(kids) == 1 else tiles.node(lo, hi, 1000, None, kids, 'ADD'), high
