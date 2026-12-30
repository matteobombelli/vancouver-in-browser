"""What lies over the ground where the scan could not see it: the decks of road bridges, viaducts, ramps and guideways. The map says where to look, the scan how wide and how high they are.
overhead(src) -> cover (True under a deck), top (height of its surface there, NaN elsewhere), on raw()'s grid: 1 m, 64 m margin, row 0 = south
floor(src)    -> the ground there where the scan has none, NaN elsewhere: streets and paths go straight on from one side of the deck to the other, and what lies between them is stretched over the hole like a skin
passage(src)  -> True where a street or a path runs through under a deck
All are kept in data/work/dtm/SRC_over.npz.            dry(cover, clear), shade(src): where neither rain nor light comes in"""
import os, zlib, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import binary_closing, binary_dilation, binary_opening, distance_transform_edt, gaussian_filter, label, median_filter
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from .grid import SRC, WORK, parse
from .scan import read
HALF = {'motorway': 7, 'trunk': 9.5, 'primary': 8.5, 'secondary': 7.5, 'tertiary': 6.5, 'residential': 5.5, 'unclassified': 5.5, 'living_street': 4, 'service': 3}
LOW = 2.8            # less room than this under it is no deck but a ramp or a wall
THICK = 1.6          # a deck with its beams, m
STATION = ('train_station', 'transportation')
MADE = zlib.crc32(open(__file__, 'rb').read())            # kept with each file: a step that began with older code may write its own after this one was changed
def lines(box):
    """Mapped road bridges and raised tracks: (lines, half widths), the outlines the map has of whole bridges, and the buildings around: (outlines, True for a station)."""
    get = lambda f, *c: gpd.read_parquet(WORK/'vec'/f'{f}.parquet', columns=[*c, 'geometry'], bbox=box); yes = lambda t, c: t[c].astype(str).eq('True'); up = lambda t: (yes(t, 'is_bridge') | (pd.to_numeric(t.level, errors='coerce').fillna(0) > 0)) & ~yes(t, 'is_tunnel')
    r = get('osm_roads', 'class', 'level', 'is_bridge', 'is_tunnel', 'is_link'); r = r[up(r) & r['class'].isin(list(HALF))]; w = np.where(yes(r, 'is_link'), 4.5, r['class'].map(HALF)).astype(float); g = r.geometry.values
    t = get('osm_rail', 'class', 'level', 'is_bridge', 'is_tunnel'); t = t[up(t)]; p = get('osm_infrastructure', 'class'); p = p[p['class'].isin(['bridge', 'viaduct', 'cantilever', 'movable']) & p.geom_type.str.contains('Polygon')]
    b = get('osm_buildings', 'class', 'subtype', 'is_underground'); b = b[~yes(b, 'is_underground')]; B = shapely.make_valid(b.geometry.values); T = shapely.STRtree(B); keep = np.ones(len(r), bool)
    for i in np.flatnonzero(r['class'].eq('service')): keep[i] = g[i].length > 0 and shapely.length(shapely.intersection(g[i], shapely.union_all(B[T.query(g[i], 'intersects')]))) < .5*g[i].length          # the way up to a car park's roof is no bridge
    return np.r_[g[keep], t.geometry.values], np.r_[w[keep], np.full(len(t), 2.4)], p.geometry.values, B, b['class'].fillna(b.subtype).isin(STATION).to_numpy()
def ground_seen(src):
    """-> cells of raw()'s grid with a return from the ground, from water."""
    from .ground import PAD
    e0, n0 = parse(src); M = SRC+1+2*PAD; p = read(src, PAD+1, only=(2, 9)); i, j = (p.y-n0).round().astype(int)+PAD, (p.x-e0).round().astype(int)+PAD; k = (i >= 0) & (j >= 0) & (i < M) & (j < M); seen, wet = np.zeros((2, M, M), bool)
    for a, c in ((seen, 2), (wet, 9)): q = k & (p.classification == c); a[i[q], j[q]] = True
    return seen, wet
def _find(src, seen):
    from .ground import PAD, raw
    e0, n0 = parse(src); M = SRC+1+2*PAD; L, w, whole, B, station = lines((e0-PAD, n0-PAD, e0+SRC+PAD, n0+SRC+PAD)); none = np.zeros((M, M), bool), np.full((M, M), np.nan, 'f4')
    if not len(L): return none
    T = from_origin(e0-PAD-.5, n0+SRC+PAD+.5, 1, 1); paint = lambda g, t=True: np.flipud(rasterize(g, (M, M), transform=T, dtype='u1', all_touched=t)) > 0 if len(g := [x for x in g if not x.is_empty]) else np.zeros((M, M), bool)
    house = paint(shapely.buffer(B, .5), False); look = paint([*shapely.buffer(L, w+5, cap_style='flat'), *shapely.buffer(whole, 2)]); slim = paint([*shapely.buffer(L, w+1.5, cap_style='flat'), *shapely.buffer(whole, 1)]); look &= ~house | slim; look &= ~paint(shapely.buffer(B[station], 2), False); core = look & paint([*shapely.buffer(L, np.minimum(w*.6, 5.), cap_style='flat'), *shapely.buffer(whole, -2)]); g = raw(src)
    blind = binary_opening(~seen, np.ones((5, 5))); look |= blind & ~house & paint(shapely.buffer(L, w+1.5, cap_style='square'))          # the map often ends a bridge some metres before its abutment
    p = read(src, PAD+1, only=(0, 1)); i, j = (p.y-n0).round().astype(int)+PAD, (p.x-e0).round().astype(int)+PAD; k = (i >= 0) & (j >= 0) & (i < M) & (j < M) & (p.return_number == 1); i, j, z = i[k], j[k], p.z[k]; del p; k = look[i, j]; i, j, z = i[k], j[k], z[k]; k = (z > g[i, j]+LOW) | blind[i, j]; i, j, z = i[k], j[k], z[k]
    if not len(z): return none
    c = i*M+j; o = np.lexsort((z, c)); u, s, n = np.unique(c[o], return_index=True, return_counts=True); H = np.full(M*M, np.nan, 'f4'); H[u] = z[o][s+n//2]; H = H.reshape(M, M); m = np.isfinite(H); room = m & (H > g+LOW)
    # the deck itself: even over a few metres near its middle line, then as far out as it goes on at that height, and on to where the scan has ground again: before the abutment the grid only slants up to it. Over a building only what goes on from beside it counts: a roof over the track is no deck
    near = lambda A, m: (lambda d, k: (d, A[tuple(k)]))(*distance_transform_edt(~m, return_indices=True)); even = median_filter(near(H, m)[1], 7); deck = binary_opening(core & room & ~house & (np.abs(H-even) < .5), np.ones((2, 2)))
    if not deck.any(): return none
    far, z = near(np.where(deck, even, 0), deck); fit = m & (np.abs(H-z) < np.where(house, 1.2+.03*far, 1.6)) & (room | (far < 40) & ~house); on = look & (deck | fit) & ~(house & (far > 60))
    on = binary_closing(on, iterations=2) & look; on = binary_opening(on, iterations=1); lab, n = label(on, np.ones((3, 3))); size = np.bincount(lab.ravel(), minlength=n+1); seed = np.zeros(n+1, bool); seed[np.unique(lab[deck])] = True; seed[0] = False; on = (seed & (size >= 12))[lab]
    top = median_filter(near(np.where(fit | deck, H, 0), fit | deck)[1], 5); return on, np.where(on, top, np.nan).astype('f4')
def skin(g, hole, wet):
    """g with its hole filled so that every cell is the mean of the four around it; nothing comes in from the water."""
    i, j = np.nonzero(hole); n = len(i); at = np.full(g.shape, -1); at[i, j] = np.arange(n); b, d = np.zeros(n), np.full(n, 1e-9); R = []; g = g.astype('f8')
    for y, x in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        y, x = i+y, j+x; k = (y >= 0) & (x >= 0) & (y < len(g)) & (x < len(g)); y, x = y.clip(0, len(g)-1), x.clip(0, len(g)-1); k &= ~wet[y, x]; to = at[y, x]; q = k & (to >= 0); R.append((np.flatnonzero(q), to[q])); d += k; k &= to < 0; b[k] += g[y[k], x[k]]
    r, c = (np.concatenate(v) for v in zip(*R)); m = np.arange(n); g[i, j] = spsolve(coo_matrix((np.r_[-np.ones(len(r)), d], (np.r_[r, m], np.r_[c, m])), (n, n)).tocsc(), b); return g
def ways(src, g, raw_, hole, pad):
    """Streets and paths through the hole, level across and straight from the last ground seen to the next -> (height, True on one, True where one runs at all). No height where the scan's ground stands like a dam across them: retaining/under.py opens those, with walls."""
    e0, n0 = parse(src); M = len(g); r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'name', 'level', 'is_bridge', 'is_tunnel', 'geometry'], bbox=(e0-pad, n0-pad, e0+SRC+pad, n0+SRC+pad)); no = lambda c: ~r[c].astype(str).eq('True')
    r = r[no('is_bridge') & no('is_tunnel') & (pd.to_numeric(r.level, errors='coerce').fillna(0) <= 0) & r.geom_type.str.contains('Line')]; z, w = np.zeros((M, M)), np.zeros((M, M)); run = np.zeros((M, M), bool)
    for (c, _), q in r.groupby([r['class'], r.name.fillna('')]):
        for l in shapely.get_parts(shapely.line_merge(shapely.union_all(q.geometry.values))):
            p = np.round(shapely.get_coordinates(shapely.line_interpolate_point(l, np.arange(0, l.length, 1.)))-[e0-pad, n0-pad]).astype(int); x, y = p.T; ok = ((p >= 0) & (p < M)).all(1); h = np.zeros(len(p), bool); h[ok] = hole[y[ok], x[ok]]; s = np.diff(np.r_[0, h.astype(int), 0])
            for a, b in zip(np.flatnonzero(s == 1), np.flatnonzero(s == -1)):
                if a < 3 or b > len(p)-3 or not ok[a-3:b+3].all() or b-a > 160: continue
                u, v = np.median(g[y[a-3:a], x[a-3:a]]), np.median(g[y[b:b+3], x[b:b+3]]); line = np.linspace(u, v, b-a+2)[1:-1]
                if abs(u-v) > (.12 if c in HALF else .2)*(b-a+1)+.3: continue
                k = int(np.ceil(HALF.get(c, 1.5))); dam = (raw_[y[a:b], x[a:b]]-line).max() > 1.2
                for y_, x_, h_ in zip(y[a:b], x[a:b], line):
                    o = np.s_[max(y_-k, 0):y_+k+1, max(x_-k, 0):x_+k+1]; run[o] = True
                    if not dam: z[o] += h_; w[o] += 1
    return z/np.maximum(w, 1), (w > 0) & hole, run & hole
def _floor(src, cover, top, seen, wet):
    """Ground that reaches up to the deck is its abutment: it ends there, upright, and what lies before it is filled from the low side."""
    from pipeline.water.mask import blue
    from .ground import PAD, raw
    if not cover.any(): return np.full(cover.shape, np.nan, 'f4'), cover
    e0, n0 = parse(src); g = raw(src); M = len(g); wet = (binary_dilation(wet, iterations=2) | blue(e0-PAD, n0-PAD, M)) & ~seen; hole = binary_dilation(cover, iterations=2) & ~seen & ~wet; s = gaussian_filter(g, 1.5); z, on, run = ways(src, s, g, hole, PAD); s = np.where(on, z, s)
    d, k = distance_transform_edt(~cover, return_indices=True); high = ~hole & (d < 6) & (g > top[tuple(k)]-LOW); rest = hole & ~on; lab, n = label(rest); out = np.where(on, s, np.nan)
    for shut in (wet | high, wet):          # one with high ground all round it takes that
        fed = np.zeros(n+1, bool); fed[np.unique(lab[binary_dilation(~rest & ~shut)])] = True; fed[0] = False; q = rest & fed[lab] & ~np.isfinite(out)
        if q.any(): out = np.where(q, skin(s, q, shut), out)
    return out.astype('f4'), run
@lru_cache(4)
def _load(src):
    f, r = WORK/'dtm'/f'{src}_over.npz', WORK/'dtm'/f'{src}.npy'; good = f.exists() and f.stat().st_mtime > (r.stat().st_mtime if r.exists() else 0)
    if good: d = np.load(f); good = 'made' in d and d['made'] == MADE
    if not good: seen, wet = ground_seen(src); cover, top = _find(src, seen); low, way = _floor(src, cover, top, seen, wet); t = f.with_suffix(f'.{os.getpid()}.npz'); np.savez_compressed(t, cover=cover, top=top, floor=low, way=way, made=MADE); os.replace(t, f); d = np.load(f)
    return d['cover'], d['top'], d['floor'], d['way']
def overhead(src): return _load(src)[:2]
def floor(src): return _load(src)[2]
def passage(src): cover, _, low, way = _load(src); return binary_dilation(way, iterations=2) & cover & np.isfinite(low)
def dry(cover, clear):
    """Under a wide, low deck: what lies further from its edge than .45 of the room under it stays bare. High and narrow ones let grass grow."""
    d = distance_transform_edt(cover); return cover & (d > np.maximum(.45*np.nan_to_num(clear, nan=0.), 1.5))
def shade(src):
    """The tile's 1 m cells, north up -> under a deck; under one and dry; how far from its edge (m)."""
    from .ground import PAD, dtm
    cover, top = overhead(src); c = np.s_[PAD:PAD+SRC, PAD:PAD+SRC]; d = distance_transform_edt(cover)[c]; on = cover[c]; up = lambda a: np.flipud(a); return up(on), up(dry(cover, np.pad(top[c]-dtm(src)[:SRC, :SRC], ((PAD, PAD+1),)*2, mode='edge'))[c]), up(d)
