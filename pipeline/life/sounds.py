"""What stands still and can be heard: crossings with an audible signal, beaches and shores, playgrounds, fountains, junctions of the trolley wires, cafes. For the whole region at once, from OpenStreetMap as it lies in data/work/vec.
usage: python -m pipeline.life.sounds -> viewer/public/tiles/sound/all.bin (+ index.json). Read by viewer/src/layers-lib/sound/ears.worker.ts
Real: every place, and whether a crossing is audible wherever OSM says so (`traffic_signals:sound`). Invented: the answer where OSM says nothing: as many as among those that do say, by kind of street, always the same ones.
Arrays (table.py):
  cross i2 (n, 2)           crossings at a signal: world x, z in m
  says u1                   what OSM says: 0 nothing, 1 audible, 2 silent, 3 a sound while one may walk, 4 only the locator tick
  gives u1                  what is played, added up: 1 a sound while one may walk, 2 the locator tick, 4 the 'Canadian melody' instead of the birds (the province's own junctions: ramps of a motorway)
  place i2 (m, 2), what u1  other places: x, z in m; index into the note's `places`"""
import json, time, numpy as np, geopandas as gpd, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import ORIGIN, WORK
from pipeline.life import table
PLACES = ['beach', 'shore', 'playground', 'schoolyard', 'fountain', 'switch', 'cafe', 'bar']; SAYS = {'yes': 1, 'no': 2, 'walk': 3, 'locate': 4}; STREET = ['small street', 'secondary street', 'main street', 'downtown']
load = lambda n: gpd.read_parquet(WORK/f'vec/{n}.parquet')
points = lambda g: shapely.get_coordinates(shapely.centroid(g.geometry.values))
def chance(xy): i = np.round(xy*10).astype(np.int64); h = (i[:, 0]*73856093 ^ i[:, 1]*19349663) & 0xffffffff; h = (h ^ h >> 15)*0x2c1b3c6d & 0xffffffff; h = (h ^ h >> 12)*0x297a2d39 & 0xffffffff; return ((h ^ h >> 15) & 0xffffffff)/2**32
def order(xy): return np.lexsort((xy[:, 0], np.floor(xy[:, 1]/150)))
def thin(xy, r):
    """One of each group within r metres."""
    keep = np.ones(len(xy), bool)
    for i, j in sorted(cKDTree(xy).query_pairs(r)): keep[j] &= not keep[i]
    return xy[keep]
def crossings(roads):
    g = load('osm_infrastructure'); g = g[g['class'].eq('crossing') & g.geom_type.eq('Point')]; tags = [json.loads(t) if isinstance(t, str) else {} for t in g.source_tags]
    on = np.array([t.get('crossing') == 'traffic_signals' for t in tags]); xy = points(g[on]); says = np.array([SAYS.get(t.get('traffic_signals:sound'), 0) for t, o in zip(tags, on) if o])
    pts = shapely.points(xy); street = np.zeros(len(xy), int)
    for k, classes in ((1, ['secondary', 'tertiary']), (2, ['primary', 'trunk', 'motorway'])): i, _ = shapely.STRtree(roads.geometry[roads['class'].isin(classes)].values).query_nearest(pts, max_distance=25, all_matches=False); street[i] = k
    a = load('city_local_area_boundary'); town = a[a.name.isin(['Downtown', 'West End'])].union_all() if 'name' in a else None
    if town is not None: street[shapely.contains_xy(town, *xy.T)] = 3
    luck = chance(xy); loud = np.isin(says, [1, 3]); tick = np.isin(says, [1, 4])
    for k, name in enumerate(STREET):
        m = street == k; told = m & (says > 0); share = loud[told].mean() if told.any() else 0; loud |= m & (says == 0) & (luck < share); tick |= m & (says == 0) & (luck < share)
        print(f'  {name:17} {m.sum():5} crossings at signals: OSM says audible {(m & np.isin(says, [1, 3])).sum():5}, silent {(m & (says == 2)).sum():4}, nothing {(m & (says == 0)).sum():5}; share among those that say {share:.2f}')
    ramp = roads.geometry[roads['class'].eq('motorway') & roads.subclass.eq('link')].values; near, _ = shapely.STRtree(ramp).query_nearest(pts, max_distance=60, all_matches=False); melody = np.zeros(len(xy), bool); melody[near] = True
    gives = loud*1+tick*2+(melody & loud)*4; print(f'  in all: says audible {np.isin(says, [1, 3]).sum()}, silent {(says == 2).sum()}, only the tick {(says == 4).sum()}, nothing {(says == 0).sum()}; played {loud.sum()}, of them the melody {(melody & loud).sum()}')
    o = order(xy); return xy[o], says[o], gives[o]
def places():
    use, water, infra, names, wires = load('osm_land_use'), load('osm_water'), load('osm_infrastructure'), load('osm_names'), load('osm_detail'); land = load('osm_land')
    line = shapely.union_all(water.geometry[water['class'].eq('coastline')].values); parts = shapely.get_parts(shapely.line_merge(line)); shore = np.concatenate([shapely.get_coordinates(shapely.line_interpolate_point(p, np.arange(30, p.length, 60))) for p in parts if p.length > 60])
    sand = shapely.union_all(land.geometry[land['class'].isin(['beach', 'shingle', 'sand']) & land.geom_type.isin(['Polygon', 'MultiPolygon'])].values).buffer(25); shapely.prepare(sand); on = shapely.contains_xy(sand, *shore.T); out = {'beach': shore[on], 'shore': shore[~on][::2]}
    out['playground'] = thin(points(use[use['class'].isin(['playground', 'water_park'])]), 25); out['schoolyard'] = points(use[use['class'].isin(['school', 'schoolyard'])]); out['fountain'] = points(infra[infra['class'].eq('fountain')])
    # the wires are drawn as one line along each street: where three or more arms meet there are frogs and crossings overhead
    w = wires.geometry[wires.kind.eq('trolley_wire')].values; c, i = shapely.get_coordinates(w, return_index=True); first = np.r_[True, i[1:] != i[:-1]]; last = np.r_[first[1:], True]; k, back = np.unique(np.round(c, 1), axis=0, return_inverse=True); arms = np.bincount(back.ravel(), np.where(first | last, 1, 2)); out['switch'] = thin(k[arms > 2], 12)
    kind = names.kind; out['cafe'] = thin(points(names[kind.isin(['amenity=cafe', 'shop=bakery', 'amenity=fast_food', 'amenity=ice_cream'])]), 14); out['bar'] = thin(points(names[kind.isin(['amenity=pub', 'amenity=bar', 'amenity=restaurant'])]), 14); return out
if __name__ == '__main__':
    t = time.time(); roads = load('osm_roads'); xy, says, gives = crossings(roads); P = places(); world = lambda xy: np.c_[xy[:, 0]-ORIGIN[0], ORIGIN[1]-xy[:, 1]]; whole = lambda xy: np.round(world(xy)).astype(np.int16)
    P = {k: v[order(v)] for k, v in P.items()}; print('  places', {k: len(v) for k, v in P.items()})
    n = table.write('sound', 'all', dict(cross=whole(xy), says=says.astype(np.uint8), gives=gives.astype(np.uint8), place=np.concatenate([whole(P[k]) for k in PLACES]), what=np.repeat(np.arange(len(PLACES)), [len(P[k]) for k in PLACES]).astype(np.uint8)), dict(places=PLACES))
    import zlib; from pipeline.common.grid import OUT; print(f'  {n} bytes, zipped {len(zlib.compress((OUT/"sound/all.bin").read_bytes(), 9))}, {time.time()-t:.0f} s')
