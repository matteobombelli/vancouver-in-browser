"""Shared by the L6 landmarks: landmarks/kit.py's Mesh plus local frames, boxes, window walls, revolved shapes, block letters and landmark.json.
A frame (e, n, angle) has u `angle` degrees anticlockwise from east and v 90 degrees further; heights are LiDAR heights."""
import json, pathlib, sys, numpy as np, shapely, geopandas as gpd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT/'landmarks')); sys.path.insert(0, str(ROOT))
from kit import Mesh
from pipeline.common.ground import height
from pipeline.common.grid import WORK, parse

UP = (0, 0, 1)

class Frame:
    def __init__(f, e, n, angle=0.):
        a = np.radians(angle); f.o = np.array([e, n, 0.]); f.u = np.array([np.cos(a), np.sin(a), 0.]); f.v = np.array([-np.sin(a), np.cos(a), 0.])
    def __call__(f, u, v, z=0.): return f.o+f.u*u+f.v*v+(0, 0, z)
    def d(f, u, v, z=0.): return f.u*u+f.v*v+(0, 0, z)
    def rect(f, u0, u1, v0, v1): return [f(u, v)[:2] for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]

class Build(Mesh):
    def __init__(s, e, n, *materials):
        super().__init__(*materials); s.e, s.n = e, n; s.rng = np.random.default_rng(int(e)+int(n))
        s.src = f'{int(e//1500)*1500}_{int(n//1500)*1500}'; s.h = height(s.src)
    def gz(s, p): return float(s.h([p[0]], [p[1]])[0])
    def loft(s, lo, z0, hi, z1, col, m=0, top=None, tm=None):
        """Sides between two anticlockwise rings of map (e, n) corners; top: colour of the lid."""
        for i in range(len(lo)):
            j = (i+1) % len(lo); d = np.subtract(lo[j], lo[i]); d = d if np.linalg.norm(d) > 1e-6 else np.subtract(hi[j], hi[i])
            s.quad((*lo[i], z0), (*lo[j], z0), (*hi[j], z1), (*hi[i], z1), col, m, (d[1], -d[0], 1e-9))
        if top is not None: s.cap(shapely.Polygon(hi), z1, top, m if tm is None else tm)
    def prism(s, ring, z0, z1, col, m=0, top=True, tm=None): s.loft(ring, z0, ring, z1, col, m, (col if top is True else top) if top is not False else None, tm)
    def box(s, f, u0, u1, v0, v1, z0, z1, col, m=0, top=True, tm=None): s.prism(f.rect(u0, u1, v0, v1), z0, z1, col, m, top, tm)
    def revolve(s, c, profile, col, m=0, seg=24, turn=0., sq=(1, 1)):
        """profile [(radius, z), ...] bottom to top round the upright axis at map point c; a point may carry (colour, material) of the band below it."""
        t = np.arange(seg+1)*2*np.pi/seg+turn
        ring = lambda r, z: np.c_[c[0]+r*sq[0]*np.cos(t), c[1]+r*sq[1]*np.sin(t), np.full(seg+1, z)]
        for p0, p1 in zip(profile, profile[1:]):
            co, mm = (p1[2], p1[3]) if len(p1) > 2 else (col, m); a, b = ring(*p0[:2]), ring(*p1[:2])
            for i in range(seg):
                q = t[i]+np.pi/seg; dz, dr = p1[1]-p0[1], p0[0]-p1[0]
                out = (np.cos(q)*dz, np.sin(q)*dz, dr) if abs(dz) > 1e-6 else (0, 0, 1 if dr > 0 else -1)
                s.quad(a[i], a[i+1], b[i+1], b[i], co, mm, out)
    def wall(s, a, b, z0, z1, bays, rows, col, glass, pier=1., end=None, depth=.35, lit=.2, litm='lit', gm='glass', m=0, mull=None, span=None):
        """One wall from a to b (anticlockwise footprint): glass `depth` back, piers between `bays` openings, spandrels between rows [(sill, head), ...]."""
        a, b = np.array([*a[:2], 0.]), np.array([*b[:2], 0.]); L = np.linalg.norm(b-a); d = (b-a)/L; n = np.array([d[1], -d[0], 0.])
        at = lambda t, o, z: a+d*t+n*o+(0, 0, z)
        def panel(t0, t1, za, zb, c, o, mm): s.quad(at(t0, o, za), at(t1, o, za), at(t1, o, zb), at(t0, o, zb), c, mm, n)
        def side(t, za, zb, sgn, c): s.quad(at(t, -depth, za), at(t, 0, za), at(t, 0, zb), at(t, -depth, zb), c, m, d*sgn)
        end = pier if end is None else end; w = (L-2*end+pier)/bays; rows = [r for r in rows if r[0] >= z0 and r[1] <= z1]
        if not rows or w <= pier: panel(0, L, z0, z1, col, 0, m); return
        panel(0, L, z0, z1, glass, -depth, gm)
        P = [(0, end)]+[(end-pier+i*w, end+i*w) for i in range(1, bays)]+[(L-end, L)]
        for i, (t0, t1) in enumerate(P):
            panel(t0, t1, z0, z1, col, 0, m)
            if i: side(t0, z0, z1, -1, col)
            if i < bays: side(t1, z0, z1, 1, col)
        edges = [z0]+[z for r in rows for z in r]+[z1]
        for k, (za, zb) in enumerate(zip(edges[::2], edges[1::2])):
            if zb-za < .02: continue
            panel(0, L, za, zb, col if k in (0, len(rows)) or span is None else span, -.06, m)
            if k < len(rows): s.quad(at(0, -depth, zb), at(L, -depth, zb), at(L, -.06, zb), at(0, -.06, zb), col, m, UP)
        for i in range(bays):
            t0, t1 = P[i][1], P[i+1][0]
            for r0, r1 in rows:
                if mull: panel((t0+t1)/2-.08, (t0+t1)/2+.08, r0, r1, mull, -depth+.07, m)
                if s.rng.random() < lit: panel(t0, t1, r0, r1, [(235, 200, 140), (222, 208, 176), (200, 170, 120)][s.rng.integers(3)], -depth+.03, litm)
    def walls(s, ring, z0, z1, rows, col, glass, bay=3.5, roof=None, **k):
        """wall() round a whole footprint, one bay about every `bay` metres; roof: lid colour."""
        for a, b in zip(ring, list(ring[1:])+[ring[0]]):
            L = np.linalg.norm(np.subtract(b, a))
            s.wall(a, b, z0, z1, max(1, round(L/bay)), rows if L > 2.2 else [], col, glass, **k)
        if roof is not None: s.cap(shapely.Polygon(ring), z1, roof, k.get('m', 0))
    def text(s, origin, right, string, h, col, m=0, depth=0., up=UP):
        """Block capitals h tall, centred on `origin` (bottom centre), running towards `right`; each dot of a 5x7 font, joined into bars."""
        right = np.asarray(right, float)/np.linalg.norm(right); up = np.asarray(up, float)/np.linalg.norm(up); n = np.cross(right, up); px = h/7
        W = len(string)*6-1; o = np.asarray(origin, float)-right*W*px/2+n*depth
        for k, ch in enumerate(string):
            for row, bits in enumerate(FONT.get(ch, [0]*7)):
                c = 0
                while c < 5:
                    if not bits >> (4-c) & 1: c += 1; continue
                    c1 = c
                    while c1 < 5 and bits >> (4-c1) & 1: c1 += 1
                    x0, x1, y0, y1 = (k*6+c)*px, (k*6+c1)*px, (6-row)*px, (7-row)*px
                    s.quad(o+right*x0+up*y0, o+right*x1+up*y0, o+right*x1+up*y1, o+right*x0+up*y1, col, m, n); c = c1
    def save(s, slug, name, size, replaces, **extra):
        (ROOT/f'landmarks/{slug}/landmark.json').write_text(json.dumps({'name': name, 'e': round(s.e), 'n': round(s.n), 'size': size, 'replaces': replaces, **extra})+'\n')
        P = np.array([t[:3] for T in s.T for t in T]); print(slug, 'height', round(float(P[..., 2].min()), 1), 'to', round(float(P[..., 2].max()), 1))
        s.write(slug, f'{int(s.e//500)*500}_{int(s.n//500)*500}')

FONT = {k: [int(r, 2) for r in v.split()] for k, v in {
    'A': '01110 10001 10001 11111 10001 10001 10001', 'B': '11110 10001 10001 11110 10001 10001 11110', 'C': '01111 10000 10000 10000 10000 10000 01111',
    'D': '11110 10001 10001 10001 10001 10001 11110', 'E': '11111 10000 10000 11110 10000 10000 11111', 'G': '01111 10000 10000 10111 10001 10001 01111',
    'I': '11111 00100 00100 00100 00100 00100 11111', 'K': '10001 10010 10100 11000 10100 10010 10001', 'L': '10000 10000 10000 10000 10000 10000 11111',
    'M': '10001 11011 10101 10101 10001 10001 10001', 'N': '10001 11001 10101 10101 10011 10001 10001', 'P': '11110 10001 10001 11110 10000 10000 10000',
    'R': '11110 10001 10001 11110 10100 10010 10001', 'S': '01111 10000 10000 01110 00001 00001 11110', 'T': '11111 00100 00100 00100 00100 00100 00100',
    'U': '10001 10001 10001 10001 10001 10001 01110', 'V': '10001 10001 10001 10001 10001 01010 00100', 'O': '01110 10001 10001 10001 10001 10001 01110'}.items()}

def outline(*ids):
    """Mapped outlines by id prefix (buildings, then parts): full ids and shapes."""
    out = []
    for t in ('buildings', 'building_parts'):
        g = gpd.read_parquet(WORK/'vec'/f'osm_{t}.parquet', columns=['id', 'geometry'])
        out += [(r.id, r.geometry) for r in g[g.id.str.startswith(tuple(ids))].itertuples()]
    return out
