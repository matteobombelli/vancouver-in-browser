"""Building faces -> what the viewer draws, once the ground is drawn (retaining.level). usage: python -m pipeline.buildings.pack 490500_5458500. Distances are from the camera:
to 900 m    0/<leaf>.glb   the real roofs of everything
beyond it   houses (under 400 m2 and 14 m) are only ever boxes: b/<tile>.bin, 20 bytes each, drawn as instances with a hipped roof, then flat, gone at about 3.5 km when they are a pixel or two
            everything else: 1/<tile>.glb blocks true to 0.6 m, from 2.2 km 2/<tile>.glb blocks true to 2 m, from 5 km a box again: k/<tile>.bin, joined to far/<6 km block>.bin by skyline()
Records are sorted by size, so that the viewer draws only the first so many of a file; REC is their layout (viewer/src/layers-lib/boxes.ts reads it).
_FACE (int16, cm): where the wall starts along u, its width (0 = too small for windows), its top, and `high`. _GROUND (int16, cm): the pavement at the wall's left and right end.
_EAVE (uint8, level 0 only): top of the wall at its left and at its right end, 255 = as high as its top; how far along the highest point is, 255 = the whole width. All 0 = flat along the top, or no simple gable.
A sloped roof hangs out over the walls (built.pkl `eaves`): level 0 draws it whole, and the wall below it ends at the soffit; fascias, soffits and porches are a file of their own, trim/E_N_.glb (a name of its own: boxes.ts knows a leaf by its file's name), near the camera only.
All heights are above the building's base (the lowest ground around it); `high` is the pavement on the building's highest side: its floors are level, so they are counted from there."""
import json, os, sys, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from types import SimpleNamespace
from pipeline.common.grid import OUT, WORK, LEAF, parse, leaves, corner
from pipeline.common.ground import height
from pipeline.common import tiles
from pipeline.common.landmarks import replaced, outline
from pipeline.common.pieces import pieces
from pipeline.buildings.fronts import Fronts
from pipeline.buildings.reconstruct import prism
from pipeline.buildings import porch
from pipeline.streets.ways import safe
TRIM = 300                               # metres from a 500 m leaf at which its fascias, soffits and porches appear
NEAR, FAR, SKYLINE = 900, 2200, 5000          # metres from the camera where level 1, level 2 and the boxes take over
REC = np.dtype([('x', '<u2'), ('z', '<u2'), ('base', '<u2'), ('wall', '<u2'), ('eave', 'u1'), ('ridge', 'u1'), ('long', 'u1'), ('wide', 'u1'), ('yaw', 'u1'), ('look', 'u1'), ('seed', 'u1'), ('cell', 'u1'), ('roof', '<u2'), ('size', 'u1'), ('alpha', 'u1')])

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

def gable(u, v, t):
    """Height of a wall's top at its left and right end (255 = its top) and where its highest point is (255 = its right end), if its top is two straight slopes; else zeros."""
    u = u-u.min(); W = u.max(); top = v.max(); a, b = v[u < .03].max(), v[u > W-.03].max(); k = float(u[v > top-.03].mean())
    if top-min(a, b) < .5: return 0, 0, 0
    x = np.linspace(.02, .98, 17)*W; e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); ua, ub, va, vb = u[e[:, 0]], u[e[:, 1]], v[e[:, 0]], v[e[:, 1]]; e = np.abs(ub-ua) > 1e-4
    s = (x[:, None]-ua[e])/(ub-ua)[e]; real = np.where((s >= 0) & (s <= 1), va[e]+s*(vb-va)[e], -99).max(1); simple = np.interp(x, [0, k, W] if 0 < k < W else [0, W], [a, top, b] if 0 < k < W else [a, b])
    return np.round(np.clip([a/top, b/top, k/W], 0, 1)*255) if np.abs(real-simple).max() < .4 else (0, 0, 0)

def skin(x, h):
    """-> wall and roof colour (sRGB bytes), wall style 1-7, floor height in 2.5 cm steps (0 = unknown), `look` (the fourth colour byte, 255 = unknown). h: height of the building."""
    bid, style = x['bid'], x['style']; rng = np.random.default_rng(bid); wall = (np.array([205, 200, 190])*rng.uniform(.6, 1.1)).clip(0, 255); roof = np.array([130, 130, 128])*rng.uniform(.6, 1.2); kind = fh = 0; seen = 255      # random grey only for a building with no style row
    if style is not None: wall, roof, kind, fh, seen = style.wall_rgb, style.roof_rgb, style.style, min(round(float(style.floor_height)/.025), 255), int(getattr(style, 'look', 255))
    if not kind: r = (bid*.6180339887) % 1; kind = (2 if r < .55 else 1 if r < .77 else 3) if h > 35 else (2 if r < .4 else 3 if r < .68 else 4) if h > 13 else (5 if r < .58 else 4 if r < .78 else 6 if r < .9 else 3)
    return wall, roof, kind, fh, seen

def frame(g):
    """The smallest rectangle round an outline, shrunk to the outline's area: centre, long side, short side, unit vector along the long side."""
    r = shapely.get_coordinates(shapely.geometry.polygon.orient(g.minimum_rotated_rectangle))[:4]; k = np.sqrt(np.clip(g.area/max(g.minimum_rotated_rectangle.area, 1), .5, 1)); u, v = r[1]-r[0], r[2]-r[1]
    if np.hypot(*u) < np.hypot(*v): u, v = v, u
    return r.mean(0), np.hypot(*u)*k, np.hypot(*v)*k, u/max(np.hypot(*u), 1e-6)

WIDE = 2.5      # `base` is in cm from -50 m, so it ends at 605 m; a file with a building above that counts in steps of 2.5 cm and marks every `cell` with 128
def boxes(items, src):
    """items: (building, outline, eave, ridge: metres above its base, leaf number 0-8). -> records, biggest first."""
    e0, n0 = parse(src); out = np.zeros(len(items), REC); wide = max(x['ground'] for x, *_ in items) > 600; root = lambda m: np.clip(round(np.sqrt(max(m, 0))*16), 0, 255); c565 = lambda c: (int(min(c[0], 255)) >> 3) << 11 | (int(min(c[1], 255)) >> 2) << 5 | int(min(c[2], 255)) >> 3
    for r, (x, g, eave, ridge, cell) in zip(out, items):
        c, a, b, u = frame(g); wall, roof, kind, fh, seen = skin(x, ridge); s = max(np.cbrt(ridge*g.area), .8*ridge)
        r['x'], r['z'] = np.clip(np.round((np.array([c[0]-e0, 1500-(c[1]-n0)]))/1500*65535), 0, 65535); r['base'] = np.clip(round((x['ground']+50)*100/(WIDE if wide else 1)), 0, 65535); r['wall'], r['roof'] = c565(wall), c565(roof)
        r['eave'], r['ridge'], r['long'], r['wide'] = root(eave), np.clip(round((ridge-eave)*10), 0, 255), root(a), root(b); r['yaw'] = round(np.arctan2(u[1], u[0]) % np.pi/np.pi*256) % 256
        r['look'] = int(kind) | int(np.clip(round((fh*.025-2.2)/.14)+1, 1, 31) if fh else 0) << 3; r['seed'], r['cell'], r['alpha'], r['size'] = x['bid'] % 251, cell+128*wide, seen, np.clip(round(s*2), 1, 255)
    return out[np.argsort(-out['size'].astype(int), kind='stable')]

def stack(x, tol, gap, least, most=5):
    """Blocks from the real roofs: levels at least `gap` metres apart, each the union of everything that high, straightened to `tol`; levels under `least` m2 join the nearest."""
    roofs = [(shapely.union_all(shapely.polygons(p[t][..., :2])), float(p[t][..., 2].mean())) for w, p, t, n in x['lod']['2.2'] if not w and n[2] > .15]; roofs = [(q, z) for q, z in roofs if q.area > .5]
    if not roofs: return []
    z = np.array([r[1] for r in roofs]); A = np.array([r[0].area for r in roofs]); groups = []
    for i in np.argsort(z):
        if groups and z[i]-z[groups[-1][0]] < gap: groups[-1].append(i)
        else: groups.append([i])
    while len(groups) > 1 and (len(groups) > most or min(A[g].sum() for g in groups) < least):
        h = [np.average(z[g], weights=A[g]) for g in groups]; k = int(np.argmin([A[g].sum() for g in groups])); j = min((j for j in (k-1, k+1) if 0 <= j < len(groups)), key=lambda j: abs(h[j]-h[k])); groups[min(j, k)] = groups[j]+groups[k]; del groups[max(j, k)]
    F, below = [], x['ground']
    for k, g in enumerate(groups):
        top = float(np.average(z[g], weights=A[g])); P = safe(shapely.union_all, [roofs[i][0] for h in groups[k:] for i in h]).buffer(.3, join_style='mitre').buffer(-.3, join_style='mitre').simplify(tol)
        for q in shapely.get_parts(P):
            if q.geom_type == 'Polygon' and q.area >= min(least, 10): F += prism(shapely.Polygon(q.exterior, [r for r in q.interiors if shapely.Polygon(r).area > 4*least]), below, top)
        below = top
    return F

def mesh(items, name, fine=16):
    """items: (building, faces, its pavement or None). fine: steps per metre of the wall coordinates (round binary fractions pack small)."""
    e0, n0 = parse(name); P, N, U, C, F, A, G, E, I, k = [], [], [], [], [], [], [], [], [], 0; cm = lambda *v: np.clip(np.round(np.array(v)*100), -32000, 32000)
    for x, faces, ground in items:
        base, bid = x['ground'], x['bid']; wall, roof, kind, fh, look = skin(x, max(f[1][:, 2].max() for f in faces)-base)
        sides, high = ground or ({}, 0.); front = x.get('fronts') if ground and look < 100 else None
        if front: fh = round(front.floors(x, kind, fh*.025, high)[1]/.025)
        for i, (w, p, t, n) in enumerate(faces):
            q = p.copy()
            if w: q[q[:, 2] < base+.05, 2] -= 3  # sink wall feet so nothing floats on a slope
            tan = np.array([-n[1], n[0]]); tan = tan/(np.linalg.norm(tan) or 1); g = sides.get(i, (0., 0.)); v = q[:, 2]-base
            u = (p[:, :2]-p[0, :2])@tan; wide = np.ptp(u); wide = 0 if not w or wide < 1.8 or v.max()-max(v.min(), 0) < 2.5 else wide
            P.append(np.c_[q[:, 0]-e0, q[:, 2], -(q[:, 1]-n0)]); N.append(np.tile([n[0], n[2], -n[1]], (len(p), 1)))
            U.append(np.c_[u, v] if w else p[:, :2]-[e0, n0]); C.append(np.tile([*(wall if w else roof), look+100*front.side(bid, kind, p, n) if w and front else look], (len(p), 1))); F.append(np.tile([w, kind, bid % 251, fh], (len(p), 1))); I.append(t+k); k += len(p)
            A.append(np.tile(cm(u.min(), wide, v.max(), high) if w else np.zeros(4), (len(p), 1))); G.append(np.tile(cm(*g), (len(p), 1))); E.append(np.tile([*(gable(u, v, np.asarray(t)) if wide and ground else (0, 0, 0)), 0], (len(p), 1)))
    if not P: return None
    m = {'POSITION': np.concatenate(P).astype('f4'), 'NORMAL': (np.concatenate(N)*127).round().astype('i1'), 'TEXCOORD_0': (np.round(np.concatenate(U)*fine)/fine).astype('f4'), 'COLOR_0': np.concatenate(C).astype('u1'), '_FACADE': np.concatenate(F).astype('u1'), '_FACE': np.concatenate(A).astype('i2')}
    if any(g for *_, g in items): m['_GROUND'], m['_EAVE'] = np.concatenate(G).astype('i2'), np.concatenate(E).astype('u1')      # far levels do without
    return m | {'indices': np.concatenate(I).astype('u4').ravel()}

def drawn(x):
    """Faces of level 0: walls (first, in the order of lod 2.2), then the roof with its overhang."""
    e = x.get('eaves'); return [f for f in x['lod']['2.2'] if f[0]]+e['roof'] if e else x['lod']['2.2']

PAINT = np.array([[226, 222, 212], [214, 206, 188], [74, 62, 54], [52, 54, 57], [150, 118, 84]])           # white, cream, brown, charcoal, cedar
def trims(items):
    """The same buildings' fascias, soffits and porches as plain painted wall."""
    out = []
    for x, *_ in items:
        f = (x['eaves']['trim'] if x.get('eaves') else [])+x.get('porch', ([],))[0]; st = x['style']; new = st is not None and int(getattr(st, 'look', 0)) % 10 >= 6
        if f: k = np.random.default_rng(x['bid']+7).choice(5, p=[.35, .1, .2, .25, .1] if new else [.62, .2, .1, .06, .02]); out.append((dict(bid=x['bid'], ground=x['ground'], style=SimpleNamespace(wall_rgb=PAINT[k], roof_rgb=PAINT[k], style=7, floor_height=0., look=255)), [(True, *q[1:]) for q in f], None))
        if 'porch' in x: out.append((x, x['porch'][1], None))
    return out

def span(m, name): o = np.array(corner(name)); return m['POSITION'].min(0)+o, m['POSITION'].max(0)+o
def run(src, buildings, fp, out=OUT/'buildings'):
    """buildings: dicts from reconstruct.py. fp: the table of build.py, indexed by bid (outline, roof heights). -> (tile node or None, {bid: high})"""
    e0, n0 = parse(src); names = leaves(src); L = {n: [] for n in names}; H = height(src); high = {}; near, far = ({n: [] for n in names} for _ in range(2)); houses, sky = [], []
    for x in buildings:
        r = fp.loc[x['bid']]; c = r.geometry.centroid; i, j = (int(np.clip(v//LEAF, 0, 2)) for v in (c.x-e0, c.y-n0)); cell = j*3+i; n = names[cell]; g = pavement(x, H); high[x['bid']] = g[1]; x |= dict(porch=porch.build(x, g[1], H)) if x.get('open') else {}; L[n].append((x, drawn(x), g))
        g = max(shapely.get_parts(r.geometry), key=lambda q: q.area); base, top = x['ground'], r.roof_max; low = r.roof_min if np.isfinite(r.roof_min) else top-1; tall = top-base; A = r.geometry.area
        if not np.isfinite(top) or tall < 1: continue
        eave = min(max(low, base+.55*tall), top)-base
        if A < 400 and tall < 14:
            if A >= 25: houses.append((x, g, eave, tall, cell))
            continue
        near[n].append((x, stack(x, .6, 1.5, 12) or x['lod']['1.2'], None)); far[n].append((x, stack(x, 2, 5, 60, 3) or x['lod']['1.2'], None))
        if tall > 14 or A > 900: t = tall if tall > 35 else (eave+tall)/2; sky.append((x, g, t, t, cell))
    kids, trim, tris, extra = [], [], [0, 0, 0], 0
    for n, items in L.items():
        if (m := mesh(items, n, 128)) is None: continue
        tiles.glb(out/'0'/f'{n}.glb', [m], n); kids.append(tiles.node(*span(m, n), 0, f'0/{n}.glb')); tris[0] += len(m['indices'])//3
        if (m := mesh(trims(items), n, 128)): tiles.glb(out/'trim'/f'{n}_.glb', [m], n); trim.append(tiles.within(tiles.node(*span(m, n), 0, f'trim/{n}_.glb'), TRIM)); extra += len(m['indices'])//3
    for sub, items in ('b', houses), ('k', sky):
        if items: (out/sub).mkdir(parents=True, exist_ok=True); (out/sub/f'{src}.bin').write_bytes(boxes(items, src).tobytes())
    if not kids: return None, high
    def around(ns, m=None): b = np.array([k['boundingVolume']['box'] for k in ns]); h = b[:, [3, 7, 11]]; lo, hi = (b[:, :3]-h).min(0), (b[:, :3]+h).max(0); return (lo, hi) if m is None else (np.minimum(lo, m[0]), np.maximum(hi, m[1]))
    for lod, items, metres in (1, near, NEAR), (2, far, FAR):
        parts = {n: m for n, v in items.items() if (m := mesh(v, src)) is not None}
        if not parts: kids = [tiles.node(*around(kids), metres/130, None, kids, 'ADD')]; continue      # beyond this only its boxes are left
        tiles.glb(out/str(lod)/f'{src}.glb', list(parts.values()), src, extras={'cells': list(parts)}); tris[lod] = sum(len(m['indices']) for m in parts.values())//3; s = [span(m, src) for m in parts.values()]
        kids = [tiles.node(*around(kids, (np.min([a for a, _ in s], 0), np.max([b for _, b in s], 0))), metres/130, f'{lod}/{src}.glb', kids) | {'extras': {'cells': 1}}]
    print(src, 'triangles', tris, 'trim', extra, 'boxes: houses', len(houses), 'skyline', len(sky)); return tiles.node(*around(kids), SKYLINE/130, None, kids+trim, 'ADD'), high      # trim hangs from the top: it comes and goes by itself

def skyline(out, block):
    """Joins the tiles' k/*.bin into far/<block>.bin (positions over the whole block, `cell` = row from the north x 12 + column) and writes index.json: which files there are, how many boxes in each, and which blocks count in WIDE steps."""
    B, high = {}, []
    for f in sorted((out/'k').glob('*.bin')):
        e, n = parse(f.stem); E, N = e//block*block, n//block*block; r = np.fromfile(f, REC).copy(); w = r['cell'] > 127; r['cell'] &= 127; i, j = (e-E)//1500, (N+block-1500-n)//1500
        r['x'] = (r['x'].astype(int)+65535*i)//(block//1500); r['z'] = (r['z'].astype(int)+65535*j)//(block//1500); r['cell'] = (j*3+2-r['cell']//3)*12+i*3+r['cell'] % 3; B.setdefault(f'{E}_{N}', []).append((r, w))
    (out/'far').mkdir(exist_ok=True); n = {}
    for name, rs in B.items():
        r, w = (np.concatenate(v) for v in zip(*rs))
        if w.any(): r['base'][~w] = np.round(r['base'][~w]/WIDE); high.append(name)      # one wide tile makes the whole block wide
        r = r[np.argsort(-r['size'].astype(int), kind='stable')]; n[name] = len(r); t = out/'far'/f'.{name}.{os.getpid()}'; t.write_bytes(r.tobytes()); os.replace(t, out/'far'/f'{name}.bin')
    t = out/f'.index.{os.getpid()}'; t.write_text(json.dumps({'block': block, 'far': n, **({'wide': high} if high else {}), 'tiles': {f.stem: f.stat().st_size//REC.itemsize for f in sorted((out/'b').glob('*.bin'))}}, separators=(',', ':'))); os.replace(t, out/'index.json')

def landmark_bids(fp):
    """Buildings that are not drawn: pieces of bridges (common/pieces.py) and those a hand-made landmark stands in for: listed by id, or mostly inside the listed outlines (other sources' copies)."""
    ids, area = replaced(), outline()
    beside = fp.source.eq('scan') & (fp.area < 400) & (fp.distance(area) < 3)          # masts and stairs of it that only the scan has
    return set(fp.bid[fp.id.astype(str).isin(ids) | (fp.geometry.intersection(area).area > .6*fp.area) | beside | pieces(fp)])

def main(src):
    """Saved shapes (build.py) on the drawn ground (retaining.level) -> `high` in buildings.parquet, the porches, the tiles."""
    d = WORK/'G5'; ground = WORK/'ground'/f'{src}.npz'; put = lambda t, name: (t.to_parquet(q := d/f'.tmp_{os.getpid()}'), os.replace(q, d/f'{src}_{name}.parquet'))
    if not ground.exists(): sys.exit(f'{src}: the drawn ground is missing ({ground}); run streets.ways, streets.level and retaining.level first')
    if ground.stat().st_mtime < (d/f'{src}_built.pkl').stat().st_mtime: print('NOTE: the drawn ground is older than these shapes')
    b = pickle.load(open(d/f'{src}_built.pkl', 'rb')); fp = gpd.read_parquet(d/f'{src}_buildings.parquet'); style = {r.bid: r for r in pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').itertuples()}
    for x in b: x['style'] = style.get(x['bid'])
    gone = landmark_bids(fp); print('left to landmarks:', [n if isinstance(n, str) else i for i, n in zip(fp.bid, fp['name']) if i in gone]) if gone else None
    fronts = Fronts(src)
    for x in b: x['fronts'] = fronts
    b = [x for x in b if x['bid'] not in gone]; high = {}; print('buildings with no style row:', sum(x['style'] is None for x in b))
    def write(tmp):
        if not b: return None
        n, h = run(src, b, fp.set_index('bid'), tmp); high.update(h); return n
    tiles.publish('buildings', src, write); rows = [x['porch'][2] for x in b if 'porch' in x]; print('porches:', len(rows))
    put(gpd.GeoDataFrame(rows, columns=['bid', 'geometry', 'floor', 'roof', 'foot', 'x', 'y', 'nx', 'ny', 'width'], geometry='geometry', crs=26910), 'porches')
    # `high`: the pavement on the building's highest side, above `ground`; the level floors are counted from there (facade.ts, balconies, doors)
    put(fp.assign(high=[high.get(k, 0.) for k in fp.bid]), 'buildings')

if __name__ == '__main__': main(sys.argv[1])
