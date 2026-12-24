"""Wooden houses and shop fronts for the Deer Lake landmarks: set `houses.m` to the mesh first (materials board, shingle, glass, paint, concrete, membrane, steel, lamp, wood, brick)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import ground
m = None
KINDS = (('board', .85, 0, None), ('shingle', .95, 0, None), ('glass', .12, .4, None), ('paint', .55, .05, None), ('concrete', .95, 0, None), ('membrane', .95, 0, None), ('steel', .5, .4, None), ('lamp', .5, 0, (1.7, 1.25, .7)), ('wood', .85, 0, None), ('brick', .95, 0, None))
WHITE, CREAM, GREY, GREEN, RED, BLUE, OCHRE, BROWN, DARK, SLATE, CEDAR, GOLD = (226, 224, 214), (218, 206, 172), (150, 152, 150), (84, 112, 92), (140, 62, 48), (106, 128, 142), (190, 156, 96), (112, 88, 66), (70, 72, 72), (92, 96, 100), (112, 100, 88), (212, 170, 72)
class Wall:
    """A wall plane: t along it from the middle, z height, facing `head`."""
    def __init__(s, p, head): h = np.radians(head); s.p = np.array(p, float); s.n = np.array([np.sin(h), np.cos(h)]); s.a = np.array([s.n[1], -s.n[0]])
    def at(s, t, o, z): return (*(s.p+s.a*t+s.n*o), z)
    def rect(s, t0, t1, z0, z1, o, col, mat): m.quad(s.at(t0, o, z0), s.at(t1, o, z0), s.at(t1, o, z1), s.at(t0, o, z1), col, mat, (*s.n, 0))
    def box(s, t0, t1, z0, z1, o0, o1, col, mat='board', bottom=False): prism(m, [s.at(t, o, 0)[:2] for t, o in ((t0, o0), (t1, o0), (t1, o1), (t0, o1))], z0, z1, col, mat); m.quad(*[s.at(t, o, z0) for t, o in ((t0, o0), (t1, o0), (t1, o1), (t0, o1))], col, mat, (0, 0, -1)) if bottom else None
    def window(s, t, z, w=.95, h=1.5, trim=WHITE, bars=True):
        s.rect(t-w/2-.1, t+w/2+.1, z-.1, z+h+.14, .03, trim, 'paint'); s.rect(t-w/2, t+w/2, z, z+h, .05, (66, 78, 84), 'glass')
        if bars: s.rect(t-w/2, t+w/2, z+h*.5-.03, z+h*.5+.03, .07, trim, 'paint')
    def door(s, t, z, w=1., h=2.15, col=BROWN, trim=WHITE): s.rect(t-w/2-.1, t+w/2+.1, z, z+h+.12, .03, trim, 'paint'); s.rect(t-w/2, t+w/2, z, z+h, .05, col, 'paint'); s.rect(t-w/2+.18, t+w/2-.18, z+1.15, z+h-.2, .07, (66, 78, 84), 'glass')
def house(c, head, L, W, eave, ridge, wall, roof=CEDAR, hip=0., over=.4, z=None, windows=True, mat='board', rmat='shingle', trim=WHITE, door=None, skip=()):
    """A building with its ridge along `head`; hip: how far the ridge ends stand back. door: (side 0-3, t). Returns its four walls: +u, -u, +v, -v."""
    F = Frame(m, *c, head); L, W = L/2, W/2; g = z if z is not None else min(ground(*F.xy(u, v)) for u in (-L, L) for v in (-W, W)); e, r = g+eave, g+ridge
    F.box(-L-.03, L+.03, -W-.03, W+.03, g-.8, g+.3, (150, 148, 142), 'concrete', top=False); F.box(-L, L, -W, W, g+.3, e, wall, mat, top=False); lo = e-over*(ridge-eave)/W
    for s in (-1, 1):
        m.quad(F.at(-L-over, s*(W+over), lo), F.at(L+over, s*(W+over), lo), F.at(L+over-hip, 0, r), F.at(-L-over+hip, 0, r), roof, rmat, (*(F.v*s*(r-e)/W), 1)); m.quad(F.at(-L-over, s*(W+over), lo-.12), F.at(L+over, s*(W+over), lo-.12), F.at(L+over-hip, 0, r-.12), F.at(-L-over+hip, 0, r-.12), wall, mat, (*(-F.v*s*(r-e)/W), -1))
        m.quad(F.at(-L-over, s*(W+over), lo-.14), F.at(L+over, s*(W+over), lo-.14), F.at(L+over, s*(W+over), lo+.02), F.at(-L-over, s*(W+over), lo+.02), trim, 'paint', (*(F.v*s), 0))
        if hip: m.tri(F.at(s*(L+over), -W-over, lo), F.at(s*(L+over), W+over, lo), F.at(s*(L+over-hip), 0, r), roof, rmat, (*(F.u*s), 1))
        else:
            m.tri(F.at(s*L, -W, e), F.at(s*L, W, e), F.at(s*L, 0, r-.05), wall, mat, (*(F.u*s), 0))
            for q in (-1, 1): m.quad(F.at(s*(L+over+.02), q*(W+over), lo-.18), F.at(s*(L+over+.02), q*(W+over), lo+.03), F.at(s*(L+over+.02), 0, r+.03), F.at(s*(L+over+.02), 0, r-.18), trim, 'paint', (*(F.u*s), 0))
    out = [Wall(F.xy(L, 0), head), Wall(F.xy(-L, 0), head+180), Wall(F.xy(0, W), head+90), Wall(F.xy(0, -W), head-90)]
    if windows:
        for i, w in enumerate(out):
            h = W if i < 2 else L; n = max(1, int(2*h/2.6))
            for k in range(n):
                t = -h+2*h*(k+.5)/n
                if i in skip or door and door[0] == i and abs(t-door[1]) < 1.2: continue
                w.window(t, g+1.15, .9, min(1.5, eave-1.5), trim)
    if door: out[door[0]].door(door[1], g+.3, trim=trim); w = out[door[0]]; w.box(door[1]-.9, door[1]+.9, g-.3, g+.28, 0, 1.1, (160, 158, 150), 'concrete')
    return F, g, out
def front(p, head, w, g, top, col, trim, shape='flat', awn=None, sign=(236, 230, 212)):
    """A false front with shop windows, a door in the middle, a blank sign board and an awning."""
    A = Wall(p, head); h = w/2
    if shape == 'gable': A.rect(-h, h, g, g+3.2, .12, col, 'board'); m.tri(A.at(-h, .12, g+3.2), A.at(h, .12, g+3.2), A.at(0, .12, top), col, 'board', (*A.n, 0)); m.tri(A.at(-h, -.05, g+3.2), A.at(h, -.05, g+3.2), A.at(0, -.05, top), DARK, 'board', (*(-A.n), 0))
    else: A.box(-h, h, g, top, -.12, .12, col, 'board'); A.box(-h-.08, h+.08, top-.28, top+.06, -.14, .34, trim, 'paint', True)
    if shape == 'step': A.box(-h*.45, h*.45, top, top+.8, -.12, .12, col, 'board'); A.box(-h*.45-.08, h*.45+.08, top+.62, top+.86, -.14, .32, trim, 'paint', True)
    d = 1.; s = (w-d-1.4)/2
    for q in (-1, 1): c = q*(d/2+.3+s/2); A.rect(c-s/2-.08, c+s/2+.08, g+.55, g+2.55, .14, trim, 'paint'); A.rect(c-s/2, c+s/2, g+.65, g+2.45, .16, (70, 84, 88), 'glass'); A.rect(c-.03, c+.03, g+.65, g+2.45, .18, trim, 'paint')
    A.rect(-d/2, d/2, g+.15, g+2.4, .14, trim, 'paint'); A.rect(-d/2+.1, d/2-.1, g+.15, g+2.25, .16, BROWN, 'paint'); A.rect(-d/2+.25, d/2-.25, g+1.1, g+2.1, .18, (70, 84, 88), 'glass')
    b = min(top-.45, g+3.75); A.box(-h*.72, h*.72, b-.62, b, .1, .18, trim, 'paint'); A.rect(-h*.72+.07, h*.72-.07, b-.55, b-.07, .2, sign, 'paint')
    if awn: a, k = g+2.95, 8; [m.quad(A.at(-h*.9+w*.9*i/k, .14, a), A.at(-h*.9+w*.9*(i+1)/k, .14, a), A.at(-h*.9+w*.9*(i+1)/k, 1.35, a-.55), A.at(-h*.9+w*.9*i/k, 1.35, a-.55), awn if i % 2 else WHITE, 'paint', (*(A.n*.4), 1)) for i in range(k)]
    A.box(-.15, .15, g+3.0, g+3.12, .18, .5, DARK, 'steel') if not awn else None; return A
