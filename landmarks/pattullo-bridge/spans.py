"""Shared by the bridges of New Westminster: a deck that follows a line, with its lanes drawn into its surface, trusses, piers and stay cables. Map coordinates."""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
UP, DOWN = (0, 0, 1), (0, 0, -1)
ROAD, WHITE, YELLOW, CONC, DIM, SHADE = (104, 104, 105), (214, 214, 208), (206, 164, 52), (180, 177, 168), (150, 147, 139), (112, 109, 102)

class Way:
    """A line on the map with a height for every station: at(s, v, z) = the map point s metres along it, v to its right; z = metres over the deck, or a height with high=True."""
    def __init__(w, m, pts, z, nodes=10.):
        w.m = m; w.line = shapely.LineString(pts); w.L = w.line.length; c = np.asarray(pts, float); w.S0 = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; w.straight = len(c) == 2
        w.z = z if callable(z) else (lambda s, T=tuple(zip(*z)): float(np.interp(s, *T))); w.nodes = nodes
    def dir(w, s):
        s = float(np.clip(s, 0, w.L)); a, b = (np.array(w.line.interpolate(float(np.clip(q, 0, w.L))).coords[0]) for q in (s-2, s+2)); d = b-a; return d/np.hypot(*d)
    def at(w, s, v=0., z=0., high=False):
        q = np.array(w.line.interpolate(float(np.clip(s, 0, w.L))).coords[0]); d = w.dir(s); q = q+d*(s-np.clip(s, 0, w.L))+np.array([d[1], -d[0]])*v; return np.array([*q, z if high else w.z(s)+z])
    def right(w, s): d = w.dir(s); return np.array([d[1], -d[0], 0.])
    def along(w, s): return np.array([*w.dir(s), 0.])
    def steps(w, s0, s1, step=None): return np.linspace(s0, s1, max(1, int(np.ceil((s1-s0)/(step or w.nodes)-1e-6)))+1)
    def strip(w, s0, s1, a, b, col, mat, out, step=None):
        """A band between the profile points a and b = (v, z over the deck), or functions of s that give them. out: 'up', 'down', 'right' or 'left'."""
        A, B = (q if callable(q) else (lambda s, q=q: q) for q in (a, b)); S = w.steps(s0, s1, step)
        for i, j in zip(S[:-1], S[1:]): o = {'up': UP, 'down': DOWN, 'right': w.right(i), 'left': -w.right(i)}[out]; w.m.quad(w.at(i, *A(i)), w.at(j, *A(j)), w.at(j, *B(j)), w.at(i, *B(i)), col, mat, o)
    def surface(w, s0, s1, v0, v1, lines=(), z=0., col=ROAD, mat='asphalt'):
        """The top of a deck from v0 to v1 with its painted lines in the same plane: [(v, width, colour, None or (dash, gap))]."""
        x = v0
        for v, wide, paint, dash in sorted(lines, key=lambda l: l[0]):
            w.strip(s0, s1, (x, z), (v-wide/2, z), col, mat, 'up'); x = v+wide/2
            if not dash: w.strip(s0, s1, (v-wide/2, z), (x, z), paint, mat, 'up'); continue
            S = w.steps(s0, s1); on = lambda t: (t-s0) % sum(dash) < dash[0]; cuts = [c for t in np.arange(s0, s1, sum(dash)) for c in (t, t+dash[0]) if c < s1]          # dashes lie in the flat pieces between the nodes, so nothing gapes on a curve
            for i, j in zip(S[:-1], S[1:]):
                K = [i, *[c for c in cuts if i+.01 < c < j-.01], j]; e = [[w.at(q, u, z) for q in (i, j)] for u in (v-wide/2, x)]; p = lambda k, c: e[k][0]+(e[k][1]-e[k][0])*(c-i)/(j-i)
                for a, b in zip(K[:-1], K[1:]): w.m.quad(p(0, a), p(0, b), p(1, b), p(1, a), paint if on((a+b)/2) else col, mat, UP)
        w.strip(s0, s1, (x, z), (v1, z), col, mat, 'up')
    def wall(w, s0, s1, v, wide, z0, z1, col, mat, step=None):
        """A long upright body, `wide` thick, middle at v: parapet, kerb, girder web."""
        for t, o in ((-1, 'left'), (1, 'right')): w.strip(s0, s1, (v+t*wide/2, z0), (v+t*wide/2, z1), col, mat, o, step)
        w.strip(s0, s1, (v-wide/2, z1), (v+wide/2, z1), col, mat, 'up', step)
    def end(w, s, v0, v1, z0, z1, col, mat, sign=1): w.m.quad(w.at(s, v0, z0), w.at(s, v1, z0), w.at(s, v1, z1), w.at(s, v0, z1), col, mat, w.along(s)*sign)
    def rails(w, s0, s1, v, high, col, mat='metal', bars=2, post=4., r=.035, z=0.):
        S = w.steps(s0, s1)
        for a, b in zip(S[:-1], S[1:]):
            for i in range(bars+1): w.m.tube(w.at(a, v, z+high*(i+1)/(bars+1)), w.at(b, v, z+high*(i+1)/(bars+1)), r, r, col, mat, 4 if i == bars else 3)
        for s in w.steps(s0, s1, post): w.m.tube(w.at(s, v, z), w.at(s, v, z+high), r, r, col, mat, 3)
    def beam(w, s, v, z0, z1, wide, col, mat):
        """A cross beam under or over the deck at station s, from v[0] to v[1]; heights over sea level."""
        P = [w.at(s+a, b, h, True) for h in (z0, z1) for a, b in ((-wide/2, v[0]), (wide/2, v[0]), (wide/2, v[1]), (-wide/2, v[1]))]; solid(w.m, P[:4], P[4:], col, mat, bottom=True)
    def shaft(w, s, v, half, z0, z1, col, mat, top=None, lean=0., bottom=False):
        """An upright block: half = (along, across) at the foot, top = the same at the head; lean = how far the head stands to the right."""
        top = top or half; R = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; solid(w.m, [w.at(s+a*half[0], v+b*half[1], z0, True) for a, b in R], [w.at(s+a*top[0], v+lean+b*top[1], z1, True) for a, b in R], col, mat, bottom)

def solid(m, lo, hi, col, mat, bottom=False, topcol=None):
    """A body between two rings of equally many points."""
    c = np.mean([*lo, *hi], 0); n = len(lo)
    for i in range(n): j = (i+1) % n; m.quad(lo[i], lo[j], hi[j], hi[i], col, mat, (np.asarray(lo[i])+lo[j]+hi[i]+hi[j])/4-c)
    for i in range(1, n-1):
        m.tri(hi[0], hi[i], hi[i+1], topcol or col, mat, UP)
        if bottom: m.tri(lo[0], lo[i], lo[i+1], col, mat, DOWN)
def boat(m, w, s, along, across, z0, z1, col, mat):
    """The foot of a river pier, pointed up and down stream."""
    R = [(-along, -across), (0, -across-along*1.1), (along, -across), (along, across), (0, across+along*1.1), (-along, across)]; solid(m, [w.at(s+a, b, z0, True) for a, b in R], [w.at(s+a*.92, b*.96, z1, True) for a, b in R], col, mat)
def chain(m, P, r, col, mat='steel'):
    for a, b in zip(P[:-1], P[1:]): m.tube(a, b, r, r, col, mat, 4)
def foot(e, n):
    """Where a pier starts: a little under the ground, or on the bed of the river."""
    g = ground(e, n); return g-1. if g > 1.2 else -6.
def spans(w, s0, s1, step=60.):
    """landmark.json "decks": the stretch that this model draws itself, as short straight pieces."""
    S = w.steps(s0, s1, 500. if w.straight else step); return [[round(float(x), 1) for x in (*w.at(a)[:2], *w.at(b)[:2])] for a, b in zip(S[:-1], S[1:])]
