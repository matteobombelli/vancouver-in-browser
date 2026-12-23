"""The Canada Line stations of Richmond and Sea Island (YVR's own is in yvr-terminal/station.py): platforms, roofs on ribs, glass halls. Roof outlines and heights read off the scan; Capstan opened after it and is drawn after its neighbours.
usage: .venv/bin/python landmarks/canada-line-stations/build.py [slug ...]   -> one landmark a station (landmark.json in landmarks/<slug>)"""
import sys, pathlib, numpy as np, shapely.ops; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
MATS = [('glass', .12, .35, None), ('steel', .45, .4, None), ('cast', .9, 0, None), ('membrane', .8, 0, None), ('oak', .7, 0, None), ('lamp', .5, 0, (1.4, 1.3, 1.1)), ('sidewalk', .92, 0, None), ('paint', .8, 0, None), ('hall', .12, .35, (.24, .2, .14))]; HALL = 8
CONC, EDGE, FRAME, GLASS, WHITE, WOOD = (170, 167, 159), (186, 183, 175), (146, 152, 156), (66, 86, 92), (222, 224, 223), (202, 158, 104)
quad = lambda m, A, t0, t1, v0, v1, z, col, mat, up=1: m.quad(A(t0, v0, z), A(t1, v0, z), A(t1, v1, z), A(t0, v1, z), col, mat, (0, 0, up))
rect = lambda A, t0, t1, v0, v1: shapely.Polygon([A(t0, v0), A(t1, v0), A(t1, v1), A(t0, v1)])
def plat(m, A, t0, t1, v0, v1, z, edges=(1, 0), feet=True):
    """Platform slab with a yellow line at the track side(s); edges: is v0 / v1 a track side."""
    block(m, rect(A, t0, t1, v0, v1), z-.9, z, wall=CONC, para=0, roof=(176, 173, 166), rmat='sidewalk')
    for on, v, s in ((edges[0], v0, 1), (edges[1], v1, -1)):
        if on: quad(m, A, t0, t1, v+s*.12, v+s*.75, z+.012, (226, 186, 40), 'paint')
        else: L = t1-t0; q = lambda u, w, c, k, o=0.: m.quad(A(t0, v+o, u), A(t1, v+o, u), A(t1, v+o, w), A(t0, v+o, w), c, k); [glazed(m, A, t0, t1, v+s*.12, z, z+2.3, f) for f in (-s, s)]
    c = A((t0+t1)/2, (v0+v1)/2); g = ground(*c)
    if feet and z-g > 3:
        for t in np.arange(t0+3, t1-1, 9.): p = A(t, (v0+v1)/2); m.tube((*p, g-.5), (*p, z-1.7), .5, .5, CONC, 'cast', 8); m.tube((*A(t, v0+.4), z-1.3), (*A(t, v1-.4), z-1.3), .5, .5, CONC, 'cast', 4)
def glazed(m, A, t0, t1, v, z0, z1, side, bay=2.4, mat=HALL):
    a, b = np.array(A(t0, v)), np.array(A(t1, v)); L = np.hypot(*(b-a)); d = (b-a)/L; n = np.array([d[1], -d[0]])
    if L > .2: curtain(m, *((a, d, n) if side > 0 else (b, -d, -n)), 0, L, z0, z1, GLASS, FRAME, bay, (z1-.05,), .06, .1, mat, 'steel')
def ribs(m, A, ts, v0, v1, vs, zp, h, lamps=True):
    """Steel ribs under a roof h(t, v) from v0 to v1 on forked posts at vs."""
    for t in ts:
        for v in vs: f = (zp+h(t, v))/2+.4; m.tube(A(t, v, zp), A(t, v, f), .15, .15, WHITE, 'steel', 8); [m.tube(A(t, v, f), A(t, v+s*min(1.9, (v1-v0)/3), h(t, v+s*min(1.9, (v1-v0)/3))-.35), .1, .08, WHITE, 'steel', 6) for s in (-1, 1)]
        m.tube(A(t, v0+.3, h(t, v0+.3)-.42), A(t, v1-.3, h(t, v1-.3)-.42), .13, .13, WHITE, 'steel', 6)
    for a, b in zip(ts[:-1], ts[1:]):
        for v in vs if lamps else (): c = (a+b)/2; z = h(c, v)-.5; quad(m, A, c-2, c+2, v-.09, v+.09, z, (255, 248, 236), 'lamp', -1)
LIDS = []
def hall(m, A, t0, t1, v0, v1, z):
    """Ticket hall at street level under the platform, open to the street in glass."""
    r = rect(A, t0, t1, v0, v1); g = min(ground(*p) for p in r.exterior.coords); LIDS.append(lambda: (quad(m, A, t0, t1, v0, v1, z+.7, (150, 147, 139), 'cast'), quad(m, A, t0, t1, v0, v1, z, (196, 194, 188), 'membrane', -1)))      # a lid and a ceiling: without them the sky shows through over the glass; laid after the card is written, so that "covers" stays as it was
    for (a, b, c, d) in ((t0, v0, t1, v0), (t1, v0, t1, v1), (t1, v1, t0, v1), (t0, v1, t0, v0)):
        p, q = np.array(A(a, b)), np.array(A(c, d)); L = np.hypot(*(q-p)); e = (q-p)/L; n = np.array([e[1], -e[0]]); s = shapely.Point(p+e*L/2+n).within(r); (p, e, n) = (q, -e, -n) if s else (p, e, n); curtain(m, p, e, n, 0, L, g-.3, z, GLASS, FRAME, 2.6, (g+2.7,), .08, .12, HALL, 'steel'); m.quad(*[(*(p+e*t+n*.16), w) for t, w in ((0, z), (L, z), (L, z+.7), (0, z+.7))], CONC, 'cast', (*n, 0))
def lift(m, A, t, v, z1, w=1.3): p = rect(A, t-w, t+w, v-w, v+w); g = ground(*A(t, v)); block(m, p, g-.3, z1, ((g+.2, z1-.5),), FRAME, GLASS, 1.3, .1, .05, mat='steel', gmat=HALL, deep=.04)
def steps(m, A, t0, z0, t1, z1, v, w=2.):
    """A closed stair between street and platform."""
    dz = lambda t: z0+(z1-z0)*(t-t0)/(t1-t0)
    m.quad(A(t0, v-w/2, z0), A(t1, v-w/2, z1), A(t1, v+w/2, z1), A(t0, v+w/2, z0), CONC, 'cast', (0, 0, 1)); m.quad(A(t0, v-w/2, z0-.4), A(t1, v-w/2, z1-.4), A(t1, v+w/2, z1-.4), A(t0, v+w/2, z0-.4), CONC, 'cast', (0, 0, -1)); n = np.array(A(0, 1))-np.array(A(0, 0))
    for s in (-1, 1): m.quad(A(t0, v+s*w/2, z0-.4), A(t1, v+s*w/2, z1-.4), A(t1, v+s*w/2, z1+1.1), A(t0, v+s*w/2, z0+1.1), (92, 112, 118), 'glass', (*(n*s), 0)); m.tube(A(t0, v+s*w/2, z0+1.1), A(t1, v+s*w/2, z1+1.1), .04, .04, FRAME, 'steel', 4)

def pair(m, a, b, zr, zp, sides=(-1, 1), inner=1., outer=12.3, slant=(0, 0), gate=1):
    """Two side platforms over the street, each under its own roof with a shallow trough along the middle (Aberdeen, Lansdowne; Brighouse and Capstan are kin)."""
    L, A = along(a, b); prof = [0, -.12, -.35, -.35, -.1, 0, .05]; vs = np.linspace(0, 1, 7)
    for s in sides:
        h = lambda t, v, s=s: zr+float(np.interp((abs(v)-inner)/(outer-inner), vs, prof)); P = lambda u, v, s=s: (*A(L*u, s*(inner+(outer-inner)*v)), h(0, inner+(outer-inner)*v)); surf(m, P, 1, 6, .28); v = sorted((s*3.75, s*(outer-1.6)))
        plat(m, A, 1, L-1, *v, zp, (s > 0, s < 0)); ts = np.linspace(3, L-3, 7); ribs(m, A, ts, *sorted((s*(inner+.1), s*(outer-.1))), [s*7.6], zp, h)
        for t in (9, 21, 33): quad(m, A, t, t+2.2, *sorted((s*8.6, s*9.1)), zp+.45, (150, 112, 74), 'oak')
        e = L-1 if gate > 0 else 1; g = ground(*A(e, s*7)); hall(m, A, *sorted((e, e-gate*13)), *sorted((s*4.4, s*(outer-1.2))), zp-1.6); lift(m, A, e-gate*15, s*(outer-3), zp+2.6); steps(m, A, e-gate*31, g, e-gate*17, zp, s*(outer-2.8))
def aberdeen(m): pair(m, (490065.4, 5447889.6), (490069.0, 5447935.6), 14.45, 9.75, outer=12.4)
def lansdowne(m): pair(m, (490053.7, 5446868.6), (490054.5, 5446914.4), 14.2, 9.6)
def capstan(m): pair(m, (490407.5, 5448512.5), (490433.5, 5448551.5), 15.0, 10.2, inner=1.4, outer=11.5)
def brighouse(m):
    L, A = along((490061.5, 5446130.2), (490062.5, 5446184)); h = lambda t, v: float(np.interp(v, [-2, 2, 5, 9, 15], [13.8, 13.65, 13.45, 13.75, 14.1])); surf(m, lambda u, v: (*A(L*u, -1.6+16.4*v), h(0, -1.6+16.4*v)), 1, 8, .3); zp = 9.4
    plat(m, A, 1, L-1, 1.9, 12.6, zp, (1, 0)); ribs(m, A, np.linspace(3, L-3, 8), -1.4, 14.6, (4.6, 11.2), zp, h); hall(m, A, 14, 40, 3, 13.4, zp-1.6); lift(m, A, 44, 11, 12.2); steps(m, A, 2, ground(*A(2, 9)), 13, zp, 8.5, 2.6); [quad(m, A, t, t+2.2, 7.4, 7.9, zp+.45, (150, 112, 74), 'oak') for t in (16, 26, 36)]
def bridgeport(m):
    L, A = along((490797, 5449186), (490832, 5449212)); h = lambda t, v: 20.0-(v-1)*.115; surf(m, lambda u, v: (*A(L*u, -7+16*v), h(0, -7+16*v)), 4, 6, .35); zp = 13.6; plat(m, A, -4, L+3, -3.4, 5.4, zp, (1, 1)); ribs(m, A, np.linspace(3, L-3, 6), -6.8, 8.8, (1,), zp, h)
    hall(m, A, 2, 32, -3.6, 5.6, 8.6); lift(m, A, 38, 1, 16.6); steps(m, A, 8, 8.6, 20, zp, 1, 2.6); p, q = A(-1, -8.5, 14.3), (490775.5, 5449216.5, 14.4); gallery(m, [(*p[:2], 14.0), q], 4, 3.2, mat='steel', lmat='steel', stands=True); [quad(m, A, t, t+2.2, .8, 1.3, zp+.45, (150, 112, 74), 'oak') for t in (6, 24, 30)]
    g = ground(*A(16, 1)); block(m, rect(A, 0, 34, -5.5, 7.5), 8.4, 9.3, wall=CONC, para=0, roof=CONC, rmat='cast')
def templeton(m):
    zp = 3.3; T = lambda c, h, nu, nv: surf(m, lambda u, v: (lambda x: (*x, h(*x, u, v)))((1-u)*(1-v)*np.array(c[0])+u*(1-v)*np.array(c[1])+u*v*np.array(c[2])+(1-u)*v*np.array(c[3])), nu, nv, .32)
    T([(489325.5, 5449346), (489346, 5449350), (489354.5, 5449318), (489334, 5449313)], lambda x, y, u, v: 13.3-3.4*max(0, .3-u)**2/.09, 8, 2)
    T([(489311, 5449348), (489325.5, 5449351.5), (489330, 5449333), (489315.5, 5449331)], lambda *k: 11.5, 1, 1); T([(489318, 5449320), (489331, 5449322.5), (489336, 5449307.5), (489322, 5449304.5)], lambda *k: 11.45, 1, 1)
    T([(489325.5, 5449353), (489374, 5449362), (489376.5, 5449350), (489340, 5449344.5)], lambda x, y, u, v: float(np.interp(u, [0, .4, .62, 1], [11.6, 10.2, 8.5, 8.6])), 8, 1)
    T([(489305.5, 5449330.5), (489329, 5449336), (489330.5, 5449330.5), (489307.5, 5449325)], lambda *k: 8.1, 1, 1); T([(489308.5, 5449321.5), (489332, 5449327), (489333.5, 5449321.5), (489310.5, 5449316)], lambda *k: 8.05, 1, 1)
    L, A = along((489303, 5449322), (489352, 5449333.8))
    for v, e in (((-8.6, -4.2), (0, 1)), ((4.2, 8.6), (1, 0))): plat(m, A, 0, L, *v, zp, e); [m.tube(A(t, np.mean(v)+w, zp), A(t, np.mean(v)+w, 7.8 if t < 24 else 11.4), .16, .16, WHITE, 'steel', 8) for t in np.arange(4, L-2, 7) for w in (-1.2, 1.2)]
    for (a, b, c, d) in ((26, 40, -20, -9.2), (17, 30, 11, 22)): hall(m, A, a, b, c, d, 10.4)
    for t in np.arange(30, 46, 7.): [m.tube(A(t, v, 2.2), A(t, v, 13), .2, .2, WHITE, 'steel', 8) for v in (-12, 12)]
    for p, q, z in (((489372, 5449353), (489371, 5449358.5), 8.2), ((489361, 5449350.5), (489359.5, 5449356.5), 8.2), ((489349, 5449348), (489347.5, 5449354.5), 9.2)): [m.tube((*c, ground(*c)-.3), (*c, z), .16, .16, WHITE, 'steel', 8) for c in (p, q)]
    [quad(m, A, t, t+3, v-.1, v+.1, 7.7 if t < 20 else 12.8 if t > 26 else 9.6, (255, 248, 236), 'lamp', -1) for t in range(3, 44, 6) for v in (-6.4, 6.4)]
def seaisland(m):
    L, A = along((488456.5, 5448928.4), (488517.5, 5448927.6)); h = lambda t, v=0: 14.85-(4.6 if t > L/2 else 3.6)*abs(2*t/L-1)**2.2; w = lambda t: 6.6*(1-abs(2*t/L-1)**2.6*.86); surf(m, lambda u, v: (*A(L*u, (2*v-1)*w(L*u)), h(L*u)), 18, 2, .32); zp = 3.3
    plat(m, A, 6, L-4, -3.6, 3.6, zp, (1, 1)); [ribs(m, A, [t], -w(t), w(t), (0,), zp, h, False) for t in np.arange(8, L-5, 6.2)]; [quad(m, A, t, t+3, -.1, .1, h(t+1.5)-.8, (255, 248, 236), 'lamp', -1) for t in np.arange(10, L-9, 6.2)]; L2, B = along((488450.5, 5448928.5), (488458, 5448928.4)); hall(m, B, -6, 7, -5.6, 5.6, 6.9); block(m, rect(B, -6.6, 7.4, -6.2, 6.2), 6.9, 7.4, wall=WHITE, para=.2); [quad(m, A, t, t+2.2, -.3, .3, zp+.45, (150, 112, 74), 'oak') for t in (14, 26, 40)]
ALL = {'bridgeport-station': (bridgeport, 'Bridgeport Station', 490814, 5449199), 'capstan-station': (capstan, 'Capstan Station', 490420, 5448532), 'aberdeen-station': (aberdeen, 'Aberdeen Station', 490067, 5447912), 'lansdowne-station': (lansdowne, 'Lansdowne Station', 490054, 5446891), 'brighouse-station': (brighouse, 'Richmond-Brighouse Station', 490067, 5446157), 'templeton-station': (templeton, 'Templeton Station', 489336, 5449333), 'sea-island-centre-station': (seaisland, 'Sea Island Centre Station', 488487, 5448928)}
def viaduct(slug):
    """Plans of the raised track nearer to this station than to any other, so that the building step does not take it for long narrow houses."""
    import geopandas as gpd; r = gpd.read_parquet(ROOT/'data/work/vec/osm_rail.parquet').cx[486500:491520, 5445900:5450950]; r = r[(r['class'] == 'subway') & r.is_bridge.astype(str).eq('True')]; P = np.array([v[2:] for v in ALL.values()]); own = list(ALL).index(slug); out = []; kent = shapely.union_all([shapely.force_2d(g) for g in outlines('6651c2f1', '06c119f2').values()]).buffer(.5)      # two real substations far from these stations: one stays generic, one is drawn with yvr-station
    for l in (p for g in r.geometry for p in shapely.get_parts(shapely.force_2d(g))):
        for a in np.arange(0, l.length, 60.):
            s = shapely.ops.substring(l, a, min(a+60, l.length)); c = np.array(s.centroid.coords[0])
            if s.length > 2 and np.hypot(*(P-c).T).argmin() == own: out += [[[round(x, 1), round(y, 1)] for x, y in q.exterior.coords[:-1]] for q in shapely.get_parts(s.buffer(4.6, cap_style='flat').simplify(.5).difference(kent)) if q.geom_type == 'Polygon']
    return out
SUBS = {'brighouse-station': ('30e2a931', 6.), 'capstan-station': ('50074651', 6.6), 'templeton-station': ('e56d2d78', 8.3)}      # substations beside or under the track: roof heights from the scan (Brighouse, hidden by the track: assumed)
def substation(m, slug):
    """A plain walled house with two steel doors; its id goes into "replaces"."""
    if slug not in SUBS: return []
    (i, q), z = next(iter(outlines(SUBS[slug][0]).items())), SUBS[slug][1]; q = max(shapely.get_parts(shapely.force_2d(q)), key=lambda p: p.area).simplify(.3); g = ground(*q.representative_point().coords[0]); block(m, q, g-.4, z, (), (158, 156, 150), para=.5)
    c = np.array(shapely.geometry.polygon.orient(q).exterior.coords); k = np.hypot(*(c[1:]-c[:-1]).T).argmax(); d = (c[k+1]-c[k])/np.hypot(*(c[k+1]-c[k])); w = np.array([d[1], -d[0]])*.05; L = np.hypot(*(c[k+1]-c[k]))
    for t in (.3, .7): p = c[k]+d*L*t+w; m.quad((*(p-d*1.2), g), (*(p+d*1.2), g), (*(p+d*1.2), g+2.6), (*(p-d*1.2), g+2.6), (92, 98, 102), 'steel', (*w, 0))
    return [i]
for slug, (f, name, e, n) in ALL.items():
    if sys.argv[1:] and slug not in sys.argv[1:]: continue
    m = Mesh(*MATS); f(m); smooth(m, 35, ('membrane', 'oak'), roofs=True); (ROOT/'landmarks'/slug).mkdir(exist_ok=True)
    out = [i for i, g in outlines('b29acc24', '0a6eba33').items() if slug == 'capstan-station']+substation(m, slug); card(slug, name, e, n, 70, out, covers=plan(m)+viaduct(slug)); [f() for f in LIDS]; LIDS.clear(); m.write(slug, f'{e//1500*1500}_{n//1500*1500}')
