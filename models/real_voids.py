"""Offline participation checks for real slips; no venue or statistics requests."""
import json
import math
import os
import re
from pathlib import Path

CHECK = 'void, check venue rule'
FLAG = 'void_leg_check_venue'
ROOT = Path(__file__).resolve().parents[1]


def _name(value):
    return re.sub(r'[^a-z0-9]', '', value.lower())


def cached_box(a, event):
    ident = str(event['event_id'])
    box = getattr(a, '_box', {}).get(ident)
    if box is not None:
        return box
    root = Path(os.environ.get('MB_DATA_DIR', ROOT / 'data'))
    league = event.get('league', 'nba')
    for folder in (f'raw/{league}_box', f'raw/{league}_v2/box'):
        path = root / folder / (ident + '.json')
        if path.exists():
            try:
                data = json.loads(path.read_text())
            except (ValueError, OSError):
                continue
            return data if 'boxscore' in data else {'boxscore': data}
    return None


def participation(box, player):
    """Return DNP/played/unknown; absent only in a populated two-team box."""
    teams = (box or {}).get('boxscore', {}).get('players', [])
    populated = []
    matches = []
    for team in teams:
        athletes = []
        for cat in team.get('statistics', []):
            labels = cat.get('labels') or cat.get('keys') or []
            for row in cat.get('athletes', []):
                athletes.append(row)
                if _name(row.get('athlete', {}).get('displayName', '')) != _name(player):
                    continue
                values = dict(zip(labels, row.get('stats') or []))
                minutes = next((values[k] for k in ('MIN', 'minutes', 'TOI', 'timeOnIce') if k in values), None)
                if minutes is not None:
                    try:
                        matches.append('dnp' if float(str(minutes).replace(':', '.')) == 0 else 'played')
                        continue
                    except ValueError:
                        pass
                matches.append('dnp' if row.get('didNotPlay') else 'played' if row.get('stats') else 'unknown')
        populated.append(bool(athletes))
    if 'played' in matches:
        return 'played'
    if matches:
        return 'dnp' if all(x == 'dnp' for x in matches) else 'unknown'
    return 'dnp' if len(populated) == 2 and all(populated) else 'unknown'


def grade_real(a, row, event, now):
    """Return (handled, result, actual); handled pending prevents network fallback."""
    if row.get('venue') not in ('Dabble', 'Kalshi') or not row.get('ticket_key'):
        return False, None, None
    if not row['market'].startswith('PROP:'):
        return False, None, None
    status = str(event.get('status', '')).lower()
    if any(w in status for w in ('postpon', 'cancel', 'abandon')):
        # Basketball rescheduling window: https://help.dabblefantasy.com/en/articles/12051143-general-game-rules
        # "rescheduled within 48 hours"
        # Original scheduled time is not immutable in events: do not infer expiry.
        return True, CHECK, None
    if not event['completed']:
        return True, None, None
    box = cached_box(a, event)
    if event.get('league') == 'nfl':
        proposal = nfl_pending_decision(row, event, box)
        return True, proposal['result'], proposal['actual']
    # Resolve verified immutable-ID aliases before absence-based real-slip rules.
    from models.grade_evidence import matched_rows
    matches = matched_rows(box or {}, event.get('league'), row['player'])
    participation_name = matches[0][1]['athlete']['displayName'] if matches else row['player']
    state = participation(box, participation_name)
    if state == 'dnp':
        # Dabble: https://help.dabblefantasy.com/en/articles/12051143-general-game-rules
        # "that pick will be considered void"
        # Kalshi: https://help.kalshi.com/en/articles/13823820-combos
        # "A DNP does not on its own refund or cancel the combo."
        return True, 'void' if row['venue'] == 'Dabble' else CHECK, None
    if state == 'unknown':
        return True, None, None
    # Reuse the production stat grader, seeded from disk so it cannot fetch.
    if hasattr(a, '_box'):
        a._box[str(event['event_id'])] = box
    return False, None, None


# NFL categories contain contributors, not complete participation rosters.
NFL_MARKETS = {
    'PROP:player_reception_yds': ('receiving', ('YDS', 'receivingYards')),
    'PROP:player_receptions': ('receiving', ('REC', 'receptions')),
    'PROP:targets6': ('receiving', ('TGTS', 'receivingTargets')),
    'PROP:player_rush_yds': ('rushing', ('YDS', 'rushingYards')),
    'PROP:player_pass_yds': ('passing', ('YDS', 'passingYards')),
}
NFL_WRONG_MARKETS = {'PROP:player_assists', 'PROP:player_goals'}


def nfl_box_evidence(box, player, market):
    """Extract only explicit, unambiguous ESPN category stats; never infer zero.

    A snap row can prove participation but cannot establish a missing receiving
    or rushing statistic. Duplicate conflicting values remain unresolved.
    """
    if market in NFL_WRONG_MARKETS:
        return dict(classification='wrong_sport_market', actual=None)
    if market not in NFL_MARKETS or '&' in player:
        return dict(classification='awaiting_source', actual=None)
    category, keys = NFL_MARKETS[market]
    values = []
    for team in (box or {}).get('boxscore', {}).get('players', []):
        for cat in team.get('statistics', []):
            if cat.get('name') != category:
                continue
            for row in cat.get('athletes', []):
                if _name(row.get('athlete', {}).get('displayName', '')) != _name(player):
                    continue
                if row.get('didNotPlay'):
                    continue
                for labels in (cat.get('labels') or [], cat.get('keys') or []):
                    stats = dict(zip(labels, row.get('stats') or []))
                    for key in keys:
                        if key in stats:
                            try:
                                value = float(stats[key])
                            except (ValueError, TypeError):
                                continue
                            if math.isfinite(value):
                                values.append(value)
    if values and len(set(values)) == 1:
        return dict(classification='explicit_box_stat', actual=values[0])
    return dict(classification='ungradable_missing_box_stat', actual=None)


def nfl_pending_decision(row, event, box):
    """Offline proposal only. No voids and no settlement of ambiguous aliases."""
    evidence = nfl_box_evidence(box, row['player'], row['market'])
    evidence['result'] = None
    if not event.get('completed') or evidence['actual'] is None:
        return evidence
    if row.get('selection') not in ('over', 'under'):
        return evidence
    try:
        line = float(row['line'])
    except (TypeError, ValueError, KeyError):
        return evidence
    if not math.isfinite(line):
        return evidence
    actual = evidence['actual']
    evidence['result'] = ('push' if actual == line else
                          'win' if (actual > line) == (row['selection'] == 'over') else 'loss')
    return evidence


def active_legs(legs):
    return [l for l in legs if l['result'] not in ('void', 'push', CHECK)]
