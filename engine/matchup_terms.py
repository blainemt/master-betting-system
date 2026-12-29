"""Gated matchup terms (Matchup Engineer, research/matchup_features). Each term is a logistic layer on logit(raw model_prob):
p = sigmoid(icpt + b*logit(p) + sum beta_k * x_k), REPLACING (not stacking on) the cal_blend Platt for its scope.
Params: data/iteration/matchup_terms_v1.json. A term is used only when its 'live' flag is true (set only after the forward gate
in research/matchup_features/PREREG_PHASE3.md passes). ctx keys: market, projected_stat, f_ewm3, b2b, opp_b2b."""
import json, math, os
PARAMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'iteration', 'matchup_terms_v1.json')
_E = 1e-4

def _lg(p):
    p = min(1 - _E, max(_E, float(p))); return math.log(p / (1 - p))

def _load(path=PARAMS):
    try: return json.load(open(path))
    except (OSError, ValueError): return None

def _x(term, side, ctx):
    s = 1.0 if side == 'over' else -1.0
    if term == 'nba_form_ewm3':
        if ctx.get('projected_stat') is None or ctx.get('f_ewm3') is None: return None
        g = math.log((ctx['f_ewm3'] + .5) / (max(ctx['projected_stat'], 0) + .5)); return {'x_ewm': s * max(-1.5, min(1.5, g))}
    if term == 'nba_b2b':
        return {'x_b2b': s * float(ctx.get('b2b') or 0), 'x_opp_b2b': s * float(ctx.get('opp_b2b') or 0)}
    if term == 'nhl_b2b_side':
        b = float(ctx.get('b2b') or 0); return {'x_b2b_over': b * (side == 'over'), 'x_b2b_under': b * (side == 'under')}
    if term == 'nhl_points_under_cal':
        pu = float(ctx.get('market') == 'PROP:player_points' and side == 'under'); return {'x_pu': pu, 'x_pu_lp': None}
    return None

LEAGUE = {'nba_form_ewm3': 'nba', 'nba_b2b': 'nba', 'nhl_b2b_side': 'nhl', 'nhl_points_under_cal': 'nhl'}

def adjust(p, side=None, league=None, ctx=None, path=PARAMS):
    """Return the adjusted probability from the single live term for this league, or None (caller falls back to cal_blend)."""
    P = _load(path)
    if not P or ctx is None or p is None: return None
    live = [(t, c) for t, c in P.get('terms', {}).items() if c.get('live') and LEAGUE.get(t) == str(league).lower()]
    if len(live) != 1: return None  # fail closed: at most ONE live term per league (they are separate full recalibrations)
    for term, cfg in live:
        q = _apply(term, cfg, p, side, ctx)
        if q is not None: return q
    return None

def _apply(term, cfg, p, side, ctx):
    x = _x(term, side, ctx)
    if x is None: return None
    w = cfg['params']; lp = _lg(p); z = w['icpt'] + w['logit_model'] * lp
    for k, v in x.items():
        z += w[k] * (v if v is not None else x.get('x_pu', 0) * lp)
    return 1 / (1 + math.exp(-max(-35, min(35, z))))

def shadow(term, p, side=None, ctx=None, path=PARAMS):
    """Paper-only: the probability term `term` WOULD give, ignoring its live flag (same formula as adjust). None if unavailable.
    Used by research/codex_manager/matchup_forward to log would-be flag-on values; never used to serve a probability."""
    P = _load(path)
    if not P or ctx is None or p is None or term not in P.get('terms', {}): return None
    return _apply(term, P['terms'][term], p, side, ctx)

# ctx keys read by _x(); a row may carry them directly, else engine/matchup_feed fills f_ewm3/b2b/opp_b2b (only while a term is live).
CTX_KEYS = ('market', 'projected_stat', 'f_ewm3', 'b2b', 'opp_b2b')

def any_live(path=PARAMS):
    P = _load(path)
    return bool(P) and any(c.get('live') for c in P.get('terms', {}).values())

def ctx_from_row(row):
    """Build the optional ctx dict for cal_blend.cal_prob from a pick row, copying only the keys the terms read.
    Returns None when the row carries none of them, so cal_prob takes exactly its pre-wiring path.
    Feature feed: only while at least one term is live=true, f_ewm3 / b2b / opp_b2b missing from the row are filled in from
    engine/matchup_feed (as-of, cached files only). With every term live:false the feed is not touched, so outputs are unchanged."""
    try: keys = set(row.keys())  # dict or sqlite3.Row
    except AttributeError: return None
    ctx = {k: row[k] for k in CTX_KEYS if k in keys and row[k] is not None}
    if any_live():
        try:
            from engine import matchup_feed
            f = matchup_feed.features_for_row(row) or {}
            for k in matchup_feed.FEATURE_KEYS:
                if k not in ctx and f.get(k) is not None: ctx[k] = f[k]
        except Exception: pass  # feed failure must never break a pick pipeline; the term then sees no feature
    return ctx or None
