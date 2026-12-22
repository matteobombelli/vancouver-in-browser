"""Shops and other places with a door for customers that OpenStreetMap lacks in the towns, from Overture places (the release of pipeline.overture.extract)
-> data/work/vec/towns_places.parquet, laid out like osm_names (id, kind in OSM words, name, tags as JSON, geometry in EPSG:26910, shifted). python -m pipeline.towns.places
Left out: practices under a person's own name, trades run from a house, places the makers are not sure of, and what OSM already has close by."""
import difflib, json, re, geopandas as gpd, numpy as np, pandas as pd, shapely
from scipy.spatial import cKDTree
from pipeline.common.grid import CRS, SHIFT, SRC, WORK
from pipeline.common.region import region, town
from pipeline.names.text import clean, personal
from pipeline.overture.extract import BASE, connect, where
SURE, REACH = .85, 60                                                # least confidence; metres within which the same name is the same shop
KIND = {'restaurant': 'amenity=restaurant', 'casual_eatery': 'amenity=fast_food', 'fast_food_restaurant': 'amenity=fast_food', 'cafe': 'amenity=cafe', 'coffee_shop': 'amenity=cafe', 'smoothie_juice_bar': 'amenity=cafe',
        'non_alcoholic_beverage_venue': 'amenity=cafe', 'bar': 'amenity=bar', 'lounge': 'amenity=bar', 'brewery': 'craft=brewery', 'food_and_beverage_store': 'shop=deli', 'convenience_store': 'shop=convenience', 'warehouse_club_store': 'shop=supermarket',
        'personal_or_beauty_service': 'shop=beauty', 'personal_care_and_beauty_store': 'shop=beauty', 'fashion_and_apparel_store': 'shop=clothes', 'pharmacy_and_drug_store': 'amenity=pharmacy', 'bank_or_credit_union': 'amenity=bank',
        'dental_clinic': 'amenity=dentist', 'vision_or_eye_care_clinic': 'shop=optician', 'primary_care_or_general_clinic': 'amenity=clinic', 'outpatient_care_facility': 'amenity=clinic', 'physical_medicine_and_rehabilitation': 'amenity=clinic',
        'gym': 'leisure=fitness_centre', 'fitness_studio': 'leisure=fitness_centre', 'hotel': 'tourism=hotel', 'gas_station': 'amenity=fuel', 'auto_dealer': 'shop=car', 'automotive_service': 'shop=car_repair', 'vehicle_parts_store': 'shop=car_parts',
        'laundry_service': 'shop=laundry', 'flowers_and_gifts_store': 'shop=gift', 'electronics_store': 'shop=electronics', 'sporting_goods_store': 'shop=sports', 'hardware_home_and_garden_store': 'shop=houseware', 'arts_crafts_and_hobby_store': 'shop=craft',
        'books_music_and_video_store': 'shop=books', 'toys_and_games_store': 'shop=toys', 'animal_and_pet_store': 'shop=pet', 'office_supply_store': 'shop=stationery', 'second_hand_store': 'shop=second_hand', 'discount_store': 'shop=variety_store',
        'department_store': 'shop=department_store', 'specialty_store': 'shop=yes', 'shipping_or_delivery_service': 'amenity=post_office', 'movie_theater': 'amenity=cinema', 'theatre_venue': 'amenity=theatre', 'museum': 'tourism=museum',
        'christian_place_of_worship': 'amenity=place_of_worship', 'library': 'amenity=library', 'community_center': 'amenity=community_centre', 'fire_station': 'amenity=fire_station'}
HOME = {'house', 'detached', 'semidetached_house', 'terrace', 'residential', 'bungalow', 'garage', 'shed'}
word = lambda n: re.sub(r'[^a-z0-9]', '', n.lower())
def same(a, b):
    a, b = word(a), word(b); return a == b or (min(len(a), len(b)) > 3 and (a in b or b in a)) or difflib.SequenceMatcher(None, a, b).ratio() > .75

def main():
    r = connect().sql(f"""select id, names.primary as name, basic_category as cat, confidence, operating_status as status, addresses[1].freeform as address, st_x(geometry) x, st_y(geometry) y
        from read_parquet('{BASE}places/type=place/*') where {where(f'confidence>={SURE}')} order by id""").to_arrow_table().to_pandas()
    g = gpd.GeoDataFrame(r.drop(columns=['x', 'y']), geometry=gpd.points_from_xy(r.x, r.y), crs=4326).to_crs(CRS); g.geometry = g.geometry.translate(*SHIFT['osm']); n = [len(g)]
    e, m = (np.floor(v/SRC).astype(int)*SRC for v in (g.geometry.x-478500, g.geometry.y-5445000)); ours = set(region())
    s = [f'{a+478500}_{b+5445000}' for a, b in zip(e, m)]; g = g[np.array([k in ours and town(k) != 'city' for k in s]) & ~g.status.astype(str).str.contains('closed')]; n.append(len(g))
    g['kind'] = g.cat.map(KIND); g['name'] = g.name.fillna(''); g = g[g.kind.notna()]; n.append(len(g))
    g = g[[bool(clean(a)) and not personal(clean(a), True) for a in g.name]]; n.append(len(g))
    b = gpd.read_parquet(WORK/'vec/osm_buildings.parquet', columns=['class', 'geometry'], bbox=tuple(g.total_bounds)); i, j = shapely.STRtree(b.geometry.values).query_nearest(g.geometry.values, max_distance=15, all_matches=False)
    home = np.ones(len(g), bool); a = b.area.to_numpy()[j]; home[i] = b['class'].isin(HOME).to_numpy()[j] | (b['class'].isna().to_numpy()[j] & (a < 260)); g = g[~home].reset_index(drop=True); n.append(len(g))   # no building near, or a house
    o = gpd.read_parquet(WORK/'vec/osm_names.parquet'); o = o[o.name.notna()]; xy = shapely.get_coordinates(shapely.centroid(o.geometry.values)); names = o.name.to_numpy(); P = shapely.get_coordinates(g.geometry.values)
    keep = np.array([not any(same(names[k], a) for k in near) for a, near in zip(g.name, cKDTree(xy).query_ball_point(P, REACH))])
    kept = []                                                        # and twice in the places themselves
    for k in np.argsort(-g.confidence.to_numpy(), kind='stable'):
        if keep[k] and not any(np.hypot(*(P[k]-P[q])) < REACH and same(g.name[k], g.name[q]) for q in kept): kept.append(k)
    g = g.loc[sorted(kept)]; n.append(len(g))
    def tags(a, c):
        a = str(a or ''); u = re.match(r'\s*(?:unit|suite|#)?\s*(\w+)\s*-\s*(\d+)\s+(.+)', a, re.I); v = re.search(r'(?:unit|suite|ste|#)\s*(\w+)', a, re.I); h = re.match(r'\s*(\d+)\s+([^,#]+)', a)
        t = {'addr:housenumber': u[2], 'addr:street': u[3], 'addr:unit': u[1]} if u else {'addr:housenumber': h[1], 'addr:street': re.sub(r'\s*(unit|suite|ste)\b.*', '', h[2], flags=re.I)} | ({'addr:unit': v[1]} if v else {}) if h else {}
        return json.dumps(t | {'overture:category': c})
    g['tags'] = [tags(*v) for v in zip(g.address, g.cat)]; g['id'] = 'o'+g.id
    g[['id', 'kind', 'name', 'tags', 'geometry']].to_parquet(WORK/'vec/towns_places.parquet', index=False, write_covering_bbox=True)
    print('sure enough, in the towns, with a door for customers, not a person, not a house, not in OSM:', n); print(g.kind.value_counts().head(12).to_dict())
    t = [town(f'{int((p.x-478500)//SRC*SRC+478500)}_{int((p.y-5445000)//SRC*SRC+5445000)}') for p in g.geometry]; print(pd.Series(t).value_counts().to_dict())

if __name__ == '__main__': main()
