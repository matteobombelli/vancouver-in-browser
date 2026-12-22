"""Street-lamp light: python -m pipeline.lamplight.pack [SRC ...]
Per source tile, into viewer/public/tiles/lamplight/: SRC.png (lamp map, read by lampLight() in core/day.ts),
SRC.bin (float32 x, y, z, warmth of every lamp head, world space) and SRC.json (where the map lies).
Needs furniture.bin (pipeline/furniture/pack.py): the lamps are the ones the viewer draws."""
import sys, json, time, zlib, numpy as np, geopandas as gpd, shapely
from PIL import Image
from pipeline.common.grid import WORK, OUT, SRC, SLICE, ORIGIN, parse
from pipeline.furniture.pack import REC, KINDS, ORIGIN as F0, SCALE, toward
from pipeline.streets.pack import Ground, vectors

PX, N = 2.0, int(SRC/2)          # metres per pixel, map side
ARM, LENS = 2.15, 8.62           # lamp model in layers/furniture.ts: head 2.15 m out, lens at 8.62 m on the 9 m lamp
MARGIN, RIM = 60, 2.0            # lamps outside the tile still light it; light reaches this far into a footprint

def lamps(src):
    """Drawn lamps and posts in and around the tile: record position (e, n, y), light position (he, hn, hy), height, is-post."""
    r = np.fromfile(OUT/'furniture/furniture.bin', REC)
    r = r[(r['kind'] == KINDS.index('lamp')) | (r['kind'] == KINDS.index('post'))]
    e = r['x']*SCALE+F0[0]+ORIGIN[0]; y = r['y']*SCALE+F0[1]; n = ORIGIN[1]-(r['z']*SCALE+F0[2])
    e0, n0 = parse(src); m = (e >= e0-MARGIN) & (e < e0+SRC+MARGIN) & (n >= n0-MARGIN) & (n < n0+SRC+MARGIN)
    r, e, n, y = r[m], e[m], n[m], y[m]
    h = r['height']*0.1; post = r['kind'] == KINDS.index('post'); a = r['heading']/256*2*np.pi; arm = np.where(post, 0, ARM)
    return dict(e=e, n=n, y=y, he=e+arm*np.sin(a), hn=n+arm*np.cos(a), hy=y+h*np.where(post, 4.12/4.5, LENS/9), h=h, post=post)

def warmth(L, load):
    """0 white LED, 1 orange sodium, posts in between. About 15 % orange, chosen per street and 250 m cell, so they come in runs."""
    st = load('city_public_streets'); xy = np.c_[L['e'], L['n']]
    name = np.array([''], object)
    i = np.zeros(len(xy), int)
    if len(st):
        name = st.hblock.fillna('').str.replace(r'^[\d\-]+\s+', '', regex=True).to_numpy()
        i = toward(xy, st.geometry.values, shapely.STRtree(st.geometry.values))[0]
    cell = np.floor(xy/250).astype(int)
    roll = np.array([zlib.crc32(f'{name[k]} {a} {b}'.encode()) for k, (a, b) in zip(i, cell)])/2**32
    return np.where(L['post'], 0.65, np.where(roll < 0.15, 0.95, 0.05))

def raster(geom, x, y):
    shapely.prepare(geom); return shapely.contains_xy(geom, x, y)

def blocked(solid, x0, y0, a, b, px, py):
    """Does the line from lamp (a, b) to each pixel cross a building? solid: 1 m mask, row 0 at y0, column 0 at x0."""
    d = np.hypot(px-a, py-b)
    t = np.linspace(0, 1, int(d.max())+2)[1:, None]
    x = a+(px-a)*t; y = b+(py-b)*t
    hit = solid[np.clip((y-y0).astype(int), 0, len(solid)-1), np.clip((x-x0).astype(int), 0, solid.shape[1]-1)]
    near = t*d < 3; near[-1] = False          # a lamp mounted on a wall still shines; the pixel itself always counts
    return (hit & ~near).any(0)

def run(src):
    start = time.time(); e0, n0 = parse(src); load, _ = vectors(src); G = Ground(src); L = lamps(src)
    g = warmth(L, load)
    # buildings, less the rim, on a 1 m grid
    fp = gpd.read_file(WORK/'slice/fp.gpkg') if src == SLICE else load('city_building_footprints_2015')
    side = SRC+2*MARGIN; x0, y0 = e0-MARGIN, n0-MARGIN
    X, Y = np.meshgrid(x0+np.arange(side)+.5, y0+np.arange(side)+.5)
    inner = shapely.union_all(shapely.buffer(fp.geometry.values, 0.01)).buffer(-RIM)
    solid = raster(inner, X, Y)
    # pixel centres, row 0 = north
    pe = e0+(np.arange(N)+.5)*PX; pn = n0+SRC-(np.arange(N)+.5)*PX; PE, PN = np.meshgrid(pe, pn)
    ground = G(np.c_[PE.ravel(), PN.ravel()]).reshape(N, N)
    # lamps on a bridge or plaza deck light that deck, and the map's height there is the deck's
    up = L['y']-G(np.c_[L['e'], L['n']]) > 2.5
    r = load('osm_roads'); r = r[r.is_bridge.astype(str).eq('True')] if 'is_bridge' in r else r[:0]
    bridge = raster(shapely.union_all(r.geometry.buffer(9).values), PE, PN) if len(r) else np.zeros((N, N), bool)
    deck = np.zeros((N, N), bool); best = np.full((N, N), np.inf); level = ground.copy()
    def window(k, R):
        c0, c1 = max(int((L['he'][k]-R-e0)/PX), 0), min(int((L['he'][k]+R-e0)/PX)+1, N)
        r0, r1 = max(int((n0+SRC-L['hn'][k]-R)/PX), 0), min(int((n0+SRC-L['hn'][k]+R)/PX)+1, N)
        return (slice(r0, r1), slice(c0, c1)) if r1 > r0 and c1 > c0 else None
    for k in np.flatnonzero(up):
        if (s := window(k, 30)) is None: continue
        d = np.hypot(PE[s]-L['he'][k], PN[s]-L['hn'][k]); m = (d < np.where(bridge[s], 30, 8)) & (d < best[s])
        best[s][m] = d[m]; level[s][m] = L['y'][k]; deck[s] |= m
    light = np.zeros((N, N)); near = np.zeros((N, N)); warm = np.zeros((N, N))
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
    # scale: the ground right under a typical street lamp reads 0.9; a soft shoulder instead of clipping
    under = np.zeros(len(g))
    for k in np.flatnonzero(~L['post']):
        d2 = (L['he']-L['he'][k])**2+(L['hn']-L['hn'][k])**2; j = d2 < (3.5*L['h'])**2
        under[k] = (power[j]*L['h'][j]**3/(d2[j]+L['h'][j]**2)**1.5).sum()
    gain = 0.9/np.median(under[~L['post']]) if (~L['post']).any() else 0.9
    v = light*gain; v = np.where(v < .8, v, .8+.2*(1-np.exp(-(v-.8)/.2)))
    rgb = np.stack([v, warm/np.maximum(near, 1e-9), np.clip(level/200, 0, 1)], -1)
    out = OUT/'lamplight'; out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(rgb*255).astype(np.uint8)).save(out/f'{src}.png', optimize=True)
    mine = (L['e'] >= e0) & (L['e'] < e0+SRC) & (L['n'] >= n0) & (L['n'] < n0+SRC)
    heads = np.c_[L['he']-ORIGIN[0], L['hy'], ORIGIN[1]-L['hn'], g][mine].astype('<f4')
    (out/f'{src}.bin').write_bytes(heads.tobytes())
    json.dump(dict(x=e0-ORIGIN[0], z=ORIGIN[1]-n0-SRC, size=SRC, lamps=len(heads)), open(out/f'{src}.json', 'w'))
    lit = v[v > .02]
    print(src, 'lamps', len(heads), 'posts', int(L['post'][mine].sum()), 'orange', f"{(g[mine & ~L['post']] > .5).mean():.0%}", 'elevated', int(up[mine].sum()),
          f'gain {gain:.2f} lit area {len(lit)/N/N:.0%} median lit {np.median(lit):.2f} over 0.95: {(v > .95).mean():.2%}', f'in {time.time()-start:.0f}s')

if __name__ == '__main__':
    for src in sys.argv[1:] or [SLICE]: run(src)
