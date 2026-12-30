"""Ground paint + vectors -> where grass blades grow: one byte per 0.5 m, north up, lossless WebP.
usage: python -m pipeline.grass.pack 490500_5458500   (after pipeline.ground.paint)
byte 0 = bare, else 1 + colour*LEVELS + level-1. Levels: 1 mown lawn, 2 rough grass, 3 planting bed, 4 longer lawn (round trunks and walls),
5 lawn under a tree (fallen leaves), 6 forest floor (fern, salal, logs), 7 lawn of a boulevard: as high as the sidewalk. The .json holds the colours: what the
ground picture shows there, so blades match it; and `levels` (files without it have 5). Where data/work/yards/SRC_ground.parquet exists, gardens have blades on its lawns alone."""
import sys, json, time, numpy as np, geopandas as gpd, shapely
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter, maximum_filter
from pipeline.common.beneath import shade
from pipeline.common.footprints import footprints as outlines
from pipeline.common.grid import WORK, OUT, SRC, parse, lock
from pipeline.ground.paint import C
from pipeline.streets.ways import of
from pipeline.trees.build import woods
from pipeline.trees.detect import vec
from pipeline.trees.read import standing
Image.MAX_IMAGE_PIXELS = None
RES, MARGIN, LEVELS = .5, .25, 7
N = int(SRC/RES)

def raster(geoms, e0, n0, touched=False):
    g = [x for x in np.atleast_1d(np.asarray(geoms, object)) if x is not None and not x.is_empty]
    return rasterize(g, (N, N), transform=from_origin(e0, n0+SRC, RES, RES), all_touched=touched, dtype='uint8').astype(bool) if g else np.zeros((N, N), bool)

def forbidden(src, fp):
    """Everything drawn that no blade may stand on (map geometry, before the margin)."""
    W = of(src); e0, n0 = parse(src); water = vec('osm_water', shapely.box(e0, n0, e0+SRC, n0+SRC)); water = water[water.geom_type.str.contains('Polygon')]
    return [W.closed, W.lanes, W.service, W.apron, W.path, W.bike, W.gravel, W.board, W.trail, W.side, W.paved, W.low, W.curb, W.drive, W.track, W.plaza, W.shoulder, *[l.buffer(w) for l, w in W.steps], *water.geometry, *fp], W.boulevard

def pack(src):
    e0, n0 = parse(src)
    rgb = np.asarray(Image.open(WORK/'G3/paint'/f'{src}.png').convert('RGB'))              # 0.25 m
    # the ground shader's own test (layers/terrain.ts): green, not too pale, not water
    R, G, B = (rgb[..., i].astype('i2') for i in range(3))
    green = (2*G-R-B)/np.maximum(R+G+B, 1).astype('f4'); veg = (green > .067) & (B < R+4) & (G < 138)
    bare = maximum_filter(~veg, 2*int(MARGIN/.25)+1); fp = outlines(src).geometry.make_valid().values
    bad, boulevard = forbidden(src, fp); yards = WORK/'yards'/f'{src}_ground.parquet'; lawn = None
    if yards.exists():
        g = gpd.read_parquet(yards); lawn = raster(g.geometry[g.kind.eq('lawn')].values, e0, n0); bad += list(g.geometry[~g.kind.eq('lawn')])
    verge, wood = raster(boulevard, e0, n0), raster(woods(src), e0, n0)
    free = ~bare.reshape(N, 2, N, 2).any((1, 3)) | verge | wood
    if lawn is not None: free |= lawn
    # the ground as it is drawn has the last word
    drawn = WORK/'G3/class'/f'{src}.png'; cls = np.asarray(Image.open(drawn)) if drawn.exists() else None
    quarter = lambda *names: np.isin(cls, [C[n] for n in names]).reshape(N, 2, N, 2)
    if cls is None: free &= ~raster(shapely.buffer(np.asarray([g for g in bad if g is not None and not g.is_empty], object), MARGIN, quad_segs=4), e0, n0, touched=True)
    # the viewer cuts the blades along the same picture's edges (GROWS in layers-lib/grass/material.ts), so here a cell counts if any quarter of it may have some.
    # Where the gardens are laid out (pipeline/yards) their beds have plants of their own
    else: free = quarter('yard', 'grass', 'boulevard', 'lawn', 'rough', 'wood', *(['bed'] if lawn is None else [])).any((1, 3)) & ~raster(fp, e0, n0) | wood & quarter('dirt', 'mulch').any((1, 3))

    free &= ~np.kron(shade(src)[1], np.ones((2, 2), bool))          # nor under a viaduct, whatever wood it stands in

    # colour of the ground, grain smoothed away, 7 of them
    half = lambda a: a.reshape(N, 2, N, 2).mean((1, 3))
    w = gaussian_filter(half(veg.astype("f4")), 5, truncate=3)
    col = np.stack([gaussian_filter(half(rgb[..., i]*veg.astype('f4')), 5, truncate=3)/np.maximum(w, 1e-3) for i in range(3)], -1)
    usual = col[free & (w > .2)]; usual = np.median(usual, 0) if len(usual) else np.array([88, 104, 52])
    col = np.where(w[..., None] > .02, col, usual)        # a lawn the picture does not show green
    sample = col[free][::max(1, int(free.sum())//100000)].astype('u1')
    if not len(sample): sample = np.zeros((1, 3), 'u1')
    pal = Image.fromarray(sample[None]).quantize(7, Image.MEDIANCUT)
    idx = np.asarray(Image.fromarray(col.clip(0, 255).astype('u1')).quantize(palette=pal, dither=Image.Dither.NONE))
    colours = np.array(pal.getpalette()[:21]).reshape(-1, 3)

    level = np.ones((N, N), 'u1')
    planting = quarter('wood', 'bed') if cls is not None else (veg & (G < 102)).reshape(N, 2, N, 2); level[planting.sum((1, 3)) >= 2] = 3
    def areas(name, classes):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g['class'].isin(classes) & g.intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))]
        return raster(g.geometry[g.geom_type.str.contains('Polygon')].make_valid().values, e0, n0)
    level[areas('osm_land_use', ['meadow'])] = 2
    level[areas('osm_land_use', ['garden', 'flowerbed']) | areas('osm_land', ['shrub', 'scrub'])] = 3
    # longer along walls and fences of buildings, and round trunks; under crowns the fallen leaves
    edge = raster(shapely.buffer(fp, .9), e0, n0)
    T = standing(src); pts = shapely.points(T[:, :2])
    under = raster(shapely.buffer(pts, np.maximum(T[:, 2]*.9, 1), quad_segs=4), e0, n0)
    trunk = raster(shapely.buffer(pts, .8, quad_segs=4), e0, n0, touched=True)
    level[under & (level == 1)] = 5
    level[(edge | trunk) & ((level == 1) | (level == 5))] = 4
    if lawn is not None: level[lawn & (level == 3)] = 1
    level[wood] = 6; level[verge] = 7

    out = np.where(free, 1+idx*LEVELS+level-1, 0).astype('u1')
    d = OUT/'grass'; d.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(d/f'{src}.webp', lossless=True, quality=50, method=3, exact=True)
    (d/f'{src}.json').write_text(json.dumps({'res': RES, 'n': N, 'levels': LEVELS, 'colours': colours.tolist()}))
    if not free.any(): (d/f'{src}.webp').unlink()
    with lock('grass'): (d/'index.json').write_text(json.dumps(sorted(p.stem for p in d.glob('*.webp'))))
    np.save(WORK/'S12'/f'{src}.npy', out)
    share = {n: int((free & (level == i)).sum()*RES*RES) for i, n in enumerate(['lawn', 'rough', 'bed', 'long', 'under_tree', 'forest', 'boulevard'], 1)}
    return share, len(out[out > 0])

if __name__ == '__main__':
    t = time.time(); (WORK/'S12').mkdir(parents=True, exist_ok=True); share, size = pack(sys.argv[1])
    print('m2', share, f'{size} cells, {time.time()-t:.0f} s')
