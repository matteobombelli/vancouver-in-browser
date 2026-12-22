"""ANY north-up RGB images, one per source tile and named E_N.<ext> -> ground textures the viewer loads.
usage: python -m pipeline.ground.pack [IMAGE_DIR] [E_N ...]   (default: data/work/G3/paint, every image in it)"""
import sys, subprocess, shutil, pathlib, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from pipeline.common.grid import ROOT, WORK, OUT, SRC, LEAF, parse, leaves
Image.MAX_IMAGE_PIXELS = None
def main(folder, names):
    t = time.time(); tmp = WORK/'G3/pack'; jobs = []
    for f in sorted(p for p in folder.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.tif', '.tiff') and (not names or p.stem in names)):
        img = Image.open(f).convert('RGB'); e0, n0 = parse(f.stem); sx, sy = img.width/SRC, img.height/SRC
        for lod, name, size in [(0, n, LEAF) for n in leaves(f.stem)] + [(1, f.stem, SRC)]:
            e, n = parse(name); x, y = (e-e0)*sx, (n0+SRC-n-size)*sy; d = tmp/str(lod); d.mkdir(parents=True, exist_ok=True)
            img.resize((2048, 2048), Image.LANCZOS, box=(x, y, x+size*sx, y+size*sy)).save(d/f'{name}.png', compress_level=1); jobs.append(d/f'{name}.png')
    def encode(p):
        subprocess.run(['node', str(ROOT/'viewer/tools/ktx.mjs'), str(p)], check=True, stdout=subprocess.DEVNULL)
        k = p.with_suffix('.ktx2'); dst = OUT/'ground'/p.parent.name; dst.mkdir(parents=True, exist_ok=True); shutil.move(k, dst/k.name); p.unlink()
    with ThreadPoolExecutor(3) as pool: list(pool.map(encode, jobs))
    print(f'{len(jobs)} textures, {sum((OUT/"ground"/j.parent.name/(j.stem+".ktx2")).stat().st_size for j in jobs)//1024} KB, {time.time()-t:.0f} s')
if __name__ == '__main__': main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else WORK/'G3/paint', sys.argv[2:])
