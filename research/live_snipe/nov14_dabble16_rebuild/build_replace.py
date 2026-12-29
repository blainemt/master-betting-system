#!/usr/bin/env python3
"""Nov 14 Dabble 16 replacement, 2:00 PM PT rebuild.
BOARD ONLY is used as evidence of a published price; because Blaine reports many
goals markets have no Less in the US app, and the public feed can show Less when
the app does not, goals Less is treated as UNAVAILABLE for the replacement slip.
BUILD ONLY; no wager. Does not overwrite the 11:12 AM delivered16 snapshot.
"""
import json, math, sys, time, collections, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
sys.path.insert(0, '/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
import dabble_payouts as dp

PT = ZoneInfo('America/Los_Angeles')
R = '/workspace/master-betting'
L = R + '/research/live_snipe/nov14_dabble16_rebuild'
D = '2026-11-14'
CUT = datetime(2026, 11, 15, 0, 0, tzinfo=timezone.utc)  # 4:00 PM PT
now = datetime.now(PT)
UA = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}

def get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)

def amer(d):
    if not d:
        return None
    return round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1))

def novig(over_price, under_price, side):
    io, iu = 1 / over_price, 1 / under_price
    dn_over = io / (io + iu)
    return dn_over if side == 'More' else 1 - dn_over

b = json.load(open(L + '/board.json'))
board_at = b['fetched_at']

ORIG = [
    ('Sam Rinzel', 'Winnipeg Jets @ Chicago Blackhawks'),
    ('Brent Burns', 'Colorado Avalanche @ Montreal Canadiens'),
    ('J.J. Moser', 'Detroit Red Wings @ Tampa Bay Lightning'),
    ('Justin Faulk', 'Detroit Red Wings @ Tampa Bay Lightning'),
    ('Connor Murphy', 'Edmonton Oilers @ Toronto Maple Leafs'),
    ('Aaron Ekblad', 'Florida Panthers @ St. Louis Blues'),
    ('Hampus Lindholm', 'Minnesota Wild @ Boston Bruins'),
    ('Jesper Boqvist', 'New Jersey Devils @ Washington Capitals'),
    ('Kris Letang', 'Ottawa Senators @ Pittsburgh Penguins'),
    ('Damon Severson', 'Philadelphia Flyers @ Columbus Blue Jackets'),
    ('Jamie Drysdale', 'Philadelphia Flyers @ Columbus Blue Jackets'),
    ('Mattias Samuelsson', 'Buffalo Sabres @ Dallas Stars'),
    ('Esa Lindell', 'Buffalo Sabres @ Dallas Stars'),
    ('Barclay Goodrow', 'San Jose Sharks @ Utah Mammoth'),
    ('Brandt Clarke', 'Calgary Flames @ Los Angeles Kings'),
    ('Tristan Luneau', 'New York Islanders @ Anaheim Ducks'),
]

# ---- 1) original 16 vs current board ----
avail = []
for i, (name, game) in enumerate(ORIG, 1):
    rows = [r for r in b['rows'] if key(r['player']) == key(name)]
    goals = [r for r in rows if r['stat'] == 'goals' and float(r['line']) == 0.5]
    rec = dict(n=i, player=name, original_game=game, other_markets=[
        dict(stat=r['stat'], line=r['line'], over=r['over'], under=r['under'],
             over_price=r['over_price'], under_price=r['under_price'], game=r['game'])
        for r in rows])
    if not rows:
        rec.update(feed_less='gone', app_less='unavailable',
                   reason='not on current board (game started or market pulled)')
    elif not goals:
        rec.update(feed_less='gone', app_less='unavailable',
                   reason='goals 0.5 market no longer on the public board')
    else:
        r = goals[0]
        rec.update(
            feed_less='yes' if r['under'] else 'no',
            feed_more='yes' if r['over'] else 'no',
            two_sided=bool(r['over'] and r['under']),
            under_price=r['under_price'], over_price=r['over_price'],
            game=r['game'], start_utc=r['start_utc'],
            market_id=r['market_id'],
            reason=('public API still lists a two-sided 0.5 goals market '
                    '(isDisplayed / isDfsAllowed same as points and shots). '
                    'Treated as UNAVAILABLE for the replacement: Blaine reports '
                    'many goals markets show only More in the US app, and the '
                    'feed can show Less when the app does not.'))
        rec['app_less'] = 'doubtful — treat as unavailable'
    avail.append(rec)

json.dump(dict(board_fetched_at=board_at, checked_at_pt=now.isoformat(),
               note=('Public API flags do not distinguish goals Less from points/shots Less. '
                     'Per Blaine and the rebuild brief, doubtful goals-Less rows are unavailable.'),
               legs=avail),
          open(L + '/orig16_availability.json', 'w'), indent=1)

print('=== ORIGINAL 16 vs board', board_at, '===')
for rec in avail:
    print(f"{rec['n']:2d} {rec['player']:22} feed_less={rec.get('feed_less')}  app={rec['app_less']}  {rec['reason']}")

# ---- injuries ----
inj = {}
for s in ('nba', 'nhl'):
    for t in json.load(open(f'{L}/espn_injuries_{s}.json'))['data'].get('injuries') or []:
        for i in t.get('injuries') or []:
            n = (i.get('athlete') or {}).get('displayName')
            if n:
                inj[(s, key(n))] = i.get('status') or ''

BAD_INJ = {'questionable', 'day-to-day', 'day to day', 'out', 'doubtful',
           'injured reserve', 'ir', 'suspension', 'suspended', 'probable?'}
# keep probable / active / not listed. Skip Q, DTD, Out, doubtful.

def inj_bad(status):
    s = (status or '').strip().lower()
    if s in ('', 'active', 'probable', 'not listed', 'none', 'healthy'):
        return False
    if 'questionable' in s or 'day-to-day' in s or 'day to day' in s or s == 'out' or 'doubtful' in s:
        return True
    if s in BAD_INJ or 'out' == s:
        return True
    return False

# ---- predictions for team / injury / (unused model for assists) ----
pred = {s: json.load(open(f'{R}/data/predictions/{s}_{D}.json')) for s in ('nba', 'nhl')}
pl = {s: {key(p['display']): p for p in d['players'].values()} for s, d in pred.items()}

# ---- assist Less 0.5 pool (only market that clears 75% no-vig without goals) ----
cands = []
for r in b['rows']:
    st = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
    if st < CUT:
        continue
    if not (r['over'] and r['under'] and r['over_price'] and r['under_price']):
        continue
    if r['league'] != 'nhl' or r['stat'] != 'assists' or float(r['line']) != 0.5:
        continue
    dn = novig(r['over_price'], r['under_price'], 'Less')
    if dn < 0.75:
        continue
    p = pl['nhl'].get(key(r['player']))
    status = inj.get(('nhl', key(r['player'])), '') or ((p or {}).get('injury_status') or '')
    pe = round(dn - 0.01, 4)  # Dabble-only haircut (no Kalshi NHL assists series today)
    a, o = amer(r['under_price']), amer(r['over_price'])
    tier = dp.leg_tier(a, o)
    cands.append(dict(
        league='nhl', game=r['game'], fixture_id=r['fixture_id'],
        start_utc=r['start_utc'], start_pt=st.astimezone(PT).strftime('%-I:%M %p PT'),
        player=r['player'], team=(p or {}).get('team'),
        stat='assists', line=0.5, side='Less',
        model_p=None, kalshi_mid_p=None, kalshi_ticker=None, kalshi_bid_ask=None,
        dabble_novig_p=round(dn, 4), p_est=pe, source='market-only (Dabble, -1pt haircut)',
        board_decimal=r['under_price'], opp_decimal=r['over_price'],
        two_sided=True, injury=status, injury_flag=inj_bad(status),
        market_id=r['market_id'],
        selection_id=r['under_selection_id'], price_id=r['under_price_id'],
        american=a, opp_american=o,
        mult_inferred=tier['multiplier'], mult_status=tier['status'],
        mult_band=tier.get('band'), mult_conf=tier.get('confidence'),
    ))

print(f'\nassist Less 0.5 cands >=75% dabble no-vig: {len(cands)}; injury-flagged {sum(c["injury_flag"] for c in cands)}')
cands = [c for c in cands if not c['injury_flag']]

# ---- NHL roster + last-6 participation (same gate as morning select16) ----
TEAMS = ['COL', 'MTL', 'DET', 'TBL', 'EDM', 'TOR', 'FLA', 'STL', 'MIN', 'BOS',
         'NJD', 'WSH', 'OTT', 'PIT', 'PHI', 'CBJ', 'BUF', 'DAL', 'SJS', 'UTA',
         'CGY', 'LAK', 'NYI', 'ANA']
roster = {}
for t in TEAMS:
    try:
        ro = get(f'https://api-web.nhle.com/v1/roster/{t}/current')
    except Exception as e:
        print('roster fail', t, e)
        time.sleep(0.4)
        continue
    for grp in ('forwards', 'defensemen', 'goalies'):
        for p in ro.get(grp, []):
            nm = p['firstName']['default'] + ' ' + p['lastName']['default']
            roster[key(nm)] = (t, p['id'], grp)
    time.sleep(0.08)

sched = {}
for t in TEAMS:
    try:
        sch = get(f'https://api-web.nhle.com/v1/club-schedule-season/{t}/20262027')['games']
        sched[t] = [g['id'] for g in sch if g['gameState'] in ('OFF', 'FINAL')]
    except Exception as e:
        print('sched fail', t, e)
        sched[t] = []
    time.sleep(0.08)

# map team abbrev from game name as fallback
TEAM_FROM_NAME = {
    'colorado avalanche': 'COL', 'montreal canadiens': 'MTL',
    'detroit red wings': 'DET', 'tampa bay lightning': 'TBL',
    'edmonton oilers': 'EDM', 'toronto maple leafs': 'TOR',
    'florida panthers': 'FLA', 'st. louis blues': 'STL', 'st louis blues': 'STL',
    'minnesota wild': 'MIN', 'boston bruins': 'BOS',
    'new jersey devils': 'NJD', 'washington capitals': 'WSH',
    'ottawa senators': 'OTT', 'pittsburgh penguins': 'PIT',
    'philadelphia flyers': 'PHI', 'columbus blue jackets': 'CBJ',
    'buffalo sabres': 'BUF', 'dallas stars': 'DAL',
    'san jose sharks': 'SJS', 'utah mammoth': 'UTA',
    'calgary flames': 'CGY', 'los angeles kings': 'LAK',
    'new york islanders': 'NYI', 'anaheim ducks': 'ANA',
}

nc = {}
for c in cands:
    n = c['player']
    if n in nc:
        continue
    ro = roster.get(key(n))
    if not ro:
        nc[n] = dict(roster_team=None, pred_team=c['team'])
        continue
    t, pid, grp = ro
    try:
        gl = get(f'https://api-web.nhle.com/v1/player/{pid}/game-log/20262027/2')['gameLog']
    except Exception:
        gl = []
    m = {g['gameId']: g for g in gl}
    last = sched.get(t, [])[-6:]
    rows = [(m[i]['toi'], m[i].get('assists', 0), m[i].get('goals', 0)) if i in m else ('DNP', None, None) for i in last]
    season_a = sum(g.get('assists', 0) for g in gl)
    season_g = sum(g.get('goals', 0) for g in gl)
    nc[n] = dict(roster_team=t, pred_team=c['team'], pos=grp, id=pid,
                 last6=[(toi, g) for toi, a, g in rows],
                 last6_full=rows, gp=len(gl), team_gp=len(sched.get(t, [])),
                 season_assists=season_a, season_goals=season_g,
                 season_points=season_a + season_g,
                 played_last=rows[-1][0] != 'DNP' if rows else False,
                 dnp_last6=sum(r[0] == 'DNP' for r in rows))
    time.sleep(0.08)

json.dump(nc, open(L + '/nhl_check.json', 'w'), indent=1)

def nhl_ok(c, v):
    if not v or not v.get('roster_team'):
        return False
    # roster team must be one of the two teams in the game
    parts = [x.strip().lower() for x in c['game'].replace(' at ', ' @ ').split(' @ ')]
    teams_in_game = {TEAM_FROM_NAME.get(x) for x in parts}
    if v['roster_team'] not in teams_in_game:
        return False
    l6 = v.get('last6') or []
    if len(l6) < 2 or l6[-1][0] == 'DNP' or l6[-2][0] == 'DNP' or v.get('dnp_last6', 99) > 1:
        return False
    try:
        toi = int(str(l6[-1][0]).split(':')[0])
    except Exception:
        toi = 0
    return v['gp'] >= 0.6 * v['team_gp'] or v['dnp_last6'] == 0 or toi >= 18

# fill team from roster
kept = []
dropped = []
for c in cands:
    v = nc.get(c['player'], {})
    c['team'] = v.get('roster_team') or c['team']
    c['pos'] = v.get('pos')
    c['gp'] = v.get('gp')
    c['team_gp'] = v.get('team_gp')
    c['season_assists'] = v.get('season_assists')
    c['season_points'] = v.get('season_points')
    c['a_per_gp'] = None if not v.get('gp') else round(v['season_assists'] / v['gp'], 3)
    c['last6'] = v.get('last6')
    c['participation'] = v
    if nhl_ok(c, v):
        kept.append(c)
    else:
        why = 'no roster' if not v.get('roster_team') else 'participation gate'
        dropped.append((c['player'], c['team'], why, v.get('gp'), v.get('dnp_last6'), v.get('last6')))
        print('DROP', c['player'], c['team'], why, 'gp', v.get('gp'), 'dnp', v.get('dnp_last6'), 'last', v.get('last6'))

print(f'kept {len(kept)} / {len(cands)} after participation')

# ---- role preference: deprioritize first-line offensive stars when a role option exists ----
STARS = {key(x) for x in (
    'Alex Ovechkin', 'Zach Hyman', 'Tyler Seguin', 'Sam Bennett', 'Gabriel Landeskog',
    'Pavel Buchnevich', 'Tyler Toffoli', 'Mikael Backlund', 'Jaden Schwartz',
    'Owen Tippett', 'Oliver Ekman-Larsson', 'Josh Norris', 'Ryan Strome',
    'Casey Mittelstadt', 'Jason Zucker', 'Kasperi Kapanen',
)}

def sort_key(c):
    # prefer higher p_est; among close prices prefer lower assist rate and defensemen
    star = 1 if key(c['player']) in STARS else 0
    dman = 0 if c.get('pos') == 'defensemen' else 1
    apg = c.get('a_per_gp') if c.get('a_per_gp') is not None else 9
    return (-c['p_est'], star, dman, apg, c['player'])

kept.sort(key=sort_key)
json.dump(kept, open(L + '/pool_assists75.json', 'w'), indent=1)

# pass 1: one leg per game (best by sort_key, skipping a star if a non-star exists within 3pt)
# pass 2: fill to 16, other team only
by_game = collections.defaultdict(list)
for c in kept:
    by_game[c['game']].append(c)

def pick_from_game(cands_game, used_players, used_team=None):
    opts = [c for c in cands_game if c['player'] not in used_players and (used_team is None or c['team'] != used_team)]
    if not opts:
        return None
    opts = sorted(opts, key=sort_key)
    best = opts[0]
    if key(best['player']) in STARS:
        alts = [c for c in opts if key(c['player']) not in STARS and best['p_est'] - c['p_est'] <= 0.03]
        if alts:
            return alts[0]
    return best

S = []
pc = set()
gc = collections.Counter()
# pass 1
for game, cs in sorted(by_game.items(), key=lambda kv: (kv[1][0]['start_utc'], kv[0])):
    pick = pick_from_game(cs, pc)
    if pick:
        S.append(pick)
        pc.add(pick['player'])
        gc[game] += 1

# pass 2: remaining slots, greedy across leftover options
while len(S) < 16:
    nxt = None
    for game, cs in sorted(by_game.items(), key=lambda kv: (kv[1][0]['start_utc'], kv[0])):
        if gc[game] >= 2:
            continue
        same = [s for s in S if s['game'] == game]
        used_team = same[0]['team'] if same else None
        pick = pick_from_game(cs, pc, used_team=used_team)
        if pick and (nxt is None or sort_key(pick) < sort_key(nxt)):
            nxt = pick
    if not nxt:
        break
    S.append(nxt)
    pc.add(nxt['player'])
    gc[nxt['game']] += 1

S.sort(key=lambda c: (c['start_utc'], c['game'], c['player']))
print('\n=== SELECTED', len(S), '===')
for c in S:
    print(f"{c['start_pt']:>11} {c['game'][:36]:36} {c['player'][:22]:22} {c['team']:3} {c.get('pos','')[:3]:3} "
          f"Less 0.5 assists  d{c['dabble_novig_p']:.3f} pe{c['p_est']:.3f}  A/GP {c.get('a_per_gp')}  "
          f"{c['american']}/{c['opp_american']} x{c['mult_inferred']} {c['mult_band']}")
jp = math.prod(c['p_est'] for c in S) if S else 0
jd = math.prod(c['dabble_novig_p'] for c in S) if S else 0
print(f'n={len(S)} joint p_est {jp:.5f} dabble-novig joint {jd:.5f}')

json.dump(S, open(L + '/sel16.json', 'w'), indent=1)

# ESPN scoreboard map
sb = {}
try:
    evs = get('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261114')['events']
    for e in evs:
        sb[e['id']] = e
except Exception as e:
    print('scoreboard fail', e)

def norm(s):
    return s.lower().replace('los angeles', 'la').replace(' at ', ' @ ')

legs = []
problems = []
for c in S:
    a, h = [norm(x).split()[-1] for x in norm(c['game']).split(' @ ')]
    ev = [e for e in sb.values() if a in norm(e['name']) and h in norm(e['name'])]
    if len(ev) != 1:
        problems.append((c['player'], 'event map', len(ev)))
        event_id = None
        espn_status = 'unmapped'
        espn_start = c['start_utc']
        start_pt = c['start_pt']
    else:
        e = ev[0]
        event_id = e['id']
        espn_status = e['status']['type']['name']
        espn_start = e['date']
        start_pt = datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(PT).strftime('%-I:%M %p PT')
        if espn_status != 'STATUS_SCHEDULED':
            problems.append((c['player'], 'status', espn_status))
    if c['injury_flag']:
        problems.append((c['player'], 'injury', c['injury']))
    legs.append(dict(
        player=c['player'], team=c['team'], league='nhl', market='PROP:player_assists',
        line=0.5, side='less', selection='under', game=c['game'], event_id=event_id,
        espn_status_at_delivery=espn_status, espn_start_utc=espn_start,
        start_utc=c['start_utc'], start_pt=start_pt,
        model_p=None, model_label='no model pmf for NHL assists (production has only SOG/points) -> market-only leg',
        market_p=c['dabble_novig_p'], kalshi_mid_p=None, kalshi_ticker=None, kalshi_bid_ask=None,
        dabble_novig_p=c['dabble_novig_p'],
        p_est=c['p_est'], p_est_rule='Dabble two-sided no-vig minus 1pt (no Kalshi NHL assists series today)',
        dabble_decimal_at_delivery=c['board_decimal'],
        dabble_american_at_delivery=[c['american'], c['opp_american']],
        dabble_board=dict(status='on',
                          detail=f"public reference: 0.5 Less assists @ {c['board_decimal']}; US app multiplier unverified",
                          fetched_at=board_at, fixture_id=c['fixture_id'], market_id=c['market_id'],
                          selection_id=c['selection_id'], price_id=c['price_id']),
        injury_at_delivery=c['injury'] or 'not on ESPN injury list',
        participation=dict(source='api-web.nhle.com game logs', roster_team=c['team'], pos=c.get('pos'),
                           gp=c.get('gp'), team_gp=c.get('team_gp'), last6=c.get('last6'),
                           season_assists=c.get('season_assists'), season_points=c.get('season_points'),
                           a_per_gp=c.get('a_per_gp')),
        second_in_game=sum(1 for l in legs if l['game'] == c['game']) > 0,
        market_only=True, app_multiplier='unverified (public API exposes no boost/shield)',
        inferred_multiplier=c['mult_inferred'], inferred_multiplier_status=c['mult_status'],
        inferred_band=c['mult_band'],
        probability_label='speculative_uncalibrated',
        role='defenseman' if c.get('pos') == 'defensemen' else 'forward',
    ))

print('problems', problems)
json.dump(dict(legs=legs, problems=problems, board_fetched_at=board_at, at=now.isoformat(),
               dropped=[{'player': d[0], 'team': d[1], 'why': d[2]} for d in dropped]),
          open(L + '/final.json', 'w'), indent=1)
print('wrote', L)
