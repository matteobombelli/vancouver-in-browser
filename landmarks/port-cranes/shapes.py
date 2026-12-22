"""Solids used by the L8 landmarks on top of landmarks/kit.py. Map coordinates: (east, north, height)."""
import json, pathlib, sys, numpy as np, shapely
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT/'landmarks')]
from kit import Mesh
from pipeline.common.scan import read
UP = (0, 0, 1)
WHITE, GREY = (226, 228, 228), (150, 154, 158)
BOXES = [(150, 62, 48), (46, 82, 140), (58, 112, 84), (192, 194, 192), (196, 104, 42), (110, 114, 122), (132, 40, 44), (38, 58, 92), (150, 62, 48)]

def ccw(poly):
    """Corners of a ring as an anticlockwise (n, 2) array, not closed."""
    p = shapely.geometry.polygon.orient(shapely.Polygon(poly) if not hasattr(poly, 'exterior') else poly, 1)
    return np.array(p.exterior.coords[:-1])

def prism(m, poly, z0, z1, col, mat=0, top=True, topcol=None, topmat=None):
    """Walls (and a flat lid) over a ring."""
    p = ccw(poly)
    for a, b in zip(p, np.roll(p, -1, 0)):
        d = b-a; m.quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), col, mat, (d[1], -d[0], 0))
    if top: m.cap(shapely.Polygon(p), z1, topcol or col, mat if topmat is None else topmat)

class Frame:
    """Local axes at (e, n): u along `head` degrees (0 = north, clockwise), v 90 degrees to its right."""
    def __init__(s, m, e, n, head):
        h = np.radians(head); s.m = m; s.o = np.array([e, n], float); s.u = np.array([np.sin(h), np.cos(h)]); s.v = np.array([s.u[1], -s.u[0]])
    def at(s, u, v, z): return (*(s.o+s.u*u+s.v*v), z)
    def xy(s, u, v): return tuple(s.o+s.u*u+s.v*v)
    def box(s, u0, u1, v0, v1, z0, z1, col, mat=0, bottom=False, topcol=None, top=True):
        r = [s.xy(u0, v0), s.xy(u1, v0), s.xy(u1, v1), s.xy(u0, v1)]
        prism(s.m, r, z0, z1, col, mat, top, topcol)
        if bottom: s.m.quad(*[(*q, z0) for q in r], col, mat, (0, 0, -1))
    def tube(s, a, b, r, col, mat=0, sides=4, cap=False): s.m.tube(s.at(*a), s.at(*b), r, r, col, mat, sides, cap)

def cylinder(m, c, r, z0, z1, col, mat=0, sides=12, roof=0., roofcol=None, turn=0.):
    """An upright drum with a flat or (roof > 0) conical lid."""
    a = np.arange(sides+1)*2*np.pi/sides+turn; x, y = c[0]+r*np.cos(a), c[1]+r*np.sin(a)
    for i in range(sides):
        o = (np.cos(a[i])+np.cos(a[i+1]), np.sin(a[i])+np.sin(a[i+1]), 0)
        m.quad((x[i], y[i], z0), (x[i+1], y[i+1], z0), (x[i+1], y[i+1], z1), (x[i], y[i], z1), col, mat, o)
        m.tri((x[i], y[i], z1), (x[i+1], y[i+1], z1), (c[0], c[1], z1+roof), roofcol or col, mat, UP)

def landmark(slug, name, e, n, size, replaces):
    (ROOT/f'landmarks/{slug}/landmark.json').write_text(json.dumps({'name': name, 'e': round(e), 'n': round(n), 'size': size, 'replaces': replaces})+'\n')

def leaf(e, n): return f'{int(e//500)*500}_{int(n//500)*500}'

def ship(m, region, hull, cargo=True, cells=(13., 6.2), bow=None, low=9):
    """A ship alongside: hull outline, deck height, stacks and the white house, read from the points inside `region` (a map polygon)."""
    rng = np.random.default_rng(int(region[0][0]))
    P = shapely.Polygon(region); p = read(P.bounds)
    k = shapely.contains_xy(P, p.x, p.y) & (p.z > 2.5) & (p.z < 47); x, y, z = p.x[k], p.y[k], p.z[k]
    w, v = np.linalg.eigh(np.cov(x, y)); d = v[:, 1]*(1 if v[0, 1] > 0 else -1)
    F = Frame(m, x.mean(), y.mean(), np.degrees(np.arctan2(d[0], d[1])))
    u = (x-x.mean())*F.u[0]+(y-y.mean())*F.u[1]; c = (x-x.mean())*F.v[0]+(y-y.mean())*F.v[1]
    u0, u1 = np.percentile(u, [.1, 99.9]); edges = np.linspace(u0, u1, int((u1-u0)/8)+1)
    mid = np.median([(np.percentile(c[(u >= a) & (u < b)], 1)+np.percentile(c[(u >= a) & (u < b)], 99))/2 for a, b in zip(edges, edges[1:]) if ((u >= a) & (u < b)).sum() > 50])
    half = np.percentile(abs(c-mid), 98)
    deck = float(np.clip(np.percentile(z, 25), low, 16))
    # pointed bow at one end (the narrower one in the scan), square stern at the other
    wid = lambda a, b: np.ptp(np.percentile(c[(u >= a) & (u < b)], [3, 97])) if ((u >= a) & (u < b)).sum() > 20 else 0
    bow = bow or (1 if wid(u1-25, u1-8) < wid(u0+8, u0+25) else -1)
    L = u1-u0; prof = [(0, .8), (.07, 1), (.83, 1), (.9, .82), (.96, .48), (1, .04)]
    pos = lambda f: u0+L*f if bow > 0 else u1-L*f
    side = [(pos(f), mid+half*g) for f, g in prof]+[(pos(f), mid-half*g) for f, g in prof[::-1]]
    ring = ccw([F.xy(a, b) for a, b in side])
    prism(m, ring, .2, 2.6, (132, 46, 38), top=False); prism(m, ring, 2.6, deck, hull, top=True, topcol=(96, 66, 58))
    prism(m, ring, deck, deck+.7, WHITE, top=False)
    D, W = cells; tall = []
    house = z > deck+2
    for i, a in enumerate(np.arange(u0+4, u1-D, D)):
        for b in np.arange(mid-half+.4, mid+half-W*.7, W):
            q = (u >= a) & (u < a+D) & (c >= b) & (c < b+W)
            if q.sum() < 40: continue
            h = np.percentile(z[q], 75)
            f = ((a+D/2)-u0)/L if bow > 0 else (u1-(a+D/2))/L
            if f > .86: continue
            if h > deck+22: tall.append((a, b, h))
            elif cargo and h > deck+1.5:
                n = max(1, int(round((h-deck)/2.7)))
                F.box(a+.25, a+D-.5, b+.1, b+W-.2, deck, deck+n*2.7, BOXES[rng.integers(len(BOXES))])
    if cargo and tall:
        a = np.array(tall)
        ua = np.median(a[:, 0]); q = abs(a[:, 0]-ua) < D*1.5
        hu0, hu1, ht = a[q, 0].min(), a[q, 0].min()+D*1.2, a[q, 2].max()
    else:                                                                                      # bulk carrier: house aft, holds forward
        hu0 = pos(.04) if bow > 0 else pos(.04)-22; hu1 = hu0+22; ht = np.percentile(z[(u >= hu0) & (u < hu1)], 97)
    F.box(hu0, hu1, mid-half*.72, mid+half*.72, deck, ht-7, WHITE)
    F.box(hu0+1, hu1-1, mid-half*.95, mid+half*.95, ht-7, ht-4, WHITE, bottom=True, topcol=GREY)
    for g in np.arange(deck+3, ht-8, 3.2): F.box(hu0-.06, hu1+.06, mid-half*.72-.06, mid+half*.72+.06, g, g+.9, (50, 62, 74), top=False)
    F.box(hu0-.1, hu1+.1, mid-half*.95-.1, mid+half*.95+.1, ht-6, ht-4.8, (255, 226, 170), 2, top=False)
    F.box(hu0+3, hu0+10, mid-3, mid+3, ht-4, ht+1, (30, 60, 110) if cargo else (190, 60, 40))
    F.tube((hu0+14, mid, ht-4), (hu0+14, mid, ht+7), .25, WHITE)
    F.tube((pos(.95), mid, deck), (pos(.95), mid, deck+11), .25, WHITE)
    if not cargo:
        for f in np.arange(.2, .86, .095):                                                     # hatch covers and deck cranes
            a, b = sorted((pos(f), pos(f+.07))); F.box(a, b, mid-half*.6, mid+half*.6, deck, deck+1.6, (150, 80, 62))
    return deck, ht

def edges(poly, min_len=0.):
    """Edges of a ring as (start, unit along, outward normal, length), walked anticlockwise."""
    p = ccw(poly)
    for a, b in zip(p, np.roll(p, -1, 0)):
        d = b-a; l = float(np.linalg.norm(d))
        if l > min_len: yield a, d/l, np.array([d[1], -d[0]])/l, l

def panel(m, a, d, n, t0, t1, z0, z1, col, mat=0, out=0.):
    """A flat piece on an edge: t = metres along it, out = metres proud."""
    p, q = a+d*t0+n*out, a+d*t1+n*out
    m.quad((*p, z0), (*q, z0), (*q, z1), (*p, z1), col, mat, (*n, 0))

def block(m, a, d, n, t0, t1, z0, z1, out, col, mat=0, inn=0.):
    """A box standing out from an edge: front, ends, top and underside."""
    panel(m, a, d, n, t0, t1, z0, z1, col, mat, out)
    A = lambda t, o, z: (*(a+d*t+n*o), z)
    for t, s in ((t0, -1), (t1, 1)): m.quad(A(t, inn, z0), A(t, out, z0), A(t, out, z1), A(t, inn, z1), col, mat, (*(d*s), 0))
    for z, s in ((z1, 1), (z0, -1)): m.quad(A(t0, inn, z), A(t1, inn, z), A(t1, out, z), A(t0, out, z), col, mat, (0, 0, s))

def windows(m, poly, z0, z1, floor, bay, w, h, glass, gmat, lit=None, lmat=None, share=.2, rng=None, sill=.9, frame=None, min_len=3.):
    """Rows of windows round a ring, between z0 and z1; some of them light up at night."""
    rng = rng or np.random.default_rng(len(ccw(poly)))
    for a, d, n, l in edges(poly, min_len):
        k = int((l-1)//bay)
        if k < 1: continue
        t0 = (l-k*bay)/2
        for z in np.arange(z0+sill, z1-h+.01, floor):
            for i in range(k):
                t = t0+i*bay+(bay-w)/2; on = lit is not None and rng.random() < share
                if frame: panel(m, a, d, n, t-.2, t+w+.2, z-.25, z+h+.25, frame, 0, .04)
                panel(m, a, d, n, t, t+w, z, z+h, lit if on else glass, lmat if on else gmat, .08)

def frustum(F, u, v, z0, a0, b0, z1, a1, b1, col, mat=0, top=True):
    """A tapering rectangular block in a Frame: half-sizes (a along u, b along v) at the foot and at the head."""
    lo = [F.at(u+i*a0, v+j*b0, z0) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; hi = [F.at(u+i*a1, v+j*b1, z1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    c = np.mean(lo+hi, 0)
    for i in range(4): q = [lo[i], lo[(i+1) % 4], hi[(i+1) % 4], hi[i]]; F.m.quad(*q, col, mat, np.mean(q, 0)-c)
    if top: F.m.quad(*hi, col, mat, UP)

def chinese_roof(F, u0, u1, v, half, eave, ridge, lift, tile, trim, ridgecol, mat=0, n=10):
    """A tiled roof with its ridge along u: hollow slopes, eaves that sweep up at the four corners, a raised ridge with horns."""
    um, ul = (u0+u1)/2, (u1-u0)/2
    def row(f):                                          # f: -1..1 along the ridge
        e = abs(f)**3
        pts = []
        for s, z, inset in ((-1, eave+lift*e, 0), (-.55, eave+(ridge-eave)*.3+lift*e*.45, .03), (0, ridge+lift*.55*e, .12), (.55, eave+(ridge-eave)*.3+lift*e*.45, .03), (1, eave+lift*e, 0)):
            pts.append((um+f*ul*(1-inset), v+s*half*(1+.06*e), z))
        return pts
    R = [row(f) for f in np.linspace(-1, 1, n+1)]
    for k, (a, b) in enumerate(zip(R, R[1:])):
        for i in range(4):
            col = tile if k % 2 else tuple(int(c*.86) for c in tile)         # rows of tile
            F.m.quad(F.at(*a[i]), F.at(*b[i]), F.at(*b[i+1]), F.at(*a[i+1]), col, mat, UP)
        for i in (0, 4):                                                     # the painted eave board
            out = (*(F.v*(-1 if i == 0 else 1)), 0)
            F.m.quad(F.at(a[i][0], a[i][1], a[i][2]-.22), F.at(b[i][0], b[i][1], b[i][2]-.22), F.at(*b[i]), F.at(*a[i]), trim, mat, out)
            F.m.quad(F.at(a[i][0], a[i][1], a[i][2]-.22), F.at(b[i][0], b[i][1], b[i][2]-.22), F.at(b[i][0], v, eave-.22), F.at(a[i][0], v, eave-.22), tuple(int(c*.6) for c in trim), mat, (0, 0, -1))
        F.tube((a[2][0], v, a[2][2]+.12), (b[2][0], v, b[2][2]+.12), .18, ridgecol, mat)
    for r, s in ((R[0], -1), (R[-1], 1)):
        for i in range(4): F.m.tri(F.at(*r[i]), F.at(*r[i+1]), F.at(r[2][0], v, eave-.22), trim, mat, (*(F.u*s), 0))
        F.tube((r[2][0], v, r[2][2]+.1), (r[2][0]+s*.2, v, r[2][2]+.55), .14, ridgecol, mat)
        for i in (0, 4): F.tube(r[i], (r[i][0]+s*.22, r[i][1]+(-.14 if i == 0 else .14), r[i][2]+.26), .09, ridgecol, mat)

def outline(prefix):
    """(id, polygon) of the mapped building or building part whose id starts so."""
    import geopandas as gpd
    for t in ('buildings', 'building_parts'):
        B = gpd.read_parquet(ROOT/f'data/work/vec/osm_{t}.parquet', columns=['id', 'geometry']); s = B[B.id.str.startswith(prefix)]
        if len(s): return s.id.iloc[0], s.geometry.iloc[0]
    raise KeyError(prefix)

def arched(m, a, d, n, tc, w, z0, zs, glass, gmat, trim, out=.08, seg=8, t=.25):
    """A round-headed window on an edge with its stone surround."""
    r = w/2; q = np.linspace(np.pi, 0, seg+1)
    P = lambda u, z, o: (*(a+d*u+n*o), z)
    panel(m, a, d, n, tc-r, tc+r, z0, zs, glass, gmat, out)
    for x, y in zip(q, q[1:]):
        m.tri(P(tc, zs, out), P(tc+r*np.cos(x), zs+r*np.sin(x), out), P(tc+r*np.cos(y), zs+r*np.sin(y), out), glass, gmat, (*n, 0))
        m.quad(P(tc+r*np.cos(x), zs+r*np.sin(x), out+.08), P(tc+r*np.cos(y), zs+r*np.sin(y), out+.08), P(tc+(r+t)*np.cos(y), zs+(r+t)*np.sin(y), out+.08), P(tc+(r+t)*np.cos(x), zs+(r+t)*np.sin(x), out+.08), trim, 0, (*n, 0))
    for s in (-1, 1): panel(m, a, d, n, tc+s*r-(t if s < 0 else 0), tc+s*r+(t if s > 0 else 0), z0, zs, trim, 0, out+.08)

# block capitals as strokes on a 4 x 6 grid
FONT = {'P': ['00-06', '06-36', '36-45-44-33', '33-03'], 'A': ['00-04-26-44-40', '02-42'], 'C': ['45-36-16-05-01-10-30-41'], 'I': ['10-30', '16-36', '20-26'],
        'F': ['00-06', '06-46', '03-33'], 'E': ['46-06-00-40', '03-33'], 'N': ['00-06-40-46'], 'T': ['06-46', '26-20'], 'R': ['00-06-36-45-44-33-03', '23-40'],
        'L': ['06-00-40']}

def text(F, s, u, z, height, v, col, mat, pitch=None, weight=.11):
    """Letters standing in the plane v of a Frame, reading along u, seen from the -v side or +v (their strokes are square bars)."""
    sx = height*.6/4; sz = height/6; pitch = pitch or height*.78; r = height*weight*.7
    for i, c in enumerate(s):
        for line in FONT.get(c, []):
            pts = [(u+i*pitch+int(p[0])*sx, z+int(p[1])*sz) for p in line.split('-')]
            for (a, za), (b, zb) in zip(pts, pts[1:]):
                e = np.subtract((b, zb), (a, za)); e = e/np.linalg.norm(e)*r*.6
                F.tube((a-e[0], v, za-e[1]), (b+e[0], v, zb+e[1]), r, col, mat)

def storeys(m, ring, z0, z1, fh, glass, band, bh, out=.25, lit=(236, 204, 150), share=.08, gmat=1, lmat=3, bmat=0, rng=None, bay=4., sill=None):
    """A tower storey by storey: ring(z) -> corners (anticlockwise); glass walls, a floor band standing `out` proud, a few lit panes."""
    rng = rng or np.random.default_rng(int(z1))
    zs = np.arange(z0, z1-fh*.5, fh)
    for z in zs:
        p, q = ring(z), ring(min(z+fh, z1)); top = min(z+fh, z1)
        for i in range(len(p)):
            j = (i+1) % len(p); d = p[j]-p[i]; l = float(np.linalg.norm(d))
            if l < .05: continue
            d /= l; n = np.array([d[1], -d[0]])
            m.quad((*p[i], z), (*p[j], z), (*q[j], top), (*q[i], top), glass(z) if callable(glass) else glass, gmat, (*n, 0))
            for k in range(int(l//bay)):
                if rng.random() < share: panel(m, p[i], d, n, k*bay+.3, (k+1)*bay-.3, z+bh+.2, top-.3, lit, lmat, .06)
            a, b = p[i]+n*out, p[j]+n*out
            m.quad((*a, z), (*b, z), (*b, z+bh), (*a, z+bh), band, bmat, (*n, 0))
            if out > .1:
                m.quad((*p[i], z+bh), (*p[j], z+bh), (*b, z+bh), (*a, z+bh), band, bmat, UP)
                m.quad((*p[i], z), (*p[j], z), (*b, z), (*a, z), band, bmat, (0, 0, -1))
TOWER = lambda: Mesh(('frame', .6, .15, None), ('glass', .1, .55, None), ('metal', .45, .5, None), ('lit', .6, 0, (1., .76, .45)), ('beacon', .5, 0, (1.5, .05, .02)))
