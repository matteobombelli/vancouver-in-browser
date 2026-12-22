"""The airfield as polygons: pavement read off the laser scan (asphalt and concrete are darker than grass), markings laid out where the scan shows them.
usage: python -m pipeline.airport.field SRC   -> data/work/K2/SRC_airfield.parquet (geometry, kind = grass, shoulder, taxiway, apron, runway, marking_white, marking_yellow; paint them in this order)"""
import sys, re, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from shapely import LineString, Point, Polygon
from rasterio.features import shapes, rasterize
from rasterio.transform import from_origin
from scipy.ndimage import median_filter, binary_opening, binary_closing, label
from pipeline.common.scan import read
from pipeline.common.grid import WORK, SRC, CRS, parse
OUT, BOX = WORK/'K2', (483500, 5446800, 489600, 5451200)
KINDS = 'grass shoulder taxiway apron runway marking_white marking_yellow'.split()

class Runway:
    """a, b: ends of the pavement; c: how far the painted centre line lies left of a-b; t: thresholds and marks: metres from a, all measured on the scan."""
    def __init__(s, names, a, b, c, thresholds, half, dash, touch, aim):
        s.names, s.thr, s.half, s.dash, s.touch, s.aim = names, thresholds, half, dash, touch, aim
        a, b = np.array(a, float), np.array(b, float); s.L = np.hypot(*(b-a)); s.t = (b-a)/s.L; s.n = np.array([-s.t[1], s.t[0]]); s.a = a+s.n*c
    def at(s, u, v): u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float)); return s.a+u[..., None]*s.t+v[..., None]*s.n
    def rect(s, u0, u1, v0, v1): return Polygon(s.at([u0, u1, u1, u0], [v0, v0, v1, v1]))
RUNWAYS = [Runway(('08R', '26L'), (484774.3, 5448624.9), (488518.1, 5447963.1), -.75, (299, 3592), 33.2, (384.5, 59.45), (150, 300, 600, 750, 900), 400),
           Runway(('08L', '26R'), (485326., 5450292.5), (488414.6, 5449747.), -.05, (26, 3057), 32.1, (109.5, 60.25), (150, 300, 600, 750, 900), 400),
           Runway(('13', '31'), (485347.3, 5449720.6), (486752.4, 5447924.3), .5, (28, 2253), 31., (128, 61.3), (158, 462, 612, 765, 917), 311)]
TAXI = 11.5                                             # half the width between a taxiway's edge lines

GLYPH = {'0': [[(0, 1), (0, 8), (1, 9), (4, 9), (5, 8), (5, 1), (4, 0), (1, 0), (0, 1)]], '1': [[(1.2, 7.4), (2.8, 9), (2.8, 0)]], '2': [[(0, 7.6), (1, 9), (4, 9), (5, 8), (5, 6), (0, .4), (5.3, .4)]],
         '3': [[(0, 8), (1, 9), (4, 9), (5, 8), (5, 5.6), (4, 4.7), (2, 4.7)], [(4, 4.7), (5, 3.8), (5, 1), (4, 0), (1, 0), (0, 1)]], '6': [[(5, 8), (4, 9), (1, 9), (0, 8), (0, 1), (1, 0), (4, 0), (5, 1), (5, 4), (4, 5), (0, 5)]],
         '8': [[(1, 0), (4, 0), (5, 1), (5, 3.8), (4, 4.7), (1, 4.7), (0, 3.8), (0, 1), (1, 0)], [(1, 4.7), (0, 5.6), (0, 8), (1, 9), (4, 9), (5, 8), (5, 5.6), (4, 4.7)]], 'L': [[(0, 9.4), (0, .4), (5.4, .4)]],
         'R': [[(0, 0), (0, 9), (4, 9), (5, 8), (5, 5.4), (4, 4.5), (0, 4.5)], [(2.4, 4.5), (5, -.4)]]}
def text(word, w, h, bold):
    """Polygons of a word centred on (0, 0), letters w x h."""
    out = []
    for k, c in enumerate(word):
        q = [LineString([(x/5*w+(k-(len(word)-1)/2)*w*1.55-w/2, y/9*h-h/2) for x, y in l]).buffer(bold/2, cap_style='flat', join_style='mitre') for l in GLYPH[c]]; out.append(shapely.union_all(q))
    return out

def markings(r):
    """White paint of one runway, by the Canadian standard (TP 312), sized and placed as scanned."""
    P = []; t0, t1 = r.thr; add = lambda u0, u1, v0, v1: P.append(r.rect(u0, u1, v0, v1))
    for s in (-1, 1): add(t0, t1, s*30.1-.45, s*30.1+.45)
    u = r.dash[0]
    while u < t1-85: add(u, u+30.5, -.45, .45); u += r.dash[1]
    for k, (T, d) in enumerate(((t0, 1), (t1, -1))):
        f = lambda x0, x1, v0, v1: add(*sorted((T+d*x0, T+d*x1)), v0, v1)
        f(0, 3, -30, 30)
        for j in range(8):
            for s in (-1, 1): v = 1.8*(2*j+1)+.9*(j > -1); f(6.5, 36.5, *sorted((s*(v-.9), s*(v+.9))))
        name = r.names[k]; num, side = name[:2], name[2:]; o = 1 if k == 0 else -1; along = 44
        for word in ([side] if side else [])+[num]:
            for g in text(word, 6, 15, 1.5):          # up in the glyph = the way one lands
                P.append(shapely.transform(g, lambda c: r.at(T+d*(along+7.5+c[:, 1]), -o*c[:, 0])))
            along += 19
        for x in r.touch:
            for s in (-1, 1): f(x, x+23, *sorted((s*9, s*12)))
        for s in (-1, 1): f(r.aim, r.aim+46, *sorted((s*9, s*19)))
        room = t0 if k == 0 else r.L-t1                  # arrows on what lies before a displaced threshold
        for x in np.arange(room-32, 40, -62):
            f(-x, -x+30, -.45, .45); tip = r.at(T-d*(x-38), 0); P += [Polygon([tip, r.at(T-d*(x-28), s*3.2), r.at(T-d*(x-30), s*.4)]) for s in (-1, 1)]
    return [p for p in P if p.area > .01]

@lru_cache(1)
def osm():
    g = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet'); g = g[g['subtype'].eq('airport') & g.intersects(shapely.box(*BOX))]
    lines = [p for p in g.geometry[g['class'].isin(['taxiway', 'taxilane'])] if p.geom_type == 'LineString']; aprons = [p for p in shapely.get_parts(g.geometry[g['class'].eq('apron')].values)]
    field = max((p for p in g.geometry[g['class'].eq('international_airport')]), key=lambda p: p.area); b = gpd.read_parquet(WORK/'vec/osm_buildings.parquet'); b = b[b.intersects(field)]
    return lines, aprons, field, shapely.union_all(b.geometry.values)
@lru_cache(1)
def zone():
    """Where dark ground is airfield, not a street, a car park or bare earth."""
    lines, aprons, field, houses = osm(); A = shapely.union_all(aprons)
    return shapely.union_all([*[r.rect(0, r.L, -48, 48) for r in RUNWAYS], *shapely.buffer(lines, 36), A.buffer(18), A.buffer(75).buffer(-75)]).intersection(field.buffer(5)).difference(houses.buffer(.5))
def polygons(mask, e0, n1): return shapely.union_all([shapely.geometry.shape(s) for s, v in shapes(mask.astype('u1'), mask, 8, from_origin(e0, n1, 1, 1)) if v])
def pavement(box):
    """(pavement, grass) in a box, from the scan's brightness on the ground: 1 m cells, north up."""
    e0, n0, e1, n1 = box; H, W = int(n1-n0), int(e1-e0); p = read(tuple(box), only=(1, 2, 0)); i = np.clip((n1-p.y).astype(int), 0, H-1); k = i*W+np.clip((p.x-e0).astype(int), 0, W-1); n = np.bincount(k, minlength=H*W)
    I = (np.bincount(k, p.intensity.astype(float), H*W)/np.maximum(n, 1)).reshape(H, W); seen = n.reshape(H, W) > 0; I = median_filter(np.where(seen, I, 45000), 5); dark = I < 50300
    z = zone().intersection(shapely.box(*box)); inside = rasterize([z], (H, W), transform=from_origin(e0, n1, 1, 1)).astype(bool) if not z.is_empty else np.zeros((H, W), bool)
    q = shapely.box(*box); base = [g for g in [*[r.rect(0, r.L, -r.half, r.half) for r in RUNWAYS], *shapely.buffer(osm()[0], TAXI+1), *osm()[1]] if g.intersects(q)]
    sure = rasterize(base, (H, W), transform=from_origin(e0, n1, 1, 1)).astype(bool) if base else np.zeros((H, W), bool)
    m = binary_closing(np.pad(binary_opening(dark, iterations=2) | sure, 6), iterations=4)[6:-6, 6:-6] & inside
    tidy = lambda g, a, b: shapely.union_all([p for p in shapely.get_parts(shapely.simplify(g.buffer(1.5, quad_segs=3).buffer(-3, quad_segs=3).buffer(1.5, quad_segs=3), .45)) if p.area > a and p.geom_type == 'Polygon']+[Polygon()]) if not g.is_empty else g
    full = tidy(polygons(m, e0, n1), 250, 0); full = shapely.union_all([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 90]) for p in shapely.get_parts(full)]) if not full.is_empty else full
    bare = label(~m & dark)[0]; small = np.bincount(bare.ravel()) < 900; small[0] = False; lawn = (~dark | small[bare]) & ~m; f = osm()[2]      # worn or wet patches in the lawn are lawn.intersection(q); lawn &= rasterize([f], (H, W), transform=from_origin(e0, n1, 1, 1)).astype(bool) if not f.is_empty else False
    return full, tidy(polygons(lawn, e0, n1), 150, 0).difference(full)

def smooth(l, r=6): return shapely.transform(l, lambda c: c) if l.length < 2*r else LineString(np.array(l.simplify(.15).coords))
def bands(lines, off, w):
    """Stripes of width w along lines, `off` to their left."""
    return [g.buffer(w/2, cap_style='flat', join_style='mitre') for l in lines for g in shapely.get_parts(l.parallel_offset(abs(off), 'left' if off > 0 else 'right') if off else l) if g.length > .5]
def holds():
    """Holding positions: (point, direction towards the runway) wherever a taxiway line comes near a runway, at the distance where the scan shows the painted bar (100 to 118 m), else 107 m."""
    out = []
    for l in osm()[0]:
        for r in RUNWAYS:
            d = np.arange(0, l.length, 1.); c = shapely.get_coordinates(shapely.line_interpolate_point(l, d)); q = c-r.a; u, v = q@r.t, q@r.n; ok = (u > -40) & (u < r.L+40); D = 107 if r.names[0] != '13' else 92; a = np.abs(v)-D
            for k in np.flatnonzero((a[:-1]*a[1:] <= 0) & ok[1:]):
                w = c[min(k+3, len(c)-1)]-c[max(k-3, 0)]; w = w/max(np.hypot(*w), 1e-6); s = -np.sign(v[k]); toward = w if (w@r.n)*s > 0 else -w
                if abs(toward@r.n) > .3 and all(np.hypot(*(c[k]-o[0])) > 12 for o in out): out.append((c[k], toward))
    return out
@lru_cache(1)
def paint():
    """(white, yellow) paint of the whole airfield."""
    lines, aprons, field, houses = osm(); white = [p for r in RUNWAYS for p in markings(r)]
    strips = shapely.union_all([r.rect(-5, r.L+5, -31.5, 31.5) for r in RUNWAYS]); rings = shapely.union_all(aprons)
    L = [g for g in shapely.get_parts(shapely.line_merge(shapely.union_all([smooth(l) for l in lines]))) if g.geom_type == 'LineString']
    yellow = bands(L, 0, .3); core = shapely.union_all(shapely.buffer(L, TAXI)).buffer(16).buffer(-16); edge = core.boundary.difference(strips.buffer(1)).difference(rings.buffer(2)).difference(houses.buffer(20))
    E = [g for g in shapely.get_parts(shapely.line_merge(edge)) if g.length > 8]; yellow += bands(E, .2, .15)+bands(E, -.2, .15)
    for c, t in holds():                                  # two solid lines on the side one waits, two broken ones towards the runway
        n = np.array([-t[1], t[0]]); bar = lambda x, v0, v1: Polygon([c+t*(x-.15)+n*v0, c+t*(x+.15)+n*v0, c+t*(x+.15)+n*v1, c+t*(x-.15)+n*v1])
        yellow += [bar(x, -TAXI, TAXI) for x in (0, .6)]+[bar(x, v, v+.9) for x in (1.2, 1.8) for v in np.arange(-TAXI, TAXI-.5, 1.8)]
    for a in aprons:                                      # broken white line round each apron: vehicles stay behind it
        if a.area > 6000: g = a.exterior.simplify(.5); white += [shapely.ops.substring(g, d, d+3).buffer(.1, cap_style='flat') for d in np.arange(0, g.length, 6)]
    return white, yellow

def build(src):
    e0, n0 = parse(src); tile = shapely.box(e0, n0, e0+SRC, n0+SRC); rows = []
    if not tile.intersects(osm()[2]): return gpd.GeoDataFrame({'kind': []}, geometry=[], crs=CRS)
    full, lawn = pavement((e0-20, n0-20, e0+SRC+20, n0+SRC+20)); lines, aprons, _, _ = osm(); near = [l for l in lines if l.intersects(tile.buffer(60))]
    run = shapely.union_all([r.rect(0, r.L, -r.half, r.half) for r in RUNWAYS]); ap = shapely.union_all(aprons).buffer(6).intersection(full).difference(run)
    core = shapely.union_all(shapely.buffer(near, TAXI)).buffer(16).buffer(-16).intersection(full).difference(run)
    # paved ground far from any taxiway line belongs to the aprons, near one it is that taxiway's shoulder
    rest = full.difference(run).difference(ap); wide = rest.difference(shapely.union_all([*shapely.buffer(near, 34), *[r.rect(-60, r.L+60, -70, 70) for r in RUNWAYS]])).buffer(-6).buffer(6)
    for k, g in (('grass', lawn), ('shoulder', rest.difference(wide)), ('taxiway', core.difference(ap)), ('apron', shapely.union_all([ap, wide])), ('runway', run)):
        rows += [(k, p) for p in shapely.get_parts(g.intersection(tile)) if p.geom_type == 'Polygon' and p.area > 1]
    for k, l in zip(('marking_white', 'marking_yellow'), paint()): rows += [(k, p) for g in l if g.intersects(tile) for p in shapely.get_parts(g.intersection(tile)) if p.geom_type == 'Polygon']
    return gpd.GeoDataFrame({'kind': [k for k, _ in rows]}, geometry=[p for _, p in rows], crs=CRS)
if __name__ == '__main__':
    g = build(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); g.to_parquet(OUT/f'{sys.argv[1]}_airfield.parquet'); print(sys.argv[1], g.assign(a=g.area).groupby('kind').a.agg(['count', 'sum']).round().to_dict('index'))
