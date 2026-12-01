"""National park crowds by month from NPS visitor use statistics (IRMA). Writes data/park_crowds.json.
Usage: python pipeline/data_park_crowds.py"""
import json, urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'Accept': 'application/json'}
API = 'https://irmaservices.nps.gov/v3/rest/stats/'
PARKS = {'ACAD': ('Acadia', 'ME'), 'ARCH': ('Arches', 'UT'), 'BADL': ('Badlands', 'SD'), 'BIBE': ('Big Bend', 'TX'), 'BISC': ('Biscayne', 'FL'),
         'BLCA': ('Black Canyon of the Gunnison', 'CO'), 'BRCA': ('Bryce Canyon', 'UT'), 'CANY': ('Canyonlands', 'UT'), 'CARE': ('Capitol Reef', 'UT'),
         'CAVE': ('Carlsbad Caverns', 'NM'), 'CHIS': ('Channel Islands', 'CA'), 'CONG': ('Congaree', 'SC'), 'CRLA': ('Crater Lake', 'OR'),
         'CUVA': ('Cuyahoga Valley', 'OH'), 'DEVA': ('Death Valley', 'CA, NV'), 'DENA': ('Denali', 'AK'), 'DRTO': ('Dry Tortugas', 'FL'),
         'EVER': ('Everglades', 'FL'), 'GAAR': ('Gates of the Arctic', 'AK'), 'JEFF': ('Gateway Arch', 'MO'), 'GLAC': ('Glacier', 'MT'),
         'GLBA': ('Glacier Bay', 'AK'), 'GRCA': ('Grand Canyon', 'AZ'), 'GRTE': ('Grand Teton', 'WY'), 'GRBA': ('Great Basin', 'NV'),
         'GRSA': ('Great Sand Dunes', 'CO'), 'GRSM': ('Great Smoky Mountains', 'TN, NC'), 'GUMO': ('Guadalupe Mountains', 'TX'), 'HALE': ('Haleakala', 'HI'),
         'HAVO': ('Hawaii Volcanoes', 'HI'), 'HOSP': ('Hot Springs', 'AR'), 'INDU': ('Indiana Dunes', 'IN'), 'ISRO': ('Isle Royale', 'MI'),
         'JOTR': ('Joshua Tree', 'CA'), 'KATM': ('Katmai', 'AK'), 'KEFJ': ('Kenai Fjords', 'AK'), 'KICA': ('Kings Canyon', 'CA'), 'KOVA': ('Kobuk Valley', 'AK'),
         'LACL': ('Lake Clark', 'AK'), 'LAVO': ('Lassen Volcanic', 'CA'), 'MACA': ('Mammoth Cave', 'KY'), 'MEVE': ('Mesa Verde', 'CO'),
         'MORA': ('Mount Rainier', 'WA'), 'NPSA': ('National Park of American Samoa', 'AS'), 'NERI': ('New River Gorge', 'WV'), 'NOCA': ('North Cascades', 'WA'),
         'OLYM': ('Olympic', 'WA'), 'PEFO': ('Petrified Forest', 'AZ'), 'PINN': ('Pinnacles', 'CA'), 'REDW': ('Redwood', 'CA'), 'ROMO': ('Rocky Mountain', 'CO'),
         'SAGU': ('Saguaro', 'AZ'), 'SEQU': ('Sequoia', 'CA'), 'SHEN': ('Shenandoah', 'VA'), 'THRO': ('Theodore Roosevelt', 'ND'), 'VIIS': ('Virgin Islands', 'VI'),
         'VOYA': ('Voyageurs', 'MN'), 'WHSA': ('White Sands', 'NM'), 'WICA': ('Wind Cave', 'SD'), 'WRST': ('Wrangell-St. Elias', 'AK'),
         'YELL': ('Yellowstone', 'WY, MT, ID'), 'YOSE': ('Yosemite', 'CA'), 'ZION': ('Zion', 'UT')}
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def get(path):
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + path, headers=H), timeout=120).read())


Y = next(y for y in range(date.today().year, date.today().year - 4, -1) if len([m for m in get(f'total/{y}') if m['RecreationVisitors']]) == 12)
P = Y - 1
system = {y: sum(m['RecreationVisitors'] for m in get(f'total/{y}')) for y in (Y, P)}
v = defaultdict(lambda: defaultdict(dict))
codes = list(PARKS)
for i in range(0, len(codes), 16):
    for r in get(f'visitation?unitCodes={",".join(codes[i:i + 16])}&startMonth=1&startYear={P}&endMonth=12&endYear={Y}'):
        v[r['UnitCode']][r['Year']][r['Month']] = r['RecreationVisitors'] or 0
missing = [c for c in codes if len(v[c][Y]) < 12]
assert len(missing) < 5, missing
rows = []
for c, (name, st) in PARKS.items():
    m = v[c][Y]
    if len(m) < 12:
        continue
    tot = sum(m.values())
    prev = sum(v[c][P].values()) if len(v[c][P]) == 12 else None
    peak = max(m, key=m.get)
    low = min(m, key=m.get)
    rows.append(dict(park=name, code=c, state=st, tot=tot, chg=(tot / prev - 1) if prev else None, peak=peak, peak_sh=m[peak] / tot if tot else 0,
                     low=low, summer=sum(m[k] for k in (6, 7, 8)) / tot if tot else 0, months=m))
rows.sort(key=lambda r: -r['tot'])
NP = sum(r['tot'] for r in rows)
NPP = sum(sum(v[r['code']][P].values()) for r in rows)
bymonth = {k: sum(r['months'][k] for r in rows) for k in range(1, 13)}
pk = max(bymonth, key=bymonth.get)
lo = min(bymonth, key=bymonth.get)
pct = lambda x: f'{x * 100:.0f}%'
mil = lambda n: f'{n / 1e6:.1f} million' if n >= 1e6 else f'{n:,}'
summer = sorted([r for r in rows if r['tot'] >= 500_000], key=lambda r: -r['summer'])[:4]
offpeak = [r for r in rows[:20] if r['peak'] not in (6, 7, 8)]
findings = [
    f"The {len(rows)} national parks recorded {mil(NP)} recreation visits in {Y}, {'down' if NP < NPP else 'up'} {abs(NP / NPP - 1) * 100:.1f}% from {P}. All National Park Service sites combined drew {mil(system[Y])}.",
    f"Busiest parks in {Y}: {', '.join(r['park'] + ' (' + mil(r['tot']) + ')' for r in rows[:3])}.",
    f"{MON[pk - 1]} is the peak month across the parks, with {pct(bymonth[pk] / NP)} of the year's visits; {MON[lo - 1]} is the quietest at {pct(bymonth[lo] / NP)}. June through August together account for {pct(sum(bymonth[k] for k in (6, 7, 8)) / NP)}.",
    f"Summer crowding is most extreme at {', '.join(r['park'] + ' (' + pct(r['summer']) + ')' for r in summer[:3])}, where that share of the year's visits arrives in June, July and August.",
    f"Summer is not peak season everywhere: {len(offpeak)} of the 20 most-visited parks were busiest outside June through August, including " + ', '.join(r['park'] + ' (' + MON[r['peak'] - 1] + ')' for r in offpeak[:4]) + '.',
]
out = {
    'title': f'National Park Crowds by Month, {Y}',
    'as_of': f'NPS visitor use statistics for {Y} and {P}, retrieved {date.today().isoformat()}',
    'source': 'National Park Service Visitor Use Statistics (IRMA)',
    'source_url': 'https://irma.nps.gov/Stats/',
    'findings': findings,
    'bars': {'title': f'Most-visited national parks, {Y} (millions of recreation visits)',
             'items': [{'label': r['park'], 'value': round(r['tot'] / 1e6, 2), 'display': f"{r['tot'] / 1e6:.1f}M"} for r in rows[:12]]},
    'note': ('Recreation visits are the National Park Service\'s official count of entries for recreation, so one person entering on three days counts three times. '
             'Peak share is the busiest month\'s share of the year\'s visits. Summer share covers June through August. '
             'The quietest month is often quiet for a reason, such as closed roads, snow or extreme heat, so check the park\'s own site for road, campground and weather conditions before you go. '
             'Large one-year swings at a single park can reflect wildfire, road work, closures or a change in how the park counts visitors.'),
    'search_placeholder': 'Search a park or state…',
    'columns': [{'key': 'park', 'label': 'National park', 'primary': True}, {'key': 'state', 'label': 'State'}, {'key': 'tot', 'label': f'Visits {Y}'},
                {'key': 'chg', 'label': f'vs {P}'}, {'key': 'peak', 'label': 'Busiest month'}, {'key': 'peak_sh', 'label': 'Peak share'},
                {'key': 'summer', 'label': 'Summer share'}, {'key': 'low', 'label': 'Quietest month'}],
    'rows': [{'park': r['park'], 'state': r['state'], 'tot': f"{r['tot']:,}", 'chg': f"{r['chg'] * 100:+.0f}%" if r['chg'] is not None else '',
              'peak': MON[r['peak'] - 1], 'peak_sh': pct(r['peak_sh']), 'summer': pct(r['summer']), 'low': MON[r['low'] - 1]} for r in rows],
}
Path('data/park_crowds.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print('\n'.join(findings)); print(len(rows), 'parks; missing', missing)
