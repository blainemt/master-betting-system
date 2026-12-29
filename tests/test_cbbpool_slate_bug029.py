"""BUG-029: dec09_hp/cbbpool.py picked forecasts by SLATE_DATE env else a hard-coded '2026-12-09', while it fetched
Kalshi markets for today's PT slate (slate_of.kalshi_token()). Run on any later day without the env, the forecast set was
empty (Dec 9 games already tipped) and the CBB pool silently came out empty."""
import os, re, sys
HERE = os.path.join(os.path.dirname(__file__), '..', 'research', 'live_snipe', 'dec09_hp')
SRC = open(os.path.join(HERE, 'cbbpool.py')).read()

def test_no_hardcoded_slate_default():
    assert not re.search(r"get\('SLATE_DATE',\s*'20\d\d-\d\d-\d\d'\)", SRC)

def test_forecast_filter_uses_slate_of():
    assert "SLATE_CBB=__import__('slate_of').slate_date()" in SRC
    fline = [l for l in SRC.splitlines() if l.startswith('F=[')][0]
    assert "pacific_date']==SLATE_CBB" in fline

def test_empty_forecast_warning():
    assert 'if not F:' in SRC and 'WARNING cbbpool' in SRC

def test_slate_date_follows_env_and_today(monkeypatch):
    sys.path.insert(0, HERE)
    import slate_of
    monkeypatch.setenv('SLATE_DATE', '2026-12-11')
    assert slate_of.slate_date([]) == '2026-12-11'
    monkeypatch.delenv('SLATE_DATE')
    from datetime import datetime
    from zoneinfo import ZoneInfo
    assert slate_of.slate_date([]) == datetime.now(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d')
    assert slate_of.slate_date(['x', '--date', '2026-12-12']) == '2026-12-12'
