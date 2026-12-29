#!/usr/bin/env python3
"""Build 3-4 real-money alt parlays for Nov 25.

Rules: official Model % (tail_runtime) >= 75%, prefer 85%+; live ask <= model;
gap < 8 pts; pregame; skip OUT/Q/doubtful/DTD; one slot per player; cap 2 legs
per game; spread across games; include the three qualifying GB@LAR YES alts
on separate tickets because they are same-game / same-team correlated.
"""
import json, math, sys, collections
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting')
from engine.tail_runtime import adjust
from spec_helpers import dt, key, canon

PT = ZoneInfo('America/Los_Angeles')
NOW = datetime.now(timezone.utc)
BAD = {'out', 'doubtful', 'questionable', 'injured reserve', 'ir', 'suspended',
       'day-to-day', 'day to day', 'gtd'}
AVOID_PLAYERS = {key(n) for n in (
    # Existing P5 NO exposure today / resting
    'Tucker Kraft', 'Konata Mumpfield',
    # Earlier diagnostic DTD tags; be careful even if not on live ESPN list
    'Myles Turner', 'Zach Edey',
    'Alexander Wennberg', 'Jake Neighbours', 'Jiri Kulich',
    'Mavrik Bourque', 'Tyler Bertuzzi', 'Zach Benson',
)}
M = {m['ticker']: m for m in json.load(open('markets_raw.json'))}
R = json.load(open('scored.json'))
S = json.load(open('schedules.json'))
nhl_rosters = {k: set(v) for k, v in json.load(open('nhl_rosters.json')).items()}

# ESPN injuries already in scored; also rebuild from files
def inj_map(path, sport):
    blob = json.load(open(path))
    data = blob.get('data') or blob
    mp = {}
    for t in data.get('injuries') or []:
        for i in t.get('injuries') or []:
            n = (i.get('athlete') or {}).get('displayName') or ''
            if n:
                mp[key(n)] = (i.get('status') or '').strip()
    return mp
# Diagnostic list designations (careful with DTD; skip Q/O/D)
for _f in Path('/workspace/master-betting/data/lists/diagnostic').glob('*2026-11-25.json'):
    _d = json.load(open(_f))
    for _r in (_d.get('rows') or []) + (_d.get('market_only') or []):
        _st = (_r.get('injury_status') or '').strip().lower()
        if _r.get('player') and _st in BAD:
            AVOID_PLAYERS.add(key(_r['player']))
print('avoid players', len(AVOID_PLAYERS))

INJ = {}
INJ.update(inj_map('espn_injuries_nba.json', 'nba'))
INJ.update(inj_map('espn_injuries_nfl.json', 'nfl'))
INJ.update(inj_map('espn_injuries_nhl.json', 'nhl'))


def official(r):
    raw = r.get('raw_p')
    if raw is None:
        return None
    try:
        a = adjust(r['sport'], r.get('market'), 'over', raw, injury_status=r.get('injury'))
    except Exception:
        return None
    return a


def on_roster(r):
    if r['sport'] != 'nhl':
        # props already name-matched to our forecasts for tonight's game
        pteam = r.get('team')
        return pteam in r['game'].replace(' @ ', ' ').split()
    teams = {canon('nhl', t) for t in r['game'].replace(' @ ', ' ').split()}
    clubs = nhl_rosters.get(key(r.get('player') or ''), set())
    return bool(clubs & teams)


def inj_ok(player, file_inj):
    st = (INJ.get(key(player)) or file_inj or 'Not listed').strip().lower()
    return st not in BAD, st


cands = []
for r in R:
    if r.get('status') != 'active' or not r.get('player'):
        continue
    if key(r['player']) in AVOID_PLAYERS:
        continue
    if (r.get('mins_to_start') if 'mins_to_start' in r else 0) or True:
        mins = (dt(r['start_utc']) - NOW).total_seconds() / 60
        if mins < 40:
            continue
    ok, st = inj_ok(r['player'], r.get('injury'))
    if not ok:
        continue
    if not on_roster(r):
        continue
    a = official(r)
    if not a:
        continue
    m = M.get(r['ticker'])
    if not m:
        continue
    ya = float(m.get('yes_ask_dollars') or 0)
    yb = float(m.get('yes_bid_dollars') or 0)
    p_yes = a['p_if_plays']
    series = r['series']
    line = float(r.get('line') or 0)

    def pack(side, p, ask, bid, size, leg):
        if not (p >= 0.75 and 0.75 <= ask <= 0.95 and ask <= p and (p - ask) < 0.08 and size >= 1):
            return
        cands.append(dict(
            ticker=r['ticker'], event=r['event'], series=series, sport=r['sport'],
            game=r['game'], start_utc=r['start_utc'], tip_pt=r['tip_pt'],
            leg=leg, line=r.get('line'), side=side, price=ask, ask_now=ask, bid_now=bid,
            kind='PROP', market=r.get('market'), player=r['player'], team=r.get('team'),
            raw_p=r.get('raw_p'), p=p, gap=p - ask, ask_size=size,
            injury=st, p_method=a.get('method'), mins_to_start=mins,
        ))

    # YES alts (soft overs)
    pack('yes', p_yes, ya, yb, float(m.get('yes_ask_size_fp') or 0), r['leg'])

    # NO alts (soft unders): skip low-rung traps from prior builder
    if yb > 0:
        skip = False
        if series in ('KXNBAREB', 'KXNBAAST') and line <= 2.5:
            skip = True
        if series in ('KXNBA3PT', 'KXNHLGOAL') and line <= 0.5:
            skip = True
        if series in ('KXNHLSOG', 'KXNHLSHOTS') and line <= 1.5:
            skip = True
        if series == 'KXNFLRECYDS' and line <= 29.5:
            skip = True
        if series == 'KXNFLRSHYDS' and line <= 29.5:
            skip = True
        if series == 'KXNFLREC' and line <= 2.5:
            skip = True
        if series == 'KXNFLPASSYDS' and line <= 149.5:
            skip = True
        if series == 'KXNHLPTS' and line <= 0.5:
            skip = True
        if not skip:
            pack('no', 1 - p_yes, round(1 - yb, 4), round(1 - ya, 4) if ya else 0,
                 float(m.get('yes_bid_size_fp') or 0), 'NOT: ' + r['leg'])

# Prefer 85%+ ; keep 75-85 as backup
hi = [c for c in cands if c['p'] >= 0.85]
lo = [c for c in cands if 0.75 <= c['p'] < 0.85]
print('cands', len(cands), '85%+', len(hi), '75-85', len(lo))
print('85%+ by sport', collections.Counter(c['sport'] for c in hi), 'games', len({c['game'] for c in hi}))

# One rung per player for the 85%+ stack: lowest ask (helps 100x-1000x) among 85%+
def unique_cheapest(rows):
    best = {}
    for c in rows:
        k = (c['sport'], key(c['player']))
        score = (c['ask_now'], -c['gap'], -float(c.get('line') or 0))
        if k not in best or score < best[k][0]:
            best[k] = (score, c)
    return [v[1] for v in best.values()]

# Named GB@LAR YES candidates (use the exact tickers / 30+ and 10+ rungs, not a high NO)
NAMED = {
    'golden': 'KXNFLRECYDS-26NOV25GBLAR-GBMGOLDEN0-30',
    'watson': 'KXNFLRECYDS-26NOV25GBLAR-GBCWATSON9-30',
    'higbee': 'KXNFLRECYDS-26NOV25GBLAR-LARTHIGBEE89-10',
}
named_legs = {}
for tag, tk in NAMED.items():
    hits = [c for c in cands if c['ticker'] == tk and c['side'] == 'yes']
    if hits:
        named_legs[tag] = hits[0]
        print('NAMED', tag, hits[0]['leg'], 'ask', hits[0]['ask_now'], 'p', round(hits[0]['p'], 3))
    else:
        print('NAMED MISSING or failed gates', tag)

# Also allow Stirtz / Maluach YES as NBA spread legs if they passed
nba_yes = [c for c in cands if c['sport'] == 'nba' and c['side'] == 'yes']
print('NBA YES passed', [(c['leg'], c['ask_now'], round(c['p'], 3)) for c in nba_yes])

pool85 = unique_cheapest(hi)
# Don't use named players' NO rungs in the same pool as their YES
named_players = {key(c['player']) for c in named_legs.values()}
pool85 = [c for c in pool85 if key(c['player']) not in named_players]


def build(tag, target_x, seed, cap_per_game=2, pool=None):
    P = list(pool or pool85)
    # lower ask first, then more edge, then earlier games
    P.sort(key=lambda c: (c['ask_now'], -c['gap'], c['tip_pt']))
    legs = []
    used_players = set()
    used_tickers = set()
    cnt = collections.Counter()
    prod = 1.0
    # seed first (GB@LAR YES etc)
    for c in seed:
        legs.append(c)
        used_players.add(key(c['player']))
        used_tickers.add((c['ticker'], c['side']))
        cnt[c['game']] += 1
        prod *= c['ask_now']
    # fill until posted multiple reaches target, round-robin across games
    games = sorted({c['game'] for c in P})
    while prod > 1 / target_x:
        added = False
        for g in sorted(games, key=lambda g: (cnt[g], g)):
            if prod <= 1 / target_x:
                break
            if cnt[g] >= cap_per_game:
                continue
            for c in P:
                if c['game'] != g:
                    continue
                if key(c['player']) in used_players:
                    continue
                if (c['ticker'], c['side']) in used_tickers:
                    continue
                legs.append(c)
                used_players.add(key(c['player']))
                used_tickers.add((c['ticker'], c['side']))
                cnt[g] += 1
                prod *= c['ask_now']
                added = True
                break
        if not added:
            break
    mj = math.prod(c['p'] for c in legs)
    posted = 1 / prod if prod else None
    print(f'\n{tag} n={len(legs)} posted={posted:.1f}x model_joint_indep={mj:.4%} payout_implied={prod:.4%} games={len(cnt)} cap={cap_per_game}')
    print('  ', dict(cnt))
    for c in sorted(legs, key=lambda x: (x['tip_pt'], x['game'], x['leg'])):
        print(f"  {c['tip_pt'][11:16]} {c['game']:16} {c['leg'][:52]:52} {c['side']} ask={c['ask_now']:.2f} p={c['p']:.3f} gap={c['gap']:+.3f}")
    out = [dict(c) for c in legs]
    json.dump(out, open(f'legs_{tag}.json', 'w'), indent=1)
    return dict(tag=tag, n=len(legs), posted=posted, model_joint=mj, implied=prod,
                games=len(cnt), per_game=dict(cnt),
                legs=[dict(leg=c['leg'], side=c['side'], game=c['game'], tip_pt=c['tip_pt'],
                           ticker=c['ticker'], ask=c['ask_now'], p=round(c['p'], 4),
                           gap=round(c['gap'], 4), sport=c['sport']) for c in legs])


seed_g = [named_legs[k] for k in ('golden',) if k in named_legs]
seed_w = [named_legs[k] for k in ('watson',) if k in named_legs]
seed_h = [named_legs[k] for k in ('higbee',) if k in named_legs]
# T3 can add one opposite-team NFL YES (Higbee) only; T4 seeds Golden+Higbee (opp teams)
seed_gh = [named_legs[k] for k in ('golden', 'higbee') if k in named_legs]

summaries = []
if seed_g:
    summaries.append(build('T1', 100, seed_g, cap_per_game=2))
if seed_w:
    summaries.append(build('T2', 250, seed_w, cap_per_game=2))
if seed_h:
    summaries.append(build('T3', 150, seed_h, cap_per_game=2))
if len(seed_gh) == 2:
    summaries.append(build('T4', 500, seed_gh, cap_per_game=3))

json.dump(dict(built_at_pt=datetime.now(PT).isoformat(), tickets=summaries),
          open('ticket_summary.json', 'w'), indent=1)
print('\nWROTE', len(summaries), 'tickets')
