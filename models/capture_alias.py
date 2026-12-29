"""Capture-time local model adapter with event-bound NBA native-ID aliases.

This adapter neither reconstructs old forecasts nor verifies availability,
input freshness, venue offers or calibration. The caller owns pregame gating.
"""
import math
from models.serve_cap import serve_p_or_none


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


def _nba_alias_model(event, row, ident):
    """Resolve the native alias and price its exact event from one source object."""
    from models import nba_event_forecasts as bound
    from models.v2.runtime import forecast_skip
    if (event.get('league') != 'nba' or row.get('league') != 'nba'
            or not event.get('event_id')
            or str(row.get('event_id') or '') != str(event['event_id'])):
        return None
    market = row['market'].removeprefix('PROP:')
    payloads = [(day, bound.runtime._load('nba', day)) for day in bound.dates(event)]
    for day, payload in payloads:
        players = payload.get('players') if isinstance(payload, dict) else None
        if not isinstance(players, dict):
            continue
        matches = [p for p in players.values()
                   if isinstance(p, dict) and str(p.get('athlete_id') or '') == ident]
        if len(matches) != 1:
            continue
        player = matches[0]
        name = player.get('display')
        if bound.player_for_event(payload, event, day, name) is not player:
            continue
        markets = player.get('markets')
        if not isinstance(markets, dict) or market not in markets:
            continue
        distribution = markets[market]
        if isinstance(distribution, dict):
            skip = forecast_skip(player, distribution, {})
            if skip: return dict(prob=None, skip=skip, prediction_date=day)
        if bound.participation_block(event, payloads, name, market):
            return None
        if isinstance(distribution, dict) and distribution.get('pmf'):
            pmf = distribution['pmf']
            over = max(0., 1 - sum(pmf[:max(0, math.floor(row['line']) + 1)]))
            under = sum(pmf[:max(0, math.ceil(row['line']))])
            if serve_p_or_none(over) is None or serve_p_or_none(under) is None:
                return dict(prob=None, skip='saturated model_p', prediction_date=day)
        # Match the existing runtime's count and empirical-quantile arithmetic.
        # freeze() separately refuses all integer-strike enrichment.
        value = bound.probability(payload, day, player, market, row['line'], row['selection'],
                                  strict_under=isinstance(distribution, dict) and bool(distribution.get('pmf')))
        if value is not None and row['selection'] == 'under' and distribution.get('pmf'):
            # The old alias runtime summed Less mass directly, even at half lines.
            # Preserve its exact float, rather than subtracting a survival tail.
            value = serve_p_or_none(sum(distribution['pmf'][:max(0, math.ceil(row['line']))]))
        if not number(value):
            if isinstance(distribution, dict) and distribution.get('pmf'):
                return dict(prob=None, skip='saturated model_p', prediction_date=day)
            return None  # A rejected matched source cannot be restored by another date.
        return dict(prob=value, athlete_id=ident, player=name, prediction_date=day,
                    event_id=str(event['event_id']), team=player['team'],
                    source='verified ESPN-ID alias / event-bound local daily distribution')
    return None


def local_model(a, event, row):
    """Existing adapter, then a verified alias bound to a unique prediction ID.

    Called only for new pregame observations; no fuzzy matching or new models.
    """
    fn = getattr(a, 'model_prob', None)
    if fn:
        value = fn(event, row['market'], row['selection'], row['line'], row['player'])
        if number(value): return value
    from models.grade_evidence import ALIASES
    from models.harness import norm_name
    ident = ALIASES.get((row['league'], norm_name(row['player'])))
    if not ident: return None
    if row['league'] == 'nba':
        return _nba_alias_model(event, row, ident)
    from models.registry import _dates
    from models.v2 import runtime
    for day in dict.fromkeys(_dates(event)[1:]):
        matches = [p for p in runtime.players(row['league'], day).values()
                   if str(p.get('athlete_id')) == ident
                   and p.get('team') in (event.get('home_abbr'), event.get('away_abbr'))]
        if len(matches) != 1: continue
        player = matches[0]['display']
        probs = runtime.probabilities(row['league'], day, player, row['market'].removeprefix('PROP:'), row['line'])
        if probs is not None:
            pl = matches[0]
            market = pl.get('markets', {}).get(row['market'].removeprefix('PROP:'), {})
            skip = runtime.forecast_skip(pl, market, probs)
            if skip: return dict(prob=None, skip=skip, prediction_date=day)
            if not number(probs.get(row['selection'])): return dict(prob=None, skip='forecast rejected', prediction_date=day)
        if probs and number(probs.get(row['selection'])):
            return dict(prob=probs[row['selection']], athlete_id=ident,
                        player=player, prediction_date=day, source='verified ESPN-ID alias / local daily distribution')
    return None
