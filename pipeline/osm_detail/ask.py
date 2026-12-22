"""What OpenStreetMap holds in the region, through overpass-api.de; the answers are kept in data/work/osm_detail."""
import json, time, urllib.error, urllib.parse, urllib.request, geopandas as gpd
from pipeline.common.grid import CRS, WORK
from pipeline.overture.extract import extent
DIR = WORK/'osm_detail'
def elements(name, query):
    """[(element, first)]. region_<name>.json is the answer for the whole region (delete it to ask again). Where <name>.json, the first answer for the city alone, still exists,
    its elements come first and as they were, so that nothing in the city is lost or renamed; `first` marks them."""
    p = DIR/f'region_{name}.json'
    if not p.exists():
        w, s, e, n = gpd.GeoSeries([extent()], crs=CRS).to_crs(4326).total_bounds; DIR.mkdir(parents=True, exist_ok=True)
        q = query.replace('BOX', f'{s:.4f},{w:.4f},{n:.4f},{e:.4f}').encode()
        for k in range(12):
            try: a = urllib.request.urlopen(urllib.request.Request('https://overpass-api.de/api/interpreter', b'data='+urllib.parse.quote(q).encode(), {'User-Agent': 'city-map-builder'}), timeout=300).read(); break
            except urllib.error.HTTPError as x:
                if x.code not in (429, 502, 503, 504) or k == 11: raise                  # busy: wait twice as long each time, as the server asks; anything else is a refusal
                print('server busy', x.code, flush=True); time.sleep(min(15*2**k, 240))
        assert 'remark' not in json.loads(a), json.loads(a)['remark']; p.write_bytes(a)
    old = json.loads((DIR/f'{name}.json').read_text())['elements'] if (DIR/f'{name}.json').exists() else []; have = {(e['type'], e['id']) for e in old}
    return [(e, True) for e in old]+[(e, False) for e in json.loads(p.read_text())['elements'] if (e['type'], e['id']) not in have]
