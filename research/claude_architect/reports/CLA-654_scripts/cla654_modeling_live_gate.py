#!/usr/bin/env python3
"""CLA-654 prototype: topic-A modelling features x live/sharp/news/in-game gate (shadow only).

Status: desk-checked, NOT EXECUTED in the CLA-654 session (python3 needed approval in the
parallel-worker runner). The jq programs in README.md are the reference implementation; the
self-check fixture below mirrors the first row of shadow_cla654_nba_dec03_26.jsonl.

Contract
--------
* p_leg is ALWAYS the two-sided Kalshi mid of a tight (<= 5c wide) quote taken at placement.
  No topic-A feature (half-life projection, minutes budget, goalie-start prior, xG, model_p)
  may set, boost, rank or veto a leg (CLA-189/190/280/378/469/561/654: walk-forward null).
* The gate only emits process actions: PASS, HOLD (wait and re-quote), BLOCK (standing-order or
  already-measured rule), NOT_EVALUATED (input missing; never treated as PASS), STALE_DISPLAY_ONLY.
* action is always "log_only" until Blaine signs off on a promotion (see report section 8).
* Core six sports only. *PROT is mandatory on every YES player prop; Protected Picks stay on.

Inputs per leg (dict): ticker, side, sport, market, tip_ts, now_ts, quote {ask, bid, ts},
first_quote {ask, bid, ts} (optional), model_p, model_generated_ts, news_events (list of
{ts, player, team, to_state, b10}), goalie {opp_p_n1_start, opp_confirmed} (NHL only).
All timestamps are TRUE epoch seconds. (Trap: forward_tracker logged_at/tip are PT wall-clock
strings; parse them with +28800 s before comparing with ESPN stamps. CLA-654 section 2.)
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional

SCHEMA = "cla654.modeling_live.leg.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
MAX_WIDTH = 0.05           # tight-quote definition (CLA-637/645)
MAX_QUOTE_AGE_S = 600      # re-quote if the placement quote is older than 10 min
NEWS_SETTLE_S = 1200       # Kalshi lags ESPN 10-20 min (CLA-114): wait 20 min after a stamp
STEAM_C = 0.02             # 2c mid move = steam bucket edge (CLA-645)
STEAM_AGAINST_BLOCK = 0.04 # unabsorbed adverse move >= 4c (CLA-640)
DISSENT = 0.05             # |model_p - mid| >= 5 pts = dissent bucket edge
NEWS_B10_MIN = 20.0        # teammate prior-10 minutes threshold for a usage-surge event
GOALIE_HOLD_P = 0.25       # NHL team-goals legs: hold if opp No.1 start prob <= 0.25 and unconfirmed
PROT_MIN_ASK = 0.96        # *PROT YES under 96c fails (CLA-296/359/360)
VETO_ASK = 0.98            # 98c+ veto (CLA-378)


def _mid(q: Optional[Dict[str, float]]) -> Optional[float]:
    if not q or q.get("ask") is None or q.get("bid") is None:
        return None
    return (q["ask"] + q["bid"]) / 2.0


def _width(q: Optional[Dict[str, float]]) -> Optional[float]:
    if not q or q.get("ask") is None or q.get("bid") is None:
        return None
    return q["ask"] - q["bid"]


def steam_dir(m0: Optional[float], m1: Optional[float]) -> Optional[str]:
    if m0 is None or m1 is None:
        return None
    s = m1 - m0
    return "down" if s <= -STEAM_C else ("up" if s >= STEAM_C else "flat")


def news_class(events: List[Dict[str, Any]], team: str, t0: Optional[float], t1: float,
               tip: float) -> Dict[str, Any]:
    """Teammate Out events (b10 >= 20) stamped before tip, relative to first/last quote."""
    ev = [e for e in events if e.get("team") == team and str(e.get("to_state", "")).startswith("Out")
          and (e.get("b10") or 0) >= NEWS_B10_MIN and e.get("ts") is not None and e["ts"] < tip]
    after = [e for e in ev if e["ts"] > t1]
    between = [e for e in ev if t0 is not None and t0 < e["ts"] <= t1]
    before = [e for e in ev if t0 is None or e["ts"] <= t0]
    cls = "after_last" if after else ("between" if between else ("before_first" if before else "none"))
    last = max((e["ts"] for e in ev), default=None)
    last_pre = max((e["ts"] for e in ev if e["ts"] <= t1), default=None)
    return {"news_class": cls, "news_last_out_ts": last, "news_last_pre_quote_ts": last_pre,
            "n_after_last": len(after)}


def is_yes_player_prop(ticker: str, side: str, market: str) -> bool:
    return side == "yes" and market.startswith("player_")


def evaluate(leg: Dict[str, Any]) -> Dict[str, Any]:
    sport = leg["sport"].lower()
    if sport not in CORE_SPORTS:
        raise ValueError(f"sport outside core six: {sport}")
    q1, q0 = leg.get("quote"), leg.get("first_quote")
    m1, m0, w1 = _mid(q1), _mid(q0), _width(q1)
    now, tip = leg["now_ts"], leg["tip_ts"]
    gates: Dict[str, str] = {}
    flags: List[str] = []

    # G0 standing orders (already-adopted rules, restated so the shadow row is self-contained)
    ticker, side, market = leg["ticker"], leg["side"], leg["market"]
    if is_yes_player_prop(ticker, side, market):
        series = ticker.split("-")[0]
        gates["G0_prot"] = "PASS" if series.endswith("PROT") else "BLOCK"
        if q1 and q1.get("ask") is not None and q1["ask"] < PROT_MIN_ASK:
            gates["G0_prot_floor"] = "BLOCK"
    if side == "no" and market.startswith("player_"):
        gates["G0_no_ceiling"] = "BLOCK_KALSHI_ALLOW_DABBLE"   # player NO ceilings banned on tickets
    if sport == "ncaab":
        gates["G0_ncaab"] = "BLOCK"                            # no NCAAB legs on live tickets
    if q1 and q1.get("ask") is not None and q1["ask"] >= VETO_ASK:
        gates["G0_98c"] = "BLOCK"

    # G1 phase: topic-A features are pregame-only; in-play legs need a live p (CLA-641/644)
    gates["G1_phase"] = "BLOCK_INPLAY" if now >= tip else "PASS"

    # G2 quote: tight and fresh at placement (CLA-607/637/645)
    if m1 is None or w1 is None:
        gates["G2_quote"] = "NOT_EVALUATED"
    elif w1 > MAX_WIDTH:
        gates["G2_quote"] = "HOLD_WIDE"
    elif now - q1["ts"] > MAX_QUOTE_AGE_S:
        gates["G2_quote"] = "HOLD_REQUOTE"
    else:
        gates["G2_quote"] = "PASS"

    # G3 news: any qualifying event after the placement quote, or inside the settle window
    team = leg.get("team")
    nc = {"news_class": None, "news_last_out_ts": None, "news_last_pre_quote_ts": None, "n_after_last": 0}
    if team is None or leg.get("news_events") is None:
        gates["G3_news"] = "NOT_EVALUATED"
    else:
        nc = news_class(leg["news_events"], team, q0["ts"] if q0 else None, q1["ts"], tip)
        if nc["n_after_last"] > 0:
            gates["G3_news"] = "HOLD_REQUOTE"
        elif nc["news_last_out_ts"] is not None and now - nc["news_last_out_ts"] < NEWS_SETTLE_S:
            gates["G3_news"] = "HOLD_SETTLE"
        else:
            gates["G3_news"] = "PASS"

    # G4 model freshness: model fields are display-only if older than the latest pre-quote news
    mp, mg = leg.get("model_p"), leg.get("model_generated_ts")
    if mp is None or mg is None:
        gates["G4_model_fresh"] = "NOT_EVALUATED"
    elif nc["news_last_pre_quote_ts"] is not None and mg < nc["news_last_pre_quote_ts"]:
        gates["G4_model_fresh"] = "STALE_DISPLAY_ONLY"
    else:
        gates["G4_model_fresh"] = "PASS"

    # G5 NHL goalie: team-goals legs only (team totals, tail totals); skater points: no gate (CLA-654 T2)
    if sport == "nhl" and not market.startswith("player_"):
        g = leg.get("goalie") or {}
        if g.get("opp_p_n1_start") is None:
            gates["G5_goalie"] = "NOT_EVALUATED"
        elif not g.get("opp_confirmed") and g["opp_p_n1_start"] <= GOALIE_HOLD_P:
            gates["G5_goalie"] = "HOLD_CONFIRM"
        else:
            gates["G5_goalie"] = "PASS"

    # G6 adverse unabsorbed steam (CLA-640): only when a first quote exists
    s = None if (m0 is None or m1 is None) else m1 - m0
    if s is not None and s <= -STEAM_AGAINST_BLOCK and gates.get("G2_quote") != "PASS":
        gates["G6_steam"] = "HOLD_REQUOTE"

    # shadow-only flags (never act)
    sd = steam_dir(m0, m1)
    dissent = None if (mp is None or m1 is None) else mp - m1
    if dissent is not None and dissent <= -DISSENT and sd == "up":
        flags.append("S654-1_upsteam_vs_model")

    return {
        "schema": SCHEMA, "leg_id": f"{ticker}:{side}", "sport": sport, "market": market, "side": side,
        "tip_ts": tip, "eval_ts": now, "mid_first": m0, "mid_last": m1, "width_last": w1,
        "ask_last": q1.get("ask") if q1 else None,
        "p_leg": round(m1, 4) if (m1 is not None and w1 is not None and w1 <= MAX_WIDTH) else None,
        "p_leg_source": "tight_mid_last",
        "model_p": mp, "model_generated_ts": mg,
        "model_dissent": None if dissent is None else round(dissent, 4),
        "steam_c": None if s is None else round(100 * s, 1), "steam_dir": sd,
        **nc,
        "goalie": leg.get("goalie"),
        "gates": gates, "shadow_flags": flags, "action": "log_only",
        "y": None, "graded_at": None,
    }


def validate(rec: Dict[str, Any]) -> List[str]:
    errs = []
    if rec.get("schema") != SCHEMA:
        errs.append("schema")
    if rec.get("sport") not in CORE_SPORTS:
        errs.append("sport")
    if rec.get("action") != "log_only":
        errs.append("action must stay log_only")
    p = rec.get("p_leg")
    if p is not None and not (0.0 < p < 1.0):
        errs.append("p_leg range")
    for k, v in rec.get("gates", {}).items():
        if v not in {"PASS", "HOLD_WIDE", "HOLD_REQUOTE", "HOLD_SETTLE", "HOLD_CONFIRM", "BLOCK",
                     "BLOCK_INPLAY", "BLOCK_KALSHI_ALLOW_DABBLE", "NOT_EVALUATED", "STALE_DISPLAY_ONLY"}:
            errs.append(f"gate value {k}={v}")
    return errs


def brier(rows: List[Dict[str, Any]], key: str = "p_leg") -> float:
    xs = [(r[key] - r["y"]) ** 2 for r in rows if r.get(key) is not None and r.get("y") is not None]
    return sum(xs) / len(xs) if xs else math.nan


def selfcheck() -> None:
    # Mirrors shadow_cla654_nba_dec03_26.jsonl row 1 (true-epoch times).
    leg = {"ticker": "KXNBA3PT-26DEC03CLECHI-CHIBHIELD8-1", "side": "yes", "sport": "nba",
           "market": "player_threes", "team": "CHI", "tip_ts": 1796346000,
           "now_ts": 1796346000 - 3000,
           "first_quote": {"ask": 0.91, "bid": 0.90, "ts": 1796307140},
           "quote": {"ask": 0.91, "bid": 0.90, "ts": 1796346000 - 3100},
           "model_p": 0.9116, "model_generated_ts": 1796338034, "news_events": []}
    r = evaluate(leg)
    assert r["p_leg"] == 0.905, r["p_leg"]
    assert r["steam_dir"] == "flat"
    assert r["gates"]["G1_phase"] == "PASS"
    assert r["gates"]["G3_news"] == "PASS"
    assert r["gates"]["G4_model_fresh"] == "PASS"
    assert r["gates"]["G0_prot"] == "BLOCK"          # non-PROT YES prop is not ticket-eligible
    assert not validate(r), validate(r)
    print(json.dumps(r, sort_keys=True))


if __name__ == "__main__":
    selfcheck()
