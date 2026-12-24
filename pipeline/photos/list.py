"""Which street photos Mapillary has where shops stand close together -> data/work/photos/list/TOWNS.parquet (positions and camera data only; pick.py chooses, get.py fetches).
usage: python -m pipeline.photos.list TOWN[,TOWN...] [SINCE]     towns as in common/region.json; since 2022-06-01 unless said otherwise"""
import json, sys, numpy as np, pandas as pd, geopandas as gpd, shapely
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from pipeline.common.grid import SRC, WORK
from pipeline.common.region import town
from pipeline.photos.get import fetch, TOKEN
BACK, TO = Transformer.from_crs(26910, 4326, always_xy=True), Transformer.from_crs(4326, 26910, always_xy=True); K, LEAST = 160, 3      # metres of a box; shops in and around it
F = 'id,captured_at,geometry,computed_geometry,compass_angle,computed_compass_angle,camera_type,is_pano,width,height,sequence,quality_score,computed_rotation,camera_parameters,on_foot'
DOOR = {'restaurant', 'cafe', 'fast_food', 'bank', 'pub', 'bar', 'pharmacy', 'dentist', 'doctors', 'clinic'}

def boxes(towns):
    n = gpd.read_parquet(WORK/'vec/osm_names.parquet', columns=['tags', 'geometry']); t = [json.loads(x) for x in n.tags]; n = n[[('shop' in q or q.get('amenity') in DOOR) and 'name' in q for q in t]]
    c = shapely.get_coordinates(shapely.centroid(np.r_[n.geometry.values, gpd.read_parquet(WORK/'vec/towns_places.parquet').geometry.values])); c = c[[town(f'{int(x//SRC*SRC)}_{int(y//SRC*SRC)}') in towns for x, y in c]]
    u, m = np.unique((c//K).astype(int), axis=0, return_counts=True); return [tuple(map(int, q)) for q in u[m >= LEAST]]

def ask(q, since):
    i, j = q; w, s = BACK.transform(i*K, j*K); e, n = BACK.transform(i*K+K, j*K+K); rows = []
    try: got = json.loads(fetch(f'https://graph.mapillary.com/images?fields={F}&limit=2000&start_captured_at={since}T00:00:00Z&bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}', {'Authorization': 'OAuth '+TOKEN.read_text().strip()})).get('data', [])
    except RuntimeError as x: return str(x)
    for a in got:
        x, y = TO.transform(*(a.get('computed_geometry') or a['geometry'])['coordinates'])
        rows.append(dict(id=a['id'], t=pd.Timestamp(a['captured_at'], unit='ms'), x=x, y=y, head=a.get('computed_compass_angle', a.get('compass_angle')), fixed='computed_geometry' in a, pano=bool(a.get('is_pano')), w=a.get('width'), h=a.get('height'),
                         seq=a.get('sequence'), q=a.get('quality_score'), rot=a.get('computed_rotation'), cam=a.get('camera_type'), par=a.get('camera_parameters'), foot=a.get('on_foot')))
    return rows

if __name__ == '__main__':
    towns = sys.argv[1].split(','); since = sys.argv[2] if len(sys.argv) > 2 else '2022-06-01'; B = boxes(towns)
    with ThreadPoolExecutor(10) as P: got = list(P.map(lambda q: ask(q, since), B))
    bad = [g for g in got if isinstance(g, str)]; d = pd.DataFrame([r for g in got if not isinstance(g, str) for r in g]).drop_duplicates('id'); f = WORK/'photos/list'/f'{"_".join(towns)}.parquet'; d.to_parquet(f)
    print(len(B), 'boxes,', len(bad), 'failed', bad[:2], '|', len(d), 'photos', d.t.dt.year.value_counts().sort_index().to_dict(), 'round ones', int(d.pano.sum()), 'with exact place', int(d.fixed.sum()), '| boxes without any', sum(g == [] for g in got))
