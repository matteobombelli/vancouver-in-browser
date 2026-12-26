"""Things on the roofs: units measured in the scan, parapets, a little invented filler. usage: python -m pipeline.rooftops.pack 490500_5458500"""
import sys, time, base64, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry.polygon import orient
from pipeline.common.grid import WORK, LEAF, ORIGIN, parse, leaves, corner, world
from pipeline.common import tiles, parts
from pipeline.common.landmarks import roofs
from pipeline.rooftops.scene import NAMES, REC, SCALE, R, box_samples, main_angle
from pipeline.cars import decks
C = .5                                    # cell of the unit search, in the building's own frame
HOUSE = {'house', 'detached', 'terrace', 'shed', 'garage', 'roof', 'greenhouse'}
GREYS = [(150, 154, 156), (168, 170, 170), (128, 133, 136), (196, 196, 190), (206, 204, 196), (140, 104, 82)]   # galvanised, off-white, a little rust

def regions(u, v, h):
    """Cells of one building's high points, joined where neighbours are at about the same height. Returns a label per point."""
    i = ((u-u.min())/C).astype(int); j = ((v-v.min())/C).astype(int); W = j.max()+3
    key = i*W+j; cell, inv = np.unique(key, return_inverse=True); top = np.full(len(cell), -1e9); np.maximum.at(top, inv, h)
    a, b = [], []
    for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1), (0, 2), (2, 0)):     # reach of 2 cells: the scan leaves holes
        q = cell+di*W+dj; k = np.clip(np.searchsorted(cell, q), 0, len(cell)-1); ok = (cell[k] == q) & (abs(top-top[k]) < .7)
        a.append(np.flatnonzero(ok)); b.append(k[ok])
    a, b = np.concatenate(a), np.concatenate(b)
    return connected_components(coo_matrix((np.ones(len(a)), (a, b)), (len(cell),)*2), directed=False)[1][inv]

def split(u, v, depth=0):
    """Index sets of the points, cut until each fills most of its box (an L of ducts is not one block)."""
    idx = np.arange(len(u))
    if len(u) < 8 or depth > 4: return [idx]
    i = ((u-u.min())/C).astype(int); j = ((v-v.min())/C).astype(int); m = np.zeros((i.max()+1, j.max()+1), bool); m[i, j] = True
    m = ndi.binary_closing(np.pad(m, 2), np.ones((2, 2)))[2:-2, 2:-2]
    if m.mean() > .66 or max(m.shape) < 4: return [idx]
    # the cut that leaves the least empty box
    def waste(ax, k):
        tot = 0
        for q in (m[:k] if ax == 0 else m[:, :k], m[k:] if ax == 0 else m[:, k:]):
            a, b = np.nonzero(q); tot += (np.ptp(a)+1)*(np.ptp(b)+1) if len(a) else 0
        return tot
    _, ax, k = min((waste(ax, k), ax, k) for ax in (0, 1) for k in range(1, m.shape[ax]))
    low = (i if ax == 0 else j) < k
    if not low.any() or low.all(): return [idx]
    return [idx[s][t] for s in (low, ~low) for t in split(u[s], v[s], depth+1)]

def classify(w, d, h):
    long, short = max(w, d), min(w, d); area = w*d
    if long < 1.3 and h > 2.1: return 'mast'
    if long >= 3.5*short and short < 1.3: return 'duct'
    if area < 2 and h < 1.6: return 'vent'
    if (h > 2.1 and area >= 7) or area > 70: return 'hut'
    if long < 1.4*short and short >= 1.2 and h >= .75*short: return 'tank'
    if long < 2*short and area >= 5 and h >= 1.5: return 'tower'
    if area < 1.2: return 'vent'
    return 'ahu'

def settle(sc, bid, x, y, w, d, a):
    """Shrink the box until all of it is over this building's roof; returns (w, d, lowest roof under it) or None."""
    for _ in range(8):
        i, j = sc.cells(*box_samples(x, y, w+.2, d+.2, a))        # margin for the rounding in units.bin
        if (sc.id[i, j] == bid).all():
            z = sc.z[i, j]
            if np.ptp(z) < 1.6: return w, d, float(z.min())
        w, d = w*.88, d*.88
        if min(w, d) < .25: break

def units(sc, pts):
    out, why = [], {'few': 0, 'tree': 0, 'sliver': 0, 'edge': 0}
    for bid, p in pts.groupby('bid'):
        a = main_angle(sc.fp.geometry[bid]); c, s = np.cos(a), np.sin(a)
        x, y, z, h, multi = (p[k].to_numpy() for k in ('x', 'y', 'z', 'h', 'multi')); u = x*c+y*s; v = -x*s+y*c
        lab = regions(u, v, h); order = np.argsort(lab, kind='stable')
        for reg in np.split(order, np.flatnonzero(np.diff(lab[order]))+1):
            if len(reg) < 4: why['few'] += 1; continue
            if multi[reg].mean() > (.45 if len(reg) < 40 else .3):
                A = np.c_[x[reg]-x[reg].mean(), y[reg]-y[reg].mean(), np.ones(len(reg))]      # a solid top lies on a plane, leaves don't
                if len(reg) < 40 or np.median(abs(z[reg]-A@np.linalg.lstsq(A, z[reg], rcond=None)[0])) > .1: why['tree'] += 1; continue
            for part in split(u[reg], v[reg]):
                k = reg[part]
                if len(k) < 4: why['few'] += 1; continue
                lo, hi = np.array([u[k].min(), v[k].min()])-.2, np.array([u[k].max(), v[k].max()])+.2
                w, d = hi-lo; cu, cv = (lo+hi)/2; bx, by = cu*c-cv*s, cu*s+cv*c
                top = float(np.percentile(z[k], 75))
                if min(w, d) < .75 and max(w, d) > 3 and np.median(h[k]) < .9: why['sliver'] += 1; continue
                i, j = sc.cells(x[k], y[k])
                if not sc.flat[i, j].mean() > .5 and np.median(h[k]) < .8: why['sliver'] += 1; continue      # a sloped roof that doesn't quite fit
                if (f := settle(sc, bid, bx, by, w, d, a)) is None: why['edge'] += 1; continue
                w, d, base = f; base -= .04; H = top-base
                if H < .3 or H > 7: why['edge'] += 1; continue
                ang = a
                if max(w, d) < 1.3 and H > 2.1 and (multi[k].mean() > .25 or len(k) < 6): why['tree'] += 1; continue     # a lone tall speck: mast only if solid
                if d > w: w, d, ang = d, w, a+np.pi/2
                out.append(dict(bid=bid, x=bx, y=by, z=base, w=w, d=d, h=H, a=ang, kind=classify(w, d, H), real=True))
    return out, why

def without_cars(pts, cars):
    """The high points that are not a parked car's (decks.py)."""
    keep = np.ones(len(pts), bool); P = shapely.points(pts.x.to_numpy(), pts.y.to_numpy())
    for c in cars: keep &= ~((pts.bid.to_numpy() == c['bid']) & shapely.dwithin(P, c['box'], .25))
    return pts[keep]

def filler(sc, found, car_parks=()):
    """A few small things on big bare flat roofs. Seeded by building id; keeps clear of everything the scan saw."""
    out = []; taken = np.zeros_like(sc.inside)
    x, y, z, i, j = sc.all; hi = z > sc.zmax[i, j]+.35; taken[i[hi], j[hi]] = True
    for q in found:
        i, j = sc.cells(*box_samples(q['x'], q['y'], q['w']+.6, q['d']+.6, q['a'])); taken[i, j] = True
    taken = ndi.binary_dilation(taken, iterations=3)
    with np.errstate(invalid='ignore'): free = sc.inside & sc.flat & ~taken & (ndi.maximum_filter(sc.z, 9)-ndi.minimum_filter(sc.z, 9) < .15)
    ids = np.where(free, sc.id, 0); ii, jj = np.nonzero(ids); ids = ids[ii, jj]; o = np.argsort(ids, kind='stable'); ii, jj, ids = ii[o], jj[o], ids[o]
    cut = np.flatnonzero(np.diff(ids))+1
    used = {}
    for q in found: used[q['bid']] = used.get(q['bid'], 0)+q['w']*q['d']
    for ci, cj, bid in zip(np.split(ii, cut), np.split(jj, cut), ids[np.r_[0, cut]] if len(ids) else []):
        area = len(ci)*R*R; row = sc.fp.loc[bid]; tall = row.roof_max-row.ground
        deck = bid in car_parks          # only drains belong among parking bays
        if area < 120 or tall < 7 or row['class'] in HOUSE or used.get(bid, 0) > .08*area: continue
        rng = np.random.default_rng(int(bid)); a = main_angle(row.geometry); mine = []
        def put(kind, w, d, h, turn=0, n=1):
            for _ in range(n):
                for _try in range(6):
                    k = rng.integers(len(ci)); x = sc.x0+(cj[k]+.5)*R; y = sc.y1-(ci[k]+.5)*R; ang = a+turn
                    i, j = sc.cells(*box_samples(x, y, w+.5, d+.5, ang))
                    if not (free[i, j] & (sc.id[i, j] == bid)).all(): continue
                    if any(np.hypot(x-m['x'], y-m['y']) < (max(w, d)+max(m['w'], m['d']))/2+.5 for m in mine): continue
                    mine.append(dict(bid=bid, x=x, y=y, z=float(sc.z[i, j].min())-.02, w=w, d=d, h=h, a=ang, kind=kind, real=False)); break
        k = int(np.clip(area/250, 1, 5))
        put('drain', .4, .4, .07, n=k+1)
        if deck: out += mine; continue
        put('vent', .45, .45, rng.uniform(.45, .9), n=k+int(rng.integers(3)))
        if rng.random() < .6: put('hatch', 1.1, .9, .35)
        if rng.random() < .5: put('duct', rng.uniform(3, 8), .4, .55, turn=np.pi/2*rng.integers(2), n=int(rng.integers(1, 3)))
        if rng.random() < .25 and area > 300: put('skylight', 1.8, 1.4, .55, n=int(rng.integers(2, 5)))
        if tall > 40 or rng.random() < .12: put('mast', .5, .5, rng.uniform(2, 4.5), n=1+int(tall > 60))
        out += mine
    return out

def wall_colour(sc, bid):
    return np.array(sc.style.wall_rgb[bid]) if bid in sc.style.index else np.array([180, 176, 168])

def parapets(sc):
    """bid -> list of (rim polygon ring, roof height, parapet height, measured?, building id, segments)."""
    x, y, z, i, j = sc.all
    e = np.zeros(len(i)); B, M = 1000, 20                       # metres to the roof's edge, in strips with 5 m around them: right up to 3 m, more than that is not asked
    for a in range(0, sc.n, B):
        lo = max(a-M, 0); q = sc.id[lo:a+B+M]; k = (i >= a) & (i < a+B)
        if k.any(): e[k] = ndi.distance_transform_edt((ndi.minimum_filter(q, 3) == q) & (ndi.maximum_filter(q, 3) == q) & (q > 0), sampling=R)[i[k]-lo, j[k]]
    bid_at = sc.id[i, j]; over = z-sc.z[i, j]
    def per(mask, q):
        return pd.Series(over[mask]).groupby(bid_at[mask]).agg(['median' if q is None else (lambda v: v.quantile(q)), 'size']).set_axis(['v', 'n'], axis=1)
    rim = per((e < .6) & (over > -.6) & (over < 1.8), .7); mid = per((e > 1.2) & (e < 3) & (abs(over) < 1), None)
    out = []
    for b in sc.built:
        bid = b['bid']; row = sc.fp.loc[bid]; kind = int(sc.style['style'][bid]) if bid in sc.style.index else 0
        if row['class'] in HOUSE or kind == 5: continue
        levels = {}
        for wall, p, t, nr in b['lod']['2.2']:
            if not wall and nr[2] > .985: levels.setdefault(round(float(p[:, 2].mean())*2), []).extend(shapely.Polygon(p[k, :2]) for k in t)
        measured = None
        if bid in rim.index and bid in mid.index and rim.n[bid] >= 15 and mid.n[bid] >= 10:
            v = rim.v[bid]-mid.v[bid]
            if .3 <= v <= 1.4: measured = float(v)
        high = measured if measured is not None else (.5 if kind in (1, 2, 3, 4) else None)
        if high is None: continue
        for key, tris in levels.items():
            top = key/2
            if top-b['ground'] < 9.5: continue
            u = shapely.union_all([t.buffer(.02, join_style='mitre') for t in tris]).buffer(-.02, join_style='mitre').simplify(.25)
            for g in getattr(u, 'geoms', [u]):
                if g.is_empty or g.area < 50: continue
                g = orient(g, 1.0)              # outside ring anticlockwise, holes clockwise: the roof is on the left
                z0 = float(np.median([p[2] for w, q, t, n in b['lod']['2.2'] if not w and n[2] > .985 and round(float(q[:, 2].mean())*2) == key for p in q]))
                for ring in (g.exterior, *g.interiors):
                    out.append((np.asarray(ring.coords)[:-1], z0, high, measured is not None, bid))
    return out

def rim_mesh(sc, ring, z0, H, bid):
    """Quads (4 corners each, map coordinates) and their colours, only where the roof edge drops away."""
    T = .3; p = ring; q = np.roll(p, -1, 0); d = q-p; L = np.hypot(*d.T); keep = L > .05; p, q, d, L = p[keep], q[keep], d[keep], L[keep]
    if len(p) < 3: return [], 0.
    t = d/L[:, None]; left = np.c_[-t[:, 1], t[:, 0]]
    m = left+np.roll(left, 1, 0); m = m/np.maximum((m*left).sum(1), .45)[:, None]        # mitre at the start corner of each edge
    wall = wall_colour(sc, bid); face = (wall*1.08+6).clip(0, 255); cope = (wall*1.18+22).clip(0, 255); inner = wall*.82
    quads, length = [], 0.
    for k in range(len(p)):
        n = max(int(np.ceil(L[k])), 1); f = (np.arange(n)+.5)/n
        o = p[k]+f[:, None]*d[k]-left[k]*.45; i, j = sc.cells(o[:, 0], o[:, 1])
        drop = ~(sc.z[i, j] > z0-.6)                     # nothing at this height just outside
        edges = np.flatnonzero(np.diff(np.r_[False, drop, False].astype(int))).reshape(-1, 2)
        for a, b in edges:
            if (b-a)/n*L[k] < 1.: continue
            f0, f1 = a/n, b/n; length += (f1-f0)*L[k]
            def at(f, off):             # point at fraction f of the edge, moved `off` into the roof
                if f == 0: return p[k]+m[k]*off
                if f == 1: return q[k]+m[(k+1) % len(p)]*off
                return p[k]+f*d[k]+left[k]*off
            def strip(col, *section):   # section: (offset into the roof, height) pairs
                quads.append((np.array([[*at(f, o), z0+h] for f in (f0, f1) for o, h in section]), col))
            strip(face, (-.03, -.08), (-.03, H-.09))                    # outer face, flush with the wall
            strip(cope, (-.07, H-.09), (-.07, H), (T+.04, H))           # coping: lip and top
            strip(inner, (T, H), (T, -.05))
            for f_, rev in ((f0, True), (f1, False)):       # close the ends of a run
                if 0 < f_ < 1 or not drop[0 if f_ == 0 else -1]:
                    c = [[*at(f_, o), z0+h] for o, h in ((-.03, -.05), (-.03, H), (T, H), (T, -.05))]
                    strip_ = c[::-1] if rev else c; quads.append((np.array([strip_[0], strip_[1], strip_[3], strip_[2]]), inner))
    return quads, length

def mesh(strips, name):
    """strips: (2n points, colour): the n points of a cross-section at one end, then at the other. Map coordinates."""
    e0, n0 = parse(name)
    if not strips: strips = [(np.tile([e0+1., n0+1., -50.], (4, 1)), np.zeros(3))]      # a leaf with units but no parapet still needs a tile
    P = np.concatenate([q for q, _ in strips]); col = np.concatenate([np.tile(c, (len(q), 1)) for q, c in strips]); I, k = [], 0
    for q, _ in strips:
        n = len(q)//2; a = k+np.arange(n-1); I.append(np.c_[a, a+n, a+n+1, a, a+n+1, a+1].ravel()); k += len(q)
    P = np.c_[P[:, 0]-e0, P[:, 2], -(P[:, 1]-n0)]
    return {'POSITION': P.astype('f4'), 'COLOR_0': np.c_[col.clip(0, 255), np.full(len(col), 255)].astype('u1'), 'indices': np.concatenate(I).astype('u4')}

def warning_lights(sc):
    """Red lights on the highest corner of towers over 130 m."""
    out = []
    for b in sc.built:
        row = sc.fp.loc[b['bid']]
        if row.roof_max-row.ground < 130: continue
        P = np.concatenate([p for w, p, t, n in b['lod']['2.2'] if not w and p[:, 2].max() > row.roof_max-1.5])
        c = P.mean(0); d = np.linalg.norm(P[:, :2]-c[:2], axis=1)
        for q in (P[np.argmax(d)], P[np.argmax(np.linalg.norm(P[:, :2]-P[np.argmax(d), :2], axis=1))]):
            q = q[:2]+(c[:2]-q[:2])*.06; out.append([*np.round(world(q[0], q[1], row.roof_max+.9), 2)])
    return out

def run(src):
    if not len(gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet', columns=['bid', 'geometry'])): return print('no buildings')
    t0 = time.time(); lap = lambda n: print(f'{n} {time.time()-t0:.0f}s', flush=True)
    sc, parks, cars = decks.find(src); lap(f'roofs, {len(cars)} cars on car parks'); pts = sc.points(); lap(f'{len(pts)} high points')
    found, why = units(sc, without_cars(pts, cars)); lap(f'{len(found)} measured, rejected {why}')
    before, _ = units(sc, pts[pts.bid.isin(parks)])
    for b in parks:
        was = sum(q['bid'] == b for q in before); now = sum(q['bid'] == b for q in found)
        print(f'car park {b} at {sc.fp.geometry[b].centroid.x:.0f},{sc.fp.geometry[b].centroid.y:.0f}: cars {sum(c["bid"] == b for c in cars)}, measured units {was} -> {now}')
    made = filler(sc, found, parks); lap(f'{len(made)} invented')
    if own := roofs(src): own = shapely.union_all(own); found, made = ([q for q in L if not own.contains(shapely.Point(q['x'], q['y']))] for L in (found, made))
    rims = parapets(sc); lap('rims')
    e0, n0 = parse(src); tall = [q['z'] for q in found+made]; OFFSET = [e0-ORIGIN[0]-100, -20 if max(tall, default=0) < 300 else int(min(tall))-5, -(n0-ORIGIN[1])-1600]      # 16 bits of 5 mm: 327 m
    leaf = lambda x, y: f'{e0+int(np.clip((x-e0)//LEAF, 0, 2))*LEAF}_{n0+int(np.clip((y-n0)//LEAF, 0, 2))*LEAF}'
    held = pd.Series([leaf(q['x'], q['y']) for q in found+made]+[leaf(*r[0].mean(0)) for r in rims]).value_counts()
    into = {n: next((m for m in (f'{parse(n)[0]}_{parse(n)[1]-LEAF}', f'{parse(n)[0]-LEAF}_{parse(n)[1]}') if held.get(m, 0) >= 100), n) for n, c in held.items() if c < 100}   # a near-empty leaf is not worth a draw call
    home = lambda x, y: into.get(leaf(x, y), leaf(x, y))
    Q = {n: [] for n in leaves(src)}; length = {True: 0., False: 0.}
    for ring, z0, H, measured, bid in rims:
        q, l = rim_mesh(sc, ring, z0, H, bid); Q[home(*ring.mean(0))] += q; length[measured] += l
    print(f'parapet metres: measured height {length[True]:.0f}, default 0.5 m {length[False]:.0f}')
    # records, 14 bytes: world x, y, z (u16: see SCALE), w d h (decimetres), angle (256ths), kind (+128 = measured), r g b
    U = found+made; rec = np.zeros(len(U), REC); rng = np.random.default_rng(7); pick = rng.choice(len(GREYS), len(U), p=[.3, .2, .17, .15, .12, .06])
    where = np.array([home(q['x'], q['y']) for q in U]); OFF = np.tile(np.array(OFFSET, float), (len(U), 1))
    if len(U) and max(tall)-OFFSET[1] >= 327:      # from the shore up a mountain: each leaf counts from its own lowest roof
        for n in set(where): z = np.array(tall)[where == n]; OFF[where == n, 1] = int(z.min())-5; assert np.ptp(z) < 320, 'roofs too far apart in height'
    for r, q, g, o in zip(rec, U, pick, OFF):
        r['p'] = np.floor((np.array(world(q['x'], q['y'], q['z']))-o)*SCALE+[.5, 0, .5]); r['s'] = np.clip(np.floor(np.array([q['w'], q['d'], q['h']])*10+[0, 0, .5]), 1, 255)
        r['a'] = round((q['a'] % (2*np.pi))/(2*np.pi)*256) % 256; r['k'] = NAMES.index(q['kind'])+128*q['real']
        r['c'] = (wall_colour(sc, q['bid'])*1.05+8).clip(0, 255) if q['kind'] == 'hut' else (GREYS[2] if q['kind'] == 'mast' else (118, 116, 110) if q['kind'] == 'drain' else GREYS[g])
    def write(tmp):
        kids, lo, hi = [], [], []
        for n in leaves(src):
            mine = rec[where == n] if len(U) else rec
            if not Q[n] and not len(mine): continue
            off = OFF[where == n][0].tolist() if len(mine) else OFFSET; m = mesh(Q[n], n); o = np.array(corner(n)); P = m['POSITION']+o; wide = 1+(n in into.values())      # it may also hold its neighbour's
            tiles.glb(tmp/'0'/f'{n}.glb', [m], n, extras={'units': base64.b64encode(mine.tobytes()).decode(), 'offset': off})
            top = max(P[:, 1].max()+8, mine['p'][:, 1].max(initial=0)/SCALE[1]+off[1]+8)
            a, b = np.array([o[0], 0, o[2]-LEAF*wide]), np.array([o[0]+LEAF*wide, top, o[2]]); lo.append(a); hi.append(b); kids.append(tiles.within(tiles.node(a, b, 0, f'0/{n}.glb'), 1300))      # rooftops.ts hides them there
        return tiles.node(np.min(lo, 0), np.max(hi, 0), 1000, None, kids, 'ADD') if kids else None
    size = tiles.publish('rooftops', src, write); (WORK/'S5').mkdir(exist_ok=True); np.savez(WORK/'S5'/f'{src}.npz', rec=rec, offset=OFF); lights = warning_lights(sc)
    parts.publish('rooftops', src, None, {'stride': REC.itemsize, 'kinds': NAMES, 'scale': SCALE}, {'lights': lights})
    for k in (True, False):
        v, c = np.unique([q['kind'] for q in U if q['real'] == k], return_counts=True); print('measured' if k else 'invented', dict(zip(v.tolist(), c.tolist())))
    print('parapet tris', sum(len(q)-2 for v in Q.values() for q, _ in v), 'bytes', size); lap('done')

if __name__ == '__main__': run(sys.argv[1])
