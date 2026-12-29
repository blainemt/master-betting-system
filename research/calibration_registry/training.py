"""Small chronology/settlement checks; diagnostics never authorize delivery."""
from .registry import instant


def earlier_binary(row, cutoff):
    try:
        return (row.get('result') in ('win', 'loss') and
                instant(row['shown_at']) < instant(row['start_utc']) <= instant(row['graded_at']) < instant(cutoff))
    except (ValueError, KeyError, TypeError):
        return False


def binary_grade(actual, line, side, status='final', integer_rule='push'):
    if status in ('void','dnp','cancelled'):
        return 'void'
    if actual is None or status != 'final':
        return 'unresolved'
    if side not in ('over','under'):
        return 'unsupported'
    if actual == line and float(line).is_integer() and integer_rule == 'push':
        return 'push'
    won = actual > line if side == 'over' else actual < line
    return 'win' if won else 'loss'
