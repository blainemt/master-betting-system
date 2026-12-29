#!/usr/bin/env python3
"""Build three Nov 21 real Kalshi combo tickets (50-100x target, fair fallback)."""
import gzip, json, math, os, sys, time, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, '/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key as namekey

PT = ZoneInfo('America/Los_Angeles')
D = Path(__file__).resolve().parent
ROOT = Path('/workspace/master-betting')
DATE = '2026-11-21'
exec(open('/tmp/kq.py').read().split('import sys')[0])

OK_INJ = {'', 'not listed', 'active', 'probable'}
BAD_INJ = {'out', 'doubtful', 'questionable', 'injured reserve', 'suspended', 'day-to-day', 'injured'}
ABBR_ALIASES = {
    'nba': {
        'NY': {'NY', 'NYK'}, 'SA': {'SA', 'SAS'}, 'NO': {'NO', 'NOP', 'NOLA'},
        'NYK': {'NY', 'NYK'}, 'SAS': {'SA', 'SAS'}, 'NOP': {'NO', 'NOP', 'NOLA'},
    },
    'nhl': {
        'LA': {'LA', 'LAK'}, 'LAK': {'LA', 'LAK'},
        'NJ': {'NJ', 'NJD'}, 'NJD': {'NJ', 'NJD'},
        'SJ': {'SJ', 'SJS'}, 'SJS': {'SJ', 'SJS'},
    },
}
FULL = {
    'CHI@CGY': ('Chicago Blackhawks', 'Calgary Flames'),
    'BUF@FLA': ('Buffalo Sabres', 'Florida Panthers'),
    'PIT@NSH': ('Pittsburgh Penguins', 'Nashville Predators'),
    'WSH@BOS': ('Washington Capitals', 'Boston Bruins'),
    'CBJ@TOR': ('Columbus Blue Jackets', 'Toronto Maple Leafs'),
    'PHI@MTL': ('Philadelphia Flyers', 'Montreal Canadiens'),
    'LA@OTT': ('Los Angeles Kings', 'Ottawa Senators'),
    'NYI@DET': ('New York Islanders', 'Detroit Red Wings'),
    'NJ@STL': ('New Jersey Devils', 'St. Louis Blues'),
    'VGK@WPG': ('Vegas Golden Knights', 'Winnipeg Jets'),
    'ANA@UTA': ('Anaheim Ducks', 'Utah Mammoth'),
    'MIN@VAN': ('Minnesota Wild', 'Vancouver Canucks'),
    'SEA@SJ': ('Seattle Kraken', 'San Jose Sharks'),
    'POR@NY': ('Portland Trail Blazers', 'New York Knicks'),
    'LAC@DAL': ('LA Clippers', 'Dallas Mavericks'),
    'MEM@MIN': ('Memphis Grizzlies', 'Minnesota Timberwolves'),
    'NO@SA': ('New Orleans Pelicans', 'San Antonio Spurs'),
    'BOS@SAC': ('Boston Celtics', 'Sacramento Kings'),
}
STAT = {
    'PROP:player_points': 'points',
    'PROP:player_rebounds': 'rebounds',
    'PROP:player_assists': 'assists',
    'PROP:player_threes': 'threes',
    'PROP:player_points_rebounds_assists': 'PRA',
}

def P(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def eff_status(i):
    st = (i.get('status') or '')
    c = (i.get('shortComment') or i.get('longComment') or '').lower()
    low = st.lower()
    if low in {'day-to-day', 'day to day', 'gtd'}:
        for w, o in (('ruled out', 'out'), ('doubtful', 'doubtful'), ('questionable', 'questionable'),
                     ('probable', 'probable'), (' out ', 'out')):
            if w in c:
                return o
    return st

def fetch_inj(sport):
    path = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}[sport]
    url = f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    (D / f'espn_injuries_{sport}.json').write_text(json.dumps(data))
    (D / f'espn_injuries_{sport}_base.json').write_text(json.dumps({'data': data, 'fetched_at_pt': datetime.now(PT).isoformat()}))
    mp = {}
    for t in data.get('injuries') or []:
        for i in t.get('injuries') or []:
            n = (i.get('athlete') or {}).get('displayName') or ''
            if n:
                mp[namekey(n)] = dict(name=n, team=t.get('displayName'), status=eff_status(i), raw=i.get('status') or '')
    return mp

def nhl_name(p):
    def part(x):
        if isinstance(x, dict):
            return x.get('default') or next(iter(x.values()), '')
        return x or ''
    return (part(p.get('firstName')) + ' ' + part(p.get('lastName'))).strip()

def load_rosters():
    """player key -> list of {league, abbr, team, source}"""
    out = defaultdict(list)
    nba_dir = ROOT / f'data/raw/nba_v2/rosters/{DATE}'
    for f in nba_dir.glob('*.json'):
        d = json.load(open(f))
        t = d.get('team') or {}
        abbr = t.get('abbreviation') or ''
        name = t.get('displayName') or ''
        for a in d.get('athletes') or []:
            n = a.get('displayName') or a.get('fullName') or ''
            if n:
                out[namekey(n)].append(dict(league='nba', abbr=abbr, team=name, src=str(f)))
    nhl_dir = ROOT / 'data/raw/nhl_v2/rosters'
    # latest dated today per team
    latest = {}
    for f in nhl_dir.glob('*_2026_2026-11-21.json'):
        team = f.name.split('_')[0]
        latest[team] = f
    for abbr, f in latest.items():
        d = json.load(open(f))
        for grp in ('forwards', 'defensemen', 'goalies'):
            for a in d.get(grp) or []:
                n = nhl_name(a)
                if n:
                    out[namekey(n)].append(dict(league='nhl', abbr=abbr, team=abbr, src=str(f), pos=a.get('positionCode')))
    return out

def team_set(league, abbr):
    aliases = ABBR_ALIASES.get(league, {})
    return set(aliases.get(abbr, {abbr})) | {abbr}

def on_game_roster(rosters, player, league, home_abbr, away_abbr):
    allowed = team_set(league, home_abbr) | team_set(league, away_abbr)
    hits = [r for r in rosters.get(namekey(player), []) if r['league'] == league and r['abbr'] in allowed]
    # NHL files use LAK/NJD/SJS while events may use LA/NJ/SJ
    if not hits:
        hits = [r for r in rosters.get(namekey(player), []) if r['league'] == league and r['abbr'] in (
            allowed | {a for a in ('LAK','NJD','SJS','LA','NJ','SJ') if a in allowed or any(a in team_set(league, x) for x in (home_abbr, away_abbr))}
        )]
    return hits

def live_markets(tickers):
    M = {}
    tickers = sorted(set(t for t in tickers if t))
    for i in range(0, len(tickers), 100):
        chunk = tickers[i:i+100]
        s, j = req('GET', '/trade-api/v2/markets?tickers=' + ','.join(chunk) + '&limit=100')
        if s != 200:
            P('markets fail', s, str(j)[:200])
            continue
        for m in j.get('markets') or []:
            M[m['ticker']] = m
        time.sleep(0.15)
    return M

def side_quotes(m, side):
    ya = float(m.get('yes_ask_dollars') or 0)
    yb = float(m.get('yes_bid_dollars') or 0)
    if side == 'no':
        a = round(1 - yb, 4) if yb > 0 else 0
        b = round(1 - ya, 4) if ya > 0 else 0
    else:
        a, b = ya, yb
    return a, b

def is_threes(r):
    return r.get('market') == 'PROP:player_threes'

def is_plus1_threes(r):
    return is_threes(r) and r.get('side') == 'yes' and float(r.get('line') or -1) == 0.5

def leg_label(r):
    stat = STAT.get(r['market'], r['market'].split(':')[-1])
    if r['side'] == 'yes':
        floor = int(float(r['line']) + 0.5) if r.get('line') is not None else r.get('threshold')
        return f"{r['player']}: {floor}+ {stat}"
    return f"{r['player']}: Less {r['line']} {stat}"

def quality(c):
    mk = c['market']
    threes = 2 if is_threes(c) else 0
    # prefer yes floors on pts/reb/ast; then other yes; then no pts/reb/ast; threes last
    if c['side'] == 'yes' and mk in ('PROP:player_rebounds', 'PROP:player_points', 'PROP:player_assists', 'PROP:player_points_rebounds_assists'):
        family = 0
    elif c['side'] == 'yes':
        family = 1
    elif not is_threes(c):
        family = 2
    else:
        family = 3
    blow = 1 if c.get('blowout_high') else 0
    mins = c.get('projected_minutes')
    if c['league'] == 'nba':
        minpen = 0 if (mins or 0) >= 24 else (1 if (mins or 0) >= 18 else 2)
    else:
        minpen = 0
    # prefer model at/above market, then closer
    ratio = math.log(max(c['p'], 1e-6)) / math.log(max(c['ask'], 1e-6))
    return (family, threes, blow, minpen, ratio, c['ask'])

def main():
    P('loading frozen candidates')
    with gzip.open(ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-21/candidates.json.gz', 'rt') as f:
        raw = json.load(f)
    events = {e['game']: e for e in raw['events_unstarted']}
    rows = raw['candidates_included']
    P('candidates', len(rows), 'games', len(events))

    P('fetching ESPN injuries')
    inj = {s: fetch_inj(s) for s in ('nba', 'nhl')}
    P('inj nba', len(inj['nba']), 'nhl', len(inj['nhl']))

    P('loading rosters')
    rosters = load_rosters()
    P('roster player keys', len(rosters))

    tickers = [r['ticker'] for r in rows if (r.get('model_p') or 0) >= 0.74]
    P('fetching live markets', len(set(tickers)))
    M = live_markets(tickers)
    json.dump(M, open(D / 'live_markets.json', 'w'))
    P('live markets', len(M))

    now = datetime.now(timezone.utc)
    cands = []
    dropped = defaultdict(int)
    roster_miss = []
    roster_ok_notes = []
    for r in rows:
        m = M.get(r['ticker'])
        if not m:
            dropped['no_live'] += 1
            continue
        if m.get('status') != 'active':
            dropped['inactive'] += 1
            continue
        start = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
        mins_to = (start - now).total_seconds() / 60
        if mins_to < float(os.environ.get('MINSTART','10')):
            dropped['too_close'] += 1
            continue
        ask, bid = side_quotes(m, r['side'])
        p = float(r['model_p'] or 0)
        if ask < 0.75 or ask > 0.97 or p < 0.75:
            dropped['band'] += 1
            continue
        if (p - ask) >= 0.08:
            dropped['gap_model_above'] += 1
            continue
        if is_threes(r) and (ask - p) >= 0.05:
            dropped['threes_model_below'] += 1
            continue
        if ask - bid > 0.06 and bid > 0:
            dropped['wide_spread'] += 1
            continue
        st = (inj[r['league']].get(namekey(r['player']), {}).get('status') or r.get('injury_status') or '')
        if st.lower() not in OK_INJ:
            dropped['injury'] += 1
            continue
        hits = on_game_roster(rosters, r['player'], r['league'], r['home_abbr'], r['away_abbr'])
        if not hits:
            dropped['roster_miss'] += 1
            roster_miss.append((r['league'], r['game'], r['player'], r['home_abbr'], r['away_abbr']))
            continue
        away, home = FULL[r['game']]
        game_full = f'{away} @ {home}'
        cands.append(dict(
            ticker=r['ticker'], event=r['kalshi_event'] or m.get('event_ticker'),
            sport=r['league'], league=r['league'], game=game_full, game_short=r['game'],
            start_utc=start.isoformat(), tip_pt=r['start_pt'],
            leg=leg_label(r), side=r['side'], price=ask, ask=ask, bid=bid,
            p=p, raw_p=p, kind='PROP', player=r['player'], market=r['market'],
            line=r['line'], blowout_high=r.get('blowout_high'),
            projected_minutes=r.get('projected_minutes'), pregame_starter=r.get('pregame_starter'),
            inj=st, status='active', event_id=r['event_id'],
            home_abbr=r['home_abbr'], away_abbr=r['away_abbr'],
            gap=p-ask, yes_ask=float(m.get('yes_ask_dollars') or 0),
            yes_bid=float(m.get('yes_bid_dollars') or 0),
            mins_to_start=mins_to, roster_team=hits[0]['abbr'],
        ))

    json.dump(cands, open(D / 'cands.json', 'w'), default=str)
    json.dump({'dropped': dict(dropped), 'roster_miss_unique': sorted(set(roster_miss))}, open(D / 'build_audit.json', 'w'), default=str)
    P('eligible', len(cands), 'drop', dict(dropped), 'unique roster misses', len(set(roster_miss)))
    for item in sorted(set(roster_miss))[:30]:
        P('  roster miss', item)

    if os.environ.get('BUILD_ONLY')=='1':
        P('build only done'); return
    by = defaultdict(list)
    for c in cands:
        by[c['game_short']].append(c)
    games = sorted(by, key=lambda g: next(x['start_utc'] for x in by[g]))
    wealth = {}
    P('eligible by game:')
    for g in games:
        legs = by[g]
        best = {}
        for c in legs:
            if c['player'] not in best or c['ask'] < best[c['player']]['ask']:
                best[c['player']] = c
        prod = math.prod(c['ask'] for c in best.values()) if best else 1
        wealth[g] = -math.log(prod) if prod < 1 else 0
        start = legs[0]['tip_pt'][11:16]
        P(f"  {start} {legs[0]['sport']} {g:10} n={len(legs):3} ply={len(best):2} maxpost={1/prod if prod else 0:6.1f}x wealth={wealth[g]:.2f}")

    if 'CHI@CGY' not in by:
        P('WARNING CHI@CGY has no eligible legs; T1 will not include it')
        fixed = []
    else:
        fixed = ['CHI@CGY']
    rest = [g for g in games if g not in fixed]
    # partition into 3 groups ~equal wealth, T1 includes CHI@CGY, sizes as even as possible
    n = len(games)
    # target sizes
    t1n = n // 3
    t2n = n // 3
    t3n = n - t1n - t2n
    # T1 already has len(fixed)
    need1 = t1n - len(fixed)
    if need1 < 0:
        need1 = 0
        t1n = len(fixed)
        remn = n - t1n
        t2n = remn // 2
        t3n = remn - t2n

    bestp = None
    # If small enough, brute; else greedy
    from itertools import combinations
    if need1 >= 0 and math.comb(len(rest), need1) * math.comb(len(rest) - need1, t2n) <= 2_000_000:
        for a in combinations(rest, need1):
            t1 = tuple(fixed + list(a))
            leftover = [g for g in rest if g not in a]
            for b in combinations(leftover, t2n):
                t2 = b
                t3 = tuple(g for g in leftover if g not in b)
                vals = [sum(wealth[g] for g in grp) for grp in (t1, t2, t3)]
                sc = (min(vals), -sum((v - sum(vals)/3)**2 for v in vals))
                if bestp is None or sc > bestp[0]:
                    bestp = (sc, t1, t2, t3, [round(math.exp(v), 1) for v in vals])
    else:
        # greedy: sort rest by start then wealth, deal to poorest group with room
        order = sorted(rest, key=lambda g: -wealth[g])
        groups = [list(fixed), [], []]
        caps = [t1n, t2n, t3n]
        for g in order:
            idx = min((i for i in range(3) if len(groups[i]) < caps[i]), key=lambda i: sum(wealth[x] for x in groups[i]))
            groups[idx].append(g)
        t1, t2, t3 = map(tuple, groups)
        vals = [sum(wealth[g] for g in grp) for grp in (t1, t2, t3)]
        bestp = ((min(vals), 0), t1, t2, t3, [round(math.exp(v), 1) for v in vals])

    groups = {'T1': list(bestp[1]), 'T2': list(bestp[2]), 'T3': list(bestp[3])}
    P('partition', groups, 'capacity_if_all_best', bestp[4])

    TARGET_POSTED = 95.0
    MAX_POSTED = 130.0
    chosen = {}
    for tag, gs in groups.items():
        el = [c for g in gs for c in by[g]]
        el.sort(key=quality)
        picked, players, post, pj = [], set(), 1.0, 1.0
        for c in el:
            if c['player'] in players:
                continue
            new_post = post / c['ask']
            if picked and new_post > MAX_POSTED and post >= TARGET_POSTED:
                break
            picked.append(c)
            players.add(c['player'])
            post = new_post
            pj *= c['p']
            if post >= TARGET_POSTED:
                # keep going only if still below target; stop once reached
                break
        # if under 50x posted, take more if available (fallback richness)
        if post < 50:
            for c in el:
                if c['player'] in players:
                    continue
                picked.append(c); players.add(c['player'])
                post /= c['ask']; pj *= c['p']
                if post >= 50:
                    break
        mkt = 1/post
        P(f"{tag} games={gs} legs={len(picked)} posted={post:.1f}x mkt_joint={mkt:.4%} model_joint={pj:.4%}")
        for c in picked:
            P(f"   {c['tip_pt'][11:16]} {c['game_short']:10} {c['leg']:<40} side={c['side']:3} ask={c['ask']:.2f} model={c['p']:.3f} gap={c['gap']:+.3f} min={c.get('projected_minutes')}")
        chosen[tag] = picked
        # write placement legs
        legs = []
        for c in picked:
            legs.append(dict(
                ticker=c['ticker'], event=c['event'], sport=c['sport'], game=c['game'],
                start_utc=c['start_utc'], tip_pt=c['tip_pt'], leg=c['leg'], side=c['side'],
                price=c['ask'], ask_now=c['ask'], p=c['p'], raw_p=c['raw_p'], kind='PROP',
                player=c['player'], market=c['market'], line=c['line'], blowout_high=c.get('blowout_high'),
                game_short=c['game_short'], projected_minutes=c.get('projected_minutes'),
            ))
        json.dump(legs, open(D / f'legs_{tag}.json', 'w'), indent=2, default=str)

    json.dump({k: [{kk: vv for kk, vv in c.items()} for c in v] for k, v in chosen.items()},
              open(D / 'chosen.json', 'w'), indent=2, default=str)
    json.dump(dict(groups=groups, capacity=bestp[4], target_posted=TARGET_POSTED,
                   built_at_pt=datetime.now(PT).isoformat(),
                   n_eligible=len(cands), dropped=dict(dropped)),
              open(D / 'partition.json', 'w'), indent=2, default=str)
    P('done')

if __name__ == '__main__':
    main()
