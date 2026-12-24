"""Scan tiles of the other towns, straight from Metro Vancouver's open data into data/work/scan (the raw file is deleted once split).
usage: python -m pipeline.common.fetch_scan nv|ri|by|wv SRC [SRC ...]      python -m pipeline.common.fetch_scan disk SRC ...  (UBC: already in the city's zip)"""
import sys, time, pathlib
from concurrent.futures import ProcessPoolExecutor
from pipeline.common.grid import RAW, leaves
from pipeline.common.scan import DIR, split
from pipeline.common.fetch_member import listing, fetch
ITEM = {'nv': '4210878817624e3dac39026838131e43', 'ri': 'e8f531b04e7d432b8deff7e825c657d0',
        'by': 'c307a50f2e20448fb56ba00e1e147578', 'wv': 'e7044067fc2e4e6499558b33030bcd17'}   # "North Vancouver / Richmond / Burnaby / West Vancouver Area Classified LiDAR 2022"
def one(job):
    item, m = job; src = pathlib.PurePath(m[0]).stem
    if all((DIR/f'{l}.npy').exists() for l in leaves(src)): return src
    out = RAW/'town'/f'{src}.las'; out.parent.mkdir(parents=True, exist_ok=True)
    for k in range(4):
        try: fetch(item, *m, out); break
        except Exception as e: print('again', src, repr(e)[:120], flush=True); time.sleep(5*(k+1))
    else: raise RuntimeError(src)
    split(src, out); return src
if __name__ == '__main__':
    town, want = sys.argv[1], set(sys.argv[2:])
    with ProcessPoolExecutor(3 if town != 'disk' else 2) as pool:
        if town == 'disk': n = len(list(pool.map(split, sorted(want))))
        else:
            jobs = [(ITEM[town], m) for m in listing(ITEM[town]) if m[0].endswith('.las') and pathlib.PurePath(m[0]).stem in want]
            assert len(jobs) == len(want), want-{pathlib.PurePath(m[0]).stem for _, m in jobs}; n = len(list(pool.map(one, jobs)))
    print('done', town, n)
