"""Doors and names from OpenStreetMap -> data/work/vec/osm_names.parquet: python -m pipeline.osm_detail.names
Columns: id, kind ('entrance=main', 'shop=bakery', 'building=hotel', 'tourism=artwork' ...), name, tags (JSON), geometry (EPSG:26910, shifted; ways as their outline). Writes to data/work/vec/new; `python -m pipeline.overture.swap` compares and puts it in place."""
import json, geopandas as gpd, shapely
from pipeline.common.grid import CRS, SHIFT
from pipeline.osm_detail.ask import elements
from pipeline.overture.extract import NEW, extent
KEYS = ('entrance', 'shop', 'amenity', 'office', 'tourism', 'craft', 'healthcare', 'leisure', 'historic', 'man_made', 'railway', 'public_transport', 'club', 'building', 'building:part')
Q = '[out:json][timeout:170][bbox:BOX];(node[entrance];node[door];nwr[name][~"^(shop|amenity|office|tourism|craft|healthcare|leisure|historic|man_made|club|building|railway|public_transport)$"~"."];nwr[tourism=artwork];nwr[historic~"memorial|monument|statue"];);out tags geom;'
rows = []
for e, first in elements('names', Q):
    t = e.get('tags', {}); k = next((k for k in KEYS if k in t), None); kind = f'{k}={t[k]}' if k else 'door='+t.get('door', '')
    if e['type'] == 'node': g = shapely.Point(e['lon'], e['lat'])
    else:
        ways = [e['geometry']] if e['type'] == 'way' else [m['geometry'] for m in e.get('members', []) if m.get('role') in ('outer', '') and m.get('geometry')]
        lines = [shapely.LineString([(q['lon'], q['lat']) for q in w if q]) for w in ways if sum(q is not None for q in w) > 1]
        if not lines: continue
        polys = shapely.get_parts(shapely.polygonize(lines)); g = shapely.union_all(polys) if len(polys) else shapely.union_all(lines)
    rows.append((f"{e['type'][0]}{e['id']}", kind, t.get('name'), json.dumps(t), first, g))
g = gpd.GeoDataFrame(rows, columns=['id', 'kind', 'name', 'tags', 'first', 'geometry'], crs=4326).to_crs(CRS); g.geometry = g.geometry.translate(*SHIFT['osm'])
g = g[g.pop('first') | g.intersects(extent())]; NEW.mkdir(parents=True, exist_ok=True)
g.to_parquet(NEW/'osm_names.parquet', index=False); print(len(g), g.kind.str.split('=').str[0].value_counts().to_dict(), g.kind[g.kind.str.startswith('entrance')].value_counts().head(8).to_dict())
