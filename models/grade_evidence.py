"""Strict ESPN player evidence for settlement; no inferred zeros or fuzzy names."""
import math
from models.harness import norm_name

# ESPN summary 401704838 article links Alexandre Sarr to athlete 5160992;
# the same summary and current boxes display Alex Sarr for that immutable ID.
ALIASES = {('nba', 'alexandre sarr'): '5160992'}


def matched_rows(box, league, player):
    ident = ALIASES.get((league, norm_name(player)))
    rows = []
    for team in box.get('boxscore', {}).get('players', []):
        for cat in team.get('statistics', []):
            for row in cat.get('athletes', []):
                athlete = row.get('athlete', {})
                match = str(athlete.get('id')) == ident if ident else norm_name(athlete.get('displayName')) == norm_name(player)
                if match:
                    rows.append((cat, row))
    # Exact normalized names shared by distinct athletes are not evidence.
    ids = {str(r.get('athlete', {}).get('id')) for _, r in rows}
    return rows if len(ids) <= 1 else []


def explicit_dnp(box, league, player):
    rows = matched_rows(box, league, player)
    return bool(rows) and all(r.get('didNotPlay') is True for _, r in rows)


def statistic(box, league, player, specs):
    rows = matched_rows(box, league, player)
    values = []
    for spec in specs:
        found = set()
        for cat, row in rows:
            if row.get('didNotPlay') or len(spec) == 2 and cat.get('name') != spec[0]:
                continue
            labels = cat.get('labels') or cat.get('keys') or []
            stats = row.get('stats') or []
            if spec[-1] not in labels or labels.index(spec[-1]) >= len(stats):
                continue
            value = stats[labels.index(spec[-1])]
            try:
                # Only made-attempted basketball threes uses the first part.
                value = float(str(value).split('-')[0]) if spec[-1] == '3PT' else float(value)
            except (ValueError, TypeError):
                continue
            if math.isfinite(value):
                found.add(value)
        if len(found) != 1:
            return None
        values.append(found.pop())
    return sum(values)
