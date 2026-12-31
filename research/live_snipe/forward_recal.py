#!/usr/bin/env python3
"""GB-211 forward-results recalibration of model_p (ladder gate).

Forward Tracker (report_2026-12-30): the model's 0.95+ band hit 93.9% vs raw model_p 97.5%.
This module maps a gate model_p through a monotone curve fitted on Forward Tracker's graded
prospective legs (see fit_forward_recal.py, artifact forward_recal_artifact.json), using the
sport|market curve when fitted, else the sport curve, else the global curve.

recal_p = min(model_p, curve(...)), so recalibration never raises a probability.

Flag: MB_FORWARD_RECAL (default ON). Set to 0/off/false/no to disable.
If the artifact is missing or unreadable, the gate falls back to its current behavior.
"""
from __future__ import annotations

import bisect
import json
import os
import re
from pathlib import Path
from typing import Any, Mapping, Optional

HERE = Path(__file__).resolve().parent
ARTIFACT_PATH = HERE / "forward_recal_artifact.json"
FLAG_ENV = "MB_FORWARD_RECAL"
_CACHE: dict = {}

SERIES_MARKET = (
    ("KXNCAAMBGAME", "ncaab", "moneyline"),
    ("KXNCAAMBSPREAD", "ncaab", "spread"),
    ("KXNCAAMBTOTAL", "ncaab", "total"),
    ("KXNBAPTS", "nba", "player_points"),
    ("KXNBAREB", "nba", "player_rebounds"),
    ("KXNBAAST", "nba", "player_assists"),
    ("KXNBA3PT", "nba", "player_threes"),
    ("KXNHLPTS", "nhl", "player_points"),
)
SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNHL", "nhl"), ("KXNBA", "nba"),
                ("KXNFL", "nfl"), ("KXMLB", "mlb"))


def enabled() -> bool:
    return str(os.environ.get(FLAG_ENV, "1")).strip().lower() not in ("0", "off", "false", "no")


def load_artifact(path: Optional[Path] = None) -> Optional[dict]:
    p = Path(path) if path else ARTIFACT_PATH
    try:
        st = p.stat()
    except OSError:
        return None
    key = (str(p), st.st_mtime_ns, st.st_size)
    if _CACHE.get("key") == key:
        return _CACHE.get("art")
    art = None
    try:
        doc = json.loads(p.read_text())
        grid = doc.get("grid")
        if isinstance(grid, list) and len(grid) >= 2 and isinstance(doc.get("global"), dict) \
                and len(doc["global"].get("y") or []) == len(grid):
            art = doc
    except Exception:  # noqa: BLE001
        art = None
    _CACHE.update(key=key, art=art)
    return art


def clear_cache() -> None:
    _CACHE.clear()


def sport_market_of(leg: Mapping[str, Any]) -> tuple:
    series = str(leg.get("series") or leg.get("ticker") or leg.get("market_ticker") or "").split("-")[0].upper()
    for pre, sport, market in SERIES_MARKET:
        if series.startswith(pre):
            return sport, market
    sport = str(leg.get("sport") or "").lower()
    sport = {"cbb": "ncaab", "cfb": "ncaaf"}.get(sport, sport)
    if not sport:
        for pre, s in SPORT_PREFIX:
            if series.startswith(pre):
                sport = s
                break
    market = str(leg.get("market") or "").lower()
    if not market:
        m = re.sub(r"^KX(NCAAMB|NCAAF|NHL|NBA|NFL|MLB)", "", series)
        market = {"GAME": "moneyline", "SPREAD": "spread", "TOTAL": "total", "PTS": "player_points",
                  "REB": "player_rebounds", "AST": "player_assists", "3PT": "player_threes"}.get(m, m.lower())
    return sport, market


def _interp(grid, ys, x: float) -> float:
    if x <= grid[0]:
        return float(ys[0])
    if x >= grid[-1]:
        return float(ys[-1])
    i = bisect.bisect_right(grid, x)
    x0, x1, y0, y1 = grid[i - 1], grid[i], ys[i - 1], ys[i]
    if x1 == x0:
        return float(y1)
    return float(y0 + (y1 - y0) * (x - x0) / (x1 - x0))


def curve_value(model_p: float, sport: str = "", market: str = "", art: Optional[dict] = None):
    """Return (curve value, curve name) or (None, reason)."""
    art = art if art is not None else load_artifact()
    if art is None:
        return None, "artifact_missing"
    grid = art["grid"]
    sm = "%s|%s" % (sport, market)
    if sm in (art.get("sport_market") or {}):
        c, name = art["sport_market"][sm], sm
    elif sport in (art.get("sport") or {}):
        c, name = art["sport"][sport], "sport:" + sport
    else:
        c, name = art["global"], "global"
    if len(c.get("y") or []) != len(grid):
        c, name = art["global"], "global"
    return _interp(grid, c["y"], float(model_p)), name


def recalibrate(model_p: Optional[float], leg: Mapping[str, Any], art: Optional[dict] = None) -> dict:
    """recal_p = min(model_p, curve). active=False means fall back to current gate behavior."""
    if not enabled():
        return {"active": False, "why": "MB_FORWARD_RECAL off"}
    if model_p is None:
        return {"active": False, "why": "no_model_p"}
    sport, market = sport_market_of(leg)
    cv, name = curve_value(float(model_p), sport, market, art)
    if cv is None:
        return {"active": False, "why": name}
    rp = min(float(model_p), float(cv))
    return {"active": True, "recal_p": round(rp, 6), "curve_value": round(float(cv), 6),
            "curve": name, "sport": sport, "market": market}


def fee_per_contract(ask: float) -> float:
    from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract
    return float(kalshi_taker_fee_per_contract(float(ask), 1))


def gate_reasons(model_p: Optional[float], ask: Optional[float], floor: float, leg: Mapping[str, Any]) -> tuple:
    """Extra gate reasons from the recalibration. Only adds reasons; never removes any.

    Returns (reasons, info)."""
    rc = recalibrate(model_p, leg)
    if not rc.get("active"):
        return [], {"forward_recal": rc.get("why")}
    rp = rc["recal_p"]
    info = {"forward_recal": "on", "recal_p": rp, "recal_curve": rc["curve"], "recal_curve_value": rc["curve_value"]}
    reasons = []
    if rp < float(floor) - 1e-9:
        reasons.append("recal_p %.4f < floor %.2f" % (rp, float(floor)))
    if ask is not None and 0.0 < float(ask) < 1.0:
        fee = fee_per_contract(float(ask))
        info["recal_fee"] = fee
        if rp < float(ask) + fee - 1e-9:
            reasons.append("recal_p %.4f < side_ask %.4f + fee %.4f" % (rp, float(ask), fee))
    return reasons, info
