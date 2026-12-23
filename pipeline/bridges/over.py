"""Roads that run over a street which common/cuts.py put back at its own level, though the map calls them no bridge (Highway 1 at Cassiar, the East-West Connector): the slab above the street carries their asphalt and lines, the street below does not."""
import numpy as np, shapely, shapely.ops
from rasterio.features import shapes
from pipeline.common.grid import SRC, parse
from pipeline.common.ground import height, lids
CAR = {'motorway': 7, 'trunk': 7, 'primary': 7, 'secondary': 6.5, 'tertiary': 5.5, 'residential': 5, 'unclassified': 5}          # half widths with the shoulders
no = lambda t, c: ~t[c].astype(str).eq('True')
def slab(over):
    """The scan's cells as an outline, in metres from the tile's corner."""
    return shapely.union_all([shapely.transform(shapely.geometry.shape(q), lambda c: c-.5) for q, v in shapes(over.astype('uint8'), over) if v]) if over.any() else shapely.Polygon()
def carried(src, roads):
    """roads: osm_roads around the tile. -> the outline of such roads on the slabs, in map metres."""
    g, over = lids(src); e0, n0 = parse(src); A = shapely.transform(slab(over), lambda c: c+[e0, n0]); out = []
    if A.is_empty: return A
    r = roads[roads['class'].isin(CAR) & no(roads, 'is_tunnel') & no(roads, 'is_bridge') & roads.intersects(shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60))]; H = height(src); link = ~no(r, 'is_link')
    on = lambda p: g[int(np.clip(round(p[1]-n0), 0, SRC)), int(np.clip(round(p[0]-e0), 0, SRC))]
    for (c, l), k in r.groupby(['class', link]):
        if not k.intersects(A).any(): continue
        for line in shapely.get_parts(shapely.line_merge(shapely.union_all(k.geometry.values))):
            at = lambda d: shapely.get_coordinates(line.interpolate(np.clip(d, 0, line.length)))[0]
            for q in shapely.get_parts(shapely.intersection(line, A)):
                if q.geom_type != 'LineString' or q.length < 4: continue
                a, b = sorted(line.project(shapely.Point(q.coords[i])) for i in (0, -1))          # a road that comes and goes on the slab's own level lies on it; the street below comes and goes low
                if all(abs(float(H(*(np.array([v]) for v in at(o)))[0])-on(at(i))) < 1.3 for o, i in ((a-5, a+1.5), (b+5, b-1.5))): out.append(shapely.ops.substring(line, a-3, b+3).buffer(4 if l else CAR[c], cap_style='flat'))
    return shapely.union_all(out).buffer(2.5, join_style='mitre').buffer(-2.5, join_style='mitre') if out else shapely.Polygon()
