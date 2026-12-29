#!/usr/bin/env python3
"""Score Nov 10 Kalshi legs for the 2-ticket follow-up (t967u/t968u)."""
import sys, json, math, re
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
sys.path.insert(0, '/workspace/master-betting')
from spec_helpers import canon, key, dt, ROOT
from spec_helpers import calibrate
from models.sport_priors.team_scores import score_samples, masses, calibrated_masses
from research.codex_nov5_best_mix.sources import PROP, GAME

PT = ZoneInfo('America/Los_Angeles')
_art_path = ROOT / 'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'
art = json.load(open(_art_path)) if _art_path.exists() else {}

cal = json.load(open(ROOT / 'data/iteration/cal_blend_v1.json'))
S = json.load(open('schedules.json'))
F = json.load(open('game_forecasts.json'))
mve = json.load(open('mve_collection.json'))
mve_events = set(mve.get('associated_event_tickers') or [])

# Fresh NBA file; NHL production file. Overlay live ESPN injuries below.
pred = {
    'nfl': json.load(open(ROOT / 'data/predictions/nfl_2026-11-25_v4_20261125T213752387406Z.json')),
    'nba': json.load(open(ROOT / 'data/predictions/nba_2026-11-25.json')),
    'nhl': json.load(open(ROOT / 'data/predictions/nhl_2026-11-25.json')),
}
players = {s: {key(p['display']): p for p in d['players'].values()} for s, d in pred.items()}

# ESPN injuries captured this run

def eff_status(i):
    """Nov 14: ESPN 'Day-To-Day' refined via today's comment (probable allowed; Q/D/O excluded)."""
    st=(i.get('status') or '')
    c=(i.get('shortComment') or '').lower()
    if st.lower()=='day-to-day' and 'sunday' in c:
        for w,o in (('doubtful','doubtful'),('questionable','questionable'),('ruled out','out'),('probable','probable'),(' out ','out')):
            if w in c: return o
    return st

inj_by_sport = {}
for sport in ('nfl','nba','nhl'):
    blob = json.load(open(f'espn_injuries_{sport}.json'))
    mp = {}
    for team in (blob['data'].get('injuries') or []):
        for inj in team.get('injuries') or []:
            name = (inj.get('athlete') or {}).get('displayName') or ''
            if name:
                mp[key(name)] = {
                    'name': name,
                    'team': team.get('displayName'),
                    'status': eff_status(inj),
                    'short': inj.get('shortComment') or '',
                    'date': inj.get('date'),
                }
    inj_by_sport[sport] = mp

OK_INJ = {'', 'not listed', 'active', 'probable'}
BAD_INJ = {'out', 'doubtful', 'day-to-day', 'day to day', 'questionable', 'injured reserve', 'ir', 'suspended'}


# Nov 14 rule: any leg on a team depending on a Q/Doubtful/DTD player's minutes is excluded.
FLAG_TEAMS=set()
for sport in ('nfl','nba','nhl'):
    for k,v in inj_by_sport[sport].items():
        st=v['status'].strip().lower()
        if st in OK_INJ or st in ('out','injured reserve','ir'): continue
        pl=players[sport].get(k)
        if not pl: continue
        if sport=='nba' and (pl.get('projected_minutes_adjusted') or 0)<18: continue
        FLAG_TEAMS.add((sport,canon(sport,pl['team'])))
FLAG_TEAMS_INFO=sorted(FLAG_TEAMS); json.dump(FLAG_TEAMS_INFO,open('flag_teams.json','w')); FLAG_TEAMS=set()  # Nov 15 FIX: only the Q/D/O player's own legs excluded, not his team
print('FLAG_TEAMS (info only, not applied)',FLAG_TEAMS_INFO)
# Named avoid-list from ALERTS / parent (props and dependent team totals)
NAMED_AVOID = set()

# Game-line exclusions: model does not ingest injuries.
# MIA@UTA: Markkanen OUT + George OUT. LAC team totals / LAC@PHX game lines:
# Ingram + Beal OUT. Team totals that depend on Q/DTD stars.
EXCLUDE_GAMES = set()
EXCLUDE_TEAM_TOTALS = set()
EXCLUDE_GAME_LINES = set()

M = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'markets_raw.json'))
now = datetime.now(timezone.utc)
sims = {}
rows = []
rej_counts = {}

def bump(r, reason):
    r['rej'].append(reason)
    rej_counts[reason] = rej_counts.get(reason, 0) + 1

for m in M:
    series = m['ticker'].split('-')[0]
    sport = next((s for s in ('nba', 'nhl', 'nfl') if series.startswith('KX' + s.upper())), None)
    if not sport:
        continue
    fx = m['event_ticker'].split('-')[1][7:]
    g = S.get(sport + '|' + fx)
    if not g or g['date'] != '2026-11-25':
        continue
    if g['state'] != 'pre' or dt(g['start_utc']) < now + timedelta(minutes=35) or g['start_pt'][11:16] < '15:30' or 'Miami' in g['game']:
        continue
    if m['event_ticker'] not in mve_events:
        continue  # cannot put this event in KXMVECROSSCATEGORY-R
    kind = GAME.get(series)
    prop = PROP.get(series)
    if not kind and not prop:
        continue
    line = m.get('floor_strike')
    ask = float(m.get('yes_ask_dollars') or 0)
    team = canon(sport, re.sub(r'\d+$', '', m['ticker'].split('-')[-1]))
    r = dict(
        ticker=m['ticker'], event=m['event_ticker'], series=series, sport=sport,
        event_id=g['event_id'], game=g['game'], start_utc=g['start_utc'], tip_pt=g['start_pt'],
        leg=m['title'], line=line, selection='yes', price=ask, ask_now=ask,
        ask_size=float(m.get('yes_ask_size_fp') or 0), status=m['status'],
        kind='GAME' if kind else 'PROP', market=kind or prop, certified=False,
        probability_status='SPECULATIVE model estimate; NOT certified', rej=[],
    )
    game_key = (sport, g['game'])
    if game_key in EXCLUDE_GAMES:
        bump(r, 'excluded_game')
        r['eligible'] = False
        rows.append(r)
        continue

    if prop:
        name = m['title'].split(':')[0].strip()
        pl = players[sport].get(key(name))
        if not pl or prop not in pl['markets']:
            continue
        pteam = canon(sport, pl['team'])
        if pteam not in (g['home'], g['away']):
            bump(r, 'team_mismatch')
        # NBA event ids match ESPN; NHL prediction ids are NHL-API — use team-in-game only.
        if sport == 'nba' and str(pl.get('event_id')) != str(g['event_id']):
            bump(r, 'game_mismatch')
        mm = pl['markets'][prop]
        pmf = mm.get('pmf')
        if sport == 'nfl' and mm.get('unconfirmed'):
            continue
        if pmf:
            raw = max(0., min(1., 1 - sum(pmf[:math.floor(line) + 1])))
        elif mm.get('quantiles'):
            qs = mm['quantiles']; n = len(qs)
            # P(X > line) via piecewise-linear CDF over percentile grid
            import bisect
            i = bisect.bisect_right(qs, line)
            if i == 0: cdf = 0.5/ (n+1)
            elif i >= n: cdf = 1 - 0.5/(n+1)
            else:
                lo, hi = qs[i-1], qs[i]; fr = (line-lo)/(hi-lo) if hi > lo else 0
                cdf = (i + fr) / (n + 1)
            raw = max(0., min(1., 1 - cdf))
        else:
            continue
        p = calibrate(raw, cal['platt']['over|' + sport])
        espn = inj_by_sport[sport].get(key(name))
        file_inj = pl.get('injury_status')
        live_inj = espn['status'] if espn else file_inj
        r.update(
            player=name, team=pteam, raw_p=raw, p=p,
            injury=live_inj, injury_file=file_inj,
            cold_start=pl.get('cold_start'),
            proj_min=pl.get('projected_minutes_adjusted'),
            probability_source=(
                'production ' + pred[sport]['model_version']
                + ' exact pmf + cal_blend_v1 Platt; no price input'
                + ('; fresh nba file' if sport == 'nba' else '')
            ),
        )
        if sport == 'nhl':
            r['nhl_gate_note'] = (
                'NHL id format differs (NHL API vs ESPN) -> team-in-game check used; '
                'NBA minutes gate n/a for NHL (no TOI field) -> ESPN NHL injury-list check'
            )
        st = str(live_inj or 'Not listed').strip().lower()
        if st not in OK_INJ:
            bump(r, 'injury')
        if (sport,pteam) in FLAG_TEAMS:
            bump(r, 'injury')
        if key(name) in NAMED_AVOID:
            bump(r, 'named_avoid')
        if sport == 'nba' and (pl.get('cold_start') or (pl.get('projected_minutes_adjusted') or 0) < 25):
            bump(r, 'minutes')
    else:
        if (sport,g['home']) in FLAG_TEAMS or (sport,g['away']) in FLAG_TEAMS:
            bump(r, 'injury')
        mk = sport + ':' + g['event_id']
        if mk not in F:
            continue
        if mk not in sims:
            sims[mk] = score_samples([F[mk]['home_mean'], F[mk]['away_mean']], art[sport])
        if kind == 'TOTAL':
            r['team'] = g['game']
            r['player'] = 'Game total'
        else:
            if team not in (g['home'], g['away']):
                bump(r, 'unknown_team')
                r['eligible'] = False
                rows.append(r)
                continue
            side = 'home' if team == g['home'] else 'away'
            r['team'] = team
            r['player'] = team
        kw = dict(selection='over' if kind in ('TOTAL', 'TEAM_TOTAL') else side)
        if kind == 'TEAM_TOTAL':
            kw['team'] = side
            r['player'] = team + ' team total'
        raw = masses(sims[mk], kind, -float(line) if kind == 'SPREAD' else float(line or 0), **kw)
        mp = calibrated_masses(raw, art[sport]['calibrators'][kind])
        p = min(raw['win'], mp['win'])
        r.update(
            raw_p=raw['win'], p=p,
            probability_source='joint-team-scores-recovery-v1 exact YES; min(raw, historical CDF); no price input',
            forecast=F[mk],
        )
        if raw['push'] > 0:
            bump(r, 'push')
        if game_key in EXCLUDE_GAME_LINES and kind in ('TOTAL', 'SPREAD', 'ML'):
            bump(r, 'stale_game_line')
        if kind == 'TEAM_TOTAL' and (sport, team) in EXCLUDE_TEAM_TOTALS:
            bump(r, 'stale_team_total')

    r['edge'] = r.get('p', 0) - ask
    if m['status'] != 'active':
        bump(r, 'inactive')
    if not (0.55 <= ask <= 0.97):
        bump(r, 'ask_range')
    if r.get('p') is None or r['p'] < 0.60:
        bump(r, 'p<.60')
    if r.get('p') is not None and ask > r['p']:
        bump(r, 'ask>p')
    if r.get('edge', 0) > 0.25:
        bump(r, 'gap>25pp')  # today's grading: large model-market gaps looked like model error
    if r['ask_size'] < 1:
        bump(r, 'size')
    r['eligible'] = not r['rej']
    rows.append(r)

json.dump(rows, open('scored.json', 'w'), indent=1)
E = [r for r in rows if r['eligible']]
print('scored', len(rows), 'eligible', len(E))
print('rejection counts', json.dumps(rej_counts, sort_keys=True))
print('eligible by game:')
from collections import Counter
print(Counter(r['game'] for r in E))
print('eligible by kind', Counter(r['kind'] for r in E))
for r in sorted(E, key=lambda r: (r['tip_pt'], r['game'], -r['p'])):
    print(r['game'], r['tip_pt'][11:16], r['leg'][:60], r['price'], round(r['p'], 3), round(r['edge'], 3), r['kind'], r['market'])
