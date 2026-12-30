"""The buildings of today where the scan of September 2022 is out of date: new ones come in, what they replaced goes, one under way is a bare frame or cleared ground.        usage: python -m pipeline.buildings.renew SRC ...  lists them, from the saved scans of a build
A building on today's maps (since.drawn) or on a lot whose records say it stands (since.sites) is new only where the scan saw something else: bare ground, or a building of another outline and height. In doubt the scan is right.
Floors: the map's, else the permit's, else as many as its homes need. Shapes: mapped parts where there are any; else a tower on a podium, a set-back top floor, plant rooms; an ordinary house as the bylaw has it, in line with its neighbours."""
import re, sys, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy import ndimage as ndi
from shapely.geometry.polygon import orient
from pipeline.common.grid import WORK, SRC, parse, leaves
from pipeline.common.scan import DIR
from pipeline.common.landmarks import replaced, outline
from pipeline.buildings.shape import polys, biggest, bearing, turn, tidy
from pipeline.buildings.since import near, sites, drawn, text, NUM, WORD, NOW, ROLL
OFFICE = ('office', 'hospital', 'university', 'school', 'college', 'commercial', 'industrial', 'public', 'civic', 'government', 'train_station', 'fire_station', 'warehouse', 'sports_centre', 'library')
def metres(floors, cls): return floors*(3.9 if cls in OFFICE else 3.)+(1.6 if floors > 3 else .6)
def year(d): return float(d[:4])+(float(d[5:7])-1)/12 if isinstance(d, str) else np.nan
def risen(start, floors): return float(np.clip((NOW-start-.5)/(.5+.055*floors), 0, 1))          # the share of a building under way that stands: a low one takes a year, 40 floors two and a half

def tower(O, floors, cls, words):
    """A podium over the whole outline and one tower on it (two if the permit says so) -> [(outline, floors, on top)] in the building's own frame."""
    size = max(1300., .45*O.area*(floors < 16)) if cls in OFFICE else 760.; m = re.search(NUM+r'[\s\-]*(?:st[oa]re?y|storeys|level)s?[^.]{0,25}podium', words); foot = min(WORD.get(m[1]) or int(m[1]), 8) if m else 3 if floors < 20 else 5; n = 2 if O.area > 2.6*size and re.search(r'two [^.]{0,40}towers', words) else 1
    b = O.buffer(-2.5, join_style='mitre').bounds; mid = np.array([b[0]+b[2], b[1]+b[3]])/2; wide = np.array([b[2]-b[0], b[3]-b[1]]); ax = int(wide[1] > wide[0]); r = np.zeros(2); r[ax] = min(wide[ax]/n-8*(n > 1), 1.25*np.sqrt(size))/2; r[1-ax] = min(wide[1-ax], size/(2*r[ax]))/2; out = []
    for k in range(n):
        c = mid.copy(); c[ax] += (k-(n-1)/2)*wide[ax]/n; q = biggest(shapely.box(*(c-r), *(c+r)).intersection(O.buffer(-1, join_style='mitre')))
        if q.area > 200: out += [(q, floors, 0.), (biggest(shapely.box(*(c-.55*r), *(c+.55*r)).intersection(q)), floors, 4.2)]
    return [(O, foot, 0.)]+out if out else [(O, floors, 0.)]

def plan(g, floors, cls, H=np.nan, parts=(), base=np.nan, words='', share=1.):
    """Its shape: [(outline, height above the ground)]. H: its height where that is known. share < 1: only so much of it stands, and nothing is on its roof."""
    a = bearing(g); c = np.array(g.centroid.coords[0]); O = shapely.transform(g, lambda x: turn(x-c, a)); back = lambda q: shapely.transform(q, lambda x: turn(x, -a)+c); flat = cls in OFFICE
    if len(parts):
        low = min(base if base > 0 else 99, *(f for _, f in parts)); out = [(O, low*(1.6 if O.area > 5000 and not flat and low < 5 else 1), 0.)]+[(shapely.transform(q, lambda x: turn(x-c, a)), f, 0.) for p, f in parts if f > low for q in polys(p.intersection(g)) if q.area > 25]; top = max(out, key=lambda x: x[1])
        if top[0].area > 60 and floors > 3: r = np.sqrt(.3*top[0].area)/2; out.append((biggest(top[0].centroid.buffer(r, cap_style='square').intersection(top[0])), top[1], 3.6))
    elif floors >= 10 and O.area > (1750 if flat else 1030): out = tower(O, floors, cls, words)
    elif floors >= 4 and O.area > 300:
        q = biggest(O.buffer(-1.8, join_style='mitre')); out = [(O, floors-1, 0.), (q, floors, 0.)] if floors > 4 and not flat and q.area > .6*O.area else [(O, floors, 0.)]; x, y = O.representative_point().coords[0]; r = (3., 4.5) if floors < 8 else (4., 6.)
        hut = shapely.box(x-r[0], y-r[1], x+r[0], y+r[1]).intersection(O.buffer(-2)); out += [(biggest(hut), floors, 3.)] if hut.area > 25 else []
    else: out = [(O, floors, 0.)]
    if not H > 0: H = metres(floors, cls)
    k = H/metres(floors, cls); out = [(q, metres(f, cls)*k+up) for q, f, up in out if share == 1 or not up]; return [(orient(back(q), 1.), float(min(h, share*H) if share < 1 else h)) for q, h in out if q.area > 10]

def block(lot, homes, floors):
    """The outline of an apartment house on its lot when no map has it: as large as its homes need, three metres from the lot's edge at least."""
    want = np.clip(homes*88/floors if homes > 0 else .55*lot.area, .35*lot.area, .75*lot.area); d = next((d for d in np.arange(3, 12, .5) if lot.buffer(-d, join_style='mitre').area < want), 3); q = biggest(lot.buffer(-d, join_style='mitre')); return tidy(q) if q.area > 120 else q

def homestead(lot, road, lane, beside, homes=1):
    """What the bylaw allows on an ordinary lot -> [(outline, class, height)]: a house in line with its neighbours and a garage at the lane, or, for more homes, a row along the street and a second one behind a court."""
    a = bearing(lot); c = np.array(lot.centroid.coords[0]); to = lambda g: shapely.transform(g, lambda x: turn(x-c, a)); back = lambda q: shapely.transform(q, lambda x: turn(x, -a)+c); b = to(lot).bounds; k = road.query_nearest(lot.centroid, max_distance=90, all_matches=False); wide = np.array([b[2]-b[0], b[3]-b[1]])
    v = turn(shapely.get_coordinates(shapely.shortest_line(lot.centroid, road.geometries[k[0]]))[1]-c, a) if len(k) else wide*(wide == wide.max()); ax = int(abs(v[1]) > abs(v[0])); s = 1 if v[ax] > 0 else -1; D, W = wide[ax], wide[1-ax]; edge = s*(b[ax+2] if s > 0 else b[ax])          # ax: the way from the street to the lane
    def box(f, r, l, w): q = np.zeros((2, 2)); q[:, ax] = sorted((s*(edge-f), s*(edge-r))); q[:, 1-ax] = b[1-ax]+l, b[1-ax]+l+w; return biggest(back(shapely.box(*q[0], *q[1])).intersection(lot.buffer(-.6, join_style='mitre')))
    f = [edge-max(s*q.bounds[ax], s*q.bounds[ax+2]) for q in map(to, beside) if 60 < q.area < 400]; f = np.clip(np.median(f) if f else .2*D, 2.4, max(.28*D, 2.5)); f = min(f, 6.) if homes > 3 else f; side = max(1.2, .1*W, (W-14)/2) if homes <= 3 else min(max(1.2, .1*W), 3.)
    if homes > 3:
        r = f+np.clip(.36*D, 9, 12); n = int(np.ceil((W-2*side)/36)); w = (W-2*side-3*(n-1))/n; rear = min(D-1.5-r-6.5, 11.); out = [(box(*y, side+k*(w+3), w), 'terrace', 9.6) for y in [(f, r)]+[(D-1.5-rear, D-1.5)]*int(rear > 7) for k in range(n)]
    else:
        r = f+np.clip(.4*D, 9, 17); out = [(box(f, r, side, W-2*side), 'house', 7.4)]; q = np.zeros(2); q[ax] = s*(edge-D); q[1-ax] = (b[1-ax]+b[3-ax])/2
        if D > r+13 and len(lane.query(shapely.Point(turn(q, -a)+c), 'dwithin', distance=6)): out.append((box(D-7.2, D-.8, 1.2, min(6.2, W-2.4)), 'garage', 3.4))
    return [x for x in out if x[0].area > 25]

def seen(G, s):
    """What the scan has in each outline -> low: share of it with the ground bare; high, top: a tenth, a fiftieth of it is higher; fit: how well it sits on what stands there (over .5: it is that building)."""
    from pipeline.buildings.footprints import raster, contrast, R
    if 'known' not in s: s['known'] = ndi.uniform_filter(s['bare'].astype('f4'), 5) > .25
    area = shapely.area(G); by = np.argsort(-area); G = np.asarray(G)[by]; out = np.zeros((4, len(G)))          # small ones last, or a tower would be hidden under its podium
    if not len(G): return out
    A = raster(list(G), np.arange(1, len(G)+1), tr=s['tr']).ravel(); k = np.flatnonzero(A); h = s['hgt'].ravel()[k]; bare = (h < 1.5) & s['known'].ravel()[k]; o = np.lexsort((h, A[k])); h = np.r_[h[o], 0]; n = np.bincount(A[k], minlength=len(G)+1)[1:]; at = np.r_[0, np.cumsum(n)][:-1]
    part = lambda q: np.where(n > 0, h[at+(q*np.maximum(n-1, 0)).astype(int)], 0.); got = np.array([np.bincount(A[k], bare, len(G)+1)[1:]/np.maximum(n, 1), part(.9), part(.98), contrast(list(G), s).max(1)])
    if 'over' in s and s['over'].any(): got[3] = np.where(np.bincount(A[k], s['over'].ravel()[k], len(G)+1)[1:] > .25*np.maximum(n, 1), 1., got[3])          # under a deck the scan says nothing: what the map has stays as it is
    hid = n < .5*area[by]/R**2
    if hid.any() and not hid.all(): got[:, hid] = seen(G[hid], s)          # those that others cover, by themselves
    out[:, by] = got; return out

def judge(box, s, S):
    """The maps' buildings, each with `state` new | frame | site | '' (the scan has it), share (how much stands), floors, H (height) and its lot (row of S, -1: none)."""
    C = drawn(box); G = C.geometry.values; area = shapely.area(G); P = near('osm_building_parts', box); at = {k: i for i, k in enumerate(C.id)}; parts = [[] for _ in G]; kind = C.cls.fillna('').values.astype(object)
    for q, f, h, k in zip(P.geometry, P.num_floors, P.height, P.building_id):
        if k in at and (f > 0 or h > 0): parts[at[k]].append((biggest(shapely.make_valid(q)), f if f > 0 else max(round(h/3), 1)))
    C['parts'] = parts; most = np.array([max((f for _, f in p), default=np.nan) for p in parts]); C['base'] = C.floors.where(C.floors < most); C['floors'] = np.fmax(C.floors.values.astype(float), most); mapped = C.floors.notna().values; C['lot'] = -1; i, j = shapely.STRtree(S.geometry.values).query(C.geometry.representative_point().values, 'within'); C.loc[i, 'lot'] = j
    L = S.reindex(C.lot).reset_index(drop=True); room = (area > .2*np.nan_to_num(shapely.area(L.geometry.values), nan=0)); told = (area >= pd.Series(area).groupby(C.lot).transform('max').values) & (C.lot >= 0).values & room; kind[(kind == 'commercial') & (L.homes > 10).values] = 'apartments'          # the permit describes the largest on its lot, unless that is only an old house
    need = np.ceil(L.homes.astype(float).values*88/np.maximum(area, 1)); C['floors'] = C.floors.fillna(L.floors.astype(float).where(told)).fillna(pd.Series(need).where(told & (need > 1) & (need < 46) & (kind != 'terrace'))); C.loc[kind == 'detached', 'floors'] = 2.2
    height = lambda f: np.array([metres(x, k) if x > 0 else np.nan for x, k in zip(f, kind)]); H = height(C.floors); tag = C.height.where((C.height*100-(C.height*100).round()).abs() < 1e-6).values; H = np.where((tag > .7*H) & (tag < 1.7*H) | np.isnan(H), tag, H); known = np.isfinite(H)          # a mapper's height; a machine's guess has many decimals
    flats = np.isin(kind, ['apartments', 'dormitory', 'residential']); C['floors'] = C.floors.fillna(pd.Series(np.where(flats & (area > 400), 6., np.where(flats | (kind == 'terrace'), 3., 1.)))); H = np.where(known, H, np.where(flats | (kind == 'terrace'), height(C.floors), np.where(kind == 'hospital', 25., np.where(area > 1500, 9., np.where(area > 300, 6., 4.)))))
    H = np.where(~known & ((L.house == True) | (L.state == 'new') & room).values & (area > 70), np.maximum(H, 7.4), H); low, high, top, fit = seen(G, s); osm, old, fresh = (C.source == 'osm').values, C.old.values, (L.state == 'new').values & (known | room)
    more = known & (H > 10) & (H > 1.4*top+4); off = (fit < .3) & (high < 16)          # higher than what the scan saw; not the outline of what it saw
    new = more & ((low > .25) | off) | (low > .6) & ((area > 300) | known & (area > 60)) | fresh & ((low > .3) | off | more & (mapped | (fit < .6))) | ~osm & np.where(C.source == 'by', low > .5, (low > .3) | (fit < np.where(kind == 'detached', .45, .2)) | (H > top+6))
    new &= (area > 60) & ~old & (known | (kind != 'parking')); done = (L.titles > 2).values; frame = (C.frame.values & ~done | C.dug.values & (mapped | room & (area > 400) & (low > .6)) & (L.state != 'new').values & ~(L.share > .55).values) & ((low > .3) | off | mapped & more)
    state = np.where(frame, 'frame', np.where(new, 'new', '')).astype(object); share = np.ones(len(C)); began = np.fmax(np.fmax([year(d) for d in L['first']], [year(d) for d in L.pulled]), [float(m)-1 if m else np.nan for m in C.made])
    for k in np.flatnonzero(frame): share[k] = risen(began[k], C.floors[k]) if began[k] > 2000 else known[k]
    gone = old & (low > .8) & (area > 300) & ~(L.state == 'new').values; state[gone] = 'site'; share[gone] = 0          # on an older map than the scan, which saw bare ground
    state[(shapely.area(shapely.intersection(G, outline())) > .5*area) | C.id.astype(str).isin(replaced()).values] = ''; return C.assign(H=H, state=state, share=share, known=known, low=low, high=high, fit=fit, kind=kind)

def change(t, s, box, used):
    """The numbered outlines of a tile -> those of today: less what was pulled down, and what is new; one that had no outline comes last and gets a new number. Sets s['plan'] {bid: [(outline, height)]}, the shapes of all that is new, and s['pulled'], where the scan is out of date."""
    from pipeline.buildings.footprints import HALF, number
    S = sites(box); S = S[shapely.area(shapely.intersection(S.geometry.values, outline())) < .3*S.area].reset_index(drop=True); C = judge(box, s, S); G = C.geometry.values; T = t.geometry.values; low, _, high, fit = seen(T, s); bare, tall, *_ = seen(shapely.buffer(S.geometry.values, -2), s); tree, lots = shapely.STRtree(T), shapely.STRtree(S.geometry.values)
    fixed = (t.id.astype(str).isin(replaced()) | (shapely.area(shapely.intersection(T, outline())) > .6*t.area)).values; of = np.full(len(t), -1); i, j = lots.query(t.geometry.representative_point().values, 'within'); of[i] = j; drop = np.zeros(len(t), bool); road = near('osm_roads', box); street, lane = (shapely.STRtree(road.geometry[road['class'].isin(k)].values) for k in (list(HALF), ['service', 'living_street']))
    take = []; ctree = shapely.STRtree(G); src = C.source.values                 # where several maps draw the same building: the one that knows its parts, then its floors, then the larger. OpenStreetMap's own lie one in the other: a tower on its podium
    for k in sorted(np.flatnonzero(C.state != ''), key=lambda k: (not C.parts[k], not C.known[k], -G[k].area)):
        if not any(G[j].intersection(G[k]).area > (.8*max(G[k].area, G[j].area) if src[j] == src[k] == 'osm' else .4*min(G[k].area, G[j].area)) for j in ctree.query(G[k], 'intersects') if j in take): take.append(k)
    made = []; note = []; right = set(C.id[(C.state == '') & ~C.old].astype(str)); still = t.id.fillna('').astype(str).str.split('#').str[0].isin(right).values & (fit > .4)          # on the map of today, and the scan has it
    for k, r in enumerate(S.itertuples()):                                         # lot by lot, what the records say
        here = np.flatnonzero(of == k); mapped = [c for c in take if C.lot[c] == k and C.share[c] > .2]; f, state = r.floors, r.state; H = metres(f, 'apartments') if f > 0 else 9.
        if state == '' or fixed[here].any() or r.geometry.area > 8000: continue          # on a campus only what a map has redrawn changes
        if not r.gone and not mapped and ((bare[k] < .5 and tall[k] > 3) or state == 'site' or ((high[here] > .7*H) & (fit[here] > .3)).any() or len(here) and (low[here] < .4).all() and fit[here].max() > .45 and H < 1.6*high[here].max()+4): continue          # the scan has it already, or nothing says that this is another
        if r.house and not year(r.pulled) >= 2022.45 and ((high[here] > 5) & (fit[here] > .5)).any(): continue          # pulled down half a year before the scan: what stands there in it is the new one's frame
        share = 1. if state == 'new' else min(r.share+.42*(NOW-ROLL), 1, risen(max(year(r.first), year(r.pulled)), f)) if r.share > .15 and f > 0 else 0; mine = []; stays = here[(high[here] > 45) & (not r.felled >= 10)]; here = np.setdiff1d(here, stays)
        if len(stays) and not mapped: continue                                     # a tower on this lot is not what the permit for its neighbour pulled down
        if mapped: pass
        elif (r.house or f <= 3 and r.homes > 0) and share == 1: mine = [(q, c, h, [(q, h)]) for q, c, h in homestead(r.geometry, street, lane, [T[j] for j in tree.query(r.geometry, 'dwithin', distance=9) if of[j] != k], 1 if r.house else r.homes)]
        elif f*share >= 2 and not r.house: q = block(r.geometry, r.homes, f); mine = [(q, 'apartments' if state == 'new' else 'construction', H*share, plan(q, f, 'apartments', words=text(r.text) if isinstance(r.text, str) else '', share=share))]
        elif not r.gone: continue
        drop[here[~still[here]] if mapped else here] = True; made += [(dict(id=f'since:{r.id}', name=None, source='since', height=h, floors=f, cls=c), q, p) for q, c, h, p in mine if q.area > 25]
        if not mapped: note.append((r.geometry, 'house' if r.house else 'lot', state if state == 'new' or not mine else 'frame', H*share if mine else 0, r.address if isinstance(r.address, str) else r.at[0], r.why))
    row = {}; draw = []
    for n, k in enumerate(t.id.fillna('').astype(str)):
        if '#' not in k or k.split('#')[0] not in row: row[k.split('#')[0]] = n
    for c in sorted(take, key=lambda c: G[c].area):                                 # what the maps have redrawn; what they draw and the scan has too stays
        r = C.iloc[c]; k = row.get(str(r.id)); hit = tree.query(G[c], 'intersects'); same = shapely.area(shapely.intersection(T[hit], G[c]))/shapely.area(T[hit]); own = still[hit] & ~drop[hit] & (hit != k); drop[hit[(same > .4) & ~own & ~fixed[hit]]] = True; note.append((G[c], 'map', r.state if r.share > .2 else 'site', r.H*r.share, r['name'], f'scan {r.low:.0%} bare, {r.high:.0f} m, fit {r.fit:.2f}; '+(S.why[r.lot] if r.lot >= 0 else '')))
        if k is not None: drop[k] = True
        if r.share > .2: draw.append((k, dict(id=r.id, name=r['name'], source=r.source, height=r.H, floors=r.floors, cls='construction' if r.state == 'frame' else r.cls), T[k] if k is not None and T[k].intersection(G[c]).area > .85*T[k].union(G[c]).area else G[c], r))
    live = shapely.STRtree(T[~drop]); done = []; plans = {}; add = []; out = t.copy()
    def free(g):
        q = [*live.geometries[live.query(g, 'intersects')], *(x for x in done if x.intersects(g))]; u = shapely.union_all(q).buffer(.03, join_style='mitre') if q else shapely.Polygon(); g = biggest(g.difference(u)) if q else g; clean = tidy(g) if g.area > 25 else g; g = clean if clean.intersection(u).area < .2 else g; done.append(g); return g
    for k, d, g, r in draw:
        if (g := free(g)).area < 25: continue
        p = plan(g, r.floors, r.kind or ('apartments' if r.floors > 3 else ''), r.H, r.parts, r.base, share=r.share if r.state == 'frame' else 1.)
        if k is None: add.append((d, g, p)); continue
        drop[k] = False; plans[int(t.bid.iat[k])] = p; out.iloc[k, out.columns.get_loc('geometry')] = g
        for c in ('source', 'cls', 'height', 'floors'): out.iloc[k, out.columns.get_loc(c)] = d[c]
    for d, q, p in made:
        if (g := free(q)).area > 25: add.append((d, g, [(x, h) for a, h in p if (x := biggest(a.intersection(g))).area > 10]))
    s['pulled'] = [g for g, a, d in zip(T, t.bid, drop) if d or a in plans]+done; out = out[~drop]
    if add:
        more = gpd.GeoDataFrame([d | dict(base=np.nan, built=np.nan, deck=False, lid=False) for d, *_ in add], geometry=[g for _, g, _ in add], crs=t.crs); more['bid'] = number(more, used); e, n = parse(s['src']); c = more.geometry.centroid; more['mine'] = (c.x >= e) & (c.x < e+SRC) & (c.y >= n) & (c.y < n+SRC); plans |= {int(b): p for b, (*_, p) in zip(more.bid, add)}
        out = gpd.GeoDataFrame(pd.concat([out, more[[c for c in t.columns if c in more]].astype({c: k for c, k in t.dtypes.items() if c in more and c != 'geometry'})], ignore_index=True), geometry='geometry', crs=t.crs)
    s['plan'] = plans; zone = shapely.union_all(s['pulled']).buffer(.5)
    if 'town' in s: L = s['town']; s['town'] = L[~(shapely.area(shapely.intersection(L.geometry.values, zone)) > .35*L.area).values].reset_index(drop=True)          # else they would come back from there
    s['note'] = pd.DataFrame(note, columns=['geometry', 'by', 'state', 'height', 'name', 'why']); print('since the scan:', s['note'].groupby(['by', 'state']).size().to_dict(), '| outlines gone', int(drop.sum()), 'redrawn', len(plans)-len(add), 'added', len(add)); return out.reset_index(drop=True)

def forget(s, fp):
    """Takes what is gone out of the saved scan, so that no step after this one makes trees, balconies or missing buildings of it -> the cells."""
    from pipeline.buildings.footprints import raster, N
    if not s['pulled']: return np.zeros((N, N), bool)
    old = fp.geometry[~fp.method.eq('post2022')].buffer(.5, join_style='mitre'); m = (raster([g.buffer(1.5) for g in s['pulled']], tr=s['tr'], dtype='uint8') > 0) & ~(raster(list(old), tr=s['tr'], dtype='uint8') > 0)
    s['hgt'][m] = 0; s['roof'][m] = -np.inf; s['planar'] &= ~m; s['veg'] &= ~m; return m

def unlabel(src, m):
    """The same for the points themselves, after common.labels: 7, noise."""
    from pipeline.buildings.footprints import M, R, N
    e, n = parse(src)
    for l in leaves(src) if m.any() else []:
        a, b = parse(l); r = np.load(DIR/f'{l}.npy', mmap_mode='r+'); i = np.clip(((n+SRC+M-b-r['y']/100)/R).astype(int), 0, N-1); j = np.clip(((a-e+M+r['x']/100)/R).astype(int), 0, N-1); r['lab'][m[i, j] & (r['c'] == 0)] = 7; r.flush()

def saved(src):
    """A built tile as change() wants it: its outlines and the scan's heights."""
    from pipeline.buildings.footprints import M, R, N, from_origin
    e, n = parse(src); z = np.load(WORK/'G5'/f'{src}_scan.npz'); g = z['g']; k = np.zeros(g.shape, bool); k[:, 1:] = np.diff(g, axis=1) != 0; k[1:] |= np.diff(g, axis=0) != 0          # where no ground was seen the raster repeats itself
    s = dict(src=src, tr=from_origin(e-M, n+SRC+M, R, R), hgt=z['hgt'], veg=z['veg'], known=k); t = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet').rename(columns={'class': 'cls'}); return s, t[~t.source.eq('since')].assign(mine=True).reset_index(drop=True), shapely.box(e, n, e+SRC, n+SRC)

if __name__ == '__main__':
    for src in sys.argv[1:]:
        s, t, box = saved(src); change(t, s, box, set(t.bid)); q = s['note'].sort_values('height', ascending=False)
        for r in q[q.by != 'house'].itertuples(): c = r.geometry.centroid; print(f'{r.state:6}{r.by:4}{r.height:6.0f} m {r.geometry.area:7.0f} m2  E{c.x:.0f} N{c.y:.0f}  {r.name or ""}: {r.why}')
