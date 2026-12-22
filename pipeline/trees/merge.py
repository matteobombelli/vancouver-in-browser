"""All tile parts -> viewer/public/tiles/trees/trees.bin: python -m pipeline.trees.merge
The conifer classifier for crowns without a record is trained here, on every tile's recorded crowns."""
import json, numpy as np, pandas as pd
from pipeline.common.grid import WORK, OUT, world
from pipeline.trees.kinds import NAMES

PARTS = WORK/'G11/parts'
ORIGIN, SCALE = (-7600, -10, -6800), 0.25
CUT = 0.5                                     # call an unrecorded crown a conifer only above this probability

def features(t):
    ratio = np.log(t.height/t.radius); slope = np.clip(t.slope, 0, 6); multi = t.multi
    return np.c_[ratio, ratio**2, slope, multi, multi**2, np.log(t.height), np.log(t.radius), np.clip(t.elong, 1, 4),
                 np.log(t.points/t.area)].astype(float)

def fit(x, y, ridge=3.0):
    """Ridge-regularised logistic regression by Newton steps; returns a predictor."""
    mu, sd = x.mean(0), x.std(0)+1e-9
    a = np.c_[np.ones(len(x)), (x-mu)/sd]; w = np.zeros(a.shape[1]); lam = np.r_[0, np.full(x.shape[1], ridge)]
    for _ in range(30):
        p = 1/(1+np.exp(-np.clip(a@w, -30, 30)))
        w -= np.linalg.solve((a*(p*(1-p))[:, None]).T@a + np.diag(lam+1e-8), a.T@(p-y) + lam*w)
    return lambda q: 1/(1+np.exp(-np.clip(np.c_[np.ones(len(q)), (q-mu)/sd]@w, -30, 30)))

def confusion(truth, said):
    m = [[int((~truth & ~said).sum()), int((~truth & said).sum())], [int((truth & ~said).sum()), int((truth & said).sum())]]
    return dict(accuracy=round(float((truth == said).mean()), 4), broadleaf_as=m[0], conifer_as=m[1],
                precision=round(m[1][1]/max(m[1][1]+m[0][1], 1), 2), recall=round(m[1][1]/max(sum(m[1]), 1), 2))

def classify(t):
    """Kind of every row; also reports the spatial hold-out (250 m blocks, 5 folds)."""
    crown = t.src.to_numpy() == 'scan'; rec = t.rec.to_numpy().astype(int)
    lab = crown & (rec >= 0); x = features(t[crown]); at = np.cumsum(crown)-1
    xl, y = x[at[lab]], np.isin(rec[lab], [1, 6])
    e, n = (t.e.to_numpy()[lab]//250).astype(int), (t.n.to_numpy()[lab]//250).astype(int)
    fold = (e + 2*n) % 5
    p = np.zeros(len(y))
    for f in range(5): p[fold == f] = fit(xl[fold != f], y[fold != f])(xl[fold == f])
    print('hold-out n', len(y), 'conifers', int(y.sum()), '[said broadleaf, said conifer]')
    print('  before', confusion(y, t.kind.to_numpy()[lab] == 1))
    print('  after ', confusion(y, p > CUT))
    print('  all broadleaf accuracy', round(float(1-y.mean()), 4))
    out = np.maximum(rec, 0)
    unknown = rec < 0
    guess = np.zeros(len(t), bool); guess[crown] = fit(xl, y)(x) > CUT
    out[unknown] = guess[unknown]
    print('unrecorded crowns', int((unknown & crown).sum()), 'called conifer: before', int(t.kind.to_numpy()[unknown & crown].sum()), 'after', int(guess[unknown].sum()))
    return out

def merge():
    t = pd.concat([pd.read_parquet(f) for f in sorted(PARTS.glob('*.parquet'))], ignore_index=True)
    kind = classify(t)
    wx, wy, wz = world(t.e.to_numpy(), t.n.to_numpy(), t.z.to_numpy())
    r = np.zeros(len(t), np.dtype([('x', '<u2'), ('y', '<u2'), ('z', '<u2'), ('height', 'u1'), ('radius', 'u1'), ('kind', 'u1'), ('seed', 'u1')]))
    for k, v, o in zip('xyz', (wx, wy, wz), ORIGIN):
        q = np.round((v-o)/SCALE); assert q.min() >= 0 and q.max() <= 65535, f'{k} outside the u16 range'; r[k] = q
    r['height'] = np.clip(np.round(t.height/0.5), 0, 255); r['radius'] = np.clip(np.round(t.radius/0.1), 0, 255)
    r['kind'], r['seed'] = kind, t.seed
    dest = OUT/'trees'; dest.mkdir(parents=True, exist_ok=True); (dest/'trees.bin').write_bytes(r.tobytes())
    json.dump(dict(file='trees.bin', count=len(r), stride=r.itemsize, origin=ORIGIN, scale=SCALE,
                   fields=[[k, r.dtype[k].str, r.dtype.fields[k][1]] for k in r.dtype.names],
                   units=dict(height=0.5, radius=0.1, kind=NAMES)), open(dest/'trees.json', 'w'))
    print('trees', len(r), {NAMES[k]: int(v) for k, v in enumerate(np.bincount(kind, minlength=len(NAMES)))})
    return t.assign(kind=kind)

if __name__ == '__main__':
    merge()
