"""Fences, hedges, gardens, front walks and driveways of the house lots. usage: python -m pipeline.yards.pack SRC [...]
Publishes viewer/public/tiles/yards/SRC.bin (runs and bushes by 50 m cell, see pack(): a fence, a hedge, a piece of walk, a bench ...) and
data/work/yards/SRC_ground.parquet (what lies on the ground: lawn, bed, walk, drive, patio) for ground.paint and grass.pack.
The laser scan comes first: where it shows a hedge, a fence or a shrub, that is what stands there, at that height. The rest is filled in with
what is usual for the lot's width, age and value, the same way every run. Needs names.build and shops.pack (also of the tiles around, for lots on the edge), trees.pack."""
import itertools, json, sys, time, zlib, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy import ndimage
from pipeline.cars.bays import lots as car_parks
from pipeline.common import parts as layer_parts
from pipeline.common.footprints import footprints
from pipeline.common.cuts import places
from pipeline.common.grid import WORK, OUT, SRC, ORIGIN, parse
from pipeline.common.ground import Ground, height
from pipeline.common.parcels import parcels
from pipeline.common.scan import read as scan_read
from pipeline.streets.ways import of, vectors, polygons, parts, U
from pipeline.trees.read import standing
PAD = 45                                                             # metres of the neighbours that are looked at

# ---- what is known -------------------------------------------------------------------------------------------------------------------
HOMES = dict(rs='RS', rm='RM', co='C-', cm='C-', prk='PRK', R1='RS', C1='C-', C2='C-', P1='PRK', P1A='PRK') | {z: 'RM' for z in ('R2', 'R2R', 'R3', 'R3R', 'R4', 'R4R', 'R5')}          # zones of the District of North Vancouver, of Burnaby
def lots(src, load):
    """The one place that reads parcels -> geometry, year, value ($ of land a m2), zone; NaN or '' where nobody recorded it."""
    p = parcels(src, PAD+15).explode(index_parts=False).reset_index(drop=True); a = p.area; p = p[(a > 60) & (a < 60000) & ~p['class'].isin(['Park', 'Interest', 'Air Space'])].reset_index(drop=True)
    # along the city's edge a lot is on file twice, by the City and by the province: the one that says more stays
    g = p.geometry.values; a = shapely.area(g); u, v = shapely.STRtree(g).query(g, predicate='intersects'); know = 2*p['class'].notna().to_numpy()+p.src.eq('city').to_numpy(); k = know[u] < know[v]; u, v = u[k], v[k]; k = shapely.area(shapely.intersection(g[u], g[v])) > .7*np.minimum(a[u], a[v]); p = p.drop(index=np.unique(u[k])).reset_index(drop=True)
    i = pd.read_parquet(WORK/'vec/city_parcels_info.parquet', columns=['tax_coord', 'site_id', 'land_value', 'zoning_district']); i.index = 'c'+i.site_id.fillna(i.tax_coord).fillna(''); i = i[~i.index.duplicated()].reindex(p.id.str.replace(r'(?<=.)-\d+$', '', regex=True).where(~p.id.isin('c'+i.site_id.fillna('')), p.id)); zone = i.zoning_district.fillna('').astype(str).to_numpy(object)
    k = np.flatnonzero((p['class'] == 'Building Strata') & (p.units.fillna(1) > 3)); zone[k] = 'RM'
    for f in [f for s, f in (('nv', 'dnv'), ('by', 'by')) if (p.src == s).any()]: z = load(f'{f}_zoning'); q, t = shapely.STRtree(z.geometry.values).query(shapely.point_on_surface(p.geometry.values), predicate='within'); zone[q] = z.kind.map(HOMES).fillna('').to_numpy()[t]
    return gpd.GeoDataFrame(dict(year=p.built.astype('Float64').to_numpy(float, na_value=np.nan), value=pd.to_numeric(i.land_value, errors='coerce').to_numpy(float)/p.area.to_numpy(), zone=zone.astype(str)), geometry=p.geometry.values, crs=p.crs)

def doors(src):
    """Doors as drawn: x, y, outward normal, kind, bid, width, depth of the steps before it (0: none). From names.build, moved to where shops.pack put them. Also the neighbours'."""
    e0, n0 = parse(src); out = []
    for s in [f'{e0+i*SRC}_{n0+j*SRC}' for i in (-1, 0, 1) for j in (-1, 0, 1)]:
        f = WORK/'names'/f'{s}_doors.parquet'
        if not f.exists(): continue
        d = pd.read_parquet(f); d['depth'] = 0.; d['drawn'] = False; g = WORK/'C6'/f'{s}.npz'
        if g.exists() and len(d) and (OUT/'shops'/f'{s}.bin').exists():
            from pipeline.shops.pack import DOOR, MAIN, GARAGE, SHOPDOOR, STEPS
            r, h = layer_parts.read('shops', s); own = np.load(g)['owner']
            if len(own) == len(r):
                cx, _, cz = layer_parts.corner(s); yaw = r['yaw']/65536*2*np.pi; x = r['x']/h['xz']-h['pad']+cx+491000; y = 5456000-(r['z']/h['xz']-h['pad']+cz); k = np.isin(r['kind'], [DOOR, MAIN, GARAGE, SHOPDOOR]) & (own < 0) & (-1-own < len(d)); i = -1-own[k]
                for c, v in (('x', x), ('y', y), ('nx', np.sin(yaw)), ('ny', -np.cos(yaw)), ('drawn', np.ones(len(r), bool))): d.iloc[i, d.columns.get_loc(c)] = v[k]
                k = (r['kind'] == STEPS) & (own < 0) & (-1-own < len(d)); d.iloc[-1-own[k], d.columns.get_loc('depth')] = r['u'][k]/100
        out.append(d)
    if not out: return pd.DataFrame(columns=['bid', 'x', 'y', 'nx', 'ny', 'kind', 'width', 'depth', 'drawn'])
    d = pd.concat(out, ignore_index=True); return d[(d.x > e0-PAD-20) & (d.x < e0+SRC+PAD+20) & (d.y > n0-PAD-20) & (d.y < n0+SRC+PAD+20)].reset_index(drop=True)

def pieces(g, size=40., most=80):
    """Big polygons cut along a grid: looking at a whole tile's sidewalks for every fence takes minutes."""
    out = [p for p in g if shapely.get_num_coordinates(p) <= most]
    for p in g:
        if shapely.get_num_coordinates(p) <= most: continue
        x0, y0, x1, y1 = np.floor_divide(p.bounds, size); x, y = [v.ravel() for v in np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1))]; b = shapely.box(x*size, y*size, (x+1)*size, (y+1)*size); shapely.prepare(p); b = b[shapely.intersects(p, b)]; whole = shapely.contains_properly(p, b); out += [*b[whole], *polygons(shapely.intersection(p, b[~whole]))]
    return out

class Site:
    """The tile's surfaces, buildings, trees and low laser points, once."""
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); s.box = shapely.box(s.e0-PAD, s.n0-PAD, s.e0+SRC+PAD, s.n0+SRC+PAD)
        s.load, _ = vectors(src); s.lots = lots(src, s.load); s.lots = s.lots[s.lots.intersects(s.box)].reset_index(drop=True); way = of(src); water = s.load('osm_water'); water = water[water.geom_type.str.contains('Polygon')]
        s.closed, s.paved, s.boulevard = way.closed, U([way.paved, way.track, way.apron]), way.boulevard; s.lanes = U([way.lanes, way.service]).difference(U(s.lots.geometry)); s.walk = U([way.walk, way.rest])
        s.public = polygons([s.closed, s.paved, s.lanes, way.side, way.path, way.bike, way.gravel, way.trail, way.board, way.plaza, *[l.buffer(h, cap_style='flat') for l, h in way.steps], *water.geometry.values]); s.public = pieces(s.public); s.ptree = shapely.STRtree(s.public)
        s.raised, s.low = way.walk, way.low                          # what stands a kerb's height over the road, and where that kerb drops
        for g in (s.closed, s.walk, s.lanes, s.paved, s.boulevard, s.raised, s.low): shapely.prepare(g)
        s.posts = shapely.STRtree(shapely.points(posts(src)))
        b = footprints(src) if (WORK/'G5'/f'{src}_buildings.parquet').exists() else gpd.GeoDataFrame(dict(bid=[], mine=[]), geometry=[])
        b = b[b.geometry.notna()].drop_duplicates('bid').reset_index(drop=True); s.fp = shapely.make_valid(b.geometry.values) if len(b) else np.zeros(0, object); s.bid = b.bid.to_numpy(); s.btree = shapely.STRtree(s.fp)
        f = WORK/'G5'/f'{src}_buildings.parquet'; i = pd.read_parquet(f, columns=['bid', 'class', 'roof_max', 'ground']).drop_duplicates('bid').set_index('bid').reindex(s.bid) if f.exists() else pd.DataFrame(columns=['class', 'roof_max', 'ground'])
        s.cls = i['class'].fillna('').astype(str).to_numpy(); s.high = np.nan_to_num((i.roof_max-i.ground).to_numpy(float), nan=6.)
        s.doors = doors(src); s.trees = standing(src); s.ttree = shapely.STRtree(shapely.points(s.trees[:, :2])); s.mesh = Ground(src); s.far = height(src)
    def G(s, xy):
        """The drawn ground; just past the tile's edge the bare ground, which is nearly the same."""
        xy = np.asarray(xy, float).reshape(-1, 2); h = s.mesh(xy); out = (xy[:, 0] < s.e0) | (xy[:, 0] > s.e0+SRC) | (xy[:, 1] < s.n0) | (xy[:, 1] > s.n0+SRC)
        if out.any(): h[out] = np.maximum(s.far(xy[out, 0], xy[out, 1]), .45)
        return h
    def mine(s, xy): xy = np.asarray(xy); return (xy[..., 0] >= s.e0) & (xy[..., 0] < s.e0+SRC) & (xy[..., 1] >= s.n0) & (xy[..., 1] < s.n0+SRC)

def posts(src):
    """What stands or lies at the kerb and must keep its place: hydrants, lamps, signs, poles, drains."""
    e, y, n = layer_parts.corner(src); at = lambda x, z: np.c_[x+ORIGIN[0], ORIGIN[1]-z]; out = [np.zeros((0, 2))]
    r, h = layer_parts.read('furniture', src) if (OUT/'furniture/index.json').exists() else ([], {})
    if len(r): out.append(at(e-h['pad']+r['x']*h['scale'][0], n-h['pad']+r['z']*h['scale'][2]))
    r, h = layer_parts.read('covers', src) if (OUT/'covers/index.json').exists() else ([], {})
    if len(r): k = r['kind'] == h['units']['kind'].index('drain'); out.append(at(e+r['x'][k]*h['scale'], n+r['z'][k]*h['scale']))
    f = OUT/'wires'/f'{src}.bin'; h = json.loads((OUT/'wires/index.json').read_text()) if f.exists() else {}; own = h.get('tiles', {}).get(src)
    if own: q = np.frombuffer(f.read_bytes(), '<u2', own['poles']*5, own['vertices']*8).reshape(-1, 5); out.append(at(e-h['pad']+q[:, 0]*h['scale'], n-h['pad']+q[:, 2]*h['scale']))
    return np.concatenate(out)

def low_points(S):
    """Laser returns 0.35 to 4 m above the ground, outside buildings, on or beside a lot: x, y, height."""
    p = scan_read(S.src, PAD); k = (p.classification != 2) & (p.classification != 9); x, y, z = p.x[k], p.y[k], p.z[k]; del p
    h = z-S.far(x, y); k = (h > .35) & (h < 30); x, y, h = x[k], y[k], h[k].astype('f4'); del z
    import rasterio.features as rf; from rasterio.transform import from_origin
    N = SRC+2*PAD; R = 4; T = from_origin(S.e0-PAD, S.n0+SRC+PAD, 1/R, 1/R); built = rf.rasterize(shapely.buffer(S.fp, .3, join_style='mitre'), out_shape=(N*R, N*R), transform=T, dtype='u1') if len(S.fp) else np.zeros((N*R, N*R), 'u1')
    i, j = ((S.n0+SRC+PAD-y)*R).astype(int).clip(0, N*R-1), ((x-S.e0+PAD)*R).astype(int).clip(0, N*R-1); free = built[i, j] == 0
    top = np.zeros((N, N), 'f4'); np.maximum.at(top, (i//R, j//R), np.where(free, h, 0)); return x[free], y[free], h[free], top      # top: highest return in each metre

# ---- lot lines -----------------------------------------------------------------------------------------------------------------------
class Lines:
    """Every lot line once: straight pieces a -> b, unit u, length L, the lot left and right (-1: none), and for those what is there: 'lane', 'street' or 'open'."""
    def __init__(s, S, use):
        g = S.lots.geometry.values; m = shapely.get_parts(shapely.line_merge(shapely.union_all(shapely.boundary(g[use]), grid_size=.05))) if use.any() else np.zeros(0, object); m = shapely.simplify(m, .15)
        c, i = shapely.get_coordinates(m, return_index=True); k = np.flatnonzero(i[1:] == i[:-1]); a, b = c[k], c[k+1]; L = np.hypot(*(b-a).T); k = L > .4; s.a, s.b, s.L = a[k], b[k], L[k]
        s.u = (s.b-s.a)/s.L[:, None]; s.n = np.c_[-s.u[:, 1], s.u[:, 0]]; mid = (s.a+s.b)/2; tree = shapely.STRtree(g); s.side = np.full((len(s.a), 2), -1); s.out = np.full((len(s.a), 2), '', object)
        for q, sg in enumerate((1, -1)):
            p = mid+s.n*sg*.35; j, l = tree.query(shapely.points(p), predicate='intersects'); s.side[j, q] = l
            p = mid+s.n*sg*1.; pt = shapely.points(p); none = s.side[:, q] < 0
            for name, area in (('open', None), ('street', S.closed), ('street', S.walk), ('lane', S.lanes)):
                hit = none if area is None else none & (shapely.dwithin(area, pt, .8)); s.out[hit, q] = name
        s.geom = shapely.linestrings(np.stack([s.a, s.b], 1)) if len(s.a) else np.zeros(0, object); s.of = {}
        for k, (l, r) in enumerate(s.side):
            for o in {l, r}-{-1}: s.of.setdefault(int(o), []).append(k)

def scan_lines(S, W, P):
    """Keep every low return within 1.1 m of a lot line, sorted by line: t along, o across (to the left), h."""
    x, y, h, _ = P; k = h < 3.6; xy = np.c_[x[k], y[k]]; q, l = shapely.STRtree(W.geom).query_nearest(shapely.points(xy), max_distance=1.1, all_matches=False); xy, h = xy[q], h[k][q]
    by = np.argsort(l, kind='stable'); q, l = by, l[by]; d = xy[by]-W.a[l]; W.t, W.o, W.h = (d*W.u[l]).sum(1), (d*W.n[l]).sum(1), h[by]; W.lo = np.searchsorted(l, np.arange(len(W.L)+1))

def seen(W, i, t0, t1):
    """What the scan shows on stretch t0..t1 of line i -> (kind, height, width, offset): 'fence', 'hedge', 'shrubs' (something, but nothing level) or 'none' (open ground).
    What people keep level shows as a height at which most metres have a return, with air above it; a tree's branches or a row of bushes have no such height."""
    a, b = W.lo[i], W.lo[i+1]; t, o, h = W.t[a:b], W.o[a:b], W.h[a:b]; k = (t > t0) & (t < t1); t, o, h = t[k], o[k], h[k]; n = max(int(t1-t0), 1); m = np.minimum(((t-t0)/(t1-t0)*n).astype(int), n-1); has = lambda k: np.bincount(m[k], minlength=n) > 0
    if len(t) < 3 or has(h < 2.3).mean() < .35: return 'none', 0, 0, 0
    best, top = 0., 0.
    for c in np.arange(.45, 2.65, .1):
        v = (has((h > c-.22) & (h < c+.13)) & ~has((h >= c+.13) & (h < c+.7))).mean()
        if v > best+.01: best, top = float(v), float(c)
    if best < .5: return 'shrubs', 0, 0, 0
    k = (h < top+.15) & (h > max(top-.8, .35)); q = o[k]; mid = float(np.median(q)); high = float(np.percentile(h[(h > top-.22) & (h < top+.13)], 70)); thin = (np.abs(q-mid) < .2).mean()
    if thin > .65 and high > .6: return 'fence', high, .1, mid
    return 'hedge', high, float(np.clip(np.percentile(q, 85)-np.percentile(q, 15), .5, 1.2)), mid

# ---- what a record can be ------------------------------------------------------------------------------------------------------------
FENCES = ['board', 'lattice', 'slats', 'picket', 'iron', 'chain', 'rail']                            # panels between posts, a -> b
SLABS = ['walk', 'step', 'drive', 'patio', 'bed']                                                     # flat things, a -> b, w wide; h = tilt across (a step: how far down it reaches, x .02): 128 = level, 128 + 200 x the rise to the right
THINGS = ['pot', 'mailbox', 'number', 'bench', 'cart', 'shed', 'vegbox', 'rack', 'pillar', 'arbour']  # stand at a and look towards b
KINDS = [*FENCES, 'hedge', 'plants', *SLABS, *THINGS, 'wall', 'apron']; K = {k: i for i, k in enumerate(KINDS)}
HEDGES = ['laurel', 'cedar', 'boxwood', 'privet', 'mixed']
PLANTS = ['hydrangea', 'rhododendron', 'boxball', 'lavender', 'grass', 'fern', 'hosta', 'flowers', 'maple', 'heather', 'rose', 'juniper', 'vegetables', 'column', 'groundcover']
PAVING = ['concrete', 'aggregate', 'pavers', 'brick', 'flagstone', 'gravel', 'asphalt', 'soil', 'bark']
HP, PV, HG = ({k: i for i, k in enumerate(l)} for l in (PLANTS, PAVING, HEDGES))
GATE, ENDA, ENDB = 32, 64, 128                                       # bits of `look` over the variant (0-31): a gate; the run stops here, so it needs its own post
PANEL = 2.4
BEDS = [[], ['hydrangea', 'rose', 'hosta', 'fern', 'heather', 'grass', 'juniper'], ['boxball', 'grass', 'fern', 'juniper'], ['hydrangea', 'fern', 'hosta', 'heather'], ['flowers', 'hosta', 'groundcover', 'rose', 'boxball'], ['grass', 'heather', 'flowers', 'lavender', 'groundcover', 'hosta', 'fern', 'boxball', 'flowers'],
    ['boxball', 'groundcover', 'fern'], []]      # what the viewer plants in a bed: `look` = 1 if bark, + 2 x this, + 16 x: 0 mixed, 1 one kind in a row, + 32 for a low edge in front
def bed(L, style, row=0, edge=0): return int(L.mulch == PV['bark'])+2*style+16*row+32*edge
SW, SH = (.25, .12), (.3, .17)                                       # a bush's width and height: first value, step
FRAME, GRID = 16., .02                                               # positions count from 16 m outside the corner of the cell, in steps of 2 cm (12 bits: 82 m)
CELLS = np.dtype([('x', 'u1'), ('z', 'u1'), ('y0', '<u2'), ('y1', '<u2'), ('runs', '<u2'), ('bushes', '<u2')])      # a 50 m cell: which, its heights in cm over -10, bytes of runs, number of bushes

# ---- who lives here ------------------------------------------------------------------------------------------------------------------
SHOPPY = {'commercial', 'retail', 'office', 'industrial', 'hotel', 'school', 'church', 'warehouse', 'hospital', 'civic', 'university', 'supermarket', 'kindergarten', 'public', 'parking', 'service', 'sports_centre'}
COLOURS = dict(board=5, lattice=5, slats=4, picket=4, iron=2, chain=2, rail=3)
def rng_at(p, *salt): return np.random.default_rng([int(round(p[0]*10)), int(round(p[1]*10)), *salt])

class Lot:
    """One lot with a home on it: where its street is, where the house stands on it, and its style."""
    def __init__(s, S, i, main, others): s.i, s.g, s.main, s.others = i, S.lots.geometry.values[i], main, others; s.c = np.array(s.g.centroid.coords[0]); s.key = zlib.crc32(np.round(s.c*10).astype('i8').tobytes())
    def at(s, a, d): return s.o+s.r*a-s.f*d                          # along the front line, metres into the lot
    def deep(s, xy): return (s.o-np.asarray(xy))@s.f
    def along(s, xy): return (np.asarray(xy)-s.o)@s.r

def homes(S):
    """-> which lots hold a house or a block of flats, as {lot: Lot} with .kind."""
    g = S.lots.geometry.values; l, b = S.btree.query(g, predicate='intersects') if len(S.fp) else (np.zeros(0, int),)*2; a = shapely.area(shapely.intersection(g[l], S.fp[b])); full = shapely.area(S.fp)[b]; ok = (a > .5*full) & (a > 8); l, b = l[ok], b[ok]; area = shapely.area(S.fp)
    on = {}
    for i, j in zip(l, b): on.setdefault(int(i), []).append(int(j))
    kinds = S.doors.groupby('bid').kind.agg(set).to_dict(); out = {}; la = shapely.area(g)
    for i, bs in on.items():
        bs.sort(key=lambda j: -area[j]); m = bs[0]; z = S.lots.zone[i]; k = kinds.get(S.bid[m], set()); c = S.cls[m]
        if area[m] < 40 or c in SHOPPY or 'shop' in k or z[:2] in ('C-', 'I-', 'M-', 'IC', 'DD', 'DE', 'HA') or la[i] > 12000: continue
        house = area[m] < 480 and S.high[m] < 13 and la[i] < 3500 and ('home' in k or not k or not z.startswith('RM')) and c not in ('apartments', 'dormitory')
        if not house and not (c in ('apartments', 'residential', 'dormitory', 'terrace', '') and ('main' in k or 'home' in k or z.startswith('RM')) and S.high[m] > 5): continue
        L = Lot(S, i, m, bs[1:]); L.kind = 'house' if house else 'block'; L.zone = z; out[i] = L
    return out

GARDEN = 700                                                         # square metres: a mapped car park up to this size with a house standing in it, or most of its lot under it, is that house's garden
def parking(S, H):
    """Open car parks, the same ones pipeline.cars fills with bays: no lawn, bed or patio there and no fence across. -> S.park; driveways end at them, gates do not open onto them."""
    g = car_parks(S.load)[0]; g = shapely.make_valid(g[shapely.intersects(g, S.box)]); own = [L for L in H.values() if L.kind == 'house']; slip = np.zeros(len(g), bool)
    if len(g) and own:
        for a, most in ((np.array([S.fp[L.main] for L in own], object), .5), (np.array([L.g for L in own], object), .6)): i, j = shapely.STRtree(a).query(g, predicate='intersects'); slip[i[shapely.area(shapely.intersection(g[i], a[j])) > most*shapely.area(a[j])]] = True
        slip &= shapely.area(g) < GARDEN
    p = np.array(polygons(g[~slip]), object); S.park = U([*p]).difference(U([S.fp[j] for j in np.unique(S.btree.query(p, predicate='intersects')[1])])) if len(p) else shapely.Polygon(); shapely.prepare(S.park)
    S.asphalt = pieces(polygons([S.park])); S.ptree = shapely.STRtree([*S.public, *S.asphalt]); return int(slip.sum())

def settle(S, W, L):
    """Finds the street side. False: no street, leave the lot alone."""
    e = [k for k in W.of.get(L.i, []) if 'street' in W.out[k]]; fp = S.fp[L.main]; c = np.array(fp.centroid.coords[0])
    if not e: return False
    outward = lambda k: W.n[k]*(1 if W.side[k, 0] != L.i else -1)
    D = S.doors[(S.doors.bid == S.bid[L.main]) & S.doors.kind.isin(['home', 'main'])] if len(S.doors) else S.doors; L.door = None; cost = {}
    for k in e:                                                       # the street that the door looks at, else the nearest of the short sides
        n = outward(k); mid = (W.a[k]+W.b[k])/2; d = min((((mid-[q.x, q.y])@n)+(30*(1-n@[q.nx, q.ny])) for q in D.itertuples()), default=(mid-c)@n+.3*W.L[k]); cost[k] = d-min(W.L[k], 12)*.2
    k = min(e, key=cost.get); L.f = outward(k); L.r = np.array([L.f[1], -L.f[0]]); L.front = [j for j in e if outward(j)@L.f > .8]; mid = (W.a[k]+W.b[k])/2
    q = min(D.itertuples(), key=lambda q: (not q.drawn, -(L.f@[q.nx, q.ny]).round(1), q.number), default=None) if len(D) else None; L.o = mid
    if q is not None: L.door = q; L.o = mid+L.r*((np.array([q.x, q.y])-mid)@L.r); L.o = L.o+L.f*0
    v = shapely.get_coordinates(fp); d = L.deep(v); a = L.along(v); L.set, L.back, L.a0, L.a1 = d.min(), d.max(), a.min(), a.max()
    v = shapely.get_coordinates(L.g); L.depth = L.deep(v).max(); w = L.along(v); L.wide = np.ptp(w); L.w0, L.w1 = w.min(), w.max()
    return L.set > -2

def style(S, L):
    """What this household would have. Neighbours share habits: half of the dice are thrown once a block."""
    r = L.rng = rng_at(L.c, 1); b = rng_at(L.c//130, 2); y = S.lots.year[L.i]; v = S.lots.value[L.i]; y = y if np.isfinite(y) and y > 1880 else b.choice([1925, 1950, 1975, 1995]); v = v if np.isfinite(v) and v > 0 else 4500.
    L.new, L.old, L.mid = y >= 2000, y < 1946, 1946 <= y < 1990; L.grand = L.wide > 17.5 and L.g.area > 750; L.special = 1963 <= y <= 1988 and 9 < L.wide < 12.5 and L.back-L.set > 11; L.rich = L.grand or v > 7500
    pick = lambda **p: str(r.choice(list(p), p=np.array(list(p.values()), float)/sum(p.values()))); same, own = r.random() < .55, r.random(); mine = b.random() if same else own      # same: do as the block does
    def front(**p): v = np.cumsum(list(p.values()), dtype=float); return list(p)[int(min(np.searchsorted(v, mine*v[-1], 'right'), len(p)-1))]
    L.tidy = .5*b.random()+.5*r.random(); L.lush = np.clip(.55*r.random()+.45*b.random()+.15*L.old+.1*L.rich, 0, 1)
    if L.kind == 'block': L.fronts, L.fence = front(none=6, wall=1.5, hedge=1.5, iron=.6), pick(board=5, chain=2, slats=1)
    elif L.grand: L.fronts, L.fence = front(none=5, hedge=2, wall=1.6, pillars=.9, iron=.7), pick(board=4, lattice=2, slats=1)
    elif L.new: L.fronts, L.fence = front(none=5.2, hedge=1, wall=1.4, iron=1.3, slats=.7, pillars=.5), pick(board=3, lattice=2, slats=2.5)
    elif L.special: L.fronts, L.fence = front(none=5, wall=1.2, iron=1.4, chain=1, hedge=.5, picket=.2), pick(board=3, chain=2.5, lattice=1)
    elif L.old: L.fronts, L.fence = front(none=4.2, hedge=1, wall=1, picket=1.6, board=.4, rail=.5, iron=.6, chain=.3*(not L.rich)), pick(board=5, lattice=3, chain=.6)
    else: L.fronts, L.fence = front(none=4.8, hedge=1, wall=1, picket=.8, rail=.5, iron=.6, chain=.6), pick(board=5, lattice=1.5, chain=1.2)
    L.paint = {k: int(r.integers(n)) for k, n in COLOURS.items()}; L.hedge = HG[pick(laurel=2+2*L.grand, cedar=2.5+L.grand, boxwood=1.5+2*L.new, privet=1.5+L.old, mixed=1+L.old)]
    L.path = PV[pick(concrete=6, aggregate=2.5*(not L.old)+1.5*L.special, pavers=1+3*L.new+L.grand, brick=.4+.8*L.old, flagstone=.3+.6*L.lush) if L.kind == 'house' else pick(concrete=5, aggregate=2, pavers=1.5)]
    L.yard = PV[pick(concrete=5, asphalt=1.5, gravel=1+L.old, pavers=.5+2*L.new+L.grand)]; L.mulch = PV[pick(soil=3, bark=2)]
    L.pathw = float(r.uniform(1., 1.35) if L.kind == 'house' else r.uniform(1.6, 2.3))+.3*L.grand

# ---- what lies on the ground ---------------------------------------------------------------------------------------------------------
class Yard:
    """Collects the tile's things: `runs` = (kind, a, b, w, h, look, seed, lot, gap): straight, w wide, may be cut where something is in the way; `gap` = room it wants beside it."""
    def __init__(s, S): s.S = S; s.runs, s.solid, s.hard, s.keep = [], [], [], []; s.none = dict(walk=0, drive=0)      # keep: ground that must stay open (gates, doors)
    def add(s, kind, a, b, w=0., h=0., look=0, lot=None, gap=0., seed=None): s.runs.append((kind, np.asarray(a, float), np.asarray(b, float), w, h, look, (lot.key*31+len(s.runs)*7) % 251 if seed is None else seed, lot.i if lot else -1, gap))
    def lay(s, kind, line, w, mat, lot, steps=True): s.hard.append((kind, np.asarray(line, float), w, mat, lot, steps)); s.keep.append(strip(line, w/2))
def strip(line, half): return shapely.LineString(line).buffer(half, cap_style='flat', join_style='mitre')
def hits(tree, g, dist=0.): return tree.query(g, predicate='dwithin', distance=dist) if dist else tree.query(g, predicate='intersects')
def clear(S, g, walls=True, gap=0.):
    return not (walls and len(hits(S.btree, g, gap))) and not len(hits(S.ttree, g, .35))

def kerb(S, end, f, most=9.):
    """From the lot line over the grass to the sidewalk, or to the road's edge where the street has none; None if neither is near."""
    t = np.arange(.05, most, .1); p = shapely.points(end+f*t[:, None]); on, road = shapely.dwithin(S.paved, p, .02), shapely.dwithin(S.closed, p, .02); i = int((on | road).argmax()); return end+f*(t[i]+(.05 if on[i] else -.06)) if on[i] or road[i] else None
def front_walk(S, Y, L):
    """From the foot of the porch steps to the sidewalk."""
    q = L.door; L.gate = L.walk = None
    if q is None or q.nx*L.f[0]+q.ny*L.f[1] < -.3: return
    n = np.array([q.nx, q.ny]); foot = np.array([q.x, q.y])+n*(q.depth+(.02 if q.depth else .0)); w = min(L.pathw, max(1., q.width+.3)) if L.kind == 'house' else L.pathw
    ends = min(L.deep(foot), 60.)
    if ends < .3: return
    turn = [] if n@L.f > .75 else [foot+n*(w/2+.15)]; start = turn[0] if turn else foot
    for off in (0, .7, -.7, 1.3, -1.3, 2.1, -2.1):
        a = L.along(start)+off; end = L.at(a, -.02)
        if not L.w0+.6 < a < L.w1-.6: continue
        if off: line = [foot, *turn, start+L.f*.7, L.at(a, L.deep(start)-.7-abs(off)), end] if L.deep(start) > 1.5+abs(off) else None
        else: line = [foot, *turn, end]
        if line is None: continue
        if not shapely.dwithin(S.paved, shapely.Point(end), .05) and (k := kerb(S, end, L.f)) is not None: line[-1] = k
        body = strip([line[0]+(n*.12), *line[1:]], w/2)
        if clear(S, body) and (L.g.buffer(.3).contains(body.buffer(-.1)) or line[-1] is not end and L.g.buffer(9.2).contains(body.buffer(-.1))):
            front = min(L.front, key=lambda k: shapely.Point(end).distance(Y.W.geom[k])); near = shapely.Point(end)
            if not (shapely.dwithin(S.walk, near, 1.) or shapely.dwithin(S.closed, near, 1.5) or line[-1] is not end) or shapely.intersects(S.closed, shapely.line_interpolate_point(shapely.LineString([*line[:-1], end]), np.linspace(0, .9, 12), normalized=True)).any(): return      # nor over a road to get there
            Y.lay('walk', line, w, L.path, L); L.gate = (a, w); L.walk = line; return
    Y.none['walk'] += 1

APRON = .45                                                          # metres from the kerb to where a crossing meets the gutter
def crossing(S, Y, L, p, f, w):
    """Where a driveway that ends at p, looking along f, comes to the street: over the grass strip beyond the sidewalk, then an apron down from the kerb. Nothing where the kerb drops anyway or something stands in the way."""
    t = np.arange(-.3, 9., .1); q = shapely.points(p+f*t[:, None]); road = shapely.intersects(S.closed, q)
    if not road.any() or road[0] or shapely.intersects(S.lanes, q[:road.argmax()+1]).any(): return
    end = t[road.argmax()]; r = np.array([f[1], -f[0]]); fine = np.arange(end-1.6, end+1.6, .04); side = []
    for o in (-w/2, 0, w/2):
        on = shapely.intersects(S.closed, shapely.points(p+r*o+f*fine[:, None]))
        if on.all() or not on.any(): return
        side.append(p+r*o+f*fine[on.argmax()])
    a, m, b = side; u = (b-a)/np.hypot(*(b-a)); n = np.array([-u[1], u[0]]); n = n if n@f > 0 else -n; mid = (a+b)/2; line = shapely.LineString([a, b]); wide = np.hypot(*(b-a))
    if n@f < .9 or abs((m-mid)@n) > .08 or shapely.dwithin(S.low, line, 1.2) or not shapely.dwithin(S.raised, shapely.points([a-n*.12, mid-n*.12, b-n*.12]), .05).all(): return      # a slanted or tight kerb, a dropped one, none
    mid = mid+n*min((m-mid)@n, 0); drop = np.diff(S.G([mid+n*APRON, mid]))[0]+.13
    if not .05 < drop < .26: return                                  # the ground itself steps here
    apron = strip([mid, mid+n*APRON], wide/2+.35); on = shapely.intersects(S.boulevard, q) & (t > -.05) & (t < end); beyond = None
    if on.any() and end > .5: beyond = strip([p+f*max(t[on.argmax()]-.05, 0), p+f*(end-.05)], w/2)
    ground = apron if beyond is None else U([apron, beyond])
    if len(hits(S.posts, ground, .3)) or len(hits(S.ttree, ground, .4)): return
    if beyond is not None: Y.lay('walk', [p+f*max(t[on.argmax()]-.05, 0), p+f*(end-.05)], w, L.yard, L, False)
    Y.aprons.append((mid, n, wide, L))

def drives(S, Y, L):
    """Garage doors to the lane or street; where there is no garage, often a place to park beside the lane."""
    r = L.rng; ids = [S.bid[b] for b in (L.main, *L.others)]; L.open = []; D = S.doors[S.doors.bid.isin(ids) & S.doors.kind.eq('garage')]; lanes = [k for k in Y.W.of[L.i] if 'lane' in Y.W.out[k]]; L.lanes = lanes
    for q in D.itertuples():
        n = np.array([q.nx, q.ny]); p = np.array([q.x, q.y]); ray = shapely.LineString([p+n*.05, p+n*30]); w = q.width+.5
        d = min((shapely.Point(p).distance(shapely.intersection(S.ptree.geometries[k], ray)) for k in S.ptree.query(ray, predicate='intersects')), default=99)
        L.open.append((p+n*min(d, 30), w+.2))
        if d < .15 or d > 28: continue
        body = strip([p+n*.15, p+n*(d-.03)], w/2)
        if clear(S, body):
            Y.lay('drive', [p, p+n*d], w, L.yard, L, False)
            if n@L.f > .7: crossing(S, Y, L, p+n*d, n, w)
        else: Y.none['drive'] += 1
    if not len(D) and lanes and L.kind == 'house' and r.random() < .55:
        k = max(lanes, key=lambda k: Y.W.L[k]); a, b, u = Y.W.a[k], Y.W.b[k], Y.W.u[k]; n = Y.W.n[k]*(1 if Y.W.side[k, 0] == L.i else -1); w = 5.4 if Y.W.L[k] > 9 and r.random() < .6 else 2.9
        for m in ((a+u*(w/2+.5)), (b-u*(w/2+.5))) if r.random() < .5 else ((b-u*(w/2+.5)), (a+u*(w/2+.5))):
            line = [m+n*5.5, m]; body = strip(line, w/2)
            if Y.W.L[k] > w+1 and L.g.buffer(.1).contains(body) and clear(S, body, gap=.3): Y.lay('drive', line, w, L.yard, L, False); L.open.append((m, w+.2)); L.pad = True; break
    if len(D) or lanes or L.kind != 'house' or r.random() > .88: return
    # no lane and no garage door on record (it is part of the house in most suburbs): a driveway from the road to the front of the house, on the side away from the door
    w = 5.4 if L.wide > 15 and r.random() < .6 else 3.; door = L.along([L.door.x, L.door.y]) if L.door is not None else (L.a0+L.a1)/2; spots = sorted([L.a0+w/2+.3, L.a1-w/2-.3, L.w0+w/2+.7, L.w1-w/2-.7], key=lambda a: -abs(a-door))
    for w in (w, 3.) if w > 3 else (w,):
        for a in spots:
            if not L.w0+w/2+.3 < a < L.w1-w/2-.3 or L.gate and abs(a-L.gate[0]) < w/2+L.gate[1]/2+.3: continue
            end = L.at(a, -.02); k = end if shapely.dwithin(S.paved, shapely.Point(end), .05) else kerb(S, end, L.f)
            if k is None: continue
            wall = [shapely.distance(shapely.Point(end), shapely.intersection(S.fp[j], v)) for v in (strip([end, L.at(a, L.set+9)], w/2-.05),) for j in hits(S.btree, v)]; deep = min([*wall, L.set+6])-.05; line = [L.at(a, deep), k]; body = strip(line, w/2)
            if deep > 4.8 and shapely.area(shapely.intersection(S.closed, body)) < .15*w and clear(S, body.buffer(-.06, join_style='mitre')) and not len(hits(S.posts, body, .15)) and L.g.buffer(9.2).contains(body.buffer(-.1)) and not (L.walk is not None and body.intersects(shapely.LineString(L.walk))): Y.lay('drive', line, w, L.yard, L, False); L.open.append((end, w+.2)); crossing(S, Y, L, k, L.f, w); return
    Y.none['drive'] += 1

def patio(S, Y, L):
    r = L.rng; L.patio = None
    if L.kind != 'house' or r.random() > .5 or L.depth-L.back < 6: return
    a0, a1 = L.a0+.4, L.a1-.4; w = min(a1-a0, r.uniform(3, 6)); d = r.uniform(2.6, 4); a = r.uniform(a0+w/2, a1-w/2) if a1-a0 > w else (a0+a1)/2; line = [L.at(a, L.back+.1), L.at(a, L.back+.1+d)]; body = strip([line[0]-L.f*.2, line[1]], w/2)
    if clear(S, body) and L.g.contains(body) and not S.park.intersects(body) and not any(body.intersects(k) for k in Y.keep[-4:]): Y.lay('patio', line, w, PV[['concrete', 'pavers', 'flagstone', 'aggregate'][r.integers(4)]], L, False)

# ---- along the lot lines -------------------------------------------------------------------------------------------------------------
def choose(L, zone, got):
    """(kind, height, width) for a stretch: what the scan saw, else this household's habit. zone: front, side (front yard, between neighbours), flank (a side street), back, lane."""
    r = L.rng; what, high, wide, _ = got; low = zone in ('front', 'side'); tall = r.uniform(1.65, 1.9)
    if what == 'hedge': return 'hedge', float(np.clip(high, .45, 2.4 if low else 2.8)), wide
    if what == 'fence':
        if high > 1.35: return (L.fence if L.fence != 'chain' or not low else 'board'), float(np.clip(high+.05, 1.4, 2.1)), 0
        return (L.fronts if L.fronts in ('picket', 'iron', 'chain', 'rail', 'slats') else 'picket' if L.old else 'iron' if L.new or L.special else 'rail'), float(np.clip(high+.05, .8, 1.35)), 0
    if low:                                                          # a higher hedge or boards would have been seen
        if L.fronts in ('none', 'board') or zone == 'side' and (r.random() < .5 or L.fronts == 'wall'): return None
        if L.fronts == 'hedge': return 'hedge', float(r.uniform(.4, .55) if what == 'none' else r.uniform(.5, .85)), float(r.uniform(.4, .6))
        if L.fronts == 'wall': return 'wall', float(r.uniform(.28, .55)), float(r.uniform(.25, .35))
        if L.fronts == 'pillars': return 'iron', 1.15, 0
        return L.fronts, dict(picket=.98, iron=1.12, chain=1.1, rail=.95, slats=1.05)[L.fronts]+float(r.uniform(-.08, .08)), 0
    if what == 'none':                                               # open ground in full view: at most a wire fence, which a laser hardly sees
        return ('chain', 1.2 if zone != 'lane' else 1.5, 0) if L.fence == 'chain' or r.random() < .3 else None
    if zone == 'flank' and r.random() < .3: return 'hedge', float(r.uniform(1.4, 2)), .8
    return L.fence, (1.35 if L.fence == 'chain' else tall), 0

def edges(S, Y, W, H):
    """One fence or hedge a line, however many lots share it."""
    seen_at = []; back = {}
    for i in range(len(W.L)):
        ls = [H.get(int(j)) for j in W.side[i]]; own = [l for l in ls if l is not None]
        if not own or W.L[i] < .6: continue
        a, u, Ln = W.a[i], W.u[i], W.L[i]; out = W.out[i, 0] or W.out[i, 1]; both = len(own) == 2; L = min(own, key=lambda l: l.key); nb = own[0] if own[-1] is L else own[-1]
        cuts = {0., Ln}
        for l in own:
            d0, dd = l.deep(a), -(u@l.f)
            if abs(dd) > .3:
                t = (l.set+.5-d0)/dd
                if .8 < t < Ln-.8: cuts.add(float(t))
        cuts = sorted(cuts); cuts = [cuts[0]]+[c for p, c in zip(cuts, cuts[1:]) if c-p > .1]
        for t0, t1 in zip(cuts, cuts[1:]):
            m = a+u*(t0+t1)/2; before = [l.deep(m) < l.set+.5 for l in own]; got = seen(W, i, t0, t1); inset = np.zeros(2)
            if out:
                n = W.n[i]*(-1 if W.side[i, 0] == L.i else 1); outward = n          # n points away from the lot
                if out == 'street': zone = 'front' if outward@L.f > .7 or before[0] else 'flank'
                else: zone = 'lane' if out == 'lane' else 'back'
                if L.kind == 'block' and zone != 'front': zone = 'lane'
            else: zone = 'side' if all(before) or (any(before) and not both) else 'back'
            if len(Y.map.geometries) and len(Y.map.query(shapely.LineString([a+u*t0, a+u*t1]), predicate='dwithin', distance=1.1)):      # what mapped() has stays its own
                q = np.linspace(t0, t1, max(3, int((t1-t0)*2)+1)); free = np.ones(len(q), bool); free[Y.map.query(shapely.points(a+u*q[:, None]), predicate='dwithin', distance=1.1)[0]] = False; k = max(np.split(np.arange(len(q)), np.flatnonzero(np.diff(free))+1), key=lambda k: len(k)*free[k[0]])
                if not free[k[0]] or q[k[-1]]-q[k[0]] < 1.2: continue
                t0, t1 = q[k[0]], q[k[-1]]
            c = choose(L, zone, got)
            if zone == 'side' and got[0] not in ('hedge', 'fence') and both and L.fronts == 'none' and nb.fronts not in ('none', 'hedge', 'wall'): c = choose(nb, zone, got)
            if L.kind == 'block' and zone in ('front', 'side') and c and c[0] in ('picket', 'rail', 'chain'): c = ('hedge', .7, .6)
            if c is None: continue
            kind, h, w = c; who = nb if kind == nb.fronts and kind != L.fronts else L
            if out: inset = -outward*(w/2+.08 if kind in ('hedge', 'wall') else .12)
            elif kind == 'hedge' and abs(got[3]) > .2: inset = W.n[i]*np.clip(got[3], -.5, .5)
            p, q = a+u*t0+inset, a+u*t1+inset; look = who.hedge if kind == 'hedge' else int(who.key % 3) if kind == 'wall' else who.paint.get(kind, 0)
            if kind == 'hedge' and h > 1.5 and look == HG['boxwood']: look = HG['cedar']
            if kind == 'hedge' and h < .7 and look != HG['privet']: look = HG['boxwood']
            if got[0] in ('hedge', 'fence'): seen_at.append(strip([a+u*t0+W.n[i]*got[3], a+u*t1+W.n[i]*got[3]], max(got[2]/2+.15, .4)))
            Y.add(kind, p, q, w, h, look, who); back.setdefault(L.i, []).append((zone, kind, h, look))
            if out == 'street' and zone == 'front' and L.gate and i in L.front and kind not in ('hedge', 'wall'):          # a gate where the walk goes through
                g = L.at(L.gate[0], 0)+inset; half = L.gate[1]/2+.08
                if abs((g-a)@u-(t0+t1)/2) < (t1-t0)/2-half and shapely.Point(g).distance(W.geom[i]) < .4:
                    if L.rng.random() < .7: Y.add(kind, g-u*half, g+u*half, 0, h, look | GATE | ENDA | ENDB, L, gap=-1)
                    if L.fronts == 'pillars':
                        for sg in (-1, 1): Y.add('pillar', g+u*sg*(half+.22), g+u*sg*(half+.22)+outward*.4, .4, 1.45, int(L.key % 3), L)
            elif out == 'street' and zone == 'front' and L.gate and i in L.front and L.grand and L.rng.random() < .5:
                g = L.at(L.gate[0], 0)+inset
                if shapely.Point(g).distance(W.geom[i]) < w+.4:
                    for sg in (-1, 1): Y.add('pillar', g+u*sg*(L.gate[1]/2+.35), g+u*sg*(L.gate[1]/2+.35)+outward*.4, .45, 1.5, int(L.key % 3), L)
            if zone == 'lane' and kind != 'hedge' and t1-t0 > 3.5 and L.kind == 'house' and L.i not in Y.lanegate and not getattr(L, 'pad', False):      # who parks in the open there walks in over the pad
                for t in L.rng.uniform(t0+1, t1-1, 5):               # a gate to the lane, clear of the garage and the parking place
                    g = a+u*t+inset
                    if all(np.hypot(*(g-o)) > ow/2+.9 for o, ow in L.open) and clear(S, shapely.Point(g), gap=.8): Y.add(kind, g-u*.5, g+u*.5, 0, h, look | GATE | ENDA | ENDB, L, gap=-1); Y.lanegate[L.i] = g; Y.keep.append(shapely.Point(g).buffer(.49)); break
    return seen_at

TYPES = dict(chain_link='chain', wire='chain', wire_mesh='chain', wood='board', wood_panel='board', panel='board', split_rail='rail', pole='rail', post_and_rail='rail', railing='iron', metal='iron', bars='iron', metal_bars='iron', picket='picket')
TWICE = 1.1                                                          # metres: two mapped fences closer than this and side by side are one
def mapped(S, Y, P, H):
    """Fences, hedges and garden walls that are on the map (OpenStreetMap; the parks and roads of the District of North Vancouver): they come before anything that is guessed."""
    m = S.load('osm_infrastructure'); m = m[m['class'].isin(['fence', 'hedge', 'wall'])]; rows = []; decks = shapely.union_all([d for *_, D in places(S.src) for d in D]).buffer(2); x, y, h, _ = P; low = h < 3.3; tree = shapely.STRtree(shapely.points(x[low], y[low])); h = h[low]; homes = U([l.g for l in H.values()]) if H else None
    for q in m.itertuples():
        g = q.geometry; tags = json.loads(q.source_tags or '{}') if isinstance(q.source_tags, str) else {}
        if g.geom_type.endswith('Polygon'):                          # an outline; a hedge drawn as an area runs along its middle
            if q[3] == 'wall': continue
            b = shapely.get_coordinates(shapely.oriented_envelope(g))[:4]; e = np.hypot(*(np.roll(b, -1, 0)-b).T); k = int(e.argmin()); g = shapely.LineString([(b[k]+b[(k+1) % 4])/2, (b[(k+2) % 4]+b[(k+3) % 4])/2]) if q[3] == 'hedge' else shapely.boundary(g)
            if q[3] == 'hedge' and e.min() > 3: continue
        rows.append((q[3], g, tags.get('fence_type') or tags.get('material') or '', pd.to_numeric(str(tags.get('height', '')).replace('m', ''), errors='coerce'), 'sport' in tags or tags.get('leisure') == 'pitch'))
    if (WORK/'vec/dnv_fences.parquet').exists(): rows += [('fence', g, 'chain_link', np.nan, False) for g in S.load('dnv_fences').geometry.values]
    f = WORK/'H1'/f'{S.src}_walls.parquet'; walls = shapely.STRtree(gpd.read_parquet(f).geometry.values if f.exists() else np.zeros(0, object)); out = []
    rows.sort(key=lambda r: (np.isnan(r[3]), not r[2], -r[1].length)); segs = []      # the one with a height, a type, the longer one first
    for kind, g, sort, high, sport in rows:
        for l in shapely.get_parts(shapely.line_merge(g) if g.geom_type.startswith('Multi') else g):
            l = shapely.simplify(shapely.intersection(l, S.box).difference(decks), .25)          # what the map has on top of an underpass would stand on the street below
            for l in shapely.get_parts(l):
                if l.geom_type != 'LineString' or l.length < 1 or kind == 'wall' and len(walls.query(l, predicate='dwithin', distance=.8)): continue
                q = h[tree.query(l, predicate='dwithin', distance=.45)]; scan = float(np.percentile(q, 80)) if len(q) > l.length*.8 else np.nan; r = rng_at(l.coords[0], 5); yard = homes is not None and l.distance(homes) < 1.2 and not sport
                k = {'hedge': 'hedge', 'wall': 'wall'}.get(kind) or TYPES.get(sort, 'board' if yard else 'chain'); usual, lo, hi = dict(hedge=(1.3, .5, 2.8), wall=(.7, .3, 1.8), chain=(3. if sport else 1.4, 1., 3.6), board=(1.75, .9, 2.2), rail=(1.05, .9, 1.3), iron=(1.2, .9, 1.9), picket=(1., .8, 1.2))[k]
                v = float(np.clip(next((v for v in (high, scan, usual) if np.isfinite(v)), usual), lo, hi)); c = np.array(l.coords); look = int(r.integers(COLOURS.get(k, 4 if k == 'hedge' else 3)))
                segs += [(kind, k, shapely.LineString([a, b]), v, look, int(r.integers(256))) for a, b in zip(c, c[1:]) if np.hypot(*(b-a)) > .01]
                out.append(l)
    # the maps have many a fence twice, exactly or a little beside itself: what runs along one that came before goes
    left = np.array([q[2] for q in segs], object); u = np.array([np.subtract(l.coords[1], l.coords[0])/l.length for l in left]).reshape(-1, 2); sort = np.array([q[0] for q in segs]); j, i = shapely.STRtree(left).query(left, predicate='dwithin', distance=TWICE); k = (i < j) & (sort[i] == sort[j]) & (np.abs((u[i]*u[j]).sum(1)) > .95); i, j = i[k], j[k]
    for n in np.unique(j): left[n] = shapely.difference(left[n], U(shapely.buffer(left[i[j == n]], TWICE, cap_style='flat')))
    for (_, k, whole, v, look, seed), l in zip(segs, left):
        for p in shapely.get_parts(l):
            if p.length > (.5 if l is not whole else 0): Y.add(k, np.array(p.coords[0]), np.array(p.coords[-1]), {'hedge': .8, 'wall': .3}.get(k, 0), v, look, None, seed=seed)
    Y.map = shapely.STRtree(out); return [l.buffer(.6, cap_style='flat') for l in out]

SMALL, TALL = ['boxball', 'heather', 'juniper', 'fern', 'hosta', 'groundcover', 'grass', 'boxball'], ['rhododendron', 'rhododendron', 'hydrangea', 'juniper', 'rose']
def planted(S, Y, P):
    """The planting beds of the university, which are mapped: bushes as high as the scan shows them, two or three sorts a bed."""
    if not (WORK/'vec/ubc_soft.parquet').exists(): return
    g = S.load('ubc_soft'); g = np.array(polygons(shapely.intersection(g[g.kind.isin(['PlantingBed', 'OSPlantingBed', 'Garden'])].geometry.values, S.box)), object); g = g[shapely.area(g) > 1] if len(g) else g; Y.beds = polygons(shapely.difference(g, S.park)) if len(g) else []
    if not len(g): return
    d = max(.88, (shapely.area(g).sum()/22000)**.5); x, y = np.meshgrid(np.arange(S.box.bounds[0], S.box.bounds[2], d), np.arange(S.box.bounds[1], S.box.bounds[3], d)); r = np.random.default_rng(int(S.e0+S.n0)); p = np.c_[x.ravel(), y.ravel()]+r.uniform(-.35, .35, (x.size, 2))*d
    i, j = shapely.STRtree(shapely.buffer(g, -.3)).query(shapely.points(p), predicate='within'); p = p[i]; top = P[3]; h = top[(S.n0+SRC+PAD-p[:, 1]).astype(int).clip(0, len(top)-1), (p[:, 0]-S.e0+PAD).astype(int).clip(0, len(top)-1)]
    for q, b, t in zip(p, j, h):
        c = rng_at(g[b].centroid.coords[0], 6); mix = [c.choice(SMALL, 2), c.choice(TALL, 2)]; tall = .9 < t < 3.; k = str(mix[int(tall)][int(r.random() < .35)]); v = float(np.clip(t, .9, 2.4)) if tall else float(np.clip(t, .35, .8)) if .3 < t < .9 else float(r.uniform(.35, .65)); Y.add('plants', q, q, float(np.clip(v*r.uniform(.8, 1.1), d*r.uniform(.85, 1.15), 2.)), v, HP[k], None, seed=int(r.integers(256)))

def side_gates(S, Y, L):
    """Between the front corner of the house and the fence: a short piece of fence with a gate."""
    if L.kind != 'house' or L.fence == 'chain': return
    for a, sg in ((L.a0, -1), (L.a1, 1)):
        if L.rng.random() > .5: continue
        d = L.set+L.rng.uniform(.7, 1.6); ray = shapely.LineString([L.at(a-sg*1.5, d), L.at(a+sg*6, d)]); wall = shapely.intersection(S.fp[L.main], ray); lot = shapely.intersection(L.g, ray)
        if wall.is_empty or lot.is_empty: continue
        x0 = max(sg*L.along(shapely.get_coordinates(wall))); x1 = max(sg*L.along(shapely.get_coordinates(lot))); w = x1-x0
        if not .85 < w < 3.2: continue
        p, q = L.at(sg*(x0+.03), d), L.at(sg*(x1-.04), d); g = shapely.LineString([p, q])
        if any(len(hits(t, g)) for t in (S.ptree, S.btree)) or len(hits(S.ttree, g, .4)) or any(g.intersects(k) for k in Y.keep[-6:]): continue
        look = L.paint.get(L.fence, 0); m = p+(q-p)*min(1., 1.05/w); Y.add(L.fence, p, m, 0, 1.75, look | GATE | ENDA | ENDB, L, gap=-1)
        if w > 1.3: Y.add(L.fence, m, q, 0, 1.75, look | ENDB, L, gap=-1)

def rear_path(S, Y, L):
    """From the lane gate to the back of the house, on about half the lots that have one."""
    g = Y.lanegate.get(L.i)
    if g is None or L.rng.random() > .55: return
    d = L.deep(g)-.3; a = L.along(g); wall = shapely.intersection(S.fp[L.main], shapely.LineString([L.at(a, 0), L.at(a, d)]))
    line = [L.at(a, d), L.at(a, max(L.deep(shapely.get_coordinates(wall)))+.05)] if not wall.is_empty else None
    if line and np.hypot(*(line[1]-line[0])) > 2 and clear(S, strip(line, .3), gap=.05) and not any(strip(line, .4).intersects(k) for k in Y.keep if k.distance(shapely.Point(L.c)) < 30): Y.lay('walk', line, .75, L.path, L)

# ---- what grows ----------------------------------------------------------------------------------------------------------------------
def shrubs(S, H, P, seen_at):
    """Bushes the scan sees on the lots, away from its fences and hedges -> x, y, radius, height, lot; also blobs that are parked cars, which are left out."""
    x, y, h, top = P; N = top.shape[0]; k = (h < 3.4) & (h > .38); x, y, h = x[k], y[k], h[k]; j, i = ((x-S.e0+PAD)*2).astype(int).clip(0, 2*N-1), ((S.n0+SRC+PAD-y)*2).astype(int).clip(0, 2*N-1)
    k = top[i//2, j//2] < 3.6; x, y, h, i, j = x[k], y[k], h[k], i[k], j[k]; import rasterio.features as rf; from rasterio.transform import from_origin
    T = from_origin(S.e0-PAD, S.n0+SRC+PAD, .5, .5); M = np.zeros((2*N, 2*N), 'u1')
    if H: M = rf.rasterize([(l.g, 1) for l in H.values()], out_shape=M.shape, transform=T, dtype='u1')
    if seen_at: M[rf.rasterize(seen_at, out_shape=M.shape, transform=T, dtype='u1') > 0] = 0
    k = M[i, j] > 0; x, y, h, i, j = x[k], y[k], h[k], i[k], j[k]; c = i*2*N+j; n = np.bincount(c, minlength=4*N*N).reshape(2*N, 2*N); hi = np.zeros(4*N*N, 'f4'); np.maximum.at(hi, c, h); hi = hi.reshape(2*N, 2*N)
    occ = (n >= 2) | ((n == 1) & (ndimage.uniform_filter(n.astype('f4'), 3)*9 >= 3)); lab, m = ndimage.label(occ)
    if not m: return np.zeros((0, 5))
    ids = np.arange(m+1); cells = np.bincount(lab.ravel(), minlength=m+1); mean = ndimage.mean(hi, lab, ids); sd = ndimage.standard_deviation(hi, lab, ids)
    car = (cells >= 16) & (cells <= 60) & (mean > 1.2) & (mean < 2.1) & (sd < .33); r, q = np.nonzero(occ); l = lab[r, q]; ok = ~car[l]; r, q, l = r[ok], q[ok], l[ok]
    big = cells[l] > 9; key = np.unique(np.c_[l, np.where(big, r//4, 0), np.where(big, q//4, 0)], axis=0, return_inverse=True)[1].ravel(); w = n[r, q]; m = key.max()+1; W_ = np.bincount(key, w, m)
    cx = S.e0-PAD+np.bincount(key, w*(q+.5), m)/W_/2; cy = S.n0+SRC+PAD-np.bincount(key, w*(r+.5), m)/W_/2; ar = np.bincount(key, minlength=m)*.25; ht = np.bincount(key, hi[r, q], m)/np.bincount(key, minlength=m)
    k = (ar >= .5) | (W_ >= 3); cx, cy, ar, ht = cx[k], cy[k], ar[k], ht[k]; pt = shapely.points(cx, cy)
    if len(S.trees):                                                 # what is already drawn as a tree
        d = S.ttree.query_nearest(pt, max_distance=1.3, all_matches=False)[0]; k = np.ones(len(cx), bool); k[d] = False; cx, cy, ar, ht, pt = cx[k], cy[k], ar[k], ht[k], pt[k]
    ks = list(H); q, t = shapely.STRtree([H[i].g for i in ks]).query(pt, predicate='intersects'); lot = np.full(len(cx), -1); lot[q] = np.array(ks)[t]; k = lot >= 0
    return np.c_[cx, cy, np.clip(np.sqrt(ar/np.pi)*1.1, .28, .95), ht*1.05, lot][k]

def species(L, r, h, rad):
    """What a bush of this size probably is."""
    if h > 1.9 and rad < .55 and r.random() < .22: return 'column'
    p = dict(rhododendron=4, maple=1.6*(rad > .6), hydrangea=1.2, juniper=.4) if h > 1.65 else dict(hydrangea=3, rhododendron=3, rose=1.4, grass=1.2, boxball=.5, juniper=.6) if h > .85 else \
        dict(boxball=1.5+2*L.new, lavender=.6, hosta=1.2, fern=1.2, heather=1, grass=1.2, hydrangea=1.2, rose=.8, juniper=1.2)
    p = {k: v for k, v in p.items() if v > 0}; v = np.array(list(p.values())); return list(p)[int(r.choice(len(p), p=v/v.sum()))]

def garden(S, Y, L, real):
    """Beds under the windows, along the walk and behind the front line; the bushes the scan shows, those one sees best first."""
    r = L.rng; real = sorted(real, key=lambda q: -q[2]*q[3]*(2 if L.deep(q[:2]) < L.set+2 else 1))[:16]
    for x, y, rad, h, _ in real: k = species(L, r, h, rad); rad = max(rad, h*.36) if k != 'column' else min(rad, h*.24); Y.add('plants', (x, y), (x, y), 2*rad, h, HP[k], L, seed=int(r.integers(256)))
    if L.kind == 'house' and L.set > 4.5 and L.lush > .4 and r.random() < .22 and not any(q[3] > 1.6 and L.deep(q[:2]) < L.set for q in real):      # a Japanese maple on the lawn
        x0, x1 = (L.w0+1.5, L.gate[0]-1.6) if L.gate and L.gate[0]-L.w0 > L.w1-L.gate[0] else ((L.gate[0]+1.6 if L.gate else L.w0+1.5), L.w1-1.5)
        if x1-x0 > .5: h = float(r.uniform(1.6, 2.6)); p = L.at(r.uniform(x0, x1), L.set*r.uniform(.35, .55)); Y.add('plants', p, p, h*.85, h, HP['maple'], L, gap=.25, seed=int(r.integers(256)))
    ring = shapely.get_coordinates(shapely.orient_polygons(shapely.simplify(S.fp[L.main], .2)).exterior) if S.fp[L.main].geom_type == 'Polygon' else np.zeros((0, 2)); fronts = [L.f]
    if L.kind == 'block': fronts = [L.f, *[W_ for W_ in ([L.r, -L.r, -L.f]) if any('street' in Y.W.out[k] and abs(abs(Y.W.n[k]@W_)-1) < .1 and np.sign(L.deep(L.c)) for k in Y.W.of[L.i])]]
    want = L.lush > .18 or L.kind == 'block'; deep = float(r.uniform(.8, 1.25)) if L.kind == 'house' else float(r.uniform(1.1, 1.8)); style = 2 if L.new or L.kind == 'block' else [1, 3, 1][int(r.integers(3))]
    for a, b in zip(ring[:-1], ring[1:]) if L.set > deep+.7 and want else ():
        ln = np.hypot(*(b-a))
        if ln < 1.2: continue
        u = (b-a)/ln; n = np.array([u[1], -u[0]])
        if max(n@f for f in fronts) < .85 or L.kind == 'house' and L.deep((a+b)/2) > L.set+4: continue
        p, q = a+u*.15+n*(deep/2+.08), b-u*.15+n*(deep/2+.08); Y.add('bed', p, q, deep, 0, bed(L, style if L.kind == 'house' else 6, 0, L.lush > .55), L, gap=.02)      # its left side is the wall
        if L.kind == 'block': Y.add('hedge', p+n*(deep/2-.35), q+n*(deep/2-.35), .55, float(r.uniform(.55, .85)), HG[['boxwood', 'privet'][int(r.integers(2))]], L, gap=.1)
    w = getattr(L, 'walk', None)
    if w is not None and L.kind == 'house' and L.lush > .55 and r.random() < .45:
        a, b = np.asarray(w[-2], float), np.asarray(w[-1], float); b = b if L.deep(b) > 0 else L.at(L.gate[0], .1); ln = np.hypot(*(b-a)); u = (b-a)/max(ln, .1); n = np.array([-u[1], u[0]])
        for sg in ((-1, 1) if r.random() < .55 else (1,)) if ln > 2.5 else (): o = n*sg*(L.pathw/2+.36); Y.add('bed', a+u*.9+o, b-u*.5+o, .5, 0, bed(L, 5, int(r.random() < .25)), L, gap=0, seed=int(L.key % 251))
    if L.kind == 'house' and L.lush > .62 and L.set > 3.5:           # a bed just inside the front line
        for sg in (-1, 1):
            x0 = (L.gate[0] if L.gate else 0)+sg*1.1; x1 = (L.w1 if sg > 0 else L.w0)-sg*.7
            if r.random() < .5 and sg*(x1-x0) > 2: Y.add('bed', L.at(x0, .95), L.at(x1, .95), .9, 0, bed(L, [1, 4, 2][int(r.integers(3))]), L, gap=.02)

def boulevard(S, Y, L):
    """Now and then somebody plants the strip of grass between sidewalk and kerb."""
    if L.kind != 'house' or L.lush < .72 or S.boulevard.is_empty or L.rng.random() > .3: return
    r = L.rng; g = shapely.intersection(S.boulevard, strip([L.at(L.w0+1, -1.5), L.at(L.w0+1, -7)], .01).buffer(.01).union(strip([L.at(L.w1-1, -1.5), L.at(L.w1-1, -7)], .01)).convex_hull)
    if g.is_empty or g.area < 4: return
    c = shapely.get_coordinates(g); d = L.deep(c); mid = -(d.min()+d.max())/2; w = min(d.max()-d.min()-.3, 1.5)
    if w < .6: return
    t, end = L.w0+1.+r.random()*2, L.w1-1.
    while t < end-1.2:
        e = min(t+float(r.uniform(1.5, 4)), end); Y.add('bed', L.at(t, -mid), L.at(e, -mid), w, 0, bed(L, [5, 4, 5][int(r.integers(3))]), L, gap=.02)
        t = e+float(r.uniform(.8, 4))

def things(S, Y, L):
    r = L.rng; q = L.door; pick = lambda p: r.random() < p; put = lambda kind, p, face, w, h, look=0, gap=.05: Y.add(kind, p, np.asarray(p)+np.asarray(face)*.5, w, h, look, L, gap=gap)
    if q is not None and q.drawn and L.gate:
        n = np.array([q.nx, q.ny]); t = np.array([-n[1], n[0]]); d = np.array([q.x, q.y])
        if L.kind == 'house':
            for sg in ((-1, 1) if pick(.35) else (1,) if pick(.3) else ()): put('pot', d+n*(q.depth+.12 if q.depth else .35)+t*sg*(q.width/2+.48), n, .42, .75, int(r.integers(4)))
            if L.walk is not None and pick(.16): put('mailbox', L.at(L.gate[0]+L.gate[1]/2+.4, .45), L.f, .25, 1.15, int(r.integers(3)))
            elif pick(.12): put('number', L.at(L.gate[0]-L.gate[1]/2-.35, .5), L.f, .2, 1.05, int(r.integers(3)))
            if L.lush > .6 and pick(.12): put('arbour', L.at(L.gate[0], .35), L.f, L.gate[1]+.35, 2.25, int(r.integers(2)), -1)
        else:
            for sg in (-1, 1):
                if pick(.5): put('pot', d+n*.6+t*sg*(max(q.width, 1.6)/2+.55), n, .6, .95, 3)
            if pick(.6): put('rack', L.at(L.gate[0]+(L.gate[1]/2+1.3)*(1 if pick(.5) else -1), max(L.deep(d)*.45, 1.2)), L.r, 1.6, .85)
    if L.kind != 'house': return
    if pick(.1) and L.set > 4: put('bench', L.at(L.a0+(L.a1-L.a0)*(.2 if pick(.5) else .8), L.set-1.75), L.f, 1.4, .85, int(r.integers(2)), .15)
    if pick(.12): 
        for m in range(int(r.integers(1, 4))): put('vegbox', L.at(L.w0+1.8+m*1.75 if pick(.98) else 0, (L.set*.45 if L.set > 6 and pick(.4) else L.back+3.5)), L.f, 1.2, .4, 0, .2)
    if pick(.22) and L.depth-L.back > 8:
        a = (L.w0+1.7) if pick(.5) else (L.w1-1.7); put('shed', L.at(a, L.depth-r.uniform(2.6, 5)), L.f, 2.3, 2.3, int(r.integers(4)), .35)
    if L.lanes and pick(.8):                                         # carts: beside the garage door on its apron, else inside the lot line by the gate
        g = Y.lanegate.get(L.i); k = L.lanes[0]; u = Y.W.u[k]; n = Y.W.n[k]*(1 if Y.W.side[k, 0] == L.i else -1)
        if g is not None:
            for m in range(int(r.integers(2, 4))): put('cart', g+n*.75+u*(.85+.7*m), -n, .58, 1.05, m % 3, .02)
    elif pick(.5):
        sg = 1 if pick(.5) else -1
        for m in range(2): put('cart', L.at((L.a1+.45) if sg > 0 else (L.a0-.45), L.set+1.6+.75*m), L.f, .58, 1.05, m, .02)

def ground(S, Y, H):
    """The polygons for the ground picture and the grass."""
    rows = []; hard = [('crossing' if k == 'walk' and not steps else k, strip(l, w/2)) for k, l, w, _, _, steps in Y.hard]; beds = [strip([a, b], w/2) for k, a, b, w, *_ in Y.done if k == 'bed']
    rows = [(k, g) for k, g in hard]+[('bed', g) for g in beds+Y.beds]; t = shapely.STRtree([g for _, g in rows]) if rows else None
    for l in H.values():
        cut = [S.fp[j] for j in S.btree.query(l.g)]+([S.park] if S.park.intersects(l.g) else [])+([rows[j][1] for j in t.query(l.g)] if t else []); g = shapely.difference(l.g, U(cut)) if cut else l.g
        if not g.is_empty: rows.append(('lawn', g))
    return gpd.GeoDataFrame(dict(kind=[k for k, _ in rows]), geometry=[g for _, g in rows], crs=26910)

# ---- cut, set on the ground, written -------------------------------------------------------------------------------------------------
GROUP = {**dict.fromkeys(FENCES, 0), 'wall': 0, 'hedge': 1, 'plants': 2, 'bed': 3, **dict.fromkeys(THINGS, 4)}
#            building trunk public hard open car park: its inside, all of it     room beyond its own half width that each group keeps from each sort of obstacle
ROOM = np.array([[.05, .30, .02, .04, .02, .01, -9], [.10, .15, .02, .06, .02, .01, -9], [.03, .20, .02, .02, .02, -9, .02], [.0, -9, .02, .0, .0, -9, .02], [.04, .35, .05, .05, .0, -9, .05]])
VERGE = .6                                                           # a fence or hedge may stand so far inside a car park's edge
FOOT = dict(pot=.25, mailbox=.12, number=.1, bench=.75, cart=.36, shed=1.45, vegbox=.75, rack=.85, pillar=.23, arbour=.0)

def obstacles(S, Y, H):
    g = [*S.fp]; c = [0]*len(g); g += [shapely.Point(t[:2]) for t in S.trees]; c += [1]*(len(g)-len(c)); g += S.public; c += [2]*(len(g)-len(c)); g += [strip(l, w/2) for _, l, w, _, _, _ in Y.hard]; c += [3]*(len(g)-len(c))
    for q in S.doors.itertuples():                                   # nobody walks into a hedge on leaving the house
        n = np.array([q.nx, q.ny]); p = np.array([q.x, q.y]); w = max(q.width, 1.)+.5; g.append(strip([p+n*.05, p+n*(q.depth+(1. if q.kind != 'garage' else .6))], w/2))
    for L in H.values():
        for p, w in L.open: g.append(shapely.Point(p).buffer(w/2, 4))
        if L.gate and L.kind == 'house': g.append(strip([L.at(L.gate[0], -.6), L.at(L.gate[0], .9)], L.gate[1]/2+.04))
    g += [k for k in Y.keep if k.geom_type == 'Polygon' and k.area < 1]; c += [4]*(len(g)-len(c))
    g += pieces(polygons([S.park.buffer(-VERGE)])); c += [5]*(len(g)-len(c)); g += S.asphalt; c += [6]*(len(g)-len(c)); return np.array(g, object), np.array(c)

def lonely(kind, a, b, look, houses, slack=0.):
    """Gates with an end where neither fence, hedge, wall nor house goes on."""
    kind = np.asarray(kind); fence = np.isin(kind, FENCES); g = np.flatnonzero(fence & (look & GATE > 0) & (np.hypot(*(b-a).T) > .1)); post = np.flatnonzero(kind == 'pillar'); k = np.flatnonzero((fence & (look & GATE == 0)) | np.isin(kind, ['hedge', 'wall'])); t = shapely.STRtree(np.r_[shapely.linestrings(np.stack([a[k], b[k]], 1)), houses]); u = (b[g]-a[g])/np.hypot(*(b[g]-a[g]).T)[:, None]; ok = lambda p, r: np.isin(np.arange(len(p)), t.query(p, predicate='dwithin', distance=r)[0])
    out = np.zeros(len(kind), bool); out[g] = ~(ok(shapely.linestrings(np.stack([a[g]-u*.1, a[g]-u*.5], 1)), .2+slack) & ok(shapely.linestrings(np.stack([b[g]+u*.1, b[g]+u*.5], 1)), .2+slack)); out[post] = ~ok(shapely.points(a[post]), .7+slack); return out
def cut(S, Y, H):
    """Every run, less what stands in its way."""
    R = Y.runs; grp = np.array([GROUP[r[0]] for r in R]); a = np.array([r[1] for r in R]); b = np.array([r[2] for r in R]); w = np.array([r[3] for r in R], float); gap = np.array([r[8] for r in R], float)
    for i, r in enumerate(R):
        if grp[i] == 4: b[i] = a[i]; w[i] = 2*FOOT[r[0]]
    dot = np.hypot(*(b-a).T) < .02; geo = np.where(dot, shapely.points(a), shapely.linestrings(np.stack([a, np.where(dot[:, None], a+.01, b)], 1))); half = w/2; O, code = obstacles(S, Y, H); tree = shapely.STRtree(O)
    i, o = tree.query(geo, predicate='dwithin', distance=half+.45); need = half[i]+ROOM[grp[i], code[o]]+np.maximum(gap[i], 0); free = gap[i] < 0; d = shapely.distance(geo[i], O[o]); k = (d < need) & ~free; i, o, need, d = i[k], o[k], need[k], d[k]
    done = []; fate = dict(kept=0, cut=0, gone=0); order = np.argsort(i, kind='stable'); i, o, need, d = i[order], o[order], need[order], d[order]; lo = np.searchsorted(i, np.arange(len(R)+1)); least = np.array([.9, .6, .3, .6, 0])
    for j, r in enumerate(R):
        kind, p, q, wj, h, look, seed, lot, _ = r; s = slice(lo[j], lo[j+1])
        if lo[j] == lo[j+1]: done.append(list(r[:8])); fate['kept'] += 1; continue
        if dot[j]:                                                   # a bush too close to something: a smaller bush
            rad = half[j]-(need[s]-d[s]).max()
            if grp[j] == 2 and rad > .2 and rad > .4*half[j]: done.append([kind, p, q, 2*rad, h*(.4+.6*rad/half[j]), look, seed, lot]); fate['cut'] += 1
            else: fate['gone'] += 1
            continue
        rest = shapely.difference(geo[j], U(shapely.buffer(O[o[s]], np.maximum(need[s], .001), quad_segs=2, join_style='mitre'))); n = 0
        for piece in shapely.get_parts(rest):
            if piece.length > least[grp[j]]: c = shapely.get_coordinates(piece); done.append([kind, c[0], c[-1], wj, h, look, seed, lot]); n += 1
        fate['cut' if n else 'gone'] += 1
    # a gate hangs between two fences, hedges or walls (a house's too), a pillar stands at one: what lost its neighbours goes
    lone = lonely([d[0] for d in done], np.array([d[1] for d in done]), np.array([d[2] for d in done]), np.array([d[5] for d in done], int), S.fp); fate['lone gates'] = int(lone.sum()); done = [d for d, k in zip(done, lone) if not k]
    # hedges that meet grow into each other
    k = [i for i, q in enumerate(done) if q[0] == 'hedge']; Y.joined = set()
    if len(k) > 1:
        e = np.array([done[i][m] for i in k for m in (1, 2)]); near = shapely.STRtree(shapely.points(e)).query(shapely.points(e), predicate='dwithin', distance=.45); m = near[0]//2 != near[1]//2
        for q in np.unique(near[0][m]): d = done[k[q//2]]; u = d[1+q % 2]-d[2-q % 2]; d[1+q % 2] = d[1+q % 2]+u/max(np.hypot(*u), .1)*.12; Y.joined.add((id(d), q % 2))
    Y.done = done; return fate

def chord(s, v, tol, most=1e9, far=1e9):
    """Which of the samples (s, v) a polyline must pass through to stay within tol of all of them."""
    keep = [0]; todo = [(0, len(s)-1)]; ends = set()
    while todo:
        i, j = todo.pop(); ends |= {i, j}
        if j-i < 2: continue
        if s[j]-s[i] > far: m = (i+j)//2; todo += [(i, m), (m, j)]; continue
        e = np.abs(v[i+1:j]-(v[i]+(v[j]-v[i])*(s[i+1:j]-s[i])/(s[j]-s[i]))); m = int(e.argmax())
        if e[m] > tol or abs(v[j]-v[i]) > most: todo += [(i, i+1+m), (i+1+m, j)]
    return sorted(ends)

RISER = .17
def descend(v, top, least):
    """Stairs down a bank: v, the ground every 4 cm from the upper end on. A step begins where the ground has fallen below it, so at a wall the flight stands before its face; treads of 28 cm, narrower only without the room. -> where each step begins, and the end."""
    for tread in (7, 6, 5, 4, 3, 2, 1):
        e = [0]
        while True:
            p = e[-1]+tread; l = top-RISER*len(e)
            if p >= len(v)-1: break
            if p*.04 >= least-.2 and v[p] >= l-.03: return e+[p]    # down on the ground
            high = np.flatnonzero(v[p:p+tread] > l+.02)
            while len(high) and p < len(v)-1: p += int(high[-1])+1; high = np.flatnonzero(v[p:p+tread] > l+.02)
            if p >= len(v)-1: break
            e.append(p)
        if v[-1] >= top-RISER*len(e)-.03: break                      # the last step comes down where the walk ends
    return e+[len(v)-1]

def records(S, Y):
    """Heights from the drawn ground -> one row a piece: a, b, height at a and b, kind, look, width, height, seed, run; and the single bushes."""
    out = []; e0, n0 = S.e0, S.n0; X, Z = [], []
    def put(kind, a, b, ya, yb, w, h, look, seed, run): out.append((a[0], a[1], b[0], b[1], ya, yb, K[kind], int(look), w/.05, h, seed, run))
    new = itertools.count()
    D = Y.done; samples = []
    for r in D:
        kind, a, b = r[0], r[1], r[2]; L = np.hypot(*(b-a)); step = PANEL if kind in FENCES else 1.; n = max(1, int(round(L/step))) if L > .02 else 0; s = np.arange(n+1)/max(n, 1) if n else np.zeros(1); samples.append(a+(b-a)*s[:, None])
    at = np.r_[0, np.cumsum([len(s) for s in samples])]; xy = np.concatenate(samples) if samples else np.zeros((0, 2)); g = S.G(xy)
    # where the ground steps along a lot line (a retaining wall) fences and hedges stand on the upper side
    side = np.concatenate([np.tile((lambda d: np.array([-d[1], d[0]])/max(np.hypot(*d), .01))(r[2]-r[1])*(r[0] in FENCES or r[0] in ('hedge', 'wall')), (len(s), 1)) for r, s in zip(D, samples)]) if samples else np.zeros((0, 2)); up, dn = S.G(xy+side*.35), S.G(xy-side*.35); step = np.where(np.abs(up-dn) > .25, np.sign(up-dn), 0); k = np.flatnonzero(step); half = np.repeat([r[3]/2 if r[0] in ('hedge', 'wall') else .03 for r in D], [len(s) for s in samples]); step[k[np.unique(S.ptree.query(shapely.points((xy+side*(step*.14)[:, None])[k]), predicate='dwithin', distance=half[k])[0])]] = 0; xy = xy+side*(step*.14)[:, None]; g = np.where(step != 0, np.maximum(up, dn), g); samples = [xy[i:j] for i, j in zip(at[:-1], at[1:])]
    beds = []; bush = []
    for r, p, i, j in zip(D, samples, at[:-1], at[1:]):
        kind, a, b, w, h, look, seed, lot = r; v = g[i:j]
        if kind == 'bed': beds.append(r); continue
        if len(v) == 1 and kind == 'plants': bush.append((*p[0], v[0], look, w, h, seed)); continue
        if len(v) == 1:
            if kind in THINGS: b = Y.face[id(r)] if id(r) in Y.face else a+np.array([0, .5])
            put(kind, a, b, v[0], v[0], w, h/.02, look, seed, next(new)); continue
        s = np.arange(len(v), dtype=float); e = chord(s, v, .06, 2.4, 6 if kind in FENCES else 12); run = next(new)      # and no piece so long that it leaves its 50 m cell
        for m, (x, y) in enumerate(zip(e, e[1:])):
            f = look | (ENDA if x == 0 and (id(r), 0) not in Y.joined else 0) | (ENDB if y == len(v)-1 and (id(r), 1) not in Y.joined else 0) if kind in FENCES or kind == 'hedge' else look
            put(kind, p[x], p[y], v[x], v[y], w, h/.02, f, (seed+m*17) % 256, run)
    # slabs: tilted to the ground across their width, high enough that no grass shows through
    strips = pieces(polygons(S.boulevard)); verge = shapely.STRtree(strips)
    def slab(kind, line, w, mat, seed, lift, steps, tilted):
        line = np.asarray(line, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
        for q in range(len(line)-1):
            a, b, L = line[q], line[q+1], d[q+1]-d[q]
            if L < .05: continue
            u = (b-a)/L; r = np.array([u[1], -u[0]]); n = max(2, int(np.ceil(L/.4))+1); s = np.linspace(0, L, n); cross = np.linspace(-.5, .5, 5 if w > 2 else 3)*w
            v = S.G((a+u*s[:, None])[:, None]+r*cross[None, :, None]).reshape(n, -1); most = .3 if tilted else .12; t = float(np.clip(np.median((v[:, -1]-v[:, 0])/w), -most, most)); t = np.round(t*200)/200; c = v-t*cross; flat = c.mean(1)+lift; c = c.max(1)+lift if kind != 'bed' else flat
            if q == len(line)-2 and any(np.hypot(*(b-m)) < .5 for m, *_ in Y.aprons): c -= np.clip(1.2-(L-s), 0, 1)*np.maximum(c-flat-.015, 0)      # settles down to the kerb before its apron
            up = np.zeros(n)
            if steps: up = np.clip(1-(d[-1]-d[q]-s)/1.2, 0, 1)*(.15-lift)      # its last metre meets the sidewalk, which lies 0.15 over the ground
            if kind in ('walk', 'drive') and len(strips):            # the grass strip behind the kerb is drawn 0.15 over the ground, too: climb onto it within a metre
                i, far = verge.query_nearest(shapely.points(a+u*s[:, None]), max_distance=1., return_distance=True, all_matches=False); up[i[0]] = np.maximum(up[i[0]], (1-far)*(.17-lift))
            c += up
            flights = []
            if steps and n > 4:
                g_ = np.gradient(ndimage.uniform_filter1d(c, 3, mode='nearest'), s); steep = np.abs(g_) > .11; runs_ = np.split(np.arange(n), np.flatnonzero(np.diff(steep.astype(int)))+1); flights = [(s[k[0]], s[k[-1]], c[k[0]], c[k[-1]]) for k in runs_ if steep[k[0]] and abs(c[k[-1]]-c[k[0]]) > .2]
            x, y = 0., c[0]
            def smooth(p0, p1, y0, y1):
                if p1-p0 < .05: return
                k = (s > p0+.03) & (s < p1-.03); sv, cv = np.r_[p0, s[k], p1], np.r_[y0, c[k], y1]; e = chord(sv, cv, .025, 2.4, 12); run = next(new); fit = np.interp(sv, sv[e], cv[e]); up = max(0., float((cv-fit).max()))
                for x_, y_ in zip(e, e[1:]): put(kind, a+u*sv[x_], a+u*sv[y_], cv[x_]+up, cv[y_]+up, w, 128+t*200, mat, seed, run)
            for q_, (i, j, ci, cj) in enumerate(flights):
                down = cj < ci; hi, top, end = (max(i, x), ci if i >= x else y, flights[q_+1][0] if q_+1 < len(flights) else L) if down else (j, cj, x); way = 1 if down else -1
                z = np.arange(0, abs(end-hi)+.001, .04); pos = hi+way*z
                if len(z) < 4 or (end-hi)*way <= 0: continue
                v = (S.G((a+u*pos[:, None])[:, None]+r*cross[None, :, None]).reshape(len(z), -1)-t*cross).max(1)+lift+np.interp(pos, s, up); e = descend(v, top, j-i); y1 = float(v[e[-1]]); run = next(new); lv = top-RISER*np.arange(len(e)-1)
                deep = min(max(.42, max(l-v[p:q+1].min() for l, p, q in zip(lv, e, e[1:]))+.25), 2.54); treads = [(hi+z[p], hi+z[q], l) for l, p, q in zip(lv, e, e[1:])] if down else [(hi-z[q], hi-z[p], l) for l, p, q in zip(lv, e, e[1:])][::-1]
                if down: smooth(x, hi, y, top); x, y = hi+z[e[-1]], y1
                else: smooth(x, hi-z[e[-1]], y, y1); x, y = hi, top
                for p, q, l in treads: put('step', a+u*p, a+u*q, l, l, w, round(50*deep), mat, seed, run)
                Y.steps += len(treads)
            smooth(x, L, y, c[-1])
    for kind, line, w, mat, lot, steps in Y.hard: slab(kind, line, w, mat, lot.key % 256, .035 if kind != 'drive' else .03, steps, not steps)
    done = [(r[2], r[3], r[5]) for r in out if r[6] in (K['drive'], K['walk'])]; done = np.array(done).reshape(-1, 3)
    for m, n, w, L in Y.aprons:                                      # from the top of the kerb, or of the driveway that ends there, down to the gutter
        r = np.array([n[1], -n[0]]); a, b = m-n*.03, m+n*APRON; g = S.G([m, b, m+r*w/2, m-r*w/2]); t = float(np.clip((g[2]-g[3])/w, -.3, .3)); far = np.hypot(*(done[:, :2]-m).T); top = done[far.argmin(), 2]-.004 if len(far) and far.min() < .5 else g[0]+.158; put('apron', a, b, float(np.clip(top, g[0]+.152, g[0]+.215)), g[1]+.03, w, 128+t*200, PV['concrete'], L.key % 256, next(new))
    for kind, a, b, w, h, look, seed, lot in beds: slab('bed', [a, b], w, look, seed, .045, False, True)
    o = np.array(out, float).reshape(-1, 12); return o[S.mine((o[:, :2]+o[:, 2:4])/2)], (lambda q: q[S.mine(q[:, :2])])(np.array(bush, float).reshape(-1, 7))

def pack(src, o, q):
    """-> the file, its cells, `up`: a table of the 50 m cells (CELLS), then for each cell its runs and its bushes.
    run = 14 bytes: x and z in the cell (12 bits each), y, dx and dz of the whole run (12 bits each), kind + 32 x further pieces, look, width, height, seed, dy; then 2 bytes for each further piece: where it starts (1/255 of the run), dy.
    dy is the climb along the piece, but for steps the jump up to them. bush = 5 bytes: x and z (10 bits each, 5 cm), plant (4 bits), height between the cell's lowest and highest thing, width step + 16 x height step."""
    e0, n0 = parse(src); up = layer_parts.up(np.r_[o[:, 4:6].ravel(), q[:, 2]]); o, q = o.copy(), q.copy(); o[:, 4:6] -= up; q[:, 2] -= up; sq = lambda p: (np.floor((p-[e0, n0])/50).astype(int)*[1, 100]).sum(1); c = sq((o[:, :2]+o[:, 2:4])/2); by = np.lexsort((o[:, 6], c)); o, c = o[by], c[by]; cq = sq(q[:, :2]); by = np.argsort(cq, kind='stable'); q, cq = q[by], cq[by]
    grid = lambda p, c: np.round((np.c_[p[:, 0]-e0-c % 100*50, (n0-p[:, 1])+c//100*50+50]+FRAME)/GRID).astype(int); three = lambda g: np.c_[g[:, 0] & 255, g[:, 0] >> 8 | (g[:, 1] & 15) << 4, g[:, 1] >> 4]; two = lambda v: np.c_[v & 255, v >> 8 & 255]; cm = lambda y: np.clip(np.round((y+10)*100), 0, 65535).astype(int); step = lambda v, k: np.clip(np.round((v-k[0])/k[1]), 0, 15).astype(int)
    n = len(o); first = np.ones(n, bool); first[1:] = (o[1:, 11] != o[:-1, 11]) | (c[1:] != c[:-1]); f = np.flatnonzero(first); i = np.arange(n)-np.repeat(f, np.diff(np.r_[f, n])); far = np.floor(np.hypot(*(o[:, :2]-o[np.arange(n)-i, :2]).T)/26); first |= i % 8 == 0; first[1:] |= far[1:] > far[:-1]; f = np.flatnonzero(first); m = np.diff(np.r_[f, n]); run = np.repeat(np.arange(len(f)), m); i = np.arange(n)-f[run]; last = f+m-1
    # 26 m + the longest piece (6 x PANEL) stay within the 40.9 m that 12 bits hold
    a, b = o[f, :2], o[last, 2:4]; g = grid(a, c[f]); assert ((g >= 0) & (g < 4096)).all(); L = np.hypot(*(b-a).T); part = np.where(L[run] > 0, np.hypot(*(o[:, :2]-a[run]).T)/np.maximum(L[run], .01), 0); top = np.where(o[:, 6] == K['step'], o[:, 4], o[:, 5]); y = np.round((top-o[f, 4][run])*50); dy = np.where(i > 0, y-np.r_[0, y[:-1]], y).clip(-127, 127).astype(int) & 255
    look = np.bitwise_or.reduceat(o[:, 7].astype(int), f) if n else np.zeros(0, int); byte = lambda v: np.clip(np.round(v), 0, 255).astype(int); d = np.round((b-a)*[1, -1]/GRID).astype(int); assert (np.abs(d) < 2048).all()
    head = np.c_[three(g), two(cm(o[f, 4])), three(d & 4095), o[f, 6].astype(int)+32*(m-1), look, byte(o[f, 8]), byte(o[f, 9]), o[f, 10].astype(int), dy[f]]; size = 14+2*(m-1); at = np.r_[0, np.cumsum(size)]; raw = np.zeros(at[-1], 'u1'); raw[(at[:-1, None]+np.arange(14)).ravel()] = head.ravel(); k = np.flatnonzero(i); p = at[run[k]]+12+2*i[k]; raw[p] = byte(part[k]*255); raw[p+1] = dy[k]
    ids = np.unique(np.r_[c, cq]); T = np.zeros(len(ids), CELLS); T['x'], T['z'] = ids % 100, 29-ids//100; j, jq = np.searchsorted(ids, c), np.searchsorted(ids, cq); lo, hi = np.full(len(ids), 65535), np.zeros(len(ids), int); np.minimum.at(lo, np.r_[j, jq], cm(np.r_[o[:, 4:6].min(1), q[:, 2]])); np.maximum.at(hi, np.r_[j, jq], cm(np.r_[o[:, 4:6].max(1), q[:, 2]])); T['y0'], T['y1'] = lo, hi; T['runs'] = np.bincount(j[f], size, len(ids)); T['bushes'] = np.bincount(jq, minlength=len(ids))
    p = np.clip(np.round((q[:, :2]-[e0, n0]-np.c_[cq % 100, cq//100]*50)*20), 0, 1000).astype(int); p[:, 1] = 1000-p[:, 1]; B = np.c_[p[:, 0] & 255, p[:, 0] >> 8 | (p[:, 1] & 63) << 2, p[:, 1] >> 6 | q[:, 3].astype(int) << 4, byte((cm(q[:, 2])-lo[jq])/np.maximum(hi-lo, 1)[jq]*255), step(q[:, 4], SW)+16*step(q[:, 5], SH)].astype('u1'); r, s = np.r_[0, np.cumsum(T['runs'].astype(int))], np.r_[0, np.cumsum(T['bushes'].astype(int))]
    return b''.join([T.tobytes(), *(x for k in range(len(ids)) for x in (raw[r[k]:r[k+1]].tobytes(), B[s[k]:s[k+1]].tobytes()))]), len(ids), up
def unpack(src):
    """The published file again: one row a piece (kind, a, b, height at a and b, width, height, look), and the bushes the same way."""
    h = json.loads((OUT/'yards/index.json').read_text()); f = OUT/'yards'/f'{src}.bin'; raw = f.read_bytes() if f.exists() else b''; n = h['tiles'].get(src, {}).get('n', 0); T = np.frombuffer(raw[:n*CELLS.itemsize], CELLS); at = n*CELLS.itemsize; e0, n0 = parse(src); low = layer_parts.lift(h, src)-10; out = []; i1 = lambda v: v-256 if v > 127 else v
    def spot(c, d): return e0+c['x']*50.-FRAME+(d[0] | (d[1] & 15) << 8)*GRID, n0+SRC-c['z']*50.+FRAME-(d[1] >> 4 | d[2] << 4)*GRID
    for c in T:
        end = at+int(c['runs'])
        while at < end:
            d = raw[at:at+14]; x, z = spot(c, d); y = (d[3]+256*d[4])/100+low; dx, dz = (((v+2048) % 4096-2048)*GRID for v in (d[5] | (d[6] & 15) << 8, d[6] >> 4 | d[7] << 4)); m = d[8] >> 5; tail = raw[at+14:at+14+2*m]; t = [0, *(v/255 for v in tail[::2]), 1]; at += 14+2*m; kind = KINDS[d[8] & 31]
            for i, v in enumerate([d[13], *tail[1::2]]): v = i1(v)/50; ya = y+v if kind == 'step' else y; y += v; out.append((kind, x+dx*t[i], z-dz*t[i], x+dx*t[i+1], z-dz*t[i+1], ya, y, d[10]*.05, d[11]*.02, d[9]))
        for _ in range(c['bushes']): d = raw[at:at+5]; x, z = e0+c['x']*50.+(d[0] | (d[1] & 3) << 8)*.05, n0+SRC-c['z']*50.-(d[1] >> 2 | (d[2] & 15) << 6)*.05; y = (c['y0']+d[3]/255*(int(c['y1'])-int(c['y0'])))/100+low; out.append(('plants', x, z, x, z, y, y, SW[0]+(d[4] & 15)*SW[1], SH[0]+(d[4] >> 4)*SH[1], 0)); at += 5
    return out, len(raw)

HEAD = dict(cell=CELLS.itemsize, frame=FRAME, grid=GRID, beds=BEDS, sw=SW, sh=SH, kinds=KINDS, panel=PANEL, hedges=HEDGES, plants=PLANTS, paving=PAVING)
def build(src):
    S = Site(src); H = homes(S); parking(S, H); use = np.zeros(len(S.lots), bool); use[list(H)] = True; W = Lines(S, use); Y = Yard(S); Y.W = W; Y.lanegate = {}; Y.face = {}; Y.steps = 0; Y.done = []; Y.beds = []; Y.aprons = []
    H = {i: L for i, L in H.items() if settle(S, W, L)}
    for L in H.values(): style(S, L)
    for L in H.values(): front_walk(S, Y, L); drives(S, Y, L); patio(S, Y, L)
    P = low_points(S); planted(S, Y, P); seen_at = mapped(S, Y, P, H); scan_lines(S, W, P); seen_at += edges(S, Y, W, H); real = shrubs(S, H, P, seen_at); by = {}
    for q in real: by.setdefault(int(q[4]), []).append(q)
    for i, L in H.items(): side_gates(S, Y, L); rear_path(S, Y, L); garden(S, Y, L, by.get(i, [])); boulevard(S, Y, L); things(S, Y, L)
    if not Y.runs: return S, W, H, Y, (np.zeros((0, 12)), np.zeros((0, 7))), {}
    faces = {(r[0], *np.round(r[1], 3)): r[2] for r in Y.runs if r[0] in THINGS}; fate = cut(S, Y, H); Y.face = {id(d): faces[(d[0], *np.round(d[1], 3))] for d in Y.done if d[0] in THINGS}; Y.real = real
    return S, W, H, Y, records(S, Y), fate

def run(src):
    t = time.time(); S, W, H, Y, (rec, bush), fate = build(src); raw, cells, up = pack(src, rec, bush); size = layer_parts.publish('yards', src, raw, HEAD, dict(n=cells, **layer_parts.raised(up))); (WORK/'yards').mkdir(exist_ok=True); g = ground(S, Y, H); g.to_parquet(WORK/'yards'/f'{src}_ground.parquet')
    n = np.bincount(rec[:, 6].astype(int), minlength=len(KINDS)); print(f"{src}: {sum(L.kind == 'house' for L in H.values())} houses, {sum(L.kind == 'block' for L in H.values())} blocks, {len(rec)} pieces, {len(bush)} bushes, {size/1e3:.0f} kB, {time.time()-t:.0f} s;", {k: int(v) for k, v in zip(KINDS, n)}, fate, 'no room:', Y.none)
if __name__ == '__main__':
    for s in sys.argv[1:]: run(s)
