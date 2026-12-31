"""GB-219 live leg rules for the fast parlay placer (active by default).

R7  route_yes_props_to_prot: unprotected YES player prop -> its *PROT twin ticker when the
    twin market exists. Never dropped by this rule.
R1  ncaab_total_yes_reprice: KXNCAAMBTOTAL YES gets -0.90 on the logit until KenPom
    tempo-variance ships.
R4  winners_curse_penalty: when model_p - side_ask > 0.05, shrink model_p toward the ask by
    the fitted fraction 0.7576 * (model_p - side_ask). Our model stays primary; no ask blend.
Integer threshold: verified already correct (Kalshi 'N+' = X >= N). Audit only.
Shadow only (logged, never applied): injury / minutes / OT / altitude and 0.92 / 0.94 tiers.

Config: research/leg_veto/live_rules_config.json. Env GB219_LIVE_RULES=0 disables everything.
"""
from __future__ import annotations

import datetime
import json
import math
import os
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / 'live_rules_config.json'
SHADOW_LOG = HERE / 'shadow_live_factors.jsonl'

DEFAULTS: Dict[str, Any] = {
    'enabled': True,
    'route_yes_props_to_prot': True,
    'ncaab_total_yes_reprice': False,
    'ncaab_total_yes_logit_shift': -0.90,
    'winners_curse_penalty': False,
    'winners_curse_edge_threshold': 0.05,
    'winners_curse_shrink': 0.7576,
    'shadow_log': True,
}

PROP_STATS = ('PTS', 'REB', 'AST', '3PT', 'PRA', 'STL', 'BLK', 'STOCK', '2D', '3D', 'GOAL', 'SOG',
              'REC', 'RECYDS', 'RSHYDS', 'PASSYDS', 'PASSTDS', 'PASSCOMP', 'ANYTD', 'TD')


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(Path(path or CONFIG_PATH).read_text()))
    except Exception:
        pass
    if os.environ.get('GB219_LIVE_RULES') == '0':
        cfg['enabled'] = False
    return cfg


def _f(x) -> Optional[float]:
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(min(z, 30.0), -30.0)))


def series_of(t: str) -> str:
    return str(t or '').split('-')[0].upper()


def is_player_prop_series(series: str) -> bool:
    s = series.upper()
    if not s.startswith('KX'):
        return False
    body = s[2:]
    for p in ('NCAAF', 'NCAAMB', 'NBA', 'NHL', 'NFL', 'MLB'):
        if body.startswith(p):
            body = body[len(p):]
            break
    body = body.replace('PROT', '')
    return body in PROP_STATS


def prot_twin(ticker: str) -> Optional[str]:
    parts = str(ticker or '').split('-', 1)
    if len(parts) != 2 or 'PROT' in parts[0].upper():
        return None
    return parts[0] + 'PROT-' + parts[1]


def route_yes_props_to_prot(
    legs: Iterable[Dict[str, Any]],
    markets: Dict[str, Any],
    fetch: Optional[Callable[[List[str]], Tuple[Dict[str, Any], Dict[str, Any]]]] = None,
    cfg: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    cfg = cfg or load_config()
    legs = [dict(l) for l in legs]
    summary: Dict[str, Any] = {'rule': 'R7_route_yes_props_to_prot', 'candidates': 0, 'routed': 0,
               'twin_missing': 0, 'twin_not_protected': 0, 'routed_legs': []}
    if not (cfg.get('enabled') and cfg.get('route_yes_props_to_prot')):
        summary['enabled'] = False
        return legs, summary
    todo = []
    for i, l in enumerate(legs):
        t = str(l.get('ticker') or l.get('market_ticker') or '')
        s = series_of(t)
        if str(l.get('side') or 'yes').lower() == 'yes' and 'PROT' not in s and is_player_prop_series(s):
            tw = prot_twin(t)
            if tw:
                todo.append((i, t, tw))
    summary['candidates'] = len(todo)
    need = sorted({tw for _, _, tw in todo if tw not in markets})
    if need and fetch is not None:
        try:
            got, _err = fetch(need)
            markets.update(got or {})
        except Exception as exc:
            summary['fetch_error'] = str(exc)[:200]
    for i, t, tw in todo:
        m = markets.get(tw)
        if not m:
            summary['twin_missing'] += 1
            continue
        if 'designated as protected' not in str(m.get('rules_secondary') or ''):
            summary['twin_not_protected'] += 1
            continue
        l = legs[i]
        l['routed_from_ticker'] = t
        l['ticker'] = tw
        l['market_ticker'] = tw
        l['series'] = series_of(tw)
        l['event_ticker'] = m.get('event_ticker') or l.get('event_ticker')
        l['prot_routed'] = True
        summary['routed'] += 1
        summary['routed_legs'].append({'from': t, 'to': tw})
    return legs, summary


def _model_p(leg: Dict[str, Any]) -> Optional[float]:
    mg = leg.get('model_gate')
    if isinstance(mg, dict) and _f(mg.get('model_p')) is not None:
        return _f(mg.get('model_p'))
    return _f(leg.get('model_p'))


def reprice_leg(leg: Dict[str, Any], cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = cfg or load_config()
    t = str(leg.get('ticker') or leg.get('market_ticker') or '')
    s = series_of(t)
    side = str(leg.get('side') or '').lower()
    mp = _model_p(leg)
    ask = _f(leg.get('side_ask'))
    info: Dict[str, Any] = {'model_p_before': mp, 'side_ask': ask, 'adjustments': []}
    if mp is None:
        info['model_p_after'] = None
        return info
    p = mp
    if cfg.get('ncaab_total_yes_reprice') and s == 'KXNCAAMBTOTAL' and side == 'yes':
        p = _sig(_logit(p) + float(cfg.get('ncaab_total_yes_logit_shift', -0.90)))
        info['adjustments'].append('R1_ncaab_total_yes')
    if cfg.get('winners_curse_penalty') and ask is not None:
        edge = p - ask
        if edge > float(cfg.get('winners_curse_edge_threshold', 0.05)):
            p = p - float(cfg.get('winners_curse_shrink', 0.7576)) * edge
            info['adjustments'].append('R4_winners_curse')
    info['model_p_after'] = round(min(max(p, 1e-4), 1 - 1e-4), 5)
    return info


def apply_live_repricing(
    legs: List[Dict[str, Any]],
    *,
    floor: float = 0.85,
    cfg: Optional[Dict[str, Any]] = None,
    label: str = '',
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    cfg = cfg or load_config()
    summary: Dict[str, Any] = {'enabled': bool(cfg.get('enabled')), 'n_in': len(legs),
                               'r1_repriced': 0, 'r4_penalized': 0, 'dropped_after_reprice': 0}
    if not cfg.get('enabled'):
        return list(legs), [], summary
    kept, dropped, shadow_rows = [], [], []
    for l in legs:
        d = dict(l)
        info = reprice_leg(d, cfg)
        shadow_rows.append(_shadow_row(d, info))
        after = info.get('model_p_after')
        if info['adjustments'] and after is not None:
            before = info['model_p_before']
            d.setdefault('model_p_pre_gb219', before)
            d['model_p'] = after
            mg = d.get('model_gate')
            if isinstance(mg, dict):
                mg = dict(mg)
                mg['model_p_pre_gb219'] = mg.get('model_p')
                mg['model_p'] = after
                d['model_gate'] = mg
            d['gb219_adjustments'] = info['adjustments']
            summary['r1_repriced'] += int('R1_ncaab_total_yes' in info['adjustments'])
            summary['r4_penalized'] += int('R4_winners_curse' in info['adjustments'])
            ask = info.get('side_ask')
            why = []
            if after < floor - 1e-9:
                why.append('gb219 adjusted model_p %.4f < floor %.2f' % (after, floor))
            if ask is not None and after < ask - 1e-9:
                why.append('gb219 adjusted model_p %.4f < side_ask %.4f' % (after, ask))
            if why:
                dropped.append({'ticker': d.get('ticker'), 'side': d.get('side'), 'reasons': why,
                                'stage': 'gb219_live_rules', 'adjustments': info['adjustments'],
                                'model_p_before': before})
                continue
        kept.append(d)
    summary['dropped_after_reprice'] = len(dropped)
    summary['n_out'] = len(kept)
    if cfg.get('shadow_log'):
        _write_shadow(label, shadow_rows, summary)
    return kept, dropped, summary


def _shadow_row(leg: Dict[str, Any], info: Dict[str, Any]) -> Dict[str, Any]:
    t = str(leg.get('ticker') or '')
    p = info.get('model_p_after')
    flags = []
    inj = leg.get('injury_status')
    if inj and str(inj).lower() not in ('active', 'available', 'probable', 'none', 'not listed'):
        flags.append('injury_flag:%s' % str(inj)[:30])
    pm = _f(leg.get('projected_minutes'))
    if pm is not None:
        flags.append('proj_minutes:%.1f' % pm)
    return {'ticker': t, 'side': leg.get('side'), 'model_p_before': info.get('model_p_before'),
            'model_p_after': p, 'side_ask': info.get('side_ask'), 'adjustments': info['adjustments'],
            'shadow_tier_92': (p is not None and p >= 0.92), 'shadow_tier_94': (p is not None and p >= 0.94),
            'shadow_flags': flags}


def _write_shadow(label: str, rows: List[Dict[str, Any]], summary: Dict[str, Any]) -> None:
    try:
        with open(SHADOW_LOG, 'a') as fh:
            fh.write(json.dumps({
                'ts_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                'label': label, 'shadow_only_fields': ['injury', 'minutes', 'OT', 'altitude', 'tier_92', 'tier_94'],
                'summary': summary, 'n_tier_92': sum(r['shadow_tier_92'] for r in rows),
                'n_tier_94': sum(r['shadow_tier_94'] for r in rows), 'legs': rows,
            }, default=str) + '\n')
    except Exception:
        pass
