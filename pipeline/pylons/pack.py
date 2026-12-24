"""BC Hydro's high-voltage lines (69 kV and more) and the radio masts on the ground: python -m pipeline.pylons.pack SRC [...]
Supports come from stand.py, masts from masts.py. A support belongs to the tile it stands in, a span as a whole to the tile of its middle; both of its ends are reckoned the same way from every tile, so lines meet.
The first support past the region's edge is drawn too, by the tile the line leaves. Publishes viewer/public/tiles/pylons/SRC.bin: `towers` records of 52 bytes, then `wires` of 28 (T and W below).
Needs pipeline.retaining.level on the tile (feet on the drawn ground); the scan's own ground serves for all else."""
import sys, time, zlib, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from scipy.optimize import linear_sum_assignment
from pipeline.common import parts
from pipeline.common.grid import ORIGIN, WORK
from pipeline.common.ground import height
from pipeline.pylons.lines import GANTRY, graph, tile
from pipeline.pylons.masts import LATTICE, masts
from pipeline.pylons.stand import AROUND, curve, DROP, HANGS, HELD, HV, PIN, floors, shares, stand, strands
KINDS = dict(lattice=0, frame=1, tube=2, wood=3, gantry=4, mast=5, monopole=6)
LINE, THIN, SHIELD, SLACK, GUY, STRING, POST = range(7)        # wires: 230 kV, 69 kV, shield wire, loop round a support, guy; insulators: string, post
T = np.dtype([('p', '<i4', 3), ('kind', 'u1'), ('flags', 'u1'), ('yaw', '<u2'), ('top', '<u2'), ('foot', 'u1'), ('waist', 'u1'), ('neck', '<u2'), ('legs', 'i1', 4), ('posts', 'i1', 3), ('arms', 'u1'), ('arm', [('z', '<u2'), ('l', 'u1'), ('r', 'u1')], 5), ('seed', '<u2')])
W = np.dtype([('a', '<i4', 3), ('b', '<i4', 3), ('sag', '<u2'), ('type', 'u1'), ('_', 'u1')])
def owner(n):
    """The tile that draws a support: its own, or for the first one outside the region that of the support inside."""
    t = tile(n.xy); return t if t in AROUND else next((tile(graph()[k].xy) for k in sorted(n.near) if tile(graph()[k].xy) in AROUND), None)
def holder(a, b): t = tile((a.xy+b.xy)/2); return t if t in AROUND else tile(a.xy) if tile(a.xy) in AROUND else tile(b.xy)

@lru_cache(8)
def roofs(src): f = WORK/'G5'/f'{src}_buildings.parquet'; g = gpd.read_parquet(f, columns=['geometry', 'roof_max']) if f.exists() else None; return (shapely.STRtree(g.geometry.values), g.roof_max.values) if g is not None else (shapely.STRtree([]), np.zeros(0))

def axes(s): d = np.array([np.sin(s.yaw), np.cos(s.yaw)]); return d, np.array([d[1], -d[0]])
def place(s, u, z, w=0.): d, r = axes(s); return np.r_[s.at+r*u+d*w, z]
def on(w, k): return w[0]+(w[1]-w[0])*k-np.r_[0, 0, 4*w[2]*k*(1-k)]         # a wire's place at share k of its way

@lru_cache(None)
def span(i, k):
    """The wires between two supports, i < k: [(from, to, sag, type, slot at i, slot at k)]."""
    N = graph(); n = N[i], N[k]; s = stand(i), stand(k); mine = shares(i)[k], shares(k)[i]; high = max(n[0].near[k]) > HV; v = s[1].at-s[0].at; L = float(np.hypot(*v)); v = v/L; r = np.array([v[1], -v[0]])
    if not len(mine[0]) or not len(mine[1]): return []
    ends = [[place(q, *q.slots[j][:2]) for j in m] for q, m in zip(s, mine)]; a, b = (np.array([[(p[:2]-q.at)@r, p[2]] for p in e]).reshape(-1, 2) for e, q in zip(ends, s)); a[:, 1] -= a[:, 1].mean(); b[:, 1] -= b[:, 1].mean()
    I, J = linear_sum_assignment(((a[:, None]-b[None])**2).sum(2)) if len(a) and len(b) else ([], [])          # to the place most like its own: no two wires cross
    seen = [q[4] for q in strands(i, k)[4] if q[5] >= 12]; c = float(np.median(seen)) if seen else curve(L); sag = c*L*L/4
    out = [(ends[0][x], ends[1][y], sag, LINE if high else THIN, mine[0][x], mine[1][y]) for x, y in zip(I, J)]
    if s[0].shield and s[1].shield:
        A, B = ([place(q, *p) for p in q.shield] for q in s); A.sort(key=lambda p: (p[:2]-s[0].at)@r); B.sort(key=lambda p: (p[:2]-s[1].at)@r); out += [(p, q, sag*.8, SHIELD, -1, -1) for p, q in zip(A, B)]
    if not out: return out
    q = np.linspace(0, 1, max(int(L/8), 6))[1:-1]; P = np.array([[on((w[0], w[1], 0.), t) for t in q] for w in out]); g = floors(P[:, :, :2].reshape(-1, 2)).reshape(P.shape[:2])+(7 if high else 6); tree, top = roofs(holder(*n)); e, f = tree.query(shapely.linestrings(P[:, :, :2]), predicate='intersects') if len(top) and len(q) > 1 else ([], [])
    for w, h in zip(e, f): x = shapely.dwithin(tree.geometries[h], shapely.points(P[w, :, :2]), 5); g[w, x] = np.maximum(g[w, x], top[h]+2.5)
    room = ((P[:, :, 2]-g)/(4*q*(1-q))).min(); return [(*w[:2], w[2]*np.clip(room/sag, .3, 1) if room < sag else w[2], *w[3:]) for w in out]          # what the sag would bring too low hangs tighter

def between(i, k): return span(i, k) if i < k else [(b, a, sag, t, y, x) for a, b, sag, t, x, y in span(k, i)]

def insulators(i):
    """What holds the wires at a support, and the loops that lead them past it."""
    n = graph()[i]; s = stand(i); hv = n.volts > HV; drop = DROP[hv]; out = []; pulled = {}; near = [k for k in sorted(n.near) if tile(n.xy) in AROUND or tile(graph()[k].xy) in AROUND]
    for k in near:
        for w in between(i, k):
            if w[4] >= 0 and s.slots[w[4]][3] == HELD: L = np.hypot(*(w[1]-w[0])[:2]); end = on(w, min(drop/L, .3)); out.append((w[0], end, 0., STRING)); pulled.setdefault(w[4], []).append(end)
    used = {w[4] for k in near for w in between(i, k)}
    for j, (u, z, arm, how) in enumerate(s.slots):
        if j not in used: continue
        if how == HANGS: out.append((place(s, *arm), place(s, u, z), 0., STRING))
        elif how == PIN: out.append((place(s, *arm), place(s, u, z), 0., POST))
        elif len(pulled.get(j, ())) == 2: a, b = pulled[j]; out.append((a, b, 1.7 if hv else .55, SLACK))
    return out

def record(p, cx, cz, kind, top, legs, posts=(), arms=(), body=(0, 0, 0), yaw=0., steel=True, seed=0):
    r = np.zeros(1, T)[0]; r['p'] = np.round([(p[0]-ORIGIN[0]-cx)*100, p[2]*100, (ORIGIN[1]-p[1]-cz)*100]); r['kind'] = KINDS[kind]; r['flags'] = steel | len(posts) << 1; r['yaw'] = int(round(yaw/2/np.pi*65536)) % 65536; r['top'] = round((top-p[2])*100)
    r['foot'], r['waist'], r['neck'] = min(round(body[0]*20), 255), min(round(body[1]*50), 255), round(body[2]*100); legs = [*legs]+[legs[-1]]*(4-len(legs)); r['legs'] = np.clip(np.round((np.array(legs)-p[2])*10), -127, 127); r['posts'][:len(posts)] = np.round(np.array(posts)*10) if len(posts) else 0
    r['arms'] = min(len(arms), 5); r['seed'] = seed
    for q, (z, a, b) in zip(r['arm'], arms): q['z'], q['l'], q['r'] = round((z-p[2])*100), min(round(a*10), 255), min(round(b*10), 255)
    return r

def run(src):
    t0 = time.time(); N = graph(); cx, _, cz = parts.corner(src); G = height(src); here = [n for n in N if n.near and owner(n) == src]; out = []; wires = []
    ground = lambda P, inside: G(P[:, 0], P[:, 1]) if inside else floors(P)
    for n in here:
        s = stand(n.i); inside = tile(n.xy) == src; b = s.body or (0, 0, 0); off = [(u*b[0], w*b[0]) for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))] if s.kind == 'lattice' else [(u, 0) for u in s.posts] if s.kind in ('frame', 'gantry') else [(0, 0)]
        legs = ground(np.array([place(s, u, 0, w)[:2] for u, w in off]), inside); y = float(ground(s.at[None], inside)[0]); out.append(record((*s.at, y), cx, cz, s.kind, s.top, legs, s.posts if s.kind == 'frame' else (), s.arms, (b[0], b[1], max(b[2]+s.ground-y, 1) if s.body else 0), s.yaw, s.steel)); wires += insulators(n.i)
    for m in masts(src):
        legs = G(*(m.at[:, None]+np.array([[-1, 1, 1, -1], [-1, -1, 1, 1]])*m.foot)) if m.kind == LATTICE else G(m.at[:1], m.at[1:]); y = float(G(m.at[:1], m.at[1:])[0]); seed = zlib.crc32(m.id.encode()) % 65536; lattice = m.kind == LATTICE
        arms = [] if m.plain else [(y+z, 3*int(np.clip(round(k/12), 1, 4))/10, (seed >> j & 1 if j or not lattice else 1)/10 if lattice or j else 0) for j, (z, k) in enumerate(m.levels)]
        out.append(record((*m.at, y), cx, cz, m.kind, y+m.top, legs, (), arms, (m.foot, m.neck, m.top*.7), 0., True, seed))
        if m.guyed:
            for k in range(3):
                q = m.at+np.array([np.cos(k*2.094+.5), np.sin(k*2.094+.5)])*m.top*.5; foot = np.r_[q, floors([q])[0]]
                for h in (.35, .65, .95): wires.append((foot, np.r_[m.at, y+m.top*h], m.top*.006, GUY))
    spans = [(n.i, k) for n in N for k in sorted(n.near) if n.i < k and (tile(n.xy) in AROUND or tile(N[k].xy) in AROUND) and holder(n, N[k]) == src]
    for i, k in spans: wires += [w[:4] for w in span(i, k)]
    R = np.zeros(len(wires), W)
    if wires:
        for f, j in (('a', 0), ('b', 1)): P = np.array([w[j] for w in wires]); R[f] = np.round(np.c_[P[:, 0]-ORIGIN[0]-cx, P[:, 2], ORIGIN[1]-P[:, 1]-cz]*100)
        R['sag'] = np.clip(np.round([w[2]*100 for w in wires]), 0, 65535); R['type'] = [w[3] for w in wires]
    size = parts.publish('pylons', src, (np.array(out, T) if out else np.zeros(0, T)).tobytes()+R.tobytes(), {}, dict(towers=len(out), wires=len(R)))
    print(src, f'{len(here)} supports ({sum(stand(n.i).seen for n in here)} from the scan), {len(out)-len(here)} masts, {len(spans)} spans, {len(R)} wires and insulators, {size/1e3:.1f} kB in {time.time()-t0:.0f}s', flush=True)

if __name__ == '__main__':
    for src in sys.argv[1:]: run(src)
