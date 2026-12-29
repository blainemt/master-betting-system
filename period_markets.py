"""Offline period-market metadata. Quote presence never implies model support."""
import math

PERIODS = {
    'nfl': ('1H', '2H', 'Q1', 'Q2', 'Q3', 'Q4'),
    'nba': ('1H', '2H', 'Q1', 'Q2', 'Q3', 'Q4'),
    'nhl': ('P1', 'P2', 'P3'),
    'mlb': ('F5',),
}
# Exact aliases only: never infer periods from a live clock or a full-game line.
_SUFFIXES = {'h1': '1H', 'h2': '2H', 'q1': 'Q1', 'q2': 'Q2',
             'q3': 'Q3', 'q4': 'Q4', 'p1': 'P1', 'p2': 'P2',
             'p3': 'P3', '1st_5_innings': 'F5', 'f5': 'F5'}
_BASES = {'h2h': 'ML', 'h2h_3_way': 'ML_3_WAY', 'spreads': 'SPREAD',
          'totals': 'TOTAL', 'alternate_spreads': 'ALT_SPREAD',
          'alternate_totals': 'ALT_TOTAL', 'ml': 'ML', 'spread': 'SPREAD',
          'total': 'TOTAL'}
_MARKETS = {f'{base}_{suffix}': (kind, period)
            for base, kind in _BASES.items() for suffix, period in _SUFFIXES.items()}
_MARKETS.update({f'{period.lower()}_{kind.lower()}': (kind, period)
                 for period in _SUFFIXES.values() for kind in _BASES.values()})


def map_period_market(league, market):
    """Return canonical metadata for known feed strings, or None (unsupported).

    Three-way and alternate settlement families remain distinct from main lines.
    This maps names only; it does not validate settlement, freshness or prices.
    """
    match = _MARKETS.get(str(market).strip().lower())
    if match is None or match[1] not in PERIODS.get(str(league).lower(), ()):
        return None
    kind, period = match
    return {'period': period, 'period_market': kind,
            'period_status': 'DEFERRED' if str(league).lower() == 'mlb' else 'UNSUPPORTED',
            'period_model_probability': None}


def tag_period_quote(league, quote):
    """Copy a stored quote with period tags; never change its original fields.

    Optional freeze consumers can retain these tags as quote evidence only.
    No candidate, probability, EV, or publishable list row is generated here.
    """
    row = dict(quote)
    tags = map_period_market(league, row.get('market'))
    if tags:
        row.update(tags)
    return row


def _has_price(row):
    # Stored quotes use American price; cached exchange rows can use a dollar ask.
    try:
        price = float(row.get('price'))
        if math.isfinite(price) and abs(price) >= 100:
            return True
    except (TypeError, ValueError):
        pass
    try:
        ask = float(row.get('ask'))
        return math.isfinite(ask) and 0 < ask < 1
    except (TypeError, ValueError):
        return False


def period_availability(league, quotes=()):
    """All canonical periods, with explicit empty and unsupported model states.

    Counts are stored quote observations, not current executable offers.
    """
    league = str(league).lower()
    counts = dict.fromkeys(PERIODS.get(league, ()), 0)
    for quote in quotes:
        row = dict(quote)
        tags = map_period_market(league, row.get('market'))
        if tags and _has_price(row):
            counts[tags['period']] += 1
    return [{'period': period, 'quote_count': count,
             'status': 'DEFERRED' if league == 'mlb' else 'QUOTE PRESENT' if count else 'UNSUPPORTED',
             'model_status': 'UNAVAILABLE', 'model_probability': None}
            for period, count in counts.items()]


def freeze_period_availability(c, start, end, as_of, sport='all'):
    """Offline stored observations for the list's event day, never model readiness.

    Missing source tables/columns fail closed to explicit zero coverage. Counts
    include only dated pregame observations captured by the freeze timestamp;
    they do not establish freshness or executable prices.
    """
    leagues = tuple(PERIODS) if sport == 'all' else (str(sport).lower(),)
    result = {league: period_availability(league) for league in leagues}
    event_cols = {r[1] for r in c.execute('PRAGMA table_info(events)')}
    quote_cols = {r[1] for r in c.execute('PRAGMA table_info(quotes)')}
    if not {'event_id', 'league', 'start_utc'} <= event_cols or not {
            'event_id', 'market', 'price', 'fetched_at', 'pregame'} <= quote_cols:
        return result
    for league in leagues:
        quotes = c.execute('''SELECT q.market, q.price FROM quotes q
            JOIN events e ON e.event_id=q.event_id
            WHERE lower(e.league)=? AND julianday(e.start_utc)>=julianday(?)
            AND julianday(e.start_utc)<julianday(?) AND q.pregame=1
            AND julianday(q.fetched_at)<=julianday(?)
            AND julianday(q.fetched_at)<julianday(e.start_utc)''',
            (league, start, end, as_of))
        result[league] = period_availability(league,
            ({'market': row[0], 'price': row[1]} for row in quotes))
    return result
