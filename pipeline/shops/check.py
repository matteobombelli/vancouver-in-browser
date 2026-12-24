"""Reads the published parts back and checks them against the drawn walls and ground: python -m pipeline.shops.check SRC
Fails on: a part not fixed to a wall (directly or through its own sign), two owners' signs or doors in one another, a door under or over
its pavement or steps, steps on the sidewalk or road."""
import sys, json, pickle, numpy as np, pandas as pd, shapely
from pipeline.common.grid import WORK, ORIGIN, OUT
from pipeline.common import parts
from pipeline.shops.pack import World, TAGS, SOLID, BOX, AWNING, TEXT, TEXTLIT, TEXTLAMP, NUMBER, SHOPDOOR, MAIN, DOOR, STEPS, GARAGE, CAFE, col, ALL

def run(src):
    if src not in json.loads((OUT/'shops/index.json').read_text()).get('tiles', {}): print(src, 'no doors or signs'); return
    rec, head = parts.read('shops', src); meta = np.load(WORK/'C6'/f'{src}.npz'); owner, tag = meta['owner'], np.array(TAGS)[meta['tag']]
    assert len(rec) == len(owner), 'records and owners are from different runs'
    names = pd.read_parquet(WORK/'names'/f'{src}_names.parquet'); W = World(src); cx, cy, cz = parts.corner(src); row = head['tiles'][src]['row']
    x = cx+rec['x']/head['xz']-head['pad']; z = cz+rec['z']/head['xz']-head['pad']; y = rec['y']/100-10+parts.lift(head, src)
    P = np.c_[x+ORIGIN[0], ORIGIN[1]-z]; yaw = rec['yaw']/65536*2*np.pi; N = np.c_[np.sin(yaw), -np.cos(yaw)]; U = np.c_[np.cos(yaw), np.sin(yaw)]
    k = rec['kind']; a, b, u_, w_ = rec['a'].astype(float), rec['b'].astype(float), rec['u'].astype(float), rec['w'].astype(float)
    letters = (k >= TEXT) & (k <= NUMBER)
    wide = np.where(letters, a/100*w_/row, a*.05); high = np.where(letters, a/100, b*.02)
    wide = np.where(k == NUMBER, a/100*head['digit']*b, wide)
    deep = np.where(np.isin(k, [BOX, AWNING, STEPS, CAFE]), u_/100, np.where(letters, .0, .1))
    z0 = np.where(np.isin(k, [AWNING, SHOPDOOR, MAIN, DOOR, STEPS, GARAGE, CAFE]), y, y-high/2); z1 = z0+high
    out0 = np.where(np.isin(k, [BOX]), -deep/2, np.where(np.isin(k, [SHOPDOOR, MAIN, DOOR, GARAGE]), -.02, 0))
    out1 = np.where(k == BOX, deep/2, np.where(np.isin(k, [SHOPDOOR, MAIN, DOOR, GARAGE]), .1, np.where(k == CAFE, deep/2, deep)))
    out0 = np.where(k == CAFE, -deep/2, out0)
    out0 = np.where(tag == 'letters', -.045, out0)                           # loose letters stand 4.5 cm off the wall

    F = []
    for bl in pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')):
        for wall, p, _, n in bl['lod']['2.2']:
            L = np.hypot(n[0], n[1])
            if wall and L > .9:
                n2 = n[:2]/L; s = p[:, :2]@[-n2[1], n2[0]]; F.append((*n2, np.mean(p[:, :2]@n2), s.min(), s.max(), min(p[:, 2].min(), bl['ground']-3), p[:, 2].max()))
    F = np.array(F)
    Fn = F[:, :2]; ends = lambda s: np.multiply.outer(F[:, s], 1)[:, None]*np.c_[-Fn[:, 1], Fn[:, 0]]+F[:, 2, None]*Fn
    ftree = shapely.STRtree(shapely.linestrings(np.stack([ends(3), ends(4)], 1)))
    def on_wall(i):
        """Is the part's back within 6 cm of one wall plane at both of its ends?"""
        n, u = N[i], U[i]
        for t in (-.42, .42):
            q = P[i]+n*out0[i]+u*t*wide[i]; f = F[ftree.query(shapely.Point(q), predicate='dwithin', distance=.5)]; f = f[f[:, :2]@n > .998]; along = f[:, 1]*-q[0]+f[:, 0]*q[1]; yy = (z0[i]+z1[i])/2
            g = f[(along >= f[:, 3]-.08) & (along <= f[:, 4]+.08) & (yy >= f[:, 5]-.05) & (yy <= f[:, 6]+.05)]
            if not len(g) or np.abs(g[:, :2]@q-g[:, 2]).min() > .07: return False
        return True

    groups = {}
    for i, o in enumerate(owner): groups.setdefault(int(o), []).append(i)
    floating = []
    for o, g in groups.items():
        base = next((i for i in g if tag[i] != 'text'), g[0]); n, u = N[base], U[base]
        g = [i for i in g if tag[i] != 'cafe']
        if not g: continue
        turned = np.abs(N[g]@n) < .5
        du = np.where(turned, out1[g]-out0[g]+.02, wide[g]); d0 = np.where(turned, P[g]@n-wide[g]/2, P[g]@n+out0[g]); d1 = np.where(turned, P[g]@n+wide[g]/2, P[g]@n+out1[g])
        lo = np.c_[P[g]@u-du/2, z0[g], d0]; hi = np.c_[P[g]@u+du/2, z1[g], d1]
        held = np.array([abs(N[i]@n) > .99 and on_wall(i) for i in g])
        touch = ((lo[:, None] <= hi[None]+.06) & (hi[:, None] >= lo[None]-.06)).all(2)          # records are good to 2.5 cm
        for _ in range(8): held = held | (touch & held[None]).any(1)
        floating += [g[j] for j in np.flatnonzero(~held)]

    def poly(i, shrink=.0):
        n, u, p = N[i], U[i], P[i]; w, o0, o1 = max(wide[i]-2*shrink, .01), out0[i]+shrink, out1[i]-shrink
        if o1-o0 < .02: o0, o1 = o0-.01, o0+.01
        return shapely.Polygon([p-u*w/2+n*o0, p+u*w/2+n*o0, p+u*w/2+n*o1, p-u*w/2+n*o1])
    solid = [i for i in range(len(rec)) if tag[i] in SOLID]
    geo = np.array([poly(i, .02) for i in solid], object); tree = shapely.STRtree(geo); over = []
    for i, j in zip(*tree.query(geo, predicate='intersects')):
        A, B = solid[i], solid[j]
        if i < j and owner[A] != owner[B] and min(z1[A], z1[B])-max(z0[A], z0[B]) > .03 and geo[i].intersection(geo[j]).area > .004: over.append((A, B))

    doors = np.flatnonzero(np.isin(tag, ['door', 'garage'])); g = np.maximum(W.ground(P[doors]+N[doors]*.1), W.ground(P[doors]+N[doors]*.38)); stairs = {int(owner[i]): i for i in np.flatnonzero(tag == 'steps')}
    bad = []; road = []
    for i, gg in zip(doors, g):
        s = stairs.get(int(owner[i]))
        if s is None:
            if not -.04 <= y[i]-gg <= .2: bad.append((i, round(float(y[i]-gg), 3)))
        else:
            foot = W.ground((P[s]+N[s]*deep[s])[None])[0]
            if abs(y[i]-(y[s]+high[s])) > .04 or y[s]-foot > .2 or y[i]-gg < -.04: bad.append((i, y[i]-(y[s]+high[s]), y[s]-foot, y[i]-gg))
            if poly(s, .03).intersection(W.public).area > .03: road.append(s)
    hang = [i for i in np.flatnonzero(np.isin(tag, ['awning', 'blade', 'canopy', 'valance'])) if z0[i]-W.ground(shapely.get_coordinates(poly(i))[:4]).max() < 2.2]

    count = pd.Series(tag).value_counts().to_dict()
    print(f'{src}: {len(rec)} parts {count}')
    print('  models: ' + ', '.join(f'{n} {int((k == v).sum())}' for n, v in (('shop doors', SHOPDOOR), ('lobbies', MAIN), ('doors', DOOR), ('steps', STEPS), ('garages', GARAGE), ('cafe sets', CAFE), ('house numbers', NUMBER))))
    shown = {int(o) for o in owner if o >= 0}
    for role in ('shop', 'building'):
        have = names.index[names.role == role]; n = sum(i in shown for i in have)
        print(f'  {role} names shown {n} of {len(have)} ({100*n/max(len(have), 1):.1f}%)')
    for what, lst in (('parts away from a wall', floating), ('overlapping signs or doors', over), ('doors off their pavement or steps', bad), ('steps on the sidewalk or road', road), ('overhangs under 2.2 m', hang)):
        first = [(str(tag[e[0]]), P[e[0]].round(1).tolist(), *e[1:]) if isinstance(e, tuple) else (str(tag[e]), P[e].round(1).tolist()) for e in lst[:3]]
        print(f'  {what}: {len(lst)}', first if lst else '')
    f = OUT/'shops'; print(f'  bin {(f/f"{src}.bin").stat().st_size//1024} KB, atlas {(f/f"{src}.png").stat().st_size//1024} KB')
    assert not (floating or over or bad or road), 'check failed'

if __name__ == '__main__': run(sys.argv[1])
