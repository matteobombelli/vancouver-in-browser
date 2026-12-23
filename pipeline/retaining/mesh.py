"""Error-bounded triangles on a square grid of heights: right triangles halved until every grid point lies within its own tolerance of the surface.
All grids are (8 m + 1) nodes a side. Cell (i, j) is split SW-NE when i+j is even, NW-SE when odd (turned() names the exceptions); every triangle edge lies along a grid line or one of these."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows
TOP = 8
def plane(H, u, v, i, j, same=False, turn=None):
    """Height inside cell (i, j) at u, v (0..1, east and north) from its four corners. same: all cells split SW-NE, as in tiles that have no level file yet. turn: turned()'s cells."""
    a, b, c, d = H[i, j], H[i, j+1], H[i+1, j+1], H[i+1, j]
    even = (i+j) % 2 == 0; even = same | (even if turn is None else even ^ turn[i, j]); return np.where(even, np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(c-d)*u+(d-a)*v), np.where(u+v <= 1, a+(b-a)*u+(d-a)*v, c+(d-c)*(1-u)+(b-c)*(1-v)))
def blocks(A, s): return windows(A, (s+1, s+1))[::s, ::s]
def active(H, tol, must):
    """Which nodes the mesh needs. must: nodes that have to be in it."""
    n = len(H)-1; act = must.copy(); act[::TOP, ::TOP] = True; s = 2
    while s <= TOP:
        h = s//2; q = s//4; m = n//s; W, T = blocks(H, s), blocks(tol, s); f = np.arange(s+1)/s; u, v = np.meshgrid(f, f); I, J = np.indices((m, m)); P = lambda y, x: W[..., y, x][..., None, None]
        a, b, c, d, o = P(0, 0), P(0, s), P(s, s), P(s, 0), P(h, h); even = ((I+J) % 2 == 0)[..., None, None]
        A = np.where(even, np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(c-d)*u+(d-a)*v), np.where(u+v <= 1, a+(b-a)*u+(d-a)*v, c+(d-c)*(1-u)+(b-c)*(1-v)))
        bad = lambda S, k=True: ((np.abs(W-S) > T) & k).any((2, 3))
        south, north = bad(a+(b-a)*u+(2*o-a-b)*v, (v <= u) & (v <= 1-u)), bad(d+(c-d)*u+(2*o-c-d)*(1-v), (v >= u) & (v >= 1-u))
        west, east = bad(a+(d-a)*v+(2*o-a-d)*u, (u <= v) & (u <= 1-v)), bad(b+(c-b)*v+(2*o-b-c)*(1-u), (u >= v) & (u >= 1-v))
        if q:            # quarters that are split again need both of the sides next to them
            C = act[q::h, q::h]; south |= C[::2, ::2] | C[::2, 1::2]; north |= C[1::2, ::2] | C[1::2, 1::2]; west |= C[::2, ::2] | C[1::2, ::2]; east |= C[::2, 1::2] | C[1::2, 1::2]
        X, Y = act[::s, h::s], act[h::s, ::s]; X[:-1] |= south; X[1:] |= north; Y[:, :-1] |= west; Y[:, 1:] |= east
        act[h::s, h::s] |= bad(A) | X[:-1] | X[1:] | Y[:, :-1] | Y[:, 1:]; s *= 2
    return act
def surface(H, act):
    """The mesh's height at every grid node."""
    H = H.copy(); n = len(H)-1; s = TOP
    while s > 1:
        h = s//2; I, J = np.indices((n//s, n//s)); a, b, c, d = H[:-1:s, :-1:s], H[:-1:s, s::s], H[s::s, s::s], H[s::s, :-1:s]
        o = np.s_[h::s, h::s]; H[o] = np.where(act[o], H[o], np.where((I+J) % 2 == 0, (a+c)/2, (b+d)/2))
        o = np.s_[::s, h::s]; H[o] = np.where(act[o], H[o], (H[::s, :-1:s]+H[::s, s::s])/2); o = np.s_[h::s, ::s]; H[o] = np.where(act[o], H[o], (H[:-1:s, ::s]+H[s::s, ::s])/2); s = h
    return H
def turned(H, C):
    """Single cells on a steep step, over 2 m, that are split along it instead, or its edge comes out as teeth. C: what triangles() says of its triangles. -> True where the split is the other way."""
    n = len(H)-1; whole = np.bincount(C[C >= 0], minlength=n*n).reshape(n, n) == 2; i, j = np.indices((n, n)); a, b, c, d = H[:-1, :-1], H[:-1, 1:], H[1:, 1:], H[1:, :-1]; p, q = np.abs(a-c), np.abs(b-d)
    return whole & (np.ptp([a, b, c, d], 0) > 2) & np.where((i+j) % 2 == 0, q < p, p < q)
def turn(T, C, K):
    """triangles()'s result with the cells K split the other way."""
    n = len(K); o = np.argsort(C, kind='stable'); k = np.flatnonzero((np.diff(C[o]) == 0) & (C[o][1:] >= 0)); k = k[K.ravel()[C[o[k]]]]; c = C[o[k]]; a = c+c//n; p = np.stack([a, a+1, a+n+2, a+n+1]); e = ((c//n+c % n) % 2 == 0)[:, None]; T = T.copy()
    T[o[k]], T[o[k+1]] = np.where(e, np.stack([p[0], p[1], p[3]], 1), np.stack([p[0], p[1], p[2]], 1)), np.where(e, np.stack([p[1], p[2], p[3]], 1), np.stack([p[0], p[2], p[3]], 1)); return T
def triangles(act):
    """-> node numbers (k, 3), anticlockwise, and for the smallest ones (half a cell) the cell they lie in, else -1."""
    n = len(act)-1; N = n+1; at = lambda i, j: i*N+j; T, C = [], []
    def add(a, b, c, cell=None): t = np.c_[a, b, c]; T.append(t); C.append(np.full(len(t), -1) if cell is None else cell)
    i, j = np.nonzero(~act[TOP//2::TOP, TOP//2::TOP]); e = (i+j) % 2 == 0; i, j = i*TOP, j*TOP; a, b, c, d = at(i, j), at(i, j+TOP), at(i+TOP, j+TOP), at(i+TOP, j)
    add(a, b, np.where(e, c, d)); add(np.where(e, a, b), c, d); s = TOP
    while s > 1:
        h = s//2; i, j = np.nonzero(act[h::s, h::s]); i, j = i*s, j*s; o = at(i+h, j+h)
        for (p, q), (r, t) in ((((0, 0), (0, s))), ((0, s), (s, s)), ((s, s), (s, 0)), ((s, 0), (0, 0))):       # the four sides, anticlockwise
            m = ((p+r)//2, (q+t)//2); k = act[i+m[0], j+m[1]]; add(at(i+p, j+q)[~k], at(i+r, j+t)[~k], o[~k])
            for (y, x), first in (((p, q), True), ((r, t), False)):
                y0, x0 = i+min(y, h), j+min(x, h); g = k.copy()             # the quarter on this side
                if h > 1: g &= ~act[y0+h//2, x0+h//2]
                a, b = at(i+y, j+x)[g], at(i+m[0], j+m[1])[g]; add(*((a, b) if first else (b, a)), o[g], (y0*n+x0)[g] if h == 1 else None)
        s = h
    return np.concatenate(T), np.concatenate(C)
