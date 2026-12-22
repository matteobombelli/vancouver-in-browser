"""Shop signs, awnings and doors: python -m pipeline.shops.pack 490500_5458500
Names and places are the City's storefront inventory (2026). Styles, colours, doors and furniture are INVENTED, seeded by store id."""
import sys, json, re, time, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import WORK, OUT, SRC, parse, world
from pipeline.furniture.pack import Tile
from pipeline.shops import atlas

YEAR = 2026
BOX, AWNING, GLASS, TEXT, CAFE = range(5)
REC = np.dtype([('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('sx', '<u2'), ('sy', '<u2'), ('sz', '<u2'), ('yaw', '<u2'),
                ('r', 'u1'), ('g', 'u1'), ('b', 'u1'), ('kind', 'u1'), ('glow', 'u1'), ('u', '<u2'), ('v', '<u2'), ('uw', '<u2'), ('vh', '<u2')])
WHITE, CREAM, BLACK, STEEL, DARK, GLASSDARK = 0xf1efe8, 0xe9dfc4, 0x17181a, 0x9a9fa3, 0x26282a, 0x3b4c55
# fascia / awning colours by category: (board, letters)
PALETTE = {
    'Food & Beverage': [(0x6e1f1c, CREAM), (0x1f3d2e, CREAM), (0x222326, WHITE), (CREAM, 0x3a1d12), (0x17304f, CREAM), (0xc9962c, BLACK), (0x8a3b1c, WHITE)],
    'Service Commercial': [(0x17304f, WHITE), (0x2b2d30, WHITE), (WHITE, 0x17304f), (0x1d5b63, WHITE), (WHITE, 0x2b2d30), (0x4a5560, WHITE)],
    'Comparison Goods': [(BLACK, WHITE), (WHITE, BLACK), (0x2b2d30, WHITE), (0xd8d3c8, 0x222222), (0x3a2e2a, CREAM)],
    'Convenience Goods': [(0x1f6b3a, WHITE), (0xa82a22, WHITE), (0x1f4f9a, WHITE), (0xe4bd2a, BLACK), (WHITE, 0x9a231c)],
    'Entertainment and Leisure': [(0x3b2352, WHITE), (BLACK, 0xf0d060), (0x6e1f1c, WHITE)],
    'Automotive Goods & Services': [(0x1f4f9a, WHITE), (0xa82a22, WHITE), (BLACK, WHITE)],
}
HOURS = ['OPEN 9–6', 'OPEN 10–7', 'OPEN 11–9', 'MON–SAT 10–6', 'OPEN DAILY', '8 AM – 8 PM']
BOARDS = ['MENU', 'COFFEE', 'LUNCH', 'OPEN']
CAFEISH = re.compile(r'caf[eé]|coffee|bakery|bistro|gelato|tea\b|crepe|crêpe|starbucks|blenz|espresso|pizz|sandwich|deli\b|kitchen|restaurant|eatery|grill', re.I)

def clean(name):
    # the file holds some DOS code page bytes (é, ç) read as Windows ones
    s = name.replace('‚', 'é').replace('‡', 'ç').replace("'", '’')
    s = re.sub(r'#\s*\d+|\(No\.? ?\d+\)|\(\d{4}\)', '', s)
    s = re.sub(r'[,\s]+(Ltd|Limited|Inc|Incorporated|Corp|Corporation|ULC|LLP)\b\.?', '', s, flags=re.I)
    s = ' '.join(s.split()).strip(' ,-&')
    if s.islower() or (s.isupper() and len(s) > 9): s = ' '.join(w.capitalize() for w in s.split())
    return s

def fit(text, width, tall, least=.27):
    """Quad height for `text` on a board `width` wide, at most `tall`; words are dropped only if letters would get under ~14 cm."""
    cut = False
    while True:
        h = min(tall, width/atlas.aspect(text))
        if h >= least or ' ' not in text: return text, h, cut
        text = text.rsplit(' ', 1)[0].rstrip(' ,-–&('); cut = True

WORD = {'W': 'West', 'E': 'East', 'ST': 'Street', 'AV': 'Avenue', 'AVE': 'Avenue', 'PL': 'Place', 'DR': 'Drive', 'DRIVE': 'Drive', 'BLVD': 'Boulevard', 'QUAY': 'Quay'}
def street(address):
    """'1000 W PENDER ST' -> ('west pender street', 1000)."""
    m = re.match(r'\s*(\d+)\S*\s+(.*)', address or ''); num, rest = (int(m[1]), m[2]) if m else (0, address or '')
    return ' '.join(WORD.get(w, w) for w in rest.upper().split()).lower(), num

class World:
    def __init__(s, src):
        s.t = t = Tile(src); d = WORK/'G5'
        s.fp = gpd.read_file(d/f'{src}_fp.gpkg'); built = pickle.load(open(d/f'{src}_built.pkl', 'rb'))
        have = {b['bid'] for b in built}; s.fp = s.fp[s.fp.bid.isin(have)]
        s.poly = s.fp.geometry.values; s.ptree = shapely.STRtree(s.poly)
        style = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet'); s.style = dict(zip(style.bid, style['style']))
        r = t.load('osm_roads'); r = r[r.name.notna() & ~r['class'].isin(['footway', 'cycleway', 'service', 'steps', 'path']) & ~r.is_tunnel.astype(str).eq('True')]
        s.roads = r.geometry.values; s.names = r.name.str.lower().to_numpy(); s.rtree = shapely.STRtree(s.roads)
        shapely.prepare(t.walk); shapely.prepare(t.closed)
        s.faces = []                                  # every drawn wall standing on the ground: (bid, n, u, offset, s0, s1, base, top)
        for b in built:
            for w, p, _, n in b['lod']['2.2']:
                if not w: continue
                L = np.hypot(n[0], n[1])
                if L < .9: continue
                n2 = np.array([n[0], n[1]])/L; u = np.array([-n2[1], n2[0]]); low = p[:, 2] < b['ground']+.6
                if not low.any() or low.all(): continue
                a = p[:, :2]@u
                s.faces.append((b['bid'], n2[0], n2[1], float(np.mean(p[:, :2]@n2)), a.min(), a.max(), b['ground'], p[~low, 2].min()))

    def height(s, xy):
        """The drawn pavement under each point."""
        xy = np.atleast_2d(xy); return s.t.G(xy)+.15*shapely.contains_xy(s.t.walk, *xy.T)
    def inside(s, xy):
        hit = np.zeros(len(xy), bool); hit[s.ptree.query(shapely.points(xy), predicate='within')[0]] = True; return hit

    def walls(s):
        """Faces of one building in one plane, joined; then only the stretches that are open to the pavement."""
        groups = {}
        for f in s.faces: groups.setdefault((f[0], round(f[1], 2), round(f[2], 2)), []).append(f)
        merged = []
        for g in groups.values():
            g.sort(key=lambda f: (round(f[3]/.08), f[4])); cur = None
            for f in g:
                if cur and abs(f[3]-cur[3]) < .025 and f[4] <= cur[5]+.05: cur[5] = max(cur[5], f[5]); cur[7] = min(cur[7], f[7])
                else: cur = list(f); merged.append(cur)
        runs = []
        for bid, nx, ny, off, a, b, base, top in merged:
            if b-a < 2.5: continue
            n, u = np.array([nx, ny]), np.array([-ny, nx]); k = np.arange(a+.05, b, .25)
            at = lambda out: k[:, None]*u+(off+out)*n
            h = s.height(at(.5)); open_ = ~s.inside(at(.35)) & ~s.inside(at(1.2)) & ~shapely.contains_xy(s.t.closed, *at(.8).T) & (top-h > 3.1) & (h > base-2.5)
            edges = np.flatnonzero(np.diff(np.r_[0, open_.astype(int), 0]))
            for i, j in edges.reshape(-1, 2):
                lo, hi = k[i]-.05, min(k[j-1]+.2, b)
                if hi-lo >= 3.5: runs.append(dict(bid=bid, n=n, u=u, off=off, a=lo, b=hi, base=base, top=top, shops=[]))
        for r in runs:                                # which street does it look at?
            r['faces'] = None; p = lambda q: r['u']*q+r['off']*r['n']; q = (r['a']+r['b'])/2
            ray = shapely.LineString([p(q)+r['n']*.5, p(q)+r['n']*45]); hits = s.rtree.query(ray, predicate='intersects')
            if len(hits):
                d = [shapely.distance(shapely.Point(p(q)), shapely.intersection(ray, s.roads[i])) for i in hits]; i = hits[int(np.argmin(d))]
                if not s.inside(p(q)+r['n']*np.arange(1.5, min(min(d), 18), 1.5)[:, None]).any(): r['faces'] = s.names[i]
            r['seg'] = shapely.LineString([p(r['a']), p(r['b'])])
        return [r for r in runs if r['faces']]

def assign(shops, runs):
    """Every shop to the nearest wall on its own street that still has room (4 m a shop)."""
    tree = shapely.STRtree([r['seg'] for r in runs]); lost = dict(no_wall=0, full=0); todo = []
    for x in shops:
        near = tree.query(x['p'], predicate='dwithin', distance=45); here = set(s_bid(x['p']))
        c = []
        for i in near:
            r = runs[i]; d = r['seg'].distance(x['p'])
            c.append((d+(0 if r['faces'] == x['street'] else 22)+(0 if r['bid'] in here else 5), d, i))
        x['cand'] = [(cost, i) for cost, d, i in sorted(c) if cost <= 55]
        if x['cand']: todo.append(x)
        else: lost['no_wall'] += 1
    todo.sort(key=lambda x: (x['name'] is None, x['upper'], x['cand'][0][0], x['id']))
    for x in todo:
        for cost, i in x['cand']:
            r = runs[i]
            if cost <= x['cand'][0][0]+25 and len(r['shops']) < max(1, int((r['b']-r['a'])/4.2)): r['shops'].append(x); break
        else: lost['full'] += 1
    return lost

def layout(r):
    """Stretches along one wall, in the order the shops really stand, without overlap."""
    a, b = r['a']+.1, r['b']-.1
    g = sorted(r['shops'], key=lambda x: (np.dot(x['xy'], r['u']), x['num']*np.sign(np.dot(x['xy'], r['u'])), x['id']))
    w = min(12., (b-a)/len(g)); left = [min(max(np.dot(x['xy'], r['u'])-w/2, a), b-w) for x in g]
    for i in range(1, len(g)): left[i] = max(left[i], left[i-1]+w)
    end = b
    for i in range(len(g)-1, -1, -1): left[i] = min(left[i], end-w); end = left[i]
    for x, l in zip(g, left): yield x, l, l+w

class Shop:
    """The parts of one shopfront on wall r, stretch a..b. Local frame: along the wall, up, out."""
    def __init__(s, W, r, a, b):
        s.W, s.r, s.a, s.b = W, r, a, b; s.parts = []
        s.yaw = np.arctan2(r['n'][0], -r['n'][1])     # world yaw that turns +z onto the wall's normal
    def xy(s, q, out=0.): return s.r['u']*q+(s.r['off']+out)*s.r['n']
    def ground(s, a, b, out=(.05, .7, 1.4)):
        h = s.W.height(np.array([s.xy(q, o) for q in np.linspace(a, b, 7) for o in out])); return h.min(), h.max()
    def add(s, kind, q, y, out, sx, sy, sz, rgb, glow=0, text=None, tag='', turn=0.):
        """y = height of the centre (CAFE: of the pavement); out = distance of the centre from the wall."""
        s.parts.append(dict(kind=kind, q=q, y=y, out=out, sx=sx, sy=sy, sz=sz, rgb=rgb, glow=glow, text=text, tag=tag, turn=turn))
    def text(s, t, q, y, out, h, rgb, glow=0, turn=0.):
        s.add(TEXT, q, y, out, h*atlas.aspect(t), h, 0, rgb, glow, t, 'text', turn)

def style_of(W, x, r, rng):
    cat, glass, brick = x['cat'], W.style.get(r['bid']) in (1, 2), W.style.get(r['bid']) == 4
    p = dict(fascia=.68, blade=.12, awning=.12, canopy=.02)
    if cat == 'Food & Beverage' or CAFEISH.search(x['name']): p.update(fascia=.42, blade=.1, awning=.46)
    if brick: p['awning'] += .22; p['fascia'] -= .1
    if glass: p.update(canopy=.5, awning=p['awning']*.35, fascia=p['fascia']*.6)
    k = np.array(list(p.values())); return list(p)[rng.choice(len(k), p=k/k.sum())]

def front(W, x, r, a, b, narrow=False):
    """One shopfront. Returns (Shop, style, name cut)."""
    rng = np.random.default_rng(x['id']); S = Shop(W, r, a, b); w = b-a
    door = float(np.clip(np.dot(x['xy'], r['u']), a+.85, b-.85)) if w > 2 else (a+b)/2
    g0, g1 = S.ground(door-.6, door+.6, (.05,))
    if x['name'] is None:                             # papered window
        q = (a+b)/2; w2 = min(w-.4, 3.2); lo, hi = S.ground(q-w2/2, q+w2/2, (.05,))
        S.add(BOX, q, hi+1.35, .012, w2, 1.8, .024, 0xc9b896, tag='flat')
        for k in np.arange(-w2/2+1.05, w2/2-.5, 1.05): S.add(BOX, q+k, hi+1.35, .027, .02, 1.8, .006, 0xa89572, tag='detail')
        return S, 'vacant', False
    kind = style_of(W, x, r, rng)
    if narrow: kind = 'fascia'
    board, ink = PALETTE.get(x['cat'], PALETTE['Service Commercial'])[rng.integers(len(PALETTE.get(x['cat'], PALETTE['Service Commercial'])))]
    night = rng.choice(['box', 'lamps', 'off'], p=[.42, .25, .33])
    lo, hi = S.ground(a, b); top = r['top']
    name = x['name']; cut = False
    if kind in ('awning', 'canopy'):                  # 2.4 m clear above the highest pavement under it
        depth = float(rng.uniform(1.05, 1.4)); wide = min(w-.3, 9.); q = float(np.clip(door, a+.15+wide/2, b-.15-wide/2))
        lo2, hi2 = S.ground(q-wide/2, q+wide/2, (.05, depth/2, depth+.1))
        low = hi2+2.45; foot = S.ground(q-wide/2, q+wide/2, (depth,))
        road = shapely.Polygon([S.xy(q-wide/2, 0), S.xy(q+wide/2, 0), S.xy(q+wide/2, depth+.15), S.xy(q-wide/2, depth+.15)])
        if low+.95 > top-.05 or hi2-lo2 > .9 or shapely.intersects(W.t.closed, road): kind = 'fascia'
    if kind == 'awning':
        name, h, cut = fit(name, wide-.3, .46)
        S.add(BOX, q, low+.16, depth-.015, wide, .32, .03, board, tag='valance')
        S.add(AWNING, q, low+.32, 0, wide, .55, depth, board, int(rng.random() < .3), tag='awning')
        S.text(name, q, low+.16, depth+.008, h, ink, 110 if night != 'off' else 0)
        if night != 'off': S.add(BOX, q, low+.66, .05, wide*.85, .05, .07, 0xffe2ae, 110, tag='detail')
    elif kind == 'canopy':
        y = low+.3; name, h, cut = fit(name, wide-.3, .44)
        S.add(GLASS, q, y, depth/2, wide, .05, depth, 0x9fc4cc, tag='canopy')
        S.add(BOX, q, y-.1, depth, wide, .3, .05, DARK, tag='valance')
        S.text(name, q, y-.1, depth+.032, h, WHITE, 170 if night != 'off' else 0)
        for side in (-1, 1): S.add(BOX, q+side*(wide/2-.05), y-.04, depth/2, .05, .08, depth, STEEL, tag='arm')
    elif kind == 'blade' and atlas.aspect(name)*.3 <= 1.25:
        bw = float(np.clip(atlas.aspect(name)*.36+.1, .75, 1.3)); name, h, cut = fit(name, bw-.08, .42)
        q = float(np.clip(door+(1. if door < (a+b)/2 else -1.), a+.3, b-.3)); y = max(S.ground(q-.1, q+.1, (.2, .9, 1.4))[1]+2.6, lo+2.9)
        if y+.6 > top or bw+.2 > 1.6: kind = 'fascia'
        else:
            out = .12+bw/2
            S.add(BOX, q, y+.26, out, .07, .52, bw, board, 120 if night == 'box' else 0, tag='blade')
            S.add(BOX, q, y+.46, .07, .05, .05, .14, DARK, tag='arm')
            for side in (-1, 1): S.text(name, q+side*.044, y+.26, out, h, ink, 190 if night != 'off' else 0, turn=side*np.pi/2)
    elif kind == 'blade': kind = 'fascia'
    if kind == 'fascia':
        tall = float(rng.uniform(.52, .72)); name = x['name']
        y0 = float(np.clip(r['base']+3.35-g1, 2.9, 3.35))+g1; y0 = max(y0, hi+2.6)
        tall = min(tall, top-.06-y0)
        if tall < .4: y0 = max(hi+2.45, top-.6); tall = min(.55, top-.04-y0)
        if tall < .3: return None, 'low', False
        name, h, cut = fit(name, min(w-.4, 8.)-.3, tall*.98)
        wide = min(w-.3, max(h*atlas.aspect(name)+.7, min(w*.72, 7.)))
        q = float(np.clip(door, a+.15+wide/2, b-.15-wide/2))
        S.add(BOX, q, y0+tall/2, .035, wide, tall, .07, board, {'box': 90, 'lamps': 45, 'off': 0}[night], tag='board')
        S.text(name, q, y0+tall/2, .074, h, ink, {'box': 200, 'lamps': 110, 'off': 0}[night])
        if night == 'lamps' and y0+tall+.2 < top:
            for k in np.linspace(-.3, .3, 2 if wide < 4 else 3):
                S.add(BOX, q+k*wide, y0+tall+.1, .16, .04, .03, .26, DARK, tag='detail')
                S.add(BOX, q+k*wide, y0+tall+.085, .3, .14, .07, .1, 0xffd9a0, 230, tag='detail')
    # the door: a dark reveal, the leaf, a pull handle, hours on the glass
    if w > 2.2:
        S.add(BOX, door, g0+1.22, .014, 1.24, 2.5, .028, DARK, tag='door')
        S.add(BOX, door, g0+1.17, .032, .96, 2.26, .008, GLASSDARK, 35 if night != 'off' else 0, tag='doorin')
        S.add(BOX, door, g0+.2, .037, .96, .3, .006, DARK, tag='detail')                    # kick rail
        S.add(BOX, door+.33, g0+1.1, .075, .035, .55, .03, STEEL, tag='detail')
        for dy in (-.22, .22): S.add(BOX, door+.33, g0+1.1+dy, .05, .025, .025, .03, STEEL, tag='detail')
        if rng.random() < .7: S.text(HOURS[rng.integers(len(HOURS))], door-.1, g0+1.5, .038, .14, WHITE)
    if x['cat'] == 'Food & Beverage' or CAFEISH.search(x['name']):
        room = W.clear(S, door)
        side = 1 if b-door > door-a else -1
        if rng.random() < .45:                        # menu box beside the door
            q = door+side*.9
            if a+.3 < q < b-.3: S.add(BOX, q, g0+1.45, .05, .42, .55, .08, DARK, tag='menu'); S.add(BOX, q, g0+1.45, .093, .34, .46, .006, CREAM, 60, tag='detail'); S.text('MENU', q, g0+1.6, .098, .2, BLACK)
        if room >= 2.9 and rng.random() < .35:        # A-board, leaving 1.8 m to walk
            q = door-side*1.0
            if a+.3 < q < b-.3:
                h0 = S.ground(q-.1, q+.1, (.6,))[0]
                S.add(BOX, q, h0+.47, .55, .62, .9, .07, DARK, tag='aboard'); S.text(BOARDS[rng.integers(len(BOARDS))], q, h0+.66, .59, .24, CREAM)
        if room >= 3.1 and rng.random() < .6:         # tables along the window
            n = 0
            for q in np.arange(door+side*2.1, b-.8 if side > 0 else a+.8, side*1.9):
                if n == 3 or not a+.8 <= q <= b-.8: break
                h0 = S.ground(q-.7, q+.7, (.3, 1.0)); n += 1
                if h0[1]-h0[0] < .25: S.add(CAFE, float(q), float(h0[0]+h0[1])/2, .62, 1, 1, 1, [0x2f3234, 0x7b2b22, 0x3d5a45, 0xb8bcbf][rng.integers(4)], tag='cafe')
    return S, kind, cut

def footprint(S, p, wall=False):
    """Plan outline of a part, and its height range."""
    sx, sz = p['sx'], p['sz']
    if p['kind'] == AWNING: q0, o0, o1, y0, y1 = sx, 0, sz, p['y'], p['y']+p['sy']
    else:
        q0 = sx; o0, o1 = p['out']-sz/2, p['out']+sz/2; y0, y1 = p['y']-p['sy']/2, p['y']+p['sy']/2
    if p['kind'] == CAFE: q0, o0, o1, y0, y1 = 1.5, .2, 1.05, p['y'], p['y']+.95
    return shapely.Polygon([S.xy(p['q']-q0/2, o0), S.xy(p['q']+q0/2, o0), S.xy(p['q']+q0/2, o1), S.xy(p['q']-q0/2, o1)]), y0, y1

SOLID = {'board', 'valance', 'awning', 'canopy', 'blade', 'door', 'flat', 'menu', 'aboard', 'cafe'}
def clashes(placed, S):
    """Parts of S that run into another shop's."""
    bad = []
    for p in S.parts:
        if p['tag'] not in SOLID: continue
        g, y0, y1 = footprint(S, p)
        if any(min(y1, b1)-max(y0, a1) > .01 and g.intersection(h).area > .003 for h, a1, b1 in placed.get_near(g)): bad.append(p)
    return bad

class Placed:
    def __init__(s): s.cells = {}
    def keys(s, g):
        x0, y0, x1, y1 = g.bounds; return [(i, j) for i in range(int(x0//20), int(x1//20)+1) for j in range(int(y0//20), int(y1//20)+1)]
    def add(s, S):
        for p in S.parts:
            if p['tag'] in SOLID:
                f = footprint(S, p)
                for k in s.keys(f[0]): s.cells.setdefault(k, []).append(f)
    def get_near(s, g): return [f for k in s.keys(g) for f in s.cells.get(k, [])]

def clear(W, S, q):
    """Pavement from the wall to the carriageway, at most 8 m."""
    d = np.arange(.3, 8, .2); hit = shapely.contains_xy(W.t.closed, *np.array([S.xy(q, o) for o in d]).T)
    return d[hit.argmax()] if hit.any() else 8.
World.clear = clear
s_bid = None

def run(src):
    global s_bid
    start = time.time(); W = World(src); e0, n0 = parse(src)
    s_bid = lambda p: W.fp.bid.to_numpy()[W.ptree.query(p, predicate='dwithin', distance=.5)]
    v = W.t.load('city_storefronts_inventory'); v = v[v.year_recorded.astype(int) == YEAR]
    xy = shapely.get_coordinates(v.geometry); v = v[W.t.mine(xy)].sort_values('store_id'); xy = shapely.get_coordinates(v.geometry)
    shops = []
    for r, p in zip(v.itertuples(), xy):
        st, num = street(r.address_above_door); unit = str(r.unit)
        name = None if r.business_name.startswith('Vacant') else clean(r.business_name) or None
        upper = bool(re.search(r'floor|^[2-9]\d\d$|^\d{4}$', unit))
        shops.append(dict(id=int(r.store_id), name=name, raw=r.business_name, address=r.address_above_door, street=st, num=num, upper=upper,
                          cat=r.general_business_category, xy=p, p=shapely.Point(p)))
    runs = W.walls(); lost = assign(shops, runs)
    placed = Placed(); done = []; dropped = 0
    for r in runs:
        if not r['shops']: continue
        for x, a, b in layout(r):
            S, kind, cut = front(W, x, r, a, b)
            if S and clashes(placed, S):              # inside corners: go flat, then drop the loose things, then narrow the stretch
                for aa, bb in ((a, b), (a+1, b-1), (a, (a+b)/2), ((a+b)/2, b)):
                    S, kind, cut = front(W, x, r, aa, bb, narrow=True)
                    if not S: break
                    for p in clashes(placed, S):
                        if p['tag'] not in ('board', 'flat'):
                            tied = [p]+([q for q in S.parts if q['tag'] in ('doorin',) or (q['tag'] in ('detail', 'text') and abs(q['q']-p['q']) < p['sx']/2 and abs(q['y']-p['y']) < p['sy']/2)] if p['tag'] in ('door', 'menu', 'aboard') else [])
                            S.parts = [q for q in S.parts if q not in tied]
                    if not clashes(placed, S): break
                else: S = None
            if not S: dropped += x['name'] is not None; continue
            placed.add(S)
            main = next((p for p in S.parts if p['tag'] in ('board', 'valance', 'blade', 'flat')), None)
            moved = float(np.hypot(*(S.xy(main['q'])-x['xy'])))
            done.append(dict(id=x['id'], name=x['name'], raw=x['raw'], address=x['address'], street=x['street'], faces=r['faces'], style=kind, cut=cut,
                             moved=moved, bid=int(r['bid']), e=float(S.xy(main['q'])[0]), n=float(S.xy(main['q'])[1]), y=float(main['y']),
                             nx=float(r['n'][0]), ny=float(r['n'][1]), shop=S, text=next((p['text'] for p in S.parts if p['kind'] == TEXT and p['text'] not in HOURS+BOARDS), None)))
    out = OUT/'shops'; out.mkdir(parents=True, exist_ok=True)
    texts = [p['text'] for d in done for p in d['shop'].parts if p['text']]
    rect, size, row = atlas.build(texts, out/f'{src}.png')
    rec = []
    for d in done:
        S = d.pop('shop'); d['tags'] = [p['tag'] for p in S.parts]
        for p in S.parts:
            c = S.xy(p['q'], p['out']); y = p['y']
            r = np.zeros(1, REC)[0]; r['x'], r['y'], r['z'] = world(c[0], c[1], y)
            r['sx'], r['sy'], r['sz'] = (round(min(p[k], 65)*1000) for k in ('sx', 'sy', 'sz'))
            r['yaw'] = round((S.yaw+p['turn'])/(2*np.pi)*65536) % 65536
            r['r'], r['g'], r['b'] = p['rgb'] >> 16, p['rgb'] >> 8 & 255, p['rgb'] & 255; r['kind'] = p['kind']; r['glow'] = p['glow']
            if p['text']: r['u'], r['v'], r['uw'], r['vh'] = rect[p['text']]
            rec.append(r)
    rec = np.array(rec, REC); (out/f'{src}.bin').write_bytes(rec.tobytes())
    json.dump(dict(stride=REC.itemsize, cap=atlas.CAP, tiles=sorted(f.stem for f in out.glob('*.bin'))), open(out/'shops.json', 'w'))
    work = WORK/'S11'; work.mkdir(parents=True, exist_ok=True)
    named = sum(x['name'] is not None for x in shops)
    meta = dict(src=src, shops=len(shops), named=named, lost=lost, clashed=dropped, parts=len(rec), row=row, atlas=size)
    json.dump(dict(meta, placed=done), open(work/f'{src}.json', 'w'))
    print(meta, 'placed named', sum(d['name'] is not None for d in done), f'walls {len(runs)} in {time.time()-start:.0f}s')
    print({f.name: f.stat().st_size for f in out.glob('*')})

if __name__ == '__main__': run(sys.argv[1])
