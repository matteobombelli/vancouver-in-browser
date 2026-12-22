"""Where the aircraft stand: found on the laser scan of 2022, one rough guess each (nose and tail read off a height picture), then fitted with a silhouette.
usage: python -m pipeline.airport.planes   -> data/work/K2/planes.parquet (kind, x, y, heading, long, wide = share of the model's length and span)"""
import numpy as np, pandas as pd
from scipy.optimize import minimize
from pipeline.common.scan import read
from pipeline.common.grid import WORK
# kind: length, span, half the body's width, (wing root's front and back edge, tip's front and back edge, as shares of the length from the nose), (the same for the tailplane), tailplane's span
KIND = {'narrow': (37.6, 35.8, 1.98, (.30, .52, .53, .57), (.85, .95, .93, .97), 12.5), 'wide': (62.8, 60.1, 2.9, (.28, .54, .60, .635), (.86, .955, .94, .98), 19.8),
        'prop': (32.8, 28.4, 1.35, (.41, .51, .43, .49), (.93, 1., .95, 1.), 9.3), 'jet': (20.9, 19.6, 1.25, (.42, .66, .68, .74), (.90, 1., .97, 1.02), 7.8),
        'light': (14.2, 17.7, .75, (.35, .5, .40, .47), (.90, 1., .94, 1.), 5.6), 'float': (12.8, 17.7, .7, (.24, .37, .25, .36), (.88, .98, .89, .98), 6.4)}
# picture origin (e, n) and pixels per metre, then (kind, nose x, y, tail x, y) in pixels
SEEN = [((486540, 5449660), 3.4, [('wide', 250, 355, 207, 600), ('wide', 493, 408, 456, 632), ('wide', 856, 490, 712, 648), ('wide', 1068, 610, 912, 800), ('wide', 1113, 260, 1148, 15), ('wide', 1483, 425, 1618, 270)]),
        ((486900, 5449530), 3, [('narrow', 437, 125, 487, 30), ('narrow', 686, 185, 690, 75), ('narrow', 935, 125, 893, 30), ('prop', 965, 552, 1010, 630), ('narrow', 1092, 505, 1130, 590), ('prop', 1215, 465, 1240, 545), ('prop', 740, 690, 787, 755)]),
        ((486420, 5449290), 2.6, [('narrow', 740, 185, 805, 110), ('wide', 968, 303, 960, 125), ('prop', 480, 380, 525, 450), ('prop', 328, 548, 262, 505), ('prop', 440, 502, 503, 540), ('prop', 370, 590, 293, 612), ('prop', 492, 592, 430, 648),
          ('prop', 262, 962, 247, 882), ('prop', 325, 965, 367, 900), ('prop', 265, 1022, 190, 1007), ('narrow', 310, 1125, 232, 1115), ('narrow', 445, 1245, 428, 1325), ('narrow', 550, 1225, 575, 1300), ('narrow', 690, 1208, 677, 1297),
          ('narrow', 932, 1262, 918, 1352), ('narrow', 1037, 1280, 1023, 1372), ('narrow', 1268, 1345, 1220, 1418), ('narrow', 530, 1000, 503, 925)]),
        ((486340, 5449700), 2.6, [('wide', 222, 197, 68, 172), ('prop', 327, 632, 342, 555), ('prop', 275, 715, 318, 657), ('narrow', 360, 1070, 313, 985), ('narrow', 420, 1055, 448, 950), ('narrow', 325, 1133, 233, 1105)]),
        ((486720, 5448700), 4, [('narrow', 292, 146, 266, 272), ('prop', 926, 517, 804, 495)]),
        ((487160, 5448580), 4, [('wide', 340, 157, 410, 325), ('wide', 820, 258, 885, 455), ('narrow', 158, 592, 35, 573), ('narrow', 316, 618, 200, 600)]),
        ((487980, 5448760), 3, [('prop', 293, 263, 293, 172), ('prop', 398, 263, 398, 172), ('prop', 521, 253, 521, 160)]),
        ((487230, 5449760), 4, [('narrow', 940, 333, 810, 311), ('narrow', 1140, 405, 1012, 337), ('narrow', 183, 950, 125, 825), ('narrow', 555, 952, 645, 828), ('narrow', 645, 1075, 780, 1012)]),
        ((487380, 5449680), 2.1, [('narrow', 528, 502, 455, 468), ('narrow', 1150, 757, 1137, 833), ('narrow', 1328, 790, 1319, 853), ('narrow', 998, 1105, 1007, 1042), ('narrow', 1178, 1138, 1187, 1062), ('narrow', 1268, 1152, 1279, 1080)]),
        ((487150, 5448700), 1.45, [('wide', 875, 376, 803, 367), ('wide', 990, 395, 917, 380), ('jet', 1172, 355, 1218, 357)]),
        ((487050, 5448040), 2.3, [('prop', 72, 278, 78, 215), ('jet', 303, 303, 338, 277), ('jet', 580, 345, 635, 348), ('jet', 560, 395, 603, 440), ('light', 835, 790, 852, 816), ('light', 880, 838, 850, 860), ('light', 765, 870, 766, 902), ('light', 785, 922, 775, 955),
          ('prop', 1160, 775, 1165, 708), ('narrow', 1368, 826, 1371, 760), ('light', 1078, 1192, 1048, 1162), ('light', 1160, 1165, 1138, 1200), ('light', 1068, 1330, 1040, 1355)]),
        ((488140, 5447700), 4, [('prop', 238, 178, 190, 112), ('prop', 326, 168, 326, 72), ('prop', 446, 178, 449, 95), ('light', 1212, 303, 1247, 270), ('light', 1389, 332, 1390, 282), ('light', 1462, 355, 1470, 290), ('light', 215, 930, 222, 865),
          ('light', 372, 925, 423, 880), ('light', 488, 945, 450, 885), ('light', 430, 1000, 478, 1042)]),
        ((487560, 5447700), 2.1, [('light', 885, 110, 886, 86), ('light', 535, 163, 535, 138), ('light', 572, 213, 573, 188), ('light', 1130, 772, 1130, 800)]),
        ((487660, 5447440), 5, [('float', 95, 512, 155, 498), ('float', 215, 615, 178, 572), ('float', 158, 667, 220, 666), ('float', 175, 768, 235, 768), ('float', 165, 830, 225, 830), ('float', 232, 868, 292, 868), ('float', 207, 928, 270, 925), ('float', 230, 1027, 295, 1027)]),
        ((487560, 5447440), 5, [('float', 175, 612, 205, 645), ('float', 298, 602, 299, 655), ('float', 375, 612, 376, 655), ('float', 447, 602, 448, 655), ('float', 530, 762, 470, 762), ('float', 515, 918, 462, 918), ('float', 532, 1002, 475, 1002)]),
        ((488200, 5448600), 1, [('narrow', 437, 308, 436, 352), ('narrow', 488, 300, 487, 344), ('narrow', 531, 305, 531, 347), ('prop', 8, 248, 8, 222), ('prop', 61, 278, 61, 250), ('narrow', 92, 560, 108, 510)])]
G = 3.2      # height of the apron, about

def outline(kind, n=26):
    """Points (metres ahead of the centre, metres to the left) inside the silhouette, and just outside it."""
    L, S, w, W, T, TS = KIND[kind]; s = .5; x, y = np.meshgrid(np.arange(-.12*L, 1.12*L, s), np.arange(-.6*S, .6*S, s)); a = np.abs(y); f = np.clip(a/(S/2), 0, 1); g = np.clip(a/(TS/2), 0, 1)
    def shape(m):
        body = (a < w+m) & (x > -m) & (x < L+m); lerp = lambda p, q, t: p+(q-p)*t
        wing = (a < S/2+m) & (x > lerp(W[0], W[2], f)*L-m) & (x < lerp(W[1], W[3], f)*L+m); tail = (a < TS/2+m) & (x > lerp(T[0], T[2], g)*L-m) & (x < lerp(T[1], T[3], g)*L+m); return body | wing | tail
    i = shape(0); o = shape(2.6) & ~shape(.8); P = np.c_[L/2-x.ravel(), y.ravel()]; return P[i.ravel()], P[o.ravel()]
def fit(kind, nose, tail):
    nose, tail = np.array(nose, float), np.array(tail, float); c = (nose+tail)/2; R = 48; p = read((c[0]-R, c[1]-R, c[0]+R, c[1]+R)); M = int(2*R/.5); b0 = c-R
    i, j = np.clip(((p.y-b0[1])/.5).astype(int), 0, M-1), np.clip(((p.x-b0[0])/.5).astype(int), 0, M-1); H = np.zeros((M, M)); np.maximum.at(H, (i, j), p.z); ground = np.median(p.z[p.classification == 2]) if (p.classification == 2).any() else G
    from scipy.ndimage import maximum_filter, gaussian_filter
    U = gaussian_filter((maximum_filter(H, 3)-ground > 1.4).astype(float), .8); I, O = outline(kind); L, S = KIND[kind][:2]
    def score(q):
        t = q[2]; d = np.array([np.cos(t), np.sin(t)]); n = np.array([-d[1], d[0]])
        def val(P): w = c+q[:2]+P[:, :1]*q[3]*d+P[:, 1:]*q[4]*n; k = ((w-b0)/.5).astype(int); ok = ((k >= 0) & (k < M)).all(1); v = np.zeros(len(P)); v[ok] = U[k[ok, 1], k[ok, 0]]; return v.mean()
        return -(val(I)-.55*val(O))+.6*((q[3]-1)**2+(q[4]-1)**2)
    d = nose-tail; t0 = np.arctan2(d[1], d[0]); best = None
    for a in (-6, 0, 6):
        for sh in (-3, 0, 3):
            u = np.array([np.cos(t0), np.sin(t0)])*sh; x0 = [u[0], u[1], t0+np.radians(a), np.clip(np.hypot(*d)/L, .75, 1.2), np.clip(np.hypot(*d)/L, .75, 1.15)]
            r = minimize(score, x0, method='Nelder-Mead', options={'initial_simplex': np.array([x0]+[np.array(x0)+e for e in np.diag([1.5, 1.5, .05, .06, .06])]), 'maxiter': 260, 'xatol': .02, 'fatol': 1e-4})
            if best is None or r.fun < best.fun: best = r
    x, y, t, l, w = best.x; return kind, c[0]+x, c[1]+y, np.degrees(np.pi/2-t) % 360, np.clip(l, .55, 1.22), np.clip(w, .6, 1.15), float(ground), -best.fun
def seeds(): return [(k, (o[0]+a/s, o[1]-b/s), (o[0]+c/s, o[1]-d/s)) for o, s, l in SEEN for k, a, b, c, d in l]
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    S = seeds()
    with ProcessPoolExecutor(2) as pool: R = list(pool.map(fit, *zip(*S)))
    g = pd.DataFrame(R, columns='kind x y heading long wide ground score'.split()); d = np.hypot(g.x.values[:, None]-g.x.values, g.y.values[:, None]-g.y.values); g = g[~(np.tril(d < 5, -1)).any(1)].reset_index(drop=True); (WORK/'K2').mkdir(exist_ok=True); g.to_parquet(WORK/'K2/planes.parquet'); print(len(g), g.kind.value_counts().to_dict()); print(g.round(2).to_string())
