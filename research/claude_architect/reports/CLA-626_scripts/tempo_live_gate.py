#!/usr/bin/env python3
"""CLA-626 tempo/pace live gate: shadow prototype (NOT EXECUTED in the authoring session).

Writes one `cla626.tempo_live.leg.v1` row per leg evaluation. It never shifts p,
never vetoes, never fails closed, never places orders or RFQs, and reads only pool
and state files passed on the command line. Thresholds come from the CLA-626 report.

Usage (research only):
    python3 tempo_live_gate.py --legs legs.jsonl [--states states.jsonl] --out shadow.jsonl
    python3 tempo_live_gate.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla626.tempo_live.leg.v1"
NBA_PPP = 1.1075            # points per possession, scale constant (refit monthly)
NHL_ATT_PER_60 = 111.67     # regulation shot attempts per game (refit monthly)
NBA_REG_SEC = 2880
NHL_REG_SEC = 3600
PACE_Z_CUT = 1.0
LIVE_NBA_CUT_PTS = 5.0
LIVE_NHL_CUT_Z = 1.0
BOX_PPP_LO, BOX_PPP_HI, BOX_SURPLUS_MAX = 0.85, 1.35, 22.0
STATE_AGE_MAX_S = 120.0
STEAM_AGE_MAX_MIN = 10.0
STEAM_PP_REQUOTE = 2.0
NEWS_HOLD_MIN = 20.0
PRE_STEAM_SPORTS = {"NHL", "NCAAB"}
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}


def _f(x: Any) -> Optional[float]:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def pace_bucket(z: Optional[float], missing: bool, stale: bool) -> str:
    if stale:
        return "STALE"
    if missing or z is None:
        return "MISSING"
    if z >= PACE_Z_CUT:
        return "FAST"
    if z <= -PACE_Z_CUT:
        return "SLOW"
    return "MID"


def pace_direction(bucket: str, side: str, market: str, line_is_over: bool = True) -> str:
    if market == "SPREAD" or bucket in ("MISSING", "STALE"):
        return "n/a"
    if bucket == "MID":
        return "neutral"
    fast = bucket == "FAST"
    over_yes = (side == "yes") == line_is_over
    return "tailwind" if fast == over_yes else "headwind"


def live_features(sport: str, state: Dict[str, Any], close_total: Optional[float]) -> Dict[str, Any]:
    """Pace and efficiency surplus from a live_state_v1-like row (NBA) or an attempts count (NHL)."""
    out: Dict[str, Any] = {"live_el": None, "live_pace_surplus": None, "live_eff_surplus": None, "box_sane": None}
    if sport == "NBA":
        sr, pts, poss = _f(state.get("sec_remaining")), _f(state.get("total")), _f(state.get("poss_est_total"))
        if sr is None or pts is None or poss is None or close_total is None or poss <= 0:
            return out
        el = NBA_REG_SEC - sr
        nx = close_total / NBA_PPP * el / NBA_REG_SEC
        a = (poss - nx) * NBA_PPP
        b = (pts - close_total * el / NBA_REG_SEC) - a
        sane = BOX_PPP_LO <= pts / poss <= BOX_PPP_HI and abs(a) <= BOX_SURPLUS_MAX
        out.update(live_el=el, live_pace_surplus=a, live_eff_surplus=b, box_sane=sane)
    elif sport == "NHL":
        el, att = _f(state.get("el")), _f(state.get("attempts_so_far"))
        if el is None or att is None or el <= 0:
            return out
        ex = NHL_ATT_PER_60 * el / NHL_REG_SEC
        out.update(live_el=el, live_pace_surplus=(att - ex) / math.sqrt(ex), box_sane=True)
    return out


def live_tag(sport: str, state: Optional[Dict[str, Any]], feats: Dict[str, Any]) -> str:
    if not state or not state.get("in_play"):
        return "PREGAME"
    age = _f(state.get("last_play_age_s"))
    intermission = bool(state.get("intermission"))
    if state.get("score_mismatch") or feats.get("box_sane") is False or feats.get("live_pace_surplus") is None:
        return "LIVE_STALE"
    if age is not None and age > STATE_AGE_MAX_S and not intermission:
        return "LIVE_STALE"
    s = feats["live_pace_surplus"]
    cut = LIVE_NBA_CUT_PTS if sport == "NBA" else LIVE_NHL_CUT_Z
    if s >= cut:
        return "LIVE_PACE_FAST"
    if s <= -cut:
        return "LIVE_PACE_SLOW"
    return "LIVE_NEUTRAL"


def evaluate_leg(leg: Dict[str, Any], state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    sport = str(leg.get("sport", "")).upper()
    side = str(leg.get("side", "yes")).lower()
    market = str(leg.get("market", "TOTAL")).upper()
    bid, ask = _f(leg.get("kalshi_bid")), _f(leg.get("kalshi_ask"))
    mid = _f(leg.get("kalshi_mid"))
    if mid is None and bid is not None and ask is not None:
        mid = (bid + ask) / 2
    model_p = _f(leg.get("model_p"))
    p_leg = min(x for x in (model_p, mid) if x is not None) if (model_p is not None or mid is not None) else None
    reasons: List[str] = []
    action = "SHADOW_TAG_ONLY"
    if sport not in CORE6:
        reasons.append("NON_CORE_SPORT")
    if bid is not None and ask is not None and ask - bid > 0.05:
        reasons.append("WIDE")
    news_age = _f(leg.get("material_news_age_min"))
    if news_age is not None and news_age < NEWS_HOLD_MIN:
        action = "HOLD_REQUOTE"
        reasons.append("NEWS_UNDER_20MIN")
    steam_age = _f(leg.get("steam_snapshot_age_min"))
    steam_fresh = steam_age is not None and steam_age <= STEAM_AGE_MAX_MIN
    steam_pp = _f(leg.get("steam_pp_against"))
    if not steam_fresh:
        reasons.append("STEAM_STALE_REPULL")
    elif steam_pp is not None and steam_pp >= STEAM_PP_REQUOTE and action != "HOLD_REQUOTE":
        action = "REQUOTE"
        reasons.append("STEAM_2PP")
    z = _f(leg.get("pace_exp_z"))
    bucket = pace_bucket(z, bool(leg.get("pace_missing")), bool(leg.get("pace_stale")))
    pre_steam = bool(leg.get("quote_is_pre_steam"))
    if sport in PRE_STEAM_SPORTS and bucket in ("FAST", "SLOW") and pre_steam and action == "SHADOW_TAG_ONLY":
        action = "REQUOTE"
        reasons.append("PACE_PRE_STEAM_QUOTE")
    feats = live_features(sport, state or {}, _f(leg.get("close_total"))) if state else {
        "live_el": None, "live_pace_surplus": None, "live_eff_surplus": None, "box_sane": None}
    ltag = live_tag(sport, state, feats)
    if ltag == "LIVE_STALE":
        reasons.append("LIVE_STALE")
    return {
        "schema": SCHEMA,
        "leg_id": leg.get("leg_id"), "ticker": leg.get("ticker"), "side": side, "sport": sport,
        "market": market, "leg_class": leg.get("leg_class"), "ts_utc": leg.get("ts_utc"),
        "kalshi_mid": mid, "kalshi_ask": ask, "kalshi_bid": bid, "p_leg": p_leg,
        "p_shift": 0.0, "stake_delta_usd": 0.0,
        "pace_exp": _f(leg.get("pace_exp")), "pace_exp_z": z, "pace_bucket": bucket,
        "mismatch": _f(leg.get("mismatch")), "mismatch_bucket": leg.get("mismatch_bucket", "MISSING"),
        "pace_direction": pace_direction(bucket, side, market, bool(leg.get("line_is_over", True))),
        "feed_asof_date": leg.get("feed_asof_date"),
        "steam_pp_against": steam_pp, "steam_fresh": steam_fresh, "quote_is_pre_steam": pre_steam,
        "open_to_now_move": _f(leg.get("open_to_now_move")),
        **feats, "live_tag": ltag, "action": action, "reasons": reasons,
        "outcome": None, "realised_pace_dev": None, "ot": None, "miss_cause": None,
    }


def miss_cause(row: Dict[str, Any], sd: float) -> Optional[str]:
    """Attribution only (post-mortem). sd = 1 SD of realised pace deviation for the sport and segment."""
    if row.get("outcome") != 0:
        return None
    if row.get("ot") and row.get("market") == "TOTAL" and row.get("side") == "no":
        return "ot_tail"
    dev = _f(row.get("realised_pace_dev"))
    if dev is None:
        return "other"
    if row.get("side") == "no" and dev >= sd:
        return "pace_long"
    if row.get("side") == "yes" and dev <= -sd:
        return "pace_short"
    return "other"


def _read(path: str) -> Iterable[Dict[str, Any]]:
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def _selftest() -> int:
    leg = {"leg_id": "t1", "ticker": "KXNHLTOTAL-X-9", "side": "no", "sport": "NHL", "market": "TOTAL",
           "kalshi_bid": 0.90, "kalshi_ask": 0.92, "model_p": 0.95, "steam_snapshot_age_min": 4,
           "steam_pp_against": 0.5, "pace_exp_z": 1.4, "quote_is_pre_steam": True}
    r = evaluate_leg(leg)
    assert r["p_shift"] == 0.0 and r["stake_delta_usd"] == 0.0
    assert abs(r["p_leg"] - 0.91) < 1e-9, r["p_leg"]
    assert r["pace_bucket"] == "FAST" and r["pace_direction"] == "headwind"
    assert r["action"] == "REQUOTE" and "PACE_PRE_STEAM_QUOTE" in r["reasons"]
    nba = {"leg_id": "t2", "side": "yes", "sport": "NBA", "market": "TOTAL", "kalshi_mid": 0.9,
           "steam_snapshot_age_min": 3, "close_total": 224.0}
    st = {"in_play": True, "sec_remaining": 1440, "total": 112, "poss_est_total": 101.1, "last_play_age_s": 30}
    r2 = evaluate_leg(nba, st)
    assert r2["box_sane"] is True and r2["live_tag"] == "LIVE_NEUTRAL", r2
    st_bad = dict(st, poss_est_total=50.0)            # stale box (CLA-626 section 3.4)
    assert evaluate_leg(nba, st_bad)["live_tag"] == "LIVE_STALE"
    held = evaluate_leg(dict(nba, material_news_age_min=5, steam_pp_against=3.0))
    assert held["action"] == "HOLD_REQUOTE"
    assert miss_cause({"outcome": 0, "ot": True, "market": "TOTAL", "side": "no"}, 5.6) == "ot_tail"
    print("selftest ok")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--legs")
    ap.add_argument("--states", help="JSONL of states keyed by leg_id (field leg_id)")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if not a.legs or not a.out:
        ap.error("--legs and --out are required")
    states = {s["leg_id"]: s for s in _read(a.states)} if a.states else {}
    with open(a.out, "w") as fh:
        for leg in _read(a.legs):
            fh.write(json.dumps(evaluate_leg(leg, states.get(leg.get("leg_id")))) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
