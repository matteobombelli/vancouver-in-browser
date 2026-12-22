"""Vectors + LiDAR intensity -> one RGB ground image per source tile (0.25 m, north up) in data/work/G3/paint/.
usage: python -m pipeline.ground.paint 490500_5458500"""
import sys, json, numpy as np, pandas as pd, geopandas as gpd, shapely
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import WORK, SRC, parse
RES, SS, FT = .25, 2, .3048
NAMES = 'lot asphalt lane sidewalk yard grass wood plaza sand ballast pier sea pond dirt deck'.split()
C = {n: i for i, n in enumerate(NAMES)}
RGB = np.array([(134,131,125), (110,111,112), (117,114,109), (156,153,147), (116,118,96), (113,121,73), (80,89,58),
                (160,153,143), (183,167,133), (116,105,94), (139,127,111), (62,70,68), (74,94,96), (137,120,99), (152,148,141)], 'f4')
# half carriageway, metres, where OSM has no width
HALF = {'motorway': 7, 'trunk': 9.5, 'primary': 8.5, 'secondary': 7.5, 'tertiary': 6.5, 'residential': 5.5, 'unclassified': 5.5, 'living_street': 4, 'unknown': 4}
SIDEWALK, LANE_HALF = 3.6, 3.05
AREA = {'grass': 'grass', 'park': 'grass', 'meadow': 'grass', 'pitch': 'grass', 'recreation_ground': 'grass', 'village_green': 'grass', 'dog_park': 'dirt',
        'garden': 'yard', 'flowerbed': 'wood', 'residential': 'yard', 'allotments': 'dirt', 'playground': 'dirt', 'construction': 'dirt', 'brownfield': 'dirt',
        'pedestrian': 'plaza', 'plaza': 'plaza', 'beach': 'sand', 'sand': 'sand', 'wood': 'wood', 'forest': 'wood', 'shrub': 'wood', 'scrub': 'wood', 'religious': 'lot'}

SCALE = WORK/'G3/scale.json'
def verge(r):
    """Ground beside the motorway and its ramps: grass, no sidewalk, except where a street runs along it."""
    m = r['class'].eq('motorway'); street = r['class'].isin([k for k in HALF if k != 'motorway'])
    if not m.any(): return shapely.Polygon()
    return shapely.union_all(shapely.buffer(r.geometry[m].values, 24)).difference(shapely.union_all(shapely.buffer(r.geometry[street].values, 11)))
def paint(src):
    e0, n0 = parse(src); box = shapely.box(e0-40, n0-40, e0+SRC+40, n0+SRC+40)
    def load(name):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = g.geometry.make_valid(); return g
    polys = lambda g: g[g.geom_type.isin(['Polygon', 'MultiPolygon'])]
    union = lambda a: shapely.union_all(np.asarray(a, object))
    layers = []                                                     # painted in order, later wins
    add = lambda geom, cls: layers.extend((g, C[cls]) for g in np.atleast_1d(np.asarray(geom, object)) if g is not None and not g.is_empty)
    flag = lambda g, c: g[c].astype(str).eq('True') if c in g else False
    level = lambda g: pd.to_numeric(g.level, errors='coerce').fillna(0)

    # areas
    lu = polys(load('osm_land_use')); lu = lu[level(lu) >= 0]
    for cls in ('lot', 'yard', 'dirt', 'grass', 'wood', 'sand', 'plaza'):
        add(lu.geometry[lu['class'].map(AREA) == cls], cls)
        if cls == 'grass':
            parks = load('city_parks_polygon_representation'); plaza = parks.classification.eq('Urban Plaza')
            add(parks.geometry[plaza], 'plaza'); add(parks.geometry[~plaza], 'grass')
    land = polys(load('osm_land'))
    for cls in ('grass', 'wood', 'sand'): add(land.geometry[land['class'].map(AREA) == cls], cls)

    # roads off the right-of-way: driveways, aisles, paths
    r = load('osm_roads'); r = r[(level(r) == 0) & ~flag(r, 'is_tunnel') & ~flag(r, 'is_bridge') & ~flag(r, 'is_indoor')].copy()
    w = pd.to_numeric(r.width, errors='coerce'); sub = r.subclass.astype(str)
    def buf(m, default): return shapely.buffer(r.geometry[m].values, np.where(w[m].notna(), w[m]/2, default), cap_style='round')
    foot = r['class'].isin(['footway', 'path', 'steps', 'pedestrian']) & ~sub.isin(['sidewalk', 'crosswalk'])
    add(buf(foot, 1.3), 'sidewalk'); add(buf(r['class'].eq('cycleway') & ~sub.eq('cycle_crossing'), 1.6), 'lane')
    service = r['class'].eq('service'); add(buf(service & ~sub.eq('alley'), 2.4), 'lane')

    # right-of-way = the gaps between parcels, near a street
    parcels = union(polys(load('city_property_parcel_polygons')).geometry)
    drive = r['class'].isin(list(HALF)); streets = load('city_public_streets')
    row = union([union(shapely.buffer(streets.geometry.values, 17)), union(shapely.buffer(r.geometry[drive].values, 13))]).difference(parcels)
    half = np.where(w[drive].notna(), w[drive]/2, np.minimum(r['class'][drive].map(HALF), np.where(r.is_link[drive].astype(str).eq('True'), 4.5, 99)))
    road = union(shapely.buffer(r.geometry[drive].values, np.asarray(half, float))).intersection(row).difference(parcels.buffer(SIDEWALK, join_style='mitre', mitre_limit=2))
    lanes = union([union(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF+1)), union(buf(sub.eq('alley'), LANE_HALF))]).difference(parcels)
    add(row, 'sidewalk'); add(verge(r).intersection(row), 'grass'); add(lanes, 'lane'); add(road, 'asphalt')

    # things on top
    ped = lu[lu['class'].eq('pedestrian')]; add(ped.geometry, 'plaza')
    rail = load('osm_rail'); rail = rail[(level(rail) == 0) & ~flag(rail, 'is_tunnel') & rail['class'].eq('standard_gauge')]
    add(shapely.buffer(rail.geometry.values, 2.6), 'ballast'); add(shapely.buffer(load('city_railways').geometry.values, 2.6), 'ballast')
    water = polys(load('osm_water')); sea = water['class'].isin(['ocean', 'bay', 'strait'])
    add(water.geometry[sea], 'sea'); add(water.geometry[~sea], 'pond')
    inf = load('osm_infrastructure'); pier = inf[inf['class'].eq('pier')]; line = pier.geom_type.str.contains('Line')
    add(polys(pier).geometry, 'deck'); add(shapely.buffer(pier.geometry[line].values, 1.5), 'pier')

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
        stats[NAMES[c]] = np.percentile(v, (10, 50, 90)).tolist(); lo, med, hi = scale.get(NAMES[c], stats[NAMES[c]]); mod[a] = np.clip((I[a]-med)/max(hi-lo, 1), -1, 1)*.12
    # where no data says otherwise, a bright return on open ground inside a lot or yard is planting
    green = np.zeros((M, M), 'f4'); road_med, grass_med = ((scale.get(c) or stats.get(c) or (0, 0, 0))[1] for c in ('asphalt', 'grass'))
    if grass_med > road_med:
        green = np.clip((I-(road_med+grass_med)/2)/((grass_med-road_med)/2), 0, 1)*np.isin(L1, [C['lot'], C['yard']])*np.clip(seen*1.5-.5, 0, 1)
        green = np.clip((gaussian_filter(green.astype("f4"), 1)-.35)/.65, 0, 1)
    mod *= np.clip(seen*1.5, 0, 1)

    rng = np.random.default_rng(e0+n0)
    blotch = zoom(rng.standard_normal((750, 750)).astype('f4'), N/750, order=1)
    out = np.empty((N, N, 3), 'uint8'); B = 500
    up = lambda A, y: zoom(A[y*M//N:(y+B)*M//N], N//M, order=1)
    for y in range(0, N, B):                                        # strips keep memory small
        l = lab[y*SS:(y+B)*SS]
        rgb = sum(RGB[l[a::SS, b::SS]] for a in range(SS) for b in range(SS))/SS**2
        g = up(green, y)[..., None]*.8; rgb += (RGB[C['grass']]*.95-rgb)*g
        grain = rng.standard_normal((B, N)).astype('f4')
        rgb *= (1+up(mod, y)+.022*blotch[y:y+B]+.006*grain)[..., None]
        out[y:y+B] = np.clip(rgb+.5, 0, 255)
    return out, {NAMES[c]: round(float(v), 1) for c, v in enumerate(np.bincount(L1.ravel(), minlength=len(NAMES))/M/M*100)}, stats

if __name__ == '__main__':
    import time; t = time.time(); src = sys.argv[1]; (WORK/'G3/stats').mkdir(parents=True, exist_ok=True)
    if src == '--scale':        # after a first run over all tiles
        S = [json.loads(f.read_text()) for f in (WORK/'G3/stats').glob('*.json')]; SCALE.write_text(json.dumps({n: np.median([s[n] for s in S if n in s], 0).round().tolist() for n in NAMES if any(n in s for s in S)})); print(SCALE.read_text()); sys.exit()
    img, pct, stats = paint(src); (WORK/'G3/stats'/f'{src}.json').write_text(json.dumps(stats))
    d = WORK/'G3/paint'; d.mkdir(parents=True, exist_ok=True); Image.fromarray(img).save(d/f'{src}.png', compress_level=1)
    print(pct, f'{time.time()-t:.1f} s')
