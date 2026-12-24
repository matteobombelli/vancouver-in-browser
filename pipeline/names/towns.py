"""House numbers for the towns that publish none (City of North Vancouver, Richmond, the land round UBC): python -m pipeline.names.towns, once for the region
-> data/work/vec/towns_addresses.parquet, laid out like city_property_addresses, a point in every bigger building there. `real` where a shop's address in OpenStreetMap or Overture says so;
the rest is INVENTED: it carries on from the nearest known numbers at the pace of that town's street grid, odd and even on the sides where they usually are."""
import json, re, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import CRS, WORK
from pipeline.names.text import street
vec = lambda n, **k: gpd.read_parquet(WORK/f'vec/{n}.parquet', **k)
HAVE = ['DNV', '']                                                   # the District's own list is complete; so is Burnaby's, for whatever stands in it
LEAST = 55                                                           # m2: smaller ones are sheds

def known(S):
    """Numbers that are certain -> point, number, row of the street line."""
    o = pd.concat([vec('osm_names', columns=['tags', 'geometry']), vec('towns_places', columns=['tags', 'geometry'])]); t = [json.loads(a) if isinstance(a, str) else {} for a in o.tags]
    num = np.array([int(m[0]) if (m := re.match(r'\d+', str(a.get('addr:housenumber', '')))) else 0 for a in t]); st = np.array([street(a.get('addr:street', '')) for a in t], object); k = num > 0; p, num, st = shapely.centroid(o.geometry.values[k]), num[k], st[k]
    i, j = shapely.STRtree(S.geometry.values).query_nearest(p, max_distance=120); same = st[i] == S.st.to_numpy()[j]; i, u = np.unique(i[same], return_index=True); return p[i], num[i], j[same][u]

def main():
    S = vec('towns_streets'); S = S[S.name.fillna('').ne('') & S.cls.ne('motorway')].reset_index(drop=True); S['st'] = S.name.map(street); ends = lambda a: shapely.get_coordinates(shapely.get_point(S.geometry.values, a)); e = ends(-1)-ends(0); axis = np.where(np.abs(e[:, 0]) > np.abs(e[:, 1]), 0, 1)
    front = S.st.str.extract(r'^([EW])\b')[0].fillna('').to_numpy(); kind = np.array([f'{t} {a} {f}' for t, a, f in zip(S.town, axis, front)], object); p, num, j = known(S); xy = shapely.get_coordinates(p); town = kind[j]
    def beside(q, j):
        """Which side of its street a point is on: north or east = 1."""
        l = S.geometry.values[j]; c = shapely.get_coordinates(shapely.line_interpolate_point(l, shapely.line_locate_point(l, shapely.points(q)))); return (q-c)[np.arange(len(q)), 1-axis[j]] > 0
    side = beside(xy, j); pace, odd = {}, {}
    for k in np.unique(town):
        m = np.flatnonzero(town == k); a = axis[j[m[0]]]; s = S.st.to_numpy()[j[m]]; r = [(num[u]-num[v])/(xy[u, a]-xy[v, a]) for x in np.unique(s) for g in [m[s == x]] for u in g for v in g if xy[u, a]-xy[v, a] > 150]
        if len(r) > 5: pace[k] = np.median(r)
        for b in (0, 1): q = m[side[m] == b]; odd[k, b] = (num[q] % 2).mean() > .5 if len(q) > 4 else bool(b)
    print('numbers per 100 m', {k: round(v*100) for k, v in pace.items()})
    b = vec('osm_buildings', columns=['class', 'geometry']); b = b[(b.area > LEAST) & ~b['class'].isin(['garage', 'garages', 'shed', 'roof', 'parking', 'greenhouse', 'carport', 'hut'])]; q = shapely.point_on_surface(b.geometry.values)
    i, r = shapely.STRtree(S.geometry.values).query_nearest(b.geometry.values, max_distance=50, all_matches=False); k = ~S.town.isin(HAVE).to_numpy()[r] & S.zone.ne('campus').to_numpy()[r] & ~shapely.contains(shapely.union_all(vec('by_boundary').geometry.values), q[i]); i, r = i[k], r[k]; c = shapely.get_coordinates(q[i]); out = np.zeros(len(i), int); sd = beside(c, r)
    for k in np.unique(kind[r]):
        m = np.flatnonzero(kind[r] == k); have = np.flatnonzero(town == k) if k in pace else np.zeros(0, int)
        if len(have) < 5: continue
        a = axis[r[m[0]]]; near = lambda v: np.c_[v[:, a], v[:, 1-a]*.4]; _, h = cKDTree(near(xy[have])).query(near(c[m]), k=3); h = have[h]; out[m] = np.median(num[h]+pace[k]*(c[m][:, None, a]-xy[h][..., a]), 1).round().clip(1)
        out[m] += (out[m] % 2 != np.array([odd[k, int(x)] for x in sd[m]])).astype(int)
    f = WORK/'vec/towns_addresses.parquet'                           # an invented number once given stays: a new town must not renumber the others (without the table all are made afresh)
    if f.exists(): o = gpd.read_parquet(f); o = o[~o.real]; d, h = cKDTree(np.c_[o.geometry.x, o.geometry.y]).query(c); at = d < .01; at &= S.st.to_numpy()[r] == o.std_street.to_numpy()[h]; out[at] = o.civic_number.to_numpy()[h[at]]
    t = shapely.STRtree(b.geometry.values[i]); a, h = t.query(p, predicate='within'); real = np.zeros(len(i), bool); real[h] = True; out[h] = num[a]; st = S.st.to_numpy()[r].copy(); st[h] = S.st.to_numpy()[j[a]]; seen = set()      # a recorded number wins
    for n in np.lexsort((~real,)):                                   # no number twice in a street
        while out[n] and (st[n], out[n]) in seen and not real[n]: out[n] += 2
        seen.add((st[n], out[n]))
    m = out > 0; g = gpd.GeoDataFrame(dict(civic_number=out[m], std_street=st[m], real=real[m]), geometry=q[i][m], crs=CRS); g.to_parquet(WORK/'vec/towns_addresses.parquet', index=False, write_covering_bbox=True); print('towns_addresses', len(g), 'recorded', int(g.real.sum()))
if __name__ == '__main__': main()
