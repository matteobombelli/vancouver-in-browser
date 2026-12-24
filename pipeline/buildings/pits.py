"""Building sites the scan of 2022 saw dug up and that are finished since: their ground goes straight from edge to edge of the lot (`pit` in common/levels.json).
A site counts where, beside its new building, over 100 m2 of it lie more than 1.5 m off that. After --write rebuild the tiles it names from streets.level on.
usage: python -m pipeline.buildings.pits [--write] SRC [SRC ...]"""
import json, pathlib, sys, numpy as np, geopandas as gpd, rasterio.features as rf, shapely
from rasterio.transform import from_origin
from scipy import ndimage as nd
from pipeline.buildings.renew import change, saved
from pipeline.common.footprints import footprints
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.ground import PAD, raw
FILE = pathlib.Path('pipeline/common/levels.json'); LOTS = [(491400, 5453100, 'Oakridge Park')]          # sites whose lot is far wider than the building the maps draw

def rim(ring, G, src):
    """Heights 1.5-7 m outside the ring, every 4 m along it; where the pit reaches past the lot line, what the rest of that side has. -> points, heights"""
    e0, n0 = parse(src); z = lambda q: nd.map_coordinates(G, [q[:, 1]-n0+PAD, q[:, 0]-e0+PAD], order=1, mode='nearest'); at, on = (shapely.get_coordinates(shapely.line_interpolate_point(ring, np.arange(0, ring.length, 4.)+o)) for o in (0, .5))
    u = (on-at)/np.maximum(np.hypot(*(on-at).T), 1e-6)[:, None]; out = np.c_[u[:, 1], -u[:, 0]]*(1 if ring.is_ccw else -1); h = np.median([z(at+out*k) for k in (1.5, 2.5, 3.5, 5, 7)], 0)
    side = nd.median_filter(h, 19, mode='wrap'); return at, np.where(np.abs(h-side) > 1, side, h)

def dug(g, fp, G, src):
    """m2 of the lot, outside buildings, more than 1.5 m off a surface drawn from edge to edge."""
    e0, n0 = parse(src); x0, y0, x1, y1 = (int(v) for v in g.bounds); j, i = max(x0-e0+PAD-4, 0), max(y0-n0+PAD-4, 0); z = G[i:y1-n0+PAD+5, j:x1-e0+PAD+5]
    burn = lambda q: np.flipud(rf.rasterize(q, z.shape, transform=from_origin(e0-PAD+j-.5, n0-PAD+i+len(z)-.5, 1, 1), dtype='u1')) > 0 if len(q) else np.zeros(z.shape, bool)
    lot = burn([g]); f = z[tuple(nd.distance_transform_edt(lot, return_distances=False, return_indices=True))]
    for _ in range(600): f = np.where(lot, nd.uniform_filter(f, 3), z)
    return int((lot & ~burn(list(fp[shapely.intersects(fp, g)])) & (np.abs(z-f) > 1.5)).sum())

def find(src):
    s, t, box = saved(src); change(t, s, box, set(t.bid)); q = s['note']; q = q[q.state.eq('new') & (shapely.area(q.geometry.values) > 900)]; e0, n0 = parse(src); mine = lambda p: e0 <= p.x < e0+SRC and n0 <= p.y < n0+SRC; G = raw(src); fp = footprints(src).geometry.values
    lots = gpd.read_parquet(WORK/'vec/city_parcels_info.parquet').geometry if any(mine(shapely.Point(p[:2])) for p in LOTS) else None
    sites = [(n.split(', Vancouver')[0] if n else '', max(shapely.get_parts(g), key=shapely.area), dug(g, fp, G, src)) for n, g in zip(q.name.fillna(''), q.geometry) if mine(g.centroid)]+[(n, lots[lots.contains(shapely.Point(x, y))].iloc[0], None) for x, y, n in LOTS if mine(shapely.Point(x, y))]
    for name, g, bad in sites:
        if bad is not None and bad < 100: continue
        e = shapely.Polygon(shapely.get_parts(g)[0].exterior).simplify(.4).buffer(-.3, join_style='mitre'); at, h = rim(e.exterior, G, src)
        if np.ptp(h) > 10: continue                                                     # a lot on a steep slope: its steps are the hill's own
        rel = lambda c: (np.asarray(c)-[491000, 5458000]).round(1).tolist(); print(f'{src} {name or "no address"}: {bad} m2 off, edge {h.min():.1f}..{h.max():.1f} m')
        yield dict(why=f'2022 pit, built over since: {name or "no address"}', pit=1, edge=rel(shapely.get_coordinates(e.exterior)), heights=[[*a, round(float(b), 2)] for a, b in zip(rel(at), h)], decks=[])

if __name__ == '__main__':
    new = [p for src in sys.argv[1:] if src != '--write' for p in find(src)]
    if '--write' in sys.argv:
        text = FILE.read_text(); have = {p['why'] for p in json.loads(text)['places']}; k = text.rindex(']')
        text = text[:k].rstrip()+''.join(',\n  {"why": '+json.dumps(p['why'])+', "pit": 1,\n   "edge": '+json.dumps(p['edge'])+',\n   "heights": '+json.dumps(p['heights'])+', "decks": []}' for p in new if p['why'] not in have)+'\n'+text[k:]; json.loads(text); FILE.write_text(text)
