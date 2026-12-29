"""Build review-only NBA live candidates from explicit PBP and quote snapshots.

python3 -m research.live_snipe.rebuild_live --help
No network, credentials, RFQs, orders, or execution callbacks. Outputs never
overwrite an existing file. Legacy captured asks without a quote timestamp fail
freshness checks; a request timestamp is never invented for an archived quote.
"""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import time
import unicodedata
from zoneinfo import ZoneInfo

import joblib
import numpy as np

from research.live_snipe.state_model import (STATS, admission, clock_minutes,
                                           combo, game_key, replay)

DEFAULT = Path(__file__).resolve().parents[1]/'codex_live_2026-11-03'
SERIES = {'KXNBAGAME': 'win', 'KXNBATOTAL': 'total', 'KXNBAPTS': 'pts',
          'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}


def name(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value)).casefold() if c.isalnum())


def market_row(source):
    row = dict(source)
    ticker = row.get('ticker', '')
    family = row.get('family') or SERIES.get(ticker.split('-')[0])
    if family not in ('win', 'total', 'team_total', *STATS):
        raise ValueError('Unsupported/unvalidated market family')
    if row.get('side', 'yes') != 'yes':
        raise ValueError('This calibrated policy currently supports YES/N+ legs only')
    row.update(family=family, side='yes')
    row['ask'] = float(row.get('ask', row.get('yes_ask_dollars', row.get('ask_now', row.get('price', 0)))))
    if family == 'win':
        row['team'] = row.get('team') or ticker.split('-')[-1]
    else:
        if row.get('threshold') is not None:
            threshold = float(row['threshold'])
        elif row.get('floor_strike') is not None:
            # Explicit integer N+ settlement only; reject integer >N contracts.
            floor = float(row['floor_strike'])
            if floor.is_integer():
                raise ValueError('Integer strict-greater contract needs an explicit N+ threshold')
            threshold = math.ceil(floor)
        else:
            threshold = float(ticker.split('-')[-1])
        if not math.isfinite(threshold) or threshold < 1 or not threshold.is_integer():
            raise ValueError('Require explicit positive integer N+ threshold')
        row['threshold'] = int(threshold)
    if family in STATS and not row.get('player'):
        row['player'] = (row.get('yes_sub_title') or '').split(':')[0]
    return row


def build(summary, markets, model, evidence, state_observed_at, now, priors=None):
    competition = summary['header']['competitions'][0]
    status = competition.get('status', {})
    if status.get('type', {}).get('state') != 'in' or not 1 <= status.get('period', 0) <= 4:
        raise ValueError('Require an explicit in-progress regulation snapshot, never a final summary')
    cutoff = (status['period']-1)*12+12-clock_minutes(status['displayClock'])
    if not summary.get('plays'):
        raise ValueError('Full play-by-play prefix required for lineup/pace state')
    state = replay(summary, [cutoff], priors)[0]
    tip = dt.datetime.fromisoformat(competition['date'].replace('Z', '+00:00')).astimezone(ZoneInfo('America/Los_Angeles'))
    expected_key = tip.strftime('%y%b%d').upper()+state['teams'][state['away']]+state['teams'][state['home']]
    game_futures = model.game_draws([state])[0]
    h, a = state['scores'][state['home']], state['scores'][state['away']]
    final_home, final_away = h+game_futures[:, 0], a+game_futures[:, 1]
    results = []
    for source in markets:
        try:
            row = market_row(source)
            if row.get('event_id') and str(row['event_id']) != state['event']:
                raise ValueError('Market event_id does not match PBP snapshot')
            if game_key(row) not in (expected_key, state['event']):
                raise ValueError('Market date/matchup does not match PBP snapshot')
            row.update(state='in', period=status['period'], remaining=state['remaining'],
                       event_id=state['event'], state_ts=state_observed_at,
                       margin=state['margin'], lineup_valid=state['lineup_valid'],
                       model_source='historical_PBP_only', accepted=False, order_ready=False)
            family = row['family']
            if family == 'win':
                tid = next((t for t, abbr in state['teams'].items() if abbr == row['team']), None)
                if tid is None:
                    raise ValueError('Winner team does not match snapshot')
                delta = (final_home-final_away)*(1 if tid == state['home'] else -1)
                raw = float((delta > 0).mean()+.5*(delta == 0).mean())
            elif family in ('total', 'team_total'):
                if family == 'total':
                    values, current = final_home+final_away, h+a
                else:
                    team = row.get('team')
                    if team == state['teams'][state['home']]:
                        values, current = final_home, h
                    elif team == state['teams'][state['away']]:
                        values, current = final_away, a
                    else:
                        raise ValueError('Team total requires exact snapshot team')
                raw = float((values >= row['threshold']).mean())
                row.update(current=current, need=row['threshold']-current)
            else:
                player = next((p for aid, p in state['players'].items()
                               if str(row.get('aid', '')) == aid or name(p['name']) == name(row.get('player'))), None)
                if player is None:
                    raise ValueError('Player has no observed PBP court time')
                need = row['threshold']-player[family]
                raw = 1. if need <= 0 else float(model.prop_probabilities([player], [family], [need])[0])
                minutes = model.minute_draws([player])[0]
                row.update(current=player[family], need=need, player=player['name'],
                           team=state['teams'][player['team_id']], starter=player['starter'],
                           on_floor=player['on_floor'], fouls=player['fouls'], prior_games=player['prior_games'],
                           team_starters=player['team_starters'], expected_remaining_minutes=float(minutes.mean()),
                           p_minutes_below_half=float((minutes <= .5).mean()))
            row.update(raw_p=raw, p_model=float(model.calibrate(family, raw)[0]))
            row['admitted'], row['rejections'] = admission(row, now, evidence)
            if row.get('need', 1) <= 0:
                row['admitted'] = False
                row['rejections'].append('already_clinched_not_a_new_leg')
        except (ValueError, KeyError, TypeError, StopIteration) as exc:
            row = dict(source, admitted=False, rejections=[str(exc)], accepted=False, order_ready=False)
        results.append(row)
    return dict(event_id=state['event'], model_version=model.version if hasattr(model, 'version') else 'nba-pbp-state-2026-11-03-v1',
                candidates=results, combo=combo(results), accepted=False, order_ready=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', required=True, type=Path)
    parser.add_argument('--markets', required=True, type=Path)
    parser.add_argument('--priors', type=Path)
    parser.add_argument('--state-observed-at', required=True, type=float)
    parser.add_argument('--model', type=Path, default=DEFAULT/'model.joblib')
    parser.add_argument('--evidence', type=Path, default=DEFAULT/'evidence_policy.json')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--now', type=float, default=None)
    args = parser.parse_args(argv)
    summary = json.loads(args.summary.read_text())
    markets = json.loads(args.markets.read_text())
    if isinstance(markets, dict):
        markets = markets.get('markets', markets.get('legs', []))
    priors = json.loads(args.priors.read_text()) if args.priors else None
    result = build(summary, markets, joblib.load(args.model), json.loads(args.evidence.read_text()),
                   args.state_observed_at, time.time() if args.now is None else args.now, priors)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(output=str(args.output), candidates=len(result['candidates']),
                          admitted=sum(r['admitted'] for r in result['candidates']), combo=result['combo']['status'])))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
