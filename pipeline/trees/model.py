"""Conifer or broadleaf, for crowns no record says anything about. A small logistic regression on crown shape.
Trained once, on the recorded crowns of a downtown, a forest and a housing tile: python -m pipeline.trees.model
pack.py applies it from data/work/trees/model.json."""
import json, numpy as np
from pipeline.common.grid import WORK

FILE = WORK/'trees/model.json'
TRAIN = ['490500_5458500', '487500_5460000', '489000_5457000']
CUT = 0.5                                     # call an unrecorded crown a conifer only above this probability

def features(t):
    t = t.astype({k: float for k in ('height', 'radius', 'slope', 'multi', 'elong', 'points', 'area')})
    ratio = np.log(t.height/t.radius); slope = np.clip(t.slope, 0, 6); multi = t.multi
    return np.c_[ratio, ratio**2, slope, multi, multi**2, np.log(t.height), np.log(t.radius), np.clip(t.elong, 1, 4),
                 np.log(t.points/t.area)].astype(float)

def fit(x, y, v=None, ridge=3.0):
    """Ridge-regularised logistic regression by Newton steps; v = weight of each sample (mean 1)."""
    v = np.ones(len(y)) if v is None else v
    mu, sd = x.mean(0), x.std(0)+1e-9
    a = np.c_[np.ones(len(x)), (x-mu)/sd]; w = np.zeros(a.shape[1]); lam = np.r_[0, np.full(x.shape[1], ridge)]
    for _ in range(30):
        p = 1/(1+np.exp(-np.clip(a@w, -30, 30)))
        w -= np.linalg.solve((a*(v*p*(1-p))[:, None]).T@a + np.diag(lam+1e-8), a.T@(v*(p-y)) + lam*w)
    return dict(mu=mu.tolist(), sd=sd.tolist(), w=w.tolist())

def prob(m, x): return 1/(1+np.exp(-np.clip(np.c_[np.ones(len(x)), (x-m['mu'])/m['sd']]@np.array(m['w']), -30, 30)))

def kinds(t):
    """The kind byte of every row: the record's, else the model's guess."""
    if not FILE.exists(): raise SystemExit('no model: run python -m pipeline.trees.model once')
    out = np.maximum(t.rec.to_numpy().astype(int), 0)
    k = (t.rec.to_numpy() < 0) & (t.src.to_numpy() == 'scan')
    if k.any(): out[k] = prob(json.loads(FILE.read_text()), features(t[k])) > CUT
    return out

def train():
    from pipeline.trees.build import trees
    X, Y, G, W = [], [], [], []
    for src in TRAIN:
        t, _ = trees(src)
        t = t[(t.src == 'scan') & (t.rec >= 0)]
        y = np.isin(t.rec.to_numpy().astype(int), [1, 6]); print(src, 'recorded crowns', len(t), 'conifers', int(y.sum()))
        X.append(features(t)); Y.append(y); W.append(np.full(len(y), 1/len(y)));    # each tile counts the same: forest records are few
        G.append(((t.e//250)+2*(t.n//250)).to_numpy().astype(int) % 5)
    x, y, fold, v = map(np.concatenate, (X, Y, G, W)); v /= v.mean()
    said = np.zeros(len(y), bool)
    for f in range(5): said[fold == f] = prob(fit(x[fold != f], y[fold != f], v[fold != f]), x[fold == f]) > CUT
    print(f'hold-out: accuracy {(said == y).mean():.3f} (all broadleaf {1-y.mean():.3f}), conifer precision {(said & y).sum()/max(said.sum(), 1):.2f}, recall {(said & y).sum()/max(y.sum(), 1):.2f}')
    FILE.parent.mkdir(parents=True, exist_ok=True); FILE.write_text(json.dumps(fit(x, y, v)))

if __name__ == '__main__': train()
