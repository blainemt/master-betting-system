#!/usr/bin/env python3
"""GB-228 / N-20261230-01: pregame projection sanity check (all sports).

Dec 30 2026: the joint team-score model projected Auburn for 22.0 points against a 34.5 Kalshi
main line (Auburn scored 61; Louisville had bowl opt-outs). The trace
(research/ops/gb228/AUBURN_TRACE.md) showed the 2023-trained CFB artifact extrapolating on
out-of-range bowl-season features (12 games played, 14+ rest days) and having no opt-out
information, while the leg still received model_p 0.95.

This check compares the model's own projection with the market main line that the side-first
gate already attaches to every game-line and prop leg (leg["side_first"]):

* game lines: |projection - main_line| above an a-priori per-sport/market limit (points, goals,
  runs; period markets scaled) means the model is missing information -> reject the leg;
* any leg: model main-side probability exceeding the market's main-side price by >= 25 pp on the
  ~50/50 main line (main_line_edge) -> reject.

Limits were set a priori (roughly 2.5-3x the typical model-vs-closing-line error per market) and
were NOT tuned on holdout (Dec 28 2026 - Feb 25 2027) outcomes. Legs without side-first data are
not checked (no narrowing on missing data). Rejections are logged by the mandatory gate.

Flag: MB_PROJECTION_SANITY (default ON). 0/off/false/no disables.
"""
from __future__ import annotations

import os
import re
from typing import Any, Mapping, Optional

FLAG_ENV = "MB_PROJECTION_SANITY"
VERSION = "projection_sanity_v1"
MAX_MAIN_LINE_EDGE = 0.25

# Maximum |model projection - market main line| for full-game markets.
LIMITS = {
    "nba": {"spread": 9.0, "teamtotal": 9.0, "total": 14.0},
    "ncaab": {"spread": 10.0, "teamtotal": 9.0, "total": 14.0},
    "ncaaf": {"spread": 10.5, "teamtotal": 9.5, "total": 14.0},
    "nfl": {"spread": 8.5, "teamtotal": 7.5, "total": 11.0},
    "nhl": {"spread": 1.5, "teamtotal": 1.25, "total": 1.75},
    "mlb": {"spread": 2.5, "teamtotal": 2.0, "total": 3.0},
}
# Period markets: scale the full-game limit (never below a small absolute floor).
PERIOD_SCALE = {"1H": 0.6, "2H": 0.6, "1Q": 0.35, "2Q": 0.35, "3Q": 0.35, "4Q": 0.35,
                "1P": 0.45, "2P": 0.45, "3P": 0.45, "F5": 0.6}
SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"), ("KXNFL", "nfl"),
                ("KXNHL", "nhl"), ("KXMLB", "mlb"))


def enabled() -> bool:
    return str(os.environ.get(FLAG_ENV, "1")).strip().lower() not in ("0", "off", "false", "no")


def _f(x) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and v not in (float("inf"), float("-inf")) else None


def classify(leg: Mapping[str, Any]) -> tuple:
    """Return (sport, kind, period) from the series; kind in spread/teamtotal/total/prop/other."""
    series = str(leg.get("series") or leg.get("ticker") or leg.get("market_ticker") or "").split("-")[0].upper()
    sport = None
    rest = series
    for pre, s in SPORT_PREFIX:
        if series.startswith(pre):
            sport, rest = s, series[len(pre):]
            break
    period = None
    m = re.match(r"^(1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5)", rest)
    if m:
        period, rest = m.group(1), rest[len(m.group(1)):]
    if rest == "TEAMTOTAL":
        kind = "teamtotal"
    elif rest == "SPREAD":
        kind = "spread"
    elif rest == "TOTAL":
        kind = "total"
    elif rest in ("GAME", "WINNER", ""):
        kind = "other"
    else:
        kind = "prop"
    return sport, kind, period


def limit_for(sport: Optional[str], kind: str, period: Optional[str]) -> Optional[float]:
    base = (LIMITS.get(sport or "") or {}).get(kind)
    if base is None:
        return None
    if period:
        sc = PERIOD_SCALE.get(period)
        if sc is None:
            return None
        return round(max(base * sc, 1.0 if sport not in ("nhl", "mlb") else 0.75), 3)
    return base


def check(leg: Mapping[str, Any]) -> tuple:
    """Return (reasons, info). Only adds reasons; never changes a probability."""
    if not enabled():
        return [], {}
    sf = leg.get("side_first")
    if not isinstance(sf, Mapping) or sf.get("status") != "aligned":
        return [], {}
    sport, kind, period = classify(leg)
    info: dict = {"projection_sanity": VERSION}
    reasons = []
    proj, main = _f(sf.get("projection")), _f(sf.get("main_line"))
    if proj is not None and main is not None and kind in ("spread", "teamtotal", "total"):
        lim = limit_for(sport, kind, period)
        gap = proj - main
        info.update(projection=round(proj, 3), main_line=main, projection_gap=round(gap, 3),
                    projection_gap_limit=lim)
        if lim is not None and abs(gap) > lim + 1e-9:
            reasons.append("implausible_projection: %s %s%s projection %.1f vs main line %.1f "
                           "(gap %.1f > %.1f)" % (sport, kind, (" " + period) if period else "",
                                                  proj, main, abs(gap), lim))
    edge = _f(sf.get("main_line_edge"))
    if edge is not None:
        info["main_line_edge"] = round(edge, 4)
        if edge >= MAX_MAIN_LINE_EDGE - 1e-9:
            reasons.append("implausible_projection: main-line model %.3f vs market %.3f (edge %.3f >= %.2f)" % (
                _f(sf.get("model_p_main_side")) or float("nan"), _f(sf.get("market_p_main_side")) or float("nan"),
                edge, MAX_MAIN_LINE_EDGE))
    return reasons, info
