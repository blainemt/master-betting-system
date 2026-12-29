"""Fail-closed research candidate; not installed in the cohort grader."""
import datetime as dt
import importlib.util
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('round347_guard', ROOT / 'research/model_continuous/round_347/identity_candidate.py')
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
g = legacy.g


def market_identity_reason(row, home, away, market):
    reason = legacy.market_identity_reason(row, home, away, market)
    if reason is not None:
        return reason
    ticker = str(row.get('ticker') or '')
    if market.get('ticker') != ticker:
        return 'market_ticker_mismatch'
    try:
        date = dt.datetime.fromisoformat(row['tip_pt'].replace('Z', '+00:00'))
        if date.tzinfo is None:
            return 'invalid_game_date'
        pt = date.astimezone(ZoneInfo('America/Los_Angeles'))
        home_code = g.normalize(home.get('abbreviation')).upper()
        away_code = g.normalize(away.get('abbreviation')).upper()
        expected = f'KXNCAAMBGAME-{pt:%y%b%d}{away_code}{home_code}-{home_code}'.upper()
        if not home_code or not away_code or home_code == away_code or ticker != expected:
            return 'event_ticker_mismatch'
    except (KeyError, TypeError, ValueError):
        return 'invalid_game_date'
    home_names = {g.words(home.get(k)) for k in g.FIELDS} - {''}
    away_names = {g.words(away.get(k)) for k in g.FIELDS} - {''}
    if str(away.get('id', '')) == '2545' and away.get('abbreviation') == 'SELA' and g.words(away.get('location')) == 'se louisiana':
        away_names.add('southeastern louisiana')
    subtitle = g.words(market.get('yes_sub_title'))
    rule = g.words(market.get('rules_primary'))
    prefixes = {f'if {subtitle} wins the {a} vs {h} game' for a in away_names for h in home_names}
    prefixes |= {f'if {subtitle} wins the {h} vs {a} game' for a in away_names for h in home_names}
    if rule not in prefixes:
        return 'unverified_complete_matchup'
    return None
