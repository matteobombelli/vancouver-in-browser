"""CC0 pictures (data/raw/textures) -> the viewer's material array, and its table in viewer/src/core/surfaces.ts.
usage: python -m pipeline.materials.bake [name ...]   (names: only bake these and write data/work/M1/bake.jpg, nothing else)
Each material gets two 512 px slices. c: colour / its own mean / 2 with the shade of its crevices in it, and one roughness in alpha (a picture of it cost a third of the download and showed nothing). s: slope along u, slope along v (alpha), up = +v.
Blotches wider than `flat` of the tile are divided out, so that a repeat does not show."""
import sys, re, subprocess, json, numpy as np
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from pathlib import Path
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from pipeline.common.grid import WORK
ROOT = Path(__file__).parents[2]; RAW = ROOT/'data/raw/textures'; OUT = ROOT/'viewer/public/tiles/materials'; TS = ROOT/'viewer/src/core/surfaces.ts'; TMP = WORK/'M1'
N, GROUP, LUM = 512, 8, np.array([.2126, .7152, .0722])
# name: (source, metres one tile covers, computed stand-in until the pictures are here, what for, options)
#   options: flat = widest blotch kept (share of the tile), con = contrast of the brightness, tint = how much colour variation stays, bump = slope gain, mortar = how much lighter the joints of brickwork get, rough = its roughness (the pictures' own is often wrong: grass .26 shone like wet glass; left out = the picture's)
M = {
 # the first twelve keep their old numbers
 'asphalt': ('asphalt_01', 2.1, 'asphalt', 'road laid in the last ten years: fine, even', dict(flat=.06, con=1.35, tint=.4, rough=0.88)),
 'concrete': ('brushed_concrete_2', 2.5, 'concrete', 'plain cast concrete without joints: kerbs, steps, planters, plazas', dict(flat=.05, con=.8, bump=.7, rough=0.85)),
 'brick': ('brick_wall_006', 2.93, 'brick', 'common red brick, 75 mm courses, old', dict(mortar=1.7, flat=.12, tint=.8, rough=0.9)),
 'stone': ('sandstone_blocks_08', 3., 'stone', 'smooth sandstone or terracotta blocks, 600 mm courses', dict(flat=.2, con=1.3, rough=0.82)),
 'stucco': ('white_stucco_02', 1.8, 'stucco', 'smooth or sand-finished stucco', dict(flat=.07, con=1.1, rough=0.9)),
 'gravel': ('pebble_ground_01', 1.5, 'gravel', 'gravel path or drive', dict(flat=.08, con=1.2, tint=.7, rough=0.92)),
 'membrane': ('Asphalt025C', 2., 'membrane', 'torch-on roofing with mineral grit', dict(flat=.02, rough=0.88)),
 'grass': ('Grass004', 1.4, 'grass', 'rough, longer grass', dict(flat=.08, tint=.6, rough=0.93)),
 'paver': ('herringbone_pavement', 2., 'paver', 'herringbone pavers, 200 x 100 mm', dict(flat=.12, con=1.2, rough=0.84)),
 'metal': ('box_profile_metal_sheet', 2., 'metal', 'profiled metal sheet, ribs upright: sheds, plant screens, roofs', dict(flat=.12, tint=.5)),
 'wood': ('weathered_plank_siding', 1.57, 'wood', 'bare weathered boards lying flat, 112 mm: boardwalks, decks, old barns', dict(flat=.12, tint=.6, rough=0.9)),
 'soil': ('forest_ground_04', 2.6, 'soil', 'stony bare soil', dict(flat=.1, tint=.7, rough=0.92)),
 'asphalt_old': ('worn_asphalt', 1.8, 'asphalt', 'road worn down to its stones: most of the city', dict(flat=.07, tint=.12, con=.85, rough=0.9)),
 'asphalt_cracked': ('asphalt_02', 3., 'asphalt', 'the same with long cracks; blend in here and there', dict(flat=.07, tint=.5, rough=0.88)),
 'sidewalk': ('brushed_concrete_04', 2., 'concrete', 'broomed concrete, strokes along u; draw the joints yourself', dict(flat=.07, con=1.25, rough=0.88)),
 'cast': ('concrete_wall_009', 1.8, 'concrete', 'clean cast wall with form lines every 600 mm', dict(flat=.1, con=1.2, rough=0.82)),
 'weathered': ('concrete_wall_006', 2.7, 'concrete', 'old cast wall: pits, tie holes, rust', dict(flat=.08, tint=.6, rough=0.86)),
 'brick_brown': ('factory_brick', 1.2, 'brick', 'even brown or buff brick, 75 mm courses', dict(mortar=1.5, flat=.12, tint=.7, rough=0.88)),
 'brick_dark': ('brick_wall_001', 1.05, 'brick', 'clinker brick, every one different', dict(mortar=1.5, flat=.15, tint=.6, con=.8, rough=0.9)),
 'brick_painted': ('painted_brick', 1.65, 'brick', 'brick under old paint', dict(flat=.12, tint=.25, rough=0.86)),
 'granite': ('granite_tile', 2.3, 'stone', 'cut granite slabs, 460 mm: bases, plazas', dict(flat=.12, con=1.2, rough=0.6)),
 'rockface': ('granite_wall', 3.4, 'stone', 'rock-faced blocks: bases of old buildings', dict(flat=.12, tint=.6, rough=0.88)),
 'dash': ('gravel_floor_02', 1.1, 'gravel', 'pebble-dash (rock-dash) stucco of houses 1930-70; pale roof gravel at any size', dict(flat=.05, con=.7, bump=.8, rough=0.92)),
 'siding': ('synth_siding', 1.5, 'wood', 'painted lap siding, 125 mm shows', dict(rough=0.63)),
 'shingle_wall': ('roof_slates_02', 3., 'wood', 'cedar shingles: walls, gables, old roofs; 115 mm courses', dict(flat=.12, tint=.6, con=.9, rough=0.88)),
 'board': ('brown_planks_03', 1.25, 'wood', 'upright bare boards, 140 mm: fences, sheds', dict(flat=.12, tint=.6, rough=0.86)),
 'cedar': ('wood_plank_wall', 1.1, 'wood', 'stained cedar cladding lying flat, 100 mm: new houses', dict(flat=.12, tint=.6, rough=0.75)),
 'shingle': ('synth_shingle', 2.24, 'asphalt', 'asphalt roof shingles, 140 mm courses, up the slope = +v', dict(rough=0.92)),
 'tar': ('tarred_gravel', 2.2, 'asphalt', 'tar with loose gravel; new patches in a road', dict(flat=.07, tint=.5, rough=0.88)),
 'lawn': ('Grass001', 1.6, 'grass', 'mown lawn', dict(flat=.08, tint=.6, con=1.2, rough=0.91)),
 'earth': ('park_dirt', 3., 'soil', 'trodden earth of trails, with bits of leaf', dict(flat=.09, tint=.4, rough=0.93)),
 'mulch': ('wood_chip_path', 1.6, 'soil', 'bark mulch, chip paths, planting beds', dict(flat=.09, tint=.6, rough=0.93)),
 'leaves': ('forest_leaves_02', 3., 'soil', 'forest floor: leaves, twigs, moss', dict(flat=.09, tint=.8, rough=0.93)),
 'sand': ('damp_beach_sand', 2., 'concrete', 'beach sand', dict(flat=.07, con=1.5, rough=0.95)),
 'rock': ('rock_face_03', 2.7, 'stone', 'natural rock in a neutral grey: cliffs, riprap, sea stacks', dict(flat=.3, con=1.25, tint=.2, rough=.9)),
 'rubble': ('stone_wall', 2., 'stone', 'fieldstone wall: gardens, old foundations', dict(flat=.15, tint=.8, rough=0.88)),
 'floor': ('wood_floor', 1.7, 'wood', 'indoor: oak floor, boards along v, 190 mm', dict(flat=.15)),
 'oak': ('oak_wood_planks', 1.2, 'wood', 'indoor: clear wood, grain along u: doors, tables, counters', dict(flat=.2)),
 'tile': ('long_white_tiles', 1.27, 'paver', 'indoor: small wall tiles', dict(flat=.12)),
 'floor_tile': ('interior_tiles', 1.9, 'paver', 'indoor: 475 mm floor tiles laid across', dict(flat=.15)),
 'plaster': ('painted_plaster_wall', 2., 'stucco', 'indoor: painted wall', dict(flat=.08)),
 'carpet': ('Carpet012', .8, 'grass', 'indoor: carpet', dict(flat=.08, tint=.4, rough=0.95)),
 'ceiling': ('OfficeCeiling001', 3.66, 'stucco', 'indoor: 610 mm ceiling tiles', dict(flat=.2, rough=0.9)),
 'setts': ('brick_pavement_02', 2., 'paver', 'rows of setts, 118 mm: Gastown, lanes, gutters', dict(flat=.12, tint=.7, rough=0.85)),
 'bark_fir': ('pine_bark', 1.8, 'wood', 'Douglas fir and pine, up = +v', dict(flat=.12, tint=.7, rough=0.92)),
 'bark_cedar': ('japanese_cedar_bark', 1.2, 'wood', 'red cedar and other stringy bark', dict(flat=.12, tint=.6, rough=0.92)),
 'bark_smooth': ('trident_maple_bark', 1.6, 'wood', 'maple, cherry and other street trees', dict(flat=.12, tint=.6, rough=0.9)),
 'rock_mossy': ('mossy_rock', 3., 'stone', 'rock under moss and lichen: forest, shaded cliffs', dict(flat=.2, tint=.9, rough=.93)),
 'wear': ('synth_wear', 8., 'concrete', 'not a material: read it with wear() and runs()', {}),
}

def lin(a): a = a/255.; return np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4)
def heal(a):
    """paint over joints that cross the middle and the edges of a picture, with what lies a quarter of the way on"""
    n = len(a); d = np.abs((np.arange(n)+n/4) % (n/2)-n/4); m = np.clip((26-d)/12, 0, 1)
    for ax in (0, 1): w = m.reshape([-1 if i == ax else 1 for i in range(a.ndim)]); a = a*(1-w)+np.roll(a, n//4, ax)*w
    return a
def pic(s, name, mode):
    f = RAW/s/f'{name}.jpg'
    if not f.exists(): return None
    a = np.asarray(Image.open(f).convert(mode), np.float32)
    if s == 'brushed_concrete_04': a = heal(a)
    if a.shape[0] != a.shape[1]: a = np.asarray(Image.fromarray(a.astype('u1')).resize((1024, 1024), Image.LANCZOS), np.float32)
    return a[::-1]                                                    # row 0 = v 0 = the foot of the picture
def half(a): k = a.shape[0]//N; return a.reshape(N, k, N, k, *a.shape[2:]).mean((1, 3))
def blur(a, s): return gaussian_filter(a, (s, s, 0)[:a.ndim], mode='wrap')

def photo(s, flat=.12, con=1., tint=1., bump=1., mortar=0, **_):
    c, n, arm = lin(pic(s, 'color', 'RGB')), pic(s, 'normal', 'RGB'), pic(s, 'arm', 'RGB')
    ao = arm[..., 0]/255 if arm is not None else (a/255 if (a := pic(s, 'ao', 'L')) is not None else np.ones(c.shape[:2]))
    r = arm[..., 1]/255 if arm is not None else pic(s, 'rough', 'L')/255
    if mortar: q = 1-c.min(2)/np.maximum(c.max(2), 1e-4); lo, hi = np.quantile(q, (.08, .35)); c = c*(1+(mortar-1)*np.clip((hi-q)/(hi-lo), 0, 1))[..., None]; ao = ao*.5+.5    # joints are the greyest part
    c = half(c*(.45+.55*ao)[..., None]); c = c/np.maximum(blur(c, flat*N), 1e-4); y = c@LUM
    c = (c/np.maximum(y, 1e-4)[..., None])**tint*(y/y.mean())[..., None]**con
    n = n/127.5-1; slope = half(-n[..., :2]/np.maximum(n[..., 2:], .25))*bump
    return c, slope-slope.mean((0, 1)), half(r)

rng = np.random.default_rng(7)
def cloud(fx, fy=None, p=1.6, seed=0):
    """wrapping noise, evenly spread over 0..1; fx, fy = about how many blobs fit across the tile"""
    g = np.random.default_rng(seed); u, v = np.meshgrid(np.fft.fftfreq(N)*N, np.fft.fftfreq(N)*N); k = np.hypot(u/fx, v/(fy or fx))
    a = np.fft.ifft2(np.fft.fft2(g.standard_normal((N, N)))*np.where(k > 0, 1/(1+k**2)**p, 0)*(k > .3)).real
    return a.argsort(axis=None).argsort().reshape(N, N)/N**2
def from_height(h, metres): d = metres/N; return np.stack([np.roll(h, -1, 1)-np.roll(h, 1, 1), np.roll(h, -1, 0)-np.roll(h, 1, 0)], -1)/(2*d)
def course(rows):
    """row number and place in the row, 0 at its foot"""
    y = (np.arange(N)+.5)/N*rows; return np.repeat(y.astype(int)[:, None], N, 1), np.repeat((y % 1)[:, None], N, 1)
def grey(b): return np.repeat((b/b.mean())[..., None], 3, 2)

def synth_siding():
    row, f = course(12); x = (np.arange(N)+.5)/N; q = rng.random((12, 4)); grain = cloud(3, 90, 1.2, 11)-.5; fine = cloud(16, 220, 1., 12)-.5
    butt = np.abs((x[None]-q[row, 0]+.5) % 1-.5)*1.5 < .0022                                     # one end joint a board
    shadow = np.clip((f-.88)/.05, 0, 1); lip = np.clip((.05-f)/.05, 0, 1)                          # the board above throws its shadow on the top of this one
    b = (1+.04*(q[row, 1]-.5)+.035*grain+.025*fine)*(1-.5*shadow)*(1-.22*lip)*(1-.25*butt)*(1-.05*(cloud(5, 5, 1.6, 13) > .8))
    h = .011*(1-f)+.0003*grain+.0002*fine-.001*butt
    s = from_height(blur(h, .6), 1.5); s[..., 1] = np.clip(s[..., 1], -.6, .9)
    return grey(b), s, .62+.12*grain+.1*shadow

def synth_shingle():
    row, f = course(16); x = (np.arange(N)+.5)/N*2.24; b, up = np.ones((N, N)), np.zeros((N, N))
    for r in range(16):                                                                            # tabs of 90 to 250 mm; every other one is the thicker layer
        w = rng.uniform(.09, .25, 2*rng.integers(6, 8)); e = np.concatenate([[0], np.cumsum(w/w.sum()*2.24)]); i = np.searchsorted(e, (x+rng.random()*2.24) % 2.24, 'right')-1
        inside = np.nonzero(row[:, 0] == r)[0]; b[inside] = 1+.34*(rng.random(len(w))[i]-.5)+.06*(i % 2); up[inside] = (i % 2)*.003
    grit = rng.random((N, N)); shadow = np.clip((f-.86)/.06, 0, 1); foot = np.clip((.07-f)/.07, 0, 1)
    h = .007*(1-f)+up+.0022*(blur(grit, .8)-.5)
    return grey(b*(1+.5*(grit-.5)+.1*(cloud(6, 6, 1.6, 21)-.5))*(1-.45*shadow)*(1-.25*foot)), np.clip(from_height(blur(h, .5), 2.24), -.8, .8), .9+0*b

def synth_wear():
    """c = blotches, a = small spots; s = runs of dirt down a wall, a = cracks. Blotches and runs are spread evenly over 0..1, so smoothstep(.7, .8, x) means the top quarter."""
    blot = .6*cloud(4, 4, 1.3, 31)+.4*cloud(18, 18, 1.1, 32); spot = cloud(60, 60, 1.6, 33)
    # runs: narrow, long, with ragged edges, wandering a little
    j, i = np.mgrid[0:N, 0:N].astype(float); wob = (cloud(5, 3, 1.8, 34)-.5)*9
    run = map_coordinates(.55*cloud(28, 1.6, 1.1, 35)+.3*cloud(90, 3, 1., 36)+.15*cloud(120, 60, 1., 37), [j, (i+wob) % N], order=1, mode='grid-wrap')
    even = lambda a: a.argsort(axis=None).argsort().reshape(N, N)/N**2
    # cracks: edges between scattered cells, pushed about; only some of them
    p = np.random.default_rng(38).random((26, 2))*N; wx, wy = (cloud(9, 9, 1.4, 39)-.5)*70, (cloud(9, 9, 1.4, 40)-.5)*70; d = []
    for a, b in p: dx, dy = (i+wx-a+N/2) % N-N/2, (j+wy-b+N/2) % N-N/2; d.append(np.hypot(dx, dy))
    d = np.sort(np.stack(d), 0); keep = np.clip((cloud(4, 4, 1.6, 41)-.45)/.1, 0, 1); crack = np.clip(1.6-(d[1]-d[0]), 0, 1)*keep
    c = np.repeat(even(blot)[..., None], 3, 2)*2; s = np.stack([even(run)*2-1, blur(crack, .5)*2-1], -1)
    return c, s, spot
SYNTH = dict(synth_siding=synth_siding, synth_shingle=synth_shingle, synth_wear=synth_wear)

def bake(name):
    """-> c and s slices (u1), steepest slope stored, how flat it comes out"""
    s, metres, _, _, o = M[name]; c, slope, r = SYNTH[s]() if s in SYNTH else photo(s, **o)
    if name != 'wear': c = np.minimum(c, 2-.5/np.maximum(c, 1.5)**2); c = c/c.mean((0, 1))   # bright grains: bend instead of clipping
    if name != 'wear': r = np.full((N, N), o.get('rough', r.mean()))
    if not (np.isfinite(c).all() and np.isfinite(slope).all()): raise ValueError(f'{name}: holes in the picture')
    top = 1. if name == 'wear' else float(np.clip(np.quantile(np.abs(slope), .995), .08, 1.2))
    u8 = lambda a: np.clip(a*255+.5, 0, 255).astype('u1'); sl = u8(slope/top*.5+.5)
    return name, np.dstack([u8(c/2), u8(r)]), np.dstack([sl[..., 0]]*3+[sl[..., 1]]), top, float((c@LUM).std())

def look(done):
    im = Image.new('RGB', (8*250, -(-len(done)//4)*250))
    for i, (n, c, s, *_) in enumerate(done):                                                       # twice across, lit from the upper left
        sl = (np.dstack([s[..., 0], s[..., 3]])/127.5-1); sh = np.clip(1+1.2*(sl[..., 0]*.7-sl[..., 1]*.7), .2, 2)[..., None]; a = c[..., :3]/255.
        for k, b in enumerate((a, a*sh)): im.paste(Image.fromarray((np.clip(np.tile(b, (2, 2, 1))*.7, 0, 1)**(1/2.2)*255).astype('u1')[::-1]).resize((246, 246), Image.BOX), ((i % 4*2+k)*250, i//4*250))
    im.save(TMP/'bake.jpg', quality=90)

def main(names):
    TMP.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as x: done = list(x.map(bake, names or M))
    look(done); print(' '.join(f'{n} top {t:.2f} sd {d:.2f};' for n, _, _, t, d in done))
    if names: return
    jobs = []
    for g in range(0, len(M), GROUP):
        for k, part in ((1, 'c'), (2, 's')):
            f = TMP/f'{part}{g//GROUP}.rgba'; np.stack([d[k] for d in done[g:g+GROUP]]).tofile(f); jobs.append((f, OUT/f'{part}{g//GROUP}.ktx2', len(done[g:g+GROUP]), *((128, 2.5) if part == 'c' else (64, 5))))
    with ThreadPoolExecutor(3) as x: print(*x.map(lambda j: subprocess.run(['node', str(ROOT/'pipeline/materials/encode.mjs'), j[0], j[1], str(N), *map(str, j[2:])], check=True, capture_output=True, text=True).stdout.strip(), jobs), sep=', ')
    print('total', sum(j[1].stat().st_size for j in jobs)//1024, 'KB'); [j[0].unlink() for j in jobs]
    rows = ',\n'.join(f"  {(n+':').ljust(17)}[{m}, {t:.3f}, '{old}', {json.dumps(use)}]" for (n, (_, m, old, use, _)), (_, _, _, t, _) in zip(M.items(), done))
    if "<table>" in TS.read_text(): TS.write_text(re.sub(r'(// <table>[^\n]*\n).*?(// </table>)', lambda k: f'{k[1]}export const SURFACES = {{\n{rows},\n}} as const\n{k[2]}', TS.read_text(), flags=re.S))

if __name__ == '__main__': main(sys.argv[1:])
