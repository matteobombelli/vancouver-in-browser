"""Metro Vancouver's Land Cover Classification 2020 (5 m, ArcGIS item 6ac28c93c17e4101b17fb67cedab8e82) -> data/work/vec/landcover2020.tif, cut to the region + 1.5 km, EPSG:26910: python -m pipeline.towns.landcover
Classes: data/work/D1/landcover.md. The cells keep their 5 m grid; the picture is moved by SHIFT['landcover']."""
import zipfile, geopandas as gpd, numpy as np, rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from pipeline.common.grid import CRS, SHIFT, WORK
from pipeline.towns.get import RAW, get
if __name__ == '__main__':
    from pipeline.overture.extract import extent
    z = get('https://www.arcgis.com/sharing/rest/content/items/6ac28c93c17e4101b17fb67cedab8e82/data', 'landcover/lcc2020.zip'); d = RAW/'landcover'
    for m in zipfile.ZipFile(z).namelist():
        if m.endswith(('LCC2020.tif', 'LCC2020.tfw', '.vat.dbf', '.aux.xml', 'readme.txt')): (d/m.split('/')[-1]).write_bytes(zipfile.ZipFile(z).read(m))
    e0, n0, e1, n1 = (int(v//5)*5 for v in extent().bounds); W, H = (e1-e0)//5+1, (n1-n0)//5+1; dx, dy = SHIFT.get('landcover', (0, 0))
    with rasterio.open(d/'LCC2020.tif') as f:
        print(f.crs, f.shape, f.res, f.bounds, f.dtypes, f.nodata); out = np.zeros((H, W), f.dtypes[0]); T = from_origin(e0, n1+5, 5, 5)
        reproject(rasterio.band(f, 1), out, dst_transform=T*T.translation(-dx/5, dy/5), dst_crs=CRS, resampling=Resampling.nearest)
    with rasterio.open(WORK/'vec/landcover2020.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype=out.dtype, crs=CRS, transform=T, compress='deflate', tiled=True) as f: f.write(out, 1)
    print(out.shape, dict(zip(*(a.tolist() for a in np.unique(out, return_counts=True)))))
