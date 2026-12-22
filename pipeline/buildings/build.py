"""Everything for one source tile: footprints -> shapes -> tiles. usage: python -m pipeline.buildings.build 490500_5458500 [--pack]   (--pack: reuse the saved shapes, seconds instead of minutes)
Any tile, any town: better where a town keeps its own outlines (footprints.py), otherwise from OpenStreetMap and the scan alone."""
import os, sys, time, pickle, subprocess, numpy as np, pandas as pd, geopandas as gpd
from pipeline.common.grid import ROOT, WORK
from pipeline.common import tiles, labels
from pipeline.common.landmarks import replaced, outline
from pipeline.buildings.footprints import load, footprints
from pipeline.buildings.reconstruct import reconstruct, label
from pipeline.buildings import pack

def landmark_bids(fp):
    """Buildings a hand-made landmark stands in for: listed by id, or mostly inside the listed outlines (other sources' copies)."""
    ids, area = replaced(), outline()
    return set(fp.bid[fp.id.astype(str).isin(ids) | (fp.geometry.intersection(area).area > .6*fp.area)])

def main(src):
    t = time.time(); lap = lambda name: print(f'{name} {time.time()-t:.0f}s', flush=True)
    s = load(src); lap('scan'); fp, all_fp = footprints(s); lap(f'footprints {len(fp)}')
    if len(fp): b = reconstruct(s, fp, all_fp)
    else: label(s, fp, all_fp); b = []                                             # only sea or forest
    lap('shapes'); own = {x['bid']: x.get('outline', g) for x, g in zip(b, fp.geometry)}
    fp['geometry'] = [own[k] for k in fp.bid]                                      # the walls: what every step after this one goes by
    house = all_fp.cls.isin(['house', 'detached', 'semidetached_house', 'bungalow']) | all_fp.cls.isna() & (all_fp.area < 260)       # next tile's houses: their walls stand back too, about this far
    all_fp['geometry'] = [own.get(k) or (g.buffer(-.4, join_style='mitre') if h and g.area > 45 else g) for k, g, h in zip(all_fp.bid, all_fp.geometry, house)]; all_fp = all_fp[~all_fp.geometry.is_empty & (all_fp.geom_type == 'Polygon')]
    roofs = [[f for f in x['lod']['2.2'] if not f[0]] for x in b]; z = [np.concatenate([f[1][:, 2] for f in r]) if r else np.array([np.nan]) for r in roofs]
    d = WORK/'G5'
    def whole(name, write):
        t = d/f'.tmp_{os.getpid()}_{name}'; write(t); os.replace(t, d/name)
    def dump(o, t):
        with open(t, 'wb') as f: pickle.dump(o, f)
    roofs = [[f for f in r if f[3][2] > -.5] for r in roofs]; z = [np.concatenate([f[1][:, 2] for f in r]) if r else np.array([np.nan]) for r in roofs]   # no undersides
    table = fp.assign(method=[x['method'] for x in b], ground=[x['ground'] for x in b], roof_min=[a.min() for a in z], roof_max=[a.max() for a in z],
              post2022=[x['method'] == 'post2022' for x in b], over=[x.get('over', 0.) for x in b], roof_kind=[x.get('kind') for x in b], pitch=[x.get('pitch', 0.) for x in b]).rename(columns={'cls': 'class'})
    # what check.py needs: the roofs, the truth raster, and the footprints of the neighbours
    whole(f'{src}_around.parquet', all_fp[['bid', 'geometry']].to_parquet)
    whole(f'{src}_scan.npz', lambda t: np.savez_compressed(open(t, 'wb'), roof=s['roof'], hgt=s['hgt'], planar=s['planar'], veg=s['veg'], mf=s['mf'].astype('f2'), water=s['water'], g=s['g'], x0=s['x0'], y1=s['y1']))
    whole(f'{src}_roofs.pkl', lambda t: dump({x['bid']: r for x, r in zip(b, roofs)}, t))
    whole(f'{src}_buildings.parquet', table.to_parquet); whole(f'{src}_built.pkl', lambda t: dump(b, t)); labels.run(src); lap('labels'); finish(src, lap)

def finish(src, lap):
    d = WORK/'G5'; b = pickle.load(open(d/f'{src}_built.pkl', 'rb')); fp = gpd.read_parquet(d/f'{src}_buildings.parquet')
    subprocess.run([sys.executable, '-m', 'pipeline.style.assign', src], cwd=ROOT, check=True, stdout=subprocess.DEVNULL); lap('style')
    style = {r.bid: r for r in pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').itertuples()}
    for x in b: x['style'] = style.get(x['bid'])
    gone = landmark_bids(fp); print('left to landmarks:', [n if isinstance(n, str) else i for i, n in zip(fp.bid, fp['name']) if i in gone]) if gone else None
    b = [x for x in b if x['bid'] not in gone]
    print('buildings with no style row:', sum(x['style'] is None for x in b))
    high = {}
    def write(tmp):
        if not b: return None
        n, h = pack.run(src, b, fp.set_index('bid'), tmp); high.update(h); return n
    tiles.publish('buildings', src, write); rows = [x['porch'][2] for x in b if 'porch' in x]; t = d/f'.tmp_{os.getpid()}'; gpd.GeoDataFrame(rows, columns=['bid', 'geometry', 'floor', 'roof', 'foot', 'x', 'y', 'nx', 'ny', 'width'], geometry='geometry', crs=26910).to_parquet(t); os.replace(t, d/f'{src}_porches.parquet'); print('porches:', len(rows))
    # `high`: the pavement on the building's highest side, above `ground`; the level floors are counted from there (facade.ts, balconies, doors)
    t = d/f'.tmp_{os.getpid()}'; fp.assign(high=[high.get(k, 0.) for k in fp.bid]).to_parquet(t); os.replace(t, d/f'{src}_buildings.parquet'); lap('done')

if __name__ == '__main__':
    if '--pack' in sys.argv: t0 = time.time(); finish(sys.argv[1], lambda n: print(f'{n} {time.time()-t0:.0f}s', flush=True))
    else: main(sys.argv[1])
