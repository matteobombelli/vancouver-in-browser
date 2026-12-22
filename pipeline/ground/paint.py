"""Vectors + LiDAR intensity -> what the ground is made of, per source tile, north up, in data/work/G3/: paint/ (RGB picture, 0.25 m), class/ (index into NAMES, 0.25 m), weather/ (how much
lighter or darker the picture is than its material there, 1 m, 128 = not at all, 1 step = 1/400). usage: python -m pipeline.ground.paint 490500_5458500"""
import sys, json, numpy as np, pandas as pd, shapely
from copy import copy
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import WORK, SRC, parse
from pipeline.streets.ways import HALF, SIDEWALK, LANE_HALF, U, flag, of, vectors, verge          # others import the first three from here
RES, SS, FT = .25, 2, .3048
# One list for the class picture, the street meshes (alpha of their colour) and viewer/src/layers-lib/ground/materials.ts: add at the end, never reorder.
NAMES = ('lot asphalt lane sidewalk yard grass wood plaza sand ballast pier sea pond dirt deck '
         'drive path bike gravel trail boulevard apron shoulder court mulch board kerb white yellow green steps pit').split()
C = {n: i for i, n in enumerate(NAMES)}
RGB = np.array([(134,131,125), (110,111,112), (117,114,109), (156,153,147), (116,118,96), (113,121,73), (80,89,58),
                (160,153,143), (183,167,133), (116,105,94), (139,127,111), (62,70,68), (74,94,96), (137,120,99), (152,148,141),
                (103,103,102), (113,111,107), (106,108,109), (158,146,126), (111,93,72), (112,121,72), (150,147,140), (122,112,92), (84,112,98), (124,98,72), (131,113,92),
                (176,173,165), (214,214,208), (212,168,44), (66,124,82), (160,157,150), (92,76,58)], 'f4')
AREA = {'grass': 'grass', 'park': 'grass', 'meadow': 'grass', 'pitch': 'grass', 'recreation_ground': 'grass', 'village_green': 'grass', 'dog_park': 'dirt', 'cemetery': 'grass', 'golf_course': 'grass', 'fairway': 'grass',
        'green': 'grass', 'tee': 'grass', 'driving_range': 'grass', 'rough': 'grass', 'bunker': 'sand', 'farmland': 'dirt', 'railway': 'ballast', 'traffic_island': 'sidewalk',
        'garden': 'yard', 'flowerbed': 'wood', 'residential': 'yard', 'allotments': 'dirt', 'playground': 'mulch', 'construction': 'dirt', 'brownfield': 'dirt', 'nature_reserve': 'wood',
        'pedestrian': 'plaza', 'plaza': 'plaza', 'beach': 'sand', 'sand': 'sand', 'shingle': 'gravel', 'wood': 'wood', 'forest': 'wood', 'shrub': 'wood', 'scrub': 'wood', 'shrubbery': 'wood', 'grassland': 'grass', 'wetland': 'grass', 'religious': 'lot'}

SCALE = WORK/'G3/scale.json'
LIKE = {'drive': 'asphalt', 'path': 'asphalt', 'bike': 'asphalt', 'boulevard': 'grass', 'apron': 'sidewalk', 'gravel': 'dirt', 'trail': 'dirt', 'shoulder': 'dirt', 'mulch': 'dirt', 'court': 'asphalt', 'board': 'pier', 'steps': 'sidewalk'}
def layout(src):
    """What lies where, painted in order: [(geometry, class)], later wins."""
    load, r = vectors(src); W = copy(of(src)); polys = lambda g: g[g.geom_type.isin(['Polygon', 'MultiPolygon'])]; layers = []
    add = lambda geom, cls: layers.extend((g, C[cls]) for g in np.atleast_1d(np.asarray(geom, object)) if g is not None and not g.is_empty)
    level = lambda g: pd.to_numeric(g.level, errors='coerce').fillna(0)
    cover = polys(load('osm_land_cover')); add(cover.geometry[cover.subtype.eq('forest')], 'wood')
    lu = polys(load('osm_land_use')); lu = lu[level(lu) >= 0]; kind = lu['class'].map(AREA)
    for cls in ('lot', 'ballast', 'yard', 'dirt', 'mulch', 'grass', 'wood', 'sand', 'plaza', 'sidewalk'):
        add(lu.geometry[kind == cls], cls)
        if cls == 'grass':
            parks = load('city_parks_polygon_representation'); plaza = parks.classification.eq('Urban Plaza')
            add(parks.geometry[plaza], 'plaza'); add(parks.geometry[~plaza], 'grass')
    land = polys(load('osm_land'))
    for cls in ('grass', 'wood', 'sand', 'gravel'): add(land.geometry[land['class'].map(AREA) == cls], cls)
    tags = lu.source_tags.fillna('').astype(str); pitch = lu['class'].eq('pitch')      # hard courts; ball games on grass stay grass
    add(lu.geometry[pitch & tags.str.contains('"sport": "[^"]*(?:tennis|pickleball|basketball|hockey|netball)')], 'court'); add(lu.geometry[pitch & tags.str.contains('beachvolleyball|"surface": "sand"')], 'sand')
    add(lu.geometry[lu['class'].eq('playground') & tags.str.contains('"surface": "sand"')], 'sand'); add(lu.geometry[lu['class'].isin(['bunker'])], 'sand')
    inf = load('osm_infrastructure'); park = polys(inf[inf['class'].eq('parking')]); park = park[~park.source_tags.fillna('').astype(str).str.contains('"building"|multi-storey|underground|rooftop')]; add(park.geometry, 'lane')

    # ways, as streets/ways.py decides
    add(W.rest.difference(W.busy), 'grass'); add(W.rest.intersection(W.busy), 'sidewalk')
    # what streets/pack.py also lays as a mesh stops 15 cm short of its outer edge here, so that the mesh's straight edge is the one you see
    mesh = ('path', 'bike', 'side', 'boulevard', 'paved', 'track', 'drive'); core = U([getattr(W, k) for k in (*mesh, 'closed', 'lanes', 'service', 'apron', 'plaza', 'gravel', 'board')]).buffer(-.15, quad_segs=2)
    for k in mesh: setattr(W, k, getattr(W, k).intersection(core))
    for k, cls in (('service', 'lane'), ('lanes', 'lane'), ('loose', 'gravel'), ('shoulder', 'shoulder'), ('trail', 'trail'), ('gravel', 'gravel'), ('board', 'board'), ('path', 'path'), ('bike', 'bike'), ('plaza', 'plaza'), ('side', 'sidewalk')): add(getattr(W, k), cls)
    add(lu.geometry[lu['class'].eq('pedestrian')], 'plaza')
    for k, cls in (('apron', 'apron'), ('boulevard', 'boulevard'), ('paved', 'sidewalk'), ('track', 'bike'), ('closed', 'asphalt'), ('drive', 'drive')): add(getattr(W, k), cls)
    add([l.buffer(w) for l, w in W.steps], 'steps'); add(verge(r).difference(U([W.closed, W.walk, W.apron, W.lanes, W.service, W.path, W.bike, W.side])), 'grass')

    # things on top
    rail = load('osm_rail'); rail = rail[(level(rail) == 0) & ~flag(rail, 'is_tunnel') & rail['class'].eq('standard_gauge')]
    ballast = U([*shapely.buffer(rail.geometry.values, 2.6), *shapely.buffer(load('city_railways').geometry.values, 2.6)]); add(ballast.difference(U([W.closed, W.lanes, W.apron, W.paved, W.path, W.bike, W.side, W.service])), 'ballast')      # a road that crosses the tracks stays paved
    water = polys(load('osm_water')); sea = water['class'].isin(['ocean', 'bay', 'strait'])
    add(water.geometry[sea], 'sea'); add(water.geometry[~sea], 'pond')
    pier = inf[inf['class'].eq('pier')]; line = pier.geom_type.str.contains('Line')
    add(polys(pier).geometry, 'deck'); add(shapely.buffer(pier.geometry[line].values, 1.5), 'pier'); return layers
def paint(src):
    e0, n0 = parse(src); layers = layout(src)
    N = int(SRC/RES); lab = rasterize(layers, (N*SS, N*SS), fill=C['lot'], transform=from_origin(e0, n0+SRC, RES/SS, RES/SS), dtype='uint8')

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
        green = np.clip((I-(road_med+grass_med)/2)/((grass_med-road_med)/2), 0, 1)*np.isin(L1, [C['lot'], C['yard']])*np.clip(seen*1.5-.5, 0, 1)
        green = np.clip((gaussian_filter(green.astype("f4"), 1)-.35)/.65, 0, 1)
    mod *= np.clip(seen*1.5, 0, 1)

    rng = np.random.default_rng(e0+n0)
    blotch = zoom(rng.standard_normal((750, 750)).astype('f4'), N/750, order=1)
    out = np.empty((N, N, 3), 'uint8'); B = 500; cls = lab[SS//2::SS, SS//2::SS].copy(); tone = mod+.022*zoom(blotch, M/N, order=1)
    up = lambda A, y: zoom(A[y*M//N:(y+B)*M//N], N//M, order=1)
    for y in range(0, N, B):                                        # strips keep memory small
        l = lab[y*SS:(y+B)*SS]
        rgb = sum(RGB[l[a::SS, b::SS]] for a in range(SS) for b in range(SS))/SS**2
        g = up(green, y)[..., None]*.8; cls[y:y+B][g[..., 0] > .4] = C['grass']; rgb += (RGB[C['grass']]*.95-rgb)*g
        grain = rng.standard_normal((B, N)).astype('f4')
        rgb *= (1+up(mod, y)+.022*blotch[y:y+B]+.006*grain)[..., None]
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
