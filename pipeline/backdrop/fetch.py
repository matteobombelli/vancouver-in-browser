"""Coarse elevation for the far backdrop -> data/work/D8/dem.npz. Reads only COG overviews over HTTP. usage: python -m pipeline.backdrop.fetch"""
import os, numpy as np, rasterio
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif')
from rasterio.warp import reproject, transform_bounds, Resampling
from rasterio.windows import from_bounds
from rasterio.transform import from_origin
from pipeline.common.grid import WORK
BOX = (461000, 5427000, 522000, 5488000); R = 30     # E0, N0, E1, N1, cell
S3 = 'https://canelevation-dem.s3.ca-central-1.amazonaws.com/'
DTM = 'mrdem-30/mrdem-30-dtm.tif'   # federal 30 m bare earth; already built from the HRDEM LiDAR where that exists
def run():
    """data/work/D8/dem.npz: array z on the backdrop grid (row 0 = north)."""
    n = (BOX[2]-BOX[0])//R; T = from_origin(BOX[0], BOX[3], R, R); out = np.full((n, n), np.nan, 'f4')
    with rasterio.open(S3+DTM) as d:
        w = from_bounds(*transform_bounds('EPSG:26910', d.crs, *BOX, densify_pts=41), d.transform).round_offsets().round_lengths(); a = d.read(1, window=w)
        reproject(a, out, src_transform=d.window_transform(w), src_crs=d.crs, src_nodata=d.nodata, dst_transform=T, dst_crs='EPSG:26910', dst_nodata=np.nan, resampling=Resampling.bilinear)
    print('read', a.shape, f'{np.isfinite(out).mean():.1%} covered'); (WORK/'D8').mkdir(parents=True, exist_ok=True); np.savez_compressed(WORK/'D8/dem.npz', z=out)
if __name__ == '__main__': run()
