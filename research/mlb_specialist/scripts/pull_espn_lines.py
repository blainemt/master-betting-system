#!/usr/bin/env python3
"""ESPN closing lines (ML, run line, total) per MLB game, all providers, joined to MLB gamePk.
1) scoreboard per date -> ESPN event ids + teams + start time; 2) core odds per event (raw kept as jsonl.gz, resumable);
3) parse -> data/lines/espn_<season>.parquet (one row per game x provider). Usage: pull_espn_lines.py 2025 [..]"""
import sys, os, json, gzip, time, re, unicodedata
from concurrent.futures import ThreadPoolExecutor
import requests, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (research; mlb_specialist)'
def get(url):
    for i in range(5):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 200: return r.json()
            if r.status_code == 404: return None
        except (requests.RequestException, ValueError): pass
        time.sleep(3 * (i + 1))
    return None
ALIAS = {'oakland athletics': 'athletics', 'cleveland indians': 'cleveland guardians'}
def norm(n):
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower().strip(); return ALIAS.get(n, n)

def events(season, dates):
    p = f'{D}/_work/espn_events_{season}.parquet'
    if os.path.exists(p): return pd.read_parquet(p)
    rows = []
    for d in dates:
        j = get(f'https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard?dates={d.replace("-", "")}&limit=50')
        for e in (j or {}).get('events', []):
            c = e['competitions'][0]; t = {x['homeAway']: x['team'].get('displayName', '') for x in c['competitors']}
            rows.append(dict(espn_id=int(e['id']), date=d, start=e['date'], home_n=norm(t.get('home', '')), away_n=norm(t.get('away', '')), status=c['status']['type']['name']))
        time.sleep(0.3)
    df = pd.DataFrame(rows).drop_duplicates('espn_id'); df.to_parquet(p, index=False); return df

def num(x):
    try: return float(str(x).replace('+', '')) if x not in (None, '', 'OFF', 'EVEN') else (100.0 if x == 'EVEN' else None)
    except ValueError: return None
def side(o, key):
    out = {'ml': o.get('moneyLine')}
    for ph in ('open', 'close', 'current'):
        b = o.get(ph) or {}
        out[f'ml_{ph}'] = num((b.get('moneyLine') or {}).get('american'))
        out[f'rl_pt_{ph}'] = num((b.get('pointSpread') or {}).get('american'))
        out[f'rl_px_{ph}'] = num((b.get('spread') or {}).get('american'))
    out['rl_px'] = o.get('spreadOdds')
    return {f'{key}_{k}': v for k, v in out.items()}
def parse(espn_id, j):
    rows = []
    for it in (j or {}).get('items', []):
        prov = it['provider']['name']
        if 'live' in prov.lower(): continue
        r = dict(espn_id=espn_id, provider=prov, provider_id=it['provider']['id'], details=it.get('details'), total=it.get('overUnder'),
                 over_odds=it.get('overOdds'), under_odds=it.get('underOdds'), spread=it.get('spread'))
        for ph in ('open', 'close', 'current'):
            b = it.get(ph) or {}
            r[f'total_{ph}'] = num((b.get('total') or {}).get('american')); r[f'over_{ph}'] = num((b.get('over') or {}).get('american')); r[f'under_{ph}'] = num((b.get('under') or {}).get('american'))
        r.update(side(it.get('awayTeamOdds') or {}, 'away')); r.update(side(it.get('homeTeamOdds') or {}, 'home'))
        rows.append(r)
    return rows

def season(y):
    g = pd.read_parquet(f'{D}/games/{y}.parquet')
    ev = events(y, sorted(g.official_date.unique()))
    raw = f'{D}/_work/espn_odds_{y}.jsonl'; done = set()
    if os.path.exists(raw):
        with open(raw) as f:
            for ln in f:
                try: done.add(json.loads(ln)['id'])
                except Exception: pass
    todo = [i for i in ev.espn_id if i not in done]; print(y, 'events', len(ev), 'todo', len(todo), flush=True)
    def job(i):
        time.sleep(0.25); return i, get(f'https://sports.core.api.espn.com/v2/sports/baseball/leagues/mlb/events/{i}/competitions/{i}/odds?limit=50')
    with open(raw, 'a') as fh, ThreadPoolExecutor(2) as ex:
        for n, (i, j) in enumerate(ex.map(job, todo), 1):
            fh.write(json.dumps({'id': int(i), 'j': j}) + '\n')
            if n % 500 == 0: print(y, n, flush=True)
    rows = []
    with open(raw) as f:
        for ln in f:
            try: o = json.loads(ln)
            except ValueError: continue
            rows += parse(o['id'], o['j'])
    L = pd.DataFrame(rows)
    # join espn -> gamePk on date + teams, doubleheaders by start order
    g = g.assign(home_n=g.home.map(norm), away_n=g.away.map(norm)).sort_values('game_utc')
    g['k'] = g.groupby(['official_date', 'home_n', 'away_n']).cumcount()
    ev = ev.sort_values('start'); ev['k'] = ev.groupby(['date', 'home_n', 'away_n']).cumcount()
    m = ev.merge(g[['game_pk', 'official_date', 'home_n', 'away_n', 'k']], left_on=['date', 'home_n', 'away_n', 'k'], right_on=['official_date', 'home_n', 'away_n', 'k'], how='left')
    L = L.merge(m[['espn_id', 'game_pk', 'date', 'start']], on='espn_id', how='left'); L.insert(0, 'season', y)
    os.makedirs(f'{D}/lines', exist_ok=True); L.to_parquet(f'{D}/lines/espn_{y}.parquet', compression='zstd', compression_level=9, index=False)
    cov = L.dropna(subset=['game_pk']).groupby('game_pk').size()
    print(y, 'DONE rows', len(L), 'games w/ any line', cov.shape[0], 'of', len(g), 'unmatched espn events', m.game_pk.isna().sum(), flush=True)
def pack(y):
    raw = f'{D}/_work/espn_odds_{y}.jsonl'
    with open(raw, 'rb') as a, gzip.open(raw + '.gz', 'wb') as b: b.write(a.read())
    os.remove(raw)
for y in sys.argv[1:]:
    season(int(y)); pack(int(y))
