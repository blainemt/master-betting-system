#!/usr/bin/env python3
"""CLA-891 prototype: live absence layer (absence_live_v1) and the evaluators.

NOT EXECUTED in the research runner (python3 needed approval). Every number in
the report came from inline jq; this file mirrors those programs. Run
`python3 -I <abs path>/absence_live_891.py --selftest` before any use.

Research only: pure functions, no network, no database, no order placement.
The layer can hold, re-quote or drop a leg. It never changes p and never adds
a leg. Absence flags are logged only.
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict

CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
OUT_WORDS = ("out", "doubt", "susp", "inactive")
SOFT_WORDS = ("question", "day-to-day")
STATUS_MAX_AGE_S = 20 * 60      # own-player status stamp at submit
SHARP_MAX_AGE_S = 10 * 60       # two cycles of the 5-minute feed
QUOTE_MAX_AGE_S = 15 * 60
STEAM_TOTAL_PTS = 2.0
STEAM_SPREAD_PTS = 1.5
HOLDOUT_FIRST_SEALED = "2026-12-27"


def absence_class(amax_mpg: float) -> str:
    """Largest absent regular's prior minutes per game -> big / small / none."""
    if amax_mpg >= 30:
        return "big"
    return "small" if amax_mpg > 0 else "none"


def implied_total(rungs):
    """rungs: iterable of (k, p_over) with the market line at k - 0.5.
    Returns the total where P(over) crosses 0.5 by linear interpolation, or None."""
    by_k = defaultdict(list)
    for k, p in rungs:
        by_k[k].append(p)
    ladder = sorted((k, sum(v) / len(v)) for k, v in by_k.items())
    for (k0, p0), (k1, p1) in zip(ladder, ladder[1:]):
        if p0 >= 0.5 > p1:
            return (k0 - 0.5) + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None


def book_flat_asof(total_open, total_asof):
    """H891-1a shadow flag. Uses only a line stamped before the quote."""
    if total_open is None or total_asof is None:
        return None
    return abs(total_asof - total_open) < 1.5


def decide(leg: dict, now: float, status: dict | None = None,
           sharp: dict | None = None, events=(), live: bool = True) -> str:
    """Ordered rules A0-A7 from the report, section 7.2.

    leg: sport, leg_type, series, side, phase, start_ts, quote_ts, is_booster
    status: {"value": str, "ts": float} for the leg's own player, or None
    sharp: {"asof_ts", "total_now", "total_at_quote", "spread_now", "spread_at_quote"}
    events: status changes on either team, each {"first_seen_ts": float}
    """
    sport = leg.get("sport")
    if sport not in CORE6:
        return "BLOCK_SPORT"
    if sport == "NCAAB" and live:
        return "BLOCK_NCAAB_LIVE_BAR"
    is_player = leg.get("leg_type", "").startswith("prot_") or leg.get("is_player_leg", False)
    if is_player and leg.get("side") == "yes" and not str(leg.get("series", "")).endswith("PROT"):
        return "BLOCK_YES_NOT_PROT"
    if leg.get("phase") != "pregame":
        return "DEFER_INPLAY_RULES"
    if leg.get("start_ts") is None:
        return "HOLD_START_UNVERIFIED"
    if is_player:
        if status is None or status.get("ts") is None:
            return "HOLD_OWN_STATUS_REFETCH"
        if now - status["ts"] > STATUS_MAX_AGE_S:
            return "HOLD_OWN_STATUS_STALE"
        value = str(status.get("value") or "").lower()
        if any(w in value for w in OUT_WORDS):
            return "DROP_SELF_OUT"
        if any(w in value for w in SOFT_WORDS):
            return "HOLD_OWN_QUESTIONABLE"      # shadow until tested
    quote_ts = leg.get("quote_ts")
    if quote_ts is not None and any(e.get("first_seen_ts", 0) > quote_ts for e in events):
        return "REQUOTE_NEWS"
    if sharp is None or sharp.get("asof_ts") is None:
        return "HOLD_NO_SHARP_STAMP" if leg.get("is_booster") else "PASS_ABS_LOG_ONLY"
    if now - sharp["asof_ts"] > SHARP_MAX_AGE_S and leg.get("is_booster"):
        return "HOLD_SHARP_STALE"
    tn, tq = sharp.get("total_now"), sharp.get("total_at_quote")
    if tn is not None and tq is not None and abs(tn - tq) >= STEAM_TOTAL_PTS:
        return "REQUOTE_STEAM"
    sn, sq = sharp.get("spread_now"), sharp.get("spread_at_quote")
    if sn is not None and sq is not None and abs(sn - sq) >= STEAM_SPREAD_PTS:
        return "REQUOTE_STEAM"
    if quote_ts is not None and now - quote_ts > QUOTE_MAX_AGE_S:
        return "REQUOTE_AGE"
    return "PASS_ABS_LOG_ONLY"


def shadow_row(leg: dict, decision: str, **extra) -> dict:
    ask, bid = leg.get("ask") or 0.0, leg.get("bid") or 0.0
    row = {"schema": "cla891.absence_live.v1", "ticker": leg.get("ticker"),
           "side": leg.get("side"), "sport": leg.get("sport"), "leg_type": leg.get("leg_type"),
           "ask": ask, "bid": bid, "mid": (ask + bid) / 2, "width_c": round((ask - bid) * 100),
           "decision": decision, "p_shadow": (ask + bid) / 2, "prod_decision": "UNCHANGED"}
    row.update(extra)
    return row


def walk_forward(legs, flag, cap=0.05, shrink_k=30, warmup=3):
    """Rolling origin. legs: dicts with d, g, y, m (clean mid), sd ('yes'/'no').
    dir = +1 for NO (under), -1 for YES (over). Offset uses earlier dates only."""
    for leg in legs:
        assert leg["d"] < HOLDOUT_FIRST_SEALED, "holdout: Dec 27+ is sealed"
    dates = sorted({leg["d"] for leg in legs})
    out = []
    for day in dates[warmup:]:
        prior = [x for x in legs if x["d"] < day and flag(x)]
        off = 0.0
        if prior:
            r = sum((x["y"] - x["m"]) * (1 if x["sd"] == "no" else -1) for x in prior) / len(prior)
            games = len({x["g"] for x in prior})
            off = max(-cap, min(cap, r * games / (games + shrink_k)))
        for x in legs:
            if x["d"] != day:
                continue
            sign = 1 if x["sd"] == "no" else -1
            p = min(0.995, max(0.50, x["m"] + off * sign)) if flag(x) else x["m"]
            out.append({**x, "off": off, "p": p, "flag": bool(flag(x))})
    return out


def score(rows):
    """Brier and log loss for mid and tilted p; paired game-clustered t on the
    per-leg Brier change (positive = the tilt helped)."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    b0 = sum((r["y"] - r["m"]) ** 2 for r in rows) / n
    b1 = sum((r["y"] - r["p"]) ** 2 for r in rows) / n

    def ll(key):
        return -sum(math.log(r[key]) if r["y"] == 1 else math.log(1 - r[key]) for r in rows) / n

    by_game = defaultdict(float)
    for r in rows:
        by_game[r["g"]] += (r["y"] - r["m"]) ** 2 - (r["y"] - r["p"]) ** 2
    games = len(by_game)
    mean = sum(by_game.values()) / n
    t = None
    if games > 1:
        per = mean * n / games
        se = math.sqrt(sum((v - per) ** 2 for v in by_game.values())) / n * math.sqrt(games / (games - 1))
        t = mean / se if se > 0 else None
    return {"n": n, "games": games, "brier_mid": b0, "brier_p": b1, "dB_t": t,
            "logloss_mid": ll("m"), "logloss_p": ll("p")}


def _selftest():
    assert absence_class(31) == "big" and absence_class(27) == "small" and absence_class(0) == "none"
    assert abs(implied_total([(140, 0.7), (145, 0.3)]) - 142.0) < 1e-9
    assert implied_total([(140, 0.7), (145, 0.6)]) is None
    assert book_flat_asof(150.5, 151.5) is True and book_flat_asof(150.5, 152.5) is False
    base = {"sport": "NBA", "leg_type": "prot_yes_floor", "series": "KXNBAPTSPROT", "side": "yes",
            "phase": "pregame", "start_ts": 10_000.0, "quote_ts": 900.0}
    assert decide({**base, "sport": "NCAAB"}, 1000.0) == "BLOCK_NCAAB_LIVE_BAR"
    assert decide({**base, "series": "KXNBAPTS"}, 1000.0) == "BLOCK_YES_NOT_PROT"
    assert decide(base, 1000.0) == "HOLD_OWN_STATUS_REFETCH"
    assert decide(base, 5000.0, {"value": "Active", "ts": 1000.0}) == "HOLD_OWN_STATUS_STALE"
    assert decide(base, 1000.0, {"value": "Out", "ts": 990.0}) == "DROP_SELF_OUT"
    assert decide(base, 1000.0, {"value": "Questionable", "ts": 990.0}) == "HOLD_OWN_QUESTIONABLE"
    ok = {"value": "Not listed", "ts": 990.0}
    assert decide(base, 1000.0, ok, events=[{"first_seen_ts": 950.0}]) == "REQUOTE_NEWS"
    assert decide(base, 1000.0, ok) == "PASS_ABS_LOG_ONLY"
    line = {"sport": "NHL", "leg_type": "tail_total_no", "side": "no", "phase": "pregame",
            "start_ts": 10_000.0, "quote_ts": 900.0, "is_booster": True}
    assert decide(line, 1000.0) == "HOLD_NO_SHARP_STAMP"
    sharp = {"asof_ts": 990.0, "total_now": 6.5, "total_at_quote": 6.5}
    assert decide(line, 1000.0, sharp=sharp) == "PASS_ABS_LOG_ONLY"
    assert decide(line, 1000.0, sharp={**sharp, "total_now": 8.5}) == "REQUOTE_STEAM"
    assert decide(line, 3000.0, sharp={**sharp, "asof_ts": 2990.0}) == "REQUOTE_AGE"
    legs = [{"d": f"2026-12-0{i}", "g": f"g{i}", "y": 1, "m": 0.9, "sd": "no"} for i in range(1, 7)]
    wf = walk_forward(legs, lambda x: True)
    assert len(wf) == 3 and all(r["p"] >= r["m"] for r in wf)
    assert score(wf)["brier_p"] <= score(wf)["brier_mid"]
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(__doc__)
