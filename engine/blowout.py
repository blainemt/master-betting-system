"""Cached pregame NBA risk and opt-in minutes exposure adjustment.

No HTTP. Spread uses the home-team convention (negative means home favorite).
Promotion is deliberately code-controlled; the preregistered replay did not pass.
"""
import math
import request_data
import sqlite3
from datetime import datetime, timezone

MINUTES_ADJUSTMENT_ENABLED = False


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def probability(spread, total=None):
    spread = number(spread)
    if spread is None:
        return None
    total = number(total)
    sd = 12 * math.sqrt(min(280, max(180, total if total and total > 0 else 225)) / 225)
    mean = -spread
    cdf = lambda x: .5 * (1 + math.erf((x - mean) / (sd * math.sqrt(2))))
    return max(0., min(1., cdf(-15) + 1 - cdf(15)))


def risk(league, spread=None, total=None):
    spread = number(spread)
    p = probability(spread, total) if str(league).lower() == 'nba' else None
    high = str(league).lower() == 'nba' and ((spread is not None and abs(spread) >= 10) or (p is not None and p >= .35))
    return dict(blowout_spread=spread, blowout_total=number(total), blowout_prob=p,
                blowout_high=bool(high), blowout_source='unknown')


def cached(row, connection=None):
    key = ('blowout', row.get('league'), row.get('event_id'), row.get('start_utc'),
           row.get('shown_at'), row.get('frozen_at'), id(connection))
    return request_data.once(key, lambda: _cached(row, connection))


def _cached(row, connection=None):
    """Latest recorded pregame line no later than the row's own snapshot time.

    Never treat an alternate prop strike or a post-start snapshot as a spread.
    Read failures are unknown. Optional connection supports one-snapshot callers.
    """
    lg = str(row.get('league', '')).lower()
    empty = risk(lg)
    if lg != 'nba' or not row.get('event_id') or not row.get('start_utc'):
        return empty
    owned = connection is None
    try:
        if owned:
            from recorder.storage import path
            p = path()
            if not p.exists(): return empty
            connection = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
        def ts(v): return datetime.fromisoformat(str(v).replace('Z', '+00:00')).astimezone(timezone.utc)
        start = ts(row['start_utc'])
        cutoff = min(start, ts(row.get('shown_at') or row.get('frozen_at') or datetime.now(timezone.utc).isoformat()))
        lines = connection.execute("SELECT market,selection,line,fetched_at,source FROM line_snapshot WHERE league='nba' AND event_id=? AND market IN ('SPREAD','TOTAL') AND line IS NOT NULL ORDER BY fetched_at DESC,rowid DESC", (str(row['event_id']),)).fetchall()
        spread = total = None
        source = at = None
        for mk, side, value, stamp, src in lines:
            if ts(stamp) >= start or ts(stamp) > cutoff: continue
            # Kalshi ladders are alternate strikes, not consensus pregame spreads.
            if 'kalshi' in str(src).lower(): continue
            value = number(value)
            if mk == 'SPREAD' and spread is None and side in ('home', 'away') and value is not None:
                spread = value if side == 'home' else -value
                source, at = src, stamp
            if mk == 'TOTAL' and total is None and value is not None and value > 0: total = value
        out = risk(lg, spread, total)
        out.update(blowout_source=source or 'unknown', blowout_asof=at)
        return out
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return empty
    finally:
        if owned and connection is not None: connection.close()


def annotate(row):
    # Frozen rows keep their original provenance; older snapshots are hydrated
    # strictly as of their saved shown_at (or current pregame time).
    return dict(row, **cached(row)) if 'blowout_prob' not in row else dict(row)


def label(row):
    r = annotate(row)
    if str(r.get('league', '')).lower() != 'nba': return '—'
    p = r.get('blowout_prob')
    return ('unknown' if p is None else f'{p:.0%} P(15+)') + (' · High' if r.get('blowout_high') else '')


def eligible(row):
    r = annotate(row)
    # Recompute thresholds too: callers cannot override the portfolio gate by
    # passing a stale False high flag alongside a known large spread.
    return not risk(r.get('league'), r.get('blowout_spread'), r.get('blowout_total'))['blowout_high'] and not (
        str(r.get('league', '')).lower() == 'nba' and
        (r.get('blowout_high') or (number(r.get('blowout_prob')) is not None and float(r['blowout_prob']) >= .35)))


def adjusted_minutes(minutes, starter, p, loss=6., bench_gain=3.):
    m, p = number(minutes), number(p)
    if m is None or m <= 0 or p is None or not 0 <= p <= 1 or starter not in (True, False, 0, 1): return minutes
    return min(48., max(0., m + (-loss if starter else bench_gain) * p))


def adjust_projection(mean, minutes, starter, p, enabled=None):
    """Scale the stat mean before its distribution export and tail calibration."""
    if not (MINUTES_ADJUSTMENT_ENABLED if enabled is None else enabled): return mean
    m = number(minutes)
    if m is None or m <= 0: return mean
    return mean * adjusted_minutes(m, starter, p) / m


def pregame_role(row, player):
    """Explicit earlier lineup snapshot only; no inference from future starters."""
    from models.harness import norm_name
    from recorder.storage import path
    if not path().exists(): return None
    try:
        with sqlite3.connect(f'file:{path()}?mode=ro', uri=True) as c:
            rows = c.execute('SELECT player,starter,fetched_at FROM lineup_snapshot WHERE league=? AND event_id=? ORDER BY fetched_at DESC,rowid DESC', ('nba', str(row['event_id']))).fetchall()
        def ts(value): return datetime.fromisoformat(str(value).replace('Z', '+00:00')).astimezone(timezone.utc)
        cutoff = min(ts(row['start_utc']), ts(row.get('shown_at') or row.get('frozen_at') or datetime.now(timezone.utc).isoformat()))
        for name, starter, at in rows:
            if ts(at) < cutoff and norm_name(name) == norm_name(player) and starter in (0, 1): return bool(starter)
    except (sqlite3.Error, KeyError, ValueError, TypeError): pass
    return None


def freeze_lineup(row, connection=None):
    """Stamp confirmed NBA starting-five or NHL participation before row cutoff.

    No historical starter-rate fallback. Missing recorder data stays unknown.
    An optional recorder connection makes this usable in offline fixtures.
    """
    r = dict(row)
    if r.get('league') == 'nhl' and r.get('player') and str(r.get('market', '')).upper().startswith('PROP:') and not r.get('live'):
        from engine.parlay_rules import confirmed_nhl_participation
        role = confirmed_nhl_participation(r, connection)
        # Replace every role alias; stale starter=False must not veto confirmation.
        r.update(starter=role, pregame_starter=role, in_lineup=role)
        if role is not None:
            r['lineup_evidence_source'] = 'lineup_snapshot:confirmed_nhl_participation'
        return r
    if r.get('league') != 'nba' or not r.get('player') or r.get('live'):
        return r
    from models.harness import norm_name
    from engine.parlay_rules import confirmed_lineup_role
    owned = connection is None
    try:
        if not r.get('start_utc') or not (r.get('shown_at') or r.get('frozen_at')):
            return r
        if owned:
            from recorder.storage import path
            if not path().exists(): return r
            connection = sqlite3.connect(path().resolve().as_uri() + '?mode=ro', uri=True)
        rows = connection.execute("SELECT player,team,fetched_at FROM lineup_snapshot WHERE league='nba' AND event_id=? ORDER BY fetched_at DESC,rowid DESC", (str(r['event_id']),)).fetchall()
        def ts(value): return datetime.fromisoformat(str(value).replace('Z', '+00:00')).astimezone(timezone.utc)
        cutoff = min(ts(r['start_utc']), ts(r.get('shown_at') or r['frozen_at']))
        teams = {team for player, team, at in rows if ts(at) < cutoff and norm_name(player) == norm_name(r['player'])}
        if len(teams) != 1: return r
        team = teams.pop()
        # The shared validator checks a complete confirmed five for this team.
        context = dict(r, home=team, home_abbr='freeze_team')
        role = confirmed_lineup_role(context, r['player'], 'freeze_team', conn=connection)
        if role is not None:
            r.update(pregame_starter=role, in_lineup=role,
                     lineup_evidence_source='lineup_snapshot:confirmed_starting_five')
        return r
    except (sqlite3.Error, ValueError, TypeError, KeyError):
        return r
    finally:
        if owned and connection is not None: connection.close()
