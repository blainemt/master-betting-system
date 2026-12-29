"""Bind NBA daily distributions to their game before exposing probabilities.

``absent`` permits the registry's established v1 fallback; ``rejected`` does
not. Identity checks do not certify availability, freshness or calibration.
"""
import math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .harness import norm_name
from .serve_cap import serve_p_or_none
from .v2 import runtime


def _event_dict(event):
    """Accept a mapping or a sqlite3.Row event (app.lock_forecasts passes Rows,
    which support [] but have no .get()). CoS-063."""
    return event if isinstance(event, dict) else dict(event)


def dates(event):
    start = datetime.fromisoformat(event['start_utc'].replace('Z', '+00:00'))
    if start.tzinfo is None:
        raise ValueError('NBA forecast requires an aware event start')
    return tuple(dict.fromkeys((start.astimezone(ZoneInfo('America/New_York')).date().isoformat(),
                               start.astimezone(timezone.utc).date().isoformat())))


def player_for_event(payload, event, day, name):
    event = _event_dict(event)
    if not isinstance(payload, dict) or payload.get('league') != 'nba' or payload.get('date') != day:
        return None
    players = payload.get('players')
    if not isinstance(players, dict) or not isinstance(name, str):
        return None
    player = players.get(norm_name(name))
    if not isinstance(player, dict):
        return None
    teams = (event.get('home_abbr'), event.get('away_abbr'))
    athlete = str(player.get('athlete_id') or '')
    if (event.get('league') != 'nba' or not event.get('event_id')
            or str(player.get('event_id') or '') != str(event['event_id'])
            or not all(isinstance(t, str) and t for t in teams) or teams[0] == teams[1]
            or player.get('team') not in teams
            or not isinstance(player.get('display'), str)
            or norm_name(player['display']) != norm_name(name) or not athlete.isdigit()):
        return None
    # A duplicated native identity is ambiguous even when the labels differ.
    if sum(isinstance(p, dict) and str(p.get('athlete_id') or '') == athlete
           for p in players.values()) != 1:
        return None
    return player


def probability(payload, day, player, market, line, side='over', strict_under=True):
    """Use exactly the identity-checked object, including participation semantics."""
    if side not in ('over', 'under') or type(line) not in (int, float) or not math.isfinite(line):
        return None
    distribution = player.get('markets', {}).get(market)
    if not isinstance(distribution, dict) or not distribution:
        return None
    reviewer = getattr(runtime, 'participation_review', None)
    if reviewer is None and 'participation_schema' in payload:
        return None
    review = reviewer('nba', day, player['display'], market, payload=payload) if reviewer else None
    if review is not None and not review['resolved']:
        return None
    strict = side == 'under' and strict_under and float(line).is_integer()
    pmf = distribution.get('pmf')
    if pmf:
        if strict:
            return serve_p_or_none(sum(pmf[:max(0, math.ceil(line))]))
        k = math.floor(line) + 1
        over = 1. if k <= 0 else max(0., min(1., 1 - sum(pmf[:k])))
    else:
        quantiles = distribution.get('quantiles')
        if not quantiles:
            return None
        n = len(quantiles)
        if strict:
            return (sum(v < line for v in quantiles) + .5) / (n + 1)
        over = max(.5 / (n + 1), min(1 - .5 / (n + 1),
                   1 - (sum(v <= line for v in quantiles) + .5) / (n + 1)))
    value = over if side == 'over' else 1 - over
    return serve_p_or_none(value) if pmf else value


def participation_block(event, payloads, name, market):
    """Preserve the registry's rejection across every tagged date candidate."""
    event = _event_dict(event)
    reviewer = getattr(runtime, 'participation_review', None)
    for day, payload in payloads:
        if not isinstance(payload, dict) or 'participation_schema' not in payload:
            continue
        if reviewer is None:
            return True
        receipt = reviewer('nba', day, name, market, payload=payload)
        if receipt is None or not receipt['resolved']:
            return True
        identity = receipt['raw_identity']
        teams = {event.get('home_abbr'), event.get('away_abbr')} - {None, ''}
        if (not event.get('event_id') or str(identity.get('event_id') or '') != str(event['event_id'])
                or len(teams) != 2 or identity.get('team') not in teams):
            return True
    return False


def lookup(event, market, line, name, side='over', strict_under=True):
    payloads = [(day, runtime._load('nba', day)) for day in dates(event)]
    if participation_block(event, payloads, name, market):
        return dict(status='rejected', probability=None)
    seen = False
    for day, payload in payloads:
        if payload is None:
            continue
        # Malformed exports cannot establish absence and unlock another model.
        if not isinstance(payload, dict) or not isinstance(payload.get('players'), dict):
            seen = True
            continue
        raw = payload['players'].get(norm_name(name)) if isinstance(name, str) else None
        if raw is None:
            continue
        if not isinstance(raw, dict) or not isinstance(raw.get('markets'), dict):
            seen = True
            continue
        if market not in raw['markets']:
            continue
        seen = True
        player = player_for_event(payload, event, day, name)
        if player is None:
            continue
        value = probability(payload, day, player, market, line, side, strict_under)
        return dict(status='matched' if value is not None else 'rejected', probability=value)
    return dict(status='rejected' if seen else 'absent', probability=None)


def lock_set(event, prop_lines, shipped, model_ids):
    """Discover each shipped market from the same checked source used to price it."""
    out = {}
    considered = set()
    payloads = [(day, runtime._load('nba', day)) for day in dates(event)]
    for day, payload in payloads:
        players = payload.get('players') if isinstance(payload, dict) else None
        if not isinstance(players, dict):
            continue
        for key in players:
            player = player_for_event(payload, event, day, key)
            if player is None or not isinstance(player.get('markets'), dict):
                continue
            for market, distribution in player['markets'].items():
                if market not in shipped or (key, market) in considered:
                    continue
                # A matched source that rejects participation/distribution must
                # not be restored by another date's export.
                considered.add((key, market))
                if participation_block(event, payloads, player['display'], market):
                    continue
                if not isinstance(distribution, dict):
                    continue
                mean = distribution.get('mean')
                if type(mean) not in (int, float) or not math.isfinite(mean):
                    continue
                line = prop_lines.get((market, key), math.floor(mean) + .5 if mean < 15 else round(mean) + .5)
                value = probability(payload, day, player, market, line)
                if value is None:
                    continue
                model = model_ids.get(('nba', market), 'nba_' + market.replace('player_', '')) + '_v2'
                out[key, market] = dict(model=model, player=player['display'], market=market,
                                       line=line, prob=value, mean=mean, base=None)
    return list(out.values())
