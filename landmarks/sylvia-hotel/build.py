"""Sylvia Hotel (1912): eight storeys of dark red brick with cream terracotta trim, smothered in Virginia creeper (patches of leaf colour).
usage: python landmarks/sylvia-hotel/build.py     (2022 scan: ground 6, roof 34.2, parapet 35.5, lift house 37.2)"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *
from scipy.ndimage import gaussian_filter

M = Mesh(('brick', .9, 0, None), ('trim', .75, 0, None), ('glass', .12, .3, None), ('lit', .2, .2, (1.1, .78, .4)), ('ivy', .95, 0, None))
E0, N0 = 489623.2, 5459534.9; poly = shapely.Polygon([(E0+x, N0+y) for x, y in ((12.9, 0), (41.6, 28.4), (28.9, 41.4), (0, 13.1))])
g = ground(489644, 5459555); ROOF, PAR, F = 34.2, 35.5, 3.45
BRICK = [(152, 74, 54), (140, 66, 50), (160, 82, 60)]; CREAM, DARK, GLASS = (220, 204, 170), (60, 46, 40), (58, 72, 86)
IVY = [(84, 118, 54), (96, 128, 58), (110, 132, 56), (74, 104, 48), (138, 124, 50), (150, 80, 42)]
rng = np.random.default_rng(1912)
for w, (a, b, o, L) in enumerate(walls(poly)):
    base = min(g(*a), g(*b)); d = (b-a)/L
    ss, pitch = bays(L, 3.0, 1.0)
    for k in range(8): panel(M, a, b, o, 0, L, base-.4+k*F if k else base-.6, base-.4+(k+1)*F, BRICK[k % 3], 'brick')
    panel(M, a, b, o, 0, L, base+7*F+3.0, ROOF, BRICK[0], 'brick')
    holes = []
    for k in range(8):
        z = base+.85+k*F
        for s in ss:
            h = 2.1 if k == 0 else 1.85; holes.append((s, z, h))
            panel(M, a, b, o, s-.78, s+.78, z-.14, z+h+.16, CREAM, 'trim', .1)
            lit = rng.random() < .28
            panel(M, a, b, o, s-.62, s+.62, z, z+h, GLASS, 'lit' if lit else 'glass', .2)
            panel(M, a, b, o, s-.62, s+.62, z+h*.52, z+h*.52+.08, CREAM, 'trim', .23)
    # storey bands, cornice and parapet
    for z, hh, out in ((base+F-.4, .35, .25), (base+7*F-.4, .3, .25), (ROOF-.35, .6, .55), (PAR-.2, .25, .2)):
        panel(M, a, b, o, 0, L, z, z+hh, CREAM, 'trim', out)
        M.quad((*a, z+hh), (*b, z+hh), (*(b+o[:2]*out), z+hh), (*(a+o[:2]*out), z+hh), CREAM, 'trim', (0, 0, 1))
        M.quad((*a, z), (*b, z), (*(b+o[:2]*out), z), (*(a+o[:2]*out), z), CREAM, 'trim', (0, 0, -1))
    panel(M, a, b, o, 0, L, ROOF, PAR, BRICK[1], 'brick')
    M.quad((*a, ROOF), (*b, ROOF), (*b, PAR), (*a, PAR), BRICK[2], 'brick', -o)
    for s in (0, L-.7): panel(M, a, b, o, s, s+.7, base, ROOF, CREAM, 'trim', .08)
    # the creeper: thick low down and in big tongues up the walls, the windows cut out of it
    nx, nz = int(L//.85), int((ROOF-base)//.95); dx, dz = L/nx, (ROOF-base)/nz
    noise = gaussian_filter(rng.standard_normal((nx, nz)), (1.6, 2.4)); noise /= noise.std()
    for i in range(nx):
        for k in range(nz):
            x, z = (i+.5)*dx, base+(k+.5)*dz
            if noise[i, k]+1.25-2.2*(k/nz) < 0: continue
            if any(abs(x-s) < .9 and zz-.35 < z < zz+h+.35 for s, zz, h in holes) or any(abs(z-q) < .45 for q in (base+F-.2, ROOF-.1)): continue
            tone = IVY[rng.integers(6 if rng.random() < .25 else 4)]
            c = [(x+sx*dx*rng.uniform(.45, .85), z+sz*dz*rng.uniform(.45, .85)) for sx, sz in ((-1, 0), (0, -1), (1, 0), (0, 1))]
            c = c if rng.random() < .5 else [(x+(s-x)*1.1+(h-z)*.5, z+(h-z)*1.1-(s-x)*.5) for s, h in c]
            out = rng.uniform(.13, .17)
            M.quad(*[(*(a+d*np.clip(s, 0, L)+o[:2]*out), h) for s, h in c], tone, 'ivy', o)
M.cap(poly, ROOF, (120, 118, 114), 'trim')
c = (489646.45, 5459557.45); box(M, c, 9.3, 9.3, ROOF, 37.2, 45, BRICK[1], 'brick', top=False); box(M, c, 9.8, 9.8, 37.0, 37.45, 45, CREAM, 'trim', bottom=True)
# entrance canopy on the bay side (north-west wall)
a, b, o, L = max(walls(poly), key=lambda w: w[2]@np.array([-1, 1, 0]) + w[3]/1000); m = (a+b)/2; z = g(*(m+o[:2]*2)); ang = np.degrees(np.arctan2(*(b-a)[::-1]))
box(M, m+o[:2]*1.5, 7, 3.0, z+3.0, z+3.4, ang, (50, 74, 50), 'trim', bottom=True)
for s in (-3.2, 3.2):
    q = m+(b-a)/L*s+o[:2]*2.8; M.tube((*q, z-.2), (*q, z+3.0), .1, .1, DARK, 'trim', 6)
panel(M, a, b, o, L/2-1.6, L/2+1.6, z, z+2.8, (40, 30, 26), 'brick', .26)
parts = ['0cf126ab-ee29-432d-bf23-ac6490a3db3c', 'aee2cf3b-a819-34c3-ba94-0a7edcd2ca96', 'e2ec9bba-f0b9-357c-ae5e-8915ae36640c', 'fd508b94-2c9e-31e4-bf96-e388bdc522a5']
save(M, 'sylvia-hotel', 'Sylvia Hotel', 489644, 5459555, 45, parts)
