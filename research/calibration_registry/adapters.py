"""Builder contracts for selection boundaries and final handoff review.

The policy includes the entire upstream selection recipe, not just a broad
probability bucket. Retain rejected comparators for offline/model evaluation.
"""
from .registry import review_pool, annotate

CONTRACTS = {
    'dabble_manifest': ('model_p', ('model_p','p')),
    'alt50': ('hit_prob', ('hit_prob','p')),
    'best20': ('model_prob', ('honest_prob','hit_prob','cal_p')),
    'daily_plan': ('model', ('model','p','cal')),
    'daily_top50': ('model_prob', ('hit_prob','blended_prob','cal_p')),
    'top_lists': ('hit_prob', ('hit_prob','cal_p')),
    'unders_list': ('model_prob', ('hit_prob','cal_p')),
    'dabble_less': ('model_raw', ('calibrated','p')),
    'app_ticket': ('p_model', ('p','p_model','cal_p')),
    'kalshi_score': ('p', ('p','model_p')),
    'safe_builder': ('p', ('p','model_p')),
    'big_builder': ('p', ('p','model_p')),
    'kalshi_selector': ('p', ('p','model_p')),
    'megaparlay': ('p', ('p',)),
}
POLICIES = {route: route+'-selected-edge-availability-line-distance-v2' for route in CONTRACTS}


def review(rows, route, asof=None):
    raw, fields = CONTRACTS[route]
    # route_policy is our consumer requirement; selection_policy must come from
    # independently retained evidence. Do not fill a missing evidence identity.
    decorated = [dict(r, registry_required_selection_policy=POLICIES[route]) for r in rows]
    return review_pool(decorated, route, asof, raw, fields)


def observe(row, route='app_ticket', raw_field='p_model', asof=None):
    """Retain analytical forecasts; only final review may supply delivery p."""
    return annotate(row, route, asof, raw_field)
