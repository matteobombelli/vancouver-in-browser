"""Where buses, trains and ferries go: OpenStreetMap's route relations -> data/work/vec/osm_routes.parquet, one row per direction of a route:
id, mode, ref, name, frm, to, colour, network, interval; ways (OSM way ids in driving order), stops (node ids in order), geometry (the ways joined up, in driving order).
usage: python -m pipeline.osm_detail.routes"""
import json, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK
from pipeline.osm_detail.ask import elements
Q = '''[out:json][timeout:170][bbox:BOX];
relation[type=route][route~"^(bus|trolleybus|share_taxi|train|subway|light_rail|ferry|funicular|aerialway)$"]->.r;
.r out body qt; (way(r.r);way[route=ferry];); out geom qt; node(r.r); out body qt;'''
if __name__ == '__main__':
    E = [e for e, _ in elements('routes', Q)]; way = {e['id']: e for e in E if e['type'] == 'way' and 'geometry' in e}; node = {e['id']: e for e in E if e['type'] == 'node'}; out = []
    for r in (e for e in E if e['type'] == 'relation'):
        t = r['tags']; ids, xy, stops = [], [], []
        for m in r['members']:
            if m['type'] == 'node' and m['ref'] in node and ('stop' in m['role'] or 'platform' in m['role']): stops.append((m['ref'], m['role']))
            if m['type'] != 'way' or m['ref'] not in way or 'platform' in m['role']: continue
            ids.append(m['ref']); xy.append([(p['lon'], p['lat']) for p in way[m['ref']]['geometry']])
        if not xy: continue
        for i, c in enumerate(xy):                                   # turn every way so that it goes on from the one before
            d = lambda a, b: np.hypot((a[0]-b[0])*.65, a[1]-b[1])
            if i: end = xy[i-1][-1]; flip = d(c[-1], end) < d(c[0], end)
            else: nxt = xy[1] if len(xy) > 1 else [c[-1]]; flip = min(d(c[0], nxt[0]), d(c[0], nxt[-1])) < min(d(c[-1], nxt[0]), d(c[-1], nxt[-1]))
            if flip: xy[i] = c[::-1]
        out.append(dict(id=r['id'], mode=t['route'], ref=t.get('ref'), name=t.get('name'), frm=t.get('from'), to=t.get('to'), colour=t.get('colour'), network=t.get('network'), interval=t.get('interval'), roundtrip=t.get('roundtrip'),
                        ways=ids, stops=[s for s, _ in stops], stop_roles=[k for _, k in stops], geometry=shapely.MultiLineString(xy)))
    used = {w for o in out for w in o['ways']}
    for e in way.values():
        if e.get('tags', {}).get('route') == 'ferry' and e['id'] not in used: t = e['tags']; out.append(dict(id=-e['id'], mode='ferry', ref=t.get('ref'), name=t.get('name'), ways=[e['id']], stops=[], stop_roles=[], geometry=shapely.MultiLineString([[(p['lon'], p['lat']) for p in e['geometry']]])))
    g = gpd.GeoDataFrame(out, geometry='geometry', crs=4326).to_crs(CRS); g.geometry = g.geometry.translate(*SHIFT['osm']); g.to_parquet(WORK/'vec/osm_routes.parquet'); print(g['mode'].value_counts().to_dict())
    s = pd.DataFrame([dict(id=k, lon=v['lon'], lat=v['lat'], **{a: v.get('tags', {}).get(a) for a in ('name', 'ref', 'trolley_wire', 'highway', 'public_transport')}) for k, v in node.items()])
    s = gpd.GeoDataFrame(s.drop(columns=['lon', 'lat']), geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(CRS); s.geometry = s.geometry.translate(*SHIFT['osm']); s.to_parquet(WORK/'vec/osm_route_stops.parquet'); print(len(s), 'stops')
