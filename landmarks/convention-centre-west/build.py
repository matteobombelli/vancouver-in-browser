"""Vancouver Convention Centre West: folded living roof, roof edges, glass walls, water-side terrace, roof boxes.
usage (from the repo root): uv run python landmarks/convention-centre-west/build.py
The roof's layout (which faces there are, roughly where they end) was read off a height picture of the 2022 scan; every plane is
fitted here by RANSAC, every edge is moved to where the points say it is, and folds are taken from the plane intersections."""
import json, pathlib, shutil, struct, subprocess, sys, numpy as np, shapely, laspy
from scipy import ndimage
from scipy.spatial import cKDTree
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from pipeline.common.grid import OUT, RAW, parse
from pipeline.common import tiles

SLUG, TILE, SRC = 'convention-centre-west', '491500_5459500', '490500_5458500'
E0, N0 = parse(TILE)
def at(X, Y): return np.array([491429.07+X/4-E0, 5459707.55-Y/4-N0])      # pixel of a 0.25 m/px height picture -> local metres

# ---------------- the roof's faces (corners in picture pixels) ----------------
FACES = {   # name: (kind, corners)
    'north_high': ('grass', [(456, 128), (710, 218), (598, 512), (322, 393)]),
    'south_high': ('grass', [(322, 393), (598, 512), (574, 575), (278, 486)]),
    'north_strip': ('grass', [(468, 76), (733, 154), (710, 218), (456, 128)]),
    'west':       ('grass', [(468, 76), (456, 128), (322, 393), (278, 486), (335, 504), (278, 634), (83, 450)]),
    'small':      ('grass', [(335, 504), (375, 517), (342, 596), (305, 578)]),
    'south_slope': ('grass', [(305, 578), (342, 596), (527, 670), (495, 718), (278, 634)]),
    'south_low':  ('gravel', [(527, 670), (593, 697), (571, 752), (495, 718)]),
    'ramp_south': ('grass', [(593, 697), (650, 718), (630, 776), (571, 752)]),
    'south':      ('grass', [(335, 504), (574, 575), (645, 600), (668, 540), (757, 682), (690, 801), (630, 776), (650, 718), (593, 697), (527, 670), (342, 596), (375, 517)]),
    'gully_n':    ('grass', [(712, 213), (791, 245), (767, 304), (670, 322)]),
    'gully_mid':  ('grass', [(670, 322), (767, 304), (690, 496), (620, 455)]),
    'gully_s':    ('grass', [(620, 455), (690, 496), (668, 540), (598, 512)]),
    'gully_ramp': ('grass', [(598, 512), (668, 540), (645, 600), (574, 575)]),
    'notch':      ('gravel', [(727, 172), (808, 196), (791, 245), (712, 213)]),
    'north_east': ('grass', [(817, 178), (1104, 229), (1005, 386), (778, 298), (791, 245)]),
    'east':       ('grass', [(778, 298), (1005, 386), (757, 682), (668, 540)]),
}
CUTS = {    # glazed slots sunk into a face
    'slot_west': ('west', [(159, 468), (183, 445), (253, 547), (229, 556)]),
    'slot_east': ('east', [(906, 417), (934, 433), (846, 543), (826, 529)]),
}

las = laspy.read(RAW/'slice_las'/f'{SRC}.las')
P = np.c_[np.array(las.x)-E0, np.array(las.y)-N0, np.array(las.z)]; cls = np.array(las.classification)
P = P[(cls != 7) & (cls != 8) & (P[:, 0] > -90) & (P[:, 0] < 240) & (P[:, 1] > -40) & (P[:, 1] < 220)]
HI = P[P[:, 2] > 18]; rng = np.random.default_rng(0)
def inside(poly, pts): return shapely.contains_xy(poly, pts[:, 0], pts[:, 1])

# ---------------- planes: RANSAC then least squares; z = a*x + b*y + c ----------------
def fit(pts):
    A = np.c_[pts[:, :2], np.ones(len(pts))]; z = pts[:, 2]
    S = rng.integers(0, len(pts), (400, 3)); S = S[np.abs(np.linalg.det(A[S])) > 1]
    H = np.linalg.solve(A[S], z[S][..., None])[..., 0]
    sub = rng.integers(0, len(pts), min(len(pts), 2000))
    h = H[np.argmax((np.abs(A[sub]@H.T-z[sub, None]) < .2).sum(0))]
    for tol in (.35, .25, .25):
        k = np.abs(A@h-z) < tol; h = np.linalg.lstsq(A[k], z[k], rcond=None)[0]
    return h, np.sqrt(np.mean((A[k]@h-z[k])**2)), k.mean()
def zat(h, q): return q@h[:2]+h[2]

poly = {n: shapely.Polygon([at(*c) for c in f[1]]) for n, f in FACES.items()}
cut = {n: shapely.Polygon([at(*c) for c in f[1]]) for n, f in CUTS.items()}
cuts = shapely.union_all(list(cut.values()))
plane, report = {}, []
for n, q in list(poly.items())+list(cut.items()):
    q2 = q.buffer(-1.5) if n in cut else q.buffer(-1.5).difference(cuts.buffer(1))
    h, rms, share = fit(HI[inside(q2, HI)]); plane[n] = h
    report.append(f'{n:12s} slope {np.degrees(np.arctan(np.hypot(*h[:2]))):5.1f} deg, falls to {np.degrees(np.arctan2(-h[0], -h[1]))%360:3.0f}, height {zat(h, np.array(q.centroid.coords[0])):5.1f}, rms {rms:.2f} m, {share:4.0%} inliers')

# ---------------- move every edge onto the points ----------------
corners = list(dict.fromkeys(c for f in FACES.values() for c in f[1]))
edges = list(dict.fromkeys(tuple(sorted((a, b))) for f in FACES.values() for a, b in zip(f[1], f[1][1:]+f[1][:1])))
def face_of(q):
    for n, p in poly.items():
        if shapely.contains_xy(p, *q): return n
lines = []      # (normal, offset, p0, p1)
for a, b in edges:
    p0, p1 = at(*a), at(*b); d = p1-p0; L = np.linalg.norm(d); d /= L; nv = np.array([-d[1], d[0]])
    left, right = face_of((p0+p1)/2+nv*1.2), face_of((p0+p1)/2-nv*1.2)
    o = (0, 0); found = False
    if left and right:       # a fold if the two planes meet close to the guessed edge
        g = plane[left][:2]-plane[right][:2]; k = plane[left][2]-plane[right][2]
        if np.linalg.norm(g) > .015:
            off = [-(g@p+k)/(g@nv) if abs(g@nv) > 1e-3 else 99 for p in (p0, p1)]
            if max(map(abs, off)) < 4: o, found = off, True
    if not found and (left or right):
        t, s = (P[:, :2]-p0)@d, (P[:, :2]-p0)@nv
        k = (t > 1) & (t < L-1) & (np.abs(s) < 3); t, s, q = t[k]/L, s[k], P[k]
        good = [np.abs(zat(plane[f], q[:, :2])-q[:, 2]) < .35 if f else q[:, 2] < zat(plane[left or right], q[:, :2])-1.5 for f in (left, right)]
        steps = np.arange(-2.5, 2.6, .25); O0, O1 = [v.ravel() for v in np.meshgrid(steps, steps)]
        side = s[:, None] > O0*(1-t[:, None])+O1*t[:, None]
        score = (side & good[0][:, None]).sum(0)+(~side & good[1][:, None]).sum(0)-.004*len(s)*(np.abs(O0)+np.abs(O1))
        i = np.argmax(score); o = (O0[i], O1[i])
    q0, q1 = p0+nv*o[0], p1+nv*o[1]; d = (q1-q0)/np.linalg.norm(q1-q0); nv = np.array([-d[1], d[0]])
    lines.append((nv, nv@q0, p0, p1))
pos = {}
for c in corners:
    v = at(*c); A, rhs = [np.eye(2)*.25], [v*.25]
    for nv, k, p0, p1 in lines:
        t = np.clip((v-p0)@(p1-p0)/((p1-p0)@(p1-p0)), 0, 1)
        if np.linalg.norm(p0+(p1-p0)*t-v) < 1: A.append(nv[None]); rhs.append([k])
    w = np.linalg.lstsq(np.vstack(A), np.hstack(rhs), rcond=None)[0]
    pos[c] = w if np.linalg.norm(w-v) < 3.5 else v
for n, f in FACES.items(): poly[n] = shapely.make_valid(shapely.Polygon([pos[c] for c in f[1]]))
# corners shared across a fold get one height, so no crack shows
Z = {(n, c): zat(plane[n], pos[c]) for n, f in FACES.items() for c in f[1]}
for c in corners:
    group = sorted((Z[n, c], n) for n, f in FACES.items() if c in f[1]); run = [group[0]]
    for g in group[1:]+[(1e9, None)]:
        if g[0]-run[-1][0] < .6: run.append(g); continue
        m = np.mean([z for z, _ in run])
        for _, n in run: Z[n, c] = m
        run = [g]

outline = shapely.union_all([p.buffer(.15, join_style='mitre') for p in poly.values()]).buffer(-.15, join_style='mitre')
outline = max(shapely.get_parts(outline), key=lambda g: g.area); outline = shapely.Polygon(outline.exterior).simplify(.3)
def height(q):
    """Roof height at a point: the face that holds it, else the nearest one."""
    pt = shapely.Point(q); n = min(poly, key=lambda n: poly[n].distance(pt)); return zat(plane[n], np.asarray(q))

# ---------------- mesh ----------------
def rgb(r, g, b): return (np.array([r, g, b])/255)**2.2*255          # vertex colours are linear in glTF
OLIVE, STRAW, GREEN = np.array([118, 122, 74.]), np.array([178, 160, 104.]), np.array([98, 112, 66.])
PATH, GRAVEL, WHITE, SOFFIT, CONCRETE = rgb(154, 148, 128), rgb(164, 160, 150), rgb(226, 228, 226), rgb(196, 190, 176), rgb(170, 168, 162)
MULLION, FLOOR, GLASS, SKY, VENT = rgb(188, 192, 194), rgb(205, 208, 208), rgb(92, 122, 134), rgb(112, 142, 156), rgb(150, 154, 156)
ROOFMAT, HARD, GLASSMAT = 0, 1, 2
soup = [[], [], []]     # per material: (triangle (3,3), colours (3,3))
def tri(a, b, c, col, out=(0, 0, 1), m=HARD):
    a, b, c = np.array(a, float), np.array(b, float), np.array(c, float); f = np.cross(b-a, c-a)
    if np.linalg.norm(f) < 1e-6: return
    col = np.broadcast_to(col, (3, 3))
    if f@out < 0: b, c, col = c, b, col[[0, 2, 1]]
    soup[m].append((np.array([a, b, c]), col))
def quad(a, b, c, d, col, out=(0, 0, 1), m=HARD): tri(a, b, c, col, out, m); tri(a, c, d, col, out, m)
def polys(g): return [p for p in shapely.get_parts(g) if p.geom_type == 'Polygon' and p.area > .05]
def triangles(g):
    for p in polys(g):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)): yield np.array(t.exterior.coords[:3])
def cap(g, z, col, m=HARD, out=(0, 0, 1)):
    for t in triangles(g): tri(*[(*q, z(q) if callable(z) else z) for q in t], col, out, m)

noise_grid = rng.random((3, 64, 64))
def noise(q, cell, k):
    u = np.asarray(q)/cell+20; i = np.floor(u).astype(int); f = u-i; G = noise_grid[k]
    a, b = G[i[0] % 64, i[1] % 64], G[(i[0]+1) % 64, i[1] % 64]; c, d = G[i[0] % 64, (i[1]+1) % 64], G[(i[0]+1) % 64, (i[1]+1) % 64]
    return (a+(b-a)*f[0])*(1-f[1])+(c+(d-c)*f[0])*f[1]
def grass(q):
    s = np.clip((noise(q, 17, 0)-.5)*1.7+.5, 0, 1); g = np.clip((noise(q, 31, 1)-.55)*2.5, 0, 1)
    c = OLIVE+(STRAW-OLIVE)*s; c = c+(GREEN-c)*g; return rgb(*(c*(.82+.24*noise(q, 4.5, 2)+.1*noise(q, 1.9, 1))))

flat = {}       # face -> z function honouring the shared fold heights
for n, f in FACES.items():
    V = np.array([pos[c] for c in f[1]]); r = np.array([Z[n, c] for c in f[1]])-zat(plane[n], V)
    def z(q, h=plane[n], V=V, r=r):
        a, b = V, np.roll(V, -1, 0); d = b-a; t = np.clip(((q-a)*d).sum(1)/np.maximum((d*d).sum(1), 1e-9), 0, 1)
        dist = np.linalg.norm(a+d*t[:, None]-q, axis=1); i = np.argmin(dist)
        return zat(h, q)+(r[i]*(1-t[i])+np.roll(r, -1)[i]*t[i])*max(0, 1-dist[i]/4)
    flat[n] = z
    face = poly[n].difference(cuts)
    x0, y0, x1, y1 = face.bounds; C = 3.6
    edge_pts = shapely.segmentize(face, C)
    for x in np.arange(np.floor(x0/C)*C, x1, C):
        for y in np.arange(np.floor(y0/C)*C, y1, C):
            for t in triangles(edge_pts.intersection(shapely.box(x, y, x+C, y+C))):
                col = [grass(q) if f[0] == 'grass' else GRAVEL*(.92+.16*noise(q, 3, 2)) for q in t]
                tri(*[(*q, z(q)) for q in t], col, m=ROOFMAT)

for n, (host, _) in CUTS.items():       # glazed slot: sunken glass floor and the walls down to it
    low = lambda q: zat(plane[n], q); cap(cut[n], low, SKY, GLASSMAT)
    R = np.array(shapely.segmentize(shapely.geometry.polygon.orient(cut[n]).exterior, 4).coords)
    for a, b in zip(R[:-1], R[1:]):
        d = b-a; inward = (-d[1], d[0], 0)
        quad((*a, low(a)), (*b, low(b)), (*b, flat[host](b)), (*a, flat[host](a)), GLASS, inward, GLASSMAT)
        nv = np.array([-d[1], d[0]])/np.linalg.norm(d)*-.5
        quad((*a, flat[host](a)+.12), (*b, flat[host](b)+.12), (*(b+nv), flat[host](b+nv)+.12), (*(a+nv), flat[host](a+nv)+.12), WHITE)

# steps between faces, and gravel paths along folds and steps
def strip(a, b, na, width, z, col, lift):
    off = na*width; quad((*a, z(a)+lift), (*b, z(b)+lift), (*(b+off), z(b+off)+lift), (*(a+off), z(a+off)+lift), col, m=ROOFMAT)
folds = steps_m = 0
for n, f in FACES.items():
    R = np.array(shapely.geometry.polygon.orient(shapely.Polygon([pos[c] for c in f[1]])).exterior.coords)
    for a, b in zip(R[:-1], R[1:]):
        L = np.linalg.norm(b-a)
        if L < .5: continue
        d = (b-a)/L; out = np.array([d[1], -d[0]]); k = int(np.ceil(L/3))
        for i in range(k):
            p, q = a+d*L*i/k, a+d*L*(i+1)/k; mid = (p+q)/2+out*.9; nb = face_of(mid)
            if nb == n: continue
            if nb is None:
                if not outline.buffer(-.6).contains(shapely.Point(mid)): continue      # the outer edge is done below
                nb = min(poly, key=lambda m: poly[m].distance(shapely.Point(mid)) if m != n else 1e9)
            zp, zq, yp, yq = flat[n](p), flat[n](q), flat[nb](p), flat[nb](q)
            if max(zp-yp, zq-yq) > .6:
                yp, yq = min(yp, zp), min(yq, zq); o = (*out, 0); steps_m += L/k
                quad((*p, max(yp, zp-.7)), (*q, max(yq, zq-.7)), (*q, zq+.15), (*p, zp+.15), WHITE, o)
                if max(zp-yp, zq-yq) > .7: quad((*p, yp), (*q, yq), (*q, max(yq, zq-.7)), (*p, max(yp, zp-.7)), GLASS, o, GLASSMAT)
                strip(p, q, -out, .45, flat[n], WHITE, .15)
            elif min(zp-yp, zq-yq) > -.6:
                folds += L/k/2; strip(p, q, -out, .6, flat[n], PATH, .09)

# outer edge: white fascia with a kerb, soffit, and glass set back beneath the overhang
DEPTH, BACK, BASE, TERRACE = 1.3, 3.5, 3.3, 9.5
ring = np.array(shapely.segmentize(shapely.geometry.polygon.orient(outline).exterior, 4).coords)
for a, b in zip(ring[:-1], ring[1:]):
    d = (b-a)/np.linalg.norm(b-a); out = np.array([d[1], -d[0]]); za, zb = height(a-out*.3), height(b-out*.3); o = (*out, 0)
    quad((*a, za-DEPTH), (*b, zb-DEPTH), (*b, zb+.3), (*a, za+.3), WHITE, o)
    ia, ib = a-out*.8, b-out*.8
    quad((*a, za+.3), (*b, zb+.3), (*ib, height(ib)+.3), (*ia, height(ia)+.3), WHITE)
    quad((*ia, height(ia)), (*ib, height(ib)), (*ib, height(ib)+.3), (*ia, height(ia)+.3), WHITE, -np.array(o))
    strip(a-out*.8, b-out*.8, -out, .9, height, PATH, .1)
inner = max(polys(outline.buffer(-BACK, join_style='mitre')), key=lambda g: g.area)
for n in poly: cap(outline.difference(inner).intersection(poly[n]), lambda q: zat(plane[n], q)-DEPTH, SOFFIT, out=(0, 0, -1))

def upright(c, d, out, z0, z1, w, depth, col):
    """A thin post proud of the glass: front and two sides."""
    o = (*out, 0); a, b = c-d*w/2+out*depth, c+d*w/2+out*depth
    quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), col, o)
    for p, s in ((a, -1), (b, 1)): quad((*(p-out*depth), z0), (*p, z0), (*p, z1), (*(p-out*depth), z1), col, (*(d*s), 0))
R = np.array(shapely.geometry.polygon.orient(inner).exterior.coords)
for a, b in zip(R[:-1], R[1:]):
    L = np.linalg.norm(b-a)
    if L < .5: continue
    d = (b-a)/L; out = np.array([d[1], -d[0]]); o = (*out, 0); k = max(1, int(round(L/3.6)))
    for i in range(k):
        p, q = a+d*L*i/k, a+d*L*(i+1)/k; m = (p+q)/2; zp, zq = height((p+m)/2)-DEPTH, height((q+m)/2)-DEPTH
        shade = GLASS*(.88+.24*rng.random())
        quad((*p, TERRACE), (*q, TERRACE), (*q, zq), (*p, zp), shade, o, GLASSMAT)
        quad((*p, BASE), (*q, BASE), (*q, TERRACE), (*p, TERRACE), CONCRETE, o)
        upright(p, d, out, TERRACE, zp, .16, .22, MULLION)
        for h in np.arange(TERRACE+5, min(zp, zq)-1.5, 5.0):
            quad((*(p+out*.12), h), (*(q+out*.12), h), (*(q+out*.12), h+.4), (*(p+out*.12), h+.4), FLOOR, o)
            quad((*p, h+.4), (*q, h+.4), (*(q+out*.12), h+.4), (*(p+out*.12), h+.4), FLOOR)

# water-side terrace (level 9.5) on the north and east, with a fascia and a rail
terrace = shapely.Polygon([at(*c) for c in [(470, 66), (738, 146), (822, 170), (1122, 224), (1124, 268), (985, 470), (880, 616), (850, 668), (800, 690), (757, 690), (700, 660), (900, 380), (720, 200)]])
terrace = terrace.difference(inner)
cap(terrace, TERRACE, CONCRETE)
T = np.array(shapely.segmentize(shapely.geometry.polygon.orient(max(polys(terrace), key=lambda g: g.area)).exterior, 5).coords)
for a, b in zip(T[:-1], T[1:]):
    if inner.distance(shapely.Point((a+b)/2)) < .5: continue
    d = (b-a)/np.linalg.norm(b-a); out = np.array([d[1], -d[0]]); o = (*out, 0)
    quad((*a, TERRACE-1.2), (*b, TERRACE-1.2), (*b, TERRACE), (*a, TERRACE), WHITE, o)
    if not outline.contains(shapely.Point((a+b)/2)):
        for s in (1, -1):
            quad((*a, TERRACE+1), (*b, TERRACE+1), (*b, TERRACE+1.15), (*a, TERRACE+1.15), MULLION, np.array(o)*s)
            upright(a, d, out*s, TERRACE, TERRACE+1, .12, .02, MULLION)

# ventilation boxes: whatever stands 0.45 m or more above a face
boxes = 0
for n in poly:
    room = poly[n].buffer(-1.5).difference(cuts.buffer(1.5))
    if room.is_empty: continue
    q = HI[inside(room, HI)]; r = q[:, 2]-zat(plane[n], q[:, :2]); q, r = q[(r > .45) & (r < 6)], r[(r > .45) & (r < 6)]
    if not len(q): continue
    ij = (q[:, :2]-q[:, :2].min(0)).astype(int); G = np.zeros(ij.max(0)+3, bool); G[ij[:, 0]+1, ij[:, 1]+1] = True
    lab = ndimage.label(G)[0][ij[:, 0]+1, ij[:, 1]+1]        # cells must share a side
    for k in np.unique(lab):
        m = lab == k
        if m.sum() < 7: continue
        rect = shapely.MultiPoint(q[m, :2]).minimum_rotated_rectangle
        if rect.geom_type != 'Polygon' or not 2 < rect.area < 1.5*m.sum(): continue        # sparse scatter is planting, not a box
        h = np.percentile(r[m], 75); top = lambda v: zat(plane[n], v)+h; boxes += 1
        cap(rect, top, VENT*1.1)
        B = np.array(shapely.geometry.polygon.orient(rect).exterior.coords)
        for a, b in zip(B[:-1], B[1:]):
            d = b-a; quad((*a, zat(plane[n], a)), (*b, zat(plane[n], b)), (*b, top(b)), (*a, top(a)), VENT*.85, (d[1], -d[0], 0))

# ---------------- write ----------------
def prim(mat):
    T = np.array([t for t, _ in soup[mat]]); C = np.array([c for _, c in soup[mat]])
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True)
    W = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])                   # (e, n, h) -> x east, y up, z south
    rows = np.c_[(T.reshape(-1, 3)@W.T).round(3), (np.repeat(n, 3, 0)@W.T*127).round(), C.reshape(-1, 3).clip(0, 255).round()]
    u, I = np.unique(rows, axis=0, return_inverse=True)
    return {'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': np.c_[u[:, 6:], np.full(len(u), 255)].astype('u1'), 'indices': I.ravel().astype('u4'), 'material': mat}

def shine(path):
    """glb() writes every material fully rough; make the glass shiny."""
    b = path.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n])
    j['materials'][GLASSMAT]['pbrMetallicRoughness'] = {'metallicFactor': .25, 'roughnessFactor': .12}
    j['materials'][HARD]['pbrMetallicRoughness']['roughnessFactor'] = .75
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); rest = b[20+n:]
    path.write_bytes(struct.pack('<III', 0x46546C67, 2, 20+len(js)+len(rest))+struct.pack('<II', len(js), 0x4E4F534A)+js+rest)

def check():
    """Share of the scan's points on the building (inside the roof outline, above 14 m) near the model."""
    T = np.concatenate([np.array([t for t, _ in s]) for s in soup])
    area = np.linalg.norm(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]), axis=1)/2
    i = np.repeat(np.arange(len(T)), rng.poisson(area*40)); r = rng.random((len(i), 2)); s = np.sqrt(r[:, :1])
    S = T[i, 0]*(1-s)+T[i, 1]*s*(1-r[:, 1:])+T[i, 2]*s*r[:, 1:]
    q = P[inside(outline, P) & (P[:, 2] > 14)]; d = cKDTree(S).query(q, workers=2)[0]
    print(f'fit: {len(q)} points, {np.mean(d < .5):.1%} within 0.5 m, {np.mean(d < 1):.1%} within 1 m')

if __name__ == '__main__':
    print('\n'.join(report)); print(f'{len(poly)+len(cut)} planes; folds {folds:.0f} m, steps {steps_m:.0f} m, roof boxes {boxes}, roof outline {outline.area:.0f} m2')
    check()
    prims = [prim(m) for m in range(3)]
    tmp = ROOT/'data/work/L2/glb'; shutil.rmtree(tmp, ignore_errors=True)       # compress alone, so no one else's GLB is touched
    tiles.glb(tmp/f'{SLUG}.glb', prims, TILE, ['roof', 'concrete', 'glass']); shine(tmp/f'{SLUG}.glb'); tiles.compress(tmp)
    out = OUT/'landmarks'/f'{SLUG}.glb'; out.parent.mkdir(parents=True, exist_ok=True); shutil.move(tmp/f'{SLUG}.glb', out)
    print(sum(len(p['indices']) for p in prims)//3, 'triangles', sum(len(p['POSITION']) for p in prims), 'vertices', round(out.stat().st_size/1024), 'KB')
    subprocess.run([sys.executable, '-m', 'pipeline.common.landmarks'], check=True, cwd=ROOT)
