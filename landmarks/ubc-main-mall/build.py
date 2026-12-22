"""Three things people meet along Main Mall: the flagpole in its hedged circle above the Rose Garden, the Martha Piper fountain, and the Reconciliation Pole (a plain pole of its size; the carving is not copied).
usage: python landmarks/ubc-main-mall/build.py      (heights of both poles and the basin from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, top, card
from pipeline.common.scan import read as scan
m = Mesh(('granite', .7, 0, None), ('cedar', .85, 0, None), ('metal', .45, .4, None), ('water', .1, 0, None), ('lamp', .5, 0, (.92, .96, 1.0)), ('cloth', .9, 0, None), ('spray', .8, 0, None))
GRAN, GRAN2, WATER, SPRAY = (170, 168, 162), (142, 141, 137), (62, 92, 100), (232, 240, 244)
# ---- fountain: a low round basin 17.8 m across, still water to the rim, a ring of jets in the middle
c = (481610.05, 5456921.9); F = Frame(m, *c, 332); g = 91.45; circ = lambda r, k=48: [(c[0]+r*np.cos(t), c[1]+r*np.sin(t)) for t in np.linspace(0, 2*np.pi, k, endpoint=False)]
prism(m, circ(9.6), g-.6, g+.12, GRAN2, 'granite'); prism(m, circ(8.95), g+.12, g+.40, GRAN, 'granite'); prism(m, circ(8.5), g+.40, g+.45, WATER, 'water'); prism(m, circ(2.6, 28), g+.45, g+.62, GRAN2, 'granite')
for k, r, h, w in ((16, 2.1, 2.3, .07), (8, 1.1, 3.0, .08), (1, 0, 3.6, .1)):
    for t in np.arange(k)*2*np.pi/k: e, n = c[0]+r*np.cos(t), c[1]+r*np.sin(t); m.tube((e, n, g+.5), (e, n, g+h), w*1.6, w*.35, SPRAY, 'spray', 6); m.tube((e, n, g+.5), (e, n, g+.5+h*.22), w*4, w*1.3, SPRAY, 'spray', 6)
for t in np.arange(12)*np.pi/6: e, n = c[0]+3.1*np.cos(t), c[1]+3.1*np.sin(t); m.tube((e, n, g+.44), (e, n, g+.5), .14, .14, (240, 246, 255), 'lamp', 8, True)
# ---- flagpole
p = scan((481360, 5457376, 481370, 5457385)); k = p.z > ground(481365, 5457380)+8; e, n = (float(np.median(p.x[k])), float(np.median(p.y[k]))) if k.sum() > 4 else (481365., 5457380.8); g = ground(e, n); H = 18.9; F = Frame(m, e, n, 60)
circ = lambda r, k=20: [(e+r*np.cos(t), n+r*np.sin(t)) for t in np.linspace(0, 2*np.pi, k, endpoint=False)]; prism(m, circ(1.5), g-.4, g+.35, GRAN, 'granite'); m.tube((e, n, g+.3), (e, n, g+.8), .3, .2, (208, 211, 212), 'metal', 12); m.tube((e, n, g+.3), (e, n, g+H), .15, .06, (226, 228, 228), 'metal', 12); m.tube((e, n, g+H), (e, n, g+H+.22), .11, .11, (206, 172, 84), 'metal', 8, True)
U = np.linspace(0, 3.6, 13); wave = lambda u: .16*np.sin(u*2.6)*min(1, u)
for a, b in zip(U, U[1:]):
    col = (198, 38, 42) if a < .89 or a > 2.69 else (238, 238, 236)
    for s in (-1, 1): m.quad(F.at(a+.08, wave(a), g+H-2.1-.05*a), F.at(b+.08, wave(b), g+H-2.1-.05*b), F.at(b+.08, wave(b), g+H-.3-.05*b), F.at(a+.08, wave(a), g+H-.3-.05*a), col, 'cloth', (*(F.v*s), 0))
# ---- the pole: 17.2 m of red cedar, plain
e, n = 481892.7, 5456391.9; g = ground(e, n); m.tube((e, n, g-1), (e, n, g+17.2), .72, .52, (146, 98, 66), 'cedar', 20, True); circ = lambda r, k=24: [(e+r*np.cos(t), n+r*np.sin(t)) for t in np.linspace(0, 2*np.pi, k, endpoint=False)]; prism(m, circ(1.9), g-.6, g+.16, GRAN2, 'granite')
card('ubc-main-mall', 'Main Mall: Flagpole, Fountain and Reconciliation Pole', 481622, 5456880, 1130); smooth(m); m.write('ubc-main-mall', '481500_5456500')
