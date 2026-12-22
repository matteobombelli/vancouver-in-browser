"""Everything for one source tile: footprints -> roofs -> tiles. usage: python -m pipeline.buildings.build 490500_5458500 [--pack]   (--pack: reuse the saved roofs, seconds instead of minutes)"""
import sys, time, pickle, subprocess, numpy as np, pandas as pd, geopandas as gpd
from pipeline.common.grid import ROOT, WORK, OUT
from pipeline.common import tiles
from pipeline.common.landmarks import replaced
from pipeline.buildings.footprints import load, footprints
from pipeline.buildings.reconstruct import reconstruct
from pipeline.buildings import pack

def landmark_bids(fp):
    """Buildings a hand-made landmark stands in for: listed by id, or mostly inside the listed outlines (other sources' copies)."""
    ids = replaced(); g = pd.concat([gpd.read_parquet(WORK/'vec'/f'osm_{t}.parquet', columns=['id', 'geometry']) for t in ('buildings', 'building_parts')])
    area = g.geometry[g.id.isin(ids)].union_all()
    return set(fp.bid[fp.id.astype(str).isin(ids) | (fp.geometry.intersection(area).area > .6*fp.area)])

def main(src):
    t = time.time(); lap = lambda name: print(f'{name} {time.time()-t:.0f}s', flush=True)
    s = load(src); lap('scan'); fp, all_fp = footprints(s); lap(f'footprints {len(fp)}')
    b = reconstruct(s, fp, all_fp); lap('roofs')
    roofs = [[f for f in x['lod']['2.2'] if not f[0]] for x in b]; z = [np.concatenate([f[1][:, 2] for f in r]) if r else np.array([np.nan]) for r in roofs]
    d = WORK/'G5'
    fp.assign(method=[x['method'] for x in b], ground=[x['ground'] for x in b], roof_min=[a.min() for a in z], roof_max=[a.max() for a in z],
              post2022=[x['method'] == 'post2022' for x in b]).rename(columns={'cls': 'class'}).to_parquet(d/f'{src}_buildings.parquet')
    # what check.py needs: the roofs, the truth raster, and the footprints of the neighbours
    all_fp[['bid', 'geometry']].to_parquet(d/f'{src}_around.parquet')
    np.savez_compressed(d/f'{src}_scan.npz', roof=s['roof'], hgt=s['hgt'], planar=s['planar'], veg=s['veg'], mf=s['mf'].astype('f2'), water=s['water'], g=s['g'], x0=s['x0'], y1=s['y1'])
    pickle.dump({x['bid']: r for x, r in zip(b, roofs)}, open(d/f'{src}_roofs.pkl', 'wb'))
    pickle.dump(b, open(d/f'{src}_built.pkl', 'wb')); finish(src, lap)

def finish(src, lap):
    d = WORK/'G5'; b = pickle.load(open(d/f'{src}_built.pkl', 'rb')); fp = gpd.read_parquet(d/f'{src}_buildings.parquet')
    subprocess.run([sys.executable, '-m', 'pipeline.style.assign', src], cwd=ROOT, check=True, stdout=subprocess.DEVNULL); lap('style')
    style = {r.bid: r for r in pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').itertuples()}
    for x in b: x['style'] = style.get(x['bid'])
    gone = landmark_bids(fp); print('left to landmarks:', [n if isinstance(n, str) else i for i, n in zip(fp.bid, fp['name']) if i in gone]) if gone else None
    b = [x for x in b if x['bid'] not in gone]
    print('buildings with no style row:', sum(x['style'] is None for x in b))
    tiles.tileset(OUT/'buildings/tileset.json', pack.run(src, b, dict(zip(fp.bid, fp.geometry.centroid)))); tiles.compress(OUT/'buildings'); lap('done')

if __name__ == '__main__':
    if '--pack' in sys.argv: t0 = time.time(); finish(sys.argv[1], lambda n: print(f'{n} {time.time()-t0:.0f}s', flush=True))
    else: main(sys.argv[1])
