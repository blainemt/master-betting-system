"""Rejected selected-side calibration prototype from the Nov 2 OOS study.

This is a decision calibration map, not a new PMF or a joint/combo probability.
No production caller imports this file. PROMOTED=False prevents even an explicit
version flag from enabling the rejected map. Retained here as a review artifact.
"""
from datetime import datetime, timezone
import math
import os

VERSION = 'ideas-oos-2026-11-02-v1'
PROMOTED = False  # Raw-score improvement did not beat the captured incumbent.
FLAG = 'MB_IDEAS_CALIBRATION'
VALID_AFTER = datetime(2026, 11, 3, tzinfo=timezone.utc)
# Immutable export of validation-selected C21. Source and gates are recorded in
# research/codex_100ideas_2026-11-02/{candidate_artifact,promotion}.json.
INTERCEPT = 0.17362150797478362
SLOPE = 0.35288643509516904
SOURCE_SHA256 = 'f17aea598e5676a84da41d40dd669558561673d9aa759d0ec04ee341eb76b144'
SUPPORTED = {
    'nba': frozenset({'player_points', 'player_rebounds', 'player_assists',
                      'player_threes', 'player_points_rebounds_assists'}),
    'nhl': frozenset({'player_shots_on_goal', 'player_points'}),
    'nfl': frozenset({'player_pass_yds', 'player_rush_yds',
                      'player_reception_yds', 'player_receptions'}),
}


def probability(raw, league, market, side, *, asof=None, state='pre'):
    """Return an explicitly enabled selected-side estimate, or None.

    None means preserve the caller's incumbent path. No I/O, no fitting, no
    market-price substitution, and no claim that this establishes an 80% leg.
    """
    if not PROMOTED or os.getenv(FLAG) != VERSION or state != 'pre':
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or not 0 < raw < 1:
        return None
    if side not in {'over', 'under'} or not isinstance(market, str):
        return None
    market = market.removeprefix('PROP:')
    if market not in SUPPORTED.get(league, ()):
        return None
    asof = asof or datetime.now(timezone.utc)
    if isinstance(asof, str):
        try:
            asof = datetime.fromisoformat(asof.replace('Z', '+00:00'))
        except ValueError:
            return None
    if not isinstance(asof, datetime) or asof.tzinfo is None or asof < VALID_AFTER:
        return None
    p = min(1-1e-6, max(1e-6, raw))
    z = INTERCEPT + SLOPE*math.log(p/(1-p))
    return 1/(1+math.exp(-z))


def receipt(raw, league, market, side, **context):
    p = probability(raw, league, market, side, **context)
    if p is None:
        return None
    return dict(version=VERSION, input=raw, output=p, source_sha256=SOURCE_SHA256,
                fitted_before=VALID_AFTER.isoformat(), kind='selected-side decision calibration',
                combo_probability=False, eighty_percent_certification=False)
