#!/usr/bin/env python3
"""CLA-204 shadow prototype: audit labels taken from the linked-blog claims.

STATUS: written in a runner that refuses Python. This file has NEVER been executed.
First test before any use: feed it R/CLA-183_scripts/wf.jsonl rows (fields a, m, c, g, d, y)
and check that rank_top16(rows, key="mid") reproduces 204 hits on the 13 full slates and
key="edge" (restricted to c >= 0.90) reproduces 156 (report section 4.2).

Research only. Reads JSONL, writes JSONL. Opens no database, places nothing, stake is always 0.
"""
from __future__ import annotations

import bisect
import json
from collections import defaultdict
from typing import Iterable, Optional

MAX_WIDTH = 0.05          # quotes wider than 5c are not used as a probability (CLA-125)
ALERT_MODEL_FLOOR = 0.90  # model says 90%+ ...
ALERT_MID_CEIL = 0.85     # ... while the market says under 85c
GAP_BAND = 0.05
WIND_MPH = 15.0           # same cut as CLA-026 / CLA-086
WIND_NO_OVER_MIN_K = 17.5


def alert_label(cal_p: float, bid: Optional[float], ask: Optional[float]) -> dict:
    """Audit label only. The shadow probability is the mid; it is never shaded below the mid."""
    if bid is None or ask is None or ask - bid > MAX_WIDTH + 1e-9:
        return {"alert_label": "NO_TIGHT_QUOTE", "mid": None, "gap_model_mid": None, "p_shadow": None}
    mid = (bid + ask) / 2.0
    gap = cal_p - mid
    if cal_p >= ALERT_MODEL_FLOOR and mid < ALERT_MID_CEIL:
        label = "MODEL_ALERT"
    elif gap >= GAP_BAND:
        label = "MODEL_HIGH"
    elif gap <= -GAP_BAND:
        label = "MODEL_LOW"
    else:
        label = "AGREE"
    return {"alert_label": label, "mid": mid, "gap_model_mid": gap, "p_shadow": mid}


def rank_top16(rows: Iterable[dict], key: str = "mid", n: int = 16) -> list:
    """One leg per game. key: 'mid' (policy), 'model', or 'edge' (model minus ask; shadow comparison only)."""
    def score(r: dict) -> float:
        if key == "mid":
            return r["m"]
        if key == "model":
            return r["c"]
        if key == "edge":
            return r["c"] - r["a"]
        raise ValueError(key)

    pool = [r for r in rows if r["a"] - r["m"] <= MAX_WIDTH / 2 + 1e-4]
    if key == "edge":
        pool = [r for r in pool if r["c"] >= 0.90]
    out, seen = [], set()
    for r in sorted(pool, key=score, reverse=True):
        if r["g"] in seen:
            continue
        seen.add(r["g"])
        out.append(r)
        if len(out) == n:
            break
    return out


def short_hist(n_last5: int, n_last20: int) -> bool:
    """NBA props: fewer than 5 recent games or fewer than 15 of the last-20 window."""
    return n_last5 < 5 or n_last20 < 15


class WindTailTables:
    """Line-relative NFL total-tail tables built only from seasons before the scored season.

    games: dicts with season, resid (final total minus closing total), windy (0/1; outdoor games with a wind value).
    """

    def __init__(self, games: Iterable[dict]):
        self.by_season = defaultdict(list)
        for g in games:
            self.by_season[g["season"]].append(g)

    def _train(self, season: int, windy: Optional[int]) -> list:
        res = []
        for s, gs in self.by_season.items():
            if s < season:
                res.extend(g["resid"] for g in gs if windy is None or g["windy"] == windy)
        res.sort()
        return res

    def prob(self, season: int, side: str, k: float, windy: Optional[int] = None) -> Optional[float]:
        res = self._train(season, windy)
        if len(res) < 200:
            return None
        if side == "NO_OVER":      # final total below close + k
            return bisect.bisect_left(res, k) / len(res)
        if side == "YES_OVER":     # final total above close - k
            return 1.0 - bisect.bisect_right(res, -k) / len(res)
        raise ValueError(side)


def wind_fields(tables: WindTailTables, season: int, side: str, k: float,
                wind_mph_forecast: Optional[float], outdoor: bool) -> dict:
    """Mirrors the CLA-086 floor block and ceiling preference so a forecast can be checked against them."""
    windy = None if (not outdoor or wind_mph_forecast is None) else int(wind_mph_forecast >= WIND_MPH)
    flag = None
    if windy == 1 and side == "YES_OVER":
        flag = "WIND_VETO_YES_OVER"
    elif windy == 1 and side == "NO_OVER" and k >= WIND_NO_OVER_MIN_K:
        flag = "WIND_PREFER_NO_OVER"
    return {
        "nfl_wind15": windy,
        "tail_K": k,
        "p_tail_pooled": tables.prob(season, side, k, None),
        "p_tail_wind": None if windy is None else tables.prob(season, side, k, windy),  # logged, never used to price
        "wind_flag": flag,
    }


def shadow_row(leg: dict) -> dict:
    """leg needs: ts_eval, slate_date, sport, event_id, ticker, side, leg_class, bid, ask, quote_ts, cal_p."""
    row = {k: leg.get(k) for k in ("ts_eval", "slate_date", "sport", "event_id", "ticker", "side",
                                   "leg_class", "bid", "ask", "quote_ts", "cal_p")}
    row["width"] = None if leg.get("bid") is None or leg.get("ask") is None else leg["ask"] - leg["bid"]
    row.update(alert_label(leg["cal_p"], leg.get("bid"), leg.get("ask")))
    row["stake_usd"] = 0
    row["result"] = None
    row["graded_ts"] = None
    return row


def write_jsonl(rows: Iterable[dict], path: str) -> None:
    with open(path, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
