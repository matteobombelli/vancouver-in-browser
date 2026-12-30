"""OSM-derived Overture layers for the whole region + 1.5 km margin -> data/work/vec/new/osm_*.parquet (EPSG:26910, shifted).
python -m pipeline.overture.extract <roads|rail|water|land_use|land_cover|land|infrastructure|buildings|building_parts|all>
Then `python -m pipeline.overture.swap` compares them with the files in use and puts them in place."""
import functools, json, sys
from concurrent.futures import ProcessPoolExecutor
import duckdb, geopandas as gpd, numpy as np, pandas as pd, shapely
from shapely.ops import substring
from pipeline.common.grid import CRS, SHIFT, SRC, WORK, parse
from pipeline.common.region import region

BASE = 's3://overturemaps-us-west-2/release/2026-12-16.0/theme='
FIRST, MARGIN = (-123.245, 49.185, -123.000, 49.330), 1500      # the box of the first extract, city only: everything in it stays
VEC, NEW = WORK/'vec', WORK/'vec/new'
BLD = ('height,min_height,num_floors,num_floors_underground,min_floor,level,is_underground,facade_color,facade_material,'
       'roof_material,roof_shape,roof_direction,roof_orientation,roof_color,roof_height')
# type -> (overture path, columns, filter)
TYPES = {
    'roads': ('transportation/type=segment', 'class,subclass,subclass_rules,road_surface,road_flags,width_rules,level_rules,access_restrictions,names', "subtype='road'"),
    'rail': ('transportation/type=segment', 'class,subclass,subclass_rules,rail_flags,width_rules,level_rules,names', "subtype='rail'"),
    'water': ('base/type=water', 'subtype,class,level,is_salt,is_intermittent,wikidata,source_tags,names', 'true'),
    'land_use': ('base/type=land_use', 'subtype,class,level,surface,elevation,wikidata,source_tags,names', 'true'),
    'land_cover': ('base/type=land_cover', 'subtype,cartography', 'true'),
    'land': ('base/type=land', 'subtype,class,level,surface,elevation,wikidata,source_tags,names', 'true'),
    'infrastructure': ('base/type=infrastructure', 'subtype,class,level,height,surface,wikidata,source_tags,names', 'true'),
    'buildings': ('buildings/type=building', f'subtype,class,has_parts,{BLD},names', 'true'),
    'building_parts': ('buildings/type=building_part', f'building_id,{BLD},names', 'true'),
}

def connect():
    c = duckdb.connect()
    c.execute("install httpfs;load httpfs;install spatial;load spatial;set s3_region='us-west-2';set memory_limit='1200MB';set threads=4;set enable_progress_bar=false")
    return c

def where(extra):
    w, s, e, n = gpd.GeoSeries([extent().buffer(100)], crs=CRS).to_crs(4326).total_bounds
    return f'bbox.xmin<{e} and bbox.xmax>{w} and bbox.ymin<{n} and bbox.ymax>{s} and {extra}'

def near(g, lonlat):
    """Features whose own box touches the extent, or the first extract's box."""
    b, f = shapely.bounds(lonlat), FIRST
    return shapely.intersects(shapely.box(*shapely.bounds(g).T), extent()) | ((b[:, 0] < f[2]) & (b[:, 2] > f[0]) & (b[:, 1] < f[3]) & (b[:, 3] > f[1]))

def fetch(t):
    path, cols, extra = TYPES[t]
    d = connect().sql(f"""select id,{cols},sources[1].dataset as src,st_aswkb(geometry) wkb
        from read_parquet('{BASE}{path}/*') where {where(extra)} order by id""").to_arrow_table().to_pylist()
    d = pd.DataFrame(d)
    ll = gpd.GeoSeries.from_wkb(d.pop('wkb').map(bytes), crs=4326)
    g = shapely.transform(ll.to_crs(CRS).values, lambda xy: xy + SHIFT['osm'])
    k = near(g, ll.values); d, g = d[k].reset_index(drop=True), g[k]
    d['name'] = d.pop('names').map(lambda n: n and n['primary']) if 'names' in d else None
    for col in ('source_tags',):
        if col in d: d[col] = d[col].map(lambda v: None if v is None else json.dumps(dict(v)))
    if 'cartography' in d:
        c = d.pop('cartography')
        for k in ('sort_key', 'min_zoom', 'max_zoom'): d[k] = c.map(lambda v: v and v[k])
    if not t.startswith('building'):   # base polygons can span the continent (ocean, land cover): cut to the extent
        g = shapely.intersection(g, extent())
        keep = ~shapely.is_empty(g)
        d, g = d[keep].reset_index(drop=True), g[keep]
    if t == 'water':                   # coastline = edge of the ocean, without the edge of the extent
        sea = shapely.union_all(g[d['class'] == 'ocean'])
        coast = shapely.line_merge(sea.boundary.difference(extent().boundary.buffer(1)))
        parts = shapely.get_parts(coast)
        d = pd.concat([d, pd.DataFrame({'id': [f'coastline-{i}' for i in range(len(parts))], 'subtype': 'coastline',
                                        'class': 'coastline', 'src': 'OpenStreetMap'})], ignore_index=True)
        g = np.concatenate([g, parts])
    return d, g

@functools.cache
def extent():
    """The region's tiles with 1.5 km around them, and the first extract's box; no holes."""
    box = gpd.GeoSeries([shapely.segmentize(shapely.box(*FIRST), 0.005)], crs=4326).to_crs(CRS).values
    t = np.array([parse(t) for t in region()])
    g = shapely.union_all([*shapely.transform(box, lambda xy: xy + SHIFT['osm']), *shapely.box(*(t-MARGIN).T, *(t+SRC+MARGIN).T)])
    return shapely.union_all([shapely.Polygon(p.exterior) for p in shapely.get_parts(g)])

def span(r):
    a, b = r['between'] or (None, None)
    return (0 if a is None else a), (1 if b is None else b)

def at(rules, m, key='value'):
    for r in rules or []:
        a, b = span(r)
        if a <= m <= b: return r[key]

def oneway(rules, m):
    """+1 = traffic only along the line, -1 = only against it, 0 = both ways. Rules for one vehicle type or time of day don't count."""
    shut = {w['heading'] for r in rules or [] if r['access_type'] == 'denied' and (w := r['when'] or {}).get('heading')
            and not any(v for k, v in w.items() if k != 'heading') and span(r)[0] <= m <= span(r)[1]}
    return {('backward',): 1, ('forward',): -1}.get(tuple(shut), 0)

def split(t):
    """Road/rail: cut each segment wherever a linear-referenced rule starts or ends, then flatten the rules."""
    path, cols, extra = TYPES[t]
    raw = connect().sql(f"""select id,{cols},sources[1].dataset as src,st_aswkb(geometry) wkb
        from read_parquet('{BASE}{path}/*') where {where(extra)} order by id""").to_arrow_table().to_pylist()
    ll = gpd.GeoSeries.from_wkb([bytes(r.pop('wkb')) for r in raw], crs=4326)
    g = shapely.transform(ll.to_crs(CRS).values, lambda xy: xy + SHIFT['osm'])
    k = near(g, ll.values); raw, g = [r for r, i in zip(raw, k) if i], g[k]
    road = t == 'roads'
    flagkey = 'road_flags' if road else 'rail_flags'
    flags = ['is_bridge', 'is_tunnel'] + (['is_link', 'is_covered', 'is_indoor', 'is_under_construction', 'is_abandoned'] if road
                                          else ['is_abandoned', 'is_disused', 'is_under_construction', 'is_passenger', 'is_freight'])
    keys = [flagkey, 'level_rules', 'width_rules', 'subclass_rules'] + (['road_surface'] if road else [])
    rows, geoms = [], []
    for r, line in zip(raw, g):
        names = r.pop('names') or {}
        nrules = [n for n in names.get('rules') or [] if n['variant'] == 'common' and not n['language'] and n['between']]
        cuts = {0.0, 1.0}
        for rules in [r.get(k) for k in keys] + [nrules]:
            for x in rules or []: cuts.update(span(x))
        cuts = sorted(cuts)
        keep = [cuts[0]]
        for c in cuts[1:]:
            if c - keep[-1] > 1e-6: keep.append(c)
        keep[-1] = 1.0
        for a, b in zip(keep, keep[1:]):
            m = (a + b) / 2
            on = {v for x in r[flagkey] or [] if span(x)[0] <= m <= span(x)[1] for v in x['values']}
            row = {'id': r['id'], 'start': a, 'end': b, 'class': r['class'],
                   'subclass': at(r['subclass_rules'], m) or r['subclass'],
                   'name': at(nrules, m, 'value') or names.get('primary'),
                   'width': at(r['width_rules'], m), 'level': at(r['level_rules'], m) or 0, 'src': r['src']}
            if road: row['surface'] = at(r['road_surface'], m); row['oneway'] = oneway(r['access_restrictions'], m)
            row.update({f: f in on for f in flags})
            rows.append(row)
            geoms.append(line if (a, b) == (0, 1) else substring(line, a, b, normalized=True))
    return pd.DataFrame(rows), geoms

STREET = ('residential', 'living_street', 'unclassified', 'tertiary', 'secondary')
def grounded(d, g):
    """A layer above 0 on a whole street of more than 140 m that is no bridge only says that a pipe or a creek passes under it somewhere (Uplands Way, Panorama Drive): it lies on the ground. Where it does stand in the air the scan tells (bridges/decks.py, unmapped)."""
    k = (d.level > 0) & ~d.is_bridge & ~d.is_tunnel & ~d.is_link & d['class'].isin(STREET) & (shapely.length(np.asarray(g, object)) > 140); d.loc[k, 'level'] = 0; return d

def run(t):
    d, g = split(t) if t in ('roads', 'rail') else fetch(t)
    if t == 'roads': d = grounded(d, g)
    if t == 'roads': d['oneway'] = d.oneway.astype('int8')
    out = NEW/f'osm_{t}.parquet'
    gpd.GeoDataFrame(d, geometry=np.asarray(g), crs=CRS).to_parquet(out, write_covering_bbox=True)
    print(t, len(d), 'rows,', d['id'].nunique(), 'features', flush=True)

if __name__ == '__main__':
    NEW.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'all':
        with ProcessPoolExecutor(2) as p: list(p.map(run, TYPES))
    else: run(sys.argv[1])
