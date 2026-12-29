"""Freeze probability inputs and calibration provenance; never reconstruct past forecasts."""
import hashlib
import json
import math
from datetime import datetime, timezone

from engine.pregame import pregame


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


def first(row, keys):
    return next(((row[k], k) for k in keys if number(row.get(k))), (None, None))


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


def freeze(row, now=None, lookup=None):
    """Copy saved inputs, optionally obtain a missing exact-strike model *now*.

    lookup is the existing local model adapter, never a market-price substitute.
    List callers supply no lookup. Existing served/ranking probabilities stay intact.
    No new probabilities are calculated for started, completed or graded rows.
    """
    from engine import cal_blend, matchup_terms
    now = now or datetime.now(timezone.utc)
    out = dict(row)
    eligible = pregame(row, now) and not row.get('result') and not row.get('graded_at')
    model, model_field = first(row, ('raw_model_prob', 'raw_p', 'p_model', 'model_p', 'model_prob'))
    if str(row.get('prob_source', '')).startswith('market'):
        model, model_field = None, None
    reason = None
    lookup_receipt = None
    if model is None and eligible and lookup is not None:
        # Registry's complementary under tail assumes no push mass.
        line = row.get('line')
        if line is not None and float(line).is_integer():
            reason = 'integer contract: exact win/push model unavailable'
        else:
            try:
                value = lookup(row)
                if isinstance(value, dict):
                    lookup_receipt = {k:v for k,v in value.items() if k != 'prob'}
                    reason = value.get('skip') or reason
                    value = value.get('prob')
                if number(value): model, model_field = value, 'local exact-strike adapter at capture'
            except Exception as exc:
                reason = 'local model lookup failed: ' + type(exc).__name__
    market, market_field = first(row, ('market_nv', 'p_market', 'market_nv_used'))
    if market is None and row.get('market_source') == 'no-vig consensus':
        market, market_field = first(row, ('market_prob',))
    cal, cal_field = first(row, ('cal_p',))
    calibration = None
    if eligible and model is not None and cal is None:
        params = cal_blend.params()
        key = f"{row.get('selection')}|{row.get('league')}"
        calibration = dict(
            params_sha256=hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest(),
            live=bool(params and params.get('live')),
            fitted_at=(params or {}).get('fitted_at'),
            blend=(params or {}).get('blend', {}).get(key),
            platt=(params or {}).get('platt', {}).get(key))
        cal = cal_blend.cal_prob(model, market, row.get('selection'), row.get('league'), ctx=matchup_terms.ctx_from_row(row))
        cal_field = 'engine.cal_blend at capture'
    out.update(raw_model_prob=model, market_nv=market, cal_p=cal)
    out['capture_probabilities'] = dict(
        schema='capture_probabilities_v1', model_field=model_field, market_field=market_field,
        model_status='captured' if model is not None else reason or ('no local model for contract' if eligible else 'past/live/graded: no enrichment'),
        market_status='captured' if market is not None else 'no explicit book no-vig at capture',
        market_method=row.get('market_source') or row.get('line_source') or row.get('family'),
        raw_model_prob=model, market_nv=market, cal_p=cal, cal_field=cal_field,
        calibration=calibration, lookup_receipt=lookup_receipt)
    previous = row.get('capture_probabilities')
    if isinstance(previous, dict) and all(previous.get(k) == out[k] for k in ('raw_model_prob', 'market_nv', 'cal_p')):
        out['capture_probabilities'] = previous
    # BUG-009 (Bugs, Dec 9 2026): label which calibrator produced cal_p. Additive keys inside the capture_probabilities
    # receipt only; cal_p / raw_model_prob values are untouched. A receipt carried over from an earlier capture keeps
    # its own label; otherwise label from the calibrator state now (only when this capture computed cal itself).
    cp = out['capture_probabilities']
    if 'cal_source' not in cp:
        from engine import cal_source as _cs
        if cal_field == 'engine.cal_blend at capture' and calibration is not None:
            src, applied = _cs.describe(model, market, row.get('selection'), row.get('league'),
                                        ctx=matchup_terms.ctx_from_row(row), cal_p=cal)
        elif cal is None:
            src, applied = 'none', False  # no cal_p stored on this row
        elif model is not None and cal == model and not _cs.calibrator_live():
            src, applied = 'raw', False  # caller-supplied cal_p equals the raw model and no calibrator is live
        else:
            src, applied = 'unknown_supplied', None  # cal_p came from the caller; its calibrator is not recorded
        cp = dict(cp, cal_source=src, cal_applied=applied)
        out['capture_probabilities'] = cp
    return out
