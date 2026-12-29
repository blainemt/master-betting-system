"""Live estimator v2 helpers (shared by research eval and the scan loop when --est v2 is set)."""
import math
from statistics import NormalDist
ND = NormalDist()

def _lg(p):
    p = min(max(p, 1e-4), 1-1e-4); return math.log(p/(1-p))

def blend(est, mid, w):
    """Logit-space shrink of our estimate toward the Kalshi mid. w=1 -> est, w=0 -> mid."""
    if mid is None or mid <= 0: return est
    return 1/(1+math.exp(-(w*_lg(est)+(1-w)*_lg(mid))))

def game_line_est(r, home, sd_mult=1.0, shrink=0.12, pace_w=0.3):
    """Recompute a game-line probability from logged scan fields (same structure as /tmp/glscan.py)."""
    rem = r.get('rem_game') or 0.0; el = max(48-rem, 0.5); s = r['stat']; k = r.get('strike') or 0
    if s == 'KXNBATOTAL':
        tot = r['cur']; pre = r.get('pre_total') or 228
        pace = (pace_w*tot/el+(1-pace_w)*pre/48) if el > 6 else pre/48
        if (r.get('margin') or 0) >= 20: pace *= 0.98
        mu = tot+pace*rem; sd = (19*math.sqrt(rem/48)+2)*sd_mult
        return 1-ND.cdf((k-mu)/sd)
    lead = r['cur']; hx = r.get('pre_spread_home') or 0
    mu = lead+hx*(rem/48)-(shrink*(abs(lead)-10)*math.copysign(1, lead)*(rem/48) if abs(lead) > 10 else 0)
    sd = (13.5*math.sqrt(rem/48)+1.5)*sd_mult
    tm = ''.join(ch for ch in r['ticker'].split('-')[-1] if ch.isalpha())
    if s == 'KXNBAGAME': k = 0
    return 1-ND.cdf((k-mu)/sd) if tm == home else ND.cdf((-k-mu)/sd)

import json as _json, os as _os
_PARAMS = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'params.json')

def params():
    try: return _json.load(open(_PARAMS))
    except Exception: return {}

def default_est(kind):
    """'v2' only for kinds where v2 passed the PREREG ship rule (params.json 'default' map)."""
    return params().get('default', {}).get(kind, 'v1')

def game_line_v2(r, home, mid=None):
    """Totals -> Kalshi mid; spread/ML -> v1 formula, but mid in Q4 when |lead| >= q4_blowout_to_mid."""
    P = params().get('game_line', {})
    if r['stat'] == 'KXNBATOTAL':
        T = P.get('total', {}); g = T.get('grid', {})
        p = game_line_est(r, home, sd_mult=g.get('sd_mult', 1.0), shrink=0.12, pace_w=g.get('pace_w', 0.3))
        return blend(p, mid, T.get('w', 1.0)) if mid else p
    M = P.get('margin', {}); g = M.get('grid', {})
    p = game_line_est(r, home, sd_mult=g.get('sd_mult', 1.0), shrink=g.get('shrink', 0.12), pace_w=0.3)
    if mid and (r.get('rem_game') or 99) <= 12 and abs(r.get('cur') or 0) >= M.get('q4_blowout_to_mid', 999): return mid
    return blend(p, mid, M.get('w', 1.0)) if mid else p

def prop_v2(est, mid):
    return blend(est, mid, params().get('prop', {}).get('w', 1.0)) if mid else est
