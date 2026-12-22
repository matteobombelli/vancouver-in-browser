"""Small things Overture leaves out of OpenStreetMap -> data/work/vec/osm_detail.parquet: python -m pipeline.osm_detail.fetch
Columns: id, kind ('trolley_wire', 'power=pole', 'highway=bus_stop'...), tags (JSON), geometry (EPSG:26910, shifted). Delete data/work/osm_detail/raw.json to refetch."""
import json, pathlib, urllib.parse, urllib.request, geopandas as gpd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK
RAW = WORK/'osm_detail/raw.json'
KEYS = ('power', 'man_made', 'advertising', 'highway', 'amenity', 'building')
if not RAW.exists():
    RAW.parent.mkdir(parents=True, exist_ok=True); q = pathlib.Path(__file__).with_name('query.txt').read_bytes()
    RAW.write_bytes(urllib.request.urlopen(urllib.request.Request('https://overpass-api.de/api/interpreter', b'data='+urllib.parse.quote(q).encode(), {'User-Agent': 'city-map-builder'}), timeout=120).read())
rows = []
for e in json.loads(RAW.read_text())['elements']:
    t = e.get('tags', {})
    if e['type'] == 'relation': continue
    if any(k.startswith('trolley_wire') and v != 'no' for k, v in t.items()): kind = 'trolley_wire'
    else:
        k = next((k for k in KEYS if k in t), None); kind = f'{k}={t[k]}' if k else 'other'
    if e['type'] == 'node': g = shapely.Point(e['lon'], e['lat'])
    else:
        p = [(q['lon'], q['lat']) for q in e['geometry'] if q]
        if len(p) < 2: continue
        g = shapely.Polygon(p) if kind.startswith('building') and len(p) > 3 and p[0] == p[-1] else shapely.LineString(p)
    rows.append((e['id'], kind, json.dumps(t), g))
g = gpd.GeoDataFrame(rows, columns=['id', 'kind', 'tags', 'geometry'], crs=4326).to_crs(CRS); g.geometry = g.geometry.translate(*SHIFT['osm'])
g.to_parquet(WORK/'vec/osm_detail.parquet', index=False); print(g.kind.value_counts().head(20).to_string())
