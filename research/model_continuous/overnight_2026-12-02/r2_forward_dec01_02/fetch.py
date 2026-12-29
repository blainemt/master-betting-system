"""R2 fetch: settled Kalshi NBA/NHL props + main lines for games on Pacific dates Nov 30 - Dec 2 2026 (public GET, read-only),
ESPN start times, and batch hourly candles [start-3h, start]. Outcomes cached, not scored here. CBB excluded (sealed look)."""
import json, os, time, urllib.request, datetime as dt, collections
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache'); B = 'https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except Exception as e: err = e; time.sleep(2 * (i + 1))
    raise err
SER = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK', 'KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE',
       'KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL', 'KXNHLGAME', 'KXNHLSPREAD', 'KXNHLTOTAL']
MIN_CLOSE = int(dt.datetime(2026, 11, 30, 12, tzinfo=dt.timezone.utc).timestamp())
mk = {}
for s in SER:
    f = os.path.join(C, f'mk_{s}.json')
    if not os.path.exists(f):
        out, cur = [], ''
        while True:
            d = get(f'{B}/markets?series_ticker={s}&status=settled&min_close_ts={MIN_CLOSE}&limit=1000' + (f'&cursor={cur}' if cur else ''))
            out += d.get('markets', []); cur = d.get('cursor')
            if not cur or not d.get('markets'): break
            time.sleep(0.3)
        json.dump(out, open(f, 'w'))
    mk[s] = json.load(open(f)); print(s, len(mk[s]), flush=True)
P = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}; es = []
for lg in P:
    for d in (dt.date(2026, 11, 30), dt.date(2026, 12, 1), dt.date(2026, 12, 2)):
        f = os.path.join(C, f'espn_{lg}_{d:%Y%m%d}.json')
        if not os.path.exists(f):
            j = get(f'https://site.api.espn.com/apis/site/v2/sports/{P[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200')
            json.dump([dict(id=e['id'], date=e['date'], status=e['status']['type']['name'], home=[c['team']['abbreviation'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == 'home'][0],
                            away=[c['team']['abbreviation'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == 'away'][0]) for e in j.get('events', [])], open(f, 'w'))
        for e in json.load(open(f)): es.append(dict(lg=lg, **e))
json.dump(es, open(os.path.join(C, 'espn_all.json'), 'w')); print('espn games', len(es))
