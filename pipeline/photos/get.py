"""Street photos from Mapillary (CC BY-SA 4.0, through its API): get(ids) -> data/work/photos/img/ID.jpg, 2048 px wide.
The token stays in data/mapillary.token and goes only to graph.mapillary.com, in a header. The pictures are for reading signs, doors and colours; none is shown in the viewer."""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pipeline.common.grid import WORK
IMG = WORK/'photos/img'; TOKEN = WORK.parent/'mapillary.token'

def fetch(url, head={}, tries=4):
    for t in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'map-research', **head}), timeout=40).read()
        except Exception as x: err = f'{type(x).__name__} {getattr(x, "code", "")}'; time.sleep(1.5*(t+1))
    raise RuntimeError(err)                           # never the address: it is signed

def get(ids, size=2048):
    IMG.mkdir(parents=True, exist_ok=True); want = [i for i in dict.fromkeys(map(str, ids)) if not (IMG/f'{i}.jpg').exists()]; key = {'Authorization': 'OAuth '+TOKEN.read_text().strip()}
    def links(part):                                  # the links expire: asked for right before use
        return {k: v.get(f'thumb_{size}_url') for k, v in json.loads(fetch(f'https://graph.mapillary.com/?ids={",".join(part)}&fields=thumb_{size}_url', key)).items()}
    def save(q):
        i, u = q
        try: b = fetch(u)
        except RuntimeError as x: return str(x)
        t = IMG/f'{i}.part'; t.write_bytes(b); os.replace(t, IMG/f'{i}.jpg'); return len(b)
    done, bad = 0, []
    with ThreadPoolExecutor(12) as P:
        for k in range(0, len(want), 48):
            for r in P.map(save, [(i, u) for i, u in links(want[k:k+48]).items() if u]):
                if isinstance(r, int): done += r
                else: bad.append(r)
    print(f'{len(want)-len(bad)} photos, {done/1e6:.0f} MB' + (f', {len(bad)} failed {bad[:2]}' if bad else '')); return len(want)

if __name__ == '__main__': get(sys.argv[1:])
