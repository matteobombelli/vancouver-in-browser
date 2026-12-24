"""Signs read in the photos, matched to the shops we know -> data/work/photos/signs.parquet: shop name, where its sign hangs (EPSG:26910, on the wall), in how many photos, newest year.
Lines of text come from read.swift (lines.tsv), run over the flattened walls of strip.py. usage: python -m pipeline.photos.signs [STRIPS LINES]"""
import sys, re, glob, difflib, unicodedata, collections, numpy as np, pandas as pd
from pipeline.common.grid import WORK
from pipeline.photos.strip import PX, TOP, LOW
OUT = WORK/'photos'
DULL = set('the and restaurant cafe coffee store shop salon beauty hair spa nails dental clinic centre center market foods food vancouver canada studio services service bar grill kitchen house pharmacy medical health group inc ltd company for sale lease open now international trading west east north south main street broadway kingsway fraser victoria granville hastings robson davie bakery pizza sushi barber wellness insurance travel law office auto repair bank jewellery jewelry massage therapy acupuncture optical flowers florist cleaners laundry liquor wine beer grocery supermarket produce'.split())
def words(t): return re.findall(r'[a-z0-9]+', unicodedata.normalize('NFKD', t.replace('’', "'")).encode('ascii', 'ignore').decode().lower().replace("'", ''))
def shops():
    n = pd.concat([pd.read_parquet(f) for f in glob.glob(str(WORK/'names/*_names.parquet'))]); n = n[n.source.str.contains('survey|osm|licence') & n.role.isin(['shop', 'upstairs']) & ~n.name.eq('For Lease')].reset_index(drop=True); n['w'] = [words(x) for x in n.name]; return n
def alike(line, name, rare):
    """0-1: how surely the line of text names the shop"""
    a, b = ''.join(line), ''.join(name)
    if len(a) < 3 or len(b) < 2: return 0
    whole = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio(); s = whole if whole > .74 and len(a) >= 4 and not set(line) <= DULL or a == b else 0
    for t in name:                                   # one telling word of the name
        if len(t) < 4 or t in DULL or t.isdigit(): continue
        m = max((difflib.SequenceMatcher(None, t, x, autojunk=False).ratio() for x in line if abs(len(x)-len(t)) < 3), default=0)
        if m >= (.86 if len(t) > 5 else .99): s = max(s, m*(.95 if rare[t] <= 5 else .8 if rare[t] <= 25 else .6))
    return s
def main(strips, lines):
    S = pd.read_parquet(strips).set_index('name'); N = shops(); rare = collections.Counter(t for w in N.w for t in set(w)); xy = N[['x', 'y']].to_numpy(float); from scipy.spatial import cKDTree; T = cKDTree(xy)
    P = pd.read_parquet(OUT/'pick.parquet').drop_duplicates('wall').set_index('wall'); L = [l.rstrip('\n').split('\t') for l in open(lines)]; L = [l for l in L if len(l) == 11 and l[10]]; hit, text = [], []
    by = collections.defaultdict(list)
    for l in L: by[l[0]].append(l)
    for name, ls in by.items():
        if name not in S.index: continue
        s = S.loc[name]; w = P.loc[s.wall]; wide = s.t1-s.t0; c = np.array([w.x+w.ux*w.long/2, w.y+w.uy*w.long/2]); near = [j for j in T.query_ball_point(c, w.long/2+28) if N.ny[j]*(-w.ux)+N.nx[j]*w.uy > .7 or N.role[j] == 'upstairs']; best = {}
        for l in ls:
            q = np.array(l[2:10], float); t = s.t0+q[[0, 2, 4, 6]].mean()*wide; z = TOP-q[[1, 3, 5, 7]].mean()*(TOP+LOW); high = (q[[5, 7]].mean()-q[[1, 3]].mean())*(TOP+LOW); a = words(l[10])
            if z < .3 or not a: continue
            text.append((s.wall, s.id, s.year, round(float(t), 2), round(float(z), 2), round(float(high), 2), round(float(np.ptp(q[[0, 2, 4, 6]])*wide), 2), l[10]))
            for j in near:
                k = alike(a, N.w[j], rare)
                if k > .55: best.setdefault(j, []).append((k*(min(high, .5)+.2), k, t))
        for j, b in best.items(): b = max(b); hit.append((s.wall, s.id, s.year, N.name[j], N.bid[j], b[1], b[2]))
    text = pd.DataFrame(text, columns='wall id year t z high wide text'.split()); f = OUT/'text.parquet'; was = pd.read_parquet(f) if f.exists() else None      # walls read before keep what was found then: their shops have been moved by it since
    if was is not None: text = pd.concat([was, text[~text.wall.isin(was.wall)]], ignore_index=True); hit = [h for h in hit if h[0] not in set(was.wall)]
    h = pd.DataFrame(hit, columns='wall id year shop bid sure t'.split()); h.to_parquet(OUT/'hits.parquet'); out = []
    for (wall, shop, bid), g in h.groupby(['wall', 'shop', 'bid']):
        g = max((g[(g.t-v).abs() < 3] for v in g.t), key=lambda q: q.sure.sum()); w = P.loc[wall]; t = float(np.average(g.t, weights=g.sure)); out.append((shop, int(bid), wall, w.x+w.ux*t, w.y+w.uy*t, t, w.long, len(g), g.t.std() if len(g) > 1 else np.nan, float(g.sure.max()), int(g.year.max())))
    r = pd.DataFrame(out, columns='shop bid wall x y t long photos spread sure year'.split()); r = r if was is None else pd.concat([pd.read_parquet(OUT/'signs.parquet'), r], ignore_index=True); text.to_parquet(f); r.to_parquet(OUT/'signs.parquet'); own = r[r.bid == r.wall.str.split(':').str[1].astype('int64')]
    print(f'{len(L)} lines of text, {len(r)} signs of {r.groupby(["shop", "bid"]).ngroups} shops, {own.groupby(["shop", "bid"]).ngroups} on their own building; seen twice or more {(r.photos > 1).sum()}, spread {r.spread.median():.2f} m'); return r
if __name__ == '__main__': main(*(sys.argv[1:] or [OUT/'strips.parquet', OUT/'lines.tsv']))
