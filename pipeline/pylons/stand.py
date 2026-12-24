"""Every support as it is drawn, from OpenStreetMap, the scan (fit.py) and, where the scan shows too little, its neighbours on the same line.
stand(node) -> kind, place, height, arms, and `slots`: where each wire is held (metres to the right of the middle, height above the sea, the arm or pole it hangs from, how).
It asks only for what lies round the support, never for the tile that is being built: both sides of a tile's edge get the same."""
import numpy as np
from collections import deque
from functools import lru_cache
from types import SimpleNamespace
from scipy.ndimage import map_coordinates
from pipeline.backdrop.fetch import BOX
from pipeline.common.grid import WORK
from pipeline.common.ground import bare
from pipeline.common.region import region
from pipeline.pylons.fit import conductors, seen
from pipeline.pylons.lines import GANTRY, POLE, TOWER, graph, tile
HANGS, HELD, PIN = 'hangs', 'held', 'pin'                      # a string hanging from the arm; strings pulled out along the wire on both sides; an upright or sideways post
HV = 1e5; DROP = {True: 2.4, False: 1.1}                       # length of the insulators
AROUND = set(region())
scan = lru_cache(12)(seen)
@lru_cache(1)
def far(): return np.nan_to_num(np.load(WORK/'D8/dem.npz')['z'], nan=0.)
def floors(P):
    """The bare ground at places (n, 2), of whatever tile they are in; outside the region that of the backdrop."""
    P = np.asarray(P, float)[:, :2]; out = np.zeros(len(P)); T = np.array([tile(p) for p in P])
    for t in np.unique(T): k = T == t; out[k] = bare(t)(*P[k].T) if t in AROUND else np.maximum(map_coordinates(far(), [(BOX[3]-P[k, 1])/30-.5, (P[k, 0]-BOX[0])/30-.5], order=1, mode='nearest'), 1.2)
    return out
floor = lru_cache(None)(lambda e, n: float(floors([(e, n)])[0]))
def scanned(t): return scan(t) if t in AROUND else dict(nodes={}, spans={})

@lru_cache(None)
def strands(i, k):
    """The wires the scan shows between two supports, as functions of a place: [(heights along the way: e, n -> z), ...], from the side of i."""
    N = graph(); a, b = N[min(i, k)], N[max(i, k)]; L = float(np.hypot(*(b.xy-a.xy))); d = (b.xy-a.xy)/L; r = np.array([d[1], -d[0]])
    return a.xy, d, r, L, [s for s in scanned(tile((a.xy+b.xy)/2))['spans'].get(f'{a.id}|{b.id}', [])]
def ends(n, at, yaw_):
    """Where those wires pass the support that stands at `at`: [(to the right of it, height, stretches seen, curve)], the ones seen from both sides joined."""
    d = np.array([np.sin(yaw_), np.cos(yaw_)]); r = np.array([d[1], -d[0]]); out = []
    for k in n.near:
        o, sd, sr, L, S = strands(n.i, k)
        for v0, z0, v1, z1, c, hits in S:
            s = (at-o)@sd; p = o+sd*s+sr*(v0+(v1-v0)*s/L); z = z0+(z1-z0)*s/L-c*s*(L-s); u = float((p-at)@r)
            for q in out:
                if abs(q[0]-u) < .8 and abs(q[1]-z) < 1. and q[4] != k: w = q[2]/(q[2]+hits); q[0], q[1], q[2] = q[0]*w+u*(1-w), q[1]*w+z*(1-w), q[2]+hits; break
            else: out.append([u, float(z), hits, c, k])
    return sorted(out, key=lambda q: -q[2])
def snap(slot, W, du, below, above):
    """A place on an arm, moved to the wire that the scan shows there."""
    u, z, arm, how = slot; near = [q for q in W if abs(q[0]-u) < du and -below < q[1]-arm[1] < above and q[2] >= 6]
    if not near: return slot
    q = min(near, key=lambda q: abs(q[0]-u)+.3*abs(q[1]-z)-.02*q[2]); return (round(u+np.clip(q[0]-u, -.6, .6), 2), round(q[1], 2), arm, how)

def levels(arms, N, W, z0):
    """Arms, as they are built -> the ones that carry the N wires, and those above them for shield wires."""
    A = [[z, l, r] for z, l, r in arms]
    if A: A = [a for a in A if A[0][0]-a[0] < 27]              # what stands out further down a very tall one are its platforms
    if N == 3 and len(A) == 2 and min(A[0][1:]) > 4.5 and A[1][0]-z0 < .62*(A[0][0]-z0): A.pop()          # one wide arm carries all three
    if N >= 6:                                                 # two sides alike
        for a in A:
            m = max(a[1], a[2]); a[1:] = [m, m]
        while len(A) > max(1, N//6 if N < 12 else 4)+1+(N < 12)*2: A.pop()
        if N == 6 and len(A) == 1: A += [[A[0][0]-5.3, A[0][1]+1, A[0][1]+1], [A[0][0]-10.4, A[0][1], A[0][1]]]
        if N == 6 and len(A) == 2: gap = A[0][0]-A[1][0]; A = [A[0], [A[0][0]-gap/2, A[0][1]+1, A[0][1]+1], A[1]] if gap > 8 else [*A, [A[1][0]-gap, A[0][1], A[0][1]]]
        want = 3 if N < 12 else 4; return A[-want:], A[:-want]
    if 0 < len(A) < 3 and min(A[0][1:]) == 0 and max(A[0][1:]) > 2.5: gap = A[0][0]-A[1][0] if len(A) == 2 and A[0][0]-A[1][0] < 8 else 5.9; A = [[A[0][0]-k*gap, A[0][1], A[0][2]] for k in range(3)]          # one arm to one side: there are three, one above the other
    if len(A) >= 3:
        A, top = A[-3:], A[:-3]; one = [(l > 0)-(r > 0) for _, l, r in A]
        if 0 in one:                                           # built for two lines, hung with one: the side where wires are seen
            s = np.sign(sum(np.sign(q[0])*q[2] for q in W if abs(q[0]) > 2)) or 1; A = [[z, max(l, r) if s < 0 else 0, max(l, r) if s > 0 else 0] for z, l, r in A]
        return A, top
    return A, []

def hold(A, N, how, hv):
    """The N places on arms: one at each tip, what is left spread over the lowest."""
    out = [(-a[1], a) for a in A if a[1] > 0]+[(a[2], a) for a in A if a[2] > 0]; a = A[-1]
    if len(A) == 1 and N == 3: out = [(-a[1], a), (0., a), (a[2], a)] if min(a[1:]) > 2 else [(k*max(a[1:], key=abs)*(1 if a[2] > a[1] else -1), a) for k in (1/3, 2/3, 1)]
    elif len(A) == 2 and N == 3: out = [(max(-A[0][1], A[0][2], key=abs), A[0]), (-a[1] or -a[2]*.5, a), (a[2] or a[1]*.5, a)]
    k = N-len(out)
    for j in range(max(k, 0)): s = (-1, 1)[j % 2]; m = k//2+(j % 2 < k % 2); out.append((s*a[1 if s < 0 else 2]*(1-(j//2+1)/(m+1)), a))
    out = sorted(out, key=lambda q: (-q[1][0], q[0]))[:N]; drop = DROP[hv] if how == HANGS else .35; return [(round(u, 2), round(a[0]-drop, 2), (round(u, 2), a[0]), how) for u, a in out]

@lru_cache(None)
def measured(i):
    """What is known of a support from the scan alone, or None."""
    n = graph()[i]; f = dict(scanned(tile(n.xy))['nodes'].get(n.id) or {}); hv, N = n.volts > HV, conductors(n); steel = n.tags.get('material') == 'steel' or n.tags.get('structure') in ('lattice', 'tubular')
    if hv and f.get('kind', '?') != '?' and (f['top']-f['ground'] < 13 or np.hypot(f['e']-n.xy[0], f['n']-n.xy[1]) > 9): f = {}          # something else
    if f.get('kind', '?') != '?' and (hv or N > 3 or f['kind'] == 'frame' or steel):
        at = np.array([f['e'], f['n']]); yaw = np.radians(f['yaw']); W = ends(n, at, yaw); above = [q for q in W if q[1] > f['top']-.45*(f['top']-f['ground'])]
        how = {'anchor': HELD, 'suspension': HANGS}.get(n.tags.get('line_attachment')); s = SimpleNamespace(i=i, kind=f['kind'], at=at, yaw=yaw, top=f['top'], ground=f['ground'], body=f.get('body'), posts=[], shield=[], steel=f['kind'] != 'frame' or steel, seen=True)
        if s.kind == 'frame':
            p = [v for v, _ in f['posts']]; z, l, _ = f['arms'][0] if f['arms'] else (f['top']-.3, 5.8 if len(p) < 3 and p[-1]-p[0] < 8 else 7.3, 0); three = max(p)-min(p) > 8 or abs(np.mean(p)) > 1.6 if len(p) > 1 else abs(p[0]) < 1.2 or abs(p[0]) > 4.6 if p else l > 6.4; three |= l > 6.9
            h = 5.8 if three else 2.9; h = min(h, l-.3); far = h if three else l-.25; s.posts = [-h, 0, h] if three else [-h, h]; s.arms = [[z, l, l]] if f['arms'] or not three else []; how = how or (HELD if three else HANGS)
            drop = DROP[hv] if how == HANGS else 2.2 if hv else .9; s.slots = [snap((u, round(z-drop, 2), (u, z if how == HANGS else round(z-drop, 2)), how), above, 1.4, 3.6, .3) for u in (-far, 0., far)]
            if how == HELD: s.slots = [(u, zz, (u, zz), how) for u, zz, _, _ in s.slots]
            if s.top-z > 2.2 and hv: s.shield = [(-h, s.top-.2), (h, s.top-.2)]
            s.top = max(s.top, z+.5) if s.top-z < 6 else z+.5
        else:
            A, over = levels(f['arms'], N, above, f['ground'])
            if not A: return SimpleNamespace(i=i, kind='?', at=at, yaw=yaw, high=None, top=f['top'], ground=f['ground'], seen=True) if hv else None          # it stands there, but its arms are not to be made out: a neighbour's
            low = [a[0]-q[1] for a in A for q in above if abs(abs(q[0])-max(a[1:])) < 1.3 and -.5 < a[0]-q[1] < 3.8 and q[2] > 10]; how = how or (HELD if (np.median(low) < 1. if low else n.bend > 18) else HANGS)
            s.arms = [[a[0], a[1], a[2]] for a in over+A]; s.slots = [snap(q, above, 1.5, 3.8, .6) for q in hold(A, N, how, hv)]; s.top = max(s.top, s.arms[0][0]+.4)
            if how == HELD: s.slots = [(u, zz, (u, zz), how) if abs(zz-a[1]) < 1.2 else (u, a[1]-.35, (u, a[1]-.35), how) for u, zz, a, _ in s.slots]
            if over: s.shield = [(-over[0][1]*.95, over[0][0]+.1), (over[0][2]*.95, over[0][0]+.1)]
        return s
    if n.kind == GANTRY: return None
    yaw = np.arctan2(*n.along); W = ends(n, n.xy, yaw)
    if hv:                                                     # no tower is seen, but its wires are
        W = [q for q in W if abs(q[0]) < 9 and q[1]-floor(*n.xy) > 9]; W = [w for w in W if sum(3 < abs(q[0]-w[0]) < 13 and abs(q[1]-w[1]) < 1.5 for q in W) > 1] if N <= 3 else W; W = sorted(W, key=lambda q: -q[1])[:N]
        if len(W) < min(N, 3): return None
        at = n.xy+np.array([np.cos(yaw), -np.sin(yaw)])*np.mean([q[0] for q in W]); return SimpleNamespace(i=i, kind='?', at=at, yaw=yaw, high=max(q[1] for q in W), ground=floor(*at), seen=True)
    g = floor(*n.xy); W = [q for q in W if abs(q[0]) < 3.2 and 11 < q[1]-g < 34 and q[2] >= 6]
    if not W: return None
    top = max(q[1] for q in W); return pole(n, n.xy, yaw, g, top, W, True)

def pole(n, at, yaw, ground, top, W, seen):
    """A wooden pole of the 69 kV lines: one wire on its top, two on posts at its sides 1.5 m lower, as the scan shows on all of them; a second line hangs below."""
    N = conductors(n); near = [q for q in W if top-q[1] < 2.4 and .5 < abs(q[0]) < 2]; a = float(np.clip(np.median([abs(q[0]) for q in near]), .8, 1.4)) if near else .95; d = float(np.clip(np.median([top-q[1] for q in near]), .5, 1.8)) if near else 1.45
    slots = [(0., top, (0., top-.75), PIN)]+[(s*a, top-d, (0., top-d-.35), PIN) for s in (-1, 1)]
    for k in range(1, N//3): slots += [(s*(a+.25), top-d-1.7*k+j, (0., top-d-1.7*k+j-.3), PIN) for s, j in ((-1, 0), (1, 0), (1 if k % 2 else -1, -1.6))]
    return SimpleNamespace(i=n.i, kind='wood', at=np.asarray(at, float), yaw=yaw, top=top-.75, ground=ground, body=None, posts=[0.], arms=[], shield=[], steel=n.tags.get('material') == 'steel', seen=seen, slots=[(round(u, 2), round(z, 2), (b[0], round(b[1], 2)), h) for u, z, b, h in slots])

def friends(n, ok, most=6):
    """Supports of the same sort along the same lines that the scan does show, the nearest first."""
    N = graph(); done, q, out = {n.i}, deque([(n.i, 0)]), []
    while q and len(out) < 3:
        i, far = q.popleft()
        if i != n.i and (m := measured(i)) and ok(m) and conductors(N[i]) == conductors(n) and (N[i].kind == n.kind or n.volts < HV): out.append(m)
        if far < most: [(done.add(k), q.append((k, far+1))) for k in sorted(N[i].near) if k not in done and (N[k].volts > HV) == (n.volts > HV)]
    return out

curve = lambda L: float(np.clip(.1/L, 2.6e-4, 1.6e-3))         # how much a wire of a span that the scan does not show hangs, from those it does: c of fit.strand
@lru_cache(None)
def short(i, k):
    """Metres by which the lowest wire of a span, hung tight, comes too near to the ground on its way."""
    N = graph(); a, b = settle(i), settle(k); L = np.hypot(*(b.at-a.at)); q = np.linspace(0, 1, max(int(L/8), 6))[1:-1]; z = [min(p[1] for p in s.slots) for s in (a, b)]; g = floors(a.at+(b.at-a.at)*q[:, None]); return float((g+(7 if max(N[i].near[k]) > HV else 6)-(z[0]+(z[1]-z[0])*q-.4*curve(L)*L*L*q*(1-q))).max())
@lru_cache(None)
def stand(i):
    s = settle(i); low, top = min(q[1] for q in s.slots), max(q[1] for q in s.slots); want = s.ground+7.5; n = graph()[i]
    if s.kind == 'lattice' and low < want < top:               # its lowest arm was read off something below it
        k = (top-want)/(top-low); f = lambda z: top-(top-z)*k if z < top else z; s.arms = [[f(z), l, r] for z, l, r in s.arms]; s.slots = [(u, f(z), (b[0], f(b[1])), h) for u, z, b, h in s.slots]
    up = min(max([0., *(short(min(i, k), max(i, k)) for k in n.near if not any(q[5] >= 12 for q in strands(i, k)[4]))]), 14.) if s.kind in ('wood', 'frame') else 0.
    if up > 0: s = SimpleNamespace(**{**vars(s), 'top': s.top+up, 'arms': [[z+up, l, r] for z, l, r in s.arms], 'slots': [(u, z+up, (b[0], b[1]+up), h) for u, z, b, h in s.slots], 'shield': [(u, z+up) for u, z in s.shield]})          # over a ridge, taller ones stand
    return s

@lru_cache(None)
def settle(i):
    n = graph()[i]; m = measured(i); hv, N = n.volts > HV, conductors(n)
    if n.kind == GANTRY: return gantry(n)
    if m and m.kind != '?': return m
    yaw = m.yaw if m else np.arctan2(*n.along); at = m.at if m else n.xy; g = m.ground if m else floor(*at)
    if not hv and N <= 9:
        F = friends(n, lambda f: f.kind == 'wood'); high = float(np.median([f.top+.75-f.ground for f in F])) if F else 16.5; return pole(n, at, yaw, g, g+np.clip(high, 13, 24), [], False)
    F = friends(n, lambda f: f.kind != '?')                    # a copy of the nearest one, set on this ground, or so that its highest wire is where the scan has it
    if F: f = F[0]; up = g-f.ground if not m else m.top-f.top if m.high is None else m.high-max(q[1] for q in f.slots)
    else: f = plain(n, at, yaw, g); up = 0
    if m and not 9 < f.top+up-g < 90: up = g-f.ground
    s = SimpleNamespace(**{**vars(f), 'i': i, 'at': np.asarray(at, float), 'yaw': yaw, 'ground': g, 'top': f.top+up, 'seen': False}); s.arms = [[z+up, l, r] for z, l, r in f.arms]; s.slots = [(u, z+up, (b[0], b[1]+up), h) for u, z, b, h in f.slots]; s.shield = [(u, z+up) for u, z in f.shield]
    if s.body: k = (s.top-g)/(f.top-f.ground); s.body = [s.body[0]*k, s.body[1], s.body[2]*k]
    return s

def plain(n, at, yaw, g):
    """Nothing is seen anywhere near: what lines of this voltage usually stand on."""
    N = conductors(n)
    if N <= 3: z = g+18.5; return SimpleNamespace(i=n.i, kind='frame', at=at, yaw=yaw, top=z+.5, ground=g, body=None, posts=[-2.9, 2.9], arms=[[z, 5.8, 5.8]], shield=[], steel=False, seen=False, slots=[(u, z-2.4, (u, z), HANGS) for u in (-5.55, 0., 5.55)])
    A = [[g+z, a, a] for z, a in ((34.5, 4.5), (29.3, 5.8), (24.2, 4.5), (18, 8))[:max(3, min(N//3, 4))]]; return SimpleNamespace(i=n.i, kind='lattice', at=at, yaw=yaw, top=g+36, ground=g, body=[3.8, .9, 21.], posts=[], arms=A, shield=[], steel=True, seen=False, slots=hold(A, N, HANGS, True))

def gantry(n):
    """The frame in a substation where a line ends: two legs and a beam across."""
    from pipeline.pylons.fit import cloud, rows
    hv, N = n.volts > HV, conductors(n); yaw = np.arctan2(*n.along); d = np.array([np.sin(yaw), np.cos(yaw)]); r = np.array([d[1], -d[0]]); at, g = n.xy, floor(*n.xy); c = cloud(n.xy, 12) if tile(n.xy) in AROUND else None; z, l, bar = g+(13 if hv else 9.5), (N/2*(3.4 if hv else 1.8))+.8, None; top = 0
    if c:
        x, y, zz, a, _ = c; k = a > 5; u, w = x*r[0]+y*r[1], x*d[0]+y*d[1]
        for q in rows(u[k], w[k], zz[k], 7., 12.) if k.any() else []:
            if abs(q[0]) < 5 and 6 < q[1]-g < 24 and abs((q[2]+q[3])/2) < 6 and (bar is None or q[1] > bar[1]+1.5): bar = q
        if bar: at = at+r*(bar[2]+bar[3])/2+d*bar[0]; z = bar[1]; l = max((bar[3]-bar[2])/2, N/2*(1.6 if not hv else 2.6)); top = zz[k & (np.abs(u-(bar[2]+bar[3])/2) < l+1) & (np.abs(w-bar[0]) < 2)].max()
    top = float(np.clip(top, z+.4, z+6)); s = np.linspace(-l, l, N+2)[1:-1]
    return SimpleNamespace(i=n.i, kind='gantry', at=np.asarray(at, float), yaw=yaw, top=top, ground=g, body=None, posts=[-l, l], arms=[[z, l, l]], shield=[], steel=True, seen=bar is not None, slots=[(round(float(u), 2), z, (round(float(u), 2), z), HELD) for u in s])

@lru_cache(None)
def shares(i):
    """Which of a support's places each neighbour's wires take: {neighbour: [place, ...]}. The higher voltage hangs higher; of two lines that part, the left one takes the left side."""
    N = graph(); n = N[i]; s = stand(i); d = np.array([np.sin(s.yaw), np.cos(s.yaw)]); r = np.array([d[1], -d[0]]); out = {}
    for side in (-1, 1):
        K = [(k, v) for k, v in sorted(n.near.items()) if (((N[k].xy-n.xy)@d) > 0) == (side > 0)]; free = sorted(range(len(s.slots)), key=lambda j: -s.slots[j][1]); vs = sorted({x for _, v in K for x in v}, reverse=True)
        for v in vs:
            want = [(k, 3*c.count(v)) for k, c in K if v in c]; want.sort(key=lambda q: np.arctan2((N[q[0]].xy-n.xy)@r, abs((N[q[0]].xy-n.xy)@d))); total = sum(c for _, c in want); mine = sorted(free[:total] if len(vs) > 1 else free, key=lambda j: (round(s.slots[j][0]/1.5), s.slots[j][0]))
            if len(want) == 1 and len(mine) > total: mine = mine[:total] if (N[want[0][0]].xy-n.xy)@r < 0 else mine[-total:]
            for k, c in want: out.setdefault(k, []).extend(mine[:c]); free = [j for j in free if j not in mine[:c]]; mine = mine[c:]
    return out
