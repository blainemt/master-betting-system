"""Provenance label for pick_log.cal_p (Bugs BUG-009, Dec 9 2026).

pick_log.cal_p has been the raw model probability on every row since cal_blend_v1 was switched off (live=false after
failing its walk-forward gate), but nothing on the row said so. This module labels, without changing any probability,
which calibrator (if any) produced a stored cal_p:

  cal_source  : "raw" when no calibrator was applied (calibration off / gate failed / group missing / no model),
                else the calibrator name, e.g. "cal_blend_v1", "cal_blend_v1_platt", "matchup_terms_v1:<term>".
  cal_applied : True only when a live calibrator actually transformed the raw model probability.

It mirrors the branch order of engine.cal_blend.cal_prob (matchup term -> live check -> blend -> platt -> raw) and is
read-only: it never writes params or probabilities."""
import os

CAL_BLEND_NAME = 'cal_blend_v1'
MATCHUP_NAME = 'matchup_terms_v1'


def _live_matchup_term(model, side, league, ctx):
    """Name of the single live matchup term that matchup_terms.adjust() would use for this row, else None.
    Mirrors engine.matchup_terms.adjust(): exactly one live term for the league, and its features available."""
    from engine import matchup_terms
    P = matchup_terms._load(matchup_terms.PARAMS)
    if not P or ctx is None or model is None:
        return None
    live = [(t, c) for t, c in P.get('terms', {}).items()
            if c.get('live') and matchup_terms.LEAGUE.get(t) == str(league).lower()]
    if len(live) != 1:
        return None
    term, cfg = live[0]
    return term if matchup_terms._apply(term, cfg, model, side, ctx) is not None else None


def calibrator_live():
    """True if cal_blend_v1 is live or any matchup term is live."""
    from engine import cal_blend, matchup_terms
    P = cal_blend.params()
    return bool(P and P.get('live')) or matchup_terms.any_live()


def describe(model, market=None, side=None, league=None, ctx=None, cal_p=None):
    """Return (cal_source, cal_applied) for a cal_p computed by engine.cal_blend.cal_prob(model, market, side, league, ctx)."""
    from engine import cal_blend
    if model is None or cal_p is None:
        return 'raw', False
    term = _live_matchup_term(model, side, league, ctx)
    if term is not None:
        return f'{MATCHUP_NAME}:{term}', True
    P = cal_blend.params()
    if not P or not P.get('live'):
        return 'raw', False
    key = f'{side}|{league}'
    if market is not None and 0 < market < 1 and key in P.get('blend', {}):
        return CAL_BLEND_NAME, True
    if key in P.get('platt', {}):
        return CAL_BLEND_NAME + '_platt', True
    return 'raw', False
