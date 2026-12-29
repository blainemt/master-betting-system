"""Experimental market-identity wrapper; not installed in the shared grader."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GRADER = ROOT / 'research/model_continuous/cbb_identity_grader.py'
spec = importlib.util.spec_from_file_location('existing_cbb_grader', GRADER)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def market_identity_reason(row, home, away, market):
    reason = g.market_identity_reason(row, home, away, market)
    if reason != 'market_rule_unverified':
        return reason
    if (str(away.get('id', '')) != '2545'
            or away.get('abbreviation') != 'SELA'
            or g.words(away.get('location')) != 'se louisiana'
            or not g.ticker_matches(row, home, away)):
        return reason
    alternative = dict(away, location='Southeastern Louisiana')
    return g.market_identity_reason(row, home, alternative, market)
