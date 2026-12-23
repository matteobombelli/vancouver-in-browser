"""Far trees on the land outside, up to REACH m from the region (records of pipeline.trees.far): where they stand and how many is real, from the land cover; how tall and wide each is, is not known.
So every 24 m square there gets what stands on some square of ours, picked by lot among those with the same shares of trees, conifers and roofs. backdrop.build calls run(), for they stand on its mesh."""
import numpy as np
from pipeline.common.grid import OUT, SRC, parse
from pipeline.common.region import region
from pipeline.trees import far
from pipeline.backdrop.cover import GROUPS, classes
from pipeline.backdrop.fetch import BOX
REACH, S, K = 2800, SRC//5, int(np.ceil(SRC/far.CELL))      # S, K: cells of 5 m, squares of 24 m along a tile
y, x = np.mgrid[0:S, 0:S]*5+2.5; AT = (y//far.CELL).astype(int)*K+(x//far.CELL).astype(int); SIZE = np.bincount(AT.ravel())

def look(c, src):
    """What lies in the squares of a tile -> kind of land, a number (-1 = water); and in each the place x, z of the tree cell nearest to a spot picked by lot (the middle every time would plant the woods in rows)."""
    e0, n0 = parse(src); i, j = (BOX[3]-n0-SRC)//5, (e0-BOX[0])//5; c = c[i:i+S, j:j+S]; count = lambda v: np.bincount(AT.ravel(), np.isin(c, v).ravel(), K*K)
    fir, leaf, built, wet = count(GROUPS['fir']), count((7, 16)), count(GROUPS['built']), count((0, 12)); t = (fir+leaf)/SIZE
    kind = np.digitize(t, (.01, .1, .2, .3, .5, .7, .9))*9+np.digitize(fir/np.maximum(fir+leaf, 1), (.15, .6))*3+np.digitize(built/SIZE, (.2, .6)); kind[wet > SIZE/2] = -1
    k = AT.ravel(); tree = np.isin(c, GROUPS['fir']+(7, 16)).ravel(); u, v = np.random.default_rng([e0, n0]).uniform(.12, .88, (2, K*K))
    d = np.hypot(x.ravel()-(k % K+u[k])*far.CELL, y.ravel()-(k//K+v[k])*far.CELL)+1e3*~tree; o = np.lexsort((d, k)); one = o[np.r_[True, np.diff(k[o]) > 0]]
    return kind, x.ravel()[one], y.ravel()[one]

def run(ground, out=OUT/'trees_far'):
    """ground(e, n): the surface of the mesh. Each tile's u32 and records go to far.OUTSIDE, where far.block finds them."""
    DIR = far.OUTSIDE
    c = classes(BOX); T = set(region()); own = np.array([parse(t) for t in T]); have = {k: [] for k in range(-1, 72)}
    for t in sorted(T):      # our own squares: the `what` of the clump in each, -1 = none
        if not (OUT/'trees'/f'{t}.bin').exists(): continue
        r = far.clumps(t)[1]; q = np.minimum(r['z'].astype(int)*far.Q//far.CELL, K-1)*K+np.minimum(r['x'].astype(int)*far.Q//far.CELL, K-1); w = np.zeros(K*K, int)-1; w[q] = r['what']; kind = look(c, t)[0]
        for k in np.unique(kind): have[k].append(w[kind == k])
    have = {k: np.concatenate(v) for k, v in have.items() if v and k >= 0}; DIR.mkdir(parents=True, exist_ok=True); old = {f.stem for f in DIR.glob('*.bin')}; n = {}
    for e0 in range(own[:, 0].min()-3*SRC, own[:, 0].max()+4*SRC, SRC):
        for n0 in range(own[:, 1].min()-3*SRC, own[:, 1].max()+4*SRC, SRC):
            t = f'{e0}_{n0}'; gap = np.maximum(np.abs(own-[e0, n0])-SRC, 0)
            if t in T or np.hypot(*gap.T).min() > REACH: continue
            kind, px, pz = look(c, t); rng = np.random.default_rng([e0, n0, 1]); what = np.array([-1]*len(kind))
            for k in np.unique(kind):
                if k in have: g = kind == k; what[g] = rng.choice(have[k], g.sum())
            E, N = e0+px, n0+SRC-pz; near = own[np.hypot(*gap.T) < 2*REACH]; d = np.hypot(np.maximum(np.maximum(near[:, 0]-E[:, None], E[:, None]-near[:, 0]-SRC), 0), np.maximum(np.maximum(near[:, 1]-N[:, None], N[:, None]-near[:, 1]-SRC), 0)).min(1)
            k = (what >= 0) & (what//16 != 0) & (rng.uniform(0, 1, len(d)) < np.clip((REACH-d)/900, 0, 1)); k[k] = ground(E[k], N[k]) > 1      # the smallest are left out: the shader's spots stand for them; and they thin out towards the end, or it would show as a line
            if not k.any(): continue
            r = np.zeros(k.sum(), far.FAR); r['x'], r['z'], r['what'] = far.byte(px[k]/far.Q), far.byte(pz[k]/far.Q), what[k]
            h, r = far.pack(r, t, lambda a, b: ground(e0+a, n0+SRC-b), alone=True); (DIR/f'{t}.bin').write_bytes(np.array([h], '<u4').tobytes()+r.tobytes()); n[t] = len(r)
    for t in old-set(n): (DIR/f'{t}.bin').unlink()
    for b in sorted({far.of(t) for t in {*n, *old}}): far.block(b, out)
    print(f'{sum(n.values())} clumps outside on {len(n)} tiles, {sum(n.values())*4/1e3:.0f} KB')
