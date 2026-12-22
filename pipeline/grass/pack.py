"""Ground paint + vectors -> where grass blades grow: one byte per 0.5 m, north up, lossless WebP.
usage: python -m pipeline.grass.pack 490500_5458500   (after pipeline.ground.paint)
byte 0 = bare, else 1 + colour*5 + level-1. Levels: 1 mown lawn, 2 rough grass, 3 planting bed, 4 longer lawn (round trunks and walls),
5 lawn under a tree (fallen leaves). The .json holds the colours: what the ground picture shows there, so blades match it."""
import sys, json, time, numpy as np, geopandas as gpd, shapely
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter, maximum_filter
from pipeline.common.grid import ORIGIN, WORK, OUT, SRC, parse
from pipeline.streets.pack import vectors, surfaces, U
Image.MAX_IMAGE_PIXELS = None
RES, MARGIN = .5, .25
N = int(SRC/RES)

def raster(geoms, e0, n0, touched=False):
    g = [x for x in np.atleast_1d(np.asarray(geoms, object)) if x is not None and not x.is_empty]
    return rasterize(g, (N, N), transform=from_origin(e0, n0+SRC, RES, RES), all_touched=touched, dtype='uint8').astype(bool) if g else np.zeros((N, N), bool)

def forbidden(src):
    """Everything drawn that no blade may stand on (map geometry, before the margin)."""
    load, r = vectors(src); road, closed, walk = surfaces(load, r)
    foot = r[r['class'].isin(['footway', 'path', 'steps', 'pedestrian', 'cycleway', 'service'])]
    half = np.where(foot['class'].eq('service'), 2.4, np.where(foot['class'].eq('cycleway'), 1.6, 1.3))
    water = load('osm_water'); water = water[water.geom_type.str.contains('Polygon')]
    e0, n0 = parse(src); fp = gpd.read_file(WORK/'slice/fp.gpkg', bbox=(e0-60, n0-60, e0+SRC+60, n0+SRC+60))
    return [road, closed, walk, *shapely.buffer(foot.geometry.values, half), *water.geometry, *fp.geometry.make_valid()]

def pack(src):
    e0, n0 = parse(src)
    rgb = np.asarray(Image.open(WORK/'G3/paint'/f'{src}.png').convert('RGB'))              # 0.25 m
    # the ground shader's own test (layers/terrain.ts): green, not too pale, not water
    R, G, B = (rgb[..., i].astype('i2') for i in range(3))
    green = (2*G-R-B)/np.maximum(R+G+B, 1).astype('f4'); veg = (green > .067) & (B < R+4) & (G < 138)
    bare = maximum_filter(~veg, 2*int(MARGIN/.25)+1)
    free = ~bare.reshape(N, 2, N, 2).any((1, 3))
    bad = shapely.buffer(np.asarray(forbidden(src), object), MARGIN, quad_segs=4)
    free &= ~raster(bad, e0, n0, touched=True)

    # colour of the ground, grain smoothed away, 7 of them
    w = gaussian_filter(veg.astype("f4"), 10)
    col = np.stack([gaussian_filter(rgb[..., i].astype('f4')*veg, 10)/np.maximum(w, 1e-3) for i in range(3)], -1)
    col = col.reshape(N, 2, N, 2, 3).mean((1, 3))
    sample = col[free][::max(1, int(free.sum())//100000)].astype('u1')
    pal = Image.fromarray(sample[None]).quantize(7, Image.MEDIANCUT)
    idx = np.asarray(Image.fromarray(col.clip(0, 255).astype('u1')).quantize(palette=pal, dither=Image.Dither.NONE))
    colours = np.array(pal.getpalette()[:21]).reshape(-1, 3)

    level = np.ones((N, N), 'u1')
    planting = veg & (G < 102); level[planting.reshape(N, 2, N, 2).sum((1, 3)) >= 2] = 3
    def areas(name, classes):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g['class'].isin(classes) & g.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))]
        return raster(g.geometry[g.geom_type.str.contains('Polygon')].make_valid().values, e0, n0)
    level[areas('osm_land_use', ['meadow'])] = 2
    level[areas('osm_land_use', ['garden', 'flowerbed']) | areas('osm_land', ['shrub', 'scrub'])] = 3
    # longer along walls and fences of buildings, and round trunks; under crowns the fallen leaves
    fp = gpd.read_file(WORK/'slice/fp.gpkg', bbox=(e0, n0, e0+SRC, n0+SRC))
    edge = raster(shapely.buffer(fp.geometry.make_valid().values, .9), e0, n0)
    head = json.loads((OUT/'trees/trees.json').read_text()); at = {f[0]: f for f in head['fields']}
    T = np.frombuffer((OUT/'trees'/head['file']).read_bytes(), np.dtype({'names': list(at), 'formats': [f[1] for f in at.values()], 'offsets': [f[2] for f in at.values()], 'itemsize': head['stride']}))
    x = head['origin'][0]+T['x']*head['scale']+ORIGIN[0]-e0; y = ORIGIN[1]-(head['origin'][2]+T['z']*head['scale'])-n0
    k = (x > -10) & (x < SRC+10) & (y > -10) & (y < SRC+10); pts = shapely.points(x[k]+e0, y[k]+n0)
    under = raster(shapely.buffer(pts, np.maximum(T['radius'][k]*.1*.9, 1), quad_segs=4), e0, n0)
    trunk = raster(shapely.buffer(pts, .8, quad_segs=4), e0, n0, touched=True)
    level[under & (level == 1)] = 5
    level[(edge | trunk) & ((level == 1) | (level == 5))] = 4

    out = np.where(free, 1+idx*5+level-1, 0).astype('u1')
    d = OUT/'grass'; d.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(d/f'{src}.webp', lossless=True, quality=100, method=6, exact=True)
    (d/f'{src}.json').write_text(json.dumps({'res': RES, 'n': N, 'colours': colours.tolist()}))
    (d/'index.json').write_text(json.dumps(sorted(p.stem for p in d.glob('*.webp'))))
    np.save(WORK/'S12'/f'{src}.npy', out)
    share = {n: int((free & (level == i)).sum()*RES*RES) for i, n in enumerate(['lawn', 'rough', 'bed', 'long', 'under_tree'], 1)}
    return share, (d/f'{src}.webp').stat().st_size

if __name__ == '__main__':
    t = time.time(); (WORK/'S12').mkdir(parents=True, exist_ok=True); share, size = pack(sys.argv[1])
    print('m2', share, f'{size/1e3:.0f} KB, {time.time()-t:.0f} s')
