"""Opt-in review policy v1 (2026-11-02), independent of frozen artifacts.

These are conservative decision estimates, not a promoted fitted model. Existing
app routes remain untouched. Callers must supply explicit evidence and revalidate
before offering a pregame leg. No file/network/database side effects.
"""
from datetime import datetime, timezone
import math

VERSION = 'codex-conservative-2026-11-02-v1'
BAD = {'out', 'questionable', 'doubtful', 'injured reserve', 'day-to-day',
       'suspension', 'suspended', 'physically unable to perform'}


def probability(raw, league, market, *, ask=None):
    """Never increase input p; shrink and quarantine unsupported high tails.

    NFL/NHL cannot become an 80% anchor on this short forward record. NBA points,
    threes, and combo markets are also withheld from the 80% anchor pool. Quote
    cap is a disagreement guard, not an estimate learned from market prices.
    """
    if raw is None or not math.isfinite(raw) or not 0 <= raw <= 1:
        return None
    stat = market.removeprefix('PROP:').removeprefix('player_')
    if 'td' in stat or 'touchdown' in stat or stat == 'goals':
        return None  # no independently validated TD/goal distribution
    if league not in {'nba', 'nfl', 'nhl'}:
        return None
    weight = .8 if league == 'nba' else .65
    ceiling = .90 if league == 'nba' and stat in {'rebounds', 'assists'} else .79
    if league == 'nhl' and stat == 'shots_on_goal':
        ceiling = .69
    if league == 'nba' and stat in {'points_assists', 'points_rebounds', 'rebounds_assists', 'points_rebounds_assists', 'blocks_steals'}:
        weight, ceiling = .5, .69
    if league == 'nba' and stat == 'points':
        ceiling = .64
    p = min(raw, .5 + weight * (raw - .5), ceiling)
    if ask is not None:
        if not math.isfinite(ask) or not 0 < ask < 1:
            return None
        p = min(p, ask + .03)
    return max(0., p)


def eligible(row, now, *, minimum=.80, require_starter=True, max_age_hours=48):
    """Fail closed on stale/missing timing, injury and role evidence."""
    reasons = []
    def timestamp(k):
        try:
            d = datetime.fromisoformat(row[k].replace('Z', '+00:00'))
            return d if d.tzinfo else None
        except (KeyError, ValueError, TypeError, AttributeError):
            return None
    if now.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    start, captured, injuries, projection = (timestamp(k) for k in
        ('start_utc', 'captured_at', 'injuries_at', 'generated'))
    if start is None or start <= now or row.get('state') != 'pre':
        reasons.append('not_verified_pregame')
    for label, t, age in [('quote', captured, 15/60), ('injury', injuries, 1),
                           ('projection', projection, max_age_hours)]:
        if t is None or not 0 <= (now-t).total_seconds() <= age*3600:
            reasons.append(label + '_stale_or_missing')
    injury = row.get('injury_status')
    if injury is None or str(injury).lower() in BAD:
        reasons.append('injury_unresolved')
    if row.get('cold_start') or (row.get('history_n') or 0) < 5:
        reasons.append('insufficient_role_history')
    if row.get('league') == 'nba':
        if (row.get('minutes') or 0) < 25:
            reasons.append('low_minutes')
        if require_starter and row.get('starter_confirmed') is not True:
            reasons.append('starter_unconfirmed')
    if row.get('blowout_spread') is not None and abs(row['blowout_spread']) >= 12:
        reasons.append('blowout_spread_12plus')
    p = probability(row.get('raw'), row.get('league'), row.get('market', ''), ask=row.get('ask'))
    if p is None or p < minimum:
        reasons.append('below_probability_floor_or_unsupported')
    return dict(eligible=not reasons, p=p, reasons=reasons, policy=VERSION)


def validate_slip(rows, venue):
    """Structural constraints that cannot be rescued with added weak legs."""
    reasons=[]; names=[r['player_key'] for r in rows]
    if len(set(names)) != len(names): reasons.append('duplicate_player')
    if venue == 'Dabble':
        teams={}
        for r in rows:
            stat=r['market'].removeprefix('PROP:').removeprefix('player_')
            if stat=='points': teams[r['team']]=teams.get(r['team'],0)+1
            if ('td' in stat or 'touchdown' in stat) and r['selection'] != 'over':
                reasons.append('td_must_be_more')
            if r.get('board_verified') is not True: reasons.append('board_unverified')
        if any(n>1 for n in teams.values()): reasons.append('multiple_points_same_team')
    else:
        for r in rows:
            if r.get('selection') != 'over' or r.get('p',0)<.8:
                reasons.append('requires_yes_80plus')
            if r.get('board_verified') is not True: reasons.append('board_unverified')
            if venue == 'DK' and r.get('league')=='nfl' and 'yds' in r['market'] and r.get('threshold',0)<20:
                reasons.append('dk_yardage_below_20')
    return sorted(set(reasons))
