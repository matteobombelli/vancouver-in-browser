"""Vectors + LiDAR intensity -> what the ground is made of, per source tile, north up, in data/work/G3/: paint/ (RGB picture, 0.25 m), class/ (index into NAMES, 0.25 m), weather/ (how much
lighter or darker the picture is than its material there, 1 m, 128 = not at all, 1 step = 1/400). usage: python -m pipeline.ground.paint 490500_5458500"""
import sys, json, numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from copy import copy
from PIL import Image
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
from shapely.affinity import translate
from scipy.ndimage import binary_dilation, binary_erosion, distance_transform_edt, gaussian_filter, label, zoom
from pipeline.common.beneath import overhead, shade
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.landmarks import over
from pipeline.streets.ways import HALF, SIDEWALK, LANE_HALF, U, flag, meet, minus, of, vectors, verge          # others import the first three from here
RES, SS, FT = .25, 2, .3048
# One list for the class picture, the street meshes (alpha of their colour) and viewer/src/layers-lib/ground/materials.ts: add at the end, never reorder.
NAMES = ('lot asphalt lane sidewalk yard grass wood plaza sand ballast pier sea pond dirt deck '
         'drive path bike gravel trail boulevard apron shoulder court mulch board kerb white yellow green steps pit lawn rough bed patio rock moss shingle').split()
C = {n: i for i, n in enumerate(NAMES)}
RGB = np.array([(126,126,124), (103,107,112), (107,109,110), (156,153,147), (106,118,68), (92,116,50), (80,89,58),
                (160,153,143), (183,167,133), (116,105,94), (139,127,111), (62,70,68), (74,94,96), (137,120,99), (152,148,141),
                (98,100,103), (107,109,109), (103,106,110), (158,146,126), (111,93,72), (104,122,60), (150,147,140), (122,112,92), (84,112,98), (124,98,72), (131,113,92),
                (176,173,165), (214,214,208), (212,168,44), (66,124,82), (160,157,150), (92,76,58), (100,122,56), (117,119,74), (78,62,48), (148,141,132), (112,109,102), (97,101,76), (128,122,111)], 'f4')
AREA = {'grass': 'grass', 'park': 'grass', 'meadow': 'rough', 'pitch': 'grass', 'recreation_ground': 'grass', 'village_green': 'grass', 'dog_park': 'dirt', 'cemetery': 'grass', 'golf_course': 'grass', 'fairway': 'grass',
        'green': 'grass', 'tee': 'grass', 'driving_range': 'grass', 'rough': 'rough', 'bunker': 'sand', 'farmland': 'dirt', 'railway': 'ballast', 'traffic_island': 'sidewalk',
        'garden': 'yard', 'flowerbed': 'wood', 'residential': 'yard', 'allotments': 'dirt', 'playground': 'mulch', 'construction': 'dirt', 'brownfield': 'dirt', 'nature_reserve': 'wood',
        'pedestrian': 'plaza', 'plaza': 'plaza', 'beach': 'sand', 'sand': 'sand', 'shingle': 'shingle', 'bare_rock': 'rock', 'rock': 'rock', 'reef': 'rock', 'islet': 'rock', 'scree': 'shingle', 'wood': 'wood', 'forest': 'wood', 'shrub': 'wood', 'scrub': 'wood', 'shrubbery': 'wood', 'grassland': 'rough', 'wetland': 'rough', 'religious': 'lot'}

SCALE = WORK/'G3/scale.json'
LIKE = {'drive': 'asphalt', 'path': 'asphalt', 'bike': 'asphalt', 'boulevard': 'grass', 'apron': 'sidewalk', 'gravel': 'dirt', 'trail': 'dirt', 'shoulder': 'dirt', 'mulch': 'dirt', 'court': 'asphalt', 'board': 'pier', 'steps': 'sidewalk', 'lawn': 'grass', 'rough': 'grass', 'bed': 'dirt', 'patio': 'sidewalk', 'rock': 'dirt', 'moss': 'dirt', 'shingle': 'dirt'}
WILD_COVER = (4, 5, 6, 7, 8, 10, 11, 12, 13, 14)                      # data/work/D1/landcover.md: all but roofs, paving, lawns and trees over streets
def seen_as(src, kinds, share, pad=60):
    """Where most of Metro Vancouver's 5 m land cover is one of `kinds`, its cells rounded off."""
    e0, n0 = parse(src); n = (SRC+2*pad)//5; box = (e0-pad, n0-pad, e0+SRC+pad, n0+SRC+pad)
    with rasterio.open(WORK/'vec/landcover2020.tif') as f: a = f.read(1, window=from_bounds(*box, f.transform), out_shape=(n, n), boundless=True, fill_value=6)
    m = gaussian_filter(np.kron(np.isin(a, kinds), np.ones((2, 2), 'f4')), 4 if share > .5 else 2) > share; T = from_origin(box[0], box[3], 2.5, 2.5)
    return U([shapely.geometry.shape(g).simplify(2) for g, _ in shapes(m.astype('u1'), m, transform=T)]).buffer(0) if m.any() else shapely.Polygon()
def wild(src):
    """Mostly trees, brush and bare ground. The world map's forest is one shape over whole towns: this keeps its forest floor out from under shops and car parks."""
    return seen_as(src, WILD_COVER, .6)
def yards_by_decks(src, rest):
    """Street land under and beside a viaduct where the land cover sees no green: a paved yard, no lawn."""
    from pipeline.common.ground import PAD
    c = overhead(src)[0][PAD:-PAD, PAD:-PAD]
    if not c.any() or rest.is_empty: return shapely.Polygon()
    e0, n0 = parse(src); near = np.flipud(distance_transform_edt(~c) < 40)[::4, ::4]; U_ = U([shapely.geometry.shape(g) for g, _ in shapes(near.astype('u1'), near, transform=from_origin(e0, n0+SRC, 4, 4))]); return shapely.buffer(shapely.buffer(meet(rest, meet(U_, seen_as(src, (1, 2, 3), .5))), -2), 2.)
def layout(src):
    """What lies where, painted in order: [(geometry, class)], later wins."""
    load, r = vectors(src); W = copy(of(src)); polys = lambda g: g[g.geom_type.isin(['Polygon', 'MultiPolygon'])]; layers = []
    add = lambda geom, cls: layers.extend((g, C[cls]) for g in np.atleast_1d(np.asarray(geom, object)) if g is not None and not g.is_empty)
    level = lambda g: pd.to_numeric(g.level, errors='coerce').fillna(0)
    add(seen_as(src, (4, 5), .5), 'dirt'); add(seen_as(src, (6, 7, 8, 9, 10, 11), .5), 'grass')          # what no map names: green where it was seen green, else a paved lot
    cover = polys(load('osm_land_cover')); add(meet(U(cover.geometry[cover.subtype.eq('forest')].values), wild(src)), 'wood')
    lu = polys(load('osm_land_use')); lu = lu[level(lu) >= 0]; kind = lu['class'].map(AREA)
    for cls in ('lot', 'ballast', 'yard', 'dirt', 'mulch', 'rough', 'grass', 'wood', 'sand', 'plaza', 'sidewalk'):
        add(lu.geometry[kind == cls], cls)
        if cls == 'grass':
            parks = load('city_parks_polygon_representation'); plaza = parks.classification.eq('Urban Plaza')
            add(parks.geometry[plaza], 'plaza'); add(parks.geometry[~plaza], 'grass')
    land = polys(load('osm_land'))
    for cls in ('grass', 'rough', 'wood', 'sand', 'gravel', 'shingle', 'rock'): add(land.geometry[land['class'].map(AREA) == cls], cls)
    for name, cls in (('ubc_beach', 'sand'), ('dnv_tidal_flats', 'dirt')):
        if (WORK/'vec'/f'{name}.parquet').exists(): add(polys(load(name)).geometry, cls)
    tags = lu.source_tags.fillna('').astype(str); pitch = lu['class'].eq('pitch')      # hard courts; ball games on grass stay grass
    add(lu.geometry[pitch & tags.str.contains('"sport": "[^"]*(?:tennis|pickleball|basketball|(?<!field_)hockey|netball)')], 'court'); add(lu.geometry[pitch & tags.str.contains('beachvolleyball|"surface": "sand"')], 'sand')
    add(lu.geometry[lu['class'].eq('playground') & tags.str.contains('"surface": "sand"')], 'sand'); add(lu.geometry[lu['class'].isin(['bunker'])], 'sand')
    inf = load('osm_infrastructure'); park = polys(inf[inf['class'].eq('parking')]); park = park[~park.source_tags.fillna('').astype(str).str.contains('"building"|multi-storey|underground|rooftop')]; add(park.geometry, 'lane')

    # the campus as UBC maps it, and the airport as pipeline's K2 lays it out
    for name, col, rows in (('ubc_soft', 'kind', dict(Lawn='lawn', Field='grass', Farm='dirt', Wild='rough', Garden='bed', PlantingBed='bed', OSPlantingBed='bed')), ('ubc_hard', 'kind', dict(Parking='lane', Concrete='sidewalk')), ('ubc_hard', 'sub', dict(Court='court', Playground='mulch', gravel='gravel')), ('ubc_soft', 'sub', dict(Astro='grass', Meadow='rough', Naturalized='rough'))):
        if (WORK/'vec'/f'{name}.parquet').exists(): u = polys(load(name)); [add(u.geometry[u[col].eq(k)], c) for k, c in rows.items()]
    f = WORK/'K2'/f'{src}_airfield.parquet'
    if f.exists(): y = gpd.read_parquet(f); [add(y.geometry[y.kind.eq(k)], c) for k, c in (('grass', 'grass'), ('shoulder', 'lot'), ('taxiway', 'asphalt'), ('apron', 'apron'), ('runway', 'asphalt'))]
    # gardens, as pipeline/yards laid them out (yards.pack first; without its file a lot stays plain yard)
    f = WORK/'yards'/f'{src}_ground.parquet'
    if f.exists():
        y = gpd.read_parquet(f); mixed = shapely.get_coordinates(shapely.centroid(y.geometry.values)).round().sum(1) % 10 < 3       # three drives in ten are asphalt, the others concrete
        for k, cls in (('lawn', 'lawn'), ('bed', 'bed'), ('patio', 'patio'), ('walk', 'sidewalk')): add(y.geometry[y.kind.eq(k)], cls)
        add(y.geometry[y.kind.eq('drive') & mixed], 'lane'); add(y.geometry[y.kind.eq('drive') & ~mixed], 'apron')

    # ways, as streets/ways.py decides
    add(minus(W.rest, W.busy), 'grass'); add(meet(W.rest, W.busy), 'sidewalk'); add(yards_by_decks(src, W.rest), 'lot')
    # what streets/pack.py also lays as a mesh stops 15 cm short of its outer edge here, so that the mesh's straight edge is the one you see
    mesh = ('path', 'bike', 'side', 'boulevard', 'paved', 'track', 'drive'); core = U([getattr(W, k) for k in (*mesh, 'closed', 'lanes', 'service', 'apron', 'plaza', 'gravel', 'board')]).buffer(-.15, quad_segs=2)
    for k in mesh: setattr(W, k, meet(getattr(W, k), core))
    for k, cls in (('service', 'lane'), ('lanes', 'lane'), ('loose', 'gravel'), ('shoulder', 'shoulder'), ('trail', 'trail'), ('gravel', 'gravel'), ('board', 'board'), ('path', 'path'), ('bike', 'bike'), ('plaza', 'plaza'), ('side', 'sidewalk')): add(getattr(W, k), cls)
    add(lu.geometry[lu['class'].eq('pedestrian')], 'plaza')
    for k, cls in (('apron', 'apron'), ('boulevard', 'boulevard'), ('paved', 'sidewalk'), ('track', 'bike'), ('closed', 'asphalt'), ('drive', 'drive')): add(getattr(W, k), cls)
    add([l.buffer(w) for l, w in W.steps], 'steps'); add(minus(verge(r), U([W.closed, W.walk, W.apron, W.lanes, W.service, W.path, W.bike, W.side])), 'grass')

    # things on top
    rail = load('osm_rail'); rail = rail[(level(rail) == 0) & ~flag(rail, 'is_tunnel') & rail['class'].eq('standard_gauge')]
    gone = U([*shapely.buffer(load('osm_rail').loc[lambda t: flag(t, 'is_abandoned')].geometry.values, 6), *shapely.buffer(load('osm_roads').loc[lambda t: t['class'].isin(['cycleway', 'footway', 'path'])].geometry.values, 4)])          # the city's list still has tracks that are gone (the Arbutus Greenway)
    ballast = U([*shapely.buffer(rail.geometry.values, 2.6), minus(shapely.buffer(U(load('city_railways').geometry.values), 2.6), gone)]); add(minus(ballast, U([W.closed, W.lanes, W.apron, W.paved, W.path, W.bike, W.side, W.service])), 'ballast')      # a road that crosses the tracks stays paved
    water = polys(load('osm_water')); sea = water['class'].isin(['ocean', 'bay', 'strait'])
    add(water.geometry[sea], 'sea'); add(water.geometry[~sea], 'pond')
    pier = inf[inf['class'].eq('pier')]; line = pier.geom_type.str.contains('Line')
    add(polys(pier).geometry, 'deck'); add(shapely.buffer(pier.geometry[line].values, 1.5), 'pier'); add([translate(p, *parse(src)) for p in over(src)], 'asphalt'); return layers
def among(lab, classes):
    """np.isin for a large picture of classes, in strips: that one turns 144 million bytes into as many 8-byte numbers."""
    T = np.zeros(256, bool); T[list(classes)] = True; return np.concatenate([T[lab[y:y+500]] for y in range(0, len(lab), 500)])
def bars(src, lab):
    """Gravel bars and rocks that stand out of a river, and a strip of gravel along its banks. Changes lab."""
    from pipeline.common.ground import dtm
    from pipeline.water.mask import burn
    from pipeline.water.rivers import bed, surface
    U, S = surface(src)
    if U is None: return
    k = len(lab)//SRC; up = lambda a: np.kron(zoom(np.flipud(a[:SRC, :SRC]).astype('f4'), 4, order=1) > .5, np.ones((k//4, k//4), bool)); e0, n0 = parse(src); G = dtm(src); B = bed(src, G); dry = burn([U.buffer(1)], e0, n0, SRC+1) & (S > .4) & ~binary_erosion(burn([U.buffer(-1)], e0, n0, SRC+1) & (B < S-.3), border_value=1); bank = burn([U.buffer(1.8)], e0, n0, SRC+1) & (S > .4)
    lab[up(dry) & (lab == C['pond']) | up(bank) & among(lab, [C[c] for c in ('lot', 'yard', 'grass', 'rough', 'wood', 'dirt')])] = C['shingle']
def shore(src, lab, rng):
    """What lies between a seawall or a bank and the sea is rock and boulders, with shingle in flat pockets, whatever park or lot the map says it belongs to: only mapped beaches and lawns stay. Changes lab;
    -> how wet it is (1 m, north up): dark below the usual high tide."""
    from pipeline.common.ground import dtm
    from pipeline.shoreworks.shore import mounds, openwater, walk
    M = SRC; up = lambda a: np.flipud(a[:M, :M]); sea = up(openwater(src)); far = np.zeros((M, M), 'f4')
    if not sea.any(): return far
    e0, n0 = parse(src); z = up(dtm(src)); k = len(lab)//M; L = lab[k//2::k, k//2::k]; d = distance_transform_edt(~sea); gy, gx = np.gradient(gaussian_filter(z, 1.5)); slope = np.hypot(gx, gy)
    polys = lambda g: g[g.geom_type.isin(['Polygon', 'MultiPolygon'])]; load = vectors(src)[0]; land, use = polys(load('osm_land')), polys(load('osm_land_use')); T = from_origin(e0, n0+SRC, 1, 1)
    on = lambda g: rasterize(g, (M, M), transform=T, dtype='u1') > 0 if len(g) else np.zeros((M, M), bool)
    lawn = on([*land.geometry[land['class'].isin(['grass', 'wetland'])], *use.geometry[use['class'].isin(['grass', 'pitch', 'golf_course', 'village_green', 'garden', 'farmland', 'wetland'])]]); beach = on([*land.geometry[land['class'].isin(['beach', 'sand'])], *use.geometry[use['class'].isin(['beach'])], *(g for f in ('ubc_beach', 'dnv_tidal_flats') if (WORK/'vec'/f'{f}.parquet').exists() for g in load(f).geometry)])
    heap = on(list(shapely.buffer(load('dnv_riprap').geometry.values, 5))) if (WORK/'vec/dnv_riprap.parquet').exists() else np.zeros((M, M), bool)      # mapped as a line along the bank
    path = up(walk(src)[1]); side = np.zeros((M, M), bool)
    if path.any(): dp, (i, j) = distance_transform_edt(~path, return_indices=True); side = (dp < 60) & (d < d[i, j]-.3) & (z < 4.5)          # nearer the sea than the walk is
    WILD = [C[c] for c in ('lot', 'yard', 'grass', 'lawn', 'rough', 'wood', 'dirt', 'sea')]; s = np.isin(L, WILD) & ~lawn & ~beach & ~sea & (side | (z < 2.2) & (d < 60) | (slope > .3) & (d < 15) & (z < 4.5) | heap & (d < 60))
    n = label(s | sea, np.ones((3, 3)))[0]; s &= np.isin(n, np.unique(n[sea]))                                                            # not a hollow inland
    wide = lambda a, t: np.kron(zoom(a.astype('f4'), 4, order=1) > t, np.ones((k//4, k//4), bool)); noise = lambda r: (lambda a: a/a.std())(gaussian_filter(rng.standard_normal((M, M)).astype('f4'), r))
    A = wide(gaussian_filter(np.where(s, 1., 0), .5), .12); A &= among(lab, WILD); flat = wide(np.minimum(.17-gaussian_filter(slope, 1), 0.1*(noise(5)+.4*noise(2)-1.1)), 0); high = wide(z-3-.8*noise(3), 0);
    lab[A] = C['rock']; lab[A & high] = C['moss']; lab[A & flat] = C['shingle']
    # dry ground that the map has as sea: a breakwater is rock, the lower part of a beach is sand; both go on a little way under the water
    heap = up(mounds(src)); ghost = (L == C['sea']) & ~sea & ~heap
    if ghost.any(): dn, (i, j) = distance_transform_edt(L == C['sea'], return_indices=True); ghost &= beach | (dn < 60) & (L[i, j] == C['sand']); n, m = label(ghost, np.ones((3, 3))); by = lambda q: np.isin(np.arange(m+1), n[binary_dilation(q, iterations=3)]); odd = (by(heap) & ~by(L == C["sand"]))[n] & ghost; heap |= odd; ghost &= ~odd          # the wider middle of a breakwater is rock like its arms
    for m, c in ((ghost, 'sand'), (heap, 'rock')):
        if m.any(): lab[wide(gaussian_filter(np.where(binary_dilation(m, iterations=4), 1., 0), .5), .5) & among(lab, [C['sea']]+[C['sand'], C['rough']]*(c == 'rock'))] = C[c]
    return np.clip((2-z)/.6, 0, 1).astype('f4')*(s | beach | heap | ghost)
def paved(src, lab):
    """Town ground nobody mapped, in a gap of a few metres between a road and its sidewalk, is more sidewalk. Changes lab; -> where the land-cover map sees roofs and paving, 0 to 1 (1 m, north up)."""
    e0, n0 = parse(src); M = SRC; k = len(lab)//M; L = lab[k//2::k, k//2::k]; road, side = L == C['asphalt'], L == C['sidewalk']; near = lambda a, d: distance_transform_edt(~a) < d
    if road.any() and side.any(): gap = near(~near(road | side, 3.5), 3.5); A = np.kron(~gap & near(road, 5) & near(side, 5), np.ones((k, k), bool)); lab[A & (lab == C['lot'])] = C['sidewalk']
    with rasterio.open(WORK/'vec/landcover2020.tif') as f: a = f.read(1, window=from_bounds(e0, n0, e0+M, n0+M, f.transform), out_shape=(M, M), boundless=True, fill_value=0)
    return gaussian_filter(np.isin(a, (1, 2, 3)).astype('f4'), 2)
PLANTS = [C[c] for c in 'yard grass wood boulevard lawn rough bed moss'.split()]
def below(src, lab, rng):
    """Under a wide, low deck nothing grows: a paved yard where most of what lies beside it is paved, else trodden earth with gravel; at its edge the grass is thin and long. Changes lab."""
    under, dry, d = shade(src)
    if not under.any(): return
    M = SRC; k = len(lab)//M; L = lab[k//2::k, k//2::k]; s = lambda a: gaussian_filter((a & ~under).astype('f4'), 12); wide = lambda a: np.kron(zoom(gaussian_filter(a.astype('f4'), .7), 4, order=1) > .5, np.ones((k//4, k//4), bool)); noise = lambda r: (lambda a: a/a.std())(gaussian_filter(rng.standard_normal((M, M)).astype('f4'), r))
    bare = dry & ((d > 6) | (noise(2) < 1.2)); thin = under & ~bare & (distance_transform_edt(~bare) < 3); town = s(np.isin(L, [C[c] for c in 'lot asphalt lane sidewalk plaza apron drive'.split()])) > 1.2*s(np.isin(L, PLANTS))+.002; G = among(lab, PLANTS); stony = noise(3) > .4
    for m, c in ((thin, 'rough'), (bare & town, 'lot'), (bare & ~town & ~stony, 'dirt'), (bare & ~town & stony, 'gravel')): lab[wide(m) & (among(lab, [C[c] for c in ('yard', 'grass', 'lawn', 'bed', 'boulevard')]) if c == 'rough' else G)] = C[c]
def cls_(lab, n): k = len(lab)//n; return lab[k//2::k, k//2::k]
def paint(src):
    e0, n0 = parse(src); layers = layout(src)
    N = int(SRC/RES); lab = rasterize(layers, (N*SS, N*SS), fill=C['lot'], transform=from_origin(e0, n0+SRC, RES/SS, RES/SS), dtype='uint8')

    rng = np.random.default_rng(e0+n0); wet = shore(src, lab, rng); bars(src, lab); hard = paved(src, lab); below(src, lab, np.random.default_rng(e0+n0+1))
    # LiDAR ground intensity at 1 m, north up
    f = scan_read(src, only=(2,)); m = np.asarray(f.classification) == 2; M = SRC
    i = np.clip((n0+SRC-np.asarray(f.y)[m]).astype(int), 0, M-1); j = np.clip((np.asarray(f.x)[m]-e0).astype(int), 0, M-1); ix = i*M+j
    k = np.bincount(ix, minlength=M*M).reshape(M, M); s = np.bincount(ix, np.asarray(f.intensity)[m].astype('f8'), M*M).reshape(M, M)
    hole = k == 0; I = s/np.maximum(k, 1)
    near = distance_transform_edt(hole, return_distances=False, return_indices=True); I = gaussian_filter(I[tuple(near)].astype('f4'), .7)
    seen = gaussian_filter((~hole).astype('f4'), 1.5)              # fade the effect out where there is no ground return
    L1 = lab[SS*int(1/RES)//2::SS*int(1/RES), SS*int(1/RES)//2::SS*int(1/RES)]
    # the scan's brightness is measured against one scale for the whole city, or every tile edge would show: data/work/G3/scale.json, the middle tile's values (made by --scale)
    scale = json.loads(SCALE.read_text()) if SCALE.exists() else {}; stats = {}
    mod = np.zeros((M, M), 'f4')
    for c in range(len(NAMES)):
        a = L1 == c; v = I[a & ~hole]
        if v.size < 50: continue
        stats[NAMES[c]] = np.percentile(v, (10, 50, 90)).tolist(); lo, med, hi = scale.get(NAMES[c]) or scale.get(LIKE.get(NAMES[c])) or stats[NAMES[c]]; mod[a] = np.clip((I[a]-med)/max(hi-lo, 1), -1, 1)*.12
    # where no data says otherwise, a bright return on open ground inside a lot or yard is planting
    green = np.zeros((M, M), 'f4'); road_med, grass_med = ((scale.get(c) or stats.get(c) or (0, 0, 0))[1] for c in ('asphalt', 'grass'))
    if grass_med > road_med:
        green = np.clip((I-(road_med+grass_med)/2)/((grass_med-road_med)/2), 0, 1)*np.isin(L1, [C['lot'], C['yard']])*np.clip(seen*1.5-.5, 0, 1); green *= 1-hard*(L1 == C['lot'])
        green = np.clip((gaussian_filter(green.astype("f4"), 1)-.35)/.65, 0, 1)
    mod *= np.clip(seen*1.5, 0, 1); mod -= .3*gaussian_filter(wet, .7)

    blotch = zoom(rng.standard_normal((750, 750)).astype('f4'), N/750, order=1)
    # wheel tracks, oil where cars wait and where they park (streets.pack first): darker, and the viewer makes them smoother
    f = WORK/'G3/wear'/f'{src}.parquet'; T = 2*M; tracks = np.zeros((T, T), 'f4')
    if f.exists():
        w = gpd.read_parquet(f).set_index('kind').geometry; road = np.isin(cls_(lab, T), [C['asphalt'], C['lane']]); fine = lambda k: zoom(rng.standard_normal((T//k, T//k)).astype('f4'), k, order=1)
        on = lambda k: rasterize([w[k]], (2*T, 2*T), transform=from_origin(e0, n0+SRC, SRC/T/2, SRC/T/2), dtype='u1').reshape(T, 2, T, 2).mean((1, 3), dtype='f4') if not w[k].is_empty else np.zeros((T, T), 'f4')
        slow = fine(20); spots = np.clip(fine(3)-.7, 0, 1); tracks = -1.*road*gaussian_filter(on('track')*np.clip(.05+.015*slow, .02, .08)+on('oil')*np.clip(.05+.03*slow, 0, .1)+on('parked')*spots*.12, .5)
    out = np.empty((N, N, 3), 'uint8'); B = 500; cls = lab[SS//2::SS, SS//2::SS].copy(); tone = zoom(mod+.022*zoom(blotch, M/N, order=1), T/M, order=1)+tracks
    up = lambda A, y: zoom(A[y*len(A)//N:(y+B)*len(A)//N], N//len(A), order=1)
    for y in range(0, N, B):                                        # strips keep memory small
        l = lab[y*SS:(y+B)*SS]
        rgb = sum(RGB[l[a::SS, b::SS]] for a in range(SS) for b in range(SS))/SS**2
        g = up(green, y)[..., None]*.8; cls[y:y+B][g[..., 0] > .4] = C['lawn']; rgb += (RGB[C['lawn']]-rgb)*g
        grain = rng.standard_normal((B, N)).astype('f4')
        rgb *= (1+up(mod, y)+up(tracks, y)+.022*blotch[y:y+B]+.006*grain)[..., None]
        out[y:y+B] = np.clip(rgb+.5, 0, 255)
    return out, cls, np.clip(128+400*tone, 0, 255).round().astype('u1'), {NAMES[c]: round(float(v), 1) for c, v in enumerate(np.bincount(L1.ravel(), minlength=len(NAMES))/M/M*100)}, stats

if __name__ == '__main__':
    import time; t = time.time(); src = sys.argv[1]; (WORK/'G3/stats').mkdir(parents=True, exist_ok=True)
    if src == '--scale':        # after a first run over all tiles
        S = [json.loads(f.read_text()) for f in (WORK/'G3/stats').glob('*.json')]; SCALE.write_text(json.dumps({n: np.median([s[n] for s in S if n in s], 0).round().tolist() for n in NAMES if any(n in s for s in S)})); print(SCALE.read_text()); sys.exit()
    img, cls, tone, pct, stats = paint(src); (WORK/'G3/stats'/f'{src}.json').write_text(json.dumps(stats))
    d = WORK/'G3/paint'; d.mkdir(parents=True, exist_ok=True); Image.fromarray(img).save(d/f'{src}.png', compress_level=1)
    for n, a in (('class', cls), ('weather', tone)): (WORK/'G3'/n).mkdir(exist_ok=True); Image.fromarray(a).save(WORK/'G3'/n/f'{src}.png', compress_level=1)
    print(pct, f'{time.time()-t:.1f} s')
