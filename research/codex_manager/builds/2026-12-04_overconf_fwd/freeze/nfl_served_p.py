"""Single source of truth for the NFL served-p haircut (env NFL_FLOOR_HAIRCUT).

Every NFL leg p that can reach a ticket -- daily_plan reception floors, the forecast
PMF (receptions) and the forecast quantile path (yards) used by the weekend pool
builders -- should be priced through ``serve_nfl_leg`` so the switch really covers
Sunday's legs.  Before this module only scripts/daily_plan.py:list_a read the switch,
and that path priced 14 of 558 NFL ticket-leg rows (Blindspots pass 75, IDEA-250).

Design notes
* Subtractive haircut on the FINAL side-specific p, default 0.02, 0 disables.  Same
  semantics as the original daily_plan implementation (max(0, p - h)).
* The uncut p is always kept (``model_pre_nfl_haircut``) and every leg carries
  ``p_source`` so a guard can refuse NFL legs that were priced elsewhere.
* ``p_ev_ask_capped`` = min(p, ask) is INFORMATIONAL only (Blindspots pass 75: served
  p>=.80 legs hit at the Kalshi ask).  It is not applied to ``model_p``.
"""
import math
import os

NFL_FLOOR_HAIRCUT_DEFAULT = 0.02  # Exp 191 / MR-29; env NFL_FLOOR_HAIRCUT, 0 disables
P_SOURCE_TAG = 'nfl_served_p_v1'


def nfl_floor_haircut():
    """Subtractive haircut on the final NFL model p. Default 0.02; 0 disables."""
    raw = os.environ.get('NFL_FLOOR_HAIRCUT')
    if raw is None or str(raw).strip() == '':
        return NFL_FLOOR_HAIRCUT_DEFAULT
    try:
        h = float(raw)
    except (TypeError, ValueError):
        return NFL_FLOOR_HAIRCUT_DEFAULT
    if not math.isfinite(h) or h < 0:
        return NFL_FLOOR_HAIRCUT_DEFAULT
    return h


def nfl_haircut_flag(h):
    pp = h * 100
    label = f'{pp:.0f}' if abs(pp - round(pp)) < 1e-9 else f'{pp:g}'
    return f'nfl haircut -{label}pp'


def apply_nfl_haircut(p, h=None):
    """Return (p_after, h_used).  None / non-finite p passes through unchanged."""
    if h is None:
        h = nfl_floor_haircut()
    else:
        h = float(h)
        if not math.isfinite(h) or h < 0:
            raise ValueError('explicit haircut must be finite and >= 0')
    if p is None:
        return None, h
    p = float(p)
    if not math.isfinite(p):
        return p, h
    return (max(0.0, p - h) if h else p), h


def p_yes_from_quantiles(q, line):
    """P(X > line) from equally weighted forecast quantiles (the nov29_live500x rule)."""
    if not q:
        return None
    return sum(1 for x in q if x > line) / len(q)


def p_yes_from_pmf(pmf, line):
    """P(X >= floor(line)+1) from a count PMF (the models/v2/runtime.p_over rule)."""
    if not pmf or line is None:
        return None
    k = math.floor(line) + 1
    if k <= 0:
        return None
    return max(0.0, min(1.0, 1 - sum(pmf[:k])))


def serve_nfl_leg(p_yes_raw, side='yes', ask=None, source='forecast', h=None):
    """Price one NFL leg side.  p_yes_raw is the raw model P(YES).

    Returns dict(model_p, model_pre_nfl_haircut, nfl_haircut, p_source, flags,
    p_ev_ask_capped).  NO side uses 1 - p_yes_raw before the cut.
    """
    if side not in ('yes', 'no'):
        raise ValueError('side must be yes or no')
    if p_yes_raw is None:
        return None
    raw = float(p_yes_raw)
    if not math.isfinite(raw) or not 0 <= raw <= 1:
        raise ValueError('p_yes_raw must be finite and in [0, 1]')
    pre = raw if side == 'yes' else 1.0 - raw
    p, h = apply_nfl_haircut(pre, h)
    out = dict(model_p=round(p, 6), model_pre_nfl_haircut=round(pre, 6), nfl_haircut=h,
               p_source=f'{P_SOURCE_TAG}:{source}', flags=[nfl_haircut_flag(h)] if h else [])
    out['p_ev_ask_capped'] = None if ask is None else round(min(p, float(ask)), 6)
    return out


def nfl_leg_problems(leg):
    """Guard helper: reasons an NFL leg dict was NOT priced through serve_nfl_leg."""
    tk = str(leg.get('ticker') or leg.get('t') or '')
    if not tk.startswith('KXNFL'):
        return []
    out = []
    if not str(leg.get('p_source', '')).startswith(P_SOURCE_TAG):
        out.append('NFL leg p_source is not nfl_served_p_v1 (priced outside models/nfl_served_p.py)')
    if 'nfl_haircut' not in leg:
        out.append('NFL leg has no nfl_haircut field')
    return out
