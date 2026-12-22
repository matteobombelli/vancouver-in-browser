"""Shared by the L3 landmarks: a local frame, triangle soup per material, walls with real window depth, arches, roofs and the GLB writer.
Local frame: u = `angle` degrees anticlockwise from east, v = 90 degrees further, origin at (E, N), z = LiDAR height. Polygons run anticlockwise seen from above."""
import json, struct, subprocess, sys, pathlib, numpy as np, shapely
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, parse
from pipeline.common.tiles import glb, compress
from pipeline.common.ground import height

WALL, GLASS, METAL, LIT = 0, 1, 2, 3
GLASSC, FRAME, DOOR = (44, 56, 68), (64, 50, 38), (38, 30, 26)

class Model:
    def __init__(self, slug, E, N, angle):
        self.slug, self.E, self.N = slug, E, N; a = np.radians(angle); self.R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        self.src = f'{int(E//1500)*1500}_{int(N//1500)*1500}'; self.tile = f'{int(E//500)*500}_{int(N//500)*500}'
        self.h = height(self.src); self.tris = [[], [], [], []]; self.rng = np.random.default_rng(int(E))

    def ground(self, u, v):
        """Height of the drawn pavement at a local point."""
        e, n = self.R @ (u, v) + (self.E, self.N); return float(self.h([e], [n])[0])+.15

    # ---------- primitives
    def tri(self, a, b, c, col, mat=WALL, out=None):
        p = np.array([a, b, c], float); n = np.cross(p[1]-p[0], p[2]-p[0]); l = np.linalg.norm(n)
        if l < 1e-6: return
        if out is not None and np.dot(n, out) < 0: p, n = p[::-1], -n
        self.tris[mat].append((p, n/l, col))
    def quad(self, a, b, c, d, col, mat=WALL, out=None): self.tri(a, b, c, col, mat, out); self.tri(a, c, d, col, mat, out)
    def cap(self, poly, z, col, mat=WALL, down=False):
        for t in shapely.constrained_delaunay_triangles(shapely.Polygon(poly)).geoms:
            a, b, c = [(*p, z) for p in t.exterior.coords[:3]]; self.tri(a, b, c, col, mat, (0, 0, -1 if down else 1))
    def loft(self, lo, z0, hi, z1, col, mat=WALL, top=None, tmat=None):
        """Sides between two polygons with the same number of corners (roofs, setbacks, walls); z may be one height per corner."""
        z0, z1 = np.broadcast_to(z0, len(lo)), np.broadcast_to(z1, len(lo))
        for i in range(len(lo)):
            j = (i+1) % len(lo); a, b = np.array(lo[i], float), np.array(lo[j], float); d = b-a
            o = (d[1], -d[0], 1e-9)
            if np.linalg.norm(d) < 1e-6: d = np.array(hi[j], float)-hi[i]; o = (d[1], -d[0], 1e-9)
            self.quad((*a, z0[i]), (*b, z0[j]), (*hi[j], z1[j]), (*hi[i], z1[i]), col, mat, o)
        if top is not None: self.cap(hi, z1[0], top, mat if tmat is None else tmat)
    def prism(self, poly, z0, z1, col, mat=WALL, top=None, bottom=False, tmat=None):
        self.loft(poly, z0, poly, z1, col, mat)
        if top is not False: self.cap(poly, z1, top or col, mat if tmat is None else tmat)
        if bottom: self.cap(poly, z0, col, mat, down=True)
    def box(self, u0, u1, v0, v1, z0, z1, col, mat=WALL, **k): self.prism(rect(u0, u1, v0, v1), z0, z1, col, mat, **k)
    def revolve(self, c, profile, col, mat=WALL, seg=16, turn=0., sq=(1, 1)):
        """profile: [(radius, z), ...] from bottom to top around the upright axis at c = (u, v); a 4th element per point may give colour and material of the band below it."""
        t = np.arange(seg+1)*2*np.pi/seg+turn
        ring = lambda r, z: np.c_[c[0]+r*sq[0]*np.cos(t), c[1]+r*sq[1]*np.sin(t), np.full(seg+1, z)]
        for p0, p1 in zip(profile, profile[1:]):
            co, m = (p1[2], p1[3]) if len(p1) > 2 else (col, mat); a, b = ring(*p0[:2]), ring(*p1[:2])
            for i in range(seg):
                mid = (a[i, :2]+a[i+1, :2]+b[i, :2]+b[i+1, :2])/4-c; o = (*(mid*(p1[1]-p0[1])/(abs(mid).max()+1e-9)), (p0[0]-p1[0]))
                if abs(p1[1]-p0[1]) < 1e-6: o = (0, 0, 1 if p1[0] < p0[0] else -1)
                self.quad(a[i], a[i+1], b[i+1], b[i], co, m, o)

    # ---------- things standing on a wall
    def side(self, p0, p1): return Side(self, p0, p1)

    # ---------- write
    def write(self, name, size, replaces):
        te, tn = parse(self.tile)
        def world(p, off=True):
            en = p[..., :2] @ self.R.T + ([self.E-te, self.N-tn] if off else 0); return np.stack([en[..., 0], p[..., 2], -en[..., 1]], -1)
        lin = lambda c: np.round(255*(((np.array(c)/255+.055)/1.055)**2.4)).astype('u1')
        prims = []; names = ['masonry', 'glass', 'copper', 'lit']
        for m, parts in enumerate(self.tris):
            if not parts: continue
            P = world(np.array([p for p, _, _ in parts])).reshape(-1, 3).astype('f4')
            Nn = np.repeat(np.round(world(np.array([n for _, n, _ in parts]), False)*127).astype('i1'), 3, 0)
            Cl = np.repeat(np.array([[*lin(c), 255] for _, _, c in parts], 'u1'), 3, 0)
            _, first, inv = np.unique(np.c_[P, Nn, Cl], axis=0, return_index=True, return_inverse=True)
            prims.append({'POSITION': P[first], 'NORMAL': Nn[first], 'COLOR_0': Cl[first], 'indices': inv.ravel().astype('u2' if len(first) < 65535 else 'u4'), 'material': m})
        work = ROOT/'data/work/L3/glb'/self.slug; path = work/f'{self.slug}.glb'
        glb(path, prims, self.tile, names)
        np.save(ROOT/f'data/work/L3/{self.slug}_tris.npy', np.array([p for parts in self.tris for p, _, _ in parts]))
        compress(work)
        b = path.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])
        for mat, (rough, metal) in zip(j['materials'], [(.92, 0), (.12, .35), (.55, .25), (.6, 0)]):
            mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
            if mat['name'] == 'lit': mat['emissiveFactor'] = [.3, .2, .09]   # low: by day these read as drawn blinds, at night as lit rooms
        js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
        out = OUT/f'landmarks/{self.slug}.glb'; out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)
        (ROOT/f'landmarks/{self.slug}/landmark.json').write_text(json.dumps({'name': name, 'e': round(self.E), 'n': round(self.N), 'size': size, 'replaces': replaces})+'\n')
        P = np.load(ROOT/f'data/work/L3/{self.slug}_tris.npy')
        print(self.slug, sum(len(p['indices']) for p in prims)//3, 'triangles,', round(out.stat().st_size/1024), 'KB, top', round(float(P[..., 2].max()), 1))
        subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], cwd=ROOT, check=True)

def rect(u0, u1, v0, v1): return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
def inset(poly, d):
    """Mitred offset of a convex or right-angled polygon, inwards by d (negative = outwards), same corner count."""
    p = np.array(poly, float); out = []
    for i in range(len(p)):
        a, b, c = p[i-1], p[i], p[(i+1) % len(p)]
        n1 = np.array([-(b-a)[1], (b-a)[0]])/np.linalg.norm(b-a); n2 = np.array([-(c-b)[1], (c-b)[0]])/np.linalg.norm(c-b)
        out.append(tuple(b+d*(n1+n2)/(1+n1@n2)))
    return out

class Side:
    """One wall from p0 to p1 (anticlockwise footprint, so outward is to the right). t = metres along, o = metres outwards, z = height."""
    def __init__(self, m, p0, p1):
        self.m = m; self.p0 = np.array(p0, float); d = np.array(p1, float)-p0; self.L = float(np.linalg.norm(d)); self.d = d/self.L; self.n = np.array([self.d[1], -self.d[0]])
    def at(self, t, o, z): return (*(self.p0+self.d*t+self.n*o), z)
    def ground(self, t, o=.3): p = self.at(t, o, 0); return self.m.ground(p[0], p[1])
    def panel(self, t0, t1, z0, z1, col, o=0., mat=WALL): self.m.quad(self.at(t0, o, z0), self.at(t1, o, z0), self.at(t1, o, z1), self.at(t0, o, z1), col, mat, (*self.n, 0))
    def block(self, t0, t1, z0, z1, o1, col, o0=0., mat=WALL, faces='flrtb'):
        """A box standing out from the wall between o0 and o1: front, left, right, top, bottom."""
        A = self.at; n = (*self.n, 0); d = (*self.d, 0)
        if 'f' in faces: self.panel(t0, t1, z0, z1, col, o1, mat)
        for f, t, s in (('l', t0, -1), ('r', t1, 1)):
            if f in faces: self.m.quad(A(t, o0, z0), A(t, o1, z0), A(t, o1, z1), A(t, o0, z1), col, mat, np.multiply(d, s))
        for f, z, s in (('t', z1, 1), ('b', z0, -1)):
            if f in faces: self.m.quad(A(t0, o0, z), A(t1, o0, z), A(t1, o1, z), A(t0, o1, z), col, mat, (0, 0, s))
    def band(self, z0, z1, out, col, t0=None, t1=None, faces='ftb'):
        """Cornice or string course standing `out` m proud, mitred onto the next wall of a right-angled corner."""
        self.block(-out if t0 is None else t0, self.L+out if t1 is None else t1, z0, z1, out, col, o0=-.05, faces=faces)
    def lit(self, t0, t1, z0, z1, o, share):
        if self.m.rng.random() < share: self.panel(t0, t1, z0, z1, self.m.rng.choice([(235, 200, 140), (222, 208, 176), (200, 170, 120)]).tolist(), o, LIT)

    def windows(self, rows, bays, col, t0=0., t1=None, z0=None, z1=None, pier=1., end=None, depth=.35, span=None, skip0=False, mullion=None, lit=.22, sill=None, pierc=None, glass=GLASSC):
        """A wall with window openings: glass `depth` m back, piers at the bay lines in the wall's face, a spandrel between the rows 4 cm behind them.
        rows: [(sill_z, head_z), ...] bottom to top; z0, z1: foot and top of the wall; end: width of the two outer piers."""
        t1 = self.L if t1 is None else t1; end = pier if end is None else end; span = span or col; w = (t1-t0-2*end+pier)/bays
        z0 = rows[0][0]-1 if z0 is None else z0; z1 = rows[-1][1]+1 if z1 is None else z1
        self.panel(t0, t1, z0, z1, glass, -depth, GLASS)
        P = [(t0, t0+end)]+[(t0+end-pier+i*w, t0+end+i*w) for i in range(1, bays)]+[(t1-end, t1)]
        for i, (a, b) in list(enumerate(P))[1 if skip0 else 0:]: self.block(a, b, z0, z1, 0, pierc or col, o0=-depth, faces='f'+('l' if i else '')+('r' if i < bays else ''))
        edges = [z0]+[z for r in rows for z in r]+[z1]
        for k, (a, b) in enumerate(zip(edges[::2], edges[1::2])):
            if b-a > .01: self.block(t0+.02, t1-.02, a, b, -.05, col if k in (0, len(rows)) else span, o0=-depth, faces='f'+('b' if k else '')+('t' if k < len(rows) else ''))
        for i in range(bays):
            a, b = P[i][1], P[i+1][0]
            for r0, r1 in rows:
                if mullion: self.block((a+b)/2-.07, (a+b)/2+.07, r0, r1, -depth+.14, mullion, o0=-depth, faces='flr')
                self.lit(a+.02, b-.02, r0+.02, r1-.02, -depth+.015, lit)
                if sill: self.block(a, b, r0-.18, r0, .1, sill, o0=-.05, faces='ftb')

    def arc(self, tc, r, zs, n=10, rise=None): a = np.linspace(np.pi, 0, n+1); return [(tc+r*np.cos(x), zs+(rise or r)*np.sin(x)) for x in a]
    def arch_fill(self, tc, r, zs, ztop, col, o=0., n=10, rise=None):
        """The wall above a round-headed opening, up to ztop, over t = tc-r .. tc+r."""
        p = self.arc(tc, r, zs, n, rise)
        for (a, za), (b, zb) in zip(p, p[1:]): self.m.quad(self.at(a, o, za), self.at(b, o, zb), self.at(b, o, ztop), self.at(a, o, ztop), col, WALL, (*self.n, 0))
    def reveal(self, tc, r, zf, zs, o0, o1, col, n=10, rise=None):
        """The inside faces of a round-headed opening between depths o0 (front) and o1 (back)."""
        p = [(tc-r, zf)]+self.arc(tc, r, zs, n, rise)+[(tc+r, zf)]
        for (a, za), (b, zb) in zip(p, p[1:]):
            inward = (*(self.d*(tc-(a+b)/2)), zs-(za+zb)/2)
            self.m.quad(self.at(a, o0, za), self.at(b, o0, zb), self.at(b, o1, zb), self.at(a, o1, za), col, WALL, inward)
    def ring(self, tc, r, zs, w, o, col, n=10, rise=None):
        """An archivolt: a band w wide around an arch head, standing o proud."""
        p, q = self.arc(tc, r, zs, n, rise), self.arc(tc, r+w, zs, n, None if rise is None else rise+w)
        for i in range(n):
            self.m.quad(self.at(p[i][0], o, p[i][1]), self.at(p[i+1][0], o, p[i+1][1]), self.at(q[i+1][0], o, q[i+1][1]), self.at(q[i][0], o, q[i][1]), col, WALL, (*self.n, 0))
            for s, e in ((p, -1), (q, 1)):
                mid = (s[i][0]+s[i+1][0])/2-tc, (s[i][1]+s[i+1][1])/2-zs
                self.m.quad(self.at(s[i][0], -.02, s[i][1]), self.at(s[i+1][0], -.02, s[i+1][1]), self.at(s[i+1][0], o, s[i+1][1]), self.at(s[i][0], o, s[i][1]), col, WALL, (*(self.d*mid[0]*e), mid[1]*e))
    def arched_glass(self, tc, r, zf, zs, o, share=.25, col=GLASSC, n=8, bars=None, rise=None):
        """A round-headed pane at depth o, with optional mullions."""
        lit = self.m.rng.random() < share; c, mat = ((232, 200, 145), LIT) if lit else (col, GLASS)
        self.panel(tc-r, tc+r, zf, zs, c, o, mat)
        p = self.arc(tc, r, zs, n, rise)
        for (a, za), (b, zb) in zip(p, p[1:]): self.m.tri(self.at(tc, o, zs), self.at(a, o, za), self.at(b, o, zb), c, mat, (*self.n, 0))
        if bars:
            self.block(tc-.06, tc+.06, zf, zs+(rise or r)-.03, o+.08, bars, o0=o, faces='flr'); self.block(tc-r, tc+r, zs-.07, zs+.07, o+.1, bars, o0=o, faces='ftb')
    def door(self, tc, w, zf, h, o, frame=FRAME, leaf=DOOR, glaze=True):
        """A pair of doors w wide on the floor zf, standing just proud of depth o."""
        self.block(tc-w/2-.15, tc+w/2+.15, zf-.3, zf+h+.15, o+.08, frame, o0=o, faces='flrt')
        for s in (-1, 1):
            a, b = sorted((tc+s*.05, tc+s*(w/2-.04))); self.panel(a, b, zf, zf+h, leaf, o+.095)
            if glaze: self.panel(a+.16, b-.16, zf+.9, zf+h-.25, (78, 92, 102), o+.11, GLASS)
            self.block(tc+s*.2-.03, tc+s*.2+.03, zf+.95, zf+1.35, o+.16, (196, 164, 92), o0=o+.1, mat=METAL, faces='flrt')

    def arcade(self, t0, t1, n, r, zs, ztop, col, zfoot=None, depth=.45, share=.3, doors=(), bars=FRAME, rise=None, ring=None, zfloor=None, pane=GLASSC):
        """A storey of round-headed openings (spring line zs) in a wall from the pavement up to ztop. doors: which openings get a door."""
        w = (t1-t0)/n
        for i in range(n):
            tc = t0+w*(i+.5); g = self.ground(tc); zf = g if i in doors else g+.55 if zfloor is None else zfloor
            foot = min(self.ground(t0+w*i), self.ground(t0+w*(i+1)), g)-1. if zfoot is None else zfoot
            for a, b in ((t0+w*i, tc-r), (tc+r, t0+w*(i+1))):
                if b-a > .01: self.panel(a, b, foot, ztop, col)
            self.arch_fill(tc, r, zs, ztop, col, rise=rise, n=8)
            self.reveal(tc, r, zf, zs, 0, -depth, col, rise=rise, n=8)
            if zf > foot: self.panel(tc-r, tc+r, foot, zf, col, -.08); self.m.quad(self.at(tc-r, -depth, zf), self.at(tc+r, -depth, zf), self.at(tc+r, 0, zf), self.at(tc-r, 0, zf), col, WALL, (0, 0, 1))
            self.arched_glass(tc, r, zf, zs, -depth, share, pane, bars=None if i in doors else bars, rise=rise)
            if i in doors: self.door(tc, min(2*r-.5, 2.6), g, min(3.1, zs-g-.1), -depth)
            if ring: self.ring(tc, r, zs, ring[0], .14, ring[1], n=8, rise=rise)

    def gablet(self, tc, w, z0, z1, apex, o, depth, col, roof, window=True, lit=.2):
        """A stone dormer or gable: front at o, z0 to eaves z1, gable to apex, its copper roof running `depth` back."""
        a, b, A = tc-w/2, tc+w/2, self.at; n = (*self.n, 0)
        self.panel(a, b, z0, z1, col, o); self.m.tri(A(a, o, z1), A(b, o, z1), A(tc, o, apex), col, WALL, n)
        for t, s in ((a, -1), (b, 1)):
            self.m.quad(A(t, o-depth, z0), A(t, o, z0), A(t, o, z1), A(t, o-depth, z1), col, WALL, (*(self.d*s), 0))
            self.m.quad(A(t+s*.2, o+.15, z1-.15), A(tc, o+.15, apex+.2), A(tc, o-depth, apex+.2), A(t+s*.2, o-depth, z1-.15), roof, METAL, (*(self.d*s), .7))
        if window:
            lit_ = self.m.rng.random() < lit
            self.panel(tc-w*.22, tc+w*.22, z0+(z1-z0)*.15, z1-.1, (232, 200, 145) if lit_ else GLASSC, o+.05, LIT if lit_ else GLASS)
