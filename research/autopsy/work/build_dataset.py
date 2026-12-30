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

SPORT_PREFIX = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cwbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]

def sport_of(series, fallback=None):
    for p, s in SPORT_PREFIX:
        if series.startswith(p): return s
    return (fallback or '').lower()

def mtype_of(series):
    s = series
    for p, _ in SPORT_PREFIX:
        if s.startswith(p): s = s[len(p):]; break
    prot = s.endswith('PROT')
    if prot: s = s[:-4]
    if 'TEAMTOTAL' in s: mt = 'team_total'
    elif 'TOTAL' in s: mt = 'total'
    elif 'SPREAD' in s: mt = 'spread'
    elif s in ('GAME', '1H'): mt = 'moneyline'
    else: mt = 'prop_' + s.lower()
    period = 'period' if re.match(r'(1H|2H|1Q|2Q|3Q|4Q)', s) else 'full'
    return mt, prot, period

def fnum(x):
    try:
        if x is None or x == '': return None
        v = float(x)
        if v > 1.0 and v <= 100.0: v = v / 100.0
        return v
    except Exception:
        return None

def leg_price(l, m):
    for v in (l.get('side_ask'), m.get('side_ask'), m.get('ask_at_place'), m.get('ask'), m.get('live_ask')):
        p = fnum(v)
        if p is not None and 0 < p < 1: return p
    return None

def leg_model(l, m):
    for v in (l.get('model_p'), m.get('model_p')):
        try:
            if v is not None: return float(v)
        except Exception: pass
    return None

def start_of(m, la):
    for k in ('start_utc', 'tip', 'start_time', 'sharp_commence_utc', 'game_tip_utc'):
        d = pts(m.get(k))
        if d: return d
    return None

def match_player(gid, code, pname):
    b = BOX.get(gid)
    if not b: return None
    if pname:
        n = norm(pname)
        c = [p for p in b['players'] if norm(p['name']) == n]
        if len(c) == 1: return c[0]
    if not code: return None
    best = []
    for p in b['players']:
        team = p['team']
        if not code.startswith(team): continue
        rest = code[len(team):]
        parts = p['name'].replace('.', '').split()
        if len(parts) < 2: continue
        fi = norm(parts[0])[:1]
        last = norm(parts[-1])
        # handle suffixes like Jr
        if last in ('jr', 'ii', 'iii', 'sr') and len(parts) >= 3: last = norm(parts[-2])
        if rest[:1].lower() == fi and norm(rest[1:]).startswith(last):
            best.append((len(last), p))
        elif rest[:1].lower() == fi and last.startswith(norm(re.sub(r'\d+$', '', rest[1:]))[:5]) and len(norm(re.sub(r'\d+$', '', rest[1:]))) >= 4:
            best.append((len(last) - 0.5, p))
    if best:
        best.sort(key=lambda x: -x[0])
        return best[0][1]
    return None

tickets = []
legs_out = []

def placed_time(t):
    v = ticket_field(t, ['placed_at', 'ts_pt', 'placed', 'ledgered_at'])
    return pts(v) if isinstance(v, str) else None

def build_ticket(t, tag, legs, ticket_result, source):
    s = settle.get(t, {})
    c = close.get(t)
    stake = s.get('stake')
    if stake is None: stake = ticket_field(t, ['stake', 'all_in', 'allin', 'stake_allin'])
    pnl = s.get('pnl')
    if c is not None and c.get('pnl') is not None: pnl = c['pnl']
    payout = s.get('max_payout') or ticket_field(t, ['max_payout', 'contracts', 'payout'])
    pt = placed_time(t)
    tickets.append({'ticker': t, 'tag': tag, 'ticket_result': ticket_result, 'stake': stake, 'pnl': pnl,
                    'cashed_out': c is not None, 'placed': pt.isoformat() if pt else None,
                    'placed_date': pt.astimezone(PT).date().isoformat() if pt else None,
                    'settled_time': s.get('settled_time'), 'n_legs': len(legs), 'source': source,
                    'target_multiple': ticket_field(t, ['target_multiple']), 'ticket_type': 'combo'})
    return pt

for t, d in lg.items():
    pt = build_ticket(t, d.get('tag'), d['legs'], d.get('ticket_result'), 'leg_grades')
    for l in d['legs']:
        legs_out.append({'ticket': t, 'tag': d.get('tag'), 'market_ticker': l['market_ticker'], 'side': l['side'], 'series': l['series'],
                         'outcome': l['outcome'], 'result': l.get('result'), 'expiration_value': l.get('expiration_value'),
                         'g_side_ask': l.get('side_ask'), 'g_model_p': l.get('model_p'), 'sport_g': l.get('sport_from_series'),
                         'placed': pt, 'ticket_result': d.get('ticket_result')})

# Dec 29 tickets not yet in leg_grades
D29 = json.load(open(f'{W}/dec29_fetch.json'))
for mt, v in D29['combos'].items():
    if mt in lg: continue
    files = sorted(v['files'])
    base = json.load(open(files[0]))
    tag = base.get('tag')
    stake = 0.0
    for f in files:
        x = json.load(open(f))
        stake += float(x.get('all_in') or x.get('allin') or x.get('stake') or 0)
    legs = []
    for l in v['legs']:
        r = D29['legs'].get(l['market_ticker'], {})
        rr = r.get('result')
        if rr in ('yes', 'no'): o = 'hit' if rr == l['side'] else 'miss'
        elif rr == 'scalar': o = 'void'
        else: o = 'unfinalized'
        legs.append((l, r, o))
    if v['result'] in ('yes', 'no', 'scalar'): tr = v['result']
    elif any(o == 'miss' for _, _, o in legs): tr = 'no'
    else: tr = 'open'
    pt = placed_time(mt)
    if pt is None: pt = pts(base.get('ts_pt'))
    payout = base.get('contracts') or base.get('max_payout')
    tickets.append({'ticker': mt, 'tag': tag, 'ticket_result': tr, 'stake': round(stake, 4), 'pnl': None, 'cashed_out': False,
                    'placed': pt.isoformat() if pt else None, 'placed_date': pt.astimezone(PT).date().isoformat() if pt else None,
                    'settled_time': None, 'n_legs': len(legs), 'source': 'dec29_fetch', 'target_multiple': base.get('target_multiple'),
                    'ticket_type': 'combo', 'payout': payout, 'files': files})
    for l, r, o in legs:
        series = l['market_ticker'].split('-')[0]
        legs_out.append({'ticket': mt, 'tag': tag, 'market_ticker': l['market_ticker'], 'side': l['side'], 'series': series,
                         'outcome': o, 'result': r.get('result'), 'expiration_value': r.get('expiration_value'),
                         'g_side_ask': None, 'g_model_p': None, 'sport_g': None, 'placed': pt, 'ticket_result': tr})

# cash-out-only tickets (no settlement row): include at ticket level for P&L only
for t, c in close.items():
    if t not in settle and t not in lg:
        tickets.append({'ticker': t, 'tag': c.get('tag'), 'ticket_result': 'cashed_out', 'stake': c.get('stake'), 'pnl': c.get('pnl'),
                        'cashed_out': True, 'placed': None, 'placed_date': None, 'settled_time': None, 'n_legs': None,
                        'source': 'close_only', 'ticket_type': 'combo'})

# ---------- enrich legs ----------
game_cache = {}
match_stats = collections.Counter()
for L in legs_out:
    t = L['ticket']
    m = meta.get((t, L['market_ticker'], L['side']), {})
    la = legs_all.get((t, L['market_ticker'], L['side']), {})
    sport = sport_of(L['series'], L.get('sport_g'))
    mt, prot, period = mtype_of(L['series'])
    L['sport'] = sport; L['mtype'] = mt; L['prot'] = prot; L['period'] = period
    L['price'] = leg_price({'side_ask': L['g_side_ask']}, m)
    if L['price'] is None and la.get('ask') is not None: L['price'] = fnum(la.get('ask'))
    L['model_p'] = leg_model({'model_p': L['g_model_p']}, m)
    if L['model_p'] is None and la.get('model_p') is not None: L['model_p'] = la.get('model_p')
    L['cal_p'] = m.get('cal_p', m.get('p_cal', la.get('cal_use')))
    L['player'] = m.get('player') or la.get('player')
    L['proj_min_logged'] = m.get('projected_minutes', m.get('proj_min'))
    L['injury_status'] = m.get('injury_status') or la.get('injury_at_entry')
    parts = L['market_ticker'].split('-')
    key = parts[1] if len(parts) > 1 else ''
    L['game_key'] = key
    gk = (sport, key)
    if gk not in game_cache: game_cache[gk] = find_game(sport, key)
    g = game_cache[gk]
    L['game_id'] = g['id'] if g else None
    placed = L['placed']
    start = start_of(m, la) or (g['start'] if g else None)
    L['start'] = start.isoformat() if start else None
    live = None
    if m.get('phase') in ('live', 'pregame'): live = m['phase'] == 'live'
    elif isinstance(m.get('is_live'), bool): live = m['is_live']
    elif isinstance(m.get('live'), bool): live = m['live']
    elif la.get('placed_in_game') is not None: live = bool(la.get('placed_in_game'))
    if live is None and placed and start: live = placed >= start
    L['live'] = live
    L['lead_h'] = ((start - placed).total_seconds() / 3600.0) if (placed and start) else None
    # home/away of the leg's subject
    subj = None
    if g and len(parts) > 2:
        tail = parts[2]
        for tm in (g['home'], g['away']):
            if tail.startswith(tm):
                if subj is None or len(tm) > len(subj): subj = tm
    if g and mt in ('total',) : subj = None
    L['subject_team'] = subj
    L['home_away'] = None if not (g and subj) else ('home' if subj == g['home'] else 'away')
    if g:
        L['game_margin'] = (abs(g['hs'] - g['as']) if g['hs'] is not None and g['as'] is not None and g['final'] else None)
        if subj:
            rd = rest_days(sport, subj, g)
            L['rest_days'] = rd
            L['b2b'] = (rd == 1) if rd is not None else None
        opp = None
        if subj: opp = g['away'] if subj == g['home'] else g['home']
        L['opp_b2b'] = (rest_days(sport, opp, g) == 1) if opp and rest_days(sport, opp, g) is not None else None
    # NBA player minutes
    if sport == 'nba' and mt.startswith('prop_') and g:
        code = parts[2] if len(parts) > 2 else None
        p = match_player(g['id'], code, L['player'] if isinstance(L['player'], str) else None)
        b = BOX.get(g['id'])
        if p and b and b['completed']:
            match_stats['matched'] += 1
            L['p_name'] = p['name']; L['p_id'] = p['id']; L['p_team'] = p['team']
            L['act_min'] = p['min']; L['act_starter'] = p['starter']; L['act_dnp'] = p['dnp']; L['dnp_reason'] = p['reason']
            L.update(baseline(p['id'], g['start']))
            if L['player'] is None: L['player'] = p['name']
            mg = L.get('game_margin')
            L['blowout20'] = (mg >= 20) if mg is not None else None
        else:
            match_stats['unmatched_or_incomplete'] += 1
    L['placed'] = placed.isoformat() if placed else None

json.dump({'tickets': tickets, 'legs': legs_out}, open(f'{W}/dataset.json', 'w'), default=str)
print('tickets', len(tickets), collections.Counter(x['ticket_result'] for x in tickets))
print('legs', len(legs_out), collections.Counter(L['outcome'] for L in legs_out))
print('price missing', sum(L['price'] is None for L in legs_out), 'model missing', sum(L['model_p'] is None for L in legs_out))
print('live', collections.Counter(str(L['live']) for L in legs_out))
print('game matched', collections.Counter((L['sport'], L['game_id'] is not None) for L in legs_out if L['sport'] in ('nba', 'nhl')))
print('minutes', match_stats)
print('placed missing', sum(L['placed'] is None for L in legs_out))
