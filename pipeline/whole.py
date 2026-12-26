"""Is the region complete? Every tileset link has its file, every index its parts, and every tile every layer it should have.
usage: python -m pipeline.whole      (what each layer itself promises is checked by `python -m pipeline.city LAYER.check`)"""
import json, collections
from pipeline.common.grid import OUT, WORK
from pipeline.common.region import region
T = region(); mb = lambda ps: sum(p.stat().st_size for p in ps)/1e6; bad = 0
def links(n, base):
    if n.get('content'): yield base/n['content']['uri']
    for c in n.get('children', []): yield from links(c, base)
print(f'{len(T)} tiles'); land = {s for s in T if (WORK/'logs/streets.pack'/f'{s}.ok').exists() and (WORK/'nodes/streets'/f'{s}.json').exists()}
for d in sorted(p for p in OUT.iterdir() if p.is_dir()):
    files = [p for p in d.rglob('*') if p.is_file() and not p.name.startswith('.')]; note = ''; stem = collections.Counter(p.stem for p in files)
    if (d/'tileset.json').exists():
        want = set(links(json.loads((d/'tileset.json').read_text())['root'], d)); have = {p for p in files if p.suffix in ('.glb', '.b3dm')}
        nested = {q for p in want if p.suffix == '.json' and p.exists() for q in links(json.loads(p.read_text())['root'], p.parent)}; want |= nested; lost, spare = [p for p in want if not p.exists()], have-want
        bad += len(lost); note = f'{len(want)} linked, {len(lost)} missing {[p.name for p in lost[:4]]}, {len(spare)} unused ({mb(spare):.1f} MB)'
    if (d/'index.json').exists() and d.name in ('trees', 'furniture', 'cars', 'grass', 'wires', 'pylons', 'covers', 'balconies', 'shops', 'rooftops', 'yards', 'interiors', 'roads', 'walks', 'nature'):
        i = json.loads((d/'index.json').read_text()); keys = set(i['tiles']) if d.name == 'walks' else set(json.dumps(i).replace('"', ' ').replace('/', ' ').replace('.', ' ').split()); inside = {s for s in T if s in keys}; there = inside if (d/'tileset.json').exists() else {s for s in T if s in stem}
        no = sorted(land-inside); bad += len(inside-there); note += f' index {len(inside)}, without a file {sorted(inside-there)[:4]}, tiles with streets but not in it {len(no)} {no[:6]}'
    print(f'{d.name:11s} {len(files):5d} files {mb(files):8.1f} MB  {note}')
raise SystemExit(bad > 0)
