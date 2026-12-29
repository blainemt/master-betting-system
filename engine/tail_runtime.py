"""Stdlib runtime for the TAILCAL calibrators (research/engine/TAILCAL.md) and play probability (data/engine/play_prob.json).

adjust(league, market, selection, p_side_raw, p_market_side=None, injury_status=None) -> dict:
  p_if_plays  calibrated P(selection wins | player plays). Rule: market_blend when a market fair at this exact strike exists,
              else measured Kalshi far-over shift when distance_sd is in [0.5,1.5) for a studied prop,
              else book_strike beta, else the league's most conservative
              book_strike map (method='proxy-worst-case:<market>'), else raw (method='raw-uncalibrated').
  play_prob   P(player appears) from the 5 PM ET official-report status table (ESPN Day-To-Day treated as Questionable).
  prob        play_prob * p_if_plays: probability the leg actually wins (a DNP void is never a win).
Raw probability is always returned unchanged as raw."""
import json, math, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


def _load(name):
    fp = os.path.join(ROOT, 'data', 'engine', name)
    try:
        mt = os.path.getmtime(fp)
        if _CACHE.get(fp, (None,))[0] != mt:
            with open(fp) as f: _CACHE[fp] = (mt, json.load(f))
        return _CACHE[fp][1]
    except (OSError, ValueError):
        return None


def _clip(p): return min(1 - 1e-6, max(1e-6, float(p)))
def _logit(p): p = _clip(p); return math.log(p / (1 - p))
def _expit(x): return 1 / (1 + math.exp(-x)) if x > -700 else 0.0


def _bs(coef, p):
    a, b, c = coef; p = _clip(p)
    return _expit(a * math.log(p) - b * math.log(1 - p) + c)


def calibrate_over(league, market, p_over, p_market_over=None):
    allc = (_load('tail_calibrator.json') or {}).get('markets', {})
    cal = allc.get(f'{league}|{market.removeprefix("PROP:")}')
    if not cal:
        # No fitted calibrator for this market (e.g. NBA combos): apply the league's most conservative fitted book_strike map
        # (the one pulling p_over closest to 0.5). Heuristic, not pre-registered; labelled so it is never mistaken for a fit.
        cands = [(abs(_bs(c['book_strike']['coef'], p_over) - .5), k) for k, c in allc.items() if k.startswith(league + '|') and c.get('book_strike')]
        if not cands: return p_over, 'raw-uncalibrated'
        k = min(cands)[1]
        return _bs(allc[k]['book_strike']['coef'], p_over), 'proxy-worst-case:' + k.split('|', 1)[1]
    if p_market_over is not None and cal.get('market_blend'):
        a, b, c = cal['market_blend']['coef']
        return _expit(a * _logit(p_over) + b * _logit(p_market_over) + c), 'market_blend'
    if cal.get('book_strike'): return _bs(cal['book_strike']['coef'], p_over), 'book_strike'
    return p_over, 'raw-uncalibrated'


def kalshi_far_over_shift(league, market, p_over, distance_sd=None):
    """Apply measured realized-minus-predicted bias in signed main-line SD bins.

    Missing distance and unstudied markets are unchanged; never infer distance
    from a probability or extend prop findings to game totals/spreads.
    """
    if distance_sd is None or not math.isfinite(distance_sd):
        return p_over
    for cell in (_load('kalshi_tail_correction.json') or {}).get('bins', []):
        if (cell['league'] == league and cell['market'] == market.removeprefix('PROP:')
                and cell['min_sd'] <= distance_sd < cell['max_sd']):
            return _clip(p_over + cell['shift'])
    return p_over


def play_prob(injury_status):
    s = str(injury_status or '').strip().lower()
    if s in ('', 'not listed', 'available', 'active'): return 1.0, 'not listed'
    key = {'day-to-day': 'Questionable', 'gtd': 'Questionable', 'game time decision': 'Questionable'}.get(s, s.title())
    t = (_load('play_prob.json') or {}).get('table', {}).get(key)
    if t: return float(t['p_play']), f'{key} (official-report history, n={t["n"]})'
    if key == 'Out': return 0.0, 'Out'
    return None, f'{key}: no estimate'


def adjust(league, market, selection, p_side_raw, p_market_side=None, injury_status=None, distance_sd=None):
    if p_side_raw is None: return None
    over = selection == 'over'
    po = p_side_raw if over else 1 - p_side_raw
    pm = None if p_market_side is None else (p_market_side if over else 1 - p_market_side)
    pc, method = calibrate_over(league, market, po, pm)
    if over and method != 'market_blend':
        shifted = kalshi_far_over_shift(league, market, po, distance_sd)
        if shifted != po:
            pc, method = shifted, 'kalshi-far-over-shift'
    p_if = pc if over else 1 - pc
    pp, src = play_prob(injury_status)
    return dict(raw=p_side_raw, p_if_plays=p_if, method=method, play_prob=pp, play_source=src,
                prob=None if pp is None else pp * p_if)
