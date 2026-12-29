"""Bugs BUG-012 (Dec 9 2026): receipt slate_date from the legs actually placed, not a hard-coded date.
Order: SLATE_DATE env -> most common game date in the leg tickers (Kalshi '-26DEC09...' segment) -> default.
Logging/bookkeeping only; nothing here selects or prices legs."""
import os, re, collections
_MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
_RX = re.compile(r'-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})')

def ticker_date(t):
    m = _RX.search(str(t or ''))
    if not m: return None
    return '20%s-%02d-%s' % (m.group(1), _MON[m.group(2)], m.group(3))

def receipt_slate(tickers, default=None):
    env = os.environ.get('SLATE_DATE')
    if env: return env[:10]
    c = collections.Counter(d for d in (ticker_date(t) for t in tickers or []) if d)
    return c.most_common(1)[0][0] if c else default

# ---- Dec 9 2026 (Bet Placer, Grok Bot decision before the Dec 9 10 AM wave): slate-date helpers so the Dec 8 wave
# scripts (fwpool / pp3 / pp4 / livegate / guards) stop hard-coding 26DEC08 / 20261208.
# Order: --date YYYY-MM-DD arg -> SLATE_DATE env -> today in America/Los_Angeles.
import sys as _sys
from datetime import datetime as _dt
_MON_ABBR = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()

def slate_date(argv=None):
    argv = _sys.argv if argv is None else argv
    for i, a in enumerate(argv):
        if a == '--date' and i + 1 < len(argv): return argv[i + 1][:10]
        if a.startswith('--date='): return a.split('=', 1)[1][:10]
    env = os.environ.get('SLATE_DATE')
    if env: return env[:10]
    try:
        from zoneinfo import ZoneInfo
        return _dt.now(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d')
    except Exception:
        return _dt.now().strftime('%Y-%m-%d')

def kalshi_token(slate=None):
    """'2026-12-09' -> '26DEC09' (Kalshi event date token)."""
    s = (slate or slate_date())[:10]
    y, m, d = s.split('-')
    return '%s%s%s' % (y[2:], _MON_ABBR[int(m) - 1], d)

def espn_dates(slate=None):
    """'2026-12-09' -> '20261209' (ESPN scoreboard dates= param)."""
    return (slate or slate_date())[:10].replace('-', '')
