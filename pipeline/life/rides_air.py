"""What flies, as trips for pipeline/life/rides.py. Real: the runways, taxiways, the floats at Coal Harbour, the heliport, the ways in and out over First Narrows and the 3 degree approach. Invented: which aircraft, how many, the exact turns.
A course in the air has its length in three dimensions, and `tilt`: nose up and right wing down, degrees, at every point."""
import warnings, numpy as np, geopandas as gpd, shapely
from scipy.ndimage import gaussian_filter1d
from pipeline.common.grid import WORK
from pipeline.life.rides_cast import Drawn, world
from pipeline.life.rides_move import Timed, bend, thin
from pipeline.life.rides_sea import soft
from pipeline.life.rides_track import net, way
from pipeline.life.rides_water import LEVEL, turn
G = 9.81
class Air:
    def __init__(s, p, y, pitch=0., speed=70., step=5.):
        flat = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s.p, s.y = np.asarray(p, float), np.asarray(y, float); s.flat = flat; s.d = np.r_[0, np.cumsum(np.sqrt(np.diff(flat)**2+np.diff(s.y)**2))]; s.deep = np.zeros(len(p), bool)
        k = bend(s.p, flat, 120.); v = np.broadcast_to(speed, len(p)); bank = np.degrees(np.arctan(v*v*k/G)); bank = np.where(v > 25, np.clip(bank, -28, 28), 0); s.tilt = np.c_[np.broadcast_to(pitch, len(p)), gaussian_filter1d(bank, 12)]
class Flight(Timed):
    """One course flown once from end to end, every so often: like a rides_rail.Trip."""
    def __init__(s, name, kind, c, k, long, paint=0): s.name, s.gang, s.legs, s.T, s.doors, s.long, s.busy, s.least, s.paint = name, [(kind, 0.)], [(c, 1, k)], float(k[-1, 0]), [], long, 'flights', .15, paint
def travel(v, d, stops=()):
    """Knots for speeds v (m/s, over 0) at distances d, with rests [(index, seconds)] where v is 0."""
    t = np.r_[0, np.cumsum(2*np.diff(d)/np.maximum(v[1:]+v[:-1], .05))]; out, last = [], 0
    for i, w in [*sorted(stops), (len(d)-1, 0)]:
        if i > last: k = thin(np.c_[t[last:i+1], d[last:i+1], v[last:i+1]], .25); out.append(k if not out else k[1:])
        if w: out.append([[t[i]+w, d[i], 0.]]); t[i:] += w
        last = i
    return np.concatenate(out)
def ramp(v, d, up, down):
    """Speeds held to what can be reached by speeding up at `up` and braking at `down` m/s2 (numbers or arrays)."""
    V = v*v; h = np.diff(d); up, down = np.broadcast_to(up, len(d)), np.broadcast_to(down, len(d))
    for i in range(1, len(d)): V[i] = min(V[i], V[i-1]+2*up[i]*h[i-1])
    for i in range(len(d)-2, -1, -1): V[i] = min(V[i], V[i+1]+2*down[i]*h[i])
    return np.sqrt(V)
def line(*p, step=8., over=0.): q = soft(np.array(p, float), over or 1., step); return q
def airliner():
    """In from the east at 3 degrees to runway 26R, along the taxiways, and out over the sea from 26L -> Air, knots."""
    g = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet'); t = [q for q in g.geometry[g['class'].isin(['taxiway', 'taxilane'])] if q.geom_type == 'LineString']; E = net(t)
    north, south = np.array([[488119., 5449799.], [485354., 5450287.]]), np.array([[488518., 5447963.], [485070., 5448572.]]); u, w = (north[1]-north[0])/np.hypot(*(north[1]-north[0])), (south[1]-south[0])/np.hypot(*(south[1]-south[0]))
    roll = way(E, (486420, 5450099), (488518, 5447963), turn=.35); a = north[0]+u*np.dot(roll[0]-north[0], u)
    into = [north[0]-u*32000, north[0]-u*300, a]; out = [south[0]+w*40, south[0]+w*3000]; far = [south[0]+w*9000, south[0]+w*15000+turn(200, 1500), south[0]+w*24000+turn(200, 9000)]
    p = np.r_[soft(np.array(into), 1., 8.)[:-1], soft(roll, 14., 4.)[1:-1], np.r_[soft(np.array(out), 1., 8.)[:-1], soft(np.array([out[-1], *far]), 260., 12.)]]
    f = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; down = f[np.hypot(*(p-(north[0]+u*330)).T).argmin()]; start = f[np.hypot(*(p-out[0]).T).argmin()]
    A = shapely.box(484700, 5447700, 488900, 5450500); D = Drawn(A, ['airfield', 'terrain']); x = world(p); m = shapely.contains_xy(A, *p.T); h = np.full(len(p), np.nan); h[m] = D.down(x[m, 0], x[m, 1], 12.)[0]; ok = np.isfinite(h); h = np.interp(f, f[ok], h[ok]); h = np.minimum(h, 6)
    lift = start+1750; off = lambda s, r: np.where(s > 0, np.sqrt(s*s+r*r)-r, 0); glide = off(down+60-f, 260)*np.tan(np.radians(3)); climb = off(f-lift, 500)*.135; climb = 2400*(1-np.exp(-climb/2400)); y = gaussian_filter1d(h, 6)+glide+climb
    v = np.where(f < down, 71+np.clip((down-f-6000)/6000, 0, 1)*25, np.where(f < start, 10., 82+np.clip((f-lift)/6000, 0, 1)*60)); k = np.abs(bend(p, f, 24)); taxi = (f > down+1500) & (f < start); v = np.where(taxi, np.minimum(v, np.sqrt(.8/np.maximum(k, 1e-5))), v); i = int(np.searchsorted(f, start)); v[i] = 0; j = int(np.searchsorted(f, start-430)); v[j] = 0
    v = ramp(v, f, np.where(f > start-1, 1.9, .5), np.where(f < start-600, 1.9, .5)); v[(f > down) & (f < start) & (v < .4)] = .4; v[i] = v[j] = 0; v = np.where(f < down, np.maximum(v, 68), v)
    pitch = np.where(f < start, np.where(f < down, 2.8+3.2*np.exp(-((f-down)/160)**2), 6*np.clip(1-(f-down)/420, 0, 1)), 12*np.clip((f-lift+120)/260, 0, 1)-7*np.clip((f-lift-3000)/5000, 0, 1)); c = Air(p, y, gaussian_filter1d(pitch, 3), v); c.wheels = (down, lift); return c, travel(v, c.d, [(j, 14.), (i, 6.)])
def floatplane(dock, bay):
    """In over First Narrows, down on the harbour, to a dock at Coal Harbour; later out again the same way -> Air, knots. bay: a turn's width beside the dock, so that two planes don't share a way."""
    d = np.array(dock, float); inn = [(462000, 5461500), (476000, 5463600), (485500, 5463700), (489820, 5462520), (491700, 5460980), (492080, 5460640), (491980, 5460290), (491700, 5460010), d+turn(35, 70), d+turn(35, 14)+turn(305, 9)]; ex = [d+turn(35, 14)+turn(125, 9), d+turn(35, 70)+turn(125, 24), (491840, 5460040), (492330, 5460160), (492620+bay, 5460290), (492560+bay, 5460440), (489700, 5462640), (485800, 5463300), (478000, 5461200), (461000, 5458500)]
    a, b = soft(np.array(inn, float), 40., 8.), soft(np.array(ex, float), 40., 8.); near = soft(np.r_[a[-4:], [d+turn(35, 3)], b[:4]], 5., 1.5); p = np.r_[a[:-4], near, b[4:]]; q = np.r_[a[:-30], soft(p[len(a)-30:len(a)-4+len(near)+26], 6., 2.), b[30:]]; p = q
    f = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; at = lambda e, n, lo=0, hi=None: lo+np.hypot(*(p[lo:hi]-(e, n)).T).argmin(); half = at(*d); touch = f[at(491500, 5461140, 0, half)]; stop = f[half]; go_ = f[at(492560+bay, 5460440, half)]; lift = go_+430
    off = lambda s, r: np.where(s > 0, np.sqrt(s*s+r*r)-r, 0); y = LEVEL+off(touch-f, 90)*.075; y = np.minimum(y, 380.); up = 420*(1-np.exp(-off(f-lift, 150)*.125/420)); y = np.where(f > stop, LEVEL+up, y); y = LEVEL+np.maximum(gaussian_filter1d(y-LEVEL, 2), 0); y[(f > touch) & (f < lift)] = LEVEL
    v = np.where(f < stop, np.where(f < touch, 33+np.clip((touch-f-1500)/3000, 0, 1)*20, 3.2), np.where(f < go_, 3.2, 36+np.clip((f-lift)/3000, 0, 1)*18)); v = np.where((f > touch) & (f < go_), np.minimum(v, np.sqrt(.35/np.maximum(np.abs(bend(p, f, 14)), 1e-4))), v); v[half] = 0; v = ramp(v, f, np.where(f > go_, 1.9, .4), np.where(f < touch+500, 1.7, .4)); v[(v < .3) & (np.arange(len(f)) != half)] = .3
    fast = np.clip((v-4)/14, 0, 1); pitch = np.where(f < stop, np.where(f < touch, 1.5+3.5*np.exp(-((f-touch)/120)**2), 5*fast*np.clip(1-(f-touch)/500, 0, 1)), np.where(f < lift, 7*np.sin(np.pi*np.clip((v-3)/22, 0, 1)), 6-3*np.clip((f-lift-800)/2500, 0, 1))); c = Air(p, y, gaussian_filter1d(pitch, 3), v); c.wheels = (touch, lift); return c, travel(v, c.d, [(half, 710.)])  # so long that nobody takes off over one who has just come down
def helicopter():
    """From the south over English Bay and First Narrows to the heliport beside Waterfront, and back."""
    pad = np.array([492286., 5459353.]); near = [pad+turn(48, 25), pad+turn(48, 160), (492480, 5459900), (492250, 5460500), (491000, 5461650), (489850, 5462480), (488300, 5462800), (486300, 5461200), (484000, 5457500), (479500, 5450000), (476500, 5441000)]; one = soft(np.array([pad, *near], float), 45., 6.); m = len(one); p = np.r_[one[::-1], one[1:]]; f = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.abs(f-f[m-1]); D = Drawn(shapely.box(*(pad-12), *(pad+12)), ['landmarks', 'shoreworks', 'buildings', 'terrain']); x = world(pad[None]); h = D.down(x[:, 0], x[:, 1], 9.)[0][0]; h = LEVEL if not np.isfinite(h) else h
    y = h+7*np.clip((s-.2)/14, 0, 1)+260*(1-np.exp(-np.maximum(s-60, 0)*.13/260)); v = np.minimum(56, np.sqrt(.36+2*1.1*np.maximum(s-9, 0))); v[m-1] = 0; run = np.gradient(v)/np.maximum(np.gradient(f), 1e-6)*v; pitch = gaussian_filter1d(-np.clip(run*6, -8, 8)-2*np.clip(v/50, 0, 1), 4); c = Air(p, y, pitch, v); c.wheels = (f[m-1], f[m-1]); return c, travel(np.maximum(v, 0), c.d, [(m-1, 240.)]), h
DOCKS = [(491432., 5459862.), (491506., 5459853.)]
def flights():
    """-> [(Flight, [start seconds of every departure in the hour])]: whoever flies keeps 550 m from all others or 140 m over them (rides_check.py)."""
    out = []; c, k = airliner()
    for i, (kind, long, starts) in enumerate((('narrow', 37.6, [0, 720, 1440, 2160, 2880, 480, 1920, 3360]), ('prop', 32.8, [240, 1680, 2400, 1200]), ('wide', 62.8, [960, 2640, 3120]))): out.append((Flight('airliner', kind, c, k, long, i), starts))
    for i, d in enumerate(DOCKS): c, k = floatplane(d, i*60.); out.append((Flight('seaplane', 'float', c, k, 12.8, i), [i*120., i*120.+1200, i*120.+2400]))
    c, k, _ = helicopter(); out.append((Flight('helicopter', 'heli', c, k, 13.), [960.])); return out
