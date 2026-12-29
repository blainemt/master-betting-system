#!/usr/bin/env python3
"""Find Polymarket SPORTS parlay/combo traders from the harvested corpus + a capped API probe (<=50 requests).
Read-only against public Polymarket APIs. Never touches master.db / pm.db / snapshots.db / :8787."""
import json, gzip, collections, statistics, time, re, os, sys
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORP = os.path.join(ROOT, 'corpus')
MAX_REQ = 50
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 research'
REQS = collections.Counter(); LOG = []

def get(url, **p):
    if sum(REQS.values()) >= MAX_REQ:
        return None, 'BUDGET'
    REQS[url.split('?')[0]] += 1
    for attempt in range(2):
        try:
            r = S.get(url, params=p, timeout=25)
            if r.status_code == 200:
                return r.json(), 200
            if r.status_code in (429, 500, 502, 503) or r.status_code == 503:
                time.sleep(1.5); continue
            return None, r.status_code
        except Exception as e:
            err = type(e).__name__; time.sleep(1.0)
    return None, locals().get('err', 'fail')

def rows(j):
    if isinstance(j, list): return j
    if isinstance(j, dict):
        for k in ('data', 'positions', 'activity', 'trades', 'results', 'markets'):
            if isinstance(j.get(k), list): return j[k]
    return []

V2 = 'https://data-api.polymarket.com/v2'

def is_combo_title(t, s=''):
    t = t or ''; s = s or ''
    return ' AND ' in t or any(w in (t + ' ' + s).lower() for w in ('parlay', 'combo', 'same-game', 'same game'))

# ---------------- corpus ----------------
lb = json.load(gzip.open(os.path.join(CORP, 'leaderboards_raw.json.gz')))
boards = collections.defaultdict(dict)
for k, v in lb.items():
    for row in v:
        boards[row['user_id']][k] = {'rank': row['rank'], 'pnl': row['pnl'], 'volume': row['volume'], 'name': row.get('user_name')}
metrics = {m['wallet']: m for m in json.load(open(os.path.join(CORP, 'trader_metrics.json')))}

SPORT_PAT = {
 'Soccer': r'\bFC\b|\bCF\b|United|City|Real Madrid|Barcelona|Bayern|corners|Both Teams to Score|Draw|Premier|La Liga|Serie A|Bundesliga|Ligue|EFL|MLS|Liga|O/U \d\.5.*(vs\.)|vs\. .*: O/U',
 'NBA': r'\bNBA\b|Lakers|Celtics|Warriors|Knicks|Nuggets|Bucks|76ers|Heat|Suns|Mavericks|Thunder|Cavaliers|Timberwolves|Rockets|Clippers|Grizzlies|Hawks|Magic|Pistons|Pacers|Bulls|Raptors|Nets|Hornets|Wizards|Pelicans|Spurs|Kings|Jazz|Blazers|Trail Blazers',
 'NFL': r'\bNFL\b|Chiefs|Eagles|Bills|Ravens|Bengals|Cowboys|49ers|Lions|Packers|Steelers|Dolphins|Jets|Patriots|Broncos|Raiders|Chargers|Texans|Colts|Titans|Jaguars|Browns|Commanders|Giants|Bears|Vikings|Saints|Falcons|Panthers|Buccaneers|Seahawks|Rams|Cardinals',
 'NHL': r'\bNHL\b|Bruins|Maple Leafs|Canadiens|Rangers|Islanders|Devils|Flyers|Penguins|Capitals|Hurricanes|Lightning|Panthers|Red Wings|Blackhawks|Blues|Predators|Stars|Avalanche|Wild|Jets|Flames|Oilers|Canucks|Kraken|Golden Knights|Sharks|Ducks|Kings|Sabres|Senators|Utah',
 'MLB': r'\bMLB\b|Yankees|Dodgers|Mets|Red Sox|Cubs|Braves|Astros|Phillies|Padres|Mariners|Orioles|Guardians|Tigers|Royals|Twins|White Sox|Brewers|Reds|Pirates|Cardinals|Rockies|Diamondbacks|Marlins|Nationals|Rays|Blue Jays|Angels|Athletics',
 'Tennis': r'\bATP\b|\bWTA\b|tennis|Open:',
 'NCAA': r'NCAA|College|CFP|March Madness',
 'UFC/MMA': r'\bUFC\b|\bMMA\b',
 'Esports': r'Counter-Strike|LoL|Dota|Valorant|CS2',
 'Cricket': r'cricket|\bIPL\b|T20',
}
def sport_of(leg):
    for sp, pat in SPORT_PAT.items():
        if re.search(pat, leg):
            return sp
    return 'Other/Unknown'

def bucket(p):
    if p < 0.15: return '<15c'
    if p < 0.35: return '15-35c'
    if p < 0.65: return '35-65c'
    if p < 0.85: return '65-85c'
    return '>85c'

def profile_combo_trades(trades):
    ct = [t for t in trades if t.get('is_combo') or is_combo_title(t.get('title'), t.get('slug'))]
    if not ct:
        return {'combo_trades': 0, 'sampled_trades': len(trades)}
    usd = lambda t: t.get('usdc_size') if t.get('usdc_size') is not None else (t.get('price') or 0) * (t.get('size') or 0)
    tot = sum(usd(t) or 0 for t in ct)
    side = collections.Counter(); side_usd = collections.Counter()
    legs = collections.Counter(); legs_usd = collections.Counter()
    bk = collections.defaultdict(lambda: [0, 0.0]); sports = collections.Counter()
    same_game = 0; sg_usd = 0.0; bs = collections.Counter((t.get('side') or '') for t in ct)
    prices = []
    for t in ct:
        oc = t.get('outcome') or ('Yes' if t.get('outcome_index') == 0 else 'No')
        side[oc] += 1; side_usd[oc] += usd(t) or 0
        parts = [x.strip() for x in (t.get('title') or '').split(' AND ')]
        n = len(parts); k = str(n) if n < 6 else '6+'
        legs[k] += 1; legs_usd[k] += usd(t) or 0
        b = bucket(t.get('price') or 0); bk[b][0] += 1; bk[b][1] += usd(t) or 0
        prices.append(t.get('price') or 0)
        for p in parts: sports[sport_of(p)] += 1
        # same-game heuristic: all legs share the same 'A vs. B' matchup prefix or same team names
        heads = set()
        for p in parts:
            m = re.match(r'^(?:Spread: )?(.+? vs\.? .+?)(?::|$)', p)
            if m: heads.add(m.group(1).strip().lower())
            else:
                m2 = re.match(r'^Will (.+?) win', p)
                heads.add(('win:' + m2.group(1).lower()) if m2 else p.lower())
        if n > 1 and len(heads) == 1:
            same_game += 1; sg_usd += usd(t) or 0
    ts = [t['timestamp'] for t in ct if t.get('timestamp')]
    days = collections.Counter(time.strftime('%Y-%m-%d', time.gmtime(x)) for x in ts)
    return {
        'sampled_trades': len(trades), 'combo_trades': len(ct), 'combo_trade_share': round(len(ct) / max(1, len(trades)), 4),
        'combo_usd_sampled': round(tot, 2),
        'distinct_combos': len(set(t.get('condition_id') for t in ct)),
        'outcome_counts': dict(side), 'outcome_usd': {k: round(v, 2) for k, v in side_usd.items()},
        'no_share_usd': round(side_usd.get('No', 0) / tot, 4) if tot else None,
        'buy_sell': dict(bs),
        'legs_counts': dict(sorted(legs.items())), 'legs_usd': {k: round(v, 2) for k, v in sorted(legs_usd.items())},
        'median_legs': statistics.median([ (t.get('title') or '').count(' AND ') + 1 for t in ct]),
        'price_buckets': {k: {'n': v[0], 'usd': round(v[1], 2)} for k, v in sorted(bk.items())},
        'median_price': round(statistics.median(prices), 4),
        'median_fill_usd': round(statistics.median([usd(t) or 0 for t in ct]), 2),
        'same_game_share_heuristic': round(same_game / len(ct), 4),
        'leg_sports': dict(sports.most_common(8)),
        'first_ts': min(ts) if ts else None, 'last_ts': max(ts) if ts else None,
        'active_days_in_sample': len(days),
        'sample_titles': [ (t.get('title') or '')[:220] + ' | ' + str(t.get('outcome')) + ' @' + str(round(t.get('price') or 0, 3)) for t in ct[:5]],
    }

candidates = {}
raw_wallets = set()
with gzip.open(os.path.join(CORP, 'traders_raw.jsonl.gz'), 'rt') as f:
    for line in f:
        d = json.loads(line)
        l = d['leaderboard']; w = l['wallet']; raw_wallets.add(w)
        atp = (d.get('user_stats') or {}).get('all_time_pnl') or {}
        trades = d.get('trades') or []; closed = d.get('closed') or []
        rc = atp.get('realized_combo_pnl') or 0.0
        rm = atp.get('realized_market_pnl') or 0.0
        ct = [t for t in trades if is_combo_title(t.get('title'), t.get('slug')) or (t.get('condition_id') or '').endswith('0' * 14)]
        cc = [p for p in closed if is_combo_title(p.get('title'), p.get('slug'))]
        if not (rc or ct or cc):
            continue
        m = metrics.get(w, {})
        candidates[w] = {
            'wallet': w, 'name': l.get('name'), 'source': 'corpus_analyzed_250',
            'sports_lb_pnl_best': l.get('best_pnl'), 'boards': l.get('boards'),
            'realized_combo_pnl': round(rc, 2), 'realized_market_pnl': round(rm, 2),
            'volume_usdc': round(atp.get('volume_usdc') or 0, 2),
            'combo_share_of_realized': round(rc / (rc + rm), 4) if (rc + rm) > 0 else None,
            'closed_positions_returned': len(closed), 'closed_combo_positions': len(cc),
            'closed_combo_pnl': round(sum((p.get('total_pnl') or 0) for p in cc), 2),
            'closed_combo_titles': sorted(set((p.get('title') or '')[:120] for p in cc))[:5],
            'nonsport_position_share': m.get('nonsport_position_share'),
            'profile': profile_combo_trades(trades),
        }

# zero leaderboard-volume sports wallets (Mumia signature) not in analyzed 250
zero_vol = []
for w, b in boards.items():
    best = max(b.values(), key=lambda x: x['pnl'])
    if all((x['volume'] or 0) == 0 for x in b.values()) and best['pnl'] > 0:
        zero_vol.append((best['pnl'], w, best['name'], sorted(b.keys())))
zero_vol.sort(reverse=True)

probe = {'zero_vol_leaderboard_wallets': len(zero_vol), 'checked': []}
# check the top zero-vol wallets not analyzed (user-stats only) -- cap 14
to_check = [(p, w, n, bk) for p, w, n, bk in zero_vol if w not in raw_wallets][:14]
for p, w, n, bk in to_check:
    j, st = get(V2 + '/user-stats', user=w)
    data = (j or {}).get('data', j) if isinstance(j, dict) else {}
    atp = (data or {}).get('all_time_pnl') or {}
    rec = {'wallet': w, 'name': n, 'lb_pnl': round(p, 2), 'boards': bk, 'status': st,
           'realized_combo_pnl': atp.get('realized_combo_pnl'), 'realized_market_pnl': atp.get('realized_market_pnl'),
           'volume_usdc': atp.get('volume_usdc'), 'trade_count': atp.get('trade_count')}
    probe['checked'].append(rec)
    if (atp.get('realized_combo_pnl') or 0) != 0 or (st == 200 and (atp.get('realized_market_pnl') or 0) == 0 and p > 0):
        candidates[w] = {
            'wallet': w, 'name': n, 'source': 'zero_lb_volume_probe',
            'sports_lb_pnl_best': p, 'boards': {k: boards[w][k] for k in bk},
            'realized_combo_pnl': round(atp.get('realized_combo_pnl') or 0, 2),
            'realized_market_pnl': round(atp.get('realized_market_pnl') or 0, 2),
            'volume_usdc': round(atp.get('volume_usdc') or 0, 2),
            'closed_positions_returned': None, 'profile': None,
        }

# rank candidates by realized combo pnl
ranked = sorted(candidates.values(), key=lambda c: -(c.get('realized_combo_pnl') or 0))

# activity probe for top candidates lacking a profile, plus refresh profile for top corpus ones (limit 500)
api_exposure = {}
for c in ranked[:25]:
    if (c.get('realized_combo_pnl') or 0) <= 0 and (c.get('profile') or {}).get('combo_trades', 0) == 0:
        continue
    if sum(REQS.values()) >= MAX_REQ - 8:
        break
    j, st = get(V2 + '/activity', user=c['wallet'], type='TRADE', limit=500)
    rr = rows(j)
    if rr:
        c['profile'] = profile_combo_trades(rr)
        c['activity_status'] = st
        c['activity_combo_flag_count'] = sum(1 for x in rr if x.get('is_combo'))
        c['activity_keys'] = sorted(rr[0].keys())
    else:
        c['activity_status'] = st

# exposure tests on the #1 combo wallet: positions closed/open, trades, and leg structure
top = ranked[0]
w = top['wallet']
for label, url, p in [
    ('v2_positions_closed', V2 + '/positions', dict(user=w, status='CLOSED', limit=100)),
    ('v2_positions_open', V2 + '/positions', dict(user=w, status='OPEN', limit=100)),
    ('v2_trades', V2 + '/trades', dict(user=w, limit=100)),
    ('v1_trades', 'https://data-api.polymarket.com/trades', dict(user=w, limit=100)),
    ('v1_positions', 'https://data-api.polymarket.com/positions', dict(user=w, limit=100)),
    ('v1_closed_positions', 'https://data-api.polymarket.com/closed-positions', dict(user=w, limit=50)),
]:
    j, st = get(url, **p)
    rr = rows(j)
    comb = [x for x in rr if isinstance(x, dict) and (x.get('is_combo') or is_combo_title(x.get('title'), x.get('slug')))]
    api_exposure[label] = {'status': st, 'rows': len(rr), 'combo_rows': len(comb),
                           'sample_keys': sorted(rr[0].keys()) if rr and isinstance(rr[0], dict) else None,
                           'combo_sample': ({k: comb[0].get(k) for k in ('title', 'slug', 'condition_id', 'conditionId', 'outcome', 'is_combo', 'realizedPnl', 'total_pnl')} if comb else None)}

# combo condition id -> gamma / clob lookup
combo_cid = None; combo_tok = None
prof_titles = None
j, st = get(V2 + '/activity', user=w, type='TRADE', limit=5)
rr = rows(j)
if rr:
    combo_cid = rr[0].get('condition_id'); combo_tok = rr[0].get('token_id')
    api_exposure['activity_combo_row_fields'] = {k: rr[0].get(k) for k in rr[0].keys() if k not in ('bio', 'profile_image', 'profile_image_optimized', 'icon')}
if combo_cid:
    j, st = get('https://gamma-api.polymarket.com/markets', condition_ids=combo_cid)
    rr = rows(j)
    api_exposure['gamma_markets_by_combo_condition'] = {'status': st, 'rows': len(rr), 'condition_id': combo_cid,
        'sample': ({k: rr[0].get(k) for k in ('question', 'slug', 'conditionId')} if rr else None)}
    j, st = get('https://gamma-api.polymarket.com/markets', clob_token_ids=combo_tok)
    rr = rows(j)
    api_exposure['gamma_markets_by_combo_token'] = {'status': st, 'rows': len(rr)}
if combo_tok:
    j, st = get(f'https://clob.polymarket.com/book', token_id=combo_tok)
    api_exposure['clob_book_combo_token'] = {'status': st, 'body': (json.dumps(j)[:300] if j is not None else None)}
j, st = get('https://combos-rfq-api.polymarket.com/v1/rfq/combo-markets', limit=3)
rr = rows(j)
api_exposure['combos_rfq_catalog'] = {'status': st, 'rows': len(rr), 'sample_keys': sorted(rr[0].keys()) if rr and isinstance(rr[0], dict) else None,
                                     'note': 'catalog of combo-ELIGIBLE leg markets, not user combo positions'}

out = {
    'generated_at': time.strftime('%Y-%m-%d %H:%M:%S %Z'),
    'requests_used': sum(REQS.values()), 'requests_by_endpoint': dict(REQS),
    'corpus': {'leaderboard_unique_wallets': len(boards), 'analyzed_wallets': len(raw_wallets)},
    'zero_volume_probe': probe,
    'api_exposure': api_exposure,
    'candidates': ranked,
}
json.dump(out, open(os.path.join(ROOT, 'parlay_traders.json'), 'w'), indent=1, default=str)
print('requests', sum(REQS.values()), dict(REQS))
print('zero-vol wallets', len(zero_vol))
for r in probe['checked']:
    print('  probe', r['name'], r['wallet'], 'lb', r['lb_pnl'], r['status'], 'combo', r['realized_combo_pnl'], 'mkt', r['realized_market_pnl'], 'vol', r['volume_usdc'])
print('candidates', len(ranked))
for c in ranked[:30]:
    p = c.get('profile') or {}
    print(f"{str(c['name'])[:24]:24} {c['wallet']} src={c['source'][:10]} lb={c.get('sports_lb_pnl_best') or 0:>11,.0f} combo={c.get('realized_combo_pnl') or 0:>11,.0f} mkt={c.get('realized_market_pnl') or 0:>12,.0f} vol={c.get('volume_usdc') or 0:>13,.0f} ct={p.get('combo_trades')} share={p.get('combo_trade_share')} noUSD={p.get('no_share_usd')} medlegs={p.get('median_legs')} medpx={p.get('median_price')} sg={p.get('same_game_share_heuristic')} bs={p.get('buy_sell')} closedcc={c.get('closed_combo_positions')}")
print(json.dumps(api_exposure, indent=0, default=str)[:5000])
