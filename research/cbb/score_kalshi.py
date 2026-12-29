"""Read-only Kalshi CBB scorer. No keys, orders, RFQs, or betting code.

Examples:
 python3 research/cbb/score_kalshi.py --date 2026-11-04
 python3 research/cbb/score_kalshi.py --event KXNCAAMBGAME-26NOV04NDSUSMC
 python3 research/cbb/score_kalshi.py --markets-json capture.json --out scores.json

Market lists are ALWAYS fetched one event_ticker at a time. Our probabilities
are calculated before quotes are examined. Started games are never eligible:
this is a pregame model, not a live model.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from model import gt_probability, eq_probability
from storage import DATA, HERE, fetch, now, save_json
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from models.gamelines_certified import admit as certified_admit

SERIES = {'KXNCAAMBGAME': 'moneyline', 'KXNCAAMBSPREAD': 'spread',
          'KXNCAAMBTOTAL': 'total', 'KXNCAAMB1H': 'first_half_winner'}
BASE = 'https://api.elections.kalshi.com'


def req(method, path, body=None):
    """The req() interface used in place_live, with an enforced GET-only guard."""
    if method != 'GET' or body is not None:
        raise ValueError('CBB research client permits GET only')
    if not (path.startswith('/trade-api/v2/markets') or path.startswith('/trade-api/v2/events')):
        raise ValueError('Only public market/event reads are allowed')
    response = requests.get(BASE + path, timeout=40)
    response.raise_for_status()
    return response.status_code, response.json()


def event_markets(event):
    cursor, markets = '', []
    while True:
        query = dict(event_ticker=event, limit=1000)
        if cursor:
            query['cursor'] = cursor
        path = '/trade-api/v2/markets?' + urlencode(query)
        _, result = req('GET', path)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        save_json(DATA / 'kalshi' / f'{event}_{stamp}.json', dict(url=BASE+path, fetched_at=now(), response=result))
        markets.extend(result.get('markets', []))
        cursor = result.get('cursor', '')
        if not cursor:
            return markets


def discover_events(day):
    token = datetime.strptime(day, '%Y-%m-%d').strftime('%y%b%d').upper()
    found = set()
    for series in SERIES:
        cursor = ''
        while True:
            q = dict(series_ticker=series, limit=200, status='open')
            if cursor:
                q['cursor'] = cursor
            _, data = req('GET', '/trade-api/v2/events?' + urlencode(q))
            found.update(e['event_ticker'] for e in data.get('events', []) if e['event_ticker'].startswith(series+'-'+token))
            cursor = data.get('cursor', '')
            if not cursor:
                break
    return sorted(found)


def name_key(value):
    text = str(value).lower().replace('saint ', 'st ').replace('state', 'st')
    key = re.sub('[^a-z0-9]', '', text)
    return {
        'selouisiana': 'southeasternlouisiana',
        'appalachianst': 'appst', 'american': 'americanuniversity',
        'louisianamonroe': 'ulmonroe', 'iuindy': 'iuindianapolis',
        'centralconnecticutst': 'centralconnecticut', 'gramblingst': 'grambling',
        'nichollsst': 'nicholls', 'neworleans': 'lsuneworleans',
        'umass': 'massachusetts', 'uscupst': 'southcarolinaupst',
    }.get(key, key)


def names(game, side):
    return {name_key(game[f'{side}_{suffix}']) for suffix in ('name', 'display', 'abbr')}


def resolve_game(event, markets, predictions, explicit=None):
    token = event.split('-')[1]
    day = datetime.strptime(token[:7], '%y%b%d').strftime('%Y-%m-%d')
    candidates = predictions[predictions.game_day == day]
    if explicit and event in explicit:
        candidates = candidates[candidates.game_id == int(explicit[event])]
    pairs = []
    for market in markets:
        rule = market.get('rules_primary', '')
        match = re.search(r"(?: in the | of the | wins the (?!1st half))(.+?) vs (.+?) men's college basketball game", rule)
        if match:
            pairs.append((name_key(match[1]), name_key(match[2])))
    matches = []
    for _, game in candidates.iterrows():
        home, away = names(game, 'home'), names(game, 'away')
        if any((x in home and y in away) or (x in away and y in home) for x, y in pairs):
            matches.append(game)
        elif token[7:] == str(game.away_abbr) + str(game.home_abbr):
            matches.append(game)
    if len(matches) != 1:
        raise ValueError(f'{event}: expected one schedule match, found {len(matches)}')
    return matches[0]


def team_direction(team, game):
    key = name_key(team)
    h, a = key in names(game, 'home'), key in names(game, 'away')
    if h == a:
        raise ValueError(f'Ambiguous or unrecognized team: {team}')
    return 1 if h else -1


def contract_probability(market, game):
    """Pure function: does not inspect asks, bids, last price, result or status."""
    kind = SERIES.get(market['ticker'].split('-')[0])
    if kind is None:
        raise ValueError('Unsupported series')
    subtitle = market.get('yes_sub_title') or market.get('title', '')
    if kind == 'moneyline':
        team = re.sub(r' wins$', '', subtitle)
        d = team_direction(team, game)
        return float(game.p_home_win if d == 1 else 1-game.p_home_win), kind
    if kind == 'first_half_winner':
        if subtitle.lower().startswith('tie'):
            return float(game.p_h1_tie), kind
        team = re.sub(r' wins the 1st half$', '', subtitle)
        d = team_direction(team, game)
        return float(game.p_home_h1_win if d == 1 else game.p_away_h1_win), kind
    if kind == 'spread':
        match = re.search(r'^(.*?) wins by (?:over|more than) (-?\d+(?:\.\d+)?) points', subtitle)
        if not match:
            raise ValueError('Unrecognized spread rules; no ticker-digit inference')
        d, line = team_direction(match[1], game), float(match[2])
        if market.get('floor_strike') is None or abs(float(market['floor_strike'])-line) > 1e-8:
            raise ValueError('Spread text and floor_strike disagree or strike is absent')
        if market.get('strike_type') != 'greater':
            raise ValueError('Unsupported spread inequality')
        return float(gt_probability(d*game.mean_margin, game.sd_margin, line, True)), kind
    match = re.search(r'\b(Over|Under) (\d+(?:\.\d+)?) points', subtitle, re.I)
    if not match:
        raise ValueError('Unrecognized total subtitle')
    line = float(match[2])
    strike_key = 'floor_strike' if match[1].lower() == 'over' else 'cap_strike'
    if market.get(strike_key) is None or abs(float(market[strike_key])-line) > 1e-8:
        raise ValueError('Total text and strike disagree or strike is absent')
    if match[1].lower() == 'over':
        if market.get('strike_type') != 'greater':
            raise ValueError('Unsupported total inequality')
        return float(gt_probability(game.mean_total, game.sd_total, line)), kind
    # Strict under at an integer excludes a push; NO of over includes equality.
    return float(gt_probability(-game.mean_total, game.sd_total, -line)), kind


def quote(market, side):
    try:
        value = float(market[f'{side}_ask_dollars'])
        return value if 0 < value < 1 else None
    except (KeyError, TypeError, ValueError):
        return None


def score_market(market, game, gates, timestamp=None):
    timestamp = pd.Timestamp(timestamp or now())
    p, kind = contract_probability(market, game)
    prospective = timestamp < game.start_utc
    rows = []
    for side, probability in [('yes', p), ('no', 1-p)]:
        ask = quote(market, side)
        edge = probability-ask if ask is not None else None
        blockers = []
        certificate = certified_admit('cbb', {'moneyline':'ML','spread':'SPREAD','total':'TOTAL','first_half_winner':'FIRST_HALF_ML'}[kind],
            'over' if kind=='total' else 'home', probability, model_version='cbb_efficiency_v1',
            date=str(game.game_day), early=bool(game.get('min_games',0) < 10), injury_context='unknown')
        if not certificate['eligible']:
            blockers.append('game_line_certification:' + certificate['reason'])
        if not gates.get(kind, {}).get('eligible', False):
            blockers.append('no_verified_OOS_market_edge')
        bucket = next((f'{lo:.0%}-{hi:.0%}' for lo, hi in [(0,.5),(.5,.6),(.6,.7),(.7,.75),(.75,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1)] if lo <= probability < hi), None)
        if not gates.get(kind, {}).get('probability_buckets', {}).get(bucket, {}).get('eligible', False):
            blockers.append('probability_bucket_not_validated_within_4pp')
        if not prospective:
            blockers.append('game_started_pregame_model_only')
        if market.get('status') != 'active':
            blockers.append('market_not_active')
        ask_size = market.get(f'{side}_ask_size_fp', market.get(f'{side}_ask_size'))
        if ask_size is not None and float(ask_size) <= 0:
            blockers.append('displayed_ask_has_zero_size')
        if ask is None:
            blockers.append('no_executable_ask')
        if min(game.home_prior_games, game.away_prior_games) < 8:
            blockers.append('insufficient_prior_team_history')
        if game.min_games < 5:
            blockers.append('opening_week_roster_effect_not_independently_validated')
        if probability < .85:
            blockers.append('below_85pct_parlay_floor')
        if edge is None or edge < .03:
            blockers.append('edge_below_3pp')
        if edge is not None and abs(edge) > .15:
            blockers.append('market_disagreement_requires_news_review')
        rows.append(dict(ticker=market['ticker'], event=market['event_ticker'], side=side,
            title=market.get('title'), kind=kind, model_p=probability, ask=ask, ask_size=ask_size, edge=edge,
            status=market.get('status'), game_id=int(game.game_id), home=game.home_name, away=game.away_name,
            start_utc=game.start_utc.isoformat(), forecast_game_day=game.game_day,
            home_continuity_source=game.home_continuity_source, away_continuity_source=game.away_continuity_source,
            mean_margin=float(game.mean_margin), mean_total=float(game.mean_total),
            mean_h1_margin=float(game.mean_h1_margin), mean_h1_total=float(game.mean_h1_total),
            model_source='our_cbb_efficiency_v1_prior_season_calibration',
            prospective_capture=bool(prospective), eligible=not blockers, blockers=blockers,
            outcome_group=f'CBB:{int(game.game_id)}', max_legs_per_game=1))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--event', action='append')
    parser.add_argument('--date', default=datetime.now(ZoneInfo('America/New_York')).date().isoformat())
    parser.add_argument('--markets-json', type=Path)
    parser.add_argument('--event-map', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    path = DATA / 'current_predictions.parquet'
    predictions = pd.read_parquet(path)
    gates = json.loads((HERE / 'validation_gates.json').read_text())['kinds']
    explicit = json.loads(args.event_map.read_text()) if args.event_map else {}
    if args.markets_json:
        content = json.loads(args.markets_json.read_text())
        markets = content if isinstance(content, list) else content['markets']
        groups = {e: list(g) for e, g in itertools.groupby(sorted(markets, key=lambda m: m['event_ticker']), key=lambda m: m['event_ticker'])}
    else:
        events = args.event or discover_events(args.date)
        groups = {event: event_markets(event) for event in events}
    rows, errors = [], []
    for event, markets in groups.items():
        try:
            game = resolve_game(event, markets, predictions, explicit)
        except ValueError as e:
            errors.append(dict(event=event, error=str(e)))
            continue
        for market in markets:
            try:
                rows.extend(score_market(market, game, gates))
            except ValueError as e:
                errors.append(dict(ticker=market['ticker'], error=str(e)))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = args.out or HERE / f'scores_{stamp}.json'
    if out.exists():
        raise ValueError('Choose a new output filename; forecast captures are immutable')
    save_json(out, dict(captured_at=now(), requested_date=args.date,
        predictions_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        calibration_sha256=hashlib.sha256((DATA/'production_calibration.json').read_bytes()).hexdigest(),
        model_code_sha256=hashlib.sha256((HERE/'model.py').read_bytes()).hexdigest(),
        scorer_code_sha256=hashlib.sha256((HERE/'score_kalshi.py').read_bytes()).hexdigest(),
        validation_gates_sha256=hashlib.sha256((HERE/'validation_gates.json').read_bytes()).hexdigest(),
        events=len(groups), rows=rows, errors=errors,
        note='Paper/research. Eligibility uses OOS evidence. No orders or RFQs.'))
    print('saved', out, 'rows', len(rows), 'errors', len(errors))
    if rows:
        table = pd.DataFrame(rows).sort_values('edge', ascending=False)
        print(table[['ticker', 'side', 'model_p', 'ask', 'edge', 'eligible']].head(35).to_string(index=False))
    if errors:
        print(json.dumps(errors[:15], indent=2))


if __name__ == '__main__':
    main()
