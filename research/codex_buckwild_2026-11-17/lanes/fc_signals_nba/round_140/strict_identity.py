"""Research-only fail-closed candidate. Not wired to the live collector."""
def exact_game_or_none(connection, sport, tip, away, home):
    """Return a unique exact ordered-team match near tip; reject missing/ambiguous.

    Caller must authenticate source and schedule, normalize unambiguous team IDs,
    and enforce its own publication/receipt, quote, settlement and date rules.
    """
    if not all(isinstance(x, str) and x.strip() for x in (sport, tip, away, home)):
        return None
    if away == home:
        return None
    matches = connection.execute(
        '''SELECT game_key, tip_time FROM schedule
           WHERE sport=? AND away=? AND home=?
             AND ABS(julianday(tip_time)-julianday(?)) < 0.05
           LIMIT 2''', (sport, away, home, tip)).fetchall()
    return tuple(matches[0]) if len(matches) == 1 else None
