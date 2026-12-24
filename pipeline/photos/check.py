"""Are the notes complete and sane? usage: python -m pipeline.photos.check [FROM TO]   (sheet numbers)"""
import json, re, sys
from pipeline.common.grid import WORK
D = WORK/'photos'; FORM = {'fascia', 'letters', 'awning', None}; KIND = {'shop', 'lobby', 'garage', 'blank'}; MATTER = {'brick', 'stucco', 'concrete', 'stone', 'wood', 'metal', 'glass', 'tile', None}; col = lambda c: c is None or isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c)
a, b = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (0, 10**6); bad = 0; n = dict(sheets=0, missing=0, pieces=0, ok=0, fronts=0, named=0, doors=0)
for f in sorted((D/'sheets').glob('*.json')):
    if not a <= int(f.stem) <= b: continue
    say = lambda *x: print(f.stem, *x); q = {p['no']: p for p in json.load(open(f))}; g = D/'notes'/f.name; n['sheets'] += 1
    if not g.exists(): n['missing'] += 1; continue
    try: r = json.load(open(g))
    except ValueError as e: say('not JSON:', e); bad += 1; continue
    if [x.get('no') for x in r] != list(q): say('pieces differ:', set(q)-{x.get('no') for x in r}, {x.get('no') for x in r}-set(q)); bad += 1
    names = {h['name'] for p in q.values() for h in p['shops']}
    for x in r:
        n['pieces'] += 1
        if not x.get('ok'): continue
        n['ok'] += 1; at = -99
        if x.get('really') and x['really'] not in q: say(x['no'], 'really?'); bad += 1
        if not col(x.get('wall')) or x.get('matter') not in MATTER: say(x['no'], 'wall', x.get('wall'), x.get('matter')); bad += 1
        for y in x.get('fronts') or []:
            n['fronts'] += 1; n['named'] += bool(y.get('is')); n['doors'] += y.get('door') is not None
            if not (isinstance(y.get('from'), (int, float)) and isinstance(y.get('to'), (int, float)) and y['from'] < y['to'] and y['from'] >= at-.3): say(x['no'], 'metres', y.get('from'), y.get('to')); bad += 1
            else: at = y['to']
            if y.get('is') and y['is'] not in names: say(x['no'], 'not in the red lists:', y['is']); bad += 1
            if y.get('form') not in FORM or y.get('kind') not in KIND or not col(y.get('board')) or not col(y.get('ink')): say(x['no'], 'form, kind or colour', y.get('form'), y.get('kind'), y.get('board'), y.get('ink')); bad += 1
print(n, 'faults', bad); sys.exit(bool(bad or n['missing']))
