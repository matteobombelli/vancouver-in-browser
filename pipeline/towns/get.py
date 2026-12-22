"""One polite, cached download. Raw files live in data/work/D1/<source>/; delete one to fetch it again."""
import os, time, urllib.request
from pipeline.common.grid import WORK
RAW = WORK/'D1'
def get(url, path, tries=3):
    """The file at `path` (under data/work/D1), downloaded if it isn't there yet. A refusal (403...) is raised, not worked around."""
    p = RAW/path
    if p.exists(): return p
    p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_name(p.name+'.part')
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'city-map-builder'}), timeout=180) as r, open(tmp, 'wb') as f:
                while b := r.read(1 << 20): f.write(b)
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or k == tries-1: raise
        except OSError:
            if k == tries-1: raise
        time.sleep(10*(k+1))
    os.replace(tmp, p); return p
