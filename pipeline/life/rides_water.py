"""Everything that floats and moves, as trips for pipeline/life/rides.py. Real: the routes and docks of SeaBus, the Bowen Island and Horseshoe Bay ferries, the False Creek ferries and the Queensborough ferry; where ships anchor; of SeaBus also the 12 minutes, the minutes of departure and how many sail in each hour (TransLink's timetable).
Invented: the other timetables, every pleasure boat, tug and rower."""
import numpy as np, geopandas as gpd, shapely
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from pipeline.common.grid import WORK
from pipeline.life.rides_cast import lines_of
from pipeline.life.rides_folk import cards
from pipeline.life.rides_move import Timed, go
from pipeline.life.rides_sea import Sea, even, soft
LEVEL, WIND = .29, 295.                            # the drawn sea; where the wind comes from (degrees)
SIZE = dict(seabus=(34., 12.5), bowen=(96., 21.2), ship=(139., 26.8), taxi=(6.8, 2.6), aqua=(8.6, 3.), quay=(12., 3.6), yacht=(11.5, 3.5), motor=(9., 3.1), cruiser=(14., 4.3), tug=(18., 6.6), barge=(64., 16.), eight=(18.6, 5.), dragon=(12.4, 2.2), kayak=(4.8, 1.5), board=(3.4, 1.4), pilot=(14., 4.4), bulker=(190., 30.), tender=(3.5, 1.6), launch=(6.2, 2.3), sloop=(10., 3.2))       # length, width with oars and paddles
def sailings():
    """TransLink's SeaBus on a weekday -> seconds across, second of the hour at which one leaves Waterfront in the morning, {rhythm: 1 in the hours in which such a boat sails, else 0}."""
    g = gpd.read_parquet(WORK/'vec/gtfs_lines.parquet'); g = g[g['mode'].eq('ferry')]; n = g[g.to.str.contains('Lonsdale')].iloc[0]; h = np.array(n.hour); s = np.array(n.starts); return float(n['at'][-1]), float(s[s >= 8*3600][0] % 600), {'seabus': (h > 0).astype(int).tolist(), 'seabus 15': ((h > 2) & (h < 5)).astype(int).tolist(), 'seabus 10': (h > 4).astype(int).tolist()}
CROSS, FIRST, SAIL = sailings()
class Course:
    """A way on the water: like rides_track.Track, only flat."""
    def __init__(s, p): s.p = np.asarray(p, float); s.d = np.r_[0, np.cumsum(np.hypot(*np.diff(s.p, axis=0).T))]; s.y = np.full(len(s.p), LEVEL); s.deep = np.zeros(len(s.p), bool)
class Boat(Timed):
    """One course again and again, every `T` seconds (T divides 3600): legs as a rides_rail.Trip. gang: what goes along it, [(kind, metres before the middle)]."""
    def __init__(s, name, gang, legs, T, busy='leisure', least=0., paint=0): s.name, s.gang, s.legs, s.T, s.doors, s.busy, s.least, s.paint = name, gang, legs, T, [], busy, least, paint; s.long, s.every = SIZE[gang[0][0]][0], T
def ring(p, over): return Course(soft(np.r_[p, p[:1]], over, closed=True))
def round_(name, kind, p, T, over=10., **o):
    """A loop at an even speed."""
    c = ring(np.asarray(p, float), over); L = c.d[-1]; return Boat(name, kind if isinstance(kind, list) else [(kind, 0.)], [(c, 1, np.array([[0, 0, L/T], [T, L, L/T]]))], T, **o)
def turn(a, d): a = np.radians(a); return np.array([np.sin(a), np.cos(a)])*d
def beside(p, off):
    """A line moved to its right by off (a number, or one for each point)."""
    t = np.gradient(p, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; return p+np.c_[t[:, 1], -t[:, 0]]*np.reshape(off, (-1, 1))
def level(r, n): return uniform_filter1d(minimum_filter1d(r, n), n)          # evened out, never more than there was
def shuttle(sea, name, kind, stops, T, boats, wait=40., top=3.1, apart=5., berth=0., **o):
    """There and back through the docks, keeping to the right, a turn at either end. `boats` of them, evenly spread. They go no faster than they must, so that nobody lies at a dock for long; what is left is shared by all stops. berth: metres along the dock from its middle, one line beside the other."""
    half = SIZE[kind][1]/2+.8; P = sea.way(stops, half, shy=22.); P, d = even(P, 3.); room = sea.room(P); keep = level(np.minimum(np.maximum(room-half-1.5, 0), apart), 7); c = ring(np.r_[beside(P, keep), beside(P[::-1], keep[::-1])], 4.); g = shapely.LineString(c.p); L = c.d[-1]
    at = shapely.distance(shapely.points(c.p)[:, None], shapely.points(np.asarray(stops, float))[None]); n = len(c.p); mid = n//2; S = []
    for j in range(len(stops)):
        for a, b in (((0, mid), (mid, n)) if 0 < j < len(stops)-1 else ((n//4, 3*n//4),) if j else ()): S.append((np.clip(c.d[a+at[a:b, j].argmin()]+berth, 0, L), wait))
    run = lambda v, w: go(c.p, c.d, 0., L, [(s, w) for s, _ in S], v, .35, .35, long=0); v = top; k = run(v, wait); assert k[-1, 0] < T-15, (name, k[-1, 0], T)
    while T-k[-1, 0] > wait+15 and v > (2. if top < 5 else 4.5): v -= .1; k = run(v, wait)
    if T-k[-1, 0] > wait+15: k = run(v, wait+(T-k[-1, 0]-wait)/(len(S)+1))
    elif T-k[-1, 0] < 12: k = run(v+.1, wait)
    k = np.r_[k, [[T, L, 0.]]]
    return Boat(name, [(kind, 0.)], [(c, 1, k)], T, **o), boats
def seabus(sea):
    """The boats lie in the slips of the two terminals (`berths` in their cards: e, n, heading out, side of the platform where one waits). After they arrive the doors of one side open and everybody gets off, then those of the other."""
    berth = {k: c['berths'] for k, c in cards('berths')}; out = []; busy = ('seabus', 'seabus 15', 'seabus 10'); starts = ([FIRST], [FIRST+900], [FIRST+600, FIRST+1200])
    for i in range(3):
        (*a, h, on), (*b, g, on_) = berth['seabus-terminal'][min(i, 1)], berth['lonsdale-quay'][min(i, 1)]; a, b, u, v = np.array(a), np.array(b), turn(h, 1), turn(g, 1)
        mid = even(sea.way([a+u*180, b+v*200], 50, shy=150.), 90.)[0][1:-1]; way = lambda side: soft(np.r_[[a, a+u*70, a+u*160], beside(mid, side*np.sin(np.linspace(0, np.pi, len(mid)))**.5), [b+v*180, b+v*70, b]], 40., 4.)
        up, down = Course(way(38.)), Course(way(-38.)[::-1]); o = dict(a=.12, side=.35, long=0); across = lambda c: min((go(c.p, c.d, 0, c.d[-1], top=v, **o) for v in np.arange(4.4, 7., .05)), key=lambda k: abs(k[-1, 0]-CROSS))
        boat = Boat('SeaBus', [('seabus', 0.)], fill([(up, 1, across(up)), (down, 1, across(down))], 1800., 2), 1800., busy[i], paint=i)      # half an hour there and back: every boat rests 3 minutes at either dock; one sails every half hour, two every 15 minutes, three every 10 (SAIL)
        for (_, _, k), side in zip(boat.legs, (on_, on)): t0, t1 = k[-2:, 0]; boat.doors += [(t0+5, t0+64, side), (t0+68, t1-9, -side)]          # it comes in bow first: what is right on the way out is left now
        out.append((boat, starts[i]))
    return out
def ferries(sea):
    out = seabus(sea); st = gpd.read_parquet(WORK/'vec/osm_route_stops.parquet').set_index('id'); r = gpd.read_parquet(WORK/'vec/osm_routes.parquet'); docks = lambda i: [(st.geometry[s].x, st.geometry[s].y) for s in r.stops[i] if s in st.index]
    # the Bowen Island ferry, from the third berth at Horseshoe Bay, which is drawn empty
    q = np.array([[480248., 5469323.], [480247., 5469420.], [480250., 5469560.], [480262., 5469760.], [480150., 5470060.], [479860., 5470240.], [479450., 5470300.], [478600., 5470250.], [477400., 5470260.], [476700., 5470330.]]); c = Course(soft(q, 60., 6.)); k = dict(top=7.2, a=.08, side=.12)
    out.append((Boat('Bowen Island ferry', [('bowen', 0.)], fill([(c, 1, go(c.p, c.d, 0, c.d[-1], **k)), (c, -1, go(c.p, c.d, c.d[-1], 0, **k))], 3600., 2), 3600., 'bus', .2), [0.]))
    # the big ferry of the western berth, if its hull (shapes.ts: ferry) fits between what is drawn there, looked at in cells of 1 m. It lies 6 m out from the ramp: further in, its end would stand in the wing walls
    berth = np.array([480341.2, 5469384.6])+turn(11.32, 6)+turn(101.32, 1.5); L, B = SIZE['ship']; q = np.arange(-L/2+2, L/2-1, 2.5); hull = B/2*(1-(1-np.minimum((1-np.abs(q)*2/L)/.55, 1))**2.2); gap = (Sea((*(berth-250), *(berth+250)), 1).room(berth+np.array([turn(11.8, x) for x in q]))-hull).min(); print(f'  Nanaimo ferry: {gap:.1f} m of room beside its hull in the berth')
    if gap > .2:
        q = np.r_[[berth, berth+turn(11.8, 130), berth+turn(8, 330)], np.array([[480200., 5470040.], [479900., 5470160.], [479300., 5470120.], [478650., 5469830.], [477200., 5468300.], [474500., 5465600.], [471500., 5464300.]])]; c = Course(soft(q, 90., 8.)); k = dict(top=10.3, a=.06, side=.1); out.append((Boat('Nanaimo ferry', [('ship', 0.)], fill([(c, -1, go(c.p, c.d, c.d[-1], 0, **k)), (c, 1, go(c.p, c.d, 0, c.d[-1], **k))], 3600., 1), 3600., 'bus', .2), [900.]))
    for i, name, kind, T, n in ((208, 'False Creek ferry to Science World', 'taxi', 3600, 3), (212, 'False Creek ferry to the Maritime Museum', 'taxi', 1200, 1), (214, 'False Creek ferry across to the Aquatic Centre', 'taxi', 600, 1), (210, 'Aquabus', 'aqua', 3600, 3), (273, 'Q to Q ferry', 'quay', 1200, 1)):
        b, n = shuttle(sea, name, kind, docks(i), T, n, top=5.5 if kind == 'quay' else 3.4, apart={208: 5., 212: 9., 214: 5., 210: 14., 273: 5.}[i], berth={212: 13., 214: -13., 210: 14.}.get(i, 0.), busy='leisure', least=.25, paint=len(out)); out.append((b, [T*j/n for j in range(n)]))
    return out
def fill(legs, T, stops):
    """Lay legs one after the other, the time that is left shared out as rests at the end of the first `stops` legs."""
    left = T-sum(k[-1, 0] for _, _, k in legs); assert left > 60, left; t, out = 0., []
    for i, (c, d, k) in enumerate(legs): k = k.copy(); k[:, 0] += t; rest = left/stops if i < stops else 0; k = np.r_[k, [[k[-1, 0]+rest, k[-1, 1], 0]]] if rest else k; t = k[-1, 0]; out.append((c, d, k))
    return out
def anchored():
    """What lies still: ships at anchor in English Bay and in the harbour, yachts near the shore, seaplanes at their floats in Coal Harbour, salmon boats off the Capilano: [(kind, e, n, heading, look)]. Places after the charted anchorages and the drawn floats, ships invented."""
    return [('float', e, n, h, i) for i, (e, n, h) in enumerate([(491538, 5459816, 9), (491559, 5459809, 9), (491490, 5459823, 12), (491486, 5459801, 12), (491469, 5459827, 15), (491415, 5459809, 12), (491395, 5459819, 15)])]+[(k, e, n, h, i) for i, (k, e, n, h) in enumerate([('launch', 488700, 5463060, 240), ('motor', 488880, 5462950, 205), ('launch', 488520, 5463190, 262), ('launch', 488330, 5463110, 228), ('motor', 488040, 5463290, 250), ('launch', 490380, 5462370, 100), ('launch', 492010, 5461830, 70)])]+[('bulker', e, n, h, i) for i, (e, n, h) in enumerate([(486750, 5459950, 284), (485900, 5460700, 288), (487250, 5461150, 281), (485050, 5459700, 286), (484450, 5460900, 290), (486300, 5461900, 283), (483500, 5460050, 287), (495350, 5460450, 262), (492500, 5461480, 285), (494650, 5461080, 268), (493750, 5460330, 276), (496450, 5460720, 262)])]+[('sloop', e, n, h, i) for i, (e, n, h) in enumerate([(488560, 5458930, 280), (488700, 5459080, 285), (489000, 5459010, 290), (488820, 5458860, 278), (487300, 5458330, 285), (487450, 5458440, 280), (491930, 5457925, 262), (491700, 5457790, 255), (480650, 5469900, 200), (504480, 5463850, 190), (504600, 5463750, 185)])]
def moorings():
    """What the anchored ones need as they swing, as polygons (map)."""
    out = []
    for k, e, n, h, _ in anchored(): L, w = SIZE.get(k, (13., 15.)); pad = 30 if L > 50 else 8; u, v = turn(h, L/2+pad), turn(h+90, w/2+1.5*pad); c = np.array([e, n]); out.append(shapely.Polygon([c+u+v, c+u-v, c-u-v, c-u+v]))
    return out
def leisure(sea, rng):
    """Yachts, motor boats, tugs, rowers, paddlers."""
    out = []; add = lambda b, at=None: out.append((b, at))
    def sail(e, n, size, T, i, hand):          # smaller where the shore is near
        while sea.room(even(np.array(tack(e, n, size, hand)), 10.)[0]).min() < 14 and size > 120: size *= .92
        return round_('yacht', 'yacht', even(np.array(tack(e, n, size, hand)), 25.)[0][:-1], T, 11., paint=i)
    def tack(e, n, size, hand):          # up to the wind on one tack, then the other, and back before it; never nearer to it than 44 degrees
        a, b = WIND+hand*46, WIND-hand*46; p0 = np.array([e, n], float); p1 = p0+turn(a, size); p2 = p1+turn(b, size*(.7+.4*((e*.618+n*.314) % 1))); p3 = p2+turn(WIND+180-hand*28, size*.7); return [p0, p1, p2, p3, p0]
    for i, (e, n, size, T) in enumerate([(486600, 5458700, 900, 1800), (487500, 5458650, 700, 1200), (485700, 5458900, 1000, 1800), (488300, 5459500, 800, 1200), (488350, 5460500, 620, 1200), (487900, 5461600, 800, 1800), (485200, 5461500, 1000, 1800), (484600, 5459100, 900, 1800), (487900, 5459050, 560, 900), (486300, 5459150, 640, 1200), (488700, 5459000, 500, 900), (487050, 5462250, 700, 1200), (483900, 5462300, 1100, 1800)]): add(sail(e, n, size, T, i, 1 if i % 2 else -1))
    def tour(name, kind, points, T, half, off=0., over=None, at=None, **o):          # there and back, or round, by water through these places
        p = sea.way(points, half, shy=40.); q = soft(p, max(off, 8.), 6.) if off else even(p, 6.)[0]
        if off: r = level(np.minimum(np.maximum(sea.room(q)-half, 0), off), 11); q = np.r_[beside(q, r), beside(q[::-1], r[::-1])]
        add(round_(name, kind, q, T, over or min(4+half, 30), **o), at)
    ring_ = lambda p: list(p)+[p[0]]
    tour('motor boat', 'motor', [(489650, 5458500), (488600, 5459300), (487800, 5462500), (489900, 5462450), (491500, 5461300)], 3600, 14, 40, paint=0); tour('cruiser', 'cruiser', [(490850, 5460120), (491900, 5460700), (490600, 5461900), (488300, 5462900), (485300, 5463400)], 3600, 14, 45, paint=1)
    tour('motor boat', 'motor', [(504100, 5463950), (504750, 5463600), (504700, 5462500), (504250, 5461300), (503800, 5460600), (501500, 5460900)], 1800, 14, 45, paint=2); tour('cruiser', 'cruiser', ring_([(492600, 5460300), (495000, 5460800), (497000, 5460500), (494800, 5460000)]), 1200, 25, paint=3); tour('motor boat', 'motor', [(495700, 5450150), (499000, 5449250), (500500, 5448150)], 1800, 12, 20, paint=4); tour('motor boat', 'launch', [(501300, 5447560), (502900, 5448150), (503600, 5449080)], 900, 12, 24, paint=2); tour('motor boat', 'motor', ring_([(481200, 5470900), (480700, 5470300), (479600, 5470700), (480400, 5472300)]), 900, 25, paint=5); tour('motor boat', 'motor', ring_([(484300, 5463800), (486500, 5463300), (487900, 5463250), (485600, 5462700)]), 900, 25, paint=6)
    # the inner harbour, busy at any time of the day
    for name, kind, p, T, i in (('motor boat', 'motor', [(491900, 5460350), (493000, 5461150), (492100, 5461900), (491100, 5461500)], 900, 1), ('motor boat', 'launch', [(491350, 5460180), (492150, 5460330), (492450, 5460950), (491650, 5460750)], 600, 3), ('cruiser', 'cruiser', [(493050, 5459950), (494500, 5460700), (493950, 5461500), (492900, 5460900)], 1200, 2), ('yacht under motor', 'sloop', [(494300, 5459900), (496000, 5460150), (495700, 5460900), (494000, 5460800)], 1800, 1), ('motor boat', 'launch', [(493100, 5461500), (494100, 5461450), (493600, 5460950)], 600, 0), ('motor boat', 'motor', [(490900, 5462150), (489900, 5462350), (488700, 5462950), (489500, 5462750)], 900, 2), ('yacht under motor', 'sloop', [(492250, 5460050), (492700, 5460500), (492350, 5461200), (491850, 5460750)], 1200, 4), ('motor boat', 'motor', [(492800, 5460150), (493450, 5460450), (493150, 5461250), (492550, 5460850)], 720, 5), ('motor boat', 'launch', [(491500, 5460230), (491880, 5460560), (492020, 5460200)], 600, 6)): tour(name, kind, ring_(p), T, 20, paint=i, at=[0., T/3, T*2/3] if T > 700 else [0., T/2])
    for e, n, size, T, i in ((493300, 5461350, 420, 900, 3), (494100, 5461500, 380, 900, 5), (491900, 5460900, 380, 900, 0), (495900, 5460250, 330, 900, 2), (489300, 5459450, 420, 900, 1), (488000, 5460000, 700, 1200, 4), (492750, 5460650, 330, 900, 6), (493650, 5460750, 300, 900, 7), (492250, 5460400, 260, 720, 8)): add(sail(e, n, size, T, i, 1 if i % 2 else -1), [0., T/2])
    # off the shores from which one looks at the harbour and the bay (place, way one looks): two small rounds each, so that the near water is never empty
    for i, (e, n, h) in enumerate([(492000, 5459650, 350), (492530, 5459560, 335), (493300, 5459450, 350), (493850, 5461800, 205), (491750, 5460900, 75), (491780, 5460850, 155), (489500, 5463000, 125), (486800, 5463900, 190), (489650, 5459250, 262), (489600, 5459400, 300), (488650, 5458300, 335), (486500, 5457900, 0), (484800, 5458300, 10), (489000, 5460500, 270), (488300, 5461500, 290), (495000, 5461400, 200), (487700, 5458100, 350), (485600, 5458100, 5)]):
        for j, (name, kind) in enumerate(((('cruiser', 'cruiser'), ('motor boat', 'motor'), ('tug', 'tug'), ('motor boat', 'launch'))[i % 4], ('yacht under motor', 'sloop'))):
            m = np.array([e, n])+turn(h, 380+130*j)+turn(h+90, 300*j-150); tour(name, kind, ring_([tuple(m+turn(h+90, (210+30*(i % 4))*np.sin(a))+turn(h, (125-15*(i % 3))*np.cos(a))) for a in np.arange(0, 6, np.pi/4)]), 450, 14, paint=i+j, at=[0., 225.])
    tour('yacht under motor', 'sloop', [(491300, 5460180), (492000, 5461250), (490700, 5461950), (489500, 5462500)], 3600, 14, 60, paint=0); tour('yacht under motor', 'sloop', [(489000, 5459100), (489650, 5458600), (490050, 5458200), (490350, 5457750), (491150, 5457510), (491900, 5457800)], 1800, 8, 10, paint=3); tour('motor boat', 'launch', [(489300, 5458900), (489850, 5458420), (490250, 5457850), (490900, 5457420), (491600, 5457680)], 1800, 8, 16, paint=1)
    for i, p in enumerate(([(490150, 5460300), (490800, 5460330), (491350, 5460200)], [(491650, 5460600), (491800, 5461200), (491550, 5461500)], [(490500, 5460250), (490950, 5460380), (491500, 5460420)])): tour('kayak', 'kayak', p, 1800, 5, 12+8*i, 5., paint=i+1)
    tow = [('tug', 48.), ('barge', -10.)]
    tour('tug and barge', tow, [(493300, 5460750), (491800, 5461150), (490300, 5462150), (489300, 5462560), (487600, 5462700)], 3600, 40, 55, 45., least=.3, busy='bus'); tour('tug and barge', tow, [(496200, 5450130), (499000, 5449250), (500500, 5448150)], 3600, 20, 30, 24., least=.3, busy='bus', paint=1); tour('tug', 'tug', ring_([(494200, 5460900), (496600, 5460900), (497200, 5460350), (495000, 5460050)]), 1200, 25, paint=2, least=.3, busy='bus'); tour('tug', 'tug', [(505900, 5449350), (507000, 5450000), (508000, 5451200)], 1800, 20, 30, paint=3, least=.3, busy='bus')
    tour('rowing eight', 'eight', [(491250, 5460150), (491750, 5460350), (492300, 5460950), (491700, 5461250)], 1200, 14, 24, paint=0); tour('rowing eight', 'eight', [(491250, 5460130), (492050, 5460300), (492500, 5460700)], 900, 14, 40, paint=1)
    tour('dragon boat', 'dragon', [(492350, 5457980), (491950, 5457800), (491650, 5457690), (491200, 5457530), (490750, 5457480)], 1200, 7, 13, paint=0); tour('dragon boat', 'dragon', [(492300, 5457900), (491900, 5457760), (491150, 5457515)], 1200, 7, 26, paint=1)
    fc = [(492350, 5457850), (491500, 5457640), (490950, 5457400), (490500, 5457620), (490150, 5457960), (489900, 5458350)]; S = shapely.LineString(fc); part = lambda a, b: [tuple(q) for q in shapely.get_coordinates(shapely.line_interpolate_point(S, np.linspace(a, b, 6), normalized=True))]
    for i, (a, b, T, off) in enumerate([(0, .42, 3600, 20), (.05, .5, 3600, 34), (.3, .7, 3600, 24), (.45, .8, 3600, 17), (.62, 1, 3600, 28), (.02, .2, 1200, 42)]): tour('kayak', 'kayak', part(a, b), T, 5, off, 6., paint=i)
    dc = [(504080, 5464050), (504500, 5464150), (504720, 5463500), (504560, 5462900), (504300, 5462450)]
    for i, (k, p, T, off) in enumerate([('kayak', dc[:4], 3600, 26), ('kayak', dc[1:4], 3600, 48), ('kayak', dc[:3], 1800, 12), ('kayak', dc[2:], 3600, 20), ('board', dc[:2], 1800, 16), ('board', [(503980, 5463980), (504350, 5463900)], 1200, 24), ('kayak', [(487050, 5457900), (488000, 5458250), (488650, 5458500)], 3600, 40), ('board', [(486900, 5457880), (487500, 5457950)], 1800, 28), ('board', [(488150, 5458120), (488750, 5458420)], 1800, 30), ('board', [(491700, 5457700), (492150, 5457860)], 1200, 8), ('kayak', [(488900, 5458700), (489450, 5458900), (489500, 5459350)], 1800, 32), ('board', [(489480, 5459200), (489420, 5459420)], 900, 30), ('kayak', [(487200, 5463650), (488400, 5463500)], 3600, 30)]): tour('kayak' if k == 'kayak' else 'paddleboard', k, p, T, 5, off, 5., paint=i+6)
    tour('pilot boat', 'pilot', ring_([(489300, 5462500), (487500, 5461700), (486350, 5460350), (484900, 5460250), (484000, 5461500), (486500, 5462600)]), 1800, 60, least=.3, busy='bus')
    return out
