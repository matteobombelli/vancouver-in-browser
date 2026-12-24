"""What the street photos tell us, as two small tables kept with the code (facts read from pictures, no pictures):
shops.tsv  bid, shop, x, y (middle of its front, or its sign), wide (its front in metres, 0 = not seen), door (metres to the right of the middle, seen from the street; empty = not seen), form (fascia, letters, awning or empty), board, ink (of its sign), year, how: 'read' = seen in a photo whose place is sure, 'about' = seen, the order is right and the place within some 5 m, 'sign' = found by its lettering alone, 'hand' = measured from several photos (hand_shops.tsv and hand_walls.tsv, which win over the rest)
walls.tsv  bid, x, y, wall (#rrggbb), matter, year
usage: python -m pipeline.photos.seen [all]   writes them from data/work/photos/signs.parquet and data/work/photos/notes/*.json (see sheets.py). Buildings already in them keep their rows, so photos of a new town do not nudge the old streets; 'all' writes every row anew"""
import json, re, sys, numpy as np, pandas as pd
from pathlib import Path
from pipeline.common.grid import WORK
HERE = Path(__file__).parent
def table(name):
    f = HERE/f'{name}.tsv'; t = pd.read_csv(f, sep='\t', keep_default_na=False, dtype=str) if f.exists() else pd.DataFrame(columns=['bid']); t['bid'] = t.bid.astype('int64')
    for c in ('x', 'y', 'wide', 'door', 'year'):
        if c in t: t[c] = pd.to_numeric(t[c], errors='coerce')
    return {b: g.to_dict('records') for b, g in t.groupby('bid')}
def hexed(c): return c if isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c) else ''
def paint(c):
    """The colour a wall has in a photo -> the colour to give it, so that it looks like that in the viewer: the film curve (viewer/src/core/day.ts) makes colours stronger, most of all in the shade, just as the camera did already. Greys stay as they are."""
    x = np.geomspace(1e-5, 8, 6000); p = x**1.4; f = p/(p**.97*1.0492+.3295); w = np.array([.21, .72, .07]); v = np.maximum((np.array([int(c[i:i+2], 16) for i in (1, 3, 5)])/255)**2.2, 1e-4)
    v = v/(v@w)*np.interp(.5*(v@w), x, f); g = v.mean(); y = np.interp(np.clip(g+(v-g)*.94/1.1, 1e-5, .98), f, x); m = y.mean(); return tuple(int(k) for k in np.round(np.clip(np.maximum((y-.06*m)/.94, 0)/.5, 0, 1)**(1/2.2)*255))      # .5: a wall between sun and shade
def place(R, r, own, q, w):
    """-> how far the picture's scale is off (metres to take from what was read), how we know: 'read' = surely, 'about' = the order is right, the place roughly"""
    if any(k in r for k in ('see', 'moved', 'halved', 'stretched')): return float(r.get('shift') or 0), 'read'      # its metres were brought onto the wall by the reader
    if r.get('shift') and abs(float(r['shift'])) < 30: return float(r['shift']), 'about' if r.get('squeezed') else 'read'      # squeezed: only one end fits
    d, k = R.ahead(own['photos'][0]) if own.get('photos') and own['photos'][0] in R.seq else (0, 0)
    if k: d = R.along(own['photos'][0], own['wall'], d)
    if k and d is not None: return -d, 'read'
    F = [x for x in r.get('fronts') or [] if x.get('from') is not None and x.get('to') is not None]
    if not F: return 0., 'about'
    a, b = min(float(x['from']) for x in F), max(float(x['to']) for x in F); wide = q['b']-q['a']
    if .8*wide < b-a < 1.15*wide and w.long <= wide+.1: return (a+b)/2-w.long/2, 'read'      # the whole wall, end to end
    return (a if a < 0 else b-w.long if b > w.long else 0.) if b-a < w.long else 0., 'about'
def elsewhere(spare, named):
    """Signs read on a wall whose list does not have them: the shop is listed next door or round the corner -> its rows, on the wall where the sign hangs."""
    from scipy.spatial import cKDTree; from pipeline.photos.signs import words, alike; import collections
    N = pd.concat([pd.read_parquet(f, columns=['name', 'role', 'x', 'y']) for f in sorted((WORK/'names').glob('*_names.parquet'))]); N = N[N.role.isin(['shop', 'upstairs'])].reset_index(drop=True); T = cKDTree(N[['x', 'y']].values); W = [words(x) for x in N.name]; rare = collections.Counter(t for w in W for t in set(w)); out = []; known = lambda b, row: any(s[1] == b and np.hypot(s[2]-row[2], s[3]-row[3]) < 100 for s in [*named, *out])
    for sign, row in spare:
        a = words(sign); c = [(alike(a, W[j], rare), -np.hypot(N.x[j]-row[2], N.y[j]-row[3]), N.name[j]) for j in T.query_ball_point(row[2:4], 45)] if a else []
        if c and (b := max(c))[0] > .9 and not known(b[2], row): out.append((row[0], b[2], *row[2:]))
    return out
def keep(t, name, order):
    f = HERE/f'{name}.tsv'; hand = set(pd.read_csv(HERE/f'hand_{name}.tsv', sep='\t').bid)
    if f.exists() and 'all' not in sys.argv: was = pd.read_csv(f, sep='\t', keep_default_na=False); was = was[~was.bid.isin(hand)]; t = pd.concat([was, t[~t.bid.isin(was.bid)]]).sort_values(order)
    t.to_csv(f, sep='\t', index=False)
def main():
    P = pd.read_parquet(WORK/'photos/pick.parquet').drop_duplicates('wall').set_index('wall'); from pipeline.photos.align import Runs; R = Runs(); shops, walls, n, spare = [], [], dict(pieces=0, useless=0, fronts=0, named=0, by_order=0), []
    for f in sorted((WORK/'photos/notes').glob('*.json')):
        info = {q['no']: q for q in json.load(open(WORK/'photos/sheets'/f.name))}
        for r in json.load(open(f)):
            own = info.get(r.get('no')); q = info.get(r.get('really')) or own; n['pieces'] += 1
            if not q or not r.get('ok') or q['wall'] not in P.index: n['useless'] += 1; continue
            w = P.loc[q['wall']]; bid = int(q['wall'].split(':')[1]); year = max(own['years']); off, how = place(R, r, own, q, w); n[how] = n.get(how, 0)+1; at = lambda t: (round(w.x+w.ux*t, 2), round(w.y+w.uy*t, 2))
            if hexed(r.get('wall')): walls.append((bid, *at((q['a']+q['b'])/2), r['wall'].lower(), r.get('matter') or '', year))
            F = [dict(x, a=float(x['from'])-off, b=float(x['to'])-off) for x in r.get('fronts') or [] if x.get('from') is not None and x.get('to') is not None and float(x['to'])-float(x['from']) > .8]; n['fronts'] += len(F); names = [h['name'] for h in q['shops'] if h['name'] != 'For Lease']
            S = [x for x in F if x.get('kind') == 'shop']; used = {x['is'] for x in S if x.get('is') in names}; n['named'] += len(used)
            for x in S:
                if x.get('is') not in names: x['is'] = None
            rest = [h for h in names if h not in used]; free = [x for x in S if not x['is']]
            if rest and not r.get('strange') and len(rest) == len(free) and q['a'] == 0 and q['b'] >= w.long-.1:      # as many shops left as fronts: in the order of their numbers
                for h, x in zip(rest, sorted(free, key=lambda x: x['a'])): x['is'], x['was'] = h, True
                n['by_order'] += len(rest)
            for x in F:
                m = (x['a']+x['b'])/2; door = None if r.get('squeezed') else x.get('door'); door = round(float(door)-off-m, 2) if isinstance(door, (int, float)) and x['a']-.5 <= door-off <= x['b']+.5 else ''; true = not x.get('was')
                if x.get('kind') == 'shop' and not x.get('is') and x.get('sign'): spare.append((x['sign'], (bid, None, *at(m), 0. if r.get('squeezed') else round(x['b']-x['a'], 1), door, x.get('form') or '', hexed(x.get('board')).lower(), hexed(x.get('ink')).lower(), year, how)))
                if x.get('kind') == 'lobby': shops.append((bid, '*lobby', *at(m+(door or 0)), round(x['b']-x['a'], 1), '', '', '', '', year, how))
                elif x.get('is') and x.get('kind') == 'shop': shops.append((bid, x['is'], *at(m), 0. if r.get('squeezed') else round(x['b']-x['a'], 1), door, (x.get('form') or '') if true else '', hexed(x.get('board')).lower() if true else '', hexed(x.get('ink')).lower() if true else '', year, how))
    shops += elsewhere(spare, shops); n['listed_elsewhere'] = len(shops)-n['named']-n['by_order']-sum(s[1] == '*lobby' for s in shops)
    done = {(s[0], s[1]) for s in shops}; h = pd.read_parquet(WORK/'photos/hits.parquet'); at = {i: R.ahead(i) for i in h.id.unique() if i in R.seq}
    move = [(R.along(i, w, at[i][0]) if i in at and at[i][1] and w in R.P.index else None) for i, w in zip(h.id, h.wall)]; h['sure_place'] = [m is not None for m in move]; h['t'] += [m or 0 for m in move]; h['own'] = [int(w.split(':')[1]) for w in h.wall]; signs = []
    for (bid, shop), g in h[h.sure > .75].groupby(['bid', 'shop']):
        if (bid, shop) in done: continue
        if g.sure_place.any(): g = g[g.sure_place]
        g = max((g[(g.t-v).abs() < 3] for v in g.t), key=lambda q: q.sure.sum()); g = g[g.wall == g.wall.mode()[0]]; w = P.loc[g.wall.iloc[0]]; t = float(np.average(g.t, weights=g.sure)); own = int(g.own.iloc[0])
        if (g.sure.max() > .9 or len(g) > 1) and (own == bid or len(g) > 1 and g.sure_place.any()) and -1.5 < t < w.long+1.5: signs.append((own, shop, round(w.x+w.ux*t, 2), round(w.y+w.uy*t, 2), 0, '', '', '', '', int(g.year.max()), 'sign' if g.sure_place.any() else 'about'))
    s = pd.DataFrame(shops+signs, columns='bid shop x y wide door form board ink year how'.split()); s = pd.concat([s[s.shop == '*lobby'], s[s.shop != '*lobby'].sort_values('year').drop_duplicates(['bid', 'shop'], keep='last')]); H = pd.read_csv(HERE/'hand_shops.tsv', sep='\t', keep_default_na=False)
    s = pd.concat([s[~(s.bid.astype(str)+s.shop).isin(H.bid.astype(str)+H.shop)], H]).sort_values(['bid', 'x', 'y', 'shop']); keep(s, 'shops', ['bid', 'x', 'y', 'shop'])
    v = pd.DataFrame(walls, columns='bid x y wall matter year'.split()).sort_values(['bid', 'year', 'x']).drop_duplicates('bid', keep='last'); G = pd.read_csv(HERE/'hand_walls.tsv', sep='\t'); keep(pd.concat([v[~v.bid.isin(G.bid)], G]).sort_values('bid'), 'walls', ['bid']); print(n, 'by sign alone', len(signs), 'walls', len(walls))
if __name__ == '__main__': main()
