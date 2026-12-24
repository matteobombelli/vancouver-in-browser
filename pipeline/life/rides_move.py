"""How things move along a course: speeds, stops and the timetable as knots (time, metres, metres a second); between two knots the way is the cubic that has these places and speeds at its ends. For pipeline/life/rides*.py; viewer/src/layers-lib/life/rides/course.ts reads the same knots."""
import numpy as np
from scipy.ndimage import maximum_filter1d
def bend(p, d, over=30.):
    """Curvature (1/m) of a course at its points, over `over` metres; left is negative."""
    at = lambda s: np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]; h = over/2; a, b, c = at(d-h), p, at(d+h); u, v = b-a, c-b; ang = np.arctan2(-(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]), (u*v).sum(1)); return ang/np.maximum((np.hypot(*u.T)+np.hypot(*v.T))/2, 1)
def go(p, d, s0, s1, stops=(), top=22.2, a=1., side=1., dwell=25., long=0, v0=0., v1=0., limit=None):
    """Knots of a run from s0 to s1 (either way) that halts at `stops` [(s, seconds)], starts at v0 and ends at v1 m/s; bends are taken with at most `side` m/s2; the limit counts for the whole length `long`."""
    if s1 < s0:
        L = d[-1]; k = go(p[::-1], (L-d)[::-1], L-s0, L-s1, [(L-s, w) for s, w in stops], top, a, side, dwell, long, v0, v1, (lambda s: limit(L-s)) if limit else None); k[:, 1] = L-k[:, 1]; k[:, 2] *= -1; return k
    s = np.unique(np.r_[np.arange(s0, s1, 1.), s1, [q for q, _ in stops if s0 < q < s1]]); k = np.abs(np.interp(s, d, bend(p, d))); w = int(long/2)
    if w: k = maximum_filter1d(k, 2*w+1)
    v = np.minimum(top, np.sqrt(side/np.maximum(k, 1e-6)))
    if limit: v = np.minimum(v, limit(s))
    at = {int(np.searchsorted(s, q)): w for q, w in stops}; v[list(at)] = 0; v[0], v[-1] = min(v0, v[0]) if v0 else 0, min(v1, v[-1]) if v1 else 0; h = np.diff(s); V = v*v
    for i in range(1, len(s)): V[i] = min(V[i], V[i-1]+2*a*h[i-1])
    for i in range(len(s)-2, -1, -1): V[i] = min(V[i], V[i+1]+2*a*h[i])
    v = np.sqrt(V); t = np.r_[0, np.cumsum(2*h/np.maximum(v[1:]+v[:-1], 1e-3))]; out, last = [], 0
    for i in sorted({*at, len(s)-1}):
        if i > last: out.append(thin(np.c_[t[last:i+1], s[last:i+1], v[last:i+1]]))
        last = i
        if i in at: out.append(np.array([[t[i]+at[i], s[i], 0.]])); t[i:] += at[i]
    return np.concatenate([o if j == 0 or len(o) == 1 else o[1:] for j, o in enumerate(out)])
def hermite(k, t):
    """Knots -> (place, speed) at times t."""
    i = np.clip(np.searchsorted(k[:, 0], t, side='right')-1, 0, len(k)-2); a, b = k[i], k[i+1]; T = np.maximum(b[:, 0]-a[:, 0], 1e-6); u = np.clip((t-a[:, 0])/T, 0, 1); m0, m1 = a[:, 2]*T, b[:, 2]*T; c, e = b[:, 1]-a[:, 1], m0
    return a[:, 1]+u*(e+u*((3*c-2*m0-m1)+u*(m0+m1-2*c))), (e+u*(2*(3*c-2*m0-m1)+u*3*(m0+m1-2*c)))/T
def thin(k, tol=.12):
    """As few knots as hold every place within tol metres."""
    keep, todo = {0, len(k)-1}, [(0, len(k)-1)]
    while todo:
        i, j = todo.pop()
        if j-i < 2: continue
        e = abs(hermite(k[[i, j]], k[i+1:j, 0])[0]-k[i+1:j, 1]); m = int(e.argmax())
        if e[m] > tol: m += i+1; keep.add(m); todo += [(i, m), (m, j)]
    return k[sorted(keep)]
def lean(p, tol):
    """Indices of the points of a line that are needed to stay within tol of it (Douglas and Peucker, any number of dimensions)."""
    keep, todo = {0, len(p)-1}, [(0, len(p)-1)]
    while todo:
        i, j = todo.pop()
        if j-i < 2: continue
        a, u = p[i], p[j]-p[i]; q = p[i+1:j]-a; f = np.clip((q@u)/max(u@u, 1e-12), 0, 1); e = np.sqrt((((q-f[:, None]*u))**2).sum(1)); t = tol[i+1:j] if np.ndim(tol) else tol; m = int((e/t).argmax())
        if (e/t)[m] > 1: m += i+1; keep.add(m); todo += [(i, m), (m, j)]
    return np.array(sorted(keep))
class Timed:
    """Something with legs [(course, direction, knots)]."""
    every = 3600
    def at(s, t):
        """-> index of the leg and place on it for times t since the start (-1 where it isn't there)."""
        i, x = np.full(len(t), -1), np.zeros(len(t))
        for j, (_, _, k) in enumerate(s.legs): m = (t >= k[0, 0]) & (t < k[-1, 0]); i[m] = j; x[m] = hermite(k, t[m])[0]
        return i, x
