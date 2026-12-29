"""Narrow experimental contract matcher; never wired into the shared grader."""
import datetime as dt
import importlib.util
import re
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('grader', ROOT / 'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
RULE = re.compile(r"If (.+?) wins the (.+?) vs (.+?) men's college basketball game originally scheduled for ([A-Za-z]+ \d{1,2}, \d{4}), then the market resolves to Yes\.", re.I)


def identity_reason(row, home, away, market):
    try:
        start = dt.datetime.fromisoformat(str(row['tip_pt']).replace('Z', '+00:00'))
        if start.utcoffset() is None:
            return 'invalid_tip'
        day = start.astimezone(ZoneInfo('America/Los_Angeles')).date()
        hc = g.normalize(home.get('abbreviation')).upper()
        ac = g.normalize(away.get('abbreviation')).upper()
        expected = f'KXNCAAMBGAME-{day:%y%b%d}{ac}{hc}-{hc}'.upper()
        if not hc or not ac or hc == ac or row['ticker'] != expected or market.get('ticker') != expected:
            return 'ticker_mismatch'
        subtitle = str(market.get('yes_sub_title') or '')
        if not g.name_match(subtitle, home) or g.name_match(subtitle, away):
            return 'subtitle_mismatch'
        m = RULE.fullmatch(str(market.get('rules_primary') or ''))
        if not m:
            return 'unsupported_rule'
        selection, first, second, date_text = m.groups()
        if g.words(selection) != g.words(subtitle):
            return 'selection_mismatch'
        try:
            rule_day = dt.datetime.strptime(date_text, '%b %d, %Y').date()
        except ValueError:
            rule_day = dt.datetime.strptime(date_text, '%B %d, %Y').date()
        if rule_day != day:
            return 'rule_date_mismatch'
        def matches_away(name):
            return (g.name_match(name, away) or
                    (str(away.get('id', '')) == '2545' and away.get('abbreviation') == 'SELA'
                     and g.words(away.get('location')) == 'se louisiana'
                     and g.words(name) == 'southeastern louisiana'))
        if not ((matches_away(first) and g.name_match(second, home)) or
                (g.name_match(first, home) and matches_away(second))):
            return 'matchup_mismatch'
        if any(g.name_match(name, home) and matches_away(name) for name in (first, second)):
            return 'ambiguous_matchup'
        return None
    except (KeyError, TypeError, ValueError, OverflowError):
        return 'invalid_input'
