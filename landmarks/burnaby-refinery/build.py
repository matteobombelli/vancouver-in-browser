"""The process units of the Burnaby refinery on Burrard Inlet: columns, stacks, heaters, steel structures, fin-fan coolers, the cooling tower and the pipe racks that tie them together.
Place, height and girth of all of it are the 2022 scan's; what each vessel is for, its platforms and its pipes are invented.
usage: python landmarks/burnaby-refinery/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = Mesh(('paint', .6, .1, None), ('alu', .4, .5, None), ('steel', .6, .35, None), ('cast', .92, 0, None), ('lamp', .5, 0, (2.2, 1.7, 1.0)), ('pipe', .45, .4, None), ('glass', .1, .4, None), ('metal', .6, .1, None))
SILVER, GALV, GRID, RUST, TAN, WHITE_ = (178, 184, 186), (142, 148, 150), (112, 118, 120), (134, 112, 94), (190, 182, 164), (220, 224, 222); rng = np.random.default_rng(3); LAMPS = []
def lamp(e, n, z, far=False):
    b = .22; F = Frame(m, e, n, 0); F.box(-b, b, -b, b, z, z+.3, (255, 226, 170), 'lamp', bottom=True); LAMPS.append([round(float(e), 1), round(float(n), 1), round(float(z), 1)])
def vessel(e, n, r, high, col=SILVER, plat=3, sides=9, skirt=2.5):
    """A column: skirt, shell, domed head, ring platforms with rails, a pipe down its side and a ladder."""
    g = ground(e, n); z1 = g+high; lathe(m, (e, n), [(r*1.02, g-.5), (r, g+skirt)], TAN, 'paint', sides); lathe(m, (e, n), [(r, g+skirt), (r, z1-r*.8), (r*.8, z1-r*.3), (.02, z1)], col, 'alu', sides); a = rng.uniform(0, 6.28); u = np.array([np.cos(a), np.sin(a)])
    c = np.array([e, n])+u*(r+.35); m.tube((*c, z1-r*.4), (*c, g+1.5), .2, .2, WHITE_, 'pipe', 5); m.tube((*(np.array([e, n])+u*r*.5), z1-r*.2), (*c, z1-r*.4), .2, .2, WHITE_, 'pipe', 5); w = np.array([e, n])-u*(r+.3); m.tube((*w, g), (*w, z1), .12, .12, GALV, 'steel', 3)
    for z in np.linspace(g+high*.35, z1-r*.9, plat) if plat else ():
        k = 5; t = a+1+np.arange(k+1)*(4.6/k); q = r+1.1; X = lambda b, q, z: (e+q*np.cos(b), n+q*np.sin(b), z)
        for b0, b1 in zip(t, t[1:]): m.quad(X(b0, r, z), X(b1, r, z), X(b1, q, z), X(b0, q, z), GRID, 'steel', UP); m.quad(X(b0, r, z-.12), X(b1, r, z-.12), X(b1, q, z-.12), X(b0, q, z-.12), shade(GRID, .7), 'steel', (0, 0, -1)); m.quad(X(b0, q, z+.85), X(b1, q, z+.85), X(b1, q, z+1.05), X(b0, q, z+1.05), GALV, 'steel', (np.cos(b0), np.sin(b0), 0)); m.quad(X(b0, q, z-.12), X(b1, q, z-.12), X(b1, q, z+.1), X(b0, q, z+.1), GALV, 'steel', (np.cos(b0), np.sin(b0), 0))
    lamp(*X(t[4], q, z+1.6)) if plat else None
def stack(e, n, r, high, foot=0., col=(168, 166, 160), rings=2):
    g = ground(e, n); lathe(m, (e, n), [(r*1.35, g+foot-.5), (r, g+foot+(high-foot)*.35), (r*.92, g+high), (r*.6, g+high), (r*.6, g+high-1.5)], col, 'paint', 8)
    for z in np.linspace(g+foot+(high-foot)*.55, g+high-2.5, rings): lathe(m, (e, n), [(r, z), (r+1., z), (r+1., z+1.05)], GALV, 'steel', 8); lamp(e+r+1, n, z+1.3)
def structure(e, n, head, L, W, high, floors=4, bays=None, foot=0., fill=.35, col=GALV, gear=True, top_=True):
    """An open steel structure: posts, beams, floors of grating, braces, and drums and exchangers standing on the floors."""
    F = Frame(m, e, n, head); g = ground(e, n)+foot; h = high-foot; k, j = bays or (max(1, round(L/6)), max(1, round(W/6))); U, V = np.linspace(-L/2, L/2, k+1), np.linspace(-W/2, W/2, j+1); Z = [g+h*(i+1)/floors for i in range(floors)]
    for u in U:
        for v in V:
            if abs(u) > L/2-.1 or abs(v) > W/2-.1: F.box(u-.17, u+.17, v-.17, v+.17, g-.5, Z[-1], col, 'steel', top=False)
    for i, z in enumerate(Z):
        F.box(-L/2-.4, L/2+.4, -W/2-.4, W/2+.4, z-.3, z, GRID, 'steel', bottom=True)
        for a, b in (((-L/2-.3, -W/2-.3), (L/2+.3, -W/2-.3)), ((L/2+.3, -W/2-.3), (L/2+.3, W/2+.3)), ((L/2+.3, W/2+.3), (-L/2-.3, W/2+.3)), ((-L/2-.3, W/2+.3), (-L/2-.3, -W/2-.3))): m.tube(F.at(*a, z+1.05), F.at(*b, z+1.05), .05, .05, col, 'steel', 3);
        z_ = Z[i-1] if i else g; s = 1 if i % 2 else -1
        for v in (-W/2, W/2): m.tube(F.at(U[0], v*s, z_), F.at(U[1], v*s, z-.3), .08, .08, col, 'steel', 3)
        for u in (-L/2, L/2): m.tube(F.at(u, V[0], z_), F.at(u, V[1], z-.3), .08, .08, col, 'steel', 3)
        if i < floors-1 or top_: lamp(*F.xy(rng.choice(U), rng.choice((-W/2, W/2))), z-1)
        if gear and i < floors-1:
            for u in (U[:-1]+U[1:])/2:
                if rng.random() < .75:
                    r = rng.uniform(.7, 1.25); o = rng.uniform(-.25, .25)*W; c = [SILVER, WHITE_, TAN, RUST][rng.integers(4)]
                    if rng.random() < .5: m.tube(F.at(u-2.2, o, z+r+.3), F.at(u+2.2, o, z+r+.3), r, r, c, 'alu', 8, True); m.tube(F.at(u+2.2, o, z+r+.3), F.at(u-2.2, o, z+r+.3), r, r, c, 'alu', 8, True) if False else F.box(u-2.35, u-2.2, o-r, o+r, z+.3, z+.3+2*r, shade(c, .85), 'alu')
                    else: lathe(m, F.xy(u, o), [(r, z), (r, z+h/floors*.6), (r*.6, z+h/floors*.72), (.02, z+h/floors*.76)], c, 'alu', 8)
    n_ = floors-1                                                                  # a flight of stairs from floor to floor on one end
    for i in range(floors): a, b = (Z[i-1] if i else g), Z[i]; s = 1 if i % 2 else -1; m.quad(F.at(L/2+.5, -W/2*s*.8, a), F.at(L/2+1.4, -W/2*s*.8, a), F.at(L/2+1.4, W/2*s*.8, b), F.at(L/2+.5, W/2*s*.8, b), GRID, 'steel', UP); m.tube(F.at(L/2+1.4, -W/2*s*.8, a+1), F.at(L/2+1.4, W/2*s*.8, b+1), .05, .05, col, 'steel', 3)
def coolers(e, n, head, L, W, high, legs=True, fan=2.0, col=(196, 200, 198)):
    """Fin-fan coolers: a flat bank on legs with fan rings on top."""
    F = Frame(m, e, n, head); g = ground(e, n); z = g+high; F.box(-L/2, L/2, -W/2, W/2, z-1.9, z-.6, col, 'metal', bottom=True, topcol=GRID)
    if legs:
        for u in np.linspace(-L/2+.3, L/2-.3, max(2, round(L/6)+1)):
            for v in (-W/2+.3, W/2-.3): m.tube(F.at(u, v, g-.4), F.at(u, v, z-1.8), .16, .16, GALV, 'steel', 4)
            m.tube(F.at(u, -W/2+.3, g+.5), F.at(u, W/2-.3, z-2.2), .07, .07, GALV, 'steel', 3)
    a, b = max(1, round(L/(fan*2.35))), max(1, round(W/(fan*2.35)))
    for i in range(a):
        for j in range(b): c = F.xy(-L/2+L*(i+.5)/a, -W/2+W*(j+.5)/b); lathe(m, c, [(fan, z-.6), (fan*.94, z), (fan*.8, z-.1)], WHITE_, 'metal', 8); cylinder(m, c, fan*.8, z-.15, z-.12, (62, 68, 72), 'steel', 6)
def shed(e, n, head, L, W, high, col=(186, 192, 192), roof=(160, 166, 168), ridge=0.):
    F = Frame(m, e, n, head); g = min(ground(*F.xy(u, v)) for u in (-L/2, L/2) for v in (-W/2, W/2)); z = ground(e, n)+high; F.box(-L/2, L/2, -W/2, W/2, g-.5, z-ridge, col, 'metal', topcol=roof)
    if ridge: [m.quad(F.at(-L/2-.2, s*(W/2+.2), z-ridge), F.at(L/2+.2, s*(W/2+.2), z-ridge), F.at(L/2+.2, 0, z), F.at(-L/2-.2, 0, z), roof, 'metal', UP) for s in (-1, 1)]; [m.tri(F.at(s*L/2, -W/2, z-ridge), F.at(s*L/2, W/2, z-ridge), F.at(s*L/2, 0, z), col, 'metal', (*(F.u*s), 0)) for s in (-1, 1)]
    F.box(-L*.2, -L*.2+3.4, -W/2-.06, W/2+.06, g, g+3.4, (96, 104, 110), 'paint', top=False)
def heater(e, n, head, L, W, high, stacks=()):
    """A fired heater: a steel box with ribs over burners, a narrower convection bank and its stacks."""
    F = Frame(m, e, n, head); g = ground(e, n); F.box(-L/2, L/2, -W/2, W/2, g+2.2, g+high*.7, (156, 152, 144), 'metal', bottom=True); F.box(-L/2, L/2, -W/4, W/4, g+high*.7, g+high, (142, 140, 134), 'metal')
    for s in (-1, 1): m.quad(F.at(-L/2, s*W/2, g+high*.7), F.at(L/2, s*W/2, g+high*.7), F.at(L/2, s*W/4, g+high*.8), F.at(-L/2, s*W/4, g+high*.8), (150, 146, 138), 'metal', (*(F.v*s), 1))
    for u in np.linspace(-L/2, L/2, max(3, round(L/2.4)+1)): F.box(u-.12, u+.12, -W/2-.18, W/2+.18, g-.4, g+high*.7, (120, 120, 116), 'steel', top=False)
    F.box(-L/2-.9, L/2+.9, -W/2-.9, W/2+.9, g+high*.45, g+high*.45+.12, GRID, 'steel', bottom=True); lamp(*F.xy(L/2+.9, W/2+.9), g+high*.45+1.4)

rack_ = rack
def rack(m, pts, w, tiers, pipes, step=12, **k): rack_(m, pts, w, tiers, pipes, step, **k)
# --- pipe racks: middle lines, widths, from the west gate round to the east; heights read from the scan
rack(m, [(500750, 5460050), (500765, 5460088), (500784, 5460130), (500791, 5460144), (500812, 5460160), (500840, 5460182), (500862, 5460190), (500880, 5460191)], 8.5, (-2.3, 0), 6)
rack(m, [(500729, 5460067), (500757, 5460055), (500795, 5460043), (500828, 5460036), (500862, 5460030), (500893, 5460022), (500925, 5460007), (500958, 5459991), (500984, 5459979)], 9., (-2.6, 0), 7)
rack(m, [(500988, 5459982), (501000, 5460012), (501010, 5460038), (501021, 5460066)], 7.5, (-2.4, 0), 6)
rack(m, [(500835, 5460041), (500846, 5460076), (500858, 5460106), (500866, 5460116)], 4.5, (0,), 5)
rack(m, [(500862, 5460036), (500870, 5460060), (500875, 5460080)], 5.0, (-2, 0), 4)
rack(m, [(500914, 5460058), (500932, 5460054), (500952, 5460047), (500962, 5460040)], 9., (-2.6, 0), 6)
rack(m, [(500843, 5460165), (500862, 5460155), (500884, 5460147)], 9., (-2.2, 0), 6)
rack(m, [(500852, 5460150), (500845, 5460131), (500866, 5460118)], 2.2, (0,), 3, 6, brace=0)
rack(m, [(501021, 5460073), (501040, 5460065), (501058, 5460058)], 9., (-2.2, 0), 5)
rack(m, [(500947, 5460159), (500970, 5460141)], 4.5, (0,), 4); rack(m, [(500972, 5460120), (500964, 5460104)], 3.5, (0,), 4)
rack(m, [(500942, 5460164), (500971, 5460175), (500990, 5460165), (501022, 5460152), (501040, 5460159), (501055, 5460151)], 2.6, (0,), 3, 9, brace=0)
rack(m, [(501012, 5460026), (501033, 5460018)], 4., (0,), 3); rack(m, [(501004, 5460008), (501031, 5459988)], 4.5, (0,), 4); rack(m, [(500926, 5460030), (500915, 5460012)], 3.5, (0,), 3)
# --- structures with vessels, coolers on top
structure(500971.5, 5460054, 108, 25, 10, 31, 5); structure(500978.5, 5460042, 18, 13, 8, 18, 3); heater(500908, 5460060, 18, 15, 11, 30); structure(500912, 5460072, 108, 11, 7, 33, 5)
structure(500998, 5460090, 14, 19, 8, 22, 4); structure(500932, 5460129, 14, 17, 7, 19.5, 4); structure(500939, 5460016, 14, 17, 6.5, 27.5, 5); structure(500896, 5460094, 104, 13, 8, 19, 3); structure(500881, 5460084, 104, 13, 6, 14.5, 3)
structure(500926, 5460106, 104, 10, 6, 13, 2); structure(500792, 5460073, 20, 13, 7, 15.5, 3); structure(500914, 5460044, 14, 8, 6, 12, 2); structure(500889, 5460128, 104, 13, 6, 11, 2)
coolers(500798, 5460089, 150, 24, 8, 15.5); coolers(500905, 5460136, 114, 29, 10, 11.5); coolers(500983, 5460128, 16, 21, 11, 10.5); coolers(501012, 5460078, 14, 9, 10, 15.5); coolers(501000, 5460062, 14, 9, 9, 13.5); coolers(500941, 5460093, 14, 0.1, .1, 4) if False else None
# --- cooling tower: slatted timber sides, five fan stacks
F = Frame(m, 500763.5, 5460028.5, 113); g = min(ground(*F.xy(u, v)) for u in (-21, 21) for v in (-5, 5)); F.box(-21, 21, -5.5, 5.5, g-.5, g+1.2, CONC, 'cast'); F.box(-21, 21, -4.6, 4.6, g+1.2, g+18.6, (134, 124, 106), 'metal', topcol=(150, 146, 136))
for i in range(12): z = g+2.5+i*1.35; [m.quad(F.at(-21, s*4.65, z+.9), F.at(21, s*4.65, z+.9), F.at(21, s*5.6, z), F.at(-21, s*5.6, z), (158, 148, 128), 'metal', (*(F.v*s), .8)) for s in (-1, 1)]
for u in np.linspace(-21, 21, 6): F.box(u-.2, u+.2, -5.7, 5.7, g, g+18.6, (112, 104, 90), 'steel')
for i in range(5): lathe(m, F.xy(-16.8+8.4*i, 0), [(3.7, g+18.6), (3.2, g+20.4), (3.5, g+22.4), (3.2, g+22.4), (2.9, g+20.4), (2.9, g+19.6)], (176, 172, 162), 'paint', 12); cylinder(m, F.xy(-16.8+8.4*i, 0), 2.9, g+19.5, g+19.6, (50, 54, 56), 'steel', 10)
# --- buildings and small tanks among them
shed(500840, 5460099, 118, 15, 11, 5.6, ridge=1.); shed(500961, 5460086.5, 108, 23, 11, 10); shed(500959, 5460075, 108, 19, 7, 6.8); shed(500988.5, 5460070.5, 24, 13, 9, 9); shed(500872, 5460130, 114, 32, 9, 8.2); shed(500888, 5460121, 114, 11, 8, 15, TAN)
shed(500905, 5460036, 16, 17, 7.5, 12, WHITE_); shed(500926, 5460040, 14, 10, 10, 4.5); shed(500942, 5460098, 14, 10, 6, 3.4); shed(500807, 5460128, 116, 15, 7, 4, TAN); shed(500797, 5460124, 116, 11, 8, 4.6, TAN); shed(500819, 5460087, 16, 11, 5.6, 3.6); shed(500872, 5460058, 116, 16, 7, 3.6); shed(500934, 5460002, 14, 7, 6, 11, WHITE_); shed(500958, 5460026, 14, 6, 4, 6.5)
for e, n, r, h in ((500976.6, 5459995.5, 3.2, 6), (500984, 5459992.5, 3.1, 6), (500987, 5459999, 3.1, 6)): g = ground(e, n); tank(m, e, n, r, g, g+h, 'cone', g+h+.5, small=True)
for a, b, r in (((501034.5, 5460078), (501038, 5460090), 1.4), ((501038.5, 5460076.5), (501042, 5460088.5), 1.4), ((501036, 5460142), (501041, 5460156), 1.5), ((500960, 5460009), (500966, 5460006), 1.1), ((500776, 5460088), (500783, 5460112), 1.3)): bullet(m, a, b, r, ground(*a)+r+1.6)
# --- columns and stacks: (e, n, radius, height), read off the scan
for e, n, r, h, c in ((500973.7, 5460037.3, 1.9, 58, SILVER), (500900.3, 5460052.3, 1.7, 52, SILVER), (500879.7, 5460156.3, 1.5, 49.5, SILVER), (500956.3, 5460124.3, 2.3, 48.5, WHITE_), (500961.7, 5460062.7, 1.7, 46, SILVER), (500793.3, 5460099.7, 2.4, 43.5, SILVER), (500937.3, 5460135.3, 1.4, 42, SILVER),
        (500925.7, 5460062.3, 2.3, 41, WHITE_), (500930.3, 5460065.8, 1.6, 38, SILVER), (500953.3, 5460064.7, 2.6, 38, WHITE_), (500906.7, 5460116.3, 1.4, 36.5, SILVER), (500889.7, 5460096.3, 1.5, 36.5, SILVER), (501001.7, 5460099.3, 1.4, 36, SILVER), (501004.3, 5459978.7, 1.1, 35, TAN), (501018.3, 5460090.7, 2.0, 34, SILVER),
        (500942.3, 5460009.3, 1.7, 34, SILVER), (500987.7, 5460006.7, 1.9, 34, WHITE_), (500971.7, 5460131.3, 1.8, 34, SILVER), (501028.3, 5460050.7, 2.0, 33.5, SILVER), (500829.7, 5460110.7, 1.6, 33.5, SILVER), (500902.7, 5460146.7, 1.3, 32, SILVER), (500878.3, 5460082.7, 2.2, 28.5, WHITE_), (500926.7, 5460102.3, 1.6, 27.5, SILVER), (501036.7, 5460045.3, 1.9, 27, SILVER), (500955.7, 5460013.3, 1.5, 26, SILVER), (500810.7, 5460091.7, 1.8, 20.5, SILVER), (500884, 5460153.5, 1.6, 40, SILVER)):
    vessel(e, n, r, h, c, 3 if h > 36 else 2)
for e, n, r, h, f in ((500973.7, 5460037.3, .7, 77.5, 55), (500908.3, 5460070.7, 1.2, 66.5, 31), (501007.3, 5460038.3, 1.3, 64.3, 0), (500776.7, 5460066.7, 1.5, 59.5, 0), (501053.3, 5460082.7, .8, 46, 0), (500913.7, 5460079.7, 1.1, 37, 0), (501069.3, 5460137.7, .7, 51.5, 0), (500847.7, 5460105.7, .7, 33.8, 0)): stack(e, n, r, h, f)
for e, n, s in ((501069.3, 5460137.7, 7), (501053.3, 5460082.7, 6)): z = ground(e, n)+40; [m.tube((e, n, z), (e+np.cos(t)*s*3, n+np.sin(t)*s*3, ground(e, n)), .04, .04, STEEL, 'steel', 3) for t in (.4, 2.5, 4.6)]      # guyed flare
site_ = [(500740, 5460040), (500776, 5460002), (500800, 5460014), (500792, 5460031), (500835, 5460024), (500890, 5460012), (500930, 5459992), (500985, 5459971), (501010, 5459972), (501036, 5459985), (501034, 5460003), (501036, 5460030), (501068, 5460048), (501074, 5460060), (501066, 5460092), (501024, 5460104), (501012, 5460112), (500992, 5460142), (501060, 5460146), (501060, 5460164), (501022, 5460158), (500972, 5460180), (500945, 5460170), (500905, 5460168), (500884, 5460198), (500838, 5460192), (500780, 5460146), (500758, 5460092), (500745, 5460064), (500728, 5460074), (500724, 5460062)]
card('burnaby-refinery', 'Burnaby refinery', 500900, 5460080, 360, outlines_in(shapely.Polygon(site_), share=.6), covers=[[list(p) for p in site_]], lights=LAMPS[::3])
smooth(m, mats=('paint', 'pipe', 'alu', 'cast')); m.write('burnaby-refinery', leaf(500900, 5460080)); print(len(LAMPS), 'lamps')
