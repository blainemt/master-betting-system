#!/usr/bin/env python3
"""GB-197 autopsy dataset builder. Read-only on all sources; writes only research/autopsy/work/."""
import json, glob, os, re, collections, datetime, unicodedata
ROOT = '/workspace/master-betting'
os.chdir(ROOT)
W = 'research/autopsy/work'
MON = {m: i + 1 for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
PT = datetime.timezone(datetime.timedelta(hours=-8))

def pts(s):
    if not isinstance(s, str) or s[:2] != '20': return None
    s = s.replace('Z', '+00:00')
    try:
        d = datetime.datetime.fromisoformat(s)
    except Exception:
        return None
    if d.tzinfo is None: d = d.replace(tzinfo=PT)
    return d

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)

rows = [json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
lg = {}
for d in rows:
    if d.get('row_type') == 'leg_grades': lg[d['ticker']] = d
settle = {}
for d in rows:
    if d.get('event') == 'settlement': settle[d['ticker']] = d
close = {}
for d in rows:
    if d.get('event') == 'close': close[d['ticker']] = d

place = collections.defaultdict(list)
for d in rows:
    t = d.get('ticker') or d.get('market_ticker')
    if t and d.get('row_type') != 'leg_grades': place[t].append(d)
filemeta = collections.defaultdict(list)
for f in glob.glob('data/real_bets/*.json'):
    try: d = json.load(open(f))
    except Exception: continue
    for x in (d if isinstance(d, list) else [d]):
        if isinstance(x, dict):
            t = x.get('market_ticker') or x.get('ticker')
            if t: filemeta[t].append((f, x))

def trows(t):
    return place.get(t, []) + [x for f, x in filemeta.get(t, [])]

def ticket_field(t, keys):
    for d in trows(t):
        for k in keys:
            v = d.get(k)
            if v not in (None, '', []):
                return v
    return None

meta = collections.defaultdict(dict)
def add_meta(t, legs):
    for l in legs or []:
        if not isinstance(l, dict): continue
        lt = l.get('market_ticker') or l.get('ticker') or l.get('kalshi_ticker')
        if not lt or not isinstance(lt, str): continue
        side = (l.get('side') or 'yes').lower()
        m = meta[(t, lt, side)]
        for kk, v in l.items():
            if v is not None and kk not in m: m[kk] = v
for t in set(place) | set(filemeta):
    for d in trows(t):
        if isinstance(d.get('legs'), list): add_meta(t, d['legs'])
        lf = d.get('legs_file')
        if lf and os.path.exists(lf):
            try: j = json.load(open(lf))
            except Exception: continue
            legs = j if isinstance(j, list) else (j.get('legs') if isinstance(j, dict) else None)
            if legs: add_meta(t, legs)

legs_all = {}
for l in open('research/loss_autopsy/legs_all.jsonl'):
    if not l.strip(): continue
    r = json.loads(l)
    legs_all.setdefault((r['combo'], r['ticker'], r['side']), r)

MAP = {'nba': {'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH': 'WAS'}, 'nhl': {}}
GAMES = collections.defaultdict(list)
for lgx in ['nba', 'nhl']:
    for p in glob.glob(f'{W}/espn/sb_{lgx}_*.json'):
        for e in json.load(open(p)).get('events', []):
            c = e['competitions'][0]
            t = {}; sc = {}
            for x in c['competitors']:
                a = x['team']['abbreviation']; a = MAP[lgx].get(a, a)
                t[x['homeAway']] = a
                try: sc[x['homeAway']] = float(x.get('score'))
                except Exception: sc[x['homeAway']] = None
            st = pts(e['date'])
            GAMES[lgx].append({'id': e['id'], 'start': st, 'ptdate': st.astimezone(PT).date(), 'away': t.get('away'), 'home': t.get('home'),
                               'hs': sc.get('home'), 'as': sc.get('away'), 'final': e['status']['type'].get('completed', False)})
for s in GAMES:
    GAMES[s] = sorted({g['id']: g for g in GAMES[s]}.values(), key=lambda g: g['start'])

def find_game(sport, key):
    m = re.match(r'(\d\d)([A-Z]{3})(\d\d)(?:\d{4})?(.*)', key)
    if not m or sport not in GAMES: return None
    dd = datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
    teams = m.group(4)
    best = None
    for g in GAMES[sport]:
        if abs((g['ptdate'] - dd).days) > 1: continue
        if teams in (g['away'] + g['home'], g['home'] + g['away']):
            if best is None or abs((g['ptdate'] - dd).days) < abs((best['ptdate'] - dd).days): best = g
    return best

TEAMG = collections.defaultdict(list)
for s, gs in GAMES.items():
    for g in gs:
        for tm in (g['home'], g['away']): TEAMG[(s, tm)].append(g)

def rest_days(sport, team, g):
    prev = [x for x in TEAMG[(sport, team)] if x['start'] < g['start'] - datetime.timedelta(hours=3)]
    if not prev: return None
    p = max(prev, key=lambda x: x['start'])
    return (g['ptdate'] - p['ptdate']).days

BOX = {}
for p in glob.glob(f'{W}/espn/box_nba_*.json'):
    try: b = json.load(open(p))
    except Exception: continue
    gid = os.path.basename(p)[8:-5]
    comp = b.get('header', {}).get('competitions', [{}])[0]
    status = comp.get('status', {}).get('type', {})
    players = []
    for t in b.get('boxscore', {}).get('players', []):
        ab = t['team']['abbreviation']; ab = MAP['nba'].get(ab, ab)
        for s in t.get('statistics', []):
            names = s.get('names', [])
            for a in s.get('athletes', []):
                st = a.get('stats') or []
                mins = None
                if st and not a.get('didNotPlay'):
                    try: mins = float(str(st[0]).split(':')[0])
                    except Exception: mins = None
                players.append({'team': ab, 'name': a['athlete']['displayName'], 'id': a['athlete']['id'], 'starter': a.get('starter'),
                                'dnp': a.get('didNotPlay'), 'reason': a.get('reason'), 'min': 0.0 if a.get('didNotPlay') else mins})
    BOX[gid] = {'players': players, 'completed': status.get('completed', False), 'status': status.get('name')}

GID_START = {g['id']: g['start'] for g in GAMES['nba']}
PHIST = collections.defaultdict(list)
for gid, b in BOX.items():
    st = GID_START.get(gid)
    if st is None or not b['completed']: continue
    for p in b['players']:
        PHIST[p['id']].append((st, p['min'], p['starter'], p['dnp']))
for k in PHIST: PHIST[k].sort(key=lambda x: x[0])

def baseline(pid, start):
    h = [x for x in PHIST.get(pid, []) if x[0] < start - datetime.timedelta(hours=3)]
    played = [x for x in h if not x[3] and x[1] is not None]
    if not played: return {}
    l5 = played[-5:]; l10 = played[-10:]
    last5_all = h[-5:]
    return {'base_l5_min': sum(x[1] for x in l5) / len(l5),
            'base_l10_min': sum(x[1] for x in l10) / len(l10),
            'base_season_min': sum(x[1] for x in played) / len(played),
            'base_n': len(played),
            'base_start_rate_l10': sum(1 for x in l10 if x[2]) / len(l10),
            'base_dnp_l5': sum(1 for x in last5_all if x[3])}
