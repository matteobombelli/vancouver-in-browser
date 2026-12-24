"""For pipeline.trees: the scan's points on wires and towers look like treetops there. not_trees(src, e, n, base, top) -> True for each found tree that is only a wire or a support.
Needs the scan and the maps only, no other step."""
import numpy as np
from pipeline.common.scan import read
from pipeline.pylons.lines import graph, tile
from pipeline.pylons.masts import masts
from pipeline.pylons.pack import AROUND, HV, holder, span, stand

def not_trees(src, e, n, base, top):
    e, n, base, top = (np.asarray(v, float) for v in (e, n, base, top)); N = graph(); out = np.zeros(len(e), bool); low = np.full(len(e), np.inf); near = lambda q, r: (abs(q[0]//1500*1500-int(src.split('_')[0])) <= r) & (abs(q[1]//1500*1500-int(src.split('_')[1])) <= r)
    for a in N:
        if not a.near or not near(a.xy, 1500): continue
        if tile(a.xy) in AROUND and a.volts > HV: s = stand(a.i); out |= (np.hypot(e-s.at[0], n-s.at[1]) < (max(s.body[0], 2.5) if s.body else 3.5)) & (top-base > .45*(s.top-s.ground))
        for k in a.near:
            if a.i > k or not (tile(a.xy) in AROUND or tile(N[k].xy) in AROUND): continue
            for w in span(a.i, k):
                p, q = w[:2]; L = np.hypot(*(q-p)[:2]); d = (q-p)[:2]/L; s = (e-p[0])*d[0]+(n-p[1])*d[1]; m = (s > 0) & (s < L) & (np.abs((e-p[0])*d[1]-(n-p[1])*d[0]) < 2); z = p[2]+(q[2]-p[2])*s/L-4*w[2]*(s/L)*(1-s/L); low[m] = np.minimum(low[m], z[m])
    for m in masts(src): out |= (np.hypot(e-m.at[0], n-m.at[1]) < max(m.foot, 2.)) & (top-base > .4*m.top)
    for j in np.flatnonzero((top > low-1.2) & ~out):          # nothing stands between the ground and the wire
        p = read((e[j]-1.5, n[j]-1.5, e[j]+1.5, n[j]+1.5)); a, b = base[j]+3, low[j]-2.5
        out[j] = b-a < 4 or len(np.unique((p.z[(p.z > a) & (p.z < b)]-a).astype(int)))/int(b-a) < .35
    return out

def feet(src):
    """(n, 2) map points where a support or a mast stands, 1 m apart within its legs: nothing is parked or put down there."""
    out = [np.zeros((0, 2))]; e0, n0 = map(int, src.split('_')); near = lambda q: e0-60 < q[0] < e0+1560 and n0-60 < q[1] < n0+1560
    for a in graph():
        if not a.near or a.volts <= HV or tile(a.xy) not in AROUND or not near(a.xy): continue
        s = stand(a.i); r = np.array([np.cos(s.yaw), -np.sin(s.yaw)]); b = s.body[0] if s.body else 0; k = np.linspace(-b, b, max(2, int(np.ceil(2*b))+1)) if b else np.zeros(1)
        out.append(s.at+np.array([u*r+v*np.array([-r[1], r[0]]) for u in k for v in k] if b else [u*r for u in s.posts or [0.]]))
    out += [np.asarray(m.at, float)[None] for m in masts(src) if near(m.at)]; return np.vstack(out)
