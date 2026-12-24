"""Walls and roof of every building, from evidence. usage: python -m pipeline.style.assign 490500_5458500"""
import sys, json, colorsys, numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import WORK, SRC, parse
from pipeline.style.palettes import ERAS, ROOF, wall
from pipeline.style.known import KNOWN
from pipeline.photos import seen

RES = {'apartments', 'residential', 'house', 'detached', 'semidetached_house', 'terrace', 'dormitory', 'bungalow'}
MATERIAL = {'glass': 1, 'brick': 4, 'stone': 4, 'clay': 4, 'concrete': 3, 'cement_block': 3, 'wood': 5, 'metal': 6}

def vec(name): return gpd.read_parquet(WORK/'vec'/f'{name}.parquet')

def buildings(src):
    """-> (GeoDataFrame bid,id,name,source,cls,floors,h,ground, where it came from)."""
    p = WORK/'G5'/f'{src}_buildings.parquet'
    if p.exists():
        b = gpd.read_parquet(p); h = (b.roof_max-b.ground).where(lambda v: v > 1)
        return b.assign(h=h.fillna(b.height).fillna(b.floors*3.2).fillna(3.), cls=b['class']), 'G5'
    b = gpd.read_file(WORK/'slice/fp.gpkg'); att = {}
    with open(WORK/'slice/rf_lo'/f'{src}.city.jsonl') as f:
        next(f)
        for line in f:
            for o in json.loads(line)['CityObjects'].values():
                a = o.get('attributes', {})
                if 'bid' in a: att[a['bid']] = (a.get('rf_h_ground'), a.get('rf_h_roof_70p'))
    g = np.array([att.get(i, (np.nan, np.nan)) for i in b.bid], float); h = pd.Series(g[:, 1]-g[:, 0], index=b.index).where(lambda v: v > 1)
    return b.assign(h=h.fillna(b.height).fillna(3.), ground=g[:, 0], cls=None, floors=np.nan, source='slice'), 'slice'

def osm(b):
    """OSM tags by id; parts fill what the outline lacks (largest part wins)."""
    cols = ['facade_color', 'facade_material', 'roof_color', 'roof_material']
    o = vec('osm_buildings').drop_duplicates('id').set_index('id')
    parts = vec('osm_building_parts'); parts = parts.assign(a=parts.area).sort_values('a', ascending=False).groupby('building_id')[cols].first()
    key = b.id.fillna('').str.split('#').str[0]
    t = o[cols+['class', 'subtype', 'name', 'num_floors']].reindex(key)
    t[cols] = t[cols].astype(object).fillna(parts.reindex(key).astype(object))
    return t.set_index(b.index)

ZONES = dict(R1='RS', C1='C-', C2='C-', I1='I-', I1A='I-') | {z: 'RM' for z in ('R2', 'R2R', 'R3', 'R3R', 'R4', 'R4R', 'R5')}
def parcels(b):
    """year_built, tax rows and zoning of the parcel covering most of each footprint."""
    p = vec('city_parcels_info').reset_index(drop=True); g = b.geometry.values
    i, j = p.sindex.query(g, predicate='intersects')
    m = pd.DataFrame(dict(i=i, a=shapely.area(shapely.intersection(g[i], p.geometry.values[j])), year=p.year_built.astype('float').values[j],
                          rows=p.tax_rows.values[j], zone=p.zoning_district.values[j]))
    m = m[m.a > 0].assign(a=lambda t: t.a.round())                   # stacked strata parcels share a shape
    m = m[m.a >= m.groupby('i').a.transform('max')]
    t = m.groupby('i').agg(year=('year', 'median'), rows=('rows', 'sum'), zone=('zone', 'first'))
    t = t.reindex(range(len(b))); t['drawn'] = np.nan
    for col, f in (('drawn', 'by_buildings'), ('zone', 'by_zoning')):          # Burnaby: the few years it knows, and its zones in the City's words
        q = vec(f); v = q.built.astype(float) if col == 'drawn' else q.kind.map(ZONES); i, j = q.sindex.query(shapely.point_on_surface(g), predicate='within'); v = pd.Series(v.to_numpy()[j], i).groupby(level=0).first(); t[col] = t[col].fillna(v)
    return t.set_index(b.index)

def heritage(b):
    h = vec('city_heritage_sites'); h = h[h.category == 'Buildings']
    i, _ = b.sindex.query(h.geometry, predicate='dwithin', distance=6)[::-1]
    out = np.zeros(len(b), bool); out[i] = True; return out

def roofs_intensity(b, src):
    """Per building: percentile (0..1) of its median roof-point intensity among the tile's roof points."""
    e0, n0 = parse(src); R = .5; n = int((SRC+120)/R)
    lab = rf.rasterize(zip(b.geometry, range(1, len(b)+1)), out_shape=(n, n), transform=from_origin(e0-60, n0+SRC+60, R, R), dtype='int32')
    f = scan_read(src); k = f.label == 6
    x, y, v = np.asarray(f.x)[k], np.asarray(f.y)[k], np.asarray(f.intensity)[k]
    r = ((n0+SRC+60-y)/R).astype(int); c = ((x-e0+60)/R).astype(int); ok = (r >= 0) & (r < n) & (c >= 0) & (c < n)
    who = lab[r[ok], c[ok]]; med = pd.Series(v[ok]).groupby(who).median()
    out = np.searchsorted(np.sort(v), med.reindex(range(1, len(b)+1)).values)/len(v)
    return np.where(med.reindex(range(1, len(b)+1)).isna(), .5, out)

def era(y): return next(name for end, name in ERAS if y < end)

EDGE = [1930, 1950, 1965, 1986, 2005]        # `look` counts house ages with these: 1 = before 1930 ... 6 = 2005 and later
MIDDLE = np.array([1912, 1940, 1957, 1975, 1994, 2014])
# what houses of each age measure in Vancouver, where the year is on record (medians): height, footprint m2, rise of the roof, length / width
SHAPE = np.array([[9.7, 110, 4., 1.6], [7.3, 107, 2.8, 1.4], [6.6, 126, 2., 1.57], [7., 158, 1.3, 1.85], [8.8, 150, 2.6, 1.55], [9.3, 110, 2.2, 1.5]]); SPREAD = np.array([1.8, 45, 1.2, .35])

def guess_years(b, year, house):
    """A build year for houses without one: from the shape, from the houses round about, and a little chance (the same every run)."""
    r = np.array([sorted(np.hypot(*np.diff(shapely.get_coordinates(g.minimum_rotated_rectangle)[:3], axis=0).T)) for g in b.geometry]) if len(b) else np.zeros((0, 2))
    rise = (b.roof_max-b.roof_min).fillna(1.5) if 'roof_max' in b else 1.5; f = np.c_[b.h, b.area, np.broadcast_to(rise, len(b)), r[:, 1]/np.maximum(r[:, 0], 1)]
    chance = np.array([[mix(i, 40+k)/100003 for k in range(6)] for i in b.bid]).reshape(-1, 6); score = -(((f[:, None]-SHAPE)/SPREAD)**2).clip(0, 6).sum(-1)*.5+chance*1.2
    age = np.where(np.isfinite(year), np.searchsorted(EDGE, np.nan_to_num(year, nan=0), 'right'), score.argmax(1)); idx = np.nonzero(house)[0]; k = min(9, len(idx))
    if k > 1:
        c = np.c_[b.geometry.centroid.x, b.geometry.centroid.y]; dist, j = cKDTree(c[idx]).query(c[idx], k); w = (np.isfinite(year)[idx][j]*1.+.4)*(dist < 200); w[:, 0] = 0
        near = (w[..., None]*(age[idx][j][..., None] == np.arange(6))).sum(1)/np.maximum(w.sum(1), 1e-6)[:, None]; age[idx] = np.where(np.isfinite(year[idx]), age[idx], (score[idx]+2.5*near).argmax(1))
    return MIDDLE[age]

def look(x, style):
    """One byte for the wall shader (alpha of COLOR_0, viewer/src/layers-lib/facade.ts): 10 x type + age. type 1 = house, 2 = flats, 3 = church, 0 = anything else; age 1 to 6, see EDGE."""
    cls, sub, zone = str(x.cls or ''), str(x.sub or ''), str(x.zone or '')
    t = 1 if style == 5 and x.h < 14 and x.area < 330 and cls not in ('apartments', 'dormitory', 'hotel') and not zone.startswith('RM') or cls in ('house', 'detached', 'semidetached_house', 'bungalow') else \
        3 if cls in ('church', 'cathedral', 'chapel') or sub == 'religious' else 2 if style in (2, 5) or cls in RES or sub in ('residential', 'lodging') or cls == 'hotel' else 0
    return 10*t+int(np.searchsorted(EDGE, x.y, 'right'))+1

def decide(x):
    """-> style, confidence, why"""
    zone, cls, sub = str(x.zone or ''), x.cls or '', x.sub or ''
    y, h = x.y, x.h
    res = cls in RES or sub == 'residential'
    com = cls in ('office', 'commercial', 'retail') or sub == 'commercial'
    if not (res or com or cls or sub):
        if h < 13 and x.area < 450 and zone.startswith('R'): res, cls = True, 'house'
        elif zone.startswith('RM') or (x.rows >= 20 and h > 18): res = True
        else: com = True
    old = y < 1940
    if cls == 'construction': return 3, .6, 'under construction, bare concrete'
    mat = MATERIAL.get(x.facade_material)
    if mat:
        if mat == 1 and res and h > 25: mat = 2
        if mat == 3 and res and h > 20: mat = 2
        return mat, .8, f'osm {x.facade_material}'
    if cls in ('roof', 'shed', 'garage', 'garages', 'carport', 'service', 'kiosk', 'toilets', 'parking') or sub == 'outbuilding' or (h < 4 and x.area < 80):
        return 7, .6, 'outbuilding/parkade/canopy'
    if cls in ('industrial', 'warehouse') or sub == 'industrial' or zone[:2] in ('I-', 'M-', 'IC'):
        return (4, .5, 'old brick warehouse') if old else (6, .6, 'industrial')
    if cls in ('church', 'cathedral', 'chapel') or sub == 'religious': return 4, .6, 'church'
    if (x.herit or zone.startswith('HA')) and y < 1945 and h < 50: return (5, .5, 'heritage house') if res and h < 12 and x.area < 400 else (4, .7, 'heritage')
    if cls in ('house', 'detached', 'semidetached_house', 'bungalow') and h < 14: return 5, .7, 'house'
    if res or cls == 'hotel' or sub == 'lodging':
        if h < 16:
            if old and (com or cls == 'hotel' or zone.startswith(('DD', 'DT'))): return 4, .45, 'old low block downtown'
            return 5, .55, 'low residential'
        if old: return 4, .55, 'pre-1940 block'
        if y < 1990: return (2, .55, 'slab/point tower') if h > 22 else (5, .45, 'stucco walk-up')
        return 2, .6, 'condo/hotel 1990+'
    if old: return 4, .55, 'pre-1940 commercial'
    if y < 1965: return 3, .5, 'mid-century commercial'
    if y < 1990:
        if h > 60 and x.bid % 10 < 3: return 1, .3, 'dark-glass share of 65-89 towers'
        return 3, .5, '1965-89 office'
    if h > 25: return 1, .5, '1990+ office tower'
    return (1, .3, '1990+ low commercial, glass share') if x.bid % 10 < 4 else (3, .3, '1990+ low commercial')

def mix(bid, salt): return ((int(bid)*2654435761+salt*40503) >> 7) % 100003

def shade(rgb, bid, salt, amp):
    k = 1+amp*(mix(bid, salt) % 2001/1000-1)
    return tuple(int(np.clip(round(c*k), 0, 255)) for c in rgb)

def hexrgb(s):
    if not isinstance(s, str) or len(s) != 7 or s == '#000000': return None
    h, sat, v = colorsys.rgb_to_hsv(*(int(s[i:i+2], 16)/255 for i in (1, 3, 5)))                # mappers write 'blue' and 'red'; no wall is that blue
    return tuple(int(np.clip(round(c*255), 40, 222)) for c in colorsys.hsv_to_rgb(.57 if .57 < h < .9 else h, min(sat, .2 if .5 < h < .9 else .3+.3*sat), v*(1-.35*max(sat-.5, 0)/.5)))     # nor purely white or black

def roof(x, style):
    if (c := hexrgb(x.roof_color)): return c, 'osm roof colour'
    p = x.pct
    if x.roof_material == 'glass': return (146, 170, 176), 'osm glass roof'
    if style == 5 and x.area < 500 and x.h < 14: kind = 'shingle'
    elif style == 4 and x.cls in ('church', 'cathedral'): kind = 'slate'
    else: kind = 'membrane' if p > .62 else 'gravel' if p > .35 and x.roof_material != 'membrane' else 'tar'
    if x.roof_material == 'gravel': kind = 'gravel'
    k = .75+.5*p                                                      # lidar intensity: how light
    return shade([min(c*k, 225) for c in ROOF[kind]], x.bid, 3, .05), f'{kind}, intensity p{int(p*100)}'

def floor_height(x, style):
    if x.floors > 1 and 2.7 <= x.h/x.floors <= 4.6: return x.h/x.floors
    return {1: 3.9, 2: 2.95, 3: 3.7, 4: 3.6, 5: 2.9, 6: 4.5, 7: 3.2}[style]

def main(src):
    b, origin = buildings(src); b = b.reset_index(drop=True)
    o = osm(b); par = parcels(b)
    d = pd.DataFrame(dict(bid=b.bid, id=b.id, name=b['name'].fillna(o['name']), h=b.h.astype(float), area=b.area,
        cls=b.cls.fillna(o['class']), sub=o.subtype, floors=b.floors.fillna(o.num_floors).astype(float),
        facade_color=o.facade_color, facade_material=o.facade_material, roof_color=o.roof_color, roof_material=o.roof_material,
        year=par.year, rows=par.rows.fillna(0), zone=par.zone, herit=heritage(b), pct=roofs_intensity(b, src)))
    d[['cls', 'sub', 'zone']] = d[['cls', 'sub', 'zone']].astype(object).where(d[['cls', 'sub', 'zone']].notna(), None)
    late = b.method.eq('post2022').values if 'method' in b else np.zeros(len(b), bool); d['year'] = d.year.where(~late | (d.year >= 2021), 2024.)      # newer than the scan: the roll's year is that of the house before
    house = (d.h < 14) & (d.area < 330) & (d.cls.isin(['house', 'detached', 'semidetached_house', 'bungalow']) | d.cls.isna() & d.zone.map(lambda z: z is None or str(z).startswith('R')))
    guess = pd.Series(np.where(d.h > 60, 1995, np.where(house, guess_years(b, d.year.to_numpy(float), house.to_numpy()), 1972)), d.index); d['year'] = d.year.fillna(par.drawn); d['y'] = d.year.fillna(guess)     # no year: guess
    known = {}; SEEN = seen.table('walls')
    for key, v in KNOWN.items():
        hit = d.name == key if isinstance(key, str) else b.geometry.intersects(shapely.Point(key))
        if not hit.any(): print('known not found:', key)
        for i in d.index[hit]: known[i] = v
    out = []
    for x in d.itertuples():
        if x.Index in known:
            style, w, r, fh = known[x.Index]; conf, why = 1., 'known'
            r = r or roof(x, style)[0]
        else:
            style, conf, why = decide(x)
            if np.isnan(x.year): conf -= .2; why += ' (no year)'
            pal = wall(style, era(x.y), int(np.searchsorted(EDGE, x.y, 'right'))); w = hexrgb(x.facade_color)
            p = SEEN.get(x.bid); p = p and max(p, key=lambda q: q['year']); p = None if p and late[x.Index] and float(p['year'] or 0) < 2024 else p          # a photo from before shows what stood there
            if p and p['matter'] == 'brick' and style in (1, 2, 3): style = 4
            elif p and p['matter'] in ('stucco', 'concrete', 'metal') and style == 4: style = 3
            if p: w = seen.paint(p['wall']); why += ', photo'
            elif w: why += ', osm colour'
            else: w = shade(pal[mix(x.bid, 1) % len(pal)], x.bid, 2, .05)
            r, rw = roof(x, style); why += f'; {rw}'; fh = floor_height(x, style)
        out.append((x.bid, x.id, style, *w, *r, fh, look(x, style), conf, why))
    t = pd.DataFrame(out, columns='bid id style wall_r wall_g wall_b roof_r roof_g roof_b floor_height look confidence why'.split())
    t = t.astype({c: 'u1' for c in t.columns[2:9]} | {'floor_height': 'f4', 'look': 'u1', 'confidence': 'f4'})
    # one u1[3] column each, as the contract of this job asks
    # the viewer's film curve deepens strong colours, so vivid walls (brick) are muted here to look right on screen
    w = t[['wall_r', 'wall_g', 'wall_b']].to_numpy(float); hi, lo = w.max(1, keepdims=True), w.min(1, keepdims=True); vivid = np.clip(((hi-lo)/np.maximum(hi, 1)-.35)/.15, 0, 1)
    grey = w@np.array([[.3], [.55], [.15]]); t[['wall_r', 'wall_g', 'wall_b']] = (w+(grey-w)*.25*vivid).round().astype('u1')
    t.insert(3, 'wall_rgb', list(t[['wall_r', 'wall_g', 'wall_b']].values)); t.insert(4, 'roof_rgb', list(t[['roof_r', 'roof_g', 'roof_b']].values))
    t = t.drop(columns=['wall_r', 'wall_g', 'wall_b', 'roof_r', 'roof_g', 'roof_b'])
    (WORK/'G7').mkdir(exist_ok=True); t.to_parquet(WORK/'G7'/f'{src}_style.parquet')
    report(src, b, d, t, origin)

def report(src, b, d, t, origin):
    print(f'input {origin}: {len(t)} buildings; year_built {d.year.notna().mean():.0%}; osm roof colour {d.roof_color.notna().mean():.0%}; facade material {d.facade_material.notna().mean():.0%}; known {(t.why == "known").sum()}')
    print(pd.crosstab(t['style'], d.year.map(lambda y: 'none' if np.isnan(y) else era(y)), margins=True).to_string())
    for i in np.random.default_rng(1).choice(len(t), min(20, len(t)), replace=False):
        x, s = d.iloc[i], t.iloc[i]
        print(f'{str(x["name"])[:24]:24} h={x.h:5.1f} a={x.area:5.0f} y={x.year:.0f} {x.cls}/{x["sub"]} {x.zone} mat={x.facade_material} -> {s["style"]} {tuple(map(int, s.wall_rgb))} {tuple(map(int, s.roof_rgb))} {s.confidence:.1f} {s.why}')
    e0, n0 = parse(src); S = 1.2; W = int(SRC*S)
    im = Image.new('RGB', (W, W), (40, 44, 46)); dr = ImageDraw.Draw(im)
    edge = {1: (0, 200, 255), 2: (60, 255, 150), 3: (255, 220, 0), 4: (255, 60, 40), 5: (255, 120, 255), 6: (255, 140, 0), 7: (110, 110, 110)}
    for g, s in zip(b.geometry, t.itertuples()):
        for p in getattr(g, 'geoms', [g]):
            dr.polygon([((x-e0)*S, (n0+SRC-y)*S) for x, y in p.exterior.coords], fill=tuple(map(int, s.wall_rgb)), outline=edge[s.style], width=2)
    for k, name in enumerate('glass curtain,residential glass,concrete,brick/stone,wood/stucco,industrial,blank'.split(','), 1):
        dr.rectangle([8, k*20, 22, k*20+14], fill=edge[k]); dr.text((28, k*20+2), f'{k} {name}', fill=(255, 255, 255))
    im.save(WORK/'G7/map.png')

if __name__ == '__main__': main(sys.argv[1])
