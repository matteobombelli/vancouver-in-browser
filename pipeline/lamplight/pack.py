"""Street-lamp light: python -m pipeline.lamplight.pack SRC [SRC ...]
Into viewer/public/tiles/lamplight/:
  SRC.png      lamp map, 2 m a pixel, row 0 = north, with 1 pixel of the neighbours all round (752 x 752): r = light, g = warmth, b = ground height / 200 m
  SRC.bin      the tile's own lamp heads, 8 bytes each (index.json), ordered so that the first ninth and the first third are even samples
  SRC.far.bin  that first third, for tiles seen from far off
  far/<E>_<N>.png  the lamp map of a 6 km block at 12 m a pixel, cut off at the edge of the region; shore.bin: heads by the water (float32 x, y, z, warmth, world), for the reflections
  index.json   which tiles exist and have light, the box of the region, which the far maps fill, and all tiles (`city`)
Lamps are the ones the viewer draws (pipeline/furniture), the neighbours' too: run furniture on all tiles first."""
import sys, os, json, time, zlib, functools, numpy as np, shapely
from PIL import Image
from scipy.spatial import cKDTree
from pipeline.common import parts
from pipeline.common.footprints import footprints as outlines
from pipeline.common.ground import height
from pipeline.common.grid import WORK, OUT, SRC, ORIGIN, parse, lock
from pipeline.common.landmarks import all as landmarks
from pipeline.common.region import region
from pipeline.common.scan import read
from pipeline.common.tiles import BLOCK
from pipeline.furniture.decks import deck_records
from pipeline.furniture.read import poles, records as furniture
from pipeline.furniture.pack import toward
from pipeline.furniture.towns import records
from pipeline.streets.pack import vectors

PX, N = 2.0, int(SRC/2)          # metres per pixel, map side inside the 1 pixel border
M = N+2
FAR = 12                         # metres per pixel of the citywide map
ARM, LENS = 2.15, 8.62           # lamp model in layers/furniture.ts: head 2.15 m out, lens at 8.62 m on the 9 m lamp
MARGIN, RIM = 60, 2.0            # lamps outside the tile still light it; light reaches this far into a footprint
GAIN = 0.61                      # ground right under a typical street lamp reads 0.9 (measured downtown). The same for every tile, or edges would show
PAD = 32
REC = np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('warm', 'u1'), ('rank', 'u1')])
MINE, CITY = WORK/'C7', OUT/'lamplight'

def lamps(src):
    """Drawn lamps and posts in and around the tile: base (e, n, y), light position (he, hn, hy), height, is-post."""
    e0, n0 = parse(src)
    p = np.concatenate([poles(f'{e0+i*SRC}_{n0+j*SRC}') for i in (-1, 0, 1) for j in (-1, 0, 1)])
    kind, x, y_, z, head, high, _ = (np.concatenate(v) for v in zip(*[furniture(f'{e0+i*SRC}_{n0+j*SRC}') for i in (-1, 0, 1) for j in (-1, 0, 1)])); k = kind == 'soffit'; s = np.zeros(int(k.sum()), p.dtype)          # lamps on the underside of decks light the street below
    for a, v in zip(('kind', 'x', 'y', 'z', 'heading', 'height'), (kind, x, y_, z-high, head, high)): s[a] = v[k]
    p = np.concatenate([p, s]); p = p[np.isin(p['kind'], ['lamp', 'post', 'soffit']) & (p['x'] >= e0-MARGIN) & (p['x'] < e0+SRC+MARGIN) & (p['y'] >= n0-MARGIN) & (p['y'] < n0+SRC+MARGIN)]
    e, n, y, h = p['x'], p['y'], p['z'].astype('f8'), p['height'].astype('f8'); post = p['kind'] == 'post'; hung = p['kind'] == 'soffit'; a = np.radians(p['heading']); arm = np.where(post | hung, 0, ARM)
    return dict(e=e, n=n, y=y, he=e+arm*np.sin(a), hn=n+arm*np.cos(a), hy=np.where(hung, y+h-.26, y+h*np.where(post, 4.12/4.5, LENS/9)), h=np.where(hung, np.minimum(h, 9), h), post=post)

def slabs(src):
    """The road decks in and round the tile as they are drawn."""
    from pipeline.bridges.edges import reach, runs
    e0, n0 = parse(src); D = [(o, np.array([a, b], float)) for a in (e0-SRC, e0, e0+SRC) for b in (n0-SRC, n0, n0+SRC) for o in deck_records(f'{a}_{b}')]
    P = [shapely.Polygon(np.r_[(p+o['n']*reach(o, 1)[:, None])[i:j+1], (p-o['n']*reach(o, -1)[:, None])[i:j+1][::-1]]).buffer(1.) for o, c in D for p in [o['p']+c] for i, j in runs(o['z']-o['gz'] > 2) if j > i]; return shapely.union_all(P)

def warmth(L, load):
    """0 white LED, 1 orange sodium, posts in between. About 15 % orange, chosen per street and 250 m cell, so they come in runs."""
    st = load('city_public_streets'); xy = np.c_[L['e'], L['n']]
    name = np.array([''], object)
    i = np.zeros(len(xy), int)
    if len(st) and len(xy):
        name = st.hblock.fillna('').str.replace(r'^[\d\-]+\s+', '', regex=True).to_numpy()
        i = toward(xy, st.geometry.values, shapely.STRtree(st.geometry.values))[0]
    cell = np.floor(xy/250).astype(int)
    roll = np.array([zlib.crc32(f'{name[k]} {a} {b}'.encode()) for k, (a, b) in zip(i, cell)])/2**32
    return np.where(L['post'], 0.65, np.where(roll < 0.15, 0.95, 0.05))

def blocked(solid, x0, y0, a, b, px, py):
    """Does the line from lamp (a, b) to each pixel cross a building? solid: 1 m mask, row 0 at y0, column 0 at x0."""
    d = np.hypot(px-a, py-b)
    t = np.linspace(0, 1, int(d.max())+2)[1:, None]
    x = a+(px-a)*t; y = b+(py-b)*t
    hit = solid[np.clip((y-y0).astype(int), 0, len(solid)-1), np.clip((x-x0).astype(int), 0, solid.shape[1]-1)]
    near = t*d < 3; near[-1] = False          # a lamp mounted on a wall still shines; the pixel itself always counts
    return (hit & ~near).any(0)

def lightmap(src, L, g, load, ground_at):
    """-> light (M x M, after the soft shoulder), warmth, ground or deck height."""
    e0, n0 = parse(src)
    side = SRC+2*MARGIN; x0, y0 = e0-MARGIN, n0-MARGIN
    # buildings, less the rim, on a 1 m grid
    fp = outlines(src); solid = np.zeros((side, side), bool)
    if len(fp):
        inner = shapely.union_all(shapely.buffer(fp.geometry.values, 0.01)).buffer(-RIM); shapely.prepare(inner)
        X, Y = np.meshgrid(x0+np.arange(side)+.5, y0+np.arange(side)+.5); solid = shapely.contains_xy(inner, X, Y)
        # where a lamp stands is open ground, whatever the outline says (podiums, canopies; neighbours draw some outlines bigger)
        dy, dx = np.mgrid[-4:5, -4:5]; disc = dx*dx+dy*dy <= 20
        i = (np.floor(L['n']-y0).astype(int)[:, None]+dy[disc]).clip(0, side-1); j = (np.floor(L['e']-x0).astype(int)[:, None]+dx[disc]).clip(0, side-1); solid[i, j] = False
    # pixel centres, row 0 = north; the first and last lie one pixel outside the tile
    pe = e0+(np.arange(M)-.5)*PX; pn = n0+SRC-(np.arange(M)-.5)*PX; PE, PN = np.meshgrid(pe, pn)
    ground = ground_at(PE, PN)
    up = L['y']-ground_at(L['e'], L['n']) > 2.5          # lamps on a bridge or plaza deck light that deck, and the map's height there is the deck's
    deck = np.zeros((M, M), bool); best = np.full((M, M), np.inf); level = ground.copy()
    def window(k, R):
        c0, c1 = max(int((L['he'][k]-R-e0)/PX)+1, 0), min(int((L['he'][k]+R-e0)/PX)+2, M)
        r0, r1 = max(int((n0+SRC-L['hn'][k]-R)/PX)+1, 0), min(int((n0+SRC-L['hn'][k]+R)/PX)+2, M)
        return (slice(r0, r1), slice(c0, c1)) if r1 > r0 and c1 > c0 else None
    bridge = np.zeros((M, M), bool)
    if up.any():
        b = slabs(src); shapely.prepare(b); bridge = shapely.contains_xy(b, PE, PN)
    for k in np.flatnonzero(up):
        if (s := window(k, 30)) is None: continue
        d = np.hypot(PE[s]-L['he'][k], PN[s]-L['hn'][k]); m = (d < np.where(bridge[s], 30, 8)) & (d < best[s])
        best[s][m] = d[m]; level[s][m] = L['y'][k]; deck[s] |= m
    light = np.zeros((M, M)); near = np.zeros((M, M)); warm = np.zeros((M, M))
    power = np.where(L['post'], 0.55, 1.0)
    for k in range(len(g)):
        h = L['h'][k]; R = 3.5*h
        if (s := window(k, R)) is None: continue
        px, py = PE[s].ravel(), PN[s].ravel(); d = np.hypot(px-L['he'][k], py-L['hn'][k])
        fade = np.clip((R-d)/h, 0, 1); v = power[k]*h**3/(d*d+h*h)**1.5*fade*fade*(3-2*fade)
        near[s] += v.reshape(PE[s].shape); warm[s] += (v*g[k]).reshape(PE[s].shape)
        ok = deck[s].ravel() if up[k] else ~deck[s].ravel(); ids = np.flatnonzero(ok & (v > 0))
        if len(ids) and not up[k]: ids = ids[~blocked(solid, x0, y0, L['he'][k], L['hn'][k], px[ids], py[ids])]
        out = np.zeros(len(v)); out[ids] = v[ids]; light[s] += out.reshape(PE[s].shape)
    v = light*GAIN; v = np.where(v < .8, v, .8+.2*(1-np.exp(-(v-.8)/.2)))       # a soft shoulder instead of clipping
    return v, warm/np.maximum(near, 1e-9), level

def farpiece(v, warm, level):
    """The tile at FAR metres a pixel: mean light, its warmth, the height of what is lit."""
    k = int(FAR/PX); mean = lambda a: a[1:-1, 1:-1].reshape(N//k, k, N//k, k).mean((1, 3))
    s = mean(v); y = np.where(s > 1e-3, mean(level*v)/np.maximum(s, 1e-9), mean(level))
    return np.round(np.clip(np.stack([s, mean(warm*v)/np.maximum(s, 1e-9), y/200], -1), 0, 1)*255).astype(np.uint8)

def shoreline(src, heads):
    """Heads below 15 m with the sea within 60 m (heads: e, y, n, warmth)."""
    low = heads[heads[:, 1] < 15]
    if not len(low): return low
    p = read(src, 64, only=(9,)); k = p.z < .8                    # sea returns
    if not k.any(): return low[:0]
    cells, hits = np.unique(np.floor(np.c_[p.x[k], p.y[k]]/4).astype(np.int64), axis=0, return_counts=True)
    cells = (cells[hits >= 8]+.5)*4
    return low[cKDTree(cells).query(low[:, [0, 2]], distance_upper_bound=60)[0] < 60] if len(cells) else low[:0]

def morton(x, z):
    a, b = (x/4).astype(np.int64), (z/4).astype(np.int64)
    return sum(((a >> i & 1) << 2*i) | ((b >> i & 1) << 2*i+1) for i in range(10))

def write(path, data):
    t = path.with_name(f'.{path.name}.{os.getpid()}')
    if isinstance(data, bytes): t.write_bytes(data)
    else: data.save(t, format='png', optimize=True)
    os.replace(t, path)

@functools.lru_cache(1)
def extent():
    """All tiles and the box of the far map: west, south, east, north."""
    c = list(region()); e, n = zip(*map(parse, c)); return c, (min(e), min(n), max(e)+SRC, max(n)+SRC)

def farbox(): _, (w, s, e, n) = extent(); return dict(x=w-ORIGIN[0], z=ORIGIN[1]-n, w=e-w, h=n-s, px=FAR)

def joinfar(src=None):
    """The far map of the block that holds this tile; of all blocks without one, or when the region has changed since: its rim lies elsewhere then."""
    held = lock('join_lamplight_far'); c, (w, s, e, n) = extent(); k = SRC//FAR; blocks = {}; (CITY/'far').mkdir(exist_ok=True); at = lambda s: tuple(v//BLOCK*BLOCK for v in parse(s)); i = CITY/'index.json'
    if i.exists() and json.loads(i.read_text()).get('far') != farbox(): src = None
    for f in sorted((MINE/'far').glob('*.npy')):
        if f.stem in c and (src is None or at(f.stem) == at(src)): blocks.setdefault(at(f.stem), []).append(f)
    for (x0, y0), files in blocks.items():
        x1, y1 = min(x0+BLOCK, e), min(y0+BLOCK, n); W, S = max(x0, w), max(y0, s); img = np.zeros(((y1-S)//FAR, (x1-W)//FAR, 3), np.uint8)
        for f in files: x, y = parse(f.stem); r, q = (y1-y-SRC)//FAR, (x-W)//FAR; img[r:r+k, q:q+k] = np.load(f)
        if y1 == n: img[0] = 0                         # the viewer clamps to the rim outside the map: it is black
        if S == s: img[-1] = 0
        if W == w: img[:, 0] = 0
        if x1 == e: img[:, -1] = 0
        write(CITY/f'far/{x0}_{y0}.png', Image.fromarray(img))
    write(CITY/'shore.bin', b''.join(np.load(f).tobytes() for f in sorted((MINE/'shore').glob('*.npy'))))

def run(src):
    start = time.time(); e0, n0 = parse(src); CITY.mkdir(parents=True, exist_ok=True)
    for d in ('far', 'shore'): (MINE/d).mkdir(parents=True, exist_ok=True)
    L = lamps(src)
    mine = (L['e'] >= e0) & (L['e'] < e0+SRC) & (L['n'] >= n0) & (L['n'] < n0+SRC)
    up = parts.up(np.r_[L['hy'][mine], [q[2] for l in landmarks() for q in l.get('lights', []) if e0 <= q[0] < e0+SRC and n0 <= q[1] < n0+SRC]]); rec = np.zeros(int(mine.sum()), REC); lit = 0.; shore = np.zeros((0, 4), 'f4'); has = False
    if len(L['e']):
        load = records(vectors(src)[0], shapely.Polygon()); H = height(src); g = warmth(L, load)
        v, warm, level = lightmap(src, L, g, load, lambda x, y: np.maximum(H(x, y), .45))
        has = bool(v.max() > .004)
    if has:
        rgb = np.stack([v, warm, np.clip(level/200, 0, 1)], -1)
        write(CITY/f'{src}.png', Image.fromarray(np.round(rgb*255).astype(np.uint8)))
        np.save(MINE/'far'/f'{src}.npy', farpiece(v, warm, level)); lit = float((v > .02).mean())
    else:
        (CITY/f'{src}.png').unlink(missing_ok=True); (MINE/'far'/f'{src}.npy').unlink(missing_ok=True)
    if len(rec):
        he, hn, hy, w = (L['he'][mine], L['hn'][mine], L['hy'][mine], g[mine])
        x, z = he-e0, n0+SRC-hn
        order = np.argsort(morton(x+PAD, z+PAD), kind='stable'); i = np.arange(len(rec))
        rank = np.where(i % 9 == 0, 0, np.where(i % 3 == 0, 1, 2)); order = order[np.argsort(rank, kind='stable')]; rank = np.sort(rank, kind='stable')
        for k, a in (('x', (x+PAD)/.025), ('z', (z+PAD)/.025), ('y', (hy-up+10)/.01), ('warm', w*255)): rec[k] = np.clip(np.round(a[order]), 0, 65535)
        rec['rank'] = rank
        s = shoreline(src, np.c_[he, hy, hn, w])
        shore = np.c_[s[:, 0]-ORIGIN[0], s[:, 1], ORIGIN[1]-s[:, 2], s[:, 3]].astype('f4')
    more = [q for l in landmarks() for q in l.get('lights', []) if e0 <= q[0] < e0+SRC and n0 <= q[1] < n0+SRC]
    if more:                              # a string of lights on a landmark (the cables of the Lions Gate Bridge): only seen, they light nothing
        q = np.array(more, float); own = np.zeros(len(q), REC)
        for k, a in (('x', (q[:, 0]-e0+PAD)/.025), ('z', (n0+SRC-q[:, 1]+PAD)/.025), ('y', (q[:, 2]-up+10)/.01), ('warm', np.full(len(q), 20.))): own[k] = np.clip(np.round(a), 0, 65535)
        rec = np.concatenate([own, rec])
    np.save(MINE/'shore'/f'{src}.npy', shore)
    third = rec[:(len(rec)+2)//3]
    if len(third): write(CITY/f'{src}.far.bin', third.tobytes())
    else: (CITY/f'{src}.far.bin').unlink(missing_ok=True); (CITY/f'{src}.bin').unlink(missing_ok=True)
    (CITY/f'{src}.json').unlink(missing_ok=True)        # the format before the city phase
    joinfar(src)
    c, _ = extent()
    head = dict(stride=REC.itemsize, fields=[[k, REC[k].str, REC.fields[k][1]] for k in REC.names], scale=[.025, .01, .025], pad=PAD, px=PX,
                far=farbox(), city=c)
    tile = dict(n=len(rec), map=has, **parts.raised(up))
    parts.publish('lamplight', src, rec.tobytes() if len(rec) else None, head, tile)
    print(src, 'lamps', len(rec), 'shore', len(shore), f"lit area {lit:.0%}", f'png {(CITY/f"{src}.png").stat().st_size//1024 if has else 0} KB', f'in {time.time()-start:.1f}s')

if __name__ == '__main__':
    for src in sys.argv[1:] or [f'490500_5458500']: run(src)
