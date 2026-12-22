"""Aerial photo tile -> GeoTIFF in map space. usage: python -m pipeline.ortho.decode E_N [level]
level halves the size each step: 0 = 7.5 cm, 1 = 15 cm, 2 = 30 cm (default). Needs Extensis's mrsiddecode somewhere under tools/mrsid/."""
import sys, subprocess, zipfile, rasterio
from rasterio.transform import from_origin
from pipeline.common.grid import ROOT, RAW, WORK, CRS, SRC, parse
def tool():
    hits = [p for p in (ROOT/'tools/mrsid').rglob('mrsiddecode*') if p.is_file()]
    if not hits: sys.exit('mrsiddecode not found under tools/mrsid/')
    return hits[0]
def run(name, level=2):
    out = WORK/'ortho'/f'{name}_{level}.tif'; sid = WORK/'ortho'/f'{name}.sid'; e, n = parse(name); out.parent.mkdir(parents=True, exist_ok=True)
    if not sid.exists():
        z = zipfile.ZipFile(RAW/'ortho2025/ortho2025.zip'); sid.write_bytes(z.read(next(m for m in z.namelist() if m.endswith(f'{name}.sid'))))
    subprocess.run([tool(), '-i', sid, '-o', out, '-of', 'tifg', '-s', str(level), '-wf'], check=True); sid.unlink()
    with rasterio.open(out, 'r+') as d:
        r = SRC/d.width; d.crs = CRS; d.transform = from_origin(e, n+SRC, r, r); print(name, d.width, 'x', d.height, 'bands', d.count, 'pixel %.3f m' % r)
if __name__ == '__main__': run(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2)
