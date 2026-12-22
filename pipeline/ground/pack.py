"""ANY north-up RGB images, one per source tile and named E_N.<ext> -> what the viewer loads, in tiles/ground/:
0/ (500 m leaf), 1/, 2/ (source tile; 2 with trees and small roofs painted in), 3/ (6 km block): colour pictures. PIXELS has their size.
class/ and weather/ (leaf, WebP): which material, 0.25 m, and how light or dark it is there, 0.5 m, both from pipeline.ground.paint. dir/: bearing of the street grid.
usage: python -m pipeline.ground.pack E_N ... [IMAGE_DIR]   (default folder: data/work/G3/paint, painted first by pipeline.ground.paint)"""
import sys, os, subprocess, shutil, pathlib, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, geopandas as gpd, shapely
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from pipeline.common.grid import ROOT, WORK, OUT, SRC, LEAF, lock, parse, leaves
from pipeline.common.tiles import BLOCK
from pipeline.trees.read import REC, SCALE, RAD
from pipeline.trees.kinds import conifer
Image.MAX_IMAGE_PIXELS = None
PIXELS = {0: 1024, 1: 1024, 2: 512, 3: 1024}               # near the camera the class picture gives the edges, so the colour picture can be small
def bearings(src):
    """The street grid's local bearing, degrees mod 90 x 2, one byte per 50 m cell (row 0 = south): the viewer's sidewalk joints and road repairs follow it."""
    e0, n0 = parse(src); r = gpd.read_parquet(WORK/'vec/osm_roads.parquet')
    r = r[r['class'].isin(['trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified']) & r.intersects(shapely.box(e0-100, n0-100, e0+SRC+100, n0+SRC+100))]
    lines = shapely.segmentize(shapely.get_parts(r.geometry.values), 5); c, i = shapely.get_coordinates(lines, return_index=True)
    same = i[1:] == i[:-1]; d = (c[1:]-c[:-1])[same]; mid = (c[1:]+c[:-1])[same]/2
    v = np.hypot(*d.T)*np.exp(4j*np.arctan2(d[:, 0], d[:, 1]))        # x4: along and across a street are the same grid
    M = SRC//50; x, y = np.floor((mid-(e0, n0))/50).astype(int).T+2; k = (x >= 0) & (y >= 0) & (x < M+4) & (y < M+4)
    G = np.zeros((M+4, M+4), complex); np.add.at(G, (y[k], x[k]), v[k]); G = gaussian_filter(G.real, .8)+1j*gaussian_filter(G.imag, .8)
    G = G[2:-2, 2:-2]; known = np.abs(G) > 1
    deg = np.degrees(np.angle(G))/4 % 90
    if known.any(): deg = deg[tuple(distance_transform_edt(~known, return_distances=False, return_indices=True))]
    else: deg[:] = 44.5
    top = np.bincount(np.round(deg).astype(int).ravel() % 90, minlength=90).argmax(); near = np.abs((deg-top+45) % 90-45) < 3
    deg[near] = (top+np.median((deg[near]-top+45) % 90-45)) % 90       # one angle over a regular grid: no seams in it
    (OUT/'ground/dir').mkdir(parents=True, exist_ok=True); (OUT/'ground/dir'/f'{src}.bin').write_bytes(np.round(deg*2).astype('u1').tobytes())
CROWN = {False: (92, 116, 58), True: (58, 82, 50)}         # broadleaf, conifer: the far trees' colours as the ground shader wants them
def roofs(src, img):
    """Small buildings, whose roofs are all there is of them from 3.4 km on (pipeline/buildings/pack.py, level 3)."""
    f, g = WORK/'G5'/f'{src}_buildings.parquet', WORK/'G7'/f'{src}_style.parquet'
    if not (f.exists() and g.exists()): return img
    b = gpd.read_parquet(f); colour = pd.read_parquet(g).set_index('bid').roof_rgb; e0, n0 = parse(src); s = 4*img.width/SRC; b = b[(b.geometry.area > 45) & (b.geometry.area < 900) & (b.roof_max-b.ground < 14) & b.bid.isin(colour.index)]
    big = img.resize((img.width*4, img.height*4), Image.NEAREST); d = ImageDraw.Draw(big)
    for q, k in zip(b.geometry, b.bid):
        for p in shapely.get_parts(q): d.polygon([((x-e0)*s, (n0+SRC-y)*s) for x, y in p.exterior.coords], fill=tuple(int(c) for c in colour[k]))
    return big.resize(img.size, Image.BOX)
def crowns(src, img):
    """The picture used from 2.5 km on, with the trees painted in: they are drawn only up to 7 km (pipeline.trees.pack first)."""
    f = OUT/'trees'/f'{src}.bin'
    if not f.exists(): return img
    r = np.fromfile(f, REC); s = 4*img.width/SRC; big = Image.new('L', (img.width*4, img.height*4)); fir = big.copy()     # 4 x 4 samples a pixel; 1.4: seen from the side they hide more
    A, B = ImageDraw.Draw(big), ImageDraw.Draw(fir)
    for x, z, d, k in zip(r['x']*SCALE*s, r['z']*SCALE*s, r['radius']*RAD*s*1.4, conifer(r['kind'])): A.ellipse((x-d, z-d, x+d, z+d), fill=255); k and B.ellipse((x-d, z-d, x+d, z+d), fill=255)
    a, b = (np.asarray(i.resize(img.size, Image.BOX), float)[..., None]/255 for i in (big, fir)); b = np.minimum(b, a)
    p = np.asarray(img, float); return Image.fromarray((p*(1-a)+np.array(CROWN[False])*(a-b)+np.array(CROWN[True])*b).round().astype('u1'))
def put(img, path, **kw):
    path.parent.mkdir(parents=True, exist_ok=True); t = path.with_name(f'.{os.getpid()}_{path.name}'); img.save(t, 'webp', **kw); os.replace(t, path)
def classes(src):
    e0, n0 = parse(src)
    for sub, metre, kw in (('class', 4, dict(lossless=True, exact=True, method=4)), ('weather', 2, dict(quality=55))):
        f = WORK/'G3'/sub/f'{src}.png'
        if not f.exists(): continue
        img = Image.open(f)
        for n in leaves(src): e, m = parse(n); x, y = (e-e0)*metre, (n0+SRC-m-LEAF)*metre; put(img.crop((x, y, x+LEAF*metre, y+LEAF*metre)).convert('RGB'), OUT/'ground'/sub/f'{n}.webp', **kw)
def encode(p, lod):
    """PNG -> KTX2, moved into place in one step."""
    subprocess.run(['node', str(ROOT/'viewer/tools/ktx.mjs'), str(p)], check=True, stdout=subprocess.DEVNULL)
    dst = OUT/'ground'/str(lod); dst.mkdir(parents=True, exist_ok=True); k = p.with_suffix('.ktx2'); t = dst/f'.{os.getpid()}_{k.name}'; shutil.move(k, t); os.replace(t, dst/k.name); p.unlink(); return (dst/k.name).stat().st_size
def block(src, tmp):
    """The 6 km block's one picture, from the small copies of the source tiles that exist; sea where there is none."""
    e, n = (v//BLOCK*BLOCK for v in parse(src)); held = lock(f'ground_{e}_{n}'); m = BLOCK//SRC; px = PIXELS[3]//m; img = Image.new('RGB', (PIXELS[3],)*2, (62, 70, 68))      # noqa: held until return
    for i in range(m):
        for j in range(m):
            f = WORK/'G3/far'/f'{e+j*SRC}_{n+i*SRC}.png'
            if f.exists(): img.paste(Image.open(f).resize((px, px), Image.BOX), (j*px, (m-1-i)*px))
    f = tmp/f'{e}_{n}.png'; img.save(f, compress_level=1); return encode(f, 3)
def main(folder, names):
    t = time.time(); tmp = WORK/'G3/pack'/str(os.getpid()); jobs = []; done = []
    far = '--far' in names; names = [n for n in names if n != '--far']         # --far: only the distant pictures
    for f in sorted(p for p in folder.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.tif', '.tiff') and (not names or p.stem in names)):
        bearings(f.stem); done.append(f.stem); img = Image.open(f).convert('RGB'); e0, n0 = parse(f.stem); sx, sy = img.width/SRC, img.height/SRC
        if not far: classes(f.stem)
        for lod, name, size in [(0, n, LEAF) for n in leaves(f.stem)] + [(1, f.stem, SRC), (2, f.stem, SRC)]:
            if far and lod != 2: continue
            e, n = parse(name); x, y = (e-e0)*sx, (n0+SRC-n-size)*sy; d = tmp/str(lod); d.mkdir(parents=True, exist_ok=True)
            small = img.resize((PIXELS[lod],)*2, Image.LANCZOS, box=(x, y, x+size*sx, y+size*sy))
            if lod == 2: small = crowns(f.stem, roofs(f.stem, small)); (WORK/'G3/far').mkdir(exist_ok=True); small.resize((256, 256), Image.BOX).save(WORK/'G3/far'/f'{f.stem}.png')
            small.save(d/f'{name}.png', compress_level=1); jobs.append((d/f'{name}.png', lod))
    with ThreadPoolExecutor(2) as pool: size = sum(pool.map(lambda j: encode(*j), jobs))
    size += sum(block(f'{e}_{n}', tmp) for e, n in {tuple(v//BLOCK*BLOCK for v in parse(s)) for s in done})
    print(f'{len(jobs)} textures, {size//1024} KB, {time.time()-t:.0f} s'); shutil.rmtree(tmp)
if __name__ == '__main__': a = sys.argv[1:]; main(next((pathlib.Path(x) for x in a if '/' in x), WORK/'G3/paint'), [x for x in a if '/' not in x])
