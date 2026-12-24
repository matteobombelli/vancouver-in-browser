"""Sheets for reading shopfronts by eye -> data/work/photos/sheets/NNN.jpg and NNN.json: walls one under the other, each with its number, a metre scale, the photos laid flat on it (newest and sharpest first) and the shops we expect there.
Walls that are on a sheet already stay where they are; new ones go on new sheets. What is read goes to data/work/photos/notes/NNN.json; seen.py turns it into the tables. usage: python -m pipeline.photos.sheets"""
import json, glob, textwrap, numpy as np, pandas as pd
from PIL import Image, ImageDraw, ImageFont
from pipeline.common.grid import WORK
from pipeline.photos.strip import PX, TOP, LOW, SIDE
from pipeline.photos.signs import shops
OUT = WORK/'photos'; K = 27; PART = 52; W = 1500; H = 1500                       # pixels per metre; longest piece of a wall; a sheet
F = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 15); T = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 11)
def best(g, a, b):
    """up to three photos that together show the wall from a to b"""
    n = max(4, int((b-a)*2)); t = np.linspace(a, b, n); have = np.zeros(n); out = []; g = list(g.itertuples())
    worth = lambda s: np.where((t >= s.t0) & (t <= s.t1), min(s.sharp, 5)**.5*(.6+.05*max(s.year-2016, 0))*min(max(s.light, 5)/60, 1)**.5, 0)
    while g and len(out) < 3:
        s = max(g, key=lambda s: np.maximum(worth(s)-(.6 if out else 0)*have, 0).sum()); v = worth(s)
        if out and np.maximum(v-.8*have, 0).sum() < .22*have.sum(): break
        out.append(s); g.remove(s); have = np.maximum(have, v)
    return out
def piece(no, w, a, b, rows, N, signs):
    strips = best(rows, a, b)
    if not strips: return None
    wide = int((b-a+2*SIDE)*K); tall = int((TOP+LOW-.5)*K)
    t = (N[:, 0].astype(float)-w.x)*w.ux+(N[:, 1].astype(float)-w.y)*w.uy; off = np.abs((N[:, 0].astype(float)-w.x)*w.uy-(N[:, 1].astype(float)-w.y)*w.ux); on = np.flatnonzero((off < 1.) & (t > a-2) & (t < b+2)); here = [dict(name=N[i, 2], number=int(N[i, 3]), at=round(float(t[i]), 1), photo_sign_at=signs.get((w.Index, N[i, 2]))) for i in on[np.argsort(t[on])]]
    if not here: return None
    strips = [s for s in strips if min(s.t1, b)-max(s.t0, a) > min(3, .6*(b-a))]
    if not strips: return None
    say = textwrap.wrap('  '.join(f'{h["at"]:.0f}:{h["name"]}' for h in here), max(int(wide/6), 12)); y = 22+13*len(say); im = Image.new('RGB', (max(wide, 150), y+len(strips)*(tall+16)), 'white'); d = ImageDraw.Draw(im)
    d.text((4, 2), f'#{no}  '+' '.join(str(s.year) for s in strips), fill='black', font=F); [d.text((4, 20+13*k), l, fill=(150, 0, 0), font=T) for k, l in enumerate(say)]
    for s in strips:
        i = Image.open(OUT/f'strip/{s.name}.jpg'); i = i.resize((max(1, i.width*K//PX), i.height*K//PX), Image.LANCZOS).crop((0, 0, max(1, i.width*K//PX), tall)); m = np.asarray(i).mean(); i = i.point(lambda v: min(255, int(255*(v/255)**.62*1.05))) if m < 85 else i
        im.paste(i, (int((s.t0-a+SIDE)*K), y)); y += tall
        for q in range(int(np.ceil(a)), int(b)+1):
            x = int((q-a+SIDE)*K); d.line((x, y, x, y+(6 if q % 5 else 11)), fill='black'); q % 5 or d.text((x+2, y+2), str(q), fill='black', font=T)
        for q in (a, b): x = int((q-a+SIDE)*K); d.line((x, y-tall, x, y), fill=(255, 0, 180))
        y += 16
    return im, dict(no=no, wall=w.Index, a=round(a, 1), b=round(b, 1), years=[int(s.year) for s in strips], photos=[s.id for s in strips], shops=here)
def main(streets=None):
    S = pd.read_parquet(OUT/'strips.parquet'); P = pd.read_parquet(OUT/'pick.parquet').drop_duplicates('wall').set_index('wall'); g = pd.read_parquet(OUT/'signs.parquet'); signs = {(r.wall, r.shop): round(r.t, 1) for r in g.itertuples()}
    N = pd.concat([pd.read_parquet(f).query("role == 'shop'") for f in glob.glob(str(WORK/'names/*_names.parquet'))]); by = {b: q[['x', 'y', 'name', 'number']].to_numpy(object) for b, q in N.groupby('bid')}; S = S[(S.sharp > 1.2) & (S.sharp > .3*S.down) & (S.light > 18)]
    (OUT/'sheets').mkdir(exist_ok=True); (OUT/'notes').mkdir(exist_ok=True); have = [q for f in (OUT/'sheets').glob('*.json') for q in json.load(open(f))]; S = S[~S.wall.isin({q['wall'] for q in have})]; page, info, n = [], [], len(list((OUT/'sheets').glob('*.json'))); order = P.loc[P.index.intersection(S.wall)]; order = order.assign(k=[(i.split(':')[0], round(r.ux), round(r.uy), round((r.y if abs(r.ux) > .7 else r.x)/12), r.x*r.ux+r.y*r.uy) for i, r in zip(order.index, order.itertuples())]).sort_values('k')
    def save():
        nonlocal n, page, info
        if not page: return
        im = Image.new('RGB', (W, max(y+i.height for i, x, y in page)), 'white'); [im.paste(i, (x, y)) for i, x, y in page]; im.save(OUT/f'sheets/{n:03d}.jpg', quality=88); json.dump(info, open(OUT/f'sheets/{n:03d}.json', 'w'), indent=0, ensure_ascii=False); n += 1; page, info = [], []
    x = y = row = 0; no = 1+max((q['no'] for q in have), default=-1); first = no; G = dict(list(S.groupby('wall')))
    for w in order.itertuples():
        bid = int(w.Index.split(':')[1])
        for q in range(k := int(np.ceil(w.long/PART))):
            if bid not in by: continue
            r = piece(no, w, w.long*q/k, w.long*(q+1)/k, G[w.Index], by.get(bid, np.zeros((0, 4), object)), signs)
            if not r: continue
            im, d = r; no += 1
            if x and x+im.width > W: x, y, row = 0, y+row+8, 0
            if y and y+im.height > H: save(); x = y = row = 0
            page.append((im, x, y)); info.append(d); x += im.width+14; row = max(row, im.height)
    save(); print(no-first, 'new pieces of wall;', n, 'sheets')
if __name__ == '__main__': main()
