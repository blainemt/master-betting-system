"""Pure placement guards; prices and quote percentages are fractions.

An empty successful injury report must be marked fresh_ok=True. None always
means failure. Names and team aliases are normalized before comparison.
"""
import math
import re
import unicodedata

MIN_PCT_FLOOR = 0.60
YES_MAX_PRICE = 0.95
_TEAM_ALIASES = {'NY': 'NYK', 'UTAH': 'UTA', 'GS': 'GSW', 'SJ': 'SJS',
                 'NJ': 'NJD', 'SA': 'SAS', 'NO': 'NOP', 'WSH': 'WAS'}


def _team(team):
    key = str(team or '').strip().upper()
    return _TEAM_ALIASES.get(key, key)


def _name(name):
    value = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode().lower()
    value = re.sub(r'[^a-z0-9 ]', '', value)
    return re.sub(r'\s+(?:jr|sr|ii|iii|iv|v)$', '', ' '.join(value.split())).strip()


def _report(report):
    result = {}
    if isinstance(report, dict):
        rows = report.items()
    elif isinstance(report, list):
        rows = ((item.get('team'), [item.get('player')]) for item in report
                if isinstance(item, dict) and str(item.get('status', '')).strip().lower() == 'out')
    else:
        rows = ()
    for team, names in rows:
        if isinstance(names, str):
            names = [names]
        for name in names or []:
            if _name(name):
                result.setdefault(_team(team), {})[_name(name)] = name
    return result


def new_out_drop(legs, fresh_injury_report, baseline_out=None, *, fresh_ok=False):
    """Drop non-CBB legs for new team Outs or the leg's own current Out.

    A None report always fails closed; {} is valid only with fresh_ok=True.
    If baseline_out is None, each leg's out_at_build supplies its baseline.
    """
    fresh = _report(fresh_injury_report)
    failed = fresh_injury_report is None or (not fresh_injury_report and not fresh_ok)
    baseline = _report(baseline_out) if baseline_out is not None else None
    kept, dropped = [], []
    for leg in legs:
        if str(leg.get('sport', '')).lower() == 'cbb':
            kept.append(leg)
            continue
        team = _team(leg.get('team'))
        if failed:
            reason = 'no fresh injury report'
        else:
            current = fresh.get(team, {})
            own = _name(leg.get('player') or leg.get('leg'))
            built = baseline if baseline is not None else _report({team: leg.get('out_at_build') or []})
            new = sorted(set(current) - set(built.get(team, {})))
            if own and own in current:
                reason = 'player Out: ' + str(current[own])
            elif new:
                reason = 'new team Out: ' + ', '.join(str(current[n]) for n in new)
            else:
                reason = None
        (dropped if reason else kept).append({'leg': leg, 'reason': reason} if reason else leg)
    return kept, dropped


def reject_yes_ge_95c(legs):
    """Reject YES legs at or above 95 cents, or without a valid price."""
    kept, rejected = [], []
    for leg in legs:
        reason = None
        if str(leg.get('side') or 'yes').lower() == 'yes':
            price = leg.get('ask_at_place') if leg.get('ask_at_place') is not None else leg.get('live_ask')
            try:
                price = float(price)
                if not math.isfinite(price) or not 0 <= price <= 1:
                    raise ValueError
                if price >= YES_MAX_PRICE:
                    reason = 'YES price >= 0.95'
            except (TypeError, ValueError, OverflowError):
                reason = 'missing or invalid YES price'
        (rejected if reason else kept).append({'leg': leg, 'reason': reason} if reason else leg)
    return kept, rejected


def effective_minpct(env_value):
    """Return the non-overridable floor, raised by a finite numeric value."""
    try:
        value = float(env_value)
        return max(MIN_PCT_FLOOR, value) if math.isfinite(value) else MIN_PCT_FLOOR
    except (TypeError, ValueError, OverflowError):
        return MIN_PCT_FLOOR


def enforce_min_quote(quote, minpct_override=None):
    floor = effective_minpct(minpct_override)
    try:
        pct = quote.get('pct')
        if pct is None and quote.get('y') is not None and quote.get('posted_mult') is not None:
            y, posted = float(quote['y']), float(quote['posted_mult'])
            if not math.isfinite(y) or not math.isfinite(posted) or y <= 0 or posted <= 0:
                raise ValueError
            pct = (1 / y) / posted
        pct = float(pct)
        if not math.isfinite(pct) or pct < 0:
            raise ValueError
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False, ['pct missing or invalid'], floor
    if pct < floor:
        return False, [f'pct below {floor:.2f}'], floor
    return True, [], floor
