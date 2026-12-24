"""How far each run of photos sits off along its street. A phone's position lags behind the car: whole runs are 5 to 15 m off, the same way for minutes.
Evidence: signs read by read.swift, and fronts and building ends noted by eye, against the shops OpenStreetMap has a point for and the walls' ends. ahead(): metres a photo's picture has to move in the direction of travel."""
import collections, json, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK
from pipeline.photos.pick import photos
from pipeline.photos.signs import words, alike
OUT = WORK/'photos'
class Runs:
    def __init__(s, notes=True):
        D = photos(); D = D[~D.id.duplicated()].set_index('id'); s.P = pd.read_parquet(OUT/'pick.parquet').drop_duplicates('wall').set_index('wall'); D = D.loc[D.index.isin(pd.read_parquet(OUT/'pick.parquet').id)]
        s.seq, s.t, h = D.seq.to_dict(), dict(zip(D.index, D.t.astype('int64')/1e9*(1e9/10**{'s': 0, 'ms': 3, 'us': 6, 'ns': 9}[D.t.dt.unit]))), np.radians(D['head'].astype(float)); s.go = dict(zip(D.index, np.c_[np.sin(h), np.cos(h)])); s.pano = set(D.index[D.pano])
        o = gpd.read_parquet(WORK/'vec/osm_names.parquet'); o = o[o['name'].notna()]; s.osm, s.name = shapely.get_coordinates(o.geometry.centroid), [words(x) for x in o['name']]; s.rare = collections.Counter(t for q in s.name for t in set(q)); s.tree = cKDTree(s.osm); E = []
        st = pd.read_parquet(OUT/'strips.parquet').set_index('name')
        for l in open(OUT/'lines.tsv'):
            l = l.rstrip('\n').split('\t')
            if len(l) != 11 or not l[10] or l[0] not in st.index: continue
            r = st.loc[l[0]]; E += s.hits(r.id, r.wall, r.t0+np.array(l[2:10:2], float).mean()*(r.t1-r.t0), words(l[10]), .93)
        E = pd.DataFrame(E, columns='id shop d w'.split()).drop_duplicates(['id', 'shop']).values.tolist(); s.auto = len(E)
        for i, wall, t, name in s.read() if notes else []:
            if name is None: d = s.along(i, wall, t); E += [[i, -1, d, 2.]] if d is not None else []
            else: E += [list(e) for e in s.hits(i, wall, t, words(name), .8)]
        e = pd.DataFrame(E, columns='id shop d w'.split()); e['seq'] = e.id.map(s.seq); e['t'] = e.id.map(s.t); s.by = {q: g[['t', 'd', 'w', 'shop']].to_numpy(float) for q, g in e.dropna().groupby('seq')}
    def along(s, i, wall, d):
        """d metres along the wall -> metres in the direction of travel; None across it"""
        if i not in s.go or i in s.pano: return None
        w = s.P.loc[wall]; c = s.go[i]@[w.ux, w.uy]; return None if abs(c) < .5 else float(d*np.sign(c))
    def hits(s, i, wall, t, a, least):
        if not a or wall not in s.P.index: return []
        w = s.P.loc[wall]; q = np.array([w.x+w.ux*t, w.y+w.uy*t]); out = []
        for j in s.tree.query_ball_point(q, 32):
            v = s.osm[j]-q
            if abs(v@[w.uy, -w.ux]) < 16 and (k := alike(a, s.name[j], s.rare)) > least and (d := s.along(i, wall, v@[w.ux, w.uy])) is not None: out.append((i, j, d, k))
        return out
    def read(s):
        """by eye: -> photo, wall, metres on the scale and the shop there; or the shift itself and None"""
        for f in sorted((OUT/'notes').glob('*.json')):
            info = {q['no']: q for q in json.load(open(OUT/'sheets'/f.name))}
            for r in json.load(open(f)):
                own = info.get(r.get('no')); q = info.get(r.get('really')) or own
                if not own or not r.get('ok') or not own.get('photos') or any(k in r for k in ('see', 'moved', 'halved', 'stretched', 'squeezed')) or abs(float(r.get('shift') or 0)) == .1: continue
                P, w = s.P, own['wall']
                if r.get('shift') and q is own: yield own['photos'][0], w, -float(r['shift']), None
                for x in r.get('fronts') or []:
                    if x.get('is') and not x.get('was') and x.get('sign') and x.get('from') is not None: yield own['photos'][0], w, (float(x['from'])+float(x['to']))/2, x['is']
    def ahead(s, i, without=-9):
        """-> metres, how sure (0 = nothing known)"""
        e = s.by.get(s.seq.get(i))
        if e is None: return 0., 0
        e = e[e[:, 3] != without]
        for near in (15, 40, 90):
            q = e[np.abs(e[:, 0]-s.t[i]) < near]
            if len(set(q[:, 3])) < 2 and not (q[:, 2] >= 2).any(): continue
            v = np.sort(q[:, 1]); m = min(v, key=lambda c: np.minimum(np.abs(v-c), 6).sum()); g = q[np.abs(q[:, 1]-m) < 4]
            if len(set(g[:, 3])) >= 2 and len(g) > .6*len(q) or (g[:, 2] >= 2).any(): m = float(np.average(g[:, 1], weights=g[:, 2])); return (m, len(g)) if abs(m) >= 3 and len(g) > 1 else (0., len(g) if abs(m) < 3 else 0)      # tested on held-out shops: smaller or single shifts are noise
        return 0., 0
if __name__ == '__main__':
    R = Runs(); a, b, n = [], [], 0
    for q, e in R.by.items():
        ids = [i for i in R.seq if R.seq[i] == q]; T = np.array([R.t[i] for i in ids])
        for t, d, w, shop in e:
            if shop < 0: continue
            c, k = R.ahead(ids[int(np.abs(T-t).argmin())], shop); n += 1
            if k: a.append(abs(d)); b.append(abs(d-c))
    print(f'{R.auto} signs, {sum(map(len, R.by.values()))} pieces of evidence in {len(R.by)} runs; for {len(a)} of {n} the rest of the run tells the shift: off by {np.median(a):.1f} m (nine in ten {np.percentile(a, 90):.1f}) before, {np.median(b):.1f} m ({np.percentile(b, 90):.1f}) after')
