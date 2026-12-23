"""Small mesh kit shared by olympic-cauldron, bc-place, science-world and rogers-arena.
Everything is modelled in map coordinates: (east, north, height) metres. write() turns it into the viewer's GLB."""
import json, pathlib, shutil, struct, subprocess, sys, numpy as np, shapely
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, parse
from pipeline.common import tiles

class Mesh:
    def __init__(s, *materials):
        """materials: (name, roughness, metalness, emissive rgb or None)"""
        s.mat = materials; s.name = [m[0] for m in materials]; s.T = [[] for _ in materials]
    def tri(s, a, b, c, col, m=0, out=None):
        """out: a direction the face must look towards; without it, counter-clockwise from outside."""
        a, b, c = (np.asarray(p, float) for p in (a, b, c)); f = np.cross(b-a, c-a); l = np.linalg.norm(f)
        if l < 1e-7: return
        if out is not None and np.dot(f, out) < 0: b, c, f = c, b, -f
        s.T[s.name.index(m) if isinstance(m, str) else m].append((a, b, c, f/l, col))
    def quad(s, a, b, c, d, col, m=0, out=None): s.tri(a, b, c, col, m, out); s.tri(a, c, d, col, m, out)
    def tube(s, a, b, r0, r1, col, m=0, sides=4, cap=False):
        a, b = np.asarray(a, float), np.asarray(b, float); w = b-a; l = np.linalg.norm(w)
        if l < 1e-3: return
        w /= l; x = np.cross(w, (0, 0, 1) if abs(w[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x)
        D = [np.cos(q)*x+np.sin(q)*y for q in (np.arange(sides)+.5)*2*np.pi/sides]
        for p, q in zip(D, D[1:]+D[:1]):
            o = p+q; s.quad(a+p*r0, a+q*r0, b+q*r1, b+p*r1, col, m, o)
            if cap: s.tri(b, b+p*r1, b+q*r1, col, m, w)
    def cap(s, poly, h, col, m=0):
        for p in shapely.get_parts(poly):
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)):
                s.tri(*[(x, y, h) for x, y in t.exterior.coords[:3]], col, m, (0, 0, 1))
    def write(s, slug, tile):
        e0, n0 = parse(tile); lin = lambda c: np.round(255*(np.asarray(c)/255.)**2.2)
        prims, names, mats = [], [], []
        for (name, rough, metal, emit), T in zip(s.mat, s.T):
            if not T: continue
            P = np.array([t[:3] for t in T]).reshape(-1, 3); P = np.c_[P[:, 0]-e0, P[:, 2], n0-P[:, 1]]
            Nn = np.concatenate([np.broadcast_to(t[3], (3, 3)) for t in T]); Nn = np.c_[Nn[:, 0], Nn[:, 2], -Nn[:, 1]]
            Cl = lin(np.concatenate([np.broadcast_to(t[4], (3, 3)) for t in T]))     # one normal and colour a triangle, or one a corner for a smooth skin
            u, I = np.unique(np.c_[P.round(3), np.round(Nn*127), Cl], axis=0, return_inverse=True)
            prims.append({'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': np.c_[u[:, 6:], np.full(len(u), 255)].astype('u1'),
                          'indices': I.ravel().astype('u4' if len(u) > 65535 else 'u2'), 'material': len(names)})
            names.append(name); mats.append((rough, metal, emit))
        tmp = ROOT/'data/work/L1/glb'/slug; shutil.rmtree(tmp, ignore_errors=True)
        tiles.glb(tmp/f'{slug}.glb', prims, tile, names); tiles.compress(tmp)
        b = (tmp/f'{slug}.glb').read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])     # glb() has no roughness or emission
        for mat, (rough, metal, emit) in zip(j['materials'], mats):
            mat['pbrMetallicRoughness'] = {'roughnessFactor': rough, 'metallicFactor': metal}
            if emit: mat['emissiveFactor'] = list(emit)
        js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
        out = OUT/'landmarks'/f'{slug}.glb'; out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)
        shutil.rmtree(tmp)
        print(slug, sum(len(p['indices']) for p in prims)//3, 'triangles,', round(out.stat().st_size/1024), 'KB')
        subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], check=True, cwd=ROOT)

# ---- for the landmarks of UBC and North Vancouver (K1): shapes read straight from the scan, glass walls, railings
import functools
@functools.lru_cache(9)
def _height(src): from pipeline.common.ground import height; return height(src)
def ground(e, n):
    """The ground as drawn at a map point, in whatever tile it lies."""
    return float(_height(f'{int(e//1500)*1500}_{int(n//1500)*1500}')([e], [n])[0])
def local(o, head):
    """-> (to, back) between map metres and (v, u): u along `head` degrees (0 = north, clockwise), v to its right."""
    h = np.radians(head); u = np.array([np.sin(h), np.cos(h)]); v = np.array([u[1], -u[0]]); o = np.asarray(o, float)
    return (lambda p: np.stack([(np.asarray(p, float)-o)@v, (np.asarray(p, float)-o)@u], -1)), (lambda q: o+np.asarray(q, float)[..., :1]*v+np.asarray(q, float)[..., 1:2]*u)
def terraces(poly, head, step=.45, least=9., res=.5, flat=None):
    """The roofs of a building as the scan has them: [(map polygon, height)], flat pieces that together fill `poly`, edges along `head` and across it.
    step: a jump in height that parts two pieces; least: smaller ones (m2) join a neighbour."""
    from scipy import ndimage as nd
    from pipeline.common.scan import read
    c = poly.centroid.coords[0]; to, back = local(c, head); P = shapely.transform(poly, to); b = P.bounds; W, H = int((b[2]-b[0])/res)+1, int((b[3]-b[1])/res)+1
    p = read(poly.buffer(2).bounds); q = to(np.c_[p.x, p.y]); i, j = np.floor((q[:, 1]-b[1])/res).astype(int), np.floor((q[:, 0]-b[0])/res).astype(int); k = (i >= 0) & (j >= 0) & (i < H) & (j < W)
    z = np.full((H, W), -99.); np.maximum.at(z, (i[k], j[k]), p.z[k]); hole = z < -50; z = z[tuple(nd.distance_transform_edt(hole, return_distances=False, return_indices=True))]; z = nd.median_filter(z, 5)
    X, Y = np.meshgrid(b[0]+(np.arange(W)+.5)*res, b[1]+(np.arange(H)+.5)*res); shapely.prepare(P); inside = shapely.contains_xy(P, X, Y)
    lab = np.zeros((H, W), int); n = 0; left = inside.copy()
    for lo in np.sort(np.unique(np.round(z[inside]/step)))[::-1]*step:                       # from the top down, one height at a time
        s, m = nd.label(left & (abs(z-lo) <= step*.75))
        for a in range(1, m+1):
            t = s == a
            if t.sum()*res*res >= least: n += 1; lab[t] = n; left &= ~t
    if not n: return [(poly, float(np.median(z[inside])))]
    lab = lab[tuple(nd.distance_transform_edt(lab == 0, return_distances=False, return_indices=True))]
    for _ in range(3): lab = np.where(nd.generic_filter(lab, lambda w: np.bincount(w.astype(int)).argmax() != w[4], 3), nd.generic_filter(lab, lambda w: np.bincount(w.astype(int)).argmax(), 5), lab)
    out = []; clip = P.buffer(0)
    for a in range(1, n+1):
        t = (lab == a) & inside
        if t.sum()*res*res < least*.5: continue
        full = nd.binary_dilation(t, iterations=2) & (lab == a); rows = []                     # beyond the outline too, so that the cut follows the outline itself
        for r in range(H):
            e = np.flatnonzero(np.diff(np.r_[0, full[r].astype(int), 0])); rows += [shapely.box(b[0]+x0*res, b[1]+r*res, b[0]+x1*res, b[1]+(r+1)*res) for x0, x1 in zip(e[::2], e[1::2])]
        g = shapely.union_all(rows).simplify(res*1.3, preserve_topology=True).intersection(clip)
        for q in shapely.get_parts(g):
            if q.geom_type == 'Polygon' and q.area > least*.4: out.append((shapely.transform(q, back), float(np.median(z[t]))))
    return out
def walls(roofs, least=.4, shift=.7):
    """The walls between terraces and down to the ground: (a, unit along, outward normal, length, foot, top, True if it stands on the ground), corners anticlockwise."""
    T = shapely.STRtree([r[0] for r in roofs]); out = []
    for poly, z in roofs:
        for q in shapely.get_parts(poly):
            q = shapely.geometry.polygon.orient(q.simplify(.15))
            for ring in (q.exterior, *q.interiors):
                C = np.array(ring.coords)
                for a, b in zip(C[:-1], C[1:]):
                    d = b-a; L = np.hypot(*d)
                    if L < .3: continue
                    d /= L; n = np.array([d[1], -d[0]]); cuts = [0.]; seen = []
                    for t in np.arange(.5, max(L, .9), 1.):
                        x = a+d*min(t, L*.98)+n*shift; k = T.query(shapely.Point(x), predicate='intersects'); seen.append(max((roofs[i][1] for i in k), default=None))
                    s = 0
                    for t in range(1, len(seen)+1):
                        if t < len(seen) and seen[t] == seen[s]: continue
                        l0, l1 = L*s/len(seen), L*t/len(seen); f = seen[s]; p = a+d*l0; s = t
                        if f is not None and f > z-least: continue
                        foot = f if f is not None else min(ground(*(p+n)), ground(*(p+d*(l1-l0)+n)))-.6
                        out.append((p, d, n, l1-l0, foot, z, f is None))
    return out
def curtain(m, a, d, n, t0, t1, z0, z1, glass, bar, bay=1.5, rows=(), wide=.07, deep=.14, mat='glass', bmat='metal', out=.05, posts=True):
    """A glass wall on an edge (a, d, n), t0 to t1 metres along it, with uprights every `bay` and cross bars at the heights `rows`."""
    A = lambda t, o, z: (*(a+d*t+n*o), z); N = (*n, 0); m.quad(A(t0, out, z0), A(t1, out, z0), A(t1, out, z1), A(t0, out, z1), glass, mat, N); k = max(1, int(round((t1-t0)/bay))); o = out+deep
    for t in np.linspace(t0+wide/2, t1-wide/2, k+1) if posts else ():
        m.quad(A(t-wide/2, o, z0), A(t+wide/2, o, z0), A(t+wide/2, o, z1), A(t-wide/2, o, z1), bar, bmat, N)
        for s in (-1, 1): m.quad(A(t+s*wide/2, out, z0), A(t+s*wide/2, o, z0), A(t+s*wide/2, o, z1), A(t+s*wide/2, out, z1), bar, bmat, (*(d*s), 0))
    for z in rows:
        if z0-.01 <= z <= z1+.01:
            m.quad(A(t0, o, z-wide/2), A(t1, o, z-wide/2), A(t1, o, z+wide/2), A(t0, o, z+wide/2), bar, bmat, N); m.quad(A(t0, out, z+wide/2), A(t1, out, z+wide/2), A(t1, o, z+wide/2), A(t0, o, z+wide/2), bar, bmat, (0, 0, 1))
def rail(m, pts, col, mat='metal', high=1.07, step=1.6, bars=3, r=.025):
    """A railing along (e, n, floor height) points: posts, a hand rail and `bars` lines below it."""
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b-a)
        if L < .2: continue
        for h, q in [(high, r*1.5)]+[(high*(i+1)/(bars+1), r*.6) for i in range(bars)]: m.tube(a+(0, 0, h), b+(0, 0, h), q, q, col, mat, 3 if q < r else 4)
        for t in np.linspace(0, 1, max(1, round(L/step))+1): p = a+(b-a)*t; m.tube(p, p+(0, 0, high), r, r, col, mat, 4)
def parapet(m, poly, z, high, wide, col, mat=0, top=None):
    """A low wall round a flat roof, `wide` metres thick, inside the outline."""
    for q in shapely.get_parts(poly):
        q = shapely.geometry.polygon.orient(q.simplify(.1)); inner = q.buffer(-wide, join_style='mitre')
        for g, s in [(q, 1)]+[(i, -1) for i in shapely.get_parts(inner) if i.geom_type == 'Polygon' and not i.is_empty]:
            for ring in (g.exterior, *g.interiors):
                C = np.array(ring.coords)
                for a, b in zip(C[:-1], C[1:]): e = b-a; m.quad((*a, z), (*b, z), (*b, z+high), (*a, z+high), col, mat, (e[1]*s, -e[0]*s, 0))
        m.cap(q.difference(inner), z+high, top or col, mat)
def outlines(*prefix):
    """{id: map polygon} of mapped buildings and parts whose ids start so."""
    import geopandas as gpd; out = {}
    for t in ('buildings', 'building_parts'):
        g = gpd.read_parquet(ROOT/f'data/work/vec/osm_{t}.parquet', columns=['id', 'geometry']); k = g.id.str.startswith(tuple(prefix)); out |= dict(zip(g.id[k], shapely.force_2d(g.geometry[k].values)))
    return out
def card(slug, name, e, n, size, replaces=(), **more):          # in one move: other landmarks are built beside this one and read all the cards
    f = ROOT/f'landmarks/{slug}/landmark.json'; t = f.with_name('.card.tmp'); t.write_text(json.dumps({'name': name, 'e': round(e), 'n': round(n), 'size': size, 'replaces': list(replaces), **more})+'\n'); t.replace(f)
def mapped(*points, least=0, inside=None):
    """{id: map polygon} of the mapped buildings and parts under these map points, or lying at least 60 % inside a polygon."""
    import geopandas as gpd; out = {}; P = [shapely.Point(p) for p in points]
    for t in ('buildings', 'building_parts'):
        g = gpd.read_parquet(ROOT/f'data/work/vec/osm_{t}.parquet', columns=['id', 'geometry']); s = shapely.force_2d(g.geometry.values); k = np.zeros(len(g), bool); T = shapely.STRtree(s)
        for p in P: k[T.query(p, predicate='intersects')] = True
        if inside is not None:
            for i in T.query(inside, predicate='intersects'): q = shapely.make_valid(s[i]); k[i] |= q.intersection(inside).area > .6*q.area
        out |= {i: q for i, q in zip(g.id[k], s[k]) if q.area >= least}
    return out
def top(e, n, r=2.5, share=90, above=3.):
    """Height of what stands at a map point in the scan: a percentile of the points within r metres that are `above` metres over the ground (None where nothing does)."""
    from pipeline.common.scan import read
    p = read((e-r, n-r, e+r, n+r)); z = p.z[(np.hypot(p.x-e, p.y-n) < r) & (p.z > ground(e, n)+above)]; return float(np.percentile(z, share)) if len(z) > 2 else None
def bar(m, p, q, r, col, mat): m.tube(p, q, r, r, col, mat, 4)
def gallery(m, pts, w=3.2, h=2.8, col=(176, 182, 184), roof=(150, 156, 158), mat='sheet', leg=(120, 126, 128), lmat='metal', span=26., open_=False, stands=True):
    """An enclosed conveyor on trestles through map points (e, n[, height of its roof]); heights left out are read from the scan. open_: a truss one can see through."""
    P = [np.array([q[0], q[1], (q[2] if len(q) > 2 else top(q[0], q[1]) or ground(q[0], q[1])+8)-h], float) for q in pts]
    for a, b in zip(P, P[1:]):
        L = np.hypot(*(b-a)[:2]); d = (b-a)[:2]/L; n = np.array([d[1], -d[0]]); A = lambda t, o, z: (*(a[:2]+d*t*L+n*o), a[2]+(b[2]-a[2])*t+z); s = 1/L
        if open_:
            k = max(2, round(L/3.2))
            for o in (-w/2, w/2):
                for z in (0, h): bar(m, A(0, o, z), A(1, o, z), .13, leg, lmat)
                for i in range(k): bar(m, A(i/k, o, 0 if i % 2 else h), A((i+1)/k, o, h if i % 2 else 0), .08, leg, lmat); bar(m, A(i/k, o, 0), A(i/k, o, h), .08, leg, lmat)
            m.quad(A(0, -w/2, .3), A(1, -w/2, .3), A(1, w/2, .3), A(0, w/2, .3), roof, mat, (0, 0, 1)); m.quad(A(0, -w/2, .1), A(1, -w/2, .1), A(1, w/2, .1), A(0, w/2, .1), roof, mat, (0, 0, -1))
        else:
            for o, t in ((-w/2, -1), (w/2, 1)): m.quad(A(0, o, 0), A(1, o, 0), A(1, o, h), A(0, o, h), col, mat, (*(n*t), 0))
            m.quad(A(0, -w/2, h), A(1, -w/2, h), A(1, w/2, h), A(0, w/2, h), roof, mat, (0, 0, 1)); m.quad(A(0, -w/2, 0), A(1, -w/2, 0), A(1, w/2, 0), A(0, w/2, 0), leg, mat, (0, 0, -1))
            for t, q in ((0, -d), (1, d)): m.quad(A(t, -w/2, 0), A(t, w/2, 0), A(t, w/2, h), A(t, -w/2, h), col, mat, (*q, 0))
            for t in np.linspace(0, 1, max(1, round(L/6))+1)[1:-1]:
                for o, u in ((-w/2-.03, -1), (w/2+.03, 1)): m.quad(A(t-.06*s, o, 0), A(t+.06*s, o, 0), A(t+.06*s, o, h), A(t-.06*s, o, h), roof, mat, (*(n*u), 0))
        for t in np.linspace(0, 1, max(1, round(L/span))+1)[1:] if stands else ():
            e, f = A(t, 0, 0)[:2]; g = ground(e, f); z = a[2]+(b[2]-a[2])*t
            if z-g < 2: continue
            for o in (-1, 1): bar(m, (*(np.array((e, f))+n*o*(w/2+.12*(z-g))), g-.5), (*(np.array((e, f))+n*o*w/2), z), .2, leg, lmat)
            for q0, q1 in ((.02, .5), (.5, .97)): X = lambda o, q: (*(np.array((e, f))+n*o*(w/2+.12*(z-g)*(1-q))), g+(z-g)*q); bar(m, X(-1, q0), X(1, q1), .1, leg, lmat); bar(m, X(1, q0), X(-1, q1), .1, leg, lmat)
def silos(m, polys, col=(202, 200, 192), roofcol=(170, 172, 170), mat='cast', rmat='metal', cone=.14, sides=16, band=True):
    """Round bins from their mapped outlines, each as high as the scan has it."""
    out = []
    for q in polys:
        c = q.centroid; r = (q.area/np.pi)**.5; z = top(c.x, c.y, r*.8, 50, 6); g = ground(c.x, c.y)
        if z is None: continue
        T = np.linspace(0, 2*np.pi, sides+1); X = lambda t, k, h: (c.x+r*k*np.cos(t), c.y+r*k*np.sin(t), h); zc = z-cone*r*.5
        for a, b in zip(T, T[1:]):
            w = (np.cos((a+b)/2), np.sin((a+b)/2), 0); m.quad(X(a, 1, g-1), X(b, 1, g-1), X(b, 1, zc), X(a, 1, zc), col, mat, w); m.tri(X(a, 1.02, zc), X(b, 1.02, zc), (c.x, c.y, zc+cone*r), roofcol, rmat, (w[0]*.2, w[1]*.2, 1))
            if band: m.quad(X(a, 1.015, zc-.5), X(b, 1.015, zc-.5), X(b, 1.015, zc), X(a, 1.015, zc), roofcol, rmat, w)
        out.append((c.x, c.y, r, z))
    return out
def footbridge(m, pts, w=1.35, high=1.25, plank=(134, 104, 74), wire=(150, 154, 156), step=1.5, wood='wood', metal='metal', wires=5, cable=.045, hang=.12, mesh=0.):
    """A walkway along (e, n, deck height) points: planks, cross beams, hand-rail cables and wire sides. The points are followed as they are, so give the sag in them. mesh: spacing of the uprights of a wire net along the sides."""
    P = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; T = np.linspace(0, s[-1], max(2, round(s[-1]/step)+1)); Q = np.stack([np.interp(T, s, P[:, i]) for i in range(3)], -1)
    D = np.gradient(Q[:, :2], axis=0); D /= np.hypot(*D.T)[:, None]; N = np.c_[D[:, 1], -D[:, 0]]; at = lambda i, o, z: (*(Q[i, :2]+N[i]*o), Q[i, 2]+z); up = (0, 0, 1)
    for i in range(len(Q)-1):
        k = .9+.2*((i*7) % 5)/4; c = tuple(int(x*k) for x in plank); m.quad(at(i, -w/2, 0), at(i+1, -w/2, 0), at(i+1, w/2, 0), at(i, w/2, 0), c, wood, up); m.quad(at(i, -w/2, -hang), at(i+1, -w/2, -hang), at(i+1, w/2, -hang), at(i, w/2, -hang), tuple(int(x*.7) for x in plank), wood, (0, 0, -1))
        for o in (-1, 1):
            m.quad(at(i, o*w/2, -hang), at(i+1, o*w/2, -hang), at(i+1, o*w/2, 0), at(i, o*w/2, 0), c, wood, (*(N[i]*o), 0)); m.tube(at(i, o*(w/2+.12), high), at(i+1, o*(w/2+.12), high), cable, cable, wire, metal, 4)
            for j in range(wires): h = high*(j+.5)/wires; m.tube(at(i, o*(w/2+.12*h/high), h), at(i+1, o*(w/2+.12*h/high), h), .008, .008, wire, metal, 3)
    for i in range(len(Q)-1 if mesh else 0):
        k = max(1, round(step/mesh))
        for j in range(1, k):
            for o in (-1, 1):
                a, b = (np.array(at(i, o*x, y))*(1-j/k)+np.array(at(i+1, o*x, y))*j/k for x, y in ((w/2, 0), (w/2+.12, high))); d = np.array((*D[i], 0))*.007; [m.quad(a-d, a+d, b+d, b-d, wire, metal, (*(N[i]*q), 0)) for q in (-1, 1)]
    for i in range(len(Q)):
        for o in (-1, 1): m.tube(at(i, o*w/2, -hang-.05), at(i, o*(w/2+.12), high), .02, .02, wire, metal, 3)
        if i % 2 == 0: m.tube(at(i, -w/2-.1, -hang-.05), at(i, w/2+.1, -hang-.05), .05, .05, tuple(int(x*.6) for x in plank), wood, 4)
    return Q
def sag(a, b, drop, n=24):
    """Points of a hanging line from a to b, `drop` metres below the straight line in the middle."""
    t = np.linspace(0, 1, n+1)[:, None]; P = np.asarray(a, float)*(1-t)+np.asarray(b, float)*t; P[:, 2] -= (drop*4*t*(1-t))[:, 0]; return P
def heap(m, box, col, mat, cell=5., low=1.2, high=30., keep=None, seed=1):
    """Loose cargo lying in the open: a skin over the scan points inside `box` (e0, n0, e1, n1), `cell` metres fine; what is under `low` metres is ground, over `high` a machine. keep: only inside this polygon."""
    from pipeline.common.scan import read
    from scipy import ndimage as nd
    e0, n0, e1, n1 = box; p = read(box); W, H = int((e1-e0)/cell)+1, int((n1-n0)/cell)+1; h, g = np.zeros((H, W)), np.zeros((H, W)); rng = np.random.default_rng(seed)
    for i in range(H):
        for j in range(W):
            e, n = e0+j*cell, n0+i*cell; g[i, j] = ground(e, n); q = p.z[(abs(p.x-e) < cell*.55) & (abs(p.y-n) < cell*.55) & (p.z < g[i, j]+high)]-g[i, j]; h[i, j] = max(np.percentile(q, 45), 0) if len(q) > 12 and (keep is None or shapely.contains_xy(keep, e, n)) else 0
    h = nd.gaussian_filter(h, .55); h[0] = h[-1] = 0; h[:, 0] = h[:, -1] = 0; X = lambda i, j: (e0+j*cell, n0+i*cell, g[i, j]+(h[i, j] if h[i, j] > low else -.5))
    for i in range(H-1):
        for j in range(W-1):
            if h[i:i+2, j:j+2].max() <= low: continue
            q = [X(i, j), X(i, j+1), X(i+1, j+1), X(i+1, j)]
            for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])): k = .93+.1*rng.random(); m.tri(*t, tuple(min(255, int(c*k)) for c in col), mat, (0, 0, 1))
def lathe(m, c, prof, col, mat=0, sides=32, a0=0., a1=360.):
    """A smooth round thing about the upright line through map point c: prof = [(radius, height), ...] from the bottom up (outside), or from the top down (inside of a bowl)."""
    P = np.array(prof, float); d = np.diff(P, axis=0); f = np.c_[d[:, 1], -d[:, 0]]; f /= np.maximum(np.hypot(*f.T), 1e-9)[:, None]; k = m.name.index(mat) if isinstance(mat, str) else mat; t = np.radians(np.linspace(a0, a1, sides+1)); D = np.c_[np.cos(t), np.sin(t)]
    at = lambda i, j: np.r_[np.asarray(c)[:2]+D[j]*P[i, 0], P[i, 1]]; no = lambda i, j: np.r_[D[j]*f[i, 0], f[i, 1]]
    for i in range(len(d)):
        lo, hi = (f[i]+f[q] if 0 <= q < len(d) and f[i]@f[q] > .8 else f[i] for q in (i-1, i+1)); n = [np.stack([np.r_[D[j]*v[0], v[1]]/np.hypot(*v) for v in (lo, hi)]) for j in range(sides+1)]
        for j in range(sides):
            A, B, C, E = at(i, j), at(i, j+1), at(i+1, j+1), at(i+1, j)
            for tri, nn in (((A, B, C), (n[j][0], n[j+1][0], n[j+1][1])), ((A, C, E), (n[j][0], n[j+1][1], n[j][1]))):
                if np.linalg.norm(np.cross(tri[1]-tri[0], tri[2]-tri[0])) > 1e-7: m.T[k].append((*tri, np.array(nn), col))
def smooth(m, angle=50., mats=None, roofs=False):
    """Call just before write: corners that meet at less than `angle` degrees share one averaged normal, so round things look round and are stored once. Ridges of low roofs stay sharp unless roofs=True (domes, heaps)."""
    lim = np.cos(np.radians(angle))
    for i, T in enumerate(m.T):
        if not T or mats is not None and m.mat[i][0] not in mats: continue
        P = np.array([t[:3] for t in T], float); N = np.array([np.broadcast_to(t[3], (3, 3)) for t in T], float); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9); area = np.linalg.norm(np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0]), axis=1); f = N.reshape(-1, 3); w = np.repeat(np.maximum(area, 1e-9), 3)
        _, key = np.unique(P.reshape(-1, 3).round(3), axis=0, return_inverse=True); key = key.ravel(); o = np.argsort(key, kind='stable'); cut = np.flatnonzero(np.diff(key[o]))+1; out = f.copy()
        for g in np.split(o, cut):
            if len(g) < 2: continue
            n = f[g]; near = n@n.T > lim
            if not roofs: k = abs(n[:, 2]) < .9; near &= np.outer(k, k) | (n@n.T > .99999)
            if near.sum() == len(g): continue
            s = near@(n*w[g, None]); out[g] = s/np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
        out = out.reshape(-1, 3, 3); m.T[i] = [(t[0], t[1], t[2], out[j], *t[4:]) for j, t in enumerate(T)]
    return m
def called(m, **new):
    """Just before write: materials under another name, so that they get the close-up surface of that kind (core/surfaces.ts): called(m, metal='steel', sheet='metal')."""
    m.mat = [(new.get(x[0], x[0]), *x[1:]) for x in m.mat]; return m
def grime(m, mats, count=200, rust=.6, low=.84, seed=3, long=9., wide=.55):
    """Weather and rust on upright faces of the named materials: a little darker towards the foot, and `count` streaks that start rusty and fade into the wall below. Before smooth()."""
    rng = np.random.default_rng(seed); R = np.array((104, 62, 40.))
    for i, T in enumerate(m.T):
        if m.mat[i][0] not in mats: continue
        W = []
        for j, t in enumerate(T):
            z = np.array([p[2] for p in t[:3]]); h = z.max()-z.min()
            if np.ndim(t[3]) > 1 or abs(t[3][2]) > .2 or h < 2.5: continue
            c = np.asarray(t[4], float); T[j] = (*t[:4], c*(low+(1-low)*((z-z.min())/h)[:, None])); W.append((t, np.linalg.norm(np.cross(t[1]-t[0], t[2]-t[0]))/2, c))
        if not W: continue
        w = np.array([x[1] for x in W])
        for k in rng.choice(len(W), count, p=w/w.sum()):
            t, _, c = W[k]; a, b = sorted(rng.random(2)); p = t[0]*a+t[1]*(b-a)+t[2]*(1-b); d = np.array((-t[3][1], t[3][0], 0.)); d /= np.linalg.norm(d); x = [q@d for q in t[:3]]; s = min(rng.uniform(.12, wide), p@d-min(x), max(x)-p@d); L = min(rng.uniform(1.5, long), p[2]-min(q[2] for q in t[:3])); n = np.asarray(t[3])
            if s < .05 or L < .8: continue
            o = p+n*.03; q = [o-d*s, o-d*s*.5-(0, 0, L), o+d*s*.5-(0, 0, L), o+d*s]; hi = c*(1-rust*rng.uniform(.3, 1))+R*rust*rng.uniform(.5, 1)*(c.mean()/170+.2); f = np.clip([hi, c*.93, c*.93, hi], 0, 255)
            for u in ((0, 1, 2), (0, 2, 3)):
                v = [q[y] for y in u]; g = np.cross(v[1]-v[0], v[2]-v[0]); u = u if g@n > 0 else u[::-1]; T.append((q[u[0]], q[u[1]], q[u[2]], n, f[list(u)]))
    return m
def plan(m, least=40.):
    """The model's own outline seen from above, as lists of map points for card(covers=...): what stands in for things that no map lists (cargo heaps, ships, conveyor towers) and that the building step would otherwise find in the scan."""
    T = np.array([t[:3] for L in m.T for t in L]); k = abs(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0])[:, 2]) > .01; P = shapely.polygons(T[k][:, :, :2]); u = shapely.union_all(P[shapely.is_valid(P)], grid_size=.1).buffer(1.2).buffer(-1).simplify(.8)
    out, todo = [], [q for q in shapely.get_parts(u) if q.area > least]
    while todo:                                                                                   # rings have no holes: what goes round something is cut in two through it, so that what stands inside keeps its place
        q = todo.pop(); hole = max(q.interiors, key=lambda r: shapely.Polygon(r).area, default=None)
        if hole is None or shapely.Polygon(hole).area < 12: out.append([[round(float(x), 1), round(float(y), 1)] for x, y in q.exterior.coords[:-1]]); continue
        x0, y0, x1, y1 = q.bounds; c = shapely.Polygon(hole).representative_point().x; todo += [r for b in (shapely.box(x0-1, y0-1, c, y1+1), shapely.box(c, y0-1, x1+1, y1+1)) for r in shapely.get_parts(q.intersection(b)) if r.geom_type == 'Polygon' and r.area > 1]
    return out

# ---- for YVR and Richmond (K2)
def surf(m, P, nu, nv, thick=.3, top=(206, 208, 207), under=(200, 160, 108), edge=(120, 126, 130), mats=('membrane', 'oak', 'steel')):
    """A curved roof: P(u, v) -> (e, n, z) for u, v in 0..1; skin on top, lining `thick` below, a band round the edge. Call smooth(m, roofs=True) before write."""
    Q = [[np.array(P(i/nu, j/nv), float) for j in range(nv+1)] for i in range(nu+1)]; dn = np.array([0, 0, -thick])
    for i in range(nu):
        for j in range(nv): a, b, c, d = Q[i][j], Q[i+1][j], Q[i+1][j+1], Q[i][j+1]; m.quad(a, b, c, d, top, mats[0], (0, 0, 1)); m.quad(a+dn, b+dn, c+dn, d+dn, under, mats[1], (0, 0, -1))
    mid = Q[nu//2][nv//2]; ring = [Q[i][0] for i in range(nu)]+[Q[nu][j] for j in range(nv)]+[Q[i][nv] for i in range(nu, 0, -1)]+[Q[0][j] for j in range(nv, 0, -1)]
    A = sum(p[0]*q[1]-p[1]*q[0] for p, q in zip(np.array(ring)-mid, np.roll(np.array(ring)-mid, -1, 0)))
    for p, q in zip(ring, ring[1:]+ring[:1]): e = (q-p)*(1 if A > 0 else -1); np.hypot(*e[:2]) > .01 and m.quad(p+dn, q+dn, q, p, edge, mats[2], (e[1], -e[0], 0))
def block(m, poly, z0, z1, bands=(), wall=(190, 188, 182), glass=(60, 78, 86), bay=0., pier=.5, para=.9, roof=(168, 170, 168), mat='cast', rmat='membrane', gmat='glass', deep=.12, slab=None):
    """A flat-roofed body on a map polygon: walls with strips of glass at the heights `bands` = [(low, high), ...], wall-coloured piers `pier` wide every `bay` metres across them, a parapet and a roof."""
    for p in shapely.get_parts(poly):
        if p.geom_type != 'Polygon': continue
        p = shapely.geometry.polygon.orient(p); top_ = z1-para; m.cap(p, top_, roof, rmat)
        for ring in (p.exterior, *p.interiors):
            C = np.array(ring.coords)
            for a, b in zip(C[:-1], C[1:]):
                d = b-a; L = np.hypot(*d)
                if L < .05: continue
                d /= L; n = np.array([d[1], -d[0]]); q = lambda t0, t1, u, v, col, k, o=0., s=1: m.quad((*(a+d*t0+n*o), u), (*(a+d*t1+n*o), u), (*(a+d*t1+n*o), v), (*(a+d*t0+n*o), v), col, k, (*(n*s), 0))
                z = z0
                for u, v in bands if L > 1.2 else (): z < u and q(0, L, z, u, wall, mat); q(0, L, u, v, glass, gmat, -deep); m.quad((*a, u), (*b, u), (*(b-n*deep), u), (*(a-n*deep), u), slab or wall, mat, (0, 0, 1)); z = v
                q(0, L, z, z1, wall, mat); para > .05 and q(0, L, top_, z1, wall, mat, -.3, -1); para > .05 and m.quad((*a, z1), (*b, z1), (*(b-n*.3), z1), (*(a-n*.3), z1), slab or wall, mat, (0, 0, 1))
                if bay and bands and L > 1.2:
                    k = max(1, round(L/bay))
                    for t in np.linspace(0, L, k+1): t = min(max(t, pier/2), L-pier/2); q(t-pier/2, t+pier/2, bands[0][0], bands[-1][1], wall, mat, .02)
def along(a, b):
    """-> (L, A): A(t, v, z) = map point t metres from a towards b and v to the right of it."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = float(np.hypot(*(b-a))); d = (b-a)/L; n = np.array([d[1], -d[0]]); return L, lambda t, v=0., z=None: (*(a+d*t+n*v),) if z is None else (*(a+d*t+n*v), z)
