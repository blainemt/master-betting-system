"""Numerical research sampling only; never certifies or builds a ticket.

This freezes the original forward sampler's filters independently of the
shared registry. Operational admission continues to use build.admissible.
"""
from datetime import timedelta
import math

from research.megaparlay.common import PT, stamp

SCOPE = 'paper-yes-p85-edge-gt3pp-le15pp-age15m-start20m-v1'
REQUIRED = ('ticker', 'event', 'player', 'team', 'leg', 'game', 'start_utc', 'sport', 'p', 'price')


def paper_rejection(r, asof, day=None):
    if any(k not in r or r[k] is None for k in REQUIRED):
        return 'missing_legacy_schema_fields'
    if not all(type(r.get(k)) in (int, float) and math.isfinite(r[k]) for k in ('p', 'price')):
        return 'invalid_numbers'
    if r.get('selection', 'yes') != 'yes':
        return 'legacy_execution_supports_yes_only'
    if not .85 <= r['p'] < 1:
        return 'below_calibrated_probability_floor'
    if not 0 < r['price'] < 1 or r['price'] > r['p']:
        return 'no_value_or_no_ask'
    if r['p']-r['price'] <= .01+.02:
        return 'edge_below_fee_and_uncertainty_margin'
    if r['p']-r['price'] > .15:
        return 'model_market_disagreement'
    depth = r.get('ask_size', 0)
    if type(depth) not in (int, float) or not math.isfinite(depth) or depth < 1 or r.get('status') != 'active':
        return 'inactive_or_no_depth'
    if not r.get('combo_eligible'):
        return 'not_in_combo_collection'
    if not r.get('game_id'):
        return 'missing_physical_game_id'
    start, capture, forecast = (stamp(r.get(k)) for k in ('start_utc', 'captured_at', 'model_generated'))
    if not start or start < asof+timedelta(minutes=20):
        return 'already_started_or_near_start'
    if day and start.astimezone(PT).date().isoformat() != day:
        return 'wrong_slate_date'
    if not capture or not 0 <= (asof-capture).total_seconds() <= 15*60:
        return 'stale_or_future_quote'
    if not forecast or forecast > asof or forecast >= start:
        return 'missing_or_future_locked_forecast'
    if r.get('probability_available_after'):
        at = stamp(r['probability_available_after'])
        if not at or at > asof:
            return 'future_or_invalid_calibration_artifact'
    if not r.get('probability_source') or r['probability_source'] == 'market':
        return 'missing_model_probability_provenance'
    f = r.get('risk_features') or {}
    if r.get('kind') == 'PROP':
        if str(f.get('injury_status') or '').lower() not in ('active', 'probable', 'not listed'):
            return 'unresolved_injury_status'
        if f.get('team_changed') or f.get('newcomer_without_prior'):
            return 'unverified_role_or_new_player'
    return None
