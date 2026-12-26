"""The CC0 pictures the city is made with -> data/raw/textures/<set>/{color,normal,arm,ao,rough,opacity}.jpg and data/raw/models: python -m pipeline.materials.fetch
Poly Haven (names in small letters: color, normal, arm = shade, roughness and metal in one) and ambientCG (names with capitals: ao and rough apart, opacity for leaves), 1024 px. The list is read
from the code that uses the pictures (materials/bake.py, trees/atlas.py, yards/leaves.py), so a new line there is all it takes. What is there already is left alone; delete a folder to fetch it again."""
import io, json, re, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from pipeline.common.grid import RAW
from pipeline.materials.bake import M
HERE = Path(__file__).parents[1]; TEX, MOD = RAW/'textures', RAW/'models'
FIR = 'fir_sapling_medium/textures/fir_sapling_medium_twigs_diff_1k.jpg'

def get(url, tries=4):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'city-map-builder'}), timeout=120).read()
        except OSError as x:
            if getattr(x, 'code', 500) in (401, 403, 404) or k == tries-1: raise           # a refusal is a refusal
            time.sleep(5*2**k)
def put(path, data):
    im = Image.open(io.BytesIO(data)); im.load(); assert im.format == 'JPEG', (path, im.format)
    path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix('.part'); tmp.write_bytes(data); tmp.replace(path); return im.size
def haven(name):
    f = json.loads(get(f'https://api.polyhaven.com/files/{name}')); at = lambda k: f[k]['1k']['jpg']['url']
    return {'color': get(at('Diffuse')), 'normal': get(at('nor_gl')), **({'arm': get(at('arm'))} if 'arm' in f else {'ao': get(at('AO')), 'rough': get(at('Rough'))})}
def ambient(name):
    z = zipfile.ZipFile(io.BytesIO(get(f'https://ambientcg.com/get?file={name}_1K-JPG.zip'))); has = {n.rsplit('_', 1)[-1]: n for n in z.namelist() if n.endswith('.jpg')}
    return {k: z.read(has[v]) for k, v in dict(color='Color.jpg', normal='NormalGL.jpg', ao='AmbientOcclusion.jpg', rough='Roughness.jpg', opacity='Opacity.jpg').items() if v in has}
def one(name):
    d = TEX/name
    if (d/'done').exists(): return f'{name}: there'
    try: got = (ambient if name[0].isupper() else haven)(name)
    except Exception as x: return f'{name}: FAILED, {type(x).__name__} {x}'
    sizes = {k: put(d/f'{k}.jpg', v) for k, v in got.items()}; (d/'done').touch(); return f'{name}: {sizes}'
def fir(_):
    if (MOD/FIR).exists(): return 'fir twigs: there'
    f = json.loads(get('https://api.polyhaven.com/files/fir_sapling_medium')); url = next((u for u in re.findall(r'https://[^"]+', json.dumps(f)) if u.endswith('/fir_sapling_medium_twigs_diff_1k.jpg')), None)
    return f'fir twigs: {put(MOD/FIR, get(url))}' if url else 'fir twigs: FAILED, not in the list of files'
if __name__ == '__main__':
    names = sorted({v[0] for v in M.values() if not v[0].startswith('synth_')} | {n for f in ('trees/atlas.py', 'yards/leaves.py') for n in re.findall(r"cuts?\('(\w+)'", (HERE/f).read_text())})
    with ThreadPoolExecutor(6) as p: out = [*p.map(one, names), fir(0)]
    print(*out, sep='\n'); bad = [o for o in out if 'FAILED' in o]; print(len(names)+1, 'sets,', len(bad), 'failed'); sys.exit(bool(bad))
