"""What covers the land around the region: the shares of conifers, of broadleaf trees and shrubs, and of roofs and paving, from Metro Vancouver's land cover of 2020 -> tiles/backdrop/cover.webp.
Three grey pictures one below the other (a colour picture would blur one share into the other), CELL m a pixel, over BOX, north up; what is left of 1 is grass, earth, rock. All three at 255 = a lake or a wide river, at 210 = a narrow one.
usage: python -m pipeline.backdrop.cover (backdrop.build calls it)"""
import numpy as np, rasterio
from PIL import Image
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from scipy import ndimage as ndi
from pipeline.common.grid import CRS, OUT, SHIFT, SRC, WORK, parse
from pipeline.common.region import region
from pipeline.backdrop.fetch import BOX
CELL, N = 40, (BOX[2]-BOX[0])//40
GROUPS = dict(fir=(6, 15), leaf=(7, 8, 16), built=(1, 2, 3), rest=(4, 5, 9, 10, 11, 14), water=(12,))      # 13 = shadow, 0 = nothing known: left out

def classes(box, res=5):
    """The land cover's classes on a grid of `res` m, row 0 = north, moved onto our scan."""
    dx, dy = SHIFT['landcover']; out = np.zeros((int(box[3]-box[1])//res, int(box[2]-box[0])//res), 'u1')
    with rasterio.open(WORK/'D1/landcover/LCC2020.tif') as f: reproject(rasterio.band(f, 1), out, dst_transform=from_origin(box[0]-dx, box[3]-dy, res, res), dst_crs=CRS, resampling=Resampling.nearest)
    return out
def shares(cell=CELL):
    """-> {group: share of the known land in each cell}, water: share of the cell; known: how much of it is known land."""
    c = classes(BOX); k = cell//5; n = len(c)//k; f = {g: np.isin(c, v).reshape(n, k, n, k).mean((1, 3)) for g, v in GROUPS.items()}
    land = 1-f['water']-np.isin(c, (0, 13)).reshape(n, k, n, k).mean((1, 3)); return {g: v if g == 'water' else v/np.maximum(land, 1e-6) for g, v in f.items()} | {'known': land}
def dem(cell=CELL):
    """Heights and slopes on the same grid."""
    z = np.nan_to_num(np.load(WORK/'D8/dem.npz')['z'], nan=0.); n = (BOX[2]-BOX[0])//cell; a = (np.arange(n)+.5)*cell/30-.5; h = ndi.map_coordinates(ndi.gaussian_filter(z, .7), np.meshgrid(a, a, indexing='ij'), order=1, mode='nearest')
    gy, gx = np.gradient(ndi.gaussian_filter(h, 1), cell); return h, np.hypot(gx, gy)
def inside():
    y, x = np.mgrid[0:N, 0:N]; e, n = BOX[0]+(x+.5)*CELL, BOX[3]-(y+.5)*CELL; m = np.zeros((N, N), bool)
    for t in region(): a, b = parse(t); m |= (e >= a) & (e < a+SRC) & (n >= b) & (n < b+SRC)
    return m
def guess(h, slope):
    """Where nothing is recorded: forest that thins out towards the tops and on cliffs."""
    up = np.clip((h-950)/500, 0, 1); fir = (.9-.75*up)*np.clip(1.6-slope, .15, 1); return np.stack([fir, .06+.1*up, 0*h], -1)

def seen(e, n, h):
    """-> linear colour of the land at these points, all in all (the shader's colours in viewer/src/layers/backdrop.ts); share of roofs and paving round about."""
    f = shares(); s = np.where((f['known'] > .15)[..., None], np.stack([f['fir'], f['leaf'], f['built']], -1), guess(*dem())); at = [(BOX[3]-n)/CELL-.5, (e-BOX[0])/CELL-.5]
    s = np.stack([ndi.map_coordinates(ndi.gaussian_filter(s[..., k], 2), at, order=1, mode='nearest') for k in range(3)], -1); up = np.clip((h-[[750], [1250]])/[[350], [250]], 0, 1)[..., None]
    rest = np.array([.135, .167, .069])*(1-up[0])+np.array([.15, .15, .14])*up[0]; rest = rest*(1-.8*up[1])+np.array([.62, .66, .72])*.8*up[1]
    return s@np.array([[.016, .03, .0137], [.05, .071, .036], [.196, .2, .164]])+rest*np.clip(1-s.sum(1), 0, 1)[:, None], np.clip(s[:, 2], 0, 1)

def run(out=OUT/'backdrop', whole=False):
    f = shares(); h, slope = dem(); s = np.stack([f['fir'], f['leaf'], f['built']], -1); known = f['known'] > .15; m = inside()
    s = np.where(known[..., None], s, guess(h, slope))
    lake = f['water'] > .5; size = ndi.label(lake)[0]; lake &= (np.bincount(size.ravel()) >= 4)[size]; body = ndi.label(lake, np.ones((3, 3)))[0]; big = np.bincount(body[ndi.binary_opening(lake, np.ones((4, 4)))], minlength=body.max()+1) > 0
    # by the sea and beside a lake the shares of the nearest land go on, so that no edge shows where the mesh and the picture disagree by a cell
    blank = ~known & (f['water'] > .01); hide = ndi.binary_erosion(m, iterations=3) & (not whole); i = ndi.distance_transform_edt(blank | hide, return_distances=False, return_indices=True); s = s[tuple(i)]
    # finer than it will ever be seen costs only bytes: softer with the distance from the region; what lies under the region is not seen at all
    far = ndi.distance_transform_edt(~m)*CELL; levels = [0, .5, .8, 1.2, 1.8]; at = np.interp(far, (2500, 7000, 12000, 20000), (0, 1, 2, 4)); soft = [s if not g else ndi.gaussian_filter(s, (g, g, 0)) for g in levels]
    s = sum(l*np.clip(1-np.abs(at-k), 0, 1)[..., None] for k, l in enumerate(soft)); s[hide] = ndi.gaussian_filter(s, (8, 8, 0))[hide]
    s[lake & ~hide] = np.where(big[body], 1, 210/255)[lake & ~hide][:, None]; im = np.concatenate(list(np.moveaxis(s, -1, 0))); f = out/'cover.webp'; out.mkdir(exist_ok=True, parents=True)
    Image.fromarray((np.clip(im, 0, 1)*255).round().astype('u1')).save(f, quality=40, method=6); print(f'cover {N} x {N}, {f.stat().st_size/1e3:.0f} KB, {lake.sum()*CELL*CELL/1e6:.0f} km2 of water, {known.mean():.0%} of the box is known land')
if __name__ == '__main__': run()
