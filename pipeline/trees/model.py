"""What kind of tree each one is, how thick its trunk and where its crown begins. Recorded trees: the record. The others: conifer or broadleaf from the
shape of the crown (a small logistic regression, trained once on the recorded crowns of six tiles with many conifers:
python -m pipeline.trees.model -> data/work/trees/model.json), then a kind that grows in such a place at such a size, the same every run."""
import json, numpy as np
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK
from pipeline.trees.kinds import CODE, TRUNK, BASE, KINDS, FIRST, conifer

FILE = WORK/'trees/model.json'
TRAIN = ['489000_5460000', '487500_5451000', '490500_5454000', '493500_5452500', '484500_5457000', '489000_5457000']
CUT = dict(wood=.42, open=.72)                # call an unrecorded crown a conifer only above this probability

def features(t):
    t = t.astype({k: float for k in ('height', 'radius', 'slope', 'multi', 'elong', 'points', 'area', 'filled', 'base')})
    ratio = np.log(t.height/t.radius); slope = np.clip(t.slope, 0, 6); h = np.log(t.height)
    return np.c_[ratio, ratio**2, slope, slope**2, ratio*slope, h, h**2, h*slope, h*ratio, t.multi, t.multi**2, np.clip(t.elong, 1, 4), np.log(t.points/t.area), t.filled, t.filled**2, t.base, t.base*h].astype(float)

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

def dice(e, n, salt):
    """0..1, always the same for a place."""
    h = (np.floor(np.asarray(e, float)*4).astype('i8')*73856093 ^ np.floor(np.asarray(n, float)*4).astype('i8')*19349663 ^ salt*83492791) & 0xffffffff
    for a, b in ((16, 0x45d9f3b), (16, 0x45d9f3b)): h = ((h ^ (h >> a))*b) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffff)/0x1000000
def patchy(e, n, k, size):
    """-1..1, changes over about `size` metres: kinds of a wood stand in groups."""
    a, b = e/size*2.2, n/size*2.2
    return (np.sin(a+1.7*k+1.3*np.sin(b*.7+k))+np.sin(b*1.1+2.9*k+1.1*np.sin(a*.8-k)))/2

# who grows where, by height: (up to this many metres, {kind: weight})
OPEN = [(3.2, dict(laurel=5, rhododendron=5, japanese_maple=2, small=2)), (5, dict(laurel=2, small=5, japanese_maple=3, plum=3, cherry=2, beech=1)),
        (9, dict(small=5, plum=3, cherry=4, japanese_maple=1, maple=2, birch=1.5, ash=1.5, beech=1.5, linden=1)),
        (15, dict(maple=4, cherry=2.5, birch=2, beech=2, linden=2, ash=2, oak=1, sweetgum=1, chestnut=.7, willow=.4, bigleaf=.6)),
        (99, dict(maple=3, bigleaf=3, chestnut=1.5, oak=1.5, linden=1.5, ash=1.2, elm=1.2, poplar=2, plane=1, birch=.7, beech=.8))]
OPEN_CONIFER = [(7, dict(cypress=7, cedar=2, spruce=1.5, pine=1)), (14, dict(cypress=4, cedar=4, spruce=2, pine=1.5, hemlock=1, fir=1)), (99, dict(fir=4, cedar=4, spruce=1.5, hemlock=1, sequoia=.7, pine=.8))]
WOOD = [(4, dict(rhododendron=1, small=3, japanese_maple=5)), (9, dict(japanese_maple=5, small=2, poplar=2, bigleaf=1)), (99, dict(bigleaf=5, poplar=5, birch=.5, maple=.6))]
WOOD_CONIFER = [(18, dict(hemlock=5, cedar=5, fir=1)), (35, dict(hemlock=3.5, cedar=4, fir=3)), (99, dict(fir=6, cedar=2.6, hemlock=1.6))]

def choose(t, bands, grouped):
    e, n, h = (t[k].to_numpy(float) for k in ('e', 'n', 'height')); out = np.zeros(len(t), int); lo = 0
    for hi, w in bands:
        k = np.flatnonzero((h >= lo) & (h < hi)); lo = hi
        if not len(k): continue
        W = np.array([v*np.exp(grouped*patchy(e[k], n[k], CODE[name], 70)) for name, v in w.items()]); W = np.cumsum(W, 0)/W.sum(0)
        out[k] = np.array([CODE[name] for name in w])[(dice(e[k], n[k], 5)[None] > W).sum(0).clip(0, len(w)-1)]
    return out

def kinds(t):
    """The kind byte of every row."""
    if not FILE.exists(): raise SystemExit('no model: run python -m pipeline.trees.model once')
    out = np.where(t.rec > 0, t.rec, 0).astype(int); free = out == 0
    # rec: >0 the kind itself, 0 = "a broadleaf", -1 = "a conifer", -2 = nothing known
    fir = (t.rec == -1).to_numpy().copy(); k = (t.rec == -2).to_numpy() & (t.src == 'scan').to_numpy()
    if k.any(): fir[k] = prob(json.loads(FILE.read_text()), features(t[k])) > np.where(t.wood[k], CUT['wood'], CUT['open'])
    # low and round things are bushes, whatever their echoes look like
    fir &= ~((t.height < 3.5) & (t.height < 2.2*t.radius)).to_numpy(); wood = t.wood.to_numpy(bool)
    for m, bands, group in ((~fir & ~wood, OPEN, 0), (fir & ~wood, OPEN_CONIFER, 0), (~fir & wood, WOOD, 1.6), (fir & wood, WOOD_CONIFER, 1.2)):
        m = m & free
        if m.any(): out[m] = choose(t[m], bands, group)
    # an unrecorded street tree is most likely one of the row it stands in
    row = free & ~fir & ~wood & t.street.to_numpy(bool) & (t.height > 3.5).to_numpy(); known = (t.rec > 0).to_numpy() & t.city.to_numpy(bool)
    if row.any() and known.any():
        P = t[['e', 'n']].to_numpy(float); h = t.height.to_numpy(float); d, j = cKDTree(P[known]).query(P[row], distance_upper_bound=30)
        ok = np.isfinite(d); i = np.flatnonzero(row)[ok]; j = np.flatnonzero(known)[j[ok]]; like = (h[i]/h[j] > .55) & (h[i]/h[j] < 1.8); out[i[like]] = out[j[like]]
    return out

def stems(t, kind):
    """-> trunk diameter at breast height (m), and the share of the height below the crown."""
    h = t.height.to_numpy(float); e, n = t.e.to_numpy(float), t.n.to_numpy(float); a = np.array([TRUNK.get(k, (1.34, 1.27)) for k in KINDS])[kind-FIRST]; wood = t.wood.to_numpy(bool); fir = conifer(kind)
    usual = a[:, 0]*h**a[:, 1]; spread = np.exp((dice(e, n, 11)+dice(e, n, 12)-1)*.45)
    # in a wood trees grow up, not out; and here and there stands one much older than the rest
    old = wood & fir & (h > 35) & (dice(e, n, 13) < .06); usual = np.where(wood, usual*.86, usual)*np.where(old, 1.7, spread)
    said = t.dbh.to_numpy(float); cm = np.where(np.isfinite(said) & (said > 2), np.clip(said, .55*usual, 1.7*usual), usual)
    big = np.isin(kind, [CODE[k] for k in ('fir', 'cedar', 'sequoia', 'bigleaf')])
    most = np.where(old, 230, np.where(wood, 130, np.where(big, 135, 95))); cm = np.where(cm > .7*most, .7*most+(cm-.7*most)*.4, cm)
    base = np.array([BASE[k] for k in KINDS])[kind-FIRST]; seen = t.base.to_numpy(float)-.08; seen = np.where(np.isfinite(seen), seen, base)
    lifted = np.where(wood & fir, np.clip(.5*(seen+base)+.12, .15, .62), np.where(wood, np.clip(.5*(seen+base)+.08, .25, .6), np.clip(.6*base+.4*seen, .7*base, 1.35*base)))
    # the City prunes its street trees to 2.5 m over a sidewalk and 4.5 m over the road (a tree too low for that, to what its height allows); in a garden one can just walk under.
    # Leaves hang about a quarter of the crown's radius below the bottom of the crown, and `stem` keeps steps of 1/20 of the height: here rounded up
    tree = (h > 4) & ~np.isin(kind, [CODE['laurel'], CODE['rhododendron']]); r = np.minimum(t.radius.to_numpy(float), 7); hang = .25*r+.1; near = t.kerb.to_numpy(float) if 'kerb' in t else np.full(len(t), 99.)
    street = tree & t.street.to_numpy(bool); clear = np.where(near+.6 < r, np.clip(.36*h, 2.5, 4.5), 2.5)
    lifted = np.where(street, np.ceil(np.maximum(lifted, np.minimum((clear+hang)/h, .55))*20-.01)/20, np.where(tree & ~fir & ~wood, np.maximum(lifted, np.minimum((1.5+.2*r)/h, .4)), lifted))
    return np.clip(cm/100, .04, 2.6), np.clip(lifted, 0, .75)

def train():
    from pipeline.trees.build import trees
    X, Y, G, W = [], [], [], []
    for src in TRAIN:
        t, *_ = trees(src)
        t = t[(t.src == 'scan') & (t.rec > 0) & (t.height > 5)]
        y = conifer(t.rec.to_numpy().astype(int)); print(src, 'recorded crowns', len(t), 'conifers', int(y.sum()))
        X.append(features(t)); Y.append(y); W.append(np.where(y, .5/y.sum(), .5/(~y).sum()))      # as many of one as of the other
        G.append(((t.e//250)+2*(t.n//250)).to_numpy().astype(int) % 5)
    x, y, fold, v = map(np.concatenate, (X, Y, G, W)); v /= v.mean()
    p = np.zeros(len(y))
    for f in range(5): p[fold == f] = prob(fit(x[fold != f], y[fold != f], v[fold != f]), x[fold == f])
    for cut in (.4, .5, .55, .7): print(f'hold-out, cut {cut}: conifers found {(p > cut)[y].mean():.2f}, broadleaves taken for conifers {(p > cut)[~y].mean():.2f}')
    FILE.parent.mkdir(parents=True, exist_ok=True); FILE.write_text(json.dumps(fit(x, y, v)))

if __name__ == '__main__': train()
