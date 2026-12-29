#!/usr/bin/env python3
"""CLA-558 shadow tagger: cross-sport horizon and leg-count markup checks.

RESEARCH PROTOTYPE. NEVER EXECUTED in the parallel runner (python3 needs approval there).
It reads candidate legs and tickets from JSON/JSONL files given on the command line and writes
shadow rows. It never opens a database, never calls Kalshi, never sends RFQs, never places
orders, and never edits live code. All outputs are labels for audit; none changes a ticket.

Usage (offline, research only):
    python3 -I cla558_horizon_markup_shadow.py --legs legs.jsonl --tickets tickets.jsonl \
        --out shadow_cla558.jsonl [--selftest]

Leg input fields (one JSON object per line):
    leg_id, ticker, side, sport (nba|nfl|nhl|ncaab|ncaaf|mlb), market_class
    (prot_floor|player_no|tail_total_no|spread|moneyline|other), ask, bid,
    decision_ts (ISO, PT offset), start_ts (ISO), tag (e.g. "LIVE" or ""),
    book_line_at_decision, book_line_latest, line_ts (ISO, time the book line was read)
Ticket input fields:
    ticket_id, n_legs, n_games, ask_product, posted_price_ex_fee
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Horizon buckets used in CLA-187/CLA-558 (hours before scheduled start).
HZ_EDGES = [(0.0, "inplay"), (1.0, "0-1h"), (3.0, "1-3h"), (6.0, "3-6h"), (12.0, "6-12h"),
            (24.0, "12-24h"), (float("inf"), "24h+")]

# Fixed markup curve from CLA-079/CLA-187 (u = -ln ask_product). No sport and no leg-count term:
# CLA-558 t6 shows neither beats it walk-forward.
def markup_curve(u: float) -> float:
    return (0.149 * max(u - math.log(20), 0.0)
            + 0.284 * max(u - math.log(300), 0.0)
            + 0.407 * max(u - math.log(3000), 0.0))


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s)


def horizon_bucket(hours: float) -> str:
    if hours < 0:
        return "inplay"
    for edge, name in HZ_EDGES[1:]:
        if hours < edge:
            return name
    return "24h+"


def tag_leg(leg: dict) -> dict:
    sport = str(leg.get("sport", "")).lower()
    if sport not in CORE:
        return {"leg_id": leg.get("leg_id"), "skip": "non_core_sport"}
    ask = leg.get("ask")
    bid = leg.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    width = (ask - bid) if ask is not None and bid is not None else None
    lead_h = None
    if leg.get("decision_ts") and leg.get("start_ts"):
        lead_h = (parse_ts(leg["start_ts"]) - parse_ts(leg["decision_ts"])).total_seconds() / 3600
    flags = []
    # F558-A (process rule already supported by CLA-185/187; re-confirmed NBA in CLA-558 t7):
    # a leg bought after scheduled start without a LIVE tag.
    if lead_h is not None and lead_h < 0 and "LIVE" not in str(leg.get("tag", "")).upper():
        flags.append("F558_A_INPLAY_UNTAGGED")
    # F558-B: booster cushion computed off a book line that has since moved (stale-line trap).
    # Open-line under tails are fatter than close-line under tails in NBA (12 vs 0 discordant
    # games) because the move was informative; recompute the cushion from the latest line.
    bl0, bl1 = leg.get("book_line_at_decision"), leg.get("book_line_latest")
    if leg.get("market_class") == "tail_total_no" and bl0 is not None and bl1 is not None:
        if abs(bl1 - bl0) >= {"mlb": 0.5}.get(sport, 1.5):
            flags.append("F558_B_BOOSTER_LINE_MOVED")
    # S558-1 (shadow label only; NCAAB is excluded from live tickets): early NCAAB favourite.
    if (sport == "ncaab" and leg.get("market_class") == "moneyline" and mid is not None
            and mid >= 0.90 and lead_h is not None and lead_h >= 12):
        flags.append("S558_1_NCAAB_EARLY_FAV")
    return {
        "schema": "cla558.shadow.v1",
        "leg_id": leg.get("leg_id"),
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "sport": sport,
        "market_class": leg.get("market_class"),
        "ask": ask, "bid": bid, "mid": mid, "width": width,
        "leg_p": mid,  # mid is the leg probability; no horizon offset (CLA-187, CLA-558 t1-t2)
        "lead_h": None if lead_h is None else round(lead_h, 3),
        "hz": None if lead_h is None else horizon_bucket(lead_h),
        "flags": flags,
        "affects_ticket": False,
    }


def tag_ticket(t: dict) -> dict:
    a = t["ask_product"]
    u = -math.log(a)
    pred = markup_curve(u)
    out = {"schema": "cla558.ticket.v1", "ticket_id": t.get("ticket_id"), "n_legs": t["n_legs"],
           "n_games": t["n_games"], "u": round(u, 4), "pred_ln_markup": round(pred, 4),
           "same_game_share": round((t["n_legs"] - t["n_games"]) / t["n_legs"], 4)}
    if t.get("posted_price_ex_fee"):
        out["obs_ln_markup"] = round(math.log(t["posted_price_ex_fee"] / a), 4)
        out["resid"] = round(out["obs_ln_markup"] - pred, 4)
    return out


def selftest() -> None:
    leg = {"leg_id": "x", "sport": "nba", "market_class": "prot_floor", "ask": 0.95, "bid": 0.93,
           "decision_ts": "2026-12-20T19:30:00-08:00", "start_ts": "2026-12-20T19:00:00-08:00",
           "tag": ""}
    r = tag_leg(leg)
    assert r["hz"] == "inplay" and "F558_A_INPLAY_UNTAGGED" in r["flags"], r
    leg2 = dict(leg, tag="LIVE")
    assert "F558_A_INPLAY_UNTAGGED" not in tag_leg(leg2)["flags"]
    b = {"leg_id": "b", "sport": "nhl", "market_class": "tail_total_no", "ask": 0.93, "bid": 0.91,
         "book_line_at_decision": 6.5, "book_line_latest": 5.0}
    assert "F558_B_BOOSTER_LINE_MOVED" in tag_leg(b)["flags"]
    assert tag_leg({"leg_id": "s", "sport": "soccer"})["skip"] == "non_core_sport"
    assert abs(markup_curve(-math.log(1 / 20))) < 1e-12
    tk = tag_ticket({"ticket_id": "t", "n_legs": 30, "n_games": 10, "ask_product": 0.004})
    assert tk["same_game_share"] == round(20 / 30, 4)
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--tickets")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not a.out:
        ap.error("--out required")
    with open(a.out, "w") as fo:
        if a.legs:
            with open(a.legs) as fi:
                for line in fi:
                    if line.strip():
                        fo.write(json.dumps(tag_leg(json.loads(line))) + "\n")
        if a.tickets:
            with open(a.tickets) as fi:
                for line in fi:
                    if line.strip():
                        fo.write(json.dumps(tag_ticket(json.loads(line))) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
