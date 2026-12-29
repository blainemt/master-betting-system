"""Weekly counterfactual gate diagnostics for a strictly date-bounded paper archive.

Disabled in the daily monitor pending independent seal/source review. Recorded asks,
modeled one-contract fees and game identifiers are not authenticated executions.
"""
import gzip
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

FIRST = '2026-11-06'
LAST = '2026-11-20'
PROP_SERIES = {
    'KXNBA2DPROT', 'KXNBA3PT', 'KXNBAAST', 'KXNBAPRA', 'KXNBAPTS',
    'KXNBAREB', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSOG', 'KXNHLASSIST',
}


def _read(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt') as f:
        return json.load(f)


def _has_symlink(path):
    """Reject symlinks in every existing path component, without resolving them.

    This is a best-effort boundary for a disabled diagnostic, not an atomic
    sandbox or evidence that the contents are free of embargoed records.
    """
    path = Path(path).absolute()
    return any(part.is_symlink() for part in (path, *path.parents))


def paper_gate_table(days, params, *, draws=2000, seed=933):
    """Read only the fixed pre-Nov-21 files; never pass in the sealed pool paths."""
    from engine.alt_ladder import cal_prob
    from research.live_snipe.preplacement_check import kalshi_taker_fee
    from scripts.placer_gate import MARGIN
    from scripts.real_kalshi_leg_loader import game_day

    days = Path(days)
    if _has_symlink(days):
        return {'rows': [], 'exclusions': {}, 'error': 'symlink in paper archive path'}
    if not days.is_dir() or params is None:
        return {'rows': [], 'exclusions': {}, 'error': 'paper archive or parameters unavailable'}
    # Validate the entire selected manifest before reading the first payload.
    # This is not atomic, and path checks cannot certify file contents.
    manifest = []
    for folder in sorted(days.iterdir()):
        d = folder.name
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d) or not FIRST <= d <= LAST:
            continue  # boundary is enforced before opening a file
        if _has_symlink(folder):
            return {'rows': [], 'exclusions': {}, 'error': 'symlink in paper date path'}
        if not folder.is_dir():
            continue
        files = sorted(folder.glob('leg_grades_*.json.gz'))
        if not files:
            continue
        cp = folder / 'candidates.json.gz'
        if not cp.is_file() and not cp.is_symlink():
            cp = folder / 'candidates.json'
        if _has_symlink(files[-1]) or _has_symlink(cp):
            return {'rows': [], 'exclusions': {}, 'error': 'symlink in paper data path'}
        manifest.append((d, cp, files[-1]))

    groups, exclusions, seen = defaultdict(list), Counter(), set()
    loaded = []
    for d, cp, grade_path in manifest:
        candidates = {}
        if cp.is_file():
            for c in _read(cp).get('candidates_included', []):
                candidates[(c.get('ticker'), c.get('side'))] = c
        grades = _read(grade_path)
        loaded.append(d)
        for r in grades:
            ticker, side = r.get('ticker', ''), str(r.get('side', '')).lower()
            td = game_day(ticker)
            if not td or not FIRST <= td <= LAST:
                exclusions['missing_or_outside_ticker_date'] += 1; continue
            if side not in ('yes', 'no') or r.get('grade') not in ('win', 'loss'):
                exclusions['invalid_side_or_grade'] += 1; continue
            try:
                p, ask = float(r['model_p']), float(r['ask'])
            except (ValueError, TypeError, KeyError):
                exclusions['missing_model_or_ask'] += 1; continue
            if not (math.isfinite(p) and math.isfinite(ask) and 0 < p < 1 and 0 < ask < 1):
                exclusions['invalid_probability'] += 1; continue
            sport = str(r.get('league') or '').lower()
            series = ticker.split('-')[0]
            if sport not in ('nba', 'nhl') or not ticker.startswith('KX' + sport.upper()) or series not in PROP_SERIES:
                exclusions['unsupported_sport_or_market'] += 1; continue
            key = (d, ticker, side)
            if key in seen:
                exclusions['duplicate_slate_ticker_side'] += 1; continue
            seen.add(key)
            cal = cal_prob(p, ask, sport, 'PROP', params)
            if cal is None or not math.isfinite(cal) or not 0 <= cal <= 1:
                exclusions['missing_calibration'] += 1; continue
            fee = kalshi_taker_fee(ask, 1)
            match = candidates.get((ticker, side)) or {}
            if not match.get('event_id'):
                exclusions['missing_candidate_event_id'] += 1
            week = (date.fromisoformat(d) - timedelta(days=date.fromisoformat(d).weekday())).isoformat()
            row = {'y': int(r['grade'] == 'win'), 'p': p, 'cp': cal, 'ask': ask,
                   'fee': fee}
            groups[(week, sport, 'all')].append(row)
            groups[(week, sport, 'pass')]
            if cal >= ask + fee + MARGIN:
                groups[(week, sport, 'pass')].append(row)

    result = []
    for (week, sport, selection), rows in sorted(groups.items()):
        n = len(rows)
        if not n:
            result.append(dict(week=week, sport=sport, selection=selection, n=0, wins=0, games=None,
                               hit=None, model=None, cal_p=None, ask=None, hit_minus_cal_p=None,
                               cost_dollars=0., net_dollars=0., roi=None, ev_per_contract=None, ev_ci95=None))
            continue
        wins = sum(r['y'] for r in rows)
        cost = sum(r['ask'] + r['fee'] for r in rows)
        net = wins - cost
        # Neither candidate event IDs nor ticker fragments have been verified as
        # physical games. Suppress both counts and intervals until they are.
        result.append(dict(week=week, sport=sport, selection=selection, n=n, wins=wins,
                           games=None, hit=wins/n, model=sum(r['p'] for r in rows)/n,
                           cal_p=sum(r['cp'] for r in rows)/n, ask=sum(r['ask'] for r in rows)/n,
                           hit_minus_cal_p=wins/n-sum(r['cp'] for r in rows)/n,
                           cost_dollars=cost, net_dollars=net, roi=net/cost,
                           ev_per_contract=net/n, ev_ci95=None))
    return {'rows': result, 'exclusions': dict(exclusions), 'loaded_dates': loaded,
            'first_date': FIRST, 'last_date': LAST, 'draws': draws, 'seed': seed,
            'method': 'exposed paper archive; counterfactual current gate; one-contract fee proxy, not fills; game identity unverified, counts and intervals suppressed'}
