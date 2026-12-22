"""The nine poles at Brockton Point, AS STAND-INS ONLY. These poles are works of particular carvers and nations with their own crests and histories;
nothing here copies a carving, figure, face or painted design. Each is only a tapered cedar post of about the right height in general colours, with plain
horizontal bands and, where the real pole has them, a plain flat wing or board.
usage: python landmarks/stanley-park-totem-poles/build.py
Positions: OSM artworks, corrected by the 2022 scan where the pole stands clear of the trees; heights marked * are estimates (tree canopy hides them)."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('paint', .8, 0, None))
CEDAR, DARK, BLACK, RED, TEAL, WHITE, OCHRE, BARE = (142, 100, 70), (96, 68, 50), (32, 28, 28), (154, 52, 38), (50, 112, 108), (222, 214, 196), (196, 150, 62), (170, 140, 112)
# e, n, height above ground, foot radius, bands bottom to top, wings: [(fraction of height, half span)], top board (w, h)
POLES = [
    (491222.2, 5460716.4, 9.8, .48, [BARE, BLACK, BARE, RED, BARE, BLACK, BARE, DARK], [], (2.3, 1.2)),       # Chief Skedans mortuary pole
    (491221.3, 5460722.1, 11.3, .50, [CEDAR, RED, BLACK, WHITE, CEDAR, TEAL, BLACK, RED, CEDAR], [(.93, 1.5)], None),   # Ga'akstalas
    (491215.0, 5460724.8, 5.4, .60, [CEDAR, DARK, RED, CEDAR, BLACK, CEDAR], [(.9, 1.6)], None),              # Thunderbird house post
    (491222.6, 5460730.7, 10.5, .46, [CEDAR, BLACK, CEDAR, RED, CEDAR, BLACK, CEDAR], [(.9, 1.3)], None),     # Sky Chief *
    (491221.8, 5460737.0, 9.0, .44, [RED, WHITE, BLACK, TEAL, RED, WHITE, BLACK, OCHRE], [(.9, 1.4)], None),  # Chief Wakas *
    (491211.5, 5460737.3, 6.8, .42, [CEDAR, RED, BLACK, TEAL, CEDAR, RED, BLACK], [(.88, 1.2)], None),        # Oscar Maltipi
    (491221.4, 5460742.8, 9.5, .50, [BARE, CEDAR, DARK, BARE, CEDAR, DARK, BARE], [], None),                  # Beaver Crest *
    (491210.1, 5460729.3, 7.8, .45, [DARK, RED, WHITE, BLACK, RED, CEDAR, BLACK], [(.82, 1.3)], None),        # ninth pole (seen in the scan)
    (491186.8, 5460711.3, 10.8, .42, [BARE, BARE, RED, BARE, BLACK, BARE, BARE], [], None),                   # Rose Cole Yelton
]
g = ground(491215, 5460728); A = 0.0; u, v = turn(A)      # they face east
for n, (e, y, h, r, bands, wings, board) in enumerate(POLES):
    z = g(e, y); zs = np.linspace(-.3, h, len(bands)+1)
    R = lambda zz: r*(1-.34*max(zz, 0)/h)
    front = lambda zz, f=1.0: ring((e, y, z+zz), R(zz)*f, R(zz)*f, A, 10)
    for k, col in enumerate(bands):
        a, b = zs[k], zs[k+1]; bulge = 1.14 if k % 2 else 1.0
        loft(M, [front(a, .92), front(a+.07, bulge), front(b-.07, bulge), front(b, .92)], col, top=k == len(bands)-1)
    for f, span in wings:
        w = f*h
        for s in (1, -1):
            root = np.array([e, y, z+w])+v*s*R(w)*.8; tip = root+v*s*span
            q = [root+(0, 0, -.45), tip+(0, 0, .05), tip+(0, 0, .55), root+(0, 0, .45)]
            for off, o in ((.08, u), (-.08, -u)): M.quad(*[p+u*off for p in q], DARK if n % 2 else RED, 0, o)
            for i in range(4): M.quad(q[i]+u*.08, q[(i+1) % 4]+u*.08, q[(i+1) % 4]-u*.08, q[i]-u*.08, BLACK, 0, (q[i]+q[(i+1) % 4])/2-np.mean(q, 0))
    if board:
        box(M, np.array([e, y, 0]), .28, board[0], z+h, z+h+board[1], A, BARE, bottom=True)
        box(M, np.array([e, y, 0])+u*.16, .06, board[0]*.9, z+h+board[1]*.42, z+h+board[1]*.58, A, BLACK)
    box(M, np.array([e, y, 0]), 2*r+.5, 2*r+.5, z-.5, z+.12, A, (150, 146, 136))
save(M, 'stanley-park-totem-poles', 'Brockton Point totem poles (stand-ins)', 491215, 5460728, 40)
