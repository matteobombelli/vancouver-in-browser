"""Shopfronts seen straight on: every picked photo laid flat on its wall -> data/work/photos/strip/WALL.k.jpg, PX pixels per metre, from TOP metres above the pavement down to -1, only the part the photo shows: strips.parquet has t0 and t1,
metres along the wall from (x, y) in the direction (ux, uy); left to right as seen from the street."""
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
from scipy.ndimage import map_coordinates
from pipeline.common.grid import WORK
from pipeline.photos.camera import see
from pipeline.photos.get import IMG
from pipeline.photos.pick import photos, UP
PX, TOP, LOW, SIDE = 48, 7., 1., 1.5; OUT = WORK/'photos/strip'; Image.MAX_IMAGE_PIXELS = None
def flat(im, c, w, px=PX, up=UP, top=TOP):
    """-> picture, share of it the photo covers"""
    x = np.arange(0, w.long+2*SIDE, 1/px)-SIDE; z = np.arange(top, -LOW, -1/px); u, v = np.meshgrid(x, z); h, b = im.shape[:2]
    a, r, ok = see(c, np.c_[w.x+w.ux*u.ravel()-c.x, w.y+w.uy*u.ravel()-c.y, v.ravel()-up], (b, h)); o = np.zeros((len(a), 3), np.uint8); a, r = np.where(ok, a, 0), np.where(ok, r, 0)
    for k in range(3): o[:, k] = np.where(ok, map_coordinates(im[..., k], [r, a], order=1, mode='nearest'), 0)
    return o.reshape(*u.shape, 3), ok.reshape(u.shape)
def one(q):
    i, rows = q; f = IMG/f'{i}.jpg'
    if not f.exists(): return []
    im = np.asarray(Image.open(f).convert('RGB')); out = []; rows = pd.DataFrame(rows).itertuples()
    for w in rows:
        s, ok = flat(im, C.loc[i], w); m = ok[int((TOP-3.5)*PX):int((TOP-.3)*PX)].mean(0) > .8
        if m.sum() < 2*PX: continue
        k = np.flatnonzero(m); a, b = k[0], k[-1]+1; g = s[int((TOP-4.5)*PX):int((TOP-.5)*PX), a:b].mean(2); name = f'{w.wall}:{i}'.replace(':', '-'); Image.fromarray(s[:, a:b]).save(OUT/f'{name}.jpg', quality=82)
        out.append((name, w.wall, w.rank, i, w.year, a/PX-SIDE, b/PX-SIDE, float(np.abs(np.diff(g, axis=1)).mean()), float(np.abs(np.diff(g, axis=0)).mean()), float(g.mean())))
    return out
def start(c): global C; C = c
if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True); p = pd.read_parquet(WORK/'photos/pick.parquet'); c = photos().set_index('id'); c = c.loc[c.index.intersection(p.id)]; f = WORK/'photos/strips.parquet'; old = pd.read_parquet(f) if f.exists() else None; key = p.wall+':'+p.id
    if old is not None: old = old[(old.wall+':'+old.id).isin(key)]; p = p[~key.isin(old.wall+':'+old.id)]      # only what is new
    with ProcessPoolExecutor(6, initializer=start, initargs=(c,)) as P: r = [x for y in P.map(one, [(i, g.to_dict('records')) for i, g in p.groupby('id')], chunksize=20) for x in y]
    r = pd.DataFrame(r, columns='name wall rank id year t0 t1 sharp down light'.split()); r = pd.concat([old, r], ignore_index=True) if old is not None else r; r.to_parquet(WORK/'photos/strips.parquet'); print(len(r), 'strips of', r.wall.nunique(), 'walls')
