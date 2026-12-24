"""Who is where, and where the doors are: python -m pipeline.names.build 490500_5458500
-> data/work/names/SRC_names.parquet and SRC_doors.parquet (EPSG:26910; nx, ny = outward wall normal), SRC_walls.parquet: which walls have shops on the ground floor (1), which are the back (2) and which look at a street without shops (3).
The storefront survey gives every shop the middle of its lot, so it only says which building; where along the street comes from OpenStreetMap's point, else from the house number (Numbers).
Sources, best first: City storefront survey, OpenStreetMap (with Overture and UBC's own list in the towns), City business licences; civic lists, heritage register, UBC's and the District of North Vancouver's
building lists for building names. House numbers of the towns that publish none: pipeline.names.towns, once before. UBC's doors are surveyed ones."""
import sys, re, json, time, difflib, unicodedata, zlib, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.footprints import footprints
from pipeline.furniture.towns import lane_lines
from pipeline.names.text import *
from pipeline.photos import seen

OUT, PAD = WORK/'names', 150
NAMES = ['bid', 'name', 'kind', 'role', 'x', 'y', 'nx', 'ny', 'width', 'street', 'number', 'source', 'score', 'form', 'board', 'ink']
DOORS = ['bid', 'x', 'y', 'nx', 'ny', 'kind', 'number', 'real', 'width']

# UBC's points of interest as OSM would call them, and what the campus and the District use their buildings for
POI = {'cafe': 'amenity=cafe', 'restaurant': 'amenity=restaurant', 'grocery': 'shop=supermarket', 'bank': 'amenity=bank', 'retail': 'shop=yes', 'commercial_services': 'craft=yes', 'medical': 'amenity=clinic', 'child_care': 'amenity=childcare', 'library': 'amenity=library', 'worship': 'amenity=place_of_worship', 'school': 'amenity=school'}
CIVIC = {310: 'public', 510: 'school', 520: 'school', 540: 'school', 610: 'public', 710: 'public', 720: 'public', 840: 'culture', 910: 'public'}          # Burnaby's list of places
USE = {'Academic': 'school', 'Research': 'school', 'Housing': 'apartment', 'StudentHousing': 'apartment', 'Athletics': 'public', 'Commons': 'public', 'multi family': 'apartment', 'school': 'school', 'church': 'worship', 'fire': 'public', 'police': 'public', 'library': 'public', 'community centre': 'public',
       'recreation facility': 'public', 'industrial building': 'industry', 'commercial building': 'other', 'mixed use': 'other', 'amenity': 'other', 'ski': 'other'}
FRESH = '2026-05'                                                    # the storefront survey's walk: March and April 2026
MALL = 4000                                                          # m2: from here on a building may have shops with no wall to the outside

def seed(*a): return zlib.crc32(repr(a).encode())/2**32

class Area:
    def __init__(s, src):
        s.src = src; e, n = parse(src); s.box = shapely.box(e-PAD, n-PAD, e+SRC+PAD, n+SRC+PAD)
        f = footprints(src).explode(index_parts=False)
        f = f[f.geometry.area > 4].sort_values('bid').reset_index(drop=True); f = f.loc[f.assign(a=f.area).sort_values('a', ascending=False).drop_duplicates('bid').index].reset_index(drop=True)
        s.bid = f.bid.to_numpy(); s.mine = f.mine.to_numpy(bool); s.geom = shapely.make_valid(f.geometry.values); s.tree = shapely.STRtree(s.geom); s.area = shapely.area(s.geom)
        b = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet').drop_duplicates('bid').set_index('bid').reindex(s.bid)
        s.cls = b['class'].fillna('').to_numpy(); s.bname = b.name.to_numpy()
        s.high = np.nan_to_num(np.where(b.roof_max.notna(), b.roof_max-b.ground, b.height).astype(float), nan=6.)

    def load(s, name):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet', bbox=None)
        return g.iloc[np.sort(g.sindex.query(s.box, predicate='intersects'))].reset_index(drop=True)

    def walls(s):
        """Stretches of outline with free ground 1.5 m outside: bid row, start, unit tangent, normal, length."""
        ring = shapely.get_exterior_ring(shapely.orient_polygons(shapely.simplify(s.geom, .25)) if hasattr(shapely, 'orient_polygons') else np.array([shapely.geometry.polygon.orient(p) for p in shapely.simplify(s.geom, .25)]))
        xy, i = shapely.get_coordinates(ring, return_index=True)
        k = np.flatnonzero(i[1:] == i[:-1]); a, d, row = xy[k], xy[k+1]-xy[k], i[k]
        L = np.hypot(*d.T); keep = L > 1; a, d, row, L = a[keep], d[keep], row[keep], L[keep]
        u = d/L[:, None]; nv = np.c_[u[:, 1], -u[:, 0]]
        m = np.maximum((L/.5).astype(int), 2); ei = np.repeat(np.arange(len(L)), m)
        j = np.arange(m.sum())-np.repeat(np.cumsum(m)-m, m); t = (j+.5)*(L/m)[ei]
        pts = shapely.points(a[ei]+u[ei]*t[:, None]+nv[ei]*1.5)
        free = np.ones(len(pts), bool); free[s.tree.query(pts, predicate='intersects')[0]] = False
        start = free & np.r_[True, (~free[:-1]) | (ei[1:] != ei[:-1])]; end = free & np.r_[(~free[1:]) | (ei[1:] != ei[:-1]), True]
        ks, ke = np.flatnonzero(start), np.flatnonzero(end); w = ei[ks]; step = (L/m)[w]
        t0, t1 = t[ks]-step/2, t[ke]+step/2; keep = t1-t0 > 1.2; w, t0, t1 = w[keep], t0[keep], t1[keep]
        s.wrow, s.wa, s.wu, s.wn, s.wl = row[w], a[w]+u[w]*t0[:, None], u[w], nv[w], t1-t0
        s.of = [[] for _ in s.bid]
        for q, r in enumerate(s.wrow): s.of[r].append(q)

    def facing(s, roads, names):
        """-> {(wall, street): distance} for walls that look at a named line with nothing in between."""
        mid = s.wa+s.wu*(s.wl/2)[:, None]; P = shapely.points(mid+s.wn*1.5)
        rt = shapely.STRtree(roads); q, r = rt.query(P, predicate='dwithin', distance=45)
        near = shapely.shortest_line(P[q], roads[r]); c = shapely.get_coordinates(near).reshape(-1, 2, 2)
        v = c[:, 1]-c[:, 0]; dist = np.hypot(*v.T); ok = (v*s.wn[q]).sum(1) > .7*dist
        q, r, near, dist = q[ok], r[ok], near[ok], dist[ok]
        d = pd.DataFrame(dict(w=q, s=names[r], d=dist, i=np.arange(len(q)))).sort_values('d').drop_duplicates(['w', 's'])
        blocked = np.zeros(len(d), bool); blocked[s.tree.query(near[d.i.to_numpy()], predicate='intersects')[0]] = True
        d = d[~blocked]
        return {(w, n): v for w, n, v in zip(d.w, d.s, d.d)}

    def front(s, row, st):
        """The walls of a building on its street: those that look at it, else the ones nearest to any street."""
        f = [(s.face[(w, st)], w) for w in s.of[row] if (w, st) in s.face]
        named = bool(f)
        if not f: f = [(min(s.anyface[w]), w) for w in s.of[row] if w in s.anyface]
        if not f: f = [(99-s.wl[w]/100, w) for w in s.of[row]]
        if not f: return [], False
        near = min(d for d, _ in f)
        f = [w for d, w in f if d < near+(10 if named else 4)]
        return sorted(f, key=lambda w: -s.wl[w]), named

    def project(s, w, p):
        t = np.clip((p-s.wa[w])@s.wu[w], 0, s.wl[w]); q = s.wa[w]+s.wu[w]*t
        return float(np.hypot(*(p-q))), float(t)
    def corner(s, w, end):
        """Does another street wall of the building begin where this one ends?"""
        p = s.wa[w]+s.wu[w]*(s.wl[w] if end else 0); return any(q in s.anyface and abs(s.wn[q]@s.wn[w]) < .6 and min(np.hypot(*(s.wa[q]-p)), np.hypot(*(s.wa[q]+s.wu[q]*s.wl[q]-p))) < 2.5 for q in s.of[s.wrow[w]])
    def at(s, w, t): x, y = s.wa[w]+s.wu[w]*t; return dict(x=x, y=y, nx=s.wn[w][0], ny=s.wn[w][1])

    def hits(s, pts, reach):
        """Row of the building that holds each point, or is nearest within reach; -1 = none."""
        out = np.full(len(pts), -1)
        if len(pts):
            i, t = s.tree.query_nearest(pts, max_distance=reach, all_matches=False); out[i] = t
        return out

class Numbers:
    """Where a house number lies along its street, from the lots, address points and mapped shops round about."""
    def __init__(s): s.of = {}
    def add(s, num, st, xy):
        if num and st: s.of.setdefault(st, {}).setdefault((round(xy[0]), round(xy[1])), []).append(int(num))
    def line(s, st, o, u):
        """-> number -> metres from o along u, or None. A lot with several numbers counts once, with their mean."""
        P = [(np.mean(n), x-o[0], y-o[1]) for (x, y), n in s.of.get(st, {}).items() if abs(x-o[0])+abs(y-o[1]) < 260]
        if not P: return None
        P = np.array(P); n, t = P[:, 0], P[:, 1:]@u; i, j = np.triu_indices(len(n), 1); far = np.abs(n[i]-n[j]) > 7
        slope = float(np.median((t[i]-t[j])[far]/(n[i]-n[j])[far])) if far.sum() > 1 else 0.
        way = -1 if st.startswith('W ') and abs(u[0]) > .6 else 1 if abs(u[0]) > abs(u[1]) else -1      # how the city counts: away from Ontario Street and southwards
        if abs(slope) < .4: slope = 1.3*way*np.sign(u[0] if abs(u[0]) > abs(u[1]) else u[1])
        slope = float(np.clip(abs(slope), .5, 3)*np.sign(slope))
        n, k = np.unique(n, return_inverse=True); t = np.array([t[k == i].mean() for i in range(len(n))])      # a building on several lots: one place
        def at(num):
            if num is None: return slope
            k = np.argsort(np.abs(n-num)+25*(n.round() % 2 != num % 2))[:3]; return float(np.average(t[k]+slope*(num-n[k]), weights=1/(np.abs(n[k]-num)+1.)**2))
        return at

WIDE = dict(grocery=34., other=26., clothing=24., sport=26., auto=26., bank=22., culture=30., office=20.)     # widest front of one shop, where the survey says there is no other
def strip(A, row, items, N):
    """The shops and lobbies of one building along its street walls, in the order of the street -> [(item, wall, from, to)], the ones without room. Shops share the whole wall; a lobby keeps its own width."""
    out, left, used, groups = [], [], set(), []
    for st in sorted(dict.fromkeys(i['st'] for i in items), key=lambda st: (-sum(i['st'] == st and i['door'] is None for i in items), str(st))):
        its = [i for i in items if i['st'] == st]; f = [w for w in A.front(row, st)[0] if w not in used]
        if not f and groups: groups[0][1].extend(its); continue      # a wall that looks at two streets
        groups.append((st, its, f)); used.update(f)
    for st, its, f in groups:
        f = [w for w in f if A.wl[w] >= 2.8] or f[:1]
        if not f: left += its; continue
        u, o = A.wu[f[0]], A.wa[f[0]]; f = sorted((w for w in f if A.wu[w]@u > .8), key=lambda w: A.wa[w]@u); a = np.array([(A.wa[w]-o)@u for w in f]); b = a+A.wl[f]; at = N.line(st, o, u); guess = []
        for i in its:
            i['o'] = o; q = (i['p']-o)@u if i['real'] else None; i['real'] = q is not None and a[0]-5 < q < b[-1]+5
            i['t'] = q if i['real'] else at(i['num']) if at and i['num'] else None
            if not i['real'] and i['t'] is not None: guess.append(i)
        if guess and len(guess) == len(its):           # the numbers' own scale is rough: pushed together until they stand on this building
            g = np.array([i['t'] for i in guess]); lo, hi = a[0]+1.5, b[-1]-1.5; k = min(1., max(hi-lo, .1)/max(np.ptp(g), .1)); m = np.clip(g.mean(), lo+k*(g.mean()-g.min()), max(hi-k*(g.max()-g.mean()), lo))
            for i, v in zip(guess, g): i['t'] = float(m+k*(v-g.mean()))
        if at:                                         # between two mapped shops only the numbers between theirs
            way = np.sign(at(None)); K = sorted((way*i['num'], i['t']) for i in its if i['real'] and i['num']); best = []
            for j, (n, t) in enumerate(K): best.append(max((c for c, (m, v) in zip(best, K) if v < t and m < n), key=len, default=[])+[(n, t)])
            K = max(best, key=len, default=[]); K = [(-1e9, a[0]), *K, (1e9, b[-1])]
            for i in guess:
                n = way*i['num']; (n0, t0), (n1, t1) = max(c for c in K if c[0] <= n), min(c for c in K if c[0] >= n)
                if not t0 <= i['t'] <= t1: i['t'] = float(t0 if n1 == n0 else np.interp(n, [max(n0, n1-30), min(n1, n0+30)], [t0, t1]) if n1-n0 < 1e8 else np.clip(i['t'], t0, t1))
        for i in its:
            if i['t'] is None: x = np.sort([a[0], b[-1], *(j['t'] for j in its if j['t'] is not None)]); j = np.diff(x).argmax(); i['t'] = float(x[j]+x[j+1])/2
        room = [max(1, int(A.wl[w]/2.9)) for w in f]
        for i in sorted(its, key=lambda i: (i['door'] is not None, -(i['g']['score'] if i['g'] else 0)))[sum(room):]: its.remove(i); left.append(i)
        load = [[] for _ in f]
        for i in sorted(its, key=lambda i: (i['t'], i['num'])):
            k = min((k for k in range(len(f)) if len(load[k]) < room[k]), key=lambda k: max(a[k]-i['t'], i['t']-b[k], 0)); load[k].append(i)
        for w, a_, its_ in zip(f, a, load):
            if not its_: continue
            L, n = A.wl[w], len(its_); its_.sort(key=lambda i: i['t']); span = [i['g']['photo']['wide'] if i['g'] and 'photo' in i['g'] else 0 for i in its_]; own = np.array([max(2.2, v-.1) if v > 0 else min(i['w'], 5.) if i['door'] else 2.9 for i, v in zip(its_, span)]); own *= min(1., L/own.sum()); c = np.array([i['t'] for i in its_])-a_
            if n > 1:                                  # a lobby at the end of the row stands right at the wall's end, whole shops beside it
                if its_[0]['door'] and not its_[0]['real']: c[0] = own[0]/2
                if its_[-1]['door'] and not its_[-1]['real']: c[-1] = L-own[-1]/2
            x = 0.
            for k in range(n): c[k] = max(c[k], x+own[k]/2); x = c[k]+own[k]/2
            x = L
            for k in reversed(range(n)): c[k] = min(c[k], x-own[k]/2); x = c[k]-own[k]/2
            lo, hi = c-own/2, c+own/2; shop = [i['g'] is not None and not v > 0 for i, v in zip(its_, span)]      # a front seen in a photo keeps its width, but for
            for k in range(1, n):                      # the pier between two, and the third by which photos taken from a wrong distance come out too narrow
                if span[k-1] > 0 and span[k] > 0 and 0 < (gap := lo[k]-hi[k-1]) < max(1.5, .3*(own[k-1]+own[k])/2+.8): hi[k-1] += gap/2; lo[k] -= gap/2
            for k in range(n+1):                       # what lies between two shops is shared, next to a lobby it is the shop's
                x0, x1 = (hi[k-1] if k else 0.), (lo[k] if k < n else L); p, q = k > 0 and shop[k-1], k < n and shop[k]
                if p: hi[k-1] = (x0+x1)/2 if q else x1
                if q: lo[k] = (x0+x1)/2 if p else x0
            for k, i in enumerate(its_):
                if i['g'] and not span[k] > 0 and hi[k]-lo[k] > (most := WIDE.get(i['g']['kind'], 18.) if 'survey' in i['g']['srcs'] else 11.): m = np.clip(c[k], lo[k]+most/2, hi[k]-most/2); lo[k], hi[k] = m-most/2, m+most/2
                out.append((i, w, float(lo[k]), float(hi[k])))
    return out, left

HOMES = ('terrace', 'semidetached_house', 'house', 'detached', 'residential', 'apartments', 'dormitory', 'bungalow')
PUBLIC = ('school', 'college', 'university', 'kindergarten', 'office', 'commercial', 'retail', 'supermarket', 'hotel', 'civic', 'public', 'government', 'hospital', 'library', 'church', 'temple', 'sports_centre')
def silent(A, have, lots):
    """Doors for buildings without an address of their own: a complex of townhouses has one number, a school with five wings too. INVENTED, so without a number: on the wall that looks at the nearest road, drive or
    path; along a row of houses one about every 6.5 m. have: bids with a door; lots: rows of the buildings on each small lot, where a low one behind a house is its garage."""
    r = A.load('osm_roads'); r = r[~r.is_tunnel.astype(str).eq('True') & ~r['class'].isin(['motorway', 'trunk', 'steps'])]; foot = r['class'].isin(['footway', 'path', 'pedestrian', 'cycleway']).to_numpy(); see = {}; out = []
    for m, more in ((~foot, 0), (foot, 6)):                          # a path counts as 6 m farther off
        for (w, _), d in (A.facing(r.geometry.values[m], np.full(m.sum(), '')) if m.any() else {}).items(): see[w] = min(see.get(w, 99), d+more)
    u = A.load('osm_land_use'); u = u[u['class'].isin(['industrial', 'port', 'railway', 'landfill', 'works'])]; mid = shapely.point_on_surface(A.geom); work = np.zeros(len(A.bid), bool)
    if len(u): work[shapely.STRtree(shapely.make_valid(u.geometry.values)).query(mid, predicate='intersects')[0]] = True
    behind = {j for v in lots for j in v if A.high[j] < 5 and any(A.bid[k] in have and A.area[k] > A.area[j] for k in v)}
    for row in np.flatnonzero(A.mine):
        c, area, high = A.cls[row], A.area[row], A.high[row]; walls = [w for w in A.of[row] if A.wl[w] >= 1.8]; f = [w for w in walls if w in see]
        if A.bid[row] in have or not walls or high < 2.5 or row in behind or c not in (*HOMES, *PUBLIC, 'industrial', 'warehouse', '') or area < (60 if c in HOMES else 90) or not c and (not f or area > 420 and high < 4): continue
        first = min(f, key=lambda w: see[w]-min(A.wl[w], 12)*.4) if f else max(walls, key=lambda w: A.wl[w]); f = [w for w in f or [first] if A.wn[w]@A.wn[first] > .9 and see.get(w, 0) < see.get(first, 0)+8]
        f.sort(key=lambda w: A.wa[w]@A.wu[first]); long = sum(A.wl[w] for w in f); home = c in HOMES[:5] or c in ('', 'bungalow') and area < 420 and high < 14 and not work[row]
        rows = home and (c == 'terrace' or c in ('', 'residential') and long > 20 and high < 12 and area/long < 16); n = max(int(round(long/6.5)), 1) if rows else 2 if c == 'semidetached_house' and long > 9 else 1
        kind = 'home' if home else 'service' if work[row] or c in ('industrial', 'warehouse') else 'main'; ends = np.cumsum([A.wl[w] for w in f]); last = {}
        for j in range(n):
            t = long*(j+.5+(.3*(seed(A.bid[row], 'door')-.5) if n == 1 else 0))/n; k = min(int(np.searchsorted(ends, t)), len(f)-1); w = f[k]; wide = min(1.1 if kind != 'main' else 1.8, A.wl[w]-.4); t = float(np.clip(t-(ends[k]-A.wl[w]), wide/2+.2, A.wl[w]-wide/2-.2))
            if t-last.get(w, -9) > 3: last[w] = t; out.append(dict(bid=A.bid[row], **A.at(w, t), kind=kind, number=0, real=False, width=wide))
    return out

def build(src):
    A = Area(src); A.walls()
    lanes = lane_lines(A.load)
    A.onlane = {w: d for (w, _), d in (A.facing(lanes, np.full(len(lanes), 'L')) if len(lanes) else {}).items() if d < 12}
    roads = A.load('osm_roads'); roads = roads[roads.name.notna() & ~roads['class'].isin(['footway', 'cycleway', 'service', 'steps', 'path', 'motorway']) & ~roads.is_tunnel.astype(str).eq('True')]
    A.face = A.facing(roads.geometry.values, roads.name.map(street).to_numpy()) if len(roads) else {}
    A.anyface = {}
    for (w, _), d in A.face.items(): A.anyface.setdefault(w, []).append(d)
    cen = shapely.get_coordinates(shapely.point_on_surface(A.geom))

    # ---- which buildings stand on which address
    par = A.load('city_property_parcel_polygons'); addr, onlot = {}, {}
    if len(par):
        pg = shapely.make_valid(par.geometry.values); p, b = A.tree.query(pg, predicate='intersects')
        inter = shapely.area(shapely.intersection(pg[p], A.geom[b])); ok = (inter > 20) & ((inter > .25*A.area[b]) | (inter > 150)) | (inter > .6*A.area[b])
        civ = pd.to_numeric(par.civic_number, errors='coerce').fillna(0).astype(int).to_numpy(); sts = par.streetname.map(street).to_numpy()
        for i, j, v in zip(p[ok], b[ok], inter[ok]):
            onlot.setdefault(i, []).append(j)
            if civ[i]: addr.setdefault((civ[i], sts[i]), {})[j] = v
    ub = A.load('ubc_addresses'); ub = ub.assign(civic_number=ub.number, std_street=ub.street, reach=4.); pointed = []       # address points that stand in a building, UBC's at its door
    ap = pd.concat([ub, *(A.load(n).assign(reach=.5) for n in ('city_property_addresses', 'dnv_addresses', 'towns_addresses', 'by_addresses'))], ignore_index=True)
    if len(ap):
        for h, c, st in zip(np.where(ap.reach > 1, A.hits(ap.geometry.values, 4), A.hits(ap.geometry.values, .5)), ap.civic_number, ap.std_street):
            c = pd.to_numeric(c, errors='coerce')
            if h >= 0 and c > 0: addr.setdefault((int(c), street(st)), {}).setdefault(h, A.area[h]); pointed.append((h, int(c), street(st)))
    N = Numbers()
    for t in (ap, par.assign(std_street=par.streetname)) if len(par) else (ap,):
        for c, st, p in zip(pd.to_numeric(t.civic_number, errors='coerce').fillna(0).astype(int), t.std_street, shapely.get_coordinates(shapely.centroid(t.geometry.values))): N.add(c, street(st), p)
    def house(r): return A.area[r] < 420 and A.high[r] < 14 and A.cls[r] not in ('commercial', 'retail', 'office', 'industrial', 'hotel', 'school', 'church')
    def minor(r): return A.cls[r] in ('garage', 'garages', 'shed', 'roof', 'parking', 'greenhouse', 'outbuilding') or A.area[r] < 45
    def principal(key):
        """The building that an address means: a real one that looks at its street, the biggest share of the parcel."""
        c = [r for r in addr.get(key, {}) if not minor(r) and A.of[r]] or [r for r in addr.get(key, {}) if A.of[r]]
        if not c: return -1
        f = [r for r in c if any((w, key[1]) in A.face for w in A.of[r])] or c
        return max(f, key=lambda r: (addr[key][r] > 60, addr[key][r]))

    # ---- records: one per source row
    rec = []
    def add(src_, name, kind, row, num, st, p, **kw):
        rec.append(dict(src=src_, name=name, kind=kind, row=int(row), num=num, st=st, p=np.array(p) if p is not None else None,
                        unit='', front=True, person=False, level=0, role='shop', sub='') | kw)

    sf = A.load('city_storefronts_inventory')
    if len(sf):
        sf = sf.sort_values('year_recorded').drop_duplicates('store_id', keep='last'); sf = sf[sf.year_recorded.astype(int) >= 2025]
        pts = sf.geometry.values
        at = A.hits(pts, 10); has = np.flatnonzero([bool(w) for w in A.of]); walled = shapely.STRtree(A.geom[has])
        shut = np.flatnonzero((at >= 0) & ~np.isin(at, has))       # a point in a block with no wall to the outside: the next one that has
        if len(shut):
            i, t = walled.query_nearest(pts[shut], max_distance=20, all_matches=False); at[shut[i]] = has[t]
        for i, k in zip(*(shapely.STRtree(pg).query(pts, predicate='within') if len(par) else ((), ()))):      # the building of that lot that looks at the shop's street
            num, st = address(sf.address_above_door.iloc[i]); c = [r for r in onlot.get(k, []) if not minor(r) and any((w, st) in A.face for w in A.of[r])]
            if c and at[i] not in c: at[i] = max(c, key=lambda r: A.area[r])
        for h, p, n, a, u, c in zip(at, shapely.get_coordinates(pts), sf.business_name.fillna(''), sf.address_above_door, sf.unit, sf.general_business_category.fillna('')):
            num, st = address(a)
            if str(c).startswith('Vacant') or str(n).lower().startswith('vacant'): add('survey', 'For Lease', 'vacant', h, num, st, None, p0=p); continue
            name = clean(n)
            if not name: continue
            kind = by_name(name) or SURVEY.get(c, 'other')
            if personal(name, False): name = GENERIC.get(kind, 'Office')
            add('survey', name, kind, h, num, st, None, p0=p, unit='' if u in (None, 'N/A') else str(u))

    poi = A.load('ubc_poi'); poi = poi.assign(kind=poi.kind.map(POI), tags=None).dropna(subset='kind')
    osm = pd.concat([g[['name', 'kind', 'tags', 'geometry']] for g in (A.load('osm_names'), A.load('towns_places'), poi)], ignore_index=True); tags = [json.loads(t) if isinstance(t, str) else {} for t in osm.tags]
    op = shapely.point_on_surface(osm.geometry.values); oh = A.hits(op, 3); oxy = shapely.get_coordinates(op); osmdoors = {}; bnames = {}
    def bname(r, name, kind, source, score):
        """A candidate for the name of the building itself; the surest wins."""
        name = clean(name)
        if re.search(r'\b(file|address|infill|dwellings?|former|formerly|tied|see|wing|administration)\b|^\d+\s*(W|E|EB)\b|[A-Z]\.[A-Z]\.$', name, re.I): return
        if r < 0 or not name or re.match(r'(See\b|\d+[\w\-]*\s+.*\b(St|Ave?|Street|Avenue|Drive|Dr|Road|Rd|Way|Broadway)\b)', name) or minor(r): return
        if re.search(r'\b(House|Residence|Cottage|Home|Duplex)s?$', name) and A.area[r] < 600: return
        if re.search(r'^(Emergency|Parkade|Parking|Entrance|Lobby|Tower [A-Z0-9]|Building [A-Z0-9]|Block [A-Z0-9]|\d+)$', name, re.I): return
        if score > bnames.get(r, (0,))[0]: bnames[r] = (score, name, kind, source)
    door = osm.kind.str.startswith(('entrance=', 'door=')).to_numpy(bool)
    for h, p, k, t, d in zip(A.hits(op, 2), oxy, osm.kind, tags, door):
        if d and h >= 0 and k not in ('door=no', 'entrance=exit'): osmdoors.setdefault(h, []).append((p, k.split('=')[1], t))
    en = A.load('ubc_entrances'); surveyed = set()
    for h, p, k, d in zip(A.hits(en.geometry.values, 3), shapely.get_coordinates(en.geometry.values), en.kind, en.doors):
        if h >= 0 and k != 'Exit':
            if h not in surveyed: osmdoors[h] = []; surveyed.add(h)          # the campus's own survey replaces OSM's doors
            osmdoors[h].append((p, 'service' if k == 'Tertiary' else 'main', {'door': 'double' if d and d > 1 else ''}))
    for h, p, k, n, t, big in zip(oh, oxy, osm.kind, osm['name'], tags, shapely.area(osm.geometry.values)):
        if k.startswith(('entrance=', 'door=')): continue
        if not isinstance(n, str) or h < 0: continue
        if k.startswith('building=') or k in ('historic=building',):
            v = k.split('=')[1]
            bname(h, n, {'apartments': 'apartment', 'residential': 'apartment', 'dormitory': 'apartment', 'hotel': 'hotel', 'school': 'school', 'university': 'school', 'church': 'worship', 'hospital': 'health', 'industrial': 'industry', 'office': 'office', 'commercial': 'office'}.get(v, 'other'), 'osm', .8)
            continue
        kind = osm_kind(k)
        if not kind: continue
        name = clean(n)
        if not name or personal(name, False): continue
        num = int(m[0]) if (m := re.match(r'\d+', str(t.get('addr:housenumber', '')))) else 0
        level = str(t.get('level', '0')).split(';')[0]
        level = float(level) if re.match(r'-?[\d.]+$', level) else 0
        if level < 0: continue
        if kind in ('school', 'worship', 'hotel', 'public') and k not in ('amenity=college', 'amenity=childcare', 'amenity=social_facility', 'amenity=social_centre', 'amenity=post_office') or (kind == 'culture' and A.area[h] > 600):
            bname(h, name, kind, 'osm', .85); continue
        N.add(num if big < 800 else 0, street(t.get('addr:street', '')), p)
        add('osm', name, kind, h, num, street(t.get('addr:street', '')), p, level=level, unit=str(t.get('addr:unit', '')), big=big, seen=str(t.get('check_date', '')))

    bl = pd.concat([A.load(n) for n in ('city_business_licences', 'by_licences')], ignore_index=True)
    for p, n, typ, sub, unit, hs, st in zip(shapely.get_coordinates(bl.geometry.values), bl.businesstradename, bl.businesstype, bl.businesssubtype, bl.unit, bl.house, bl.street):
        num = int(m[0]) if (m := re.match(r'\d+', str(hs or ''))) else 0; st = street(st); r = principal((num, st))
        if r < 0: r = A.hits([shapely.Point(p)], 3)[0]
        name = clean(n)
        if r < 0 or not name or not isinstance(n, str): continue
        if typ == 'Long-term Rental':
            if re.search(r'\b(Court|Manor|Apartments?|Apts|Towers?|Place|Villa|Lodge|Arms|Gardens|Terrace|Mansions?|Hall)\b', name) and not personal(name, False) and not house(r): bname(r, name, 'apartment', 'licence', .6)
            continue
        lk = licence_kind(f'{typ}')
        if not lk: continue
        kind, front, pro = lk
        if personal(name, pro): continue
        if house(r) and A.cls[r] != 'retail' and not front: continue        # home businesses are nobody's sign
        unit = '' if unit is None or str(unit) == 'nan' else str(unit)
        add('licence', name, by_name(name) if kind == 'other' and by_name(name) else kind, r, num, st, None, unit=unit, front=front, p0=p, sub=typ)

    # ---- the same business in several sources
    def key(n): n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower(); return re.sub(r'[^a-z0-9]', '', re.sub(r'\b(the|vancouver|restaurant|ltd|inc|co|and)\b', '', n))
    def same(a, b):
        x, y = key(a['name']), key(b['name'])
        if not x or not y: return False
        return x == y or (min(len(x), len(y)) >= 4 and (x in y or y in x)) or difflib.SequenceMatcher(None, x, y).ratio() > .75 or (len(x) > 6 and x[:7] == y[:7])
    order = {'survey': 0, 'osm': 1, 'licence': 2}; rec.sort(key=lambda r: (order[r['src']], r['name'] == 'For Lease', r['num'], r['name']))
    groups = []; byrow = {}; byaddr = {}; byname = {}
    where = lambda r: r['p'] if r['p'] is not None else r.get('p0')
    for r in rec:
        if r['row'] < 0: continue
        cand = byrow.get(r['row'], [])+byaddr.get((r['num'], r['st']), [])
        cand += [g for g in byname.get(key(r['name']), []) if r['src'] != 'survey' and np.hypot(*(where(g)-where(r))) < 40]     # the same shop put in the next outline
        g = next((g for g in cand if r['name'] != 'For Lease' and same(g, r)), None)
        if g:
            g['srcs'].add(r['src']); g['unit'] = g['unit'] or r['unit']; g['num'] = g['num'] or r['num']; g['st'] = g['st'] or r['st']
            if g['p'] is None and r['p'] is not None and r['big'] < 800: g['p'] = r['p']
            if g['kind'] in ('services', 'other') and r['kind'] not in ('services', 'other', 'office'): g['kind'] = r['kind']
            continue
        r['srcs'] = {r['src']}; groups.append(r); byrow.setdefault(r['row'], []).append(r); byname.setdefault(key(r['name']), []).append(r)
        if r['num']: byaddr.setdefault((r['num'], r['st']), []).append(r)
    matched = {s: sum(s in g['srcs'] and len(g['srcs']) > 1 for g in groups) for s in order}

    # ---- the ones seen in street photos stand where they were seen
    SEEN = seen.table('shops'); at = dict(zip(A.bid, range(len(A.bid)))); home = {}
    for bid in SEEN:
        if bid in at:
            for q in SEEN[bid]: home.setdefault(key(q['shop']), []).append((at[bid], q))
    for g in groups:
        c = [(r, q) for r, q in home.get(key(g['name']), []) if g['name'] != 'For Lease' and (r == g['row'] or where(g) is None or np.hypot(*(where(g)-(q['x'], q['y']))) < 60)]
        if not c: continue
        r, q = min(c, key=lambda c: (c[0] != g['row'], c[1]['how'] not in ('read', 'hand'))); g['photo'] = q
        if q['how'] != 'about' or g['p'] is None or r != g['row']: g['p'] = np.array([q['x'], q['y']])
        if r != g['row']: byrow[g['row']].remove(g); g['row'] = r; byrow.setdefault(r, []).append(g)

    # ---- which of them have a frontage of their own
    for g in groups:
        g['score'] = .95 if 'survey' in g['srcs'] and len(g['srcs']) > 1 else .9 if 'survey' in g['srcs'] else .85 if len(g['srcs']) > 1 else .7 if 'osm' in g['srcs'] else .5
        if g['name'] == 'For Lease': g['score'] = .8
    edge = shapely.boundary(A.geom)
    for row, gs in byrow.items():
        taken = {(g['num'], g['st']) for g in gs if g['src'] == 'survey'}; used = set()
        surveyed_here = {g['st'] for g in gs if g['src'] == 'survey'}
        for g in [g for g in gs if g['src'] == 'osm' and g['num'] and g['seen'] >= FRESH]:      # mapped after the survey's walk: the shop at that number has changed
            for h in gs:
                if h['src'] == 'survey' and h['srcs'] == {'survey'} and (h['num'], h['st']) == (g['num'], g['st']): h['role'] = 'dup'; taken.discard((g['num'], g['st']))
        for g in sorted(gs, key=lambda g: (order[g['src']], not g['front'], g['kind'] in ('office', 'industry'), bool(g['unit']), g['name'])):
            if g['src'] == 'survey': continue
            m = re.match(r'\D{0,2}(\d+)', g['unit']); unit = int(m[1]) if m else 0
            up = g['level'] >= 1 or unit >= 200
            if g['src'] == 'osm':
                up |= A.area[row] > MALL and len(gs) > 5 and g['big'] < 800 and shapely.distance(edge[row], shapely.Point(g['p'])) > 12      # inside a mall
                up |= (g['num'], g['st']) in taken or bool(surveyed_here) and g['seen'] < FRESH and g['kind'] != 'hotel'      # the survey lists every shop on the street: what it does not have is upstairs, or gone
            else:
                k = (g['num'], g['st'], g['unit'] if unit < 100 else unit)
                small = A.area[row] < 500 and A.high[row] < 10
                up |= (g['num'], g['st']) in taken or k in used or not (g['front'] or small and not house(row))
                up |= A.high[row] > 20 and bool(g['unit']) and unit < 100 and g['kind'] in ('office', 'health', 'industry', 'services')
                if not up: used.add(k)
            if up: g['role'] = 'upstairs'

    # ---- building names
    def civic(name, fn, kind, suffix, fmt=None):
        c = A.load(name)
        for p, n, a in zip(c.geometry.values, c[fn], c['address']):
            num, st = address(a); r = principal((num, st))
            if r < 0: r = A.hits([p], 30)[0]
            if fmt: n = fmt(n)
            elif suffix and suffix.split()[-1].lower() not in str(n).lower(): n = f'{n} {suffix}' if len(f'{n} {suffix}') <= 28 else f'{n} {suffix.split()[-1]}'
            bname(r, n, kind, 'city', .95)
    civic('city_schools', 'school_name', 'school', '')
    civic('city_community_centres', 'name', 'public', 'Community Centre')
    civic('city_libraries', 'name', 'public', 'Library')
    civic('city_fire_halls', 'name', 'public', '', lambda n: f"Fire Hall No. {re.sub(r'[^0-9]', '', str(n))}")
    cs = A.load('city_cultural_spaces'); cs = cs[cs['type'].isin(['Museum/Gallery', 'Theatre/Performance'])] if len(cs) else cs
    for p, n, a in zip(cs.geometry.values, cs.get('cultural_space_name', []), cs.get('address', [])):
        num, st = address(a); r = principal((num, st))
        if r >= 0 and A.area[r] > 500 and len(byrow.get(r, [])) < 2 and re.search(r'theatre|museum|gallery|hall|centre', str(n), re.I): bname(r, n, 'culture', 'city', .65)
    for g, what, so in ((A.load('ubc_buildings'), 'usage', 'ubc'), (A.load('dnv_buildings'), 'type', 'dnv')):
        g = g[g['name'].notna() & g[what].isin(USE) & ~g['name'].astype(str).str.contains('RESIDENCE')]      # a house called after its owner is nobody's business
        for h, n, k in zip(A.hits(shapely.point_on_surface(g.geometry.values), 2), g['name'], g[what]): bname(h, re.split(r'\s+-\s+', n)[0], USE[k], so, .95 if so == 'ubc' else .75)
    c = A.load('by_places'); c = c[c.kind.isin(CIVIC)]
    for h, n, k in zip(A.hits(c.geometry.values, 12), c['name'], c.kind): bname(h, re.sub(r'^Fire Hall (?=\d)', 'Fire Hall No. ', n), CIVIC[k], 'by', .9)
    hs = A.load('city_heritage_sites')
    if len(hs):
        hs = hs[(hs.category == 'Buildings') & hs.building_name_specifics.notna()]
        for p, n, a in zip(hs.geometry.values, hs.building_name_specifics, hs.address):
            num, st = address(a); r = principal((num, st))
            if r < 0: r = A.hits([p], 3)[0]
            n = re.split(r'[,/]\s*', re.sub(r'^\d+[\w?\-]*\s[^,]*,\s*', '', str(n)))[0]
            bname(r, n, 'other', 'heritage', .9)
    for r in np.flatnonzero(A.mine):
        if isinstance(A.bname[r], str) and not any(same(dict(name=clean(A.bname[r])), g) for g in byrow.get(r, [])) and not by_name(A.bname[r]) in ('restaurant', 'cafe', 'bar', 'bakery', 'health', 'beauty', 'auto', 'grocery', 'pharmacy', 'bank', 'clothing', 'sport'):
            bname(r, A.bname[r], 'apartment' if A.cls[r] in ('apartments', 'residential') else 'other', 'osm', .7)
    for r, (sc, n, k, so) in bnames.items():
        # a tenant with the building's own name is the building
        for g in byrow.get(r, []):
            if same(g, dict(name=n)): g['role'] = 'dup'
    civic_done = set()
    for r in sorted(bnames, key=lambda r: (-bnames[r][0], -A.area[r])):
        sc, n, k, so = bnames[r]
        if (n, so) in civic_done and so in ('city', 'heritage', 'osm', 'ubc', 'dnv', 'by'): del bnames[r]; continue      # one sign per school, not one per wing
        civic_done.add((n, so))

    # ---- share each street wall
    names, doors = [], []; shopwalls = set()
    primary = {}                                   # row -> {street: [numbers]}
    for (num, st) in sorted(addr):
        r = principal((num, st))
        if r >= 0 and not minor(r): primary.setdefault(r, {}).setdefault(st, []).append(num)
    for r, num, st in pointed:                     # a second building of an address has its own door too
        if not minor(r) and A.area[r] >= 60 and r not in primary: primary[r] = {st: [num]}
    for row in np.flatnonzero(A.mine):
        gs = [g for g in byrow.get(row, []) if g['role'] != 'dup']; shops = [g for g in gs if g['role'] == 'shop']; bid = A.bid[row]
        streets = primary.get(row, {})
        counts = {}
        for g in shops:
            on = [st for w in (sorted((w for w in A.of[row] if w in A.anyface and A.project(w, g['p'])[0] < 2.5), key=lambda w: A.project(w, g['p'])[0]) if 'photo' in g else []) for v, st in A.face if v == w]
            if on: g['fst'] = g['st'] if g['st'] in on else on[0]
            elif not g['st'] or not any((w, g['st']) in A.face for w in A.of[row]): g['fst'] = next((x for x in streets if x), g['st'])
            else: g['fst'] = g['st']
            counts[g['fst']] = counts.get(g['fst'], 0)+1
        isb = row in bnames
        # the doors the address asks for: one per street, more for house numbers that no shop carries
        wants = []
        if streets:
            main_st = max(streets, key=lambda x: (any((w, x) in A.face for w in A.of[row]), counts.get(x, 0), len(streets[x]), x))
            nums = sorted(set(streets[main_st])); carried = {g['num'] for g in shops}
            if house(row):
                wants = [(main_st, n, 'home', 1.) for n in nums[:max(1, int(sum(A.wl[w] for w in A.front(row, main_st)[0])//4))][:3]]
            else:
                tower = A.high[row] > 18 or A.cls[row] in ('apartments', 'office', 'hotel') and A.high[row] > 11
                lobby = [n for n in nums if n not in carried] or nums[:1]
                k = 1 if tower else max(1, min(len(lobby), int(A.area[row]**.5//18)))
                pick = [lobby[int(i)] for i in np.linspace(0, len(lobby)-1, k).round()]
                wants = [(main_st, n, 'main', 3+2*seed(bid, n) if tower else 1.8) for n in dict.fromkeys(pick)]
        items = [dict(door=None, g=g, st=g['fst'], num=g['num'], p=g['p'] if g['p'] is not None else g.get('p0'), real=g['p'] is not None) for g in shops]
        items += [dict(door=k, g=None, st=st, num=n, p=None, w=w, real=False) for st, n, k, w in wants]
        # doors on this building's walls: mapped, or the entrance to the flats seen in a photo
        halls = [(np.array([q['x'], q['y']]), 'main', {}) for q in SEEN.get(bid, []) if q['shop'] == '*lobby']
        for p, k, t in osmdoors.get(row, [])+halls:
            w = min(A.of[row], key=lambda w: A.project(w, p)[0], default=None)
            if w is None or A.project(w, p)[0] > 2: continue
            kind = 'home' if house(row) else {'shop': 'shop', 'service': 'service', 'staircase': 'service', 'garage': 'garage', 'emergency': 'service'}.get(k, 'main')
            t_ = min(max(A.project(w, p)[1], .6), A.wl[w]-.6)
            num = int(m[0]) if (m := re.match(r'\d+', str(t.get('addr:housenumber', '')))) else 0
            width = 1.8 if t.get('door') == 'double' else {'garage': 3.}.get(kind, 1.)
            if any(d['bid'] == bid and np.hypot(d['x']-A.at(w, t_)['x'], d['y']-A.at(w, t_)['y']) < 1.5 for d in doors): continue
            doors.append(dict(bid=bid, **A.at(w, t_), kind=kind, number=num, real=True, width=width))
        mapped = [d for d in doors if d['bid'] == bid]
        if any(d['kind'] in ('main', 'home') for d in mapped):
            items = [i for i in items if not i['door']]
            if wants and not any(d['number'] for d in mapped):        # the number stands at the mapped door that looks at the street
                on = {tuple(A.wn[w].round(3)) for w in A.front(row, wants[0][0])[0]}; next(iter(sorted((d for d in mapped if d['kind'] in ('main', 'home')), key=lambda d: (round(d['nx'], 3), round(d['ny'], 3)) not in on)))['number'] = wants[0][1]
        # a building with shops: their street walls are shared among them
        if shops:
            carried = {g['num'] for g in shops}; items = [i for i in items if i['g'] or i['door'] == 'main' or A.high[row] > 7.5 and i['num'] not in carried]
            on, left = strip(A, row, items, N); far = {}
            for i in left:
                if i['g']: i['g']['role'] = 'upstairs'
            for i, w, lo, hi in on:
                wide = hi-lo; c = (lo+hi)/2
                if i['door']: doors.append(dict(bid=bid, **A.at(w, c), kind=i['door'], number=i['num'], real=False, width=min(wide-.2, 5. if i['door'] == 'main' else 1.1))); continue
                g = i['g']; g['out'] = dict(**A.at(w, c), width=wide); shopwalls.add(w); far[w] = 1
                if any(d['kind'] in ('shop', 'main') and np.hypot(d['x']-g['out']['x'], d['y']-g['out']['y']) < wide/2 for d in mapped) or g['name'] == 'For Lease' and not wide > 4: continue
                corner = -1 if lo < .5 and A.corner(w, 0) else 1 if hi > A.wl[w]-.5 and A.corner(w, 1) else 0; dw = min(1.8 if wide > 6 else 1., wide-.2)
                own = i['t']-(A.wa[w]-i['o'])@A.wu[w]; t = lo+dw/2+.8 if corner < 0 else hi-dw/2-.8 if corner > 0 else np.clip(own if i['real'] else c+(seed(bid, g['name'])-.5)*wide*.7, lo+dw/2+.4, max(hi-dw/2-.4, lo+dw/2+.4))
                look = g.get('photo', {}).get('door', np.nan)
                if np.isfinite(look): t = own+look
                doors.append(dict(bid=bid, **A.at(w, float(np.clip(t, lo+dw/2, hi-dw/2))), kind='shop', number=g['num'], real=i['real'], width=dw))
            back = [w for w in A.of[row] if w not in A.anyface and A.wl[w] > 3 and (w in A.onlane or any(A.wn[w]@A.wn[v] < -.8 for v in far))]      # each shop's back door, on the lane if there is one
            back = [w for w in back if w in A.onlane] or back
            if back and not any(d['kind'] == 'service' for d in mapped):
                w = max(back, key=lambda w: A.wl[w]); n = min(sum(i['g'] is not None for i, *_ in on), int(A.wl[w]//4), 8)
                for k in range(n): doors.append(dict(bid=bid, **A.at(w, A.wl[w]*(k+.3+.4*seed(bid, 'back', k))/n), kind='service', number=0, real=False, width=1.))
            items = []
        # else walls -> the doors that stand on them
        load = {}; room = lambda w: max(1, int(A.wl[w]//4)) if A.wl[w] >= 2.5 else 0
        fronts = {st: A.front(row, st)[0] for st in {i['st'] for i in items}}
        for i in sorted(items, key=lambda i: (i['door'] is None, -(i['g']['score'] if i['g'] else 2), i['num'], i['g']['name'] if i['g'] else '')):
            f = fronts[i['st']]
            has_room = lambda w: len(load.get(w, [])) < room(w)
            if i['real']:       # surveyed or mapped: the wall nearest the point, street walls first
                free = [w for w in A.of[row] if has_room(w) or not load.get(w) and A.wl[w] >= 1.6]
                cost = lambda w: A.project(w, i['p'])[0]+(0 if w in f else 5 if w in A.anyface else 12)
                best = min(free, key=cost, default=None)
                if best is not None and best not in f and A.project(best, i['p'])[0] > 30: best = None
            else:
                free = [w for w in f if has_room(w)] or [w for w in A.of[row] if w in A.anyface and has_room(w)]
                if not free and i['door']: free = f
                if not free: best = None
                elif i['p'] is not None: best = min(free, key=lambda w: (len(load.get(w, []))/room(w) if room(w) else 1, A.project(w, i['p'])[0]))
                else: best = max(free, key=lambda w: A.wl[w]/(len(load.get(w, []))+1))
            if best is None:
                if i['g']: i['g']['role'] = 'upstairs'
                continue
            load.setdefault(best, []).append(i)
        for w, its in load.items():
            L = A.wl[w]; n = len(its); even = L/n
            for i in its:
                i['w'] = min(i['w'], even) if i['door'] else min(even, 12., 5+4*seed(bid, i['g']['name']) if not i['real'] else 6+4*seed(bid, i['g']['name']))
            # wanted places; those without one are spread along the wall in house-number order
            its.sort(key=lambda i: (i['num'], i['g']['unit'] if i['g'] else ''))
            if A.wu[w]@np.array([1., .35]) < 0: its.reverse()
            for j, i in enumerate(its):
                if i['real']: i['t'] = A.project(w, i['p'])[1]
                elif i['door']: i['t'] = L*(.5+(seed(bid, i['num'])-.5)*(.35 if n == 1 else 0)) if n == 1 else L*(j+.5)/n
                else: i['t'] = L*(j+.5)/n
            its.sort(key=lambda i: i['t'])
            tot = sum(i['w'] for i in its)
            if tot > L:
                for i in its: i['w'] *= L/tot
            x = 0.
            for i in its: i['a'] = max(x, i['t']-i['w']/2); x = i['a']+i['w']
            x = L
            for i in reversed(its): i['a'] = min(i['a'], x-i['w']); x = i['a']
            for i in its:
                c = max(i['a'], 0)+i['w']/2
                if i['door']:
                    width = min(i['w']-.1 if i['w'] > 1 else i['w'], 5. if i['door'] == 'main' else 1.1)
                    if i['door'] == 'main' and i['w'] > 2: width = min(width, i['w']-.2)
                    doors.append(dict(bid=bid, **A.at(w, c), kind=i['door'], number=i['num'], real=False, width=width))
                else:
                    g = i['g']; g['out'] = dict(**A.at(w, c), width=i['w'])
                    near = [d for d in mapped if d['kind'] in ('shop', 'main') and np.hypot(d['x']-g['out']['x'], d['y']-g['out']['y']) < i['w']/2]
                    if not near and g['name'] != 'For Lease' or not near and i['real']:
                        off = (seed(bid, g['name'])-.5)*max(i['w']-2.2, 0)*.8
                        doors.append(dict(bid=bid, **A.at(w, c+off), kind='shop', number=g['num'], real=i['real'], width=min(1.8 if i['w'] > 6 else 1., i['w']-.2)))
        # rows
        def anchor(st):
            d = next((d for d in doors if d['bid'] == bid and d['kind'] in ('main', 'home')), None)
            if d: return {k: d[k] for k in ('x', 'y', 'nx', 'ny')}, d['width']
            f = A.front(row, st)[0] or A.of[row]
            return (A.at(f[0], A.wl[f[0]]/2), min(A.wl[f[0]], 8.)) if f else (None, 0)
        for g in gs:
            if g['role'] == 'shop' and 'out' in g: o = g['out']
            else:
                o, _ = anchor(g['st']); g['role'] = 'upstairs'
                if o is None: continue
                o = dict(**o, width=0.)
            num, st = g['num'], g['st'] or g.get('fst', '')
            if not num and streets: st = st if st in streets else next(iter(streets)); num = min(streets[st])      # mapped without a house number: the building's
            names.append(dict(bid=bid, name=g['name'], kind=g['kind'], role=g['role'], street=pretty(st), number=num, source='+'.join(sorted(g['srcs'], key=order.get)), score=g['score'], **{k: g.get('photo', {}).get(k, '') for k in ('form', 'board', 'ink')}, **o))
        if isb:
            sc, n, k, so = bnames[row]
            st = next(iter(streets), '') if streets else ''
            if wants: st = wants[0][0]
            o, w = anchor(st)
            if o is not None:
                if not st:        # no address: the street that the lettered wall looks at
                    st = min(((d, s_) for (q, s_), d in A.face.items() if A.wrow[q] == row and abs(A.wn[q]@[o['nx'], o['ny']]-1) < .01), default=(0, ''))[1]
                num = wants[0][1] if wants else (min(streets[st]) if st in streets else 0)
                names.append(dict(bid=bid, name=n, kind=k, role='building', street=pretty(st), number=num, source=so, score=sc, width=max(w, 3.) if w else 3., **o))
        # lane garages
        if 25 <= A.area[row] <= 65 and row not in primary and not gs and A.cls[row] in ('', 'garage', 'garages', 'residential', 'detached', 'house'):
            f = [w for w in A.of[row] if w in A.onlane and A.wl[w] >= 2.8]
            if f:
                w = min(f, key=lambda w: A.onlane[w])
                doors.append(dict(bid=bid, **A.at(w, A.wl[w]/2), kind='garage', number=0, real=False, width=min(A.wl[w]-.5, 4.9)))

    doors += silent(A, {d['bid'] for d in doors}, [v for i, v in onlot.items() if shapely.area(pg[i]) < 4000] if len(par) else [])

    # ---- which walls are shopfronts and which the back: on a lane, or another building close by
    q = np.flatnonzero(A.mine[A.wrow]); mid = A.wa+A.wu*(A.wl/2)[:, None]; tight = np.zeros(len(A.wl), bool); tight[q[np.unique(A.tree.query(shapely.linestrings(np.stack([mid[q]+A.wn[q]*.6, mid[q]+A.wn[q]*9], 1)), predicate='intersects')[0])]] = True
    sold = {A.wrow[w] for w in shopwalls}
    side = [1 if w in shopwalls else 1 if w in A.anyface and A.wl[w] < 16 and any(v in shopwalls and abs(A.wn[v]@A.wn[w]) < .6 for v in A.of[A.wrow[w]]) else 3 if w in A.anyface else 2 if w in A.onlane or tight[w] or A.wrow[w] in sold else 0 for w in q]
    pd.DataFrame(dict(bid=A.bid[A.wrow[q]], x=A.wa[q, 0], y=A.wa[q, 1], ux=A.wu[q, 0], uy=A.wu[q, 1], long=A.wl[q], side=side)).query('side > 0').to_parquet(OUT/f'{src}_walls.parquet')

    names = [{'form': '', 'board': '', 'ink': '', **r} for r in names]
    n, d = pd.DataFrame(names, columns=NAMES), pd.DataFrame(doors, columns=DOORS)
    at = dict(zip(A.bid, range(len(A.bid)))); d = d[shapely.intersects(A.geom[d.bid.map(at).to_numpy(int)], shapely.points(d[['x', 'y']].to_numpy(float)-.4*d[['nx', 'ny']].to_numpy(float)))].reset_index(drop=True) if len(d) else d      # not on a sliver
    for t in (n, d):
        t['number'] = t.number.fillna(0).astype('int32'); t['width'] = t.width.astype(float).round(2)
    OUT.mkdir(parents=True, exist_ok=True); n.to_parquet(OUT/f'{src}_names.parquet'); d.to_parquet(OUT/f'{src}_doors.parquet')
    stat = {s: (sum(r['src'] == s and r['row'] >= 0 for r in rec), matched[s]) for s in order}
    return n, d, stat

def run(src):
    T = time.time(); n, d, stat = build(src)
    print(f'{src}: {len(n)} names ({(n.role == "shop").sum()} shop, {(n.role == "building").sum()} building, {(n.role == "upstairs").sum()} upstairs), {len(d)} doors, {time.time()-T:.1f} s')
    print('  by source: (rows, of them matched to another source)', stat)

if __name__ == '__main__': run(sys.argv[1])
