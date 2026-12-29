#!/usr/bin/env python3
"""Read-only Nov 3 Dabble research. Writes only this run and one new manifest.

No service imports, operational DB writes, grading-history writes, or betting.
The public capture reuses feeds.dabble_board's GET/parser; CFB mappings are
extended in this process only. Saved forecasts/artifacts are never refitted.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bs4 import BeautifulSoup
from feeds import dabble_board as db
from engine.cal_blend import cal_prob
from models.sport_priors.core import masses
import dabble_payouts as payouts

OUT = Path(__file__).resolve().parent
PRIOR = ROOT / 'research/codex_allsports_2026-11-02'
PT = ZoneInfo('America/Los_Angeles')
DAY = '2026-11-03'
SLIP = ROOT / f'research/dabble_tracking/slips/{DAY}_dabble.json'
ALIAS = {'NJD': 'NJ', 'TBL': 'TB', 'M-OH': 'MOH'}
ARTIFACTS = [
    'data/predictions/nhl_2026-11-03.json',
    'data/iteration/cal_blend_v1.json',
    'research/codex_allsports_2026-11-02/nhl_artifacts.json',
    'research/codex_allsports_2026-11-02/cfb_artifacts.json',
    'research/codex_allsports_2026-11-02/candidates_nhl_2026-11-03.json.gz',
    'research/codex_allsports_2026-11-02/candidates_cfb_2026-11-03.json.gz',
    'data/real_bets/dabble_ledger.csv',
    'data/real_bets/dabble_slips_summary.json',
]



def registry_review(rows, now=None):
    from research.calibration_registry.adapters import review
    return review([dict(r, venue='Dabble') for r in rows], 'dabble_manifest', now)

def read(path):
    path = Path(path)
    return json.loads(gzip.open(path, 'rt').read() if path.suffix == '.gz' else path.read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def instant(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def american(decimal):
    return 100 * (decimal - 1) if decimal >= 2 else -100 / (decimal - 1)


def capture():
    now = datetime.now(timezone.utc)
    dest = OUT / ('capture_' + now.strftime('%Y%m%dT%H%M%SZ'))
    dest.mkdir(exist_ok=False)
    receipts = []

    def get(name, url):
        stamp = datetime.now(timezone.utc).isoformat()
        obj = db._get(url)
        save(dest / name, obj)
        receipts.append(dict(url=url, method='GET', fetched_at=stamp,
                             sha256=hashlib.sha256((dest / name).read_bytes()).hexdigest()))
        return obj

    comps = get('competitions.json', db.API + '/competitions/active')['data']['activeCompetitions']
    # Runtime extension only: the repository capture has no CFB competition code
    # and omits these full-game types. Preserve its availability/DFS checks.
    db.TYPES.update({'anytime-touchdown': 'anytime_td', 'rushing-touchdowns': 'rush_tds',
                     'receiving-touchdowns': 'rec_tds', 'passing-completions': 'pass_completions'})
    rows = []
    for sport, codes in [('nhl', {'NHL'}), ('cfb', {'CFB'})]:
        found = [c for c in comps if str(c.get('code', '')).upper() in codes]
        assert len(found) == 1, (sport, found)
        obj = get(f'{sport}.json', f"{db.API}/frontend-api/competitions/{found[0]['id']}/sport-fixtures")
        rows.extend(db.parse_fixtures(sport, obj))
    board = dict(fetched_at=now.isoformat(), capture_completed_at=datetime.now(timezone.utc).isoformat(),
                 source='api.dabble.com public no-login; existing repository GET/parser',
                 leagues=['nhl', 'cfb'], errors={}, rows=rows)
    save(dest / 'board.json', board)
    for sport, route in [('nhl', 'hockey/nhl'), ('cfb', 'football/college-football')]:
        get(f'espn_{sport}.json', f'https://site.api.espn.com/apis/site/v2/sports/{route}/scoreboard?dates=20261103&limit=1000' + ('&groups=80' if sport == 'cfb' else ''))
    save(dest / 'receipts.json', receipts)
    return dest


def schedule(snapshot):
    games = []
    for sport in ['nhl', 'cfb']:
        for e in read(snapshot / f'espn_{sport}.json')['events']:
            c = e['competitions'][0]
            teams = {t['homeAway']: t['team'] for t in c['competitors']}
            away, home = [ALIAS.get(teams[side]['abbreviation'], teams[side]['abbreviation']) for side in ['away', 'home']]
            if sport == 'cfb' and (away, home) not in [('OHIO', 'AKR'), ('BUFF', 'MOH')]:
                continue
            start = instant(c['date'])
            if start.astimezone(PT).date().isoformat() != DAY:
                continue
            assert e['status']['type']['state'] == 'pre'
            games.append(dict(league=sport, event_id=str(e['id']), game=away + ' @ ' + home,
                              away=away, home=home, away_id=teams['away']['id'], home_id=teams['home']['id'],
                              away_name=teams['away']['displayName'], home_name=teams['home']['displayName'],
                              start_utc=start.isoformat(), start_pt=start.astimezone(PT).strftime('%-I:%M %p PT')))
    assert Counter(g['league'] for g in games) == {'nhl': 11, 'cfb': 2}
    return sorted(games, key=lambda g: (g['start_utc'], g['game']))


def lineups():
    soup = BeautifulSoup((OUT / 'rotowire_lineups.html').read_text(), 'html.parser')
    goalies, injuries, pp = {}, set(), {}
    for game in soup.select('.lineup.is-nhl'):
        for side in ['visit', 'home']:
            team = game.select_one(f'.lineup__team.is-{side} .lineup__abbr')
            roster = game.select_one(f'.lineup__list.is-{side}')
            if not team or not roster:
                continue
            team = ALIAS.get(team.get_text(strip=True), team.get_text(strip=True))
            box = roster.select_one('.lineup__player-highlight')
            if box:
                name = box.select_one('.lineup__player-highlight-name').get_text(' ', strip=True)
                goalies[team] = dict(player=name, confirmed=bool(box.select_one('.is-confirmed')))
            section = None
            for li in roster.find_all('li', recursive=False):
                if 'lineup__title' in li.get('class', []):
                    section = li.get_text(' ', strip=True)
                for a in li.find_all('a', title=True):
                    key = db.norm(a['title'])
                    if section and section.startswith('POWER PLAY'):
                        pp[(team, key)] = section
                    elif section and 'INJUR' in section:
                        injuries.add((team, key))
    return goalies, injuries, pp


def distributions(ps):
    dist = [1.]
    for p in ps:
        nxt = [0.] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nxt[k] += v * (1 - p)
            nxt[k + 1] += v * p
        dist = nxt
    return dist


def build(snapshot):
    snapshot = snapshot.resolve()
    now = datetime.now(timezone.utc)
    board = read(snapshot / 'board.json')
    assert timedelta(0) <= now - instant(board['fetched_at']) <= timedelta(minutes=10)
    games = schedule(snapshot)
    goalies, injuries, pp = lineups()
    prod = read(ROOT / ARTIFACTS[0])
    assert instant(prod['generated']) < now
    production = {db.norm(v['display']): v for v in prod['players'].values()}
    priors, artifacts = {}, {}
    for sport in ['nhl', 'cfb']:
        priors[sport] = {(db.norm(r['name']), r['market']): r for r in read(PRIOR / f'candidates_{sport}_{DAY}.json.gz')['candidates']}
        artifacts[sport] = read(PRIOR / f'{sport}_artifacts.json')
    # Past outcomes only. Do not fit or deploy another model.
    history = list(csv.DictReader((ROOT / 'data/real_bets/dabble_ledger.csv').open()))
    for r in history:
        r['stat'] = r.get('stat') or r.get('market')
        r['side'] = r['side'].capitalize()
        r['result'] = {'win': 'hit', 'loss': 'miss'}.get(r['result'], r['result'])
    unique = {}
    for r in history:
        if '2026-10-25' <= r['date'] < DAY and r['result'] in ['hit', 'miss']:
            unique[(r['date'], r['player'], r['stat'], r['line'], r['side'])] = r
    hist = [r for r in unique.values() if r['league'] == 'nhl' and r['stat'] == 'points' and r['side'] == 'Less']
    # The user's request freezes this prior at 12/20. Another process may upgrade
    # the operational ledger during this run; it must not silently move the prior.
    target = 12 / 20
    recent = defaultdict(list)
    for line in gzip.open(PRIOR / 'cfb_features.jsonl.gz', 'rt'):
        r = json.loads(line)
        if '2026-08-01' <= r['date'] < DAY:
            recent[(db.norm(r['name']), r['market'])].append((r['date'], r['y']))

    candidates, unsupported = [], []
    for row in board['rows']:
        if instant(row['start_utc']).astimezone(PT).date().isoformat() != DAY:
            continue
        matches = [g for g in games if g['league'] == row['league'] and
                   abs((instant(g['start_utc']) - instant(row['start_utc'])).total_seconds()) < 60 and
                   g['away_name'].lower() in row['game'].lower() and g['home_name'].lower() in row['game'].lower()]
        if len(matches) != 1:
            unsupported.append(dict(player=row['player'], stat=row['stat'], game=row['game'], reason='event binding failed'))
            continue
        game = matches[0]
        sport, market = row['league'], 'player_' + row['stat']
        player = production.get(row['key']) if sport == 'nhl' else None
        pr = priors[sport].get((row['key'], market))
        model = player and player['markets'].get(market)
        if not model and (not pr or market not in artifacts[sport]):
            unsupported.append(dict(player=row['player'], stat=row['stat'], game=game['game'], reason='no supported saved model'))
            continue
        team = player['team'] if model else pr['team']
        team = ALIAS.get(team, team)
        if sport == 'cfb':
            team = next((game[side] for side in ['away', 'home'] if str(game[side + '_id']) == str(team)), None)
        for side in ['over', 'under']:
            if not row[side]:
                continue
            c = dict(player=row['player'], team=team, league=sport, market=row['stat'], line=row['line'],
                     side='more' if side == 'over' else 'less', game=game['game'], event_id=game['event_id'],
                     start_utc=game['start_utc'], start_pt=game['start_pt'], dabble_fixture_id=row['fixture_id'],
                     dabble_market_id=row['market_id'], board_captured_at=board['fetched_at'], tap=None, exclusions=[])
            if model:
                raw = (1 - sum(model['pmf'][:math.floor(row['line']) + 1])) if side == 'over' else sum(model['pmf'][:math.ceil(row['line'])])
                cal = cal_prob(raw, None, side, sport)
                anchor = target if row['stat'] == 'points' and side == 'under' else .5
                p = min(raw, .5 * cal + .5 * anchor)
                c.update(model_source=ARTIFACTS[0], model_version=prod['model_version'], model_mean=model['mean'],
                         features_asof=model['features_asof'], calibration='saved model-only Platt, then 50% shrink to ' + str(anchor),
                         raw_model_p=raw, saved_calibrated_p=cal)
            else:
                art = artifacts[sport][market]
                assert art['calibration_cutoff'] < DAY and art['training_cutoff'] < DAY
                ms = list(map(float, masses(pr['mean'], row['line'], art)))
                rs = list(map(float, masses(pr['mean'], row['line'], art, calibrated=False)))
                cal, raw = ms[0 if side == 'over' else 1], rs[0 if side == 'over' else 1]
                p = min(cal, .5 + .5 * (cal - .5))
                c.update(model_source=f'research/codex_allsports_2026-11-02/{sport}_artifacts.json',
                         model_version='sport-priors-v1 (research coverage, not promoted)', model_mean=pr['mean'],
                         features_asof=pr['features_asof'], n_current=pr['n_current'], n_career=pr['n_career'],
                         projected_exposure=pr['projected_exposure'], calibration='saved 2024 CDF calibration, then 50% shrink to 0.5',
                         raw_model_p=raw, saved_calibrated_p=cal, push_p=ms[2])
            c['model_p'] = p
            if team not in [game['away'], game['home']]:
                c['exclusions'].append('team mismatch')
            other = 'over' if side == 'under' else 'under'
            price, opposite = row[side + '_price'], row[other + '_price']
            nv = (1 / price) / (1 / price + 1 / opposite)
            c.update(dabble_decimal=price, dabble_opposite_decimal=opposite,
                     dabble_no_vig_sanity=nv, model_minus_board_no_vig=p - nv,
                     payout_tier_inferred=payouts.leg_tier(american(price), american(opposite)))
            if c['payout_tier_inferred']['status'] != payouts.STANDARD:
                c['exclusions'].append('adjusted/shield/boost payout unverified')
            if row['stat'] == 'shots_on_goal' and side == 'under':
                c['exclusions'].append('NHL SOG Less banned: 20/40')
            if row['stat'] in ['anytime_td', 'rush_tds', 'rec_tds', 'pass_tds'] and side == 'under':
                c['exclusions'].append('TD Less banned')
            if p < .60:
                c['exclusions'].append('shrunk probability below 60%')
            if p - nv < .03:
                c['exclusions'].append('less than 3pp model advantage over board sanity price')
            if row['stat'] == 'saves':
                status = goalies.get(team, {})
                c['goalie_status'] = status
                # The source abbreviates some names; require full normalized name
                # for selected goalies, never infer a different starter.
                if not status.get('confirmed') or db.norm(status.get('player', '')) != row['key']:
                    c['exclusions'].append('goalie not confirmed as matching starter')
            elif sport == 'nhl':
                c['power_play_listing'] = pp.get((team, row['key']))
                if (team, row['key']) in injuries:
                    c['exclusions'].append('current injury listing')
            if sport == 'cfb':
                obs = sorted(recent[(row['key'], market)])
                tail = [v for _, v in obs[-3:]]
                c['recent_games'] = obs[-8:]
                if side == 'under' and len(tail) == 3 and sum(tail) / 3 > 1.3 * c['model_mean']:
                    c['exclusions'].append('recent role/production materially above saved model mean')
                if row['key'] == db.norm('Caleb Heavner'):
                    c['exclusions'].append('official fifth-start role; saved history includes three backup appearances')
            if row['key'] == db.norm('Elias Pettersson'):
                c['exclusions'].append('0.224-point forecast conflicts sharply with current scoring market; input/role unresolved')
            candidates.append(c)

    eligible = sorted([c for c in candidates if not c['exclusions']], key=lambda c: (-c['model_p'], c['game'], c['player']))
    chosen, used_games, used_players, point_teams = [], set(), set(), set()
    for c in eligible:
        reason = None
        if c['game'] in used_games:
            reason = 'higher calibrated probability already selected for this game; conservative one/game'
        elif (c['league'], db.norm(c['player'])) in used_players:
            reason = 'player already selected'
        elif c['market'] == 'points' and c['team'] in point_teams:
            reason = 'points team already selected'
        if reason:
            c['selection_exclusion'] = reason
            continue
        c['probability_rank'] = len(chosen) + 1
        chosen.append(c)
        used_games.add(c['game'])
        used_players.add((c['league'], db.norm(c['player'])))
        if c['market'] == 'points':
            point_teams.add(c['team'])
        if len(chosen) == 16:
            break
    chosen.sort(key=lambda c: (c['start_utc'], c['game'], -c['model_p']))
    chosen, registry_rejected = registry_review(chosen, now)
    if registry_rejected or len(chosen) != 16:
        blocked = dict(status='BLOCKED_NO_CERTIFIED_DABBLE_16', legs=[], required_size=16, registry_rejected=registry_rejected, candidate_diagnostics=candidates, certified_joint_probability=None)
        print(json.dumps(blocked, indent=2))
        return blocked
    # Price sanity only; never feed current or future market quotes to the model.
    quote_evidence = []
    conn = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    for c in chosen:
        records = conn.execute('''SELECT event_id,player,book,market,selection,line,price,fetched_at FROM quotes
           WHERE event_id=? AND player=? AND market=? AND line=? AND fetched_at>=? AND fetched_at<=?
           AND pregame=1 ORDER BY fetched_at DESC LIMIT 200''',
           (c['event_id'], c['player'], 'PROP:player_' + c['market'], c['line'],
            (now - timedelta(minutes=60)).isoformat(), now.isoformat()))
        latest = {}
        for r in records:
            r = dict(r)
            latest.setdefault((r['book'], r['selection']), r)
        quote_evidence.extend(latest.values())
    conn.close()
    diagnostics = []
    for haircut in [0., .05, .10]:
        ps = [max(0., c['model_p'] - haircut) for c in chosen]
        dist = distributions(ps)
        table = read(ROOT / 'data/dabble_payouts.json')['hedge'].get(str(len(chosen)), {})
        ev = sum(prob * table.get(str(len(chosen) - hits), 0.) for hits, prob in enumerate(dist)) - 1
        diagnostics.append(dict(extra_probability_haircut=haircut, independent_p_all=dist[-1],
                                standard_table_only_net_ev=ev, actual_entry_ev=None))
    save(OUT / 'candidates.json', dict(games=games, parsed_tonight_rows=sum(instant(r['start_utc']).astimezone(PT).date().isoformat() == DAY for r in board['rows']),
                                     modelled_sides=len(candidates), unsupported=unsupported,
                                     eligible_before_game_limit=len(eligible), candidates=candidates))
    save(OUT / 'quote_sanity.json', dict(asof=now.isoformat(), used_for_model=False, excludes_future_quotes=True, rows=quote_evidence))
    save(OUT / 'input_hashes.json', {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in ARTIFACTS})
    save(OUT / 'goalie_status.json', goalies)
    manifest = dict(slip_id=DAY + '_dabble', date=DAY, title='Nov 3 Dabble: selective five-game Hedge',
                    mode='hedge', size=len(chosen), placed_status='delivered', stake=None,
                    source='research/codex_nov3_dabble/REPORT.md', created_at=now.isoformat(),
                    board_snapshot=str((snapshot / 'board.json').relative_to(ROOT)),
                    legs=chosen, backups=[],
                    edge_assessment=dict(model_estimated_edge_legs=len(chosen), independently_proven_positive_ev_legs=0,
                                         entry_payout_verified=False, actual_entry_ev=None),
                    sensitivity=diagnostics,
                    note='Blaine places. Conservative model estimates, not a proven positive-EV ticket. One/game. '
                         'No NBA, NHL SOG Less or TD Less. tap=null means no verified app badge; board prices imply standard only. '
                         'Research coverage forecasts are explicitly identified; no production promotion. '
                         'Legacy tracker lacks CFB stat mapping; isolated grade_slip.py supplies it without changing existing files.')
    if SLIP.exists():
        raise FileExistsError('Append-only manifest already exists: ' + str(SLIP))
    save(SLIP, manifest)
    save(OUT / 'summary.json', dict(created_at=now.isoformat(), snapshot=str(snapshot.relative_to(ROOT)),
                                  games=games, selected=chosen, diagnostics=diagnostics,
                                  exclusions=Counter(reason for c in candidates for reason in c['exclusions'])))
    print(json.dumps(dict(size=len(chosen), eligible_before_game_limit=len(eligible),
                          selected=[(c['player'], c['market'], c['line'], c['side'], c['model_p']) for c in chosen],
                          diagnostics=diagnostics), indent=2))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--snapshot', type=Path)
    args = ap.parse_args()
    build(args.snapshot or capture())
