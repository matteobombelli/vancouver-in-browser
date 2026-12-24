"""TransLink's timetable of one ordinary weekday: python -m pipeline.life.timetable
In: data/raw/translink_gtfs_*/google_transit.zip (GTFS static, read from the zip, never unpacked). Out, in map metres with OpenStreetMap's shift:
  vec/gtfs_lines.parquet  a row for every way a line takes: ref ('99'), mode (bus, train, ferry, west coast express), sign (what the front says, without the number), to (its destination alone), way (0, 1: direction), stops (ids in order), at (seconds from the first stop),
                          starts (seconds after midnight, all of them, over 86400 = after midnight), hour (24: trips under way through their middle in each hour), night, LineString
  vec/gtfs_stops.parquet  id, code (the number on the pole), name, parent, Point
Terms: TransLink's GTFS terms, accepted by the user on 24 December 2026: the credit and the disclaimer must be shown (viewer: Credits), no marks or logos; the file itself is not passed on."""
import glob, re, zipfile, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import CRS, SHIFT, WORK, ROOT
DAY, WEEKDAY, MODE = '20270113', 'wednesday', {'1': 'train', '2': 'west coast express', '3': 'bus', '4': 'ferry'}
secs = lambda s: s.str.split(':', expand=True).astype(int) @ [3600, 60, 1]
def words(sign, ref):
    """'99 Broadway B-Line/To UBC Exchange' -> what follows the number, and the destination alone."""
    s = re.sub(rf'^0*{re.escape(ref)}\s+', '', str(sign)).strip(); to = s.split('/')[-1].strip(); return s.replace('/', ' / '), re.sub(r'^to\s+', '', to, flags=re.I)
def main():
    z = zipfile.ZipFile(sorted(glob.glob(str(ROOT/'data/raw/translink_gtfs_*/google_transit.zip')))[-1]); rd = lambda n, **k: pd.read_csv(z.open(n+'.txt'), dtype=str, **k)
    c, d = rd('calendar'), rd('calendar_dates'); on = set(c[(c.start_date <= DAY) & (c.end_date >= DAY) & (c[WEEKDAY] == '1')].service_id); d = d[d.date == DAY]; on = on | set(d[d.exception_type == '1'].service_id)
    on -= set(d[d.exception_type == '2'].service_id); r = rd('routes'); t = rd('trips'); t = t[t.service_id.isin(on)].merge(r[['route_id', 'route_short_name', 'route_long_name', 'route_type']], on='route_id'); t = t[t.route_type.isin(list(MODE))]
    s = pd.concat(q[q.trip_id.isin(set(t.trip_id))] for q in rd('stop_times', usecols=['trip_id', 'departure_time', 'stop_id', 'stop_sequence'], chunksize=600_000)); s['t'] = secs(s.departure_time); s['n'] = s.stop_sequence.astype(int); s = s.sort_values(['trip_id', 'n'])
    g = s.groupby('trip_id'); t = t.merge(pd.DataFrame({'stops': g.stop_id.agg(tuple), 'times': g.t.agg(tuple)}), left_on='trip_id', right_index=True)
    h = rd('shapes'); h = h[h.shape_id.isin(set(t.shape_id))]; h['k'] = h.shape_pt_sequence.astype(int); h = h.sort_values(['shape_id', 'k']); p = gpd.GeoSeries(gpd.points_from_xy(h.shape_pt_lon.astype(float), h.shape_pt_lat.astype(float)), crs=4326).to_crs(CRS).translate(*SHIFT['osm'])
    lines = {k: shapely.LineString(np.c_[p.x.values[i], p.y.values[i]]) for k, i in h.reset_index(drop=True).groupby('shape_id').indices.items() if len(i) > 1}
    t['ref'] = t.route_short_name.fillna(t.route_long_name).str.replace(r'^0+(?=\d)', '', regex=True); out = []
    for (ref, way, sign, shape, stops), q in t.groupby(['ref', 'direction_id', 'trip_headsign', 'shape_id', 'stops'], sort=False):
        T = np.array(q.times.tolist()); a = np.median(T-T[:, :1], 0).astype(int); mid = T[:, 0]+a[-1]//2; full, to = words(sign, ref)
        out.append(dict(ref=ref, mode=MODE[q.route_type.iloc[0]], name=q.route_long_name.iloc[0], sign=full, to=to, way=int(way), shape=shape, stops=list(stops), at=a.tolist(), starts=sorted(T[:, 0].tolist()), hour=np.bincount(mid//3600 % 24, minlength=24).tolist(), night=ref[0] == 'N', geometry=lines.get(shape)))
    L = gpd.GeoDataFrame(out, geometry='geometry', crs=CRS); L.to_parquet(WORK/'vec/gtfs_lines.parquet')
    q = rd('stops'); q = q[q.stop_id.isin({x for k in L.stops for x in k})]; P = gpd.GeoDataFrame(dict(id=q.stop_id.values, code=q.stop_code.values, name=q.stop_name.values, parent=q.parent_station.values), geometry=gpd.points_from_xy(q.stop_lon.astype(float), q.stop_lat.astype(float)), crs=4326).to_crs(CRS); P.geometry = P.geometry.translate(*SHIFT['osm'])
    P.to_parquet(WORK/'vec/gtfs_stops.parquet'); print(len(L), 'ways of', L.ref.nunique(), 'lines,', int(L.starts.map(len).sum()), 'trips,', len(P), 'stops')
if __name__ == '__main__': main()
