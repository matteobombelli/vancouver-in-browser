"""Do two trains ever get in each other's way? meet(a, b, ...) looks at every moment; best(...) finds the start times that keep them apart. For pipeline/life/rides.py and rides_check.py."""
import os, warnings, numpy as np, shapely
from multiprocessing import get_context
WIDE, HOUR = 2.05, 3600                                  # nearer than this it is the same track; some neighbouring SkyTrain tracks are drawn only 2.1 to 2.6 m apart
_on = {}; _work = None
def _one(x): return _work(x)
def abreast(f, items, warm=1):
    """f(x) for the items in their order, after the first `warm` ones many at a time side by side. This process is copied for it, so f may use all there is; what it returns should be small. Whoever has found what will do just stops asking."""
    global _work; items = list(items)
    for x in items[:warm]: yield f(x)
    if len(items) > warm:
        _work = f
        with get_context('fork').Pool(min(max((os.cpu_count() or 2)-4, 2), len(items)-warm)) as p: yield from p.imap(_one, items[warm:])
def known(a, others):
    """Works out all onto() of trip a and these [(trip, start, every)] once, before copies of this process do it each for itself."""
    for b, _, _ in others:
        for ca, _, _ in a.legs:
            for cb, _, _ in b.legs: onto(ca, cb)
def onto(a, b):
    """For every point of course a: how far along course b the same place is, nan where b is not within WIDE of it (or passes over or under, or where nobody sees it: two tunnels are not one on top of the other here)."""
    if (id(a), id(b)) not in _on:
        g = shapely.LineString(b.p); p = shapely.points(a.p); s = shapely.line_locate_point(g, p); s = np.where((shapely.distance(g, p) < WIDE) & (abs(np.interp(s, b.d, b.y)-a.y) < 5) & ~a.deep, s, np.nan); _on[id(a), id(b)] = s
    return _on[id(a), id(b)]
def moments(trip, start, every, times):
    """Where the trains of one trip are at `times` when one starts at `start`, start+every, ... -> [(leg, place)] each (trains, times)."""
    first = np.arange(start, start+HOUR, every)[:, None]; t = ((times-first) % HOUR); t = np.concatenate([t+HOUR*j for j in range(int(trip.T//HOUR)+1)]); i, x = trip.at(t.ravel()); return i.reshape(t.shape), x.reshape(t.shape)
def meet(a, sa, ea, b, sb, eb, gap=30., step=2., same=False):
    """The seconds of the hour at which a train of trip a (from second sa, every ea) comes within `gap` m of one of trip b on the same track -> [(second, where e, n)]"""
    times = np.arange(0, HOUR if same or eb != ea else ea, step); ia, xa = moments(a, sa, ea, times); ib, xb = moments(b, sb, eb, times); out = []
    for la, (ca, _, _) in enumerate(a.legs):
        for lb, (cb, _, _) in enumerate(b.legs):
            on = onto(ca, cb)
            if not np.isfinite(on).any(): continue
            m = np.arange(-a.long/2, a.long/2+1, 6.); ka, ta = np.nonzero(ia == la)
            if not len(ka): continue
            s = xa[ka, ta][:, None]+m; j = np.clip(np.round(s/(ca.d[-1]/(len(ca.d)-1))).astype(int), 0, len(on)-1); q = np.where((s >= 0) & (s <= ca.d[-1]), on[j], np.nan)
            for r in range(len(ib)):
                hit = (ib[r, ta] == lb) & (np.nanmin(np.where(np.isfinite(q), abs(q-xb[r, ta][:, None]), 1e9), 1) < b.long/2+gap)
                if same: hit &= ka != r
                for h in np.flatnonzero(hit)[:: max(1, hit.sum()//20)]: out.append((float(times[ta[h]]), *np.round([np.interp(xa[ka[h], ta[h]], ca.d, ca.p[:, 0]), np.interp(xa[ka[h], ta[h]], ca.d, ca.p[:, 1])])))
    return out
def best(a, ea, others, grid=10., gap=30.):
    """The start in [0, ea) for trip a (one train every ea s) that keeps it clear of the others [(trip, start, every)] with the most time to spare; None if there is none."""
    known(a, others); free = np.array(list(abreast(lambda s: not any(meet(a, s, ea, b, sb, eb, gap, 4.) for b, sb, eb in others), np.arange(0, ea, grid)))); n = len(free)
    if not free.any(): return None
    if free.all(): return 0.
    run = np.array([next((k for k in range(n) if not (free[(i-k) % n] and free[(i+k) % n])), n) for i in range(n)]); return float(run.argmax()*grid)
def discs(trip, start, every, gang, step=2.):
    """What is on the water, as rows of round discs at every `step` s of the hour -> [(centres (discs, times, 2), radius)] with nan while it is away. gang: [(kind, metres before the middle, length, width)]."""
    times = np.arange(0, HOUR, step); out = []; blur = np.linspace(-step/2, step/2, 9) if any(hasattr(c, 'wheels') for c, _, _ in trip.legs) else [0.]          # a seaplane is 80 m further at the next step: it takes up all it passes
    seen = [moments(trip, start, every, times+u) for u in blur]
    for _, off, long, wide in gang:
        n = max(int(np.ceil(long/wide/1.4)), 1); spots = off+(np.arange(n)-(n-1)/2)*((long-wide)/max(n-1, 1))
        for j in range(len(seen[0][0])):
            P = np.full((len(blur), n, len(times), 2), np.nan)
            for R, (i, x) in zip(P, seen):
                for l, (c, face, _) in enumerate(trip.legs):
                    k = i[j] == l; s = x[j][k][None]+spots[:, None]*face; R[:, k, 0], R[:, k, 1] = np.interp(s, c.d, c.p[:, 0]), np.interp(s, c.d, c.p[:, 1])
                    if hasattr(c, 'wheels'): R[:, k] = np.where((np.interp(s, c.d, c.y) > 25)[..., None], np.nan, R[:, k])          # high over the boats
            P = P.reshape(-1, len(times), 2)
            if np.isfinite(P).any(): out.append((P, wide*.56))
    return out
def between(A, B):
    """The least room between two things over the hour, metres."""
    m = 1e9; mid = lambda P: (P[0]+P[-1])/2
    for P, r in A:
        for Q, q in B:
            with np.errstate(all='ignore'), warnings.catch_warnings():
                warnings.simplefilter('ignore'); far = np.hypot(*(mid(P)-mid(Q)).T); w = np.flatnonzero(far < len(P)*r+len(Q)*q+20)
                if not len(w): continue
                d = np.hypot(*np.moveaxis(P[:, None, w]-Q[None, :, w], -1, 0)); m = min(m, float(np.nanmin(d, initial=1e9))-r-q)
    return m
