"""Outcome-free, read-only checks for a selected R789C ladder bracket.

Call audit_bracket(row, all_event_markets) on frozen pregame data only after the
registered capture. It does not amend selection or score outcomes. A full source
and protocol audit remains necessary; this checks only the two specified defects.
"""
from decimal import Decimal, InvalidOperation

def audit_bracket(row, all_event_markets):
    def dec(x):
        value = Decimal(str(x))
        if not value.is_finite():
            raise ValueError('non-finite number')
        return value
    try:
        legs = [row[name] for name in ('lower','middle','upper')]
        k = [dec(x['strike']) for x in legs]
        if not k[0] < k[1] < k[2]:
            raise ValueError('unordered strikes')
        ids = [x['ticker'] for x in all_event_markets if x.get('status') in ('active', 'open')]
        if not all(isinstance(t, str) and t for t in ids):
            raise ValueError('missing ticker')
        duplicate_tickers = sorted({t for t in ids if ids.count(t) > 1})
        mids = [(dec(x['bid']) + dec(x['ask'])) / 2 for x in legs]
        p = ((k[2]-k[1])*mids[0]+(k[1]-k[0])*mids[2])/(k[2]-k[0])
        p = max(Decimal('.01'), min(Decimal('.99'), p))
        exact_gap = p - dec(legs[1]['ask'])
        expected = exact_gap >= Decimal('.05')
        recorded = row.get('candidate')
        return {'duplicate_active_tickers':duplicate_tickers,
                'exact_gap':str(exact_gap), 'candidate_by_exact_decimal':expected,
                'candidate_recorded':recorded,
                'candidate_mismatch':recorded is not expected}
    except (KeyError, ValueError, TypeError, InvalidOperation, ZeroDivisionError) as exc:
        return {'error':f'{type(exc).__name__}: {exc}'}
