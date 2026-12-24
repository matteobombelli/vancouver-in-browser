"""What the laser scan shows of each support of a high-voltage line: where it truly stands, how high, of what kind, its cross-arms. Kept in data/work/pylons/SRC.json, one entry per support of the tile.
It depends on the scan round the support only, so the tiles on both sides of an edge see the same tower."""
import json, os, numpy as np
from scipy.ndimage import distance_transform_edt
from pipeline.common.grid import LEAF, WORK, parse
from pipeline.common.scan import DIR as SCAN, read
from pipeline.pylons.lines import GANTRY, POLE, TOWER, graph, tile
DIR, R = WORK/'pylons', 20
conductors = lambda n: 3*max(sum(len(v) for k, v in n.near.items() if s*((graph()[k].xy-n.xy)@n.along) > 0) for s in (-1, 1))      # on the side that has more of them

def cloud(xy, r=R):
    """-> u (to the right of `along` later), w, z and height above the ground of the scan's points round xy, and that ground at the middle; None without a scan."""
    p = read((xy[0]-r, xy[1]-r, xy[0]+r, xy[1]+r))
    if len(p.x) < 200: return None
    x, y, g = p.x-xy[0], p.y-xy[1], p.classification == 2; n = int(2*r/2); i, j = (np.clip(((v+r)//2).astype(int), 0, n-1) for v in (y, x)); c = i*n+j
    low = np.full(n*n, np.inf); np.minimum.at(low, c[g] if g.any() else c, p.z[g] if g.any() else p.z); G = low.reshape(n, n); hole = np.isinf(G)
    G = G[tuple(distance_transform_edt(hole, return_distances=False, return_indices=True))]
    return x, y, p.z, p.z-G[i, j], float(np.median(G[n//2-2:n//2+2, n//2-2:n//2+2]))

def runs(O, gap):
    """Along the last axis of a true/false array: length and end of the longest run, `gap` missing steps allowed."""
    n = O.shape[-1]; length, start, last = (np.zeros(O.shape[:-1], int) for _ in range(3)); last -= 99; best, end = length.copy(), length.copy()
    for k in range(n):
        o = O[..., k]; new = o & (k-last > gap+1); start = np.where(new, k, start); last = np.where(o, k, last); length = np.where(o, k-start+1, 0); m = length > best; best = np.where(m, length, best); end = np.where(m, k, end)
    return best, end

def rows(u, w, z, W=14., U=17.):
    """Level bars across the line with nothing right above them: [(w, z, from u, to u)], longest first."""
    dw, dz, du = .5, .4, .5; z0 = z.min(); i, k, j = ((w+W)/dw).astype(int), ((z-z0)/dz).astype(int), ((u+U)/du).astype(int); s = (int(2*W/dw)+1, k.max()+6, int(2*U/du)+1)
    ok = (i >= 0) & (i < s[0]) & (j >= 0) & (j < s[2]); O = np.zeros(s, bool); O[i[ok], k[ok], j[ok]] = True
    O[:-1] |= O[1:]; B = O.copy(); B[:, :-1] |= B[:, 1:]                                                        # windows of 1.0 m x 0.8 m
    n, e = runs(B, 2); out = []
    for a, b in zip(*np.nonzero(n >= 6)):
        q = np.s_[e[a, b]-n[a, b]+1:e[a, b]+1]; fill = B[a, b, q].mean(); above = O[a, b+3:b+5, q].any(0).mean()          # 0.8 to 1.6 m higher
        if fill > .6 and above < .45: out.append((n[a, b]*du*fill*(1-above), (a+1)*dw-W, z0+(b+1)*dz, q.start*du-U, q.stop*du-U))
    out.sort(reverse=True); keep = []
    for r in out:
        if not any(abs(r[1]-q[1]) < 1.2 and abs(r[2]-q[2]) < 1.2 for q in keep): keep.append(r)
    return [r[1:] for r in keep]

def body(u, w, z, a, base, top):
    """A square tower that narrows up to a waist: (score, half width at the ground, at the waist, waist height above the ground, shift in u, in w). First along the line, where no arm is in the way, then across."""
    h = z-base; H = top-base; k = (a > max(.08*H, 3)) & (h < H+.5) & (np.abs(u) < 10.5) & (np.abs(w) < 10.5); h, u, w = h[k], u[k], w[k]; best = (-1e9,); shapes = []
    for hw in (.45, .55, .65, .75):
        f = np.clip(1-h/(hw*H), 0, 1)
        for t in (.6, .9, 1.2, 1.6, 2., 2.6):
            for foot in (2., 2.6, 3.2, 3.8, 4.5, 5.2, 6., 7., 8.2, 9.5):
                if foot > t+1 and foot < .19*H+1.5: shapes.append((foot, t, hw*H, t+(foot-t)*f))
    for foot, t, hw, r in shapes:
        for dw in np.arange(-1.2, 1.3, .3):
            b = np.abs(w-dw); q = np.abs(b-r) < .3; s = q.sum()-1.1*((b > r+.4) & (b < r+1.8)).sum()
            if s > best[0]: best = (int(s), foot, t, hw, dw, r)
    if len(best) < 3: return None
    s, foot, t, hw, dw, r = best; m = np.abs(w-dw) < r+.4; du = max(np.arange(-3, 3.1, .3), key=lambda v: (np.abs(np.abs(u[m]-v)-r[m]) < .3).sum()-.15*abs(v)); return s+int((np.abs(np.abs(u[m]-du)-r[m]) < .3).sum()), foot, t, hw, float(du), float(dw)

def arms(u, w, z, half, top, base, most):
    """Cross-arms of a tower or steel pole whose middle is at u = w = 0: [[height, reach to the left, reach to the right]] from the top down, at most `most`."""
    H = top-base; nz = int(H/.4)+6; k = (np.abs(w) < 1) & (np.abs(u) < 13) & (z > base+.36*H); O = np.zeros((2, nz, 26), bool); O[(u[k] > 0).astype(int), ((z[k]-base)/.4).astype(int).clip(0, nz-1), (np.abs(u[k])/.5).astype(int).clip(0, 25)] = True
    B = O.copy(); B[:, :-1] |= O[:, 1:]; h = (np.arange(nz)+1)*.4; inner = np.array([half(v) for v in h])+.5; j = (np.arange(26)+.5)*.5; B &= j > inner[:, None]
    up = np.zeros_like(B); up[:, :-4] = B[:, 3:-1] | B[:, 4:]; reach = np.zeros((2, nz)); score = np.zeros((2, nz))      # what goes on 1.2 m higher is a tree or the tower itself
    for s in (0, 1):
        for t in range(nz):
            far = inner[t]
            for v in j[B[s, t]]: far = v+.25 if v <= far+2.1 else far
            q = B[s, t] & (j < far); reach[s, t] = far; score[s, t] = (q & ~up[s, t]).sum()-.5*(q & up[s, t]).sum()
    out = []; total = score.sum(0)
    while len(out) < most and total.max() >= 4:
        t = int(total.argmax()); q = np.s_[max(t-1, 0):t+2]; out.append([float(base+h[t]), *(float(reach[s, q].max()) if score[s, q].max() >= 2 else 0. for s in (0, 1))]); total[max(t-8, 0):t+9] = -9
    return sorted([[round(v, 2) for v in a] for a in out], reverse=True)

def column(x, y, z, a, reach=9.):
    """The place of a slender upright thing: (x, y, top, share of its height that is seen), or None."""
    k = (a > 5) & (np.hypot(x, y) < reach); x, y, z, a = x[k], y[k], z[k], a[k]
    if len(x) < 6: return None
    best = None; n = int(2*reach/.4)+3; i, j = ((y+reach)/.4).astype(int), ((x+reach)/.4).astype(int); O = np.zeros((n, n, 160), bool); O[i, j, (a/.5).astype(int).clip(0, 159)] = True; C = O.copy(); C[:-1] |= O[1:]; D = C.copy(); D[:, :-1] |= C[:, 1:]
    for p, q in zip(*np.nonzero(D.sum(2) > 8)):
        t = np.flatnonzero(D[p, q]); top = t.max(); share = len(t)/(top-10+1); m = (np.abs(x-((q+1)*.4-reach)) < .55) & (np.abs(y-((p+1)*.4-reach)) < .55); r = (np.hypot(x-((q+1)*.4-reach), y-((p+1)*.4-reach)) < 2.) & (a < .8*top*.5); s = len(t)*share*min(m.sum()/max(r.sum(), 1)*1.6, 1)
        if best is None or s > best[0]: best = (s, float(np.median(x[m])), float(np.median(y[m])), float(z[m].max()), share)
    return best[1:]+(best[0],) if best and best[0] > 5 else None

def tower(n):
    c = cloud(n.xy)
    if c is None: return None
    x, y, z, a, base = c; best = None; over = a > 5; N = conductors(n)
    for turn in (0, -6, 6, -12, 12):                                             # the arms need not halve the bend exactly
        t = np.radians(turn); d = np.array([n.along[0]*np.cos(t)-n.along[1]*np.sin(t), n.along[0]*np.sin(t)+n.along[1]*np.cos(t)]); r = np.array([d[1], -d[0]]); u, w = x*r[0]+y*r[1], x*d[0]+y*d[1]
        near = [q for q in rows(u[over], w[over], z[over]) if q[1] > base+6 and abs(q[0]) < 10 and abs((q[2]+q[3])/2) < 10] if over.any() else []
        for q in near:                                                           # bars at the same place along the line belong together
            g = [p for p in near if abs(p[0]-q[0]) < .8 and abs((p[2]+p[3])/2-(q[2]+q[3])/2) < 3.5]; s = sum((p[3]-p[2])*min((p[1]-base)/15, 1.5) for p in g)-.15*abs(turn)-.4*np.hypot(q[0], (q[2]+q[3])/2)
            if best is None or s > best[0]: best = (s, turn, d, g)
    pole = column(x, y, z, a); found = dict(ground=round(base, 2))
    if best is None or best[0] < 5:
        if pole is None or pole[3] < .28: return dict(found, kind='?')
        s, turn, d, g = 0, 0, n.along, []
    else: s, turn, d, g = best
    r = np.array([d[1], -d[0]]); u, w = x*r[0]+y*r[1], x*d[0]+y*d[1]; wide, posts, bar = 0., [], None
    if g:
        L = np.array([p[3]-p[2] for p in g]); w0 = float(np.average([p[0] for p in g], weights=L)); u0 = float(np.average([(p[2]+p[3])/2 for p in g], weights=L*L)); high = top = max(p[1] for p in g); k = (np.abs(u-u0) < 6) & (np.abs(w-w0) < 2.5) & (z > high-1)
        for v in np.sort(z[k]):
            if v-top < 2.5: top = max(top, v)
        H = high-base; k = (z < high-3.2) & (z > max(high-9, base+4)) & (np.abs(w-w0) < 4.5) & (np.abs(u-u0) < 7); wide = float((np.abs(w[k]-w0) > .6).mean()) if k.sum() > 6 else 0.
        q = (np.abs(w-w0) < .8) & (z > base+3) & (z < high-.6); nz = max(int((high-base-3.6)/.5), 1); C = np.array([len(np.unique(((z[q & (np.abs(u-u0-v) < .3)]-base)/.5).astype(int)))/nz for v in np.arange(-9, 9.1, .2)])
        while C.max() > .3: i = int(C.argmax()); posts.append((round(-9+.2*i, 1), round(float(C[i]), 2))); C[max(i-7, 0):i+8] = 0
        long_ = [p for p in g if 7.5 < p[3]-p[2] < 18 and p[1] > base+.7*H]; bar = max(long_, key=lambda p: p[3]-p[2]) if long_ else None
    half = lambda h: .3; b = None; found.update(turn=turn, score=round(s, 1), wide=round(wide, 2), posts=sorted(posts)); fit = 0
    if g:
        b = body(u-u0, w-w0, z, a, base, top); fit = b[0]/(top-base) if b else 0; found['fit'] = round(fit, 1)
    posts.sort(); H = top-base if g else 0; k = (a > .35*H) & (a < .55*H) & (np.abs(u-u0) < 7) & (np.abs(w-w0) < 4.5) if g else np.zeros(1, bool); square = wide > .68 and k.sum() > 11          # seen along the line, a frame is as thin as one pole
    if n.volts < 1e5 and N <= 3 and (len(posts) < 2 or min(c for _, c in posts) < .35 or np.hypot(u0, w0) > 4): bar = None          # among trees: a crown
    if g and bar and N <= 3 and H < 32 and (wide < .3 or fit < 2.2 and not (square and H > 26) or H < 27 and not square):
        u0 = (bar[2]+bar[3])/2; found.update(kind='frame', top=round(float(top), 2), arms=[[round(bar[1], 2), round((bar[3]-bar[2])/2, 2), round((bar[3]-bar[2])/2, 2)]], posts=posts)
    elif g and b and (fit > (2.2 if n.volts > 1e5 else 1.5 if N > 3 else 9) or n.volts > 1e5 and H > 26 and s > 20 and wide > .5) and not (len(posts) == 1 and wide < .3 and posts[0][1] > .45):
        u0, w0 = u0+b[4], w0+b[5]; half = lambda h: b[2]+(b[1]-b[2])*np.clip(1-h/b[3], 0, 1); found.update(kind='lattice', top=round(float(top), 2), body=[b[1], b[2], round(b[3], 1)], arms=arms(u-u0, w-w0, z, half, top, base, 5))
    elif pole and pole[3] > .28:
        top = pole[2]; row = []; best = None
        for turn in (0, -5, 5, -10, 10, -15, 15) if N <= 3 and top-base < 32 else ():           # one of two or three poles in a row
            t = np.radians(turn); dd = np.array([n.along[0]*np.cos(t)-n.along[1]*np.sin(t), n.along[0]*np.sin(t)+n.along[1]*np.cos(t)]); rr = np.array([dd[1], -dd[0]]); uu, ww = (x-pole[0])*rr[0]+(y-pole[1])*rr[1], (x-pole[0])*dd[0]+(y-pole[1])*dd[1]
            for gap in np.arange(5., 6.3, .2):
                q = [(v*gap, len(np.unique((a[k]/.5).astype(int)))/(2*(top-base)-10)) for v in (-2, -1, 0, 1, 2) for k in [(np.abs(uu-v*gap) < .4) & (np.abs(ww) < .6) & (a > 5) & (z < top+1)]]; q = [v for v in q if v[1] > max(.3, .45*pole[3])]; m = sum(v[1] for v in q)-.004*abs(turn)
                if len(q) > 1 and (best is None or m > best[0]): best = (m, dd, turn); row = q
        if row and row[-1][0]-row[0][0] < 13 and n.volts > 1e5: d = best[1]; r = np.array([d[1], -d[0]]); found['turn'] = best[2]
        else: row = []
        u, w = x*r[0]+y*r[1], x*d[0]+y*d[1]; u0, w0 = pole[0]*r[0]+pole[1]*r[1], pole[0]*d[0]+pole[1]*d[1]; row = [(v+u0, c) for v, c in row]
        if row:
            u0 = (row[0][0]+row[-1][0])/2; found.update(kind='frame', top=round(top, 2), arms=[], posts=[(round(v-u0, 1), round(c, 2)) for v, c in row])
        else: found.update(kind='tube', top=round(top, 2), share=round(pole[3], 2), arms=arms(u-u0, w-w0, z, half, top, base, 3))
    else: return dict(found, kind='?')
    e, m = n.xy+r*u0+d*w0; k = (np.hypot(x-(e-n.xy[0]), y-(m-n.xy[1])) < 5) & (a < .3)
    return dict(found, e=round(float(e), 2), n=round(float(m), 2), yaw=round(float(np.degrees(np.arctan2(d[0], d[1]))), 1), ground=round(float(np.median(z[k])) if k.any() else base, 2))

def strand(a, b, high, most=12, seed=0):
    """The wires the scan shows between two places: [(from the line's middle at a, height there, the same at b, curve, how many of 25 stretches show it)]. The curve c: height = straight line - c s (L - s)."""
    from scipy.spatial import cKDTree
    half, flat_, steep = (17, 1.2e-4, 9e-4) if high else (5.5, 4e-4, 2.6e-3); L = float(np.hypot(*(b-a))); d = (b-a)/L; r = np.array([d[1], -d[0]]); lo, hi = np.minimum(a, b)-half-1, np.maximum(a, b)+half+1; p = read((*lo, *hi)); X = np.c_[p.x, p.y]-a; s, v = X@d, X@r
    k = (np.abs(v) < half) & (s > 0) & (s < L); s, v, z, g = s[k], v[k], p.z[k], p.classification[k] == 2
    if g.sum() < 5: return []
    n = int(L/4)+1; m = int(2*half/4)+1; c = (s/4).astype(int)*m+((v+half)/4).astype(int).clip(0, m-1); low = np.full(n*m, np.inf); np.minimum.at(low, c[g], z[g]); G = low.reshape(n, m); hole = np.isinf(G); G = G[tuple(distance_transform_edt(hole, return_distances=False, return_indices=True))].ravel()
    k = (z-G[c] > 6) & (s > 2) & (s < L-2); P = np.c_[s, v, z][k]
    if len(P) < 5: return []
    pair = cKDTree(P).query_pairs(.9, output_type='ndarray'); D = np.abs(P[pair[:, 0]]-P[pair[:, 1]]); line = (D[:, 1] < .25) & (D[:, 2] < .25+.15*D[:, 0]); near, flat = (np.bincount(q.ravel(), minlength=len(P)) for q in (pair, pair[line])); P = P[(flat+1)/(near+1) > .45]      # leaves have neighbours all round, a wire along itself
    rng = np.random.default_rng(seed); out = []
    while len(out) < most and len(P) >= 5:
        i = np.sort(rng.integers(0, len(P), (3000, 3)), 1); P = P[np.argsort(P[:, 0])]; s1, s2, s3 = (P[i[:, j], 0] for j in range(3)); ok = (s2-s1 > L/6) & (s3-s2 > L/6); i = i[ok]
        if not len(i): break
        (s1, v1, z1), (s2, v2, z2), (s3, v3, z3) = (P[i[:, j]].T for j in range(3)); vv = (v3-v1)/(s3-s1); c = ((z3-z2)/(s3-s2)-(z2-z1)/(s2-s1))/(s3-s1); m = (z2-z1)/(s2-s1)-c*(s1+s2); q = z1-m*s1-c*s1*s1
        ok = (np.abs(v1+vv*(s2-s1)-v2) < .3) & (c > flat_) & (c < steep) & (np.abs(vv)*L < 8); vv, c, m, q, v0 = vv[ok], c[ok], m[ok], q[ok], (v1-vv*s1)[ok]
        if not len(c): break
        S = P[:, 0]; near = (np.abs(q[:, None]+m[:, None]*S+c[:, None]*S*S-P[:, 2]) < .22) & (np.abs(v0[:, None]+vv[:, None]*S-P[:, 1]) < .35); bins = np.zeros((len(c), 25), bool); w = (S/L*25).astype(int).clip(0, 24)
        for t in range(25): bins[:, t] = near[:, w == t].any(1)
        n = bins.sum(1)+.02*np.minimum(near.sum(1), 40); j = int(n.argmax()); hits = int(bins[j].sum())
        if hits < 5: break
        k = near[j]; A = np.c_[np.ones(k.sum()), S[k], S[k]**2]; q, m, c_ = np.linalg.lstsq(A, P[k, 2], rcond=None)[0]; v0, vv = np.linalg.lstsq(A[:, :2], P[k, 1], rcond=None)[0]
        if flat_ < c_ < steep: out.append(tuple(round(float(x), 5) for x in (v0, q, v0+vv*L, q+m*L+c_*L*L, c_))+(hits,))
        P = P[~((np.abs(q+m*S+c_*S*S-P[:, 2]) < .4) & (np.abs(v0+vv*S-P[:, 1]) < .5))]
    return out

def near(src): e, n = parse(src); return [SCAN/f'{e+i*LEAF}_{n+j*LEAF}.npy' for i in range(-1, 4) for j in range(-1, 4)]
def seen(src):
    """What the scan shows in a source tile: {'nodes': {support: tower()}, 'spans': {'a-b': strand()}}; a span belongs where its middle is."""
    f = DIR/f'{src}.json'; N = graph()
    if f.exists() and f.stat().st_mtime > max((p.stat().st_mtime for p in near(src) if p.exists()), default=0) and f.stat().st_mtime > os.path.getmtime(__file__): return json.loads(f.read_text())
    here = [n for n in N if tile(n.xy) == src]; out = dict(nodes={}, spans={})
    for n in here:
        if n.kind == TOWER and (q := tower(n)): out['nodes'][n.id] = q
    for n in N:
        for k in n.near:
            if n.i < k and tile((n.xy+N[k].xy)/2) == src: out['spans'][f'{n.id}|{N[k].id}'] = strand(n.xy, N[k].xy, max(n.near[k]) > 1e5)
    f.parent.mkdir(exist_ok=True); t = f.with_suffix(f'.{os.getpid()}'); t.write_text(json.dumps(out, default=float)); os.replace(t, f); return out

if __name__ == '__main__':
    import sys, time
    for src in sys.argv[1:]: t = time.time(); q = seen(src); print(src, len(q['nodes']), 'towers', len(q['spans']), 'spans', f'{time.time()-t:.0f}s', flush=True)
