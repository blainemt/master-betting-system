"""Calibrated Model % (Wave27). Logistic blend per (side, league): sigmoid(a + b*logit(model) + c*logit(market no-vig)).
Falls back to a model-only Platt per (side, league) when no market no-vig exists, and to the raw model when the group was too small.
Raw stored model_prob is never overwritten; this is a separate display/ranking probability (cal_p).
Params: data/iteration/cal_blend_v1.json, refit by scripts/fit_cal_blend.py (walk-forward gated)."""
import json, math, os
PARAMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'iteration', 'cal_blend_v1.json')
_E = 1e-6
_cache = {}

def _lg(p):
    p = min(1 - _E, max(_E, float(p))); return math.log(p / (1 - p))

def _sg(z):
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))

def params(path=PARAMS):
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    hit = _cache.get(path)
    if not hit or hit[0] != mt:
        hit = _cache[path] = (mt, json.load(open(path)))
    return hit[1]

def cal_prob(p, market=None, side=None, league=None, path=PARAMS, ctx=None):
    """Calibrated probability that the selected side hits. Returns raw p when params are missing or p is None.
    ctx (optional dict) enables the gated matchup terms in engine/matchup_terms.py; ignored unless that file's params are live."""
    if p is None: return None
    if ctx is not None:
        from engine import matchup_terms
        q = matchup_terms.adjust(p, side=side, league=league, ctx=ctx)
        if q is not None: return q
    P = params(path)
    if not P or not P.get('live'): return p
    key = f'{side}|{league}'
    if market is not None and 0 < market < 1 and key in P.get('blend', {}):
        a, b, c = P['blend'][key]; return _sg(a + b * _lg(p) + c * _lg(market))
    if key in P.get('platt', {}):
        a, b = P['platt'][key]; return _sg(a + b * _lg(p))
    return p
