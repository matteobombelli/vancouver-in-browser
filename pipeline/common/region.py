"""The region: every source tile of the city and of the towns around it, as data in region.json.
usage: python -m pipeline.common.region   (rewrites region.json from the city boundary and data/work/lead/towns.json, without town tiles that the scan shows to be only sea)"""
import json, pathlib
FILE = pathlib.Path(__file__).with_name('region.json')
_tiles = json.loads(FILE.read_text()) if FILE.exists() else {}
_town = {t: k for k, l in _tiles.items() for t in l}
def region(): return list(_town)
def town(src):
    """'city' | 'ubc' | 'nv' (North Vancouver) | 'ri' (Richmond) | 'by' (Burnaby) | 'nw' (New Westminster) | 'wv' (West Vancouver), None outside the region."""
    return _town.get(src)

def sea(src):
    """True if the whole tile is scanned and nothing in it is land: no patch of 1000 m2 that stays over 1.5 m (jetties and breakwaters count as land, boats and floating logs don't)."""
    import numpy as np
    from scipy.ndimage import label
    from .grid import leaves, parse
    from .scan import DIR
    f = [DIR/f'{l}.npy' for l in leaves(src)]; e0, n0 = parse(src); n = np.zeros(300*300, int)
    if not all(p.exists() for p in f): return False
    for p in f:
        r = np.load(p, mmap_mode='r'); a, b = parse(p.stem); k = (r['z'] > 5150) & (r['c'] != 9)        # cm from -50 m; 9 = water
        n += np.bincount(np.minimum(r['y'][k]//500+(b-n0)//5, 299).astype(int)*300+np.minimum(r['x'][k]//500+(a-e0)//5, 299).astype(int), minlength=300*300)
    return np.bincount(label(n.reshape(300, 300) >= 3, np.ones((3, 3)))[0].ravel())[1:].max(initial=0) < 40           # cells of 5 m

if __name__ == '__main__':
    from .grid import WORK
    from .scan import inside as city
    t = {'city': city(), **json.loads((WORK/'lead/towns.json').read_text())}; c = set(t['city'])
    for k in t:
        if k != 'city': t[k] = [s for s in t[k] if s not in c]; wet = [s for s in t[k] if sea(s)]; t[k] = [s for s in t[k] if s not in wet]; print(k, len(t[k]), 'tiles; only sea:', wet)
    FILE.write_text('{'+',\n'.join(f' "{k}": {json.dumps(v)}' for k, v in t.items())+'}\n')
