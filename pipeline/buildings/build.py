"""Scan -> outlines, shapes, labels and looks of one source tile, all that the streets, ground and trees need of the buildings. usage: python -m pipeline.buildings.build 490500_5458500
The tiles for the viewer come later, from pack.py, once the ground is drawn round these outlines (retaining.level). build SRC --pack is another name for that.
Any tile, any town: better where a town keeps its own outlines (footprints.py), otherwise from OpenStreetMap and the scan alone."""
import os, sys, time, pickle, subprocess, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import ROOT, WORK
from pipeline.common import labels
from pipeline.buildings.footprints import load, footprints
from pipeline.buildings.reconstruct import reconstruct, label
from pipeline.buildings.shape import polys
from pipeline.buildings.renew import forget, unlabel
from pipeline.buildings import pack
from pipeline.buildings.pack import landmark_bids       # rooftops and balconies ask here

def main(src):
    t = time.time(); lap = lambda name: print(f'{name} {time.time()-t:.0f}s', flush=True)
    s = load(src); lap('scan'); fp, all_fp = footprints(s); lap(f'footprints {len(fp)}')
    if len(fp): b, fp, all_fp = reconstruct(s, fp, all_fp)
    else: label(s, fp, all_fp); b = []                                             # only sea or forest
    lap('shapes'); own = {x['bid']: x.get('outline', g) for x, g in zip(b, fp.geometry)}
    fp['geometry'] = [own[k] for k in fp.bid]                                      # the walls: what every step after this one goes by
    house = all_fp.cls.isin(['house', 'detached', 'semidetached_house', 'bungalow']) | all_fp.cls.isna() & (all_fp.area < 260)       # next tile's houses: their walls stand back too, about this far
    all_fp['geometry'] = [own.get(k) or (g.buffer(-.4, join_style='mitre') if h and g.area > 45 else g) for k, g, h in zip(all_fp.bid, all_fp.geometry, house)]; all_fp = all_fp[~all_fp.geometry.is_empty & (all_fp.geom_type == 'Polygon')]
    for f in (fp, all_fp): f['geometry'] = [simple(g) for g in f.geometry]
    assert fp.is_valid.all() and all_fp.is_valid.all() and (fp.geom_type == 'Polygon').all() and not fp.is_empty.any(), 'an outline is not a simple polygon'
    roofs = [[f for f in x['lod']['2.2'] if not f[0] and f[3][2] > -.5] for x in b]; z = [np.concatenate([f[1][:, 2] for f in r]) if r else np.array([np.nan]) for r in roofs]   # no undersides
    table = fp.assign(method=[x['method'] for x in b], ground=[x['ground'] for x in b], roof_min=[a.min() for a in z], roof_max=[a.max() for a in z], post2022=[x['method'] == 'post2022' for x in b],
              over=[x.get('over', 0.) for x in b], roof_kind=[x.get('kind') for x in b], pitch=[x.get('pitch', 0.) for x in b], high=0.).rename(columns={'cls': 'class'})
    pulled = forget(s, table); dump = lambda o: lambda t: pickle.dump(o, open(t, 'wb'))
    swap(src, {'around.parquet': all_fp[['bid', 'geometry']].to_parquet, 'roofs.pkl': dump({x['bid']: r for x, r in zip(b, roofs)}), 'built.pkl': dump(b), 'buildings.parquet': table.to_parquet,           # what check.py needs: the roofs, the truth raster, and the footprints of the neighbours
        'scan.npz': lambda t: np.savez_compressed(open(t, 'wb'), roof=s['roof'], hgt=s['hgt'], planar=s['planar'], veg=s['veg'], mf=s['mf'].astype('f2'), water=s['water'], g=s['g'], x0=s['x0'], y1=s['y1'])}, lambda: (s.clear(), labels.run(src), unlabel(src, pulled), lap('labels'), subprocess.run([sys.executable, '-m', 'pipeline.style.assign', src], cwd=ROOT, check=True, stdout=subprocess.DEVNULL), lap('style')))     # `high`: pack.py fills it in

def simple(g):
    """One valid polygon without pinholes."""
    if not g.is_valid or g.geom_type != 'Polygon': g = max(polys(shapely.make_valid(g)), key=lambda p: p.area)
    return shapely.Polygon(g.exterior, [h for h in g.interiors if shapely.Polygon(h).area >= 1]) if len(g.interiors) else g

def swap(src, files, then):
    """Others read these files at any time: write them all aside, put them in place at once, and put the old ones back if what follows fails."""
    d = WORK/'G5'; d.mkdir(exist_ok=True); new = {k: d/f'.tmp_{os.getpid()}_{src}_{k}' for k in files}; old = {k: d/f'.old_{os.getpid()}_{src}_{k}' for k in files}
    for k, write in files.items(): write(new[k])
    for k in files:
        if (d/f'{src}_{k}').exists(): os.replace(d/f'{src}_{k}', old[k])
        os.replace(new[k], d/f'{src}_{k}')
    try: then()
    except BaseException:
        for k in files: os.replace(old[k], d/f'{src}_{k}') if old[k].exists() else None
        raise
    for f in d.glob(f'.*_{src}_*'): f.unlink()                                   # also what a killed run left

if __name__ == '__main__': (pack.main if '--pack' in sys.argv else main)(sys.argv[1])
