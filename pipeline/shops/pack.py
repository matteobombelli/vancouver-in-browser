"""Shop signs, building names, doors and entrances: python -m pipeline.shops.pack 490500_5458500
Who is where and where the doors are: pipeline.names (data/work/names). Sign styles, colours, fonts and door designs are INVENTED, seeded by name and place.
-> tiles/shops/SRC.bin (16 bytes a part, see REC), SRC.png (lettering), index.json; data/work/C6/SRC.npz says who owns which part (for check.py),
SRC_fronts.pkl which wall each shop and door ended up on (for pipeline.interiors.pack, which comes after this step)."""
import sys, os, re, time, zlib, pickle, types, numpy as np, pandas as pd, shapely
from pipeline.common.grid import WORK, OUT, SRC, parse, world
from pipeline.common import parts
from pipeline.common.ground import height as bare
from pipeline.streets.pack import Ground, vectors, surfaces
from pipeline.buildings.pack import pavement
from pipeline.buildings.fronts import Fronts, GROUND
from pipeline.shops import atlas

BOX, AWNING, TEXT, TEXTLIT, TEXTLAMP, NUMBER, SHOPDOOR, MAIN, DOOR, STEPS, GARAGE, CAFE = range(12)
TAGS = 'board letters awning valance blade arm lamp paper door number steps garage cafe text canopy'.split()
SOLID = {'board', 'letters', 'awning', 'valance', 'blade', 'paper', 'door', 'canopy', 'garage'}
REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('yaw', '<u2'), ('kind', 'u1'), ('col', 'u1'), ('a', 'u1'), ('b', 'u1'), ('u', '<u2'), ('w', '<u2')])
XZ, PAD = 40., 60.                                    # units of x and z, and how far a tile's parts may reach beyond it

WHITE, CREAM, BLACK, DARK, STEEL, GOLD, BRASS, BRONZE, SILVER, PAPER = 0xf1efe8, 0xe9dfc4, 0x17181a, 0x26282a, 0x9a9fa3, 0xd9b45a, 0xb99a5b, 0x3a2f26, 0xc9ccd0, 0xc9b896
PALETTE = []
def col(rgb):
    if rgb not in PALETTE: PALETTE.append(rgb)
    return PALETTE.index(rgb)
for c in (WHITE, CREAM, BLACK, DARK, STEEL, GOLD, BRASS, BRONZE, SILVER, PAPER): col(c)

# kind -> (board and letter colours, fonts)
LOOK = dict(
    restaurant=([(0x8a1f1a, CREAM), (0x1f3d2e, CREAM), (0x222326, WHITE), (0xc9962c, BLACK), (0x17304f, CREAM), (CREAM, 0x7a1f14), (0x111111, GOLD)], 'serif slab script narrow type gill'),
    noodle=([(0xb3231b, 0xffd23f), (0xf2b81f, 0x8f1511), (0x151515, 0xff5a36), (0xd9421c, WHITE), (WHITE, 0xc01f1f), (0x0f6e5a, 0xffe9a8)], 'round chalk slab narrow'),
    cafe=([(0x3a2a20, CREAM), (CREAM, 0x3a1d12), (0x1f3d33, CREAM), (0x222222, WHITE), (0x8a5a34, WHITE), (0xdfd2bc, 0x2b2b2b)], 'script serif type futura gill'),
    bar=([(0x111214, GOLD), (0x3b1420, CREAM), (0x14261f, GOLD), (0x222222, WHITE)], 'serif times narrow slab'),
    bakery=([(CREAM, 0x6b3a1e), (0x6b3a1e, CREAM), (0xe8c9c0, 0x4a2a22), (0x2f4a5a, CREAM)], 'script type serif round'),
    grocery=([(0x1f6b3a, WHITE), (0xa82a22, WHITE), (0xe4bd2a, BLACK), (WHITE, 0x1f6b3a), (0x2d5d2a, CREAM)], 'sans round narrow slab'),
    pharmacy=([(WHITE, 0x1f5aa6), (0x1f6b4a, WHITE), (0x1f4f9a, WHITE), (WHITE, 0xb3231b)], 'sans gill'),
    health=([(WHITE, 0x17506b), (0x1d5b63, WHITE), (0x2b4a63, WHITE), (WHITE, 0x2f6b4a), (0xe9ece8, 0x333a40)], 'sans gill futura'),
    beauty=([(0x141414, WHITE), (WHITE, 0x222222), (0xe6cfc8, 0x3a2a2a), (0x2b2b2e, GOLD), (0x5b3a63, WHITE)], 'didot futura gill script'),
    bank=([(0x0e2a4a, WHITE), (0x2b2d30, WHITE), (0x3a4248, WHITE), (WHITE, 0x0e2a4a)], 'sans gill'),
    clothing=([(BLACK, WHITE), (WHITE, BLACK), (0x2b2d30, WHITE), (0xd8d3c8, 0x222222)], 'futura didot gill times sans'),
    other=([(0x17304f, WHITE), (0x2b2d30, WHITE), (WHITE, 0x17304f), (BLACK, WHITE), (0x1d5b63, WHITE), (0xd8d3c8, 0x222222), (0x6e1f1c, CREAM), (0x3b2352, WHITE)], 'sans futura gill serif narrow slab'))
for k, like in dict(sport='clothing', office='health', services='other', industry='other', auto='grocery', hotel='bar', culture='bar', school='health', worship='health', public='bank', apartment='bank').items():
    LOOK[k] = LOOK[like]
NOODLE = re.compile(r'pho\b|phở|ramen|noodle|sushi|izakaya|wok|thai|viet|szechuan|sichuan|dumpling|dim sum|bubble|boba|tea\b|taco|pizz|donair|shawarma|curry|burger|chicken|bbq|wonton|hot ?pot', re.I)
# well-known chains: plain words in their usual colours, no logos
CHAINS = [(k, b, i, f) for k, b, i, f in [
    ('starbucks', 0x00623b, WHITE, 'sans'), ('tim hortons', 0xb01e2e, WHITE, 'serif'), ("mcdonald", 0xb5121b, 0xffc72c, 'round'), ('subway', 0x00803c, 0xffd200, 'narrow'), (r'^a&w\b', 0xe86a10, 0x4a2410, 'round'),
    (r'\brbc\b|royal bank', 0x0051a5, WHITE, 'sans'), (r'^td\b', 0x00823c, WHITE, 'sans'), ('scotiabank', 0xd2001f, WHITE, 'sans'), (r'^bmo\b|bank of montreal', 0x0075be, WHITE, 'sans'), (r'^cibc\b', 0x8b1d41, WHITE, 'sans'),
    ('national bank', 0xc8102e, WHITE, 'sans'), ('vancity', WHITE, 0xb5121b, 'gill'), ('london drugs', 0x0a3a82, WHITE, 'serif'), ('shoppers drug', WHITE, 0xd2001f, 'sans'), ('safeway', 0xc8102e, WHITE, 'sans'),
    ('save-on', 0x007a43, 0xffe14d, 'round'), ('whole foods', 0x00543c, WHITE, 'gill'), (r'^iga\b', 0xc8102e, WHITE, 'sans'), ('no frills', 0xffd200, BLACK, 'sans'), (r'7-eleven', WHITE, 0x007a53, 'sans'),
    ('dollarama', 0x00754a, 0xffd200, 'sans'), ('blenz', 0x2d1a12, WHITE, 'serif'), ('jj bean', 0x3a2418, CREAM, 'slab'), ('waves coffee', 0x123c5a, WHITE, 'gill'), ('freshslice', 0xd2231a, 0xffd200, 'round'),
    ('telus', WHITE, 0x4b286d, 'round'), ('rogers', 0xc8102e, WHITE, 'sans'), (r'^bell\b', 0x0055a4, WHITE, 'sans'), (r'^fido\b', 0xffd200, BLACK, 'round'), ('lululemon', BLACK, WHITE, 'futura'),
    ('bc liquor', WHITE, 0x7a1f2b, 'gill'), ('cactus club', 0x111111, WHITE, 'futura'), ('white spot', 0x0a5c36, WHITE, 'serif'), ('aritzia', WHITE, BLACK, 'gill'), ('canada post', WHITE, 0xc8102e, 'sans')]]

def rng_of(*a): return np.random.default_rng(zlib.crc32(repr(a).encode()))
def glsl(a, b, c):
    """facade.ts's hash(), in the same 32-bit floats."""
    p = np.array([a, b, c], 'f4')*np.float32(.1031); p -= np.floor(p); p += (p*(p[::-1]+np.float32(31.32))).sum(dtype='f4'); v = (p[0]+p[1])*p[2]; return float(v-np.floor(v))
def lum(rgb): return .3*(rgb >> 16)+.6*(rgb >> 8 & 255)+.1*(rgb & 255)
def contrast(a, b):
    """How well one colour reads on the other, as web pages measure it: 1 not at all, 21 black on white."""
    a, b = sorted(sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4) for w, v in zip((.2126, .7152, .0722), [(c >> k & 255)/255 for k in (16, 8, 0)])) for c in (a, b)); return (b+.05)/(a+.05)

class World:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); s.o = np.array([s.e0, s.n0]); load, r = vectors(src); _, s.closed, s.walk = surfaces(load, r)
        s.G = Ground(src); s.H = bare(src); shapely.prepare(s.walk); shapely.prepare(s.closed)
        s.public = shapely.union(s.walk, s.closed); shapely.prepare(s.public)
        built = pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb'))
        st = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').set_index('bid'); st = st[~st.index.duplicated()]
        foot = pd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet', columns=['bid']); s.high = {}
        fronts = Fronts(src); hulls, faces = [], []                          # drawn walls: what facade.ts is given for each
        for b in built:
            bid = b['bid']; y = st.loc[bid] if bid in st.index else None
            style = int(y['style']) if y is not None else 3; fh = min(round(float(y.floor_height)/.025), 255)*.025 if y is not None else 0
            sides, high = pavement(b, s.H); s.high[bid] = high; fh = fronts.floors(b, style, fh, high)[1]; wall = tuple(int(c) for c in y.wall_rgb) if y is not None else (190, 185, 175)
            for k, (w, p, t, n) in enumerate(b['lod']['2.2']):
                if not w: continue
                L = np.hypot(n[0], n[1])
                if L < .9: continue
                n2 = np.array([n[0], n[1]])/L; u = np.array([-n2[1], n2[0]]); a = (p[:, :2]-s.o)@u; wide = a.max()-a.min()
                v = p[:, 2]-b['ground']; low = v < .6
                if not low.any() or low.all(): continue
                if wide < 1.8 or v.max()-max(v.min(), 0) < 2.5: wide_ = 0
                else: wide_ = wide
                g = sides.get(k, (0., 0.))
                if np.ptp(a[low]) < .3: continue
                faces.append(dict(bid=bid, p=p[:, :2]-s.o, low=low, n=n2, u=u, off=float(np.mean((p[:, :2]-s.o)@n2)), a=float(a[low].min()), b=float(a[low].max()), x0=float(a.min()), base=b['ground'], top=float(p[~low, 2].min()),
                                  wide=float(wide_), g=g, high=high, style=style, fh=fh, side=fronts.side(bid, style, p, n), seed=bid % 251, wall=(wall[0] << 16) | (wall[1] << 8) | wall[2]))
        s.faces = faces
        import geopandas as gpd
        fp = gpd.read_parquet(WORK/'G5'/f'{src}_around.parquet'); s.polys = fp.geometry.values; s.ptree = shapely.STRtree(s.polys)
        s.cuts = [(shapely.LineString(s.o+np.multiply.outer([f['a']+.02, f['b']-.02], f['u'])+f['off']*f['n']), f['base']-3, f['top']) for f in faces if f['b']-f['a'] > .1]
        s.ctree = shapely.STRtree([c[0] for c in s.cuts])
        s.look = dict(zip(st.index, st['look'].astype(int))) if 'look' in st else {}; s.runs = s.join(); s.let = []; s.numbers = {}; s.rtree = shapely.STRtree([r.seg for r in s.runs])

    def buried(s, t):
        """Does another drawn wall (a turret, a bay, a pier) stand through or in front of part of this?"""
        r = t.r
        for p in t.p:
            if p['tag'] not in SOLID: continue
            q, w, z, h = p['q'], p['w'], p['z'], p['h']; z0, z1 = (z, z+h) if p['kind'] in (AWNING, SHOPDOOR, MAIN, DOOR, GARAGE) else (z-h/2, z+h/2)
            o1 = max(p['out']+(p['d']/2 if p['kind'] == BOX else .08), .45)
            g = shapely.Polygon(r.xy(np.array([q-w/2+.06, q+w/2-.06, q+w/2-.06, q-w/2+.06]), np.array([.05, .05, o1, o1])))
            for i in s.ctree.query(g, predicate='intersects'):
                _, a, b = s.cuts[i]
                if min(z1, b)-max(z0, a) > .05: return True
        return False

    def ground(s, xy):
        """The drawn ground under each point, pavement included."""
        xy = np.atleast_2d(xy); inx = (xy[:, 0] >= s.e0) & (xy[:, 0] <= s.e0+SRC) & (xy[:, 1] >= s.n0) & (xy[:, 1] <= s.n0+SRC)
        z = np.where(inx, s.G(xy), np.maximum(s.H(*xy.T), .45)); return z+.15*shapely.contains_xy(s.walk, *xy.T)
    def inside(s, xy):
        hit = np.zeros(len(xy), bool); hit[s.ptree.query(shapely.points(xy), predicate='within')[0]] = True; return hit

    def join(s):
        """Faces of one building in one plane, joined into runs; `open` = the stretches with free air in front."""
        groups = {}
        for f in s.faces: groups.setdefault(f['bid'], []).append(f)
        runs = []
        for g in groups.values():                        # a face joins a run only if it lies in that run's plane to 3 cm
            mine = []
            for f in sorted(g, key=lambda f: f['a']-f['b']):
                for r in mine:
                    if f['n']@r.n < .999 or np.ptp(f['p']@r.n) > .06 or np.abs(f['p']@r.n-r.off).max() > .03: continue
                    a = f['p']@r.u; lo, hi = a[f['low']].min(), a[f['low']].max()
                    if lo > r.b+.06 or hi < r.a-.06: continue
                    f.update(n=r.n, u=r.u, off=r.off, a=float(lo), b=float(hi), x0=float(a.min())); r.a = min(r.a, f['a']); r.b = max(r.b, f['b']); r.faces.append(f); break
                else: mine.append(Run(f, s.o))
            runs += mine
        runs = [r for r in runs if r.b-r.a >= 1.2]
        for r in runs:
            k = np.arange(r.a+.05, r.b, .25)
            free = ~s.inside(r.xy(k, .35)) & ~s.inside(r.xy(k, 1.0))
            edges = np.flatnonzero(np.diff(np.r_[0, free.astype(int), 0]))
            r.open = [(k[i]-.05, min(k[j-1]+.2, r.b)) for i, j in edges.reshape(-1, 2) if min(k[j-1]+.2, r.b)-k[i]+.05 >= 1.1]
            r.seg = shapely.LineString(r.xy(np.array([r.a, r.b]), 0))
        return [r for r in runs if r.open]

    def snap(s, p, n, half, least=0.):
        """The drawn wall meant by a point on a footprint: -> (run, q, open stretch) or None. least: how wide a wall it should be, else a wider one near by wins: a shop is not a pillar."""
        best = None
        for i in s.rtree.query(shapely.Point(p), predicate='dwithin', distance=7):
            r = s.runs[i]; dot = float(r.n@n)
            if dot < .85: continue
            q = float(r.u@(p-s.o)); perp = abs(float(r.n@(p-s.o))-r.off)
            for a, b in r.open:
                c = min(max(q, a+min(half, (b-a)/2)), b-min(half, (b-a)/2))
                cost = perp+abs(c-q)*1.2+(1-dot)*10+(0 if b-a >= 2*half else 1)
                if cost < 7 and (best is None or cost+max(0, least-b+a)*1.6 < best[0]): best = (cost+max(0, least-b+a)*1.6, r, c, (a, b))
        if least and (best is None or best[3][1]-best[3][0] < 2.6):   # a corner unit pinned to a sliver of wall: round the corner
            turn = None
            for i in s.rtree.query(shapely.Point(p), predicate='dwithin', distance=12):
                r = s.runs[i]; dot = float(r.n@n)
                if dot < -.2: continue
                q = float(r.u@(p-s.o))
                for a, b in r.open:
                    if b-a < 3.6: continue
                    lo, hi = a+min(half, (b-a)/2), b-min(half, (b-a)/2); let = [(x, y) for k, x, y in s.let if k is r]
                    for c in [q]+[x-half-.1 for x, _ in let]+[y+half+.1 for _, y in let]:                 # beside what is let already
                        c = min(max(c, lo), hi); taken = sum(max(0, min(y, c+half)-max(x, c-half)) for x, y in let)
                        cost = float(np.hypot(*(r.xy(c)-p)))-min(half, 3)+(1-dot)*2+taken*2+(2 if best and r.bid != best[1].bid else 0)
                        if cost < 9 and (turn is None or cost < turn[0]): turn = (cost, r, c, (a, b))
            best = turn or best
        return best and best[1:]

class Run:
    def __init__(s, f, o): s.o = o; s.n, s.u, s.off, s.a, s.b, s.bid, s.faces, s.open = f['n'], f['u'], f['off'], f['a'], f['b'], f['bid'], [f], []
    def xy(s, q, out=0.): return s.o+np.multiply.outer(q, s.u)+np.multiply.outer(np.broadcast_to(s.off+out, np.shape(q)), s.n)
    def face(s, q): return min(s.faces, key=lambda f: max(f['a']-q, q-f['b'], 0)*1000-f['top'])
    def top(s, a, b): return min(s.face(q)['top'] for q in np.linspace(a+.02, b-.02, 5))
    def shop(s, q):
        """The shop glass facade.ts paints at q: -> (its head, the head of a sill-less band above, or None where it paints none)."""
        f = s.face(q)
        if f['side'] == 2 or f['style'] > 4 and f['side'] != 1 or f['wide'] <= 0: return None
        seed = f['seed']; r3 = glsl(seed, 19, 2); width = f['wide']; x = min(max(q-f['x0'], 0), width)
        fh = {1: 3.8, 2: 3., 3: 3.8, 4: 3.4}.get(f['style'], 3.8)
        if f['fh'] > 0: fh = min(max(f['fh'], 2.2), 8)
        line = f['high']+(4.6 if f['style'] <= 4 else GROUND); B = width/max(1, np.floor(width/(3.6+1.6*r3)+.5)); g0, g1 = f['g']; fall = abs(g1-g0)*B/width*.5
        foot = g0+(g1-g0)*min(max((np.floor(x/B)+.5)*B/width, 0), 1); below = max(0, np.floor((line-foot-4)/fh)); gtop = line-below*fh
        top = min(99 if f['style'] <= 2 else foot+3.5, gtop-.9, f['top']-f['base']-.7)
        return (f['base']+top) if top > foot+fall+1.5 else None

class Thing:
    """The parts of one sign or door on a run. q along the wall, z up (map height), out from the wall."""
    def __init__(s, r, who): s.r, s.who, s.p = r, who, []
    def add(s, kind, tag, q, z, out, w, h, d=0., c=0, u=0, v=0, text=None, turn=0.):
        s.p.append(dict(kind=kind, tag=tag, q=q, z=z, out=out, w=w, h=h, d=d, c=col(c), u=u, v=v, text=text, turn=turn))
    def box(s, tag, q, z, out0, out1, w, h, c, glow=0): s.add(BOX, tag, q, z, (out0+out1)/2, w, h, out1-out0, c, v=glow)
    def text(s, t, font, q, z, out, h, c, lit=TEXT, tag='text', turn=0.): s.add(lit, tag, q, z, out, h*atlas.aspect(t, font), h, 0, c, text=(t, font), turn=turn)
    def number(s, n, q, z, out, h, c, tag='number'):
        if 0 < n < 65536: s.add(NUMBER, tag, q, z, out, h*atlas.DIGIT*len(str(n)), h, 0, c, u=n, v=len(str(n)))

def extent(r, p):
    """Plan outline and height range of a part."""
    q, z, w, h, d, o = p['q'], p['z'], p['w'], p['h'], p['d'], p['out']; k = p['kind']
    if k in (BOX,): o0, o1, z0, z1 = o-d/2, o+d/2, z-h/2, z+h/2
    elif k == AWNING: o0, o1, z0, z1 = 0, d, z-.0, z+h
    elif k in (SHOPDOOR, MAIN, DOOR, GARAGE): o0, o1, z0, z1 = -.02, .1, z, z+h
    else: o0, o1, z0, z1 = o-.01, o+.01, z-h/2, z+h/2
    if p['turn']: w, o0, o1 = .02, o-p['w']/2, o+p['w']/2
    return shapely.Polygon(r.xy(np.array([q-w/2, q+w/2, q+w/2, q-w/2]), np.array([o0, o0, o1, o1]))), z0, z1

def infront(rec, i0, i1, text):
    """Places are kept to 1/XZ m, which could put lettering behind the face of its own board: it takes the nearest place that is surely in front."""
    own = np.arange(i0, i1); box = own[rec['kind'][own] == BOX]
    for i in own[np.array(text, bool)]:
        yaw = rec['yaw'][i]/65536*2*np.pi; n = np.array([np.sin(yaw), np.cos(yaw)]); u = np.array([n[1], -n[0]])
        other = rec['yaw'][box]/65536*2*np.pi; same = np.abs(np.sin(other)*n[0]+np.cos(other)*n[1]) > .9
        deep, wide = np.where(same, rec['u'][box]/100, rec['a'][box]*.05)/2, np.where(same, rec['a'][box]*.05, rec['u'][box]/100)/2
        at = lambda k: np.stack([rec['x'][k], rec['z'][k]], -1).astype(float)/XZ
        d = at(i)-at(box); on = (np.abs(d@u) < wide+.05) & (np.abs(rec['y'][i]/100-rec['y'][box]/100) < rec['b'][box]*.01) & (np.abs(d@n) < deep+.08) & (d@n > 0)
        if not on.any() or (d@n-deep)[on].min() >= .008: continue
        step = np.array([(a, b) for a in range(-3, 4) for b in range(-3, 4)]); gap = ((d[on][:, None]+step/XZ)@n-deep[on][:, None]).min(0)
        ok = np.flatnonzero(gap >= .008); k = step[ok[np.argmin(np.abs(step[ok]@u)/XZ+np.abs(gap[ok]-.015))]]
        rec['x'][i] += k[0]; rec['z'][i] += k[1]

class Placed:
    def __init__(s): s.cells = {}
    def keys(s, g):
        x0, y0, x1, y1 = g.bounds; return [(i, j) for i in range(int(x0//16), int(x1//16)+1) for j in range(int(y0//16), int(y1//16)+1)]
    def solid(s, t): return [extent(t.r, p) for p in t.p if p['tag'] in SOLID]
    def free(s, t):
        for g, z0, z1 in s.solid(t):
            for k in s.keys(g):
                for h, a, b in s.cells.get(k, []):
                    if min(z1, b)-max(z0, a) > .01 and g.intersects(h) and g.intersection(h).area > .002: return False
        return True
    def add(s, t):
        for f in s.solid(t):
            for k in s.keys(f[0]): s.cells.setdefault(k, []).append(f)

def look(name, kind, rng):
    for pat, board, ink, font in CHAINS:
        if re.search(pat, name, re.I): return board, ink, font, True
    key = 'noodle' if kind in ('restaurant', 'other', 'cafe') and NOODLE.search(name) else kind if kind in LOOK else 'other'
    colours, fonts = LOOK[key]; board, ink = colours[rng.integers(len(colours))]; fonts = fonts.split()
    return board, ink, fonts[rng.integers(len(fonts))], False

def fit(text, font, wide, tall, least=.19):
    """Quad height of `text` on `wide` metres, at most `tall`; trailing words go only if letters would get tiny."""
    while True:
        h = min(tall, wide/atlas.aspect(text, font))
        if h >= least or ' ' not in text: return text, h
        text = text.rsplit(' ', 1)[0].rstrip(' ,-–&(+')

CAPS = {'futura', 'didot', 'narrow', 'times'}
def nearest(c, on=None):
    """The palette's colour most like '#rrggbb': hue counts more than brightness, a green sign must not turn grey. `on`: only colours that read well on this one (a photo shows faded letters, or a board in the sun)."""
    pal = [k for k in ALL if on is None or contrast(k, on) >= 3]; f = lambda v: v@np.array([[.3, .59, .11], [.9, -.9, 0], [.35, .35, -.7]]).T; v = np.array([[k >> 16, k >> 8 & 255, k & 255] for k in pal], float); return pal[int(((f(v)-f(np.array([int(c[i:i+2], 16) for i in (1, 3, 5)], float)))**2).sum(1).argmin())]
def sign(W, x, r, a, b, style, rng):
    """One sign for shop row x on the wall stretch a..b of run r. -> Thing or None."""
    t = Thing(r, x['who']); w = b-a; q = (a+b)/2; name = x['name']
    board, ink, font, chain = x['look']
    ks = np.linspace(a+.05, b-.05, max(3, int(w/1.2))); g = W.ground(np.r_[r.xy(ks, .05), r.xy(ks, 1.2)])
    hi = g.max(); top = r.top(a, b)
    if hi < r.face(q)['base']-2.5: return None
    heads = [h for h in (r.shop(k) for k in ks) if h is not None]
    head = max(heads) if heads else None
    y0 = head+.1 if head is not None else hi+2.75      # bottom of the sign: just over the glass the shader paints
    y0 = max(y0, hi+2.45)
    night = x['night']; lit = {'box': TEXTLIT, 'lamps': TEXTLAMP, 'off': TEXT}[night]
    text = name.upper() if font in CAPS and rng.random() < .8 else name
    if style == 'awning':
        depth = float(rng.uniform(.95, 1.35)); wide = min(w-.25, 9.)
        if wide < 1.6: return None
        low = max((head if head is not None else hi+2.9)-.42, hi+2.42)        # underside of the valance
        if low+.95 > top-.03 or shapely.intersects(W.closed, shapely.LineString(r.xy(np.array([q-wide/2, q+wide/2]), depth+.2))): return None
        text, h = fit(text, font, wide-.25, .44)
        t.add(AWNING, 'awning', q, low+.32, 0, wide, .55, depth, board, v=int(rng.random() < .22 and not chain))
        t.box('valance', q, low+.16, depth-.035, depth, wide, .32, board)
        t.text(text, font, q, low+.16, depth+.01, max(h, .2), ink, lit)
    elif style in ('fascia', 'letters'):
        room = top-.04-y0
        if room < .34:
            y0 = max(hi+2.35, top-.62); room = top-.03-y0
            if room < .26: return None
        if style == 'fascia':
            tall = min(float(rng.uniform(.56, .78)), room)
            text, h = fit(text, font, min(w-.2, 8.)-.2, tall*.95)
            if h*atlas.aspect(text, font) > w-.15: return None
            wide = min(w-.15, max(h*atlas.aspect(text, font)+.5, w if x.get('seen') == 'fascia' and not chain else min(w*float(rng.uniform(.7, .95)), 8.)))       # a board seen in a photo runs along the whole front
            t.box('board', q, y0+tall/2, -.02, .07, wide, tall, board, {'box': 45, 'lamps': 15, 'off': 0}[night])
            t.text(text, font, q, y0+tall/2, .085, h, ink, lit)
            if night == 'lamps' and y0+tall+.22 < top:
                for k in np.linspace(-.3, .3, 2 if wide < 4 else 3):
                    t.box('arm', q+k*wide, y0+tall+.11, -.02, .3, .05, .04, DARK)
                    t.box('lamp', q+k*wide, y0+tall+.08, .24, .36, .16, .08, 0xffd9a0, 230)
        else:                                          # loose letters on the wall itself
            wall = r.face(q)['wall']; glassy = r.face(q)['style'] <= 2
            ink2 = WHITE if glassy or lum(wall) < 117 else (board if lum(board) < (110 if lum(wall) > 180 else 50) else BLACK)   # light or dark, whichever stands out more
            if chain: ink2 = board if abs(lum(board)-lum(wall)) > 105 and not glassy else ink2
            if font in ('didot', 'type'): font = 'gill'
            text, h = fit(text, font, min(w-.2, 8.), min(float(rng.uniform(.6, .9)), room))
            if h < .2 or h*atlas.aspect(text, font) > w-.1: return None
            t.text(text, font, q, y0+h/2+.02, .045, h, ink2, lit, 'letters')
    elif style == 'window':                            # lettering on the shop glass
        if head is None: return None
        text, h = fit(text, font, w-.5, .36, .2)
        if h < .13 or h*atlas.aspect(text, font) > w-.3: return None
        y = min(head, min(x_ for x_ in heads))-.32
        if y-h/2 < hi+1.9: return None
        t.text(text, font, q, y, .06, h, WHITE if rng.random() < .75 else GOLD, lit, 'letters')
    elif style == 'plate':                             # a small name plate, for the narrowest places
        wide = min(w-.1, 1.3)
        if wide < .5: return None
        text, h = fit(text, font, wide-.08, .26, .12); y = hi+2.0
        if y+.3 > top: return None
        t.box('board', q, y, -.02, .05, wide, .34, board); t.text(text, font, q, y, .062, min(h, .24), ink, lit)
    return t

def blade(W, x, r, a, b, rng):
    board, ink, font, chain = x['look']; name = x['name']
    bw = float(np.clip(atlas.aspect(name, font)*.3+.1, .6, 1.0)); name, h = fit(name, font, bw-.06, .36, .15)
    if h*atlas.aspect(name, font) > bw: return None
    q = a+.25 if rng.random() < .5 else b-.25; g = W.ground(r.xy(np.full(2, q), np.array([.1, 1.1]))).max()
    y = g+2.7
    if y+.3 > r.top(q-.2, q+.2): return None
    if shapely.intersects_xy(W.closed, *r.xy(q, bw+.2)): return None
    t = Thing(r, x['who']); out = .12+bw/2
    t.box('arm', q, y+.2, -.02, .13, .05, .05, DARK)
    t.box('blade', q, y, .12, .12+bw, .07, .5, board, 90 if x['night'] == 'box' else 0)
    for side in (-1, 1): t.text(name, font, q+side*.045, y, out, h, ink, TEXTLIT if x['night'] != 'off' else TEXT, turn=side*np.pi/2)
    return t

PREFER = dict(bank=(.6, .4, 0), clothing=(.25, .65, .1), restaurant=(.42, .13, .45), cafe=(.35, .15, .5), bakery=(.4, .1, .5), beauty=(.5, .3, .2), health=(.6, .3, .1),
              office=(.4, .6, 0), grocery=(.65, .05, .3), bar=(.45, .35, .2))
def shop(W, x, placed, out):
    s = x['row']; rng = rng_of(s['name'], round(s.x), round(s.y))
    n = np.array([s.nx, s.ny]); p = np.array([s.x, s.y]); half = min(max(s.width, 1.6), 34)/2
    hit = W.snap(p, n, half, 3.4)
    if not hit: return 'no wall'
    r, c, (oa, ob) = hit; a, b = max(c-half, oa)+.08, min(c+half, ob)-.08
    if b-a < .7: return 'no room'
    x['span'] = r, a, b; W.let.append((r, a, b))
    if s.kind == 'vacant':
        for w, q in [(w_, q_) for w_ in (min(b-a-.3, 3.2), 1.7, 1.0) for q_ in ((a+b)/2, a+w_/2+.05, b-w_/2-.05)]:
            if w < .9 or w > b-a: continue
            g = W.ground(r.xy(np.linspace(q-w/2, q+w/2, 5), .05)); lo = g.max()+.55; hh = min(1.9, r.top(q-w/2, q+w/2)-.1-lo)
            if hh < .9: return 'low'
            t = Thing(r, x['who']); t.box('paper', q, lo+hh/2, -.01, .035, w, hh, PAPER)
            for k in np.arange(-w/2+1.05, w/2-.5, 1.05): t.box('text', q+k, lo+hh/2, .02, .045, .05, hh, 0xa89572)
            t.box('text', q, lo+hh*.62, .03, .055, min(w-.1, .9), .34, WHITE); t.text('FOR LEASE', 'narrow', q, lo+hh*.62, .066, min(.26, (w-.2)/atlas.aspect('FOR LEASE', 'narrow')), 0xb3231b)
            if placed.free(t) and not W.buried(t): placed.add(t); out.append((t, 'vacant')); return 'vacant'
        return 'no room'
    x['look'] = look(s['name'], s.kind, rng)
    if s.board and not x['look'][3]:                  # its sign was seen in a photo
        bd = nearest(s.board); ink = nearest(s.ink, bd) if s.ink else max((WHITE, BLACK), key=lambda c: contrast(c, bd)); x['look'] = (bd, ink, *x['look'][2:]); x['seen'] = s.form
    x['name'] = s['name']; x['night'] = str(rng.choice(['box', 'lamps', 'off'], p=[.55, .2, .25]))
    face = r.face((a+b)/2); style = face['style']
    f, l, aw = PREFER.get(s.kind, (.5, .25, .25))
    if style == 4: aw *= 1.8; l *= .7
    if style in (1, 2): aw *= .4; l *= 1.8
    if style >= 5: aw *= .3
    k = np.array([f, l, aw]); order = list(rng.choice(['fascia', 'letters', 'awning'], 3, replace=False, p=(k+.02)/(k+.02).sum()))
    if s.form in order: order.remove(s.form); order.insert(0, s.form)
    w = b-a; trials = []
    for st in order: trials += [(st, a, b)]
    for st in ('fascia', 'letters'): trials += [(st, a+w*.15, b-w*.15), (st, a, a+w*.6), (st, b-w*.6, b)]
    trials += [('window', a, b), ('window', a, a+w*.55), ('window', b-w*.55, b), ('plate', a, a+1.4), ('plate', b-1.4, b), ('plate', (a+b)/2-.7, (a+b)/2+.7), ('plate', a, b)]
    for st, aa, bb in trials:
        aa, bb = max(aa, a), min(bb, b)
        if bb-aa < .7: continue
        t = sign(W, x, r, aa, bb, st, rng)
        if t and placed.free(t) and not W.buried(t): break
    else: return 'no room'
    placed.add(t); out.append((t, st))
    if st in ('fascia', 'letters', 'awning') and rng.random() < (.22 if st != 'awning' else .08):
        bt = blade(W, x, r, a, b, rng)
        if bt and placed.free(bt) and not W.buried(bt): placed.add(bt); out.append((bt, 'blade'))
    if s.kind in ('restaurant', 'cafe', 'bakery') and rng.random() < .3 and b-a > 4: cafe(W, x, r, a, b, rng, out)
    return st

def cafe(W, x, r, a, b, rng, out):
    d = np.arange(.3, 5, .2); hit = shapely.contains_xy(W.closed, *r.xy(np.full(len(d), (a+b)/2), d).T)
    if (d[hit.argmax()] if hit.any() else 5) < 3.1: return
    t = Thing(r, x['who']); c = [0x2f3234, 0x7b2b22, 0x3d5a45, 0xb8bcbf][rng.integers(4)]
    for q in (a+1.1, b-1.1)[:1+int(b-a > 6)]:
        g = W.ground(r.xy(np.array([q-.7, q+.7, q-.7, q+.7]), np.array([.3, .3, 1., 1.])))
        if np.ptp(g) < .2: t.add(CAFE, 'cafe', q, float(g.mean()), .65, 1.5, .95, .85, c)
    if t.p: out.append((t, 'cafe'))

def windows(f):
    """The ground-floor windows that facade.ts paints on a face -> (pitch, share of the pitch from lo to hi, [(left edge of the bay, sill, head)], glass set back, look), heights above sea level; or None.
    Same sums as in that shader: change both together."""
    if f['wide'] <= 0 or f['side'] == 2: return None
    s, W, (g0, g1), style, high = f['seed'], f['wide'], f['g'], f['style'], f['high']; r1, r2, r3, r4 = (glsl(s, a, b) for a, b in ((3, 7), (11, 5), (19, 2), (23, 13))); tall = f['top']-f['base']
    if style <= 4 or f['side'] == 1:
        fh = f['fh'] if f['fh'] > 0 else {1: 3.8, 2: 3., 3: 3.8, 4: 3.4, 5: 2.9, 6: 5.}.get(style, 3.8); fh = min(max(fh, 2.2), 8) if f['fh'] > 0 else fh
        B = W/max(1, np.floor(W/(3.6+1.6*r3)+.5)); k = np.arange(round(W/B)); line = high+(4.6 if style <= 4 else GROUND); fall = abs(g1-g0)*B/W*.5; foot = g0+(g1-g0)*np.clip((k+.5)*B/W, 0, 1)
        top = line-np.maximum(0, np.floor((line-foot-4)/fh))*fh; head = np.minimum(99 if style <= 2 else foot+3.5, np.minimum(top-.9, tall-.7)); sill = foot+fall+.35; ok = head > foot+fall+1.5
        out = B, .06, .94, sill, head, top, ok, .2+.4*r2, (2 if B > 4 else 1) | 3 << 2 | (0 if r4 < .5 else 1 if r4 < .75 else 2) << 4
    elif style == 5:
        fh = f['fh'] if f['fh'] > 0 else 2.9; fh = min(max(fh, 2.2), 8); m = fh/2.9; bay = 2.8+1.2*r3; lo, hi, y0, y1, panes, tr = .33, .67, 1., 2.25, 1, 0
        if r4 < .35: lo, hi, panes = .2, .8, 2
        elif r4 < .5: lo, hi, y0, y1, panes = .22, .78, .75, 2.3, 3
        else: tr = 1 if r1 < .5 else 0
        B = W/max(1, np.floor(W/bay+.5)); k = np.arange(round(W/B)); line = high+.3; one = np.ones(len(k)); ok = (tall-.5-line-min(y1*m, fh))/fh+1 >= 1
        out = B, lo, hi, one*(line+y0*m), one*(line+y1*m), one*(line+fh), one.astype(bool) & ok, .05+.05*r1, panes-1 | tr << 2 | 3 << 4 | 1 << 7
    else: return None
    B, lo, hi, sill, head, top, ok, back, look = out; b = f['base']
    return dict(B=B, lo=lo, hi=hi, x=f['x0']+k*B, sill=sill+b, head=head+b, top=top+b, ok=ok, back=back, look=look)

# ---- doors
ANY = .99                                               # width of a door asked for by its shop: goes on any wall
DOORCOL = [0x6b2320, 0x1f3f5a, 0x2f4a35, 0x222326, 0xe8e4da, 0x7a5232, 0x9a2b23, 0x3b2a1f, 0x56616b, 0xc08a2e, 0x2b5f66, 0x4a2a45]
def door(W, d, i, placed, out):
    kind = d.kind; rng = rng_of('door', round(d.x*10), round(d.y*10)); n = np.array([d.nx, d.ny]); p = np.array([d.x, d.y])
    if kind == 'main': w = float(np.clip(d.width if d.width > 2.4 else 2.4, 2.4, 5.))
    elif kind == 'shop': w = 1.9 if d.width > 1.4 else 1.15
    elif kind == 'garage': w = float(np.clip(d.width, 2.4, 5.))
    else: w = 1.25
    hit = W.snap(p, n, w/2+.05)
    if not hit: return 'no wall'
    r, c, (oa, ob) = hit
    if kind == 'shop' and ob-oa < 2.6 and d.width != ANY: return 'pillar'      # its shop moves to a wider wall and gets a door there
    if ob-oa < w+.05:
        w = ob-oa-.05
        if w < dict(main=1.3, shop=.9, garage=1.9, home=.95, service=.95)[kind]: return 'narrow'
    if kind == 'home': c, w = beside(r, c, w)
    for near, dq in [(n_, d_) for n_ in (.3, .18) for d_ in (0, w*.6, -w*.6, w*1.1, -w*1.1)]:
        q = float(np.clip(c+dq, oa+w/2+.02, ob-w/2-.02)); foot = W.ground(r.xy(np.full(8, q), np.array([.05, .2, .3, .42, .1, .38, .46, .54])))
        if np.ptp(foot) > .3 if near == .3 else not -.03 <= foot[:4].max()-foot[4:6].max() <= near: continue      # the ground steps down or up right at the wall here: a little further on; if it does everywhere, where the door still meets it
        t = build(W, d, r, q, w, i, rng)
        if isinstance(t, str): return t
        if placed.free(t) and not W.buried(t):
            placed.add(t); out.append((t, kind)); return kind
    return 'taken'

def build(W, d, r, q, w, i, rng):
    kind = d.kind; t = Thing(r, -1-i); num = int(d.number); face = r.face(q); wall = face['wall']
    g = float(W.ground(r.xy(np.full(4, q), np.array([.05, .2, .3, .42]))).max()); top = r.top(q-w/2, q+w/2); room = top-g
    if g < face['base']-2.5: return 'no wall'              # the scan's ground falls away below the foot of the drawn wall
    sides = W.ground(r.xy(np.array([q-w/2, q+w/2]), .05))
    if np.ptp(sides) > (.7 if kind == 'garage' else .45): sides = None      # steep: the skirt under each door hides the step in the ground
    if room < 1.95: return 'low'
    if kind == 'shop':
        h = min(2.55, room-.04); double = w > 1.5
        t.add(SHOPDOOR, 'door', q, g, 0, w, h, 0, [DARK, BRONZE, STEEL, 0x23382c, 0xd8d3c8][rng.integers(5)], u=(1 if double else 0) | 2, v=int(rng.integers(20, 60)))
        at = r.xy(q); same = W.numbers.setdefault(num, [])
        if h > 2.45 and not any(np.hypot(*(at-o)) < 30 for o in same): t.number(num, q, g+h-.215, .082, .17, WHITE); same.append(at)   # one door of a building carries the number
    elif kind == 'main':
        h = min(3.0, room-.05); side = w > 3.1; canopy = room > 3.0
        frame = [DARK, BRONZE, SILVER, 0x2d3a42][rng.integers(4)]
        depth = 1.35
        while depth > .4 and shapely.intersects_xy(W.closed, *r.xy(q, depth+.2)): depth -= .35
        under = W.ground(r.xy(np.array([q-w/2-.15, q+w/2+.15, q-w/2-.15, q+w/2+.15]), np.array([.05, .05, depth, depth])))
        canopy = canopy and g+h-.12-under.max() >= 2.3
        mask = (1 if side else 0) | (2 if canopy and h > 2.6 else 0) | 4
        t.add(MAIN, 'door', q, g, 0, w, h, depth, frame, u=mask, v=int(rng.integers(60, 110)))
        if mask & 2:                                   # the canopy, with the house number on its front
            t.add(BOX, 'canopy', q, g+h+.06, depth/2-.01, w+.3, .36, depth+.02, frame)
            t.number(num, q, g+h+.06, depth+.012, .46, BRASS if lum(frame) < 140 else BLACK)
        elif num: t.number(num, q, g+h-.25, .085, .34, WHITE)
    elif kind == 'garage':
        h = min(2.25, room-.08)
        t.add(GARAGE, 'garage', q, g, 0, w, h, 0, [0xdedbd2, 0x8d9296, 0x4a3a2c, 0x2e3236, 0xb8b0a0, 0x6d2f2a, 0x39503f][rng.integers(7)], u=1 | (2 if rng.random() < .3 else 0))
    elif kind == 'service':
        t.add(DOOR, 'door', q, g, 0, min(w, 1.1), min(2.25, room-.04), 0, 0x6c7175, u=(1 << 4) | (1 << 5), v=0)
    else: return home(W, d, r, q, min(w, 1.15), t, num, g, top, wall, rng)
    return t

def face_seed(r, q): return r.face(q)['seed']
def panes(r, q):
    """The painted windows round q -> [(left, right, sill, head)]."""
    return [(x+w['lo']*w['B'], x+w['hi']*w['B'], lo, hi) for f in r.faces if (w := windows(f)) for x, lo, hi, ok in zip(w['x'], w['sill'], w['head'], w['ok']) if ok and abs(x+w['B']/2-q) < 8]
def beside(r, c, w):
    """A front door cuts no window in half: the nearest place clear of all of them and of their painted surrounds (13 cm), if need be with a narrower door; else clear of the glass; else one that hides a whole window. -> (place, width)"""
    glass = panes(r, c); near = c+np.array(sorted(np.arange(-2.6, 2.61, .1), key=abs))
    for gap, w_ in ((.17, w), (.17, 1.), (.06, 1.), (.02, .95)):
        for q in near:
            a, b = q-w_/2, q+w_/2
            if any(oa <= a-.06 and b+.06 <= ob for oa, ob in r.open) and all(x1 <= a-gap or x0 >= b+gap for x0, x1, _, _ in glass): return float(q), w_
    return next((float(q) for q in near if any(oa <= q-w/2-.06 and q+w/2+.06 <= ob for oa, ob in r.open) and all(x1 <= q-w/2-.06 or x0 >= q+w/2+.06 or (x0 >= q-w/2 and x1 <= q+w/2) for x0, x1, _, _ in glass)), c), w

def stucco(look, seed):
    """Does facade.ts plaster this house? The same rule as there."""
    kind, age = divmod(look, 10); r2 = glsl(seed, 11, 5)
    return kind == 2 and 1 < age < 5 or (age == 1 and r2 >= .86) or (age == 2 and r2 < .75) or (age == 3 and r2 < .7) or age in (4, 5) or (age == 6 and .55 <= r2 < .75)

def home(W, d, r, q, w, t, num, g, top, wall, rng):
    """Door at the floor the house's windows are counted from, with the steps that lead up to it on private ground."""
    floor = r.face(q)['base']+W.high.get(r.bid, 0)+.3
    out = np.arange(.15, 3.2, .15); pts = r.xy(np.full(len(out), q), out)
    bad = shapely.contains_xy(W.public, *pts.T) | W.inside(pts) | shapely.contains_xy(W.public, *r.xy(np.full(len(out), q-w/2-.1), out).T) | shapely.contains_xy(W.public, *r.xy(np.full(len(out), q+w/2+.1), out).T)
    free = float(out[bad.argmax()]-.15) if bad.any() else 3.
    n, bottom, depth, foot = 0, g, 0., g
    want = floor-g
    if want > .1 and free >= .5:
        n = int(np.clip(np.ceil(want/.19), 1, 6)); n = min(n, max(1, int((free-.25)/.23)))
        depth = min(free, n*.27+.5)
        foot = float(W.ground(r.xy(np.array([q]), depth))[0])
        bottom = max(g, min(floor, foot+n*.2))
        bottom = min(bottom, max(g, top-2.2))
        n = int(np.clip(np.ceil((bottom-foot)/.2), 0, n));
        if bottom-foot < .1: n, bottom, depth = 0, g, 0.
    if n == 0: bottom = g
    h = min(2.25, top-bottom-.04)
    if h < 1.9: return 'low'
    style = int(rng.integers(3)); porch = int(rng.integers(3)) if top-bottom > 2.75 else 2
    mask = (1 << (style+1)) | (1 << 4) | (1 << 5) | (1 << (6+porch) if porch < 2 else 0)
    t.add(DOOR, 'door', q, bottom, 0, w, h, 0, DOORCOL[rng.integers(len(DOORCOL))], u=mask, v=int(rng.random() < .8))
    if n: t.add(STEPS, 'steps', q, foot, 0, w+.35, bottom-foot, depth, [0x8d8a83, 0xb4afa4, STEEL, 0x6f5a45, 0x6f5a45][int(rng.integers(2 if stucco(W.look.get(r.bid, 0), face_seed(r, q)) else 5))], v=1 << (n-1))   # stucco houses have concrete steps, siding also wood or grey paint
    if num:                                            # on the wall beside the door, else above it, never on a window; else on the riser of a step, or small on the door itself
        nh, ink = .2, BLACK if lum(wall) > 120 else WHITE; half = nh*atlas.DIGIT*len(str(num))/2; glass = panes(r, q)
        def bare(at, z): return any(a+half+.05 <= at <= b-half-.05 for a, b in r.open) and not any(a < at+half+.16 and b > at-half-.16 and lo < z+nh/2+.2 and hi > z-nh/2-.18 for a, b, lo, hi in glass)   # 13 cm of painted surround, a sill below
        spots = [(q+k*(w/2+half+.16), bottom+z) for z in (1.62, 1.35, 1.9) for k in (1, -1)]+([(q, bottom+h+.2)] if porch == 2 and top-bottom-h > .45 else [])
        at = next((s for s in spots if bare(*s)), None)
        if at: t.number(num, *at, .03, nh, ink)
        elif n: t.number(num, q, foot+(bottom-foot)/n*.45, depth-.02, .11, WHITE)
        else: t.number(num, q, bottom+1.55, .06, .1, BRASS)
    return t

# ---- building names
def title(W, s, placed, out, mains, who):
    n = np.array([s.nx, s.ny]); p = np.array([s.x, s.y]); rng = rng_of('b', s['name']); name = s['name']
    hit = W.snap(p, n, 1.5)
    if not hit: return 'no wall'
    r, c, (oa, ob) = hit; face = r.face(c); wall = face['wall']
    big = s.kind in ('hotel', 'school', 'culture', 'public', 'worship', 'health')
    font = str(rng.choice({'hotel': ['didot', 'serif', 'futura', 'gill'], 'school': ['times', 'gill', 'sans'], 'culture': ['futura', 'gill', 'narrow'], 'apartment': ['serif', 'times', 'didot', 'gill', 'script']}.get(s.kind, ['gill', 'futura', 'sans', 'times'])))
    dark = lum(wall) < 117 or face['style'] <= 2; ink = WHITE if 70 < lum(wall) < 117 else BLACK if 117 <= lum(wall) < 185 else (BRASS if rng.random() < .5 else SILVER) if dark else (BRONZE if rng.random() < .7 else BLACK)   # metal letters vanish on a wall of middling tone
    text = name.upper() if font in ('futura', 'times', 'gill') and rng.random() < .7 else name
    g = float(W.ground(r.xy(np.array([c]), .05))[0]); top = r.top(c-.5, c+.5)
    door = mains.get(s.bid)
    if door and door[0] is r: c = door[1]
    tries = []
    if big and top-g < 24: tries += [(top-.75, .9), (top-.6, .6)]
    if big: tries += [(g+5.4, .8), (g+4.6, .55)]
    tries += [(g+3.95, .42), (g+3.6, .34), (g+4.6, .42), (g+2.0, .24), (g+2.9, .26), (top-.3, .3)]
    wide = min(ob-oa-.3, 12. if big else 7.)
    for y, tall in tries:
        text_, h = fit(text, font, wide, tall, .2)
        W_ = h*atlas.aspect(text_, font)
        if h < .13 or W_ > ob-oa-.15 or y+h/2 > top or y-h/2 < g+1.5: continue
        for dq in (0, W_/2+1.6, -W_/2-1.6, W_, -W_):
            q = float(np.clip(c+dq, oa+W_/2+.05, ob-W_/2-.05))
            if y-h/2 < g+2.8 and door and door[0] is r and abs(q-door[1]) < (W_+door[2])/2: continue
            gg = W.ground(r.xy(np.array([q-W_/2, q+W_/2]), .05)).max()
            if y-h/2 < gg+1.4: continue
            t = Thing(r, who); t.text(text_, font, q, y, .045, h, ink, TEXTLAMP, 'letters')
            if placed.free(t) and not W.buried(t): placed.add(t); out.append((t, 'building')); return 'building'
    return 'no room'

def run(src):
    (WORK/'C6').mkdir(parents=True, exist_ok=True); start = time.time(); W = World(src); e0, n0 = parse(src)
    names = pd.read_parquet(WORK/'names'/f'{src}_names.parquet'); doors = pd.read_parquet(WORK/'names'/f'{src}_doors.parquet')
    PALETTE_START = len(PALETTE)
    placed = Placed(); things = []; stats = {}; spans = []
    count = lambda k: stats.__setitem__(k, stats.get(k, 0)+1)
    # entrances first: signs keep clear of them
    order = doors.kind.map(dict(main=0, shop=1, home=2, service=3, garage=4)).to_numpy()
    mains = {}
    for i in np.lexsort((doors.x, order)):
        d = doors.iloc[i]; res = door(W, d, int(i), placed, things); count('door:'+res)
        if res == 'main': t = things[-1][0]; mains[d.bid] = (t.r, t.p[0]['q'], t.p[0]['w'])
    shops = names[names.role == 'shop']
    for i in shops.assign(v=shops.kind == 'vacant').sort_values(['v', 'score', 'name', 'x'], ascending=[True, False, True, True]).index:
        s = names.loc[i]; x = dict(row=s, who=int(i)); res = shop(W, x, placed, things); count(('shop:' if s.kind != 'vacant' else 'vacant:')+res)
        if 'span' in x: spans.append((int(i), *x['span']))
    # a shop whose recorded door found no place gets one where its wall allows it
    entry = lambda t: t.p[0]['kind'] in (SHOPDOOR, MAIN, DOOR)
    for i, r, a, b in spans:
        if any(t.r is r and entry(t) and a-.4 < t.p[0]['q'] < b+.4 for t, _ in things): continue
        p = r.xy((a+b)/2); d = types.SimpleNamespace(kind='shop', x=p[0], y=p[1], nx=r.n[0], ny=r.n[1], width=ANY, number=0); count('added door:'+door(W, d, len(doors)+i, placed, things))
    for i in names.index[names.role == 'building']:
        count('building:'+title(W, names.loc[i], placed, things, mains, int(i)))

    runs = {id(r): k for k, r in enumerate(W.runs)}
    pickle.dump(dict(runs=[dict(n=r.n, u=r.u, o=r.o+r.off*r.n, a=r.a, b=r.b, bid=r.bid, open=r.open, faces=[{k: v for k, v in f.items() if k not in ('p', 'low', 'n', 'u')} for f in r.faces]) for r in W.runs],
                     shops=[(i, runs[id(r)], a, b) for i, r, a, b in spans],
                     doors=[(k, runs[id(t.r)], t.p[0]['q'], t.p[0]['z'], t.p[0]['w'], t.p[0]['h'], PALETTE[t.p[0]['c']], t.p[0]['u'], next((p['u'] for p in t.p if p['kind'] == NUMBER), 0)) for t, k in things if entry(t) and k != 'service']),
                open(WORK/'C6'/f'{src}_fronts.pkl', 'wb'))

    keys = [p['text'] for t, _ in things for p in t.p if p['text']]
    tiles = OUT/'shops'; tiles.mkdir(parents=True, exist_ok=True)
    tmp = tiles/f'.{src}.{os.getpid()}.png'; rect, row, size = atlas.build(keys, tmp); os.replace(tmp, tiles/f'{src}.png')
    cx, cy, cz = parts.corner(src)
    n = sum(len(t.p) for t, _ in things); rec = np.zeros(n, REC); owner = np.zeros(n, 'i4'); tag = np.zeros(n, 'u1'); i = 0; up = parts.up([p['z'] for t, _ in things for p in t.p])
    for t, _ in things:
        yaw = np.arctan2(t.r.n[0], -t.r.n[1])
        for p in t.p:
            c = t.r.xy(p['q'], p['out']); x, y, z = world(c[0], c[1], p['z']); v = rec[i]
            v['x'], v['y'], v['z'] = np.clip([round((x-cx+PAD)*XZ), round((y-up+10)*100), round((z-cz+PAD)*XZ)], 0, 65535)
            v['yaw'] = round((yaw+p['turn'])/(2*np.pi)*65536) % 65536; k = p['kind']; v['kind'] = k; v['col'] = p['c']
            if p['text']:
                x_, l, w_ = rect[p['text']]; v['a'] = min(round(p['h']*100), 255); v['b'] = l; v['u'] = x_; v['w'] = w_
            elif k == NUMBER: v['a'] = round(p['h']*100); v['b'] = p['v']; v['u'] = p['u']
            else:
                v['a'] = np.clip(round(p['w']/.05), 1, 255); v['b'] = np.clip(round(p['h']/.02), 1, 255)
                v['u'] = round(p['d']*100) if k in (BOX, AWNING, STEPS, CAFE) else p['u']
                if k == MAIN: v['u'] = p['u']
                v['w'] = p['v']
            owner[i] = t.who; tag[i] = TAGS.index(p['tag']); i += 1
        infront(rec, i-len(t.p), i, [bool(p['text']) for p in t.p])
    # the palette is the same for every tile: all colours are named above, in this file
    head = dict(colours=ALL, xz=XZ, pad=PAD, digit=atlas.DIGIT, cap=atlas.CAP)
    remap = np.array([ALL.index(c) for c in PALETTE], 'u1'); rec['col'] = remap[rec['col']]
    size_bin = parts.publish('shops', src, rec, head, dict(row=row, w=size[0], h=size[1], **parts.raised(up)))
    work = WORK/'C6'; work.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(work/f'{src}.npz', owner=owner, tag=tag)
    pd.Series(stats).to_json(work/f'{src}.json')
    group = {}
    for k, v_ in stats.items(): group.setdefault(k.split(':')[0], {})[k.split(':')[1]] = v_
    for k, v_ in group.items(): print(k, v_)
    print(f"{src}: {n} parts, {size_bin//1024} KB records, atlas {size[0]}x{size[1]} (row {row}) {(tiles/f'{src}.png').stat().st_size//1024} KB, {len(set(keys))} texts, {time.time()-start:.0f} s")

# signs whose colours were read from a photo take the nearest of these
SEEN = [0x8f1511, 0xd9421c, 0xe88fa0, 0xe8a23a, 0xf4e04d, 0x5a8f3c, 0x0f6e5a, 0x3fb0ac, 0x6fa8d6, 0x1f5aa6, 0x17304f, 0x5b3a83, 0x8a5a34, 0xb99a6b, 0x9a9da0, 0x55595d,
        0x3d6660, 0x5f8f86, 0xa9c4b8, 0x2f4f3a, 0x6b7f4a, 0xb5c26a, 0x3fae49, 0x7a2a22, 0xa8443c, 0xc9877a, 0xe3c1b4, 0x963240, 0xc9a53a, 0xe0b43a, 0xf0dfa0, 0x5a4632, 0x3c3020, 0x8f7a55,
        0x27335f, 0x3a5a8c, 0x8c9aa6, 0xb9cddb, 0x4d5f78, 0x8d6aa8, 0xcab6d6, 0xf26a21, 0xf4b8c6, 0xe3e3e2, 0xc6cad2, 0x7f8386, 0x3c4250]
ALL = sorted({*SEEN, WHITE, CREAM, BLACK, DARK, STEEL, GOLD, BRASS, BRONZE, SILVER, PAPER, 0xffd9a0, 0xa89572, 0xb3231b, 0x23382c, 0xd8d3c8, 0x2d3a42, 0x6c7175,
              0xdedbd2, 0x8d9296, 0x4a3a2c, 0x2e3236, 0xb8b0a0, 0x6d2f2a, 0x39503f, 0x8d8a83, 0x6f5a45, 0xb4afa4, 0x2f3234, 0x7b2b22, 0x3d5a45, 0xb8bcbf, *DOORCOL,
              *(c for cols, _ in LOOK.values() for pair in cols for c in pair), *(c for _, b, i, _ in CHAINS for c in (b, i))})
assert len(ALL) <= 256
if __name__ == '__main__': run(sys.argv[1])
