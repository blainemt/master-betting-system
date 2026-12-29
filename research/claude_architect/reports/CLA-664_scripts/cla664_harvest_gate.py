#!/usr/bin/env python3
"""CLA-664 harvest gate prototype (research only; NOT EXECUTED in the CLA-664 runner).

Mirrors the executed jq stage S1 in README.md (schema cla664.harvest_gate_leg.v1) and adds the
live inputs the tracker panel lacks: phase at submit, injury-news state, and sharp-book state.

Research/shadow use only. It places nothing, sends no RFQ, opens no database, and does not import
any production module. Input: JSONL of leg snapshots. Output: JSONL shadow rows.

Usage (shadow replay of the CLA-645 panel, equivalent to jq stage S1):
    python3 cla664_harvest_gate.py --in ../CLA-645_scripts/e645.jsonl --out shadow.jsonl --panel e645
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Iterable, Optional

SCHEMA = "cla664.harvest_gate_leg.v1"
MIN_BID = 0.30          # below this the book is one-sided; the ask is not a probability (CLA-637)
MAX_WIDTH = 0.05        # clean book width (F10: 6-8c books lose 2.2-2.8 pts vs ask)
STEAM_ABS = 0.02        # re-quote flag threshold on mid drift
CAP_ASK = 0.985         # multiplier-efficiency cap (F5, F9)
PROT_FLOOR = 0.96       # *PROT YES research floor (CLA-276/296/648)
SHARP_GAP = 0.04        # |book fair - Kalshi mid| against the leg that triggers HOLD (CLA-640/643)
NEWS_CLEAR_MAX_AGE_S = 30 * 60
QUOTE_MAX_AGE_S = 60
EPS = 1e-9


def r3(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x * 1000) / 1000


def book_quality(bid: Optional[float], ask: Optional[float]) -> str:
    """CLEAN / WIDE / ONE_SIDED, same thresholds as jq S1 (width compared with 0.0501)."""
    if bid is None or ask is None or bid < MIN_BID:
        return "ONE_SIDED"
    if (ask - bid) > MAX_WIDTH + 0.0001:
        return "WIDE"
    return "CLEAN"


def mid(bid: float, ask: float) -> float:
    return (bid + ask) / 2.0


def steam_flag(drift: float) -> str:
    if drift < -(STEAM_ABS - 0.0001):
        return "AGAINST"
    if drift > (STEAM_ABS - 0.0001):
        return "WITH"
    return "FLAT"


def phase_at(t_submit: int, start_ts: Optional[int]) -> str:
    """start_ts must come from an authoritative schedule (ESPN / league), never the pool
    start_utc fallback, which runs 3 h late (CLA-649)."""
    if start_ts is None:
        return "UNKNOWN"
    return "IN_PLAY" if t_submit >= start_ts else "PREGAME"


def news_state(t_submit: int, last_quote_ts: Optional[int], news_ts: Optional[int],
               status_fetch_ts: Optional[int]) -> str:
    if news_ts is not None and last_quote_ts is not None and news_ts > last_quote_ts:
        return "FRESH_NEWS"
    if status_fetch_ts is not None and (t_submit - status_fetch_ts) <= NEWS_CLEAR_MAX_AGE_S:
        return "CLEAR"
    return "NOT_EVALUATED"   # injury status None is NOT clear (CLA-650)


def sharp_state(p_leg: float, last_quote_ts: Optional[int], book_stamp: Optional[int],
                book_fair: Optional[float]) -> str:
    """book_stamp must be the book's own update time, not a cache-file mtime (CLA-635)."""
    if book_stamp is None or book_fair is None or last_quote_ts is None:
        return "NOT_EVALUATED"
    if book_stamp > last_quote_ts and (p_leg - book_fair) >= SHARP_GAP - EPS:
        return "STALE_KALSHI"
    return "OK"


def gate_leg(*, cls: str, phase: str, book: str, news: str, sharp: str, p_leg: float,
             ask: float, floor: float, hold_polls: int = 0, require_news: bool = False) -> str:
    """Decision order of report section 5.2."""
    if phase == "IN_PLAY":
        return "BLOCK_PHASE"
    if book != "CLEAN":
        return "BLOCK_BOOK"
    if news == "FRESH_NEWS" or (require_news and news == "NOT_EVALUATED"):
        return "HOLD_REQUOTE"
    if sharp == "STALE_KALSHI":
        return "FAIL_STALE" if hold_polls >= 2 else "HOLD_REQUOTE"
    eff_floor = max(floor, PROT_FLOOR) if cls == "prot_yes" else floor
    if p_leg < eff_floor - 0.0001:
        return "FAIL_FLOOR"
    if ask > CAP_ASK - 0.0001:
        return "FAIL_CAP98"
    return "PASS"


def leg_class(leg_id: str, market: str) -> str:
    side = leg_id.split(":")[-1]
    ticker = leg_id.split(":")[0]
    if market.startswith("player"):
        if side == "yes" and "PROT" in ticker.split("-")[0]:
            return "prot_yes"
        return "prop_" + side
    return "game_" + side


def shadow_row_e645(r: dict, floor: float = 0.90) -> dict:
    """Replay of the CLA-645 tracker panel: last pre-tip quote stands in for submit.
    The panel has no news/sharp/phase inputs, so those are constants (same as jq S1)."""
    m0, m1 = mid(r["b0"], r["a0"]), mid(r["b1"], r["a1"])
    bq0, bq1 = book_quality(r["b0"], r["a0"]), book_quality(r["b1"], r["a1"])
    dr = m1 - m0
    side = r["l"].split(":")[-1]
    cls = ("prop_" if r["mk"].startswith("player") else "game_") + side   # jq S1 classes
    if bq1 != "CLEAN":
        act = "BLOCK_BOOK"
    elif m1 > floor - 0.0001 and CAP_ASK > r["a1"]:
        act = "PASS"
    elif m1 > floor - 0.0001:
        act = "FAIL_CAP98"
    else:
        act = "FAIL_FLOOR"
    return {
        "schema": SCHEMA, "leg": r["l"], "sport": r["s"], "market": r["mk"], "cls": cls,
        "game": r["g"], "date": r.get("d"), "t_screen": r["t0"], "t_submit": r["t1"],
        "lead_min_submit": round((r["tip"] - r["t1"]) / 60),
        "phase_at_submit": "PREGAME",
        "ask_screen": r["a0"], "bid_screen": r["b0"], "book_screen": bq0,
        "ask_submit": r["a1"], "bid_submit": r["b1"], "book_submit": bq1,
        "mid_screen": r3(m0), "mid_submit": r3(m1), "drift": r3(dr), "steam": steam_flag(dr),
        "requote": abs(dr) > STEAM_ABS - 0.0001,
        "news_state": "NOT_EVALUATED", "sharp_state": "NOT_EVALUATED",
        "p_leg": r3(m1), "floor": floor, "kalshi_eligible": r["s"] != "ncaab",
        "ask_screen_pass": r["a0"] > 0.8999 and 0.995 > r["a0"],
        "action": act, "y": r.get("y"),
    }


def shadow_row_live(snap: dict, floor: float, hold_polls: int = 0) -> dict:
    """Live shadow row from a submit-time snapshot dict (keys documented in report section 5.1)."""
    bid, ask = snap["bid_submit"], snap["ask_submit"]
    bq = book_quality(bid, ask)
    m1 = mid(bid, ask) if bid is not None and ask is not None else None
    m0 = mid(snap["bid_screen"], snap["ask_screen"]) if snap.get("bid_screen") is not None else None
    dr = (m1 - m0) if (m1 is not None and m0 is not None) else 0.0
    cls = leg_class(snap["leg"], snap.get("market", "player"))
    ph = phase_at(snap["t_submit"], snap.get("start_ts"))
    nw = news_state(snap["t_submit"], snap.get("quote_ts"), snap.get("news_ts"), snap.get("status_fetch_ts"))
    sh = sharp_state(m1 or 0.0, snap.get("quote_ts"), snap.get("book_stamp"), snap.get("book_fair"))
    stale_quote = snap.get("quote_ts") is None or (snap["t_submit"] - snap["quote_ts"]) > QUOTE_MAX_AGE_S
    if stale_quote:
        act = "HOLD_REQUOTE"
    elif ph == "UNKNOWN":
        act = "HOLD_REQUOTE"
    else:
        act = gate_leg(cls=cls, phase=ph, book=bq, news=nw, sharp=sh, p_leg=m1 or 0.0, ask=ask,
                       floor=floor, hold_polls=hold_polls, require_news=cls == "prot_yes")
    return {
        "schema": SCHEMA, "leg": snap["leg"], "sport": snap.get("sport"), "market": snap.get("market"),
        "cls": cls, "game": snap.get("game"), "date": snap.get("date"),
        "t_screen": snap.get("t_screen"), "t_submit": snap["t_submit"],
        "lead_min_submit": None if snap.get("start_ts") is None else round((snap["start_ts"] - snap["t_submit"]) / 60),
        "phase_at_submit": ph, "start_source": snap.get("start_source"),
        "ask_screen": snap.get("ask_screen"), "bid_screen": snap.get("bid_screen"),
        "book_screen": book_quality(snap.get("bid_screen"), snap.get("ask_screen")),
        "ask_submit": ask, "bid_submit": bid, "book_submit": bq,
        "mid_screen": r3(m0), "mid_submit": r3(m1), "drift": r3(dr), "steam": steam_flag(dr),
        "requote": abs(dr) > STEAM_ABS - 0.0001,
        "news_state": nw, "sharp_state": sh, "book_stamp": snap.get("book_stamp"),
        "news_stamp": snap.get("news_ts"),
        "p_leg": r3(m1), "floor": floor, "kalshi_eligible": snap.get("sport") != "ncaab",
        "ask_screen_pass": snap.get("ask_screen") is not None and 0.8999 < snap["ask_screen"] < 0.995,
        "action": act, "y": None,
    }


def sixteen(rows: Iterable[dict], lo: float = 0.85, hi: float = 0.97) -> list:
    """Dabble proxy pick: PASS-quality legs in [lo, hi) ranked by p_leg, max 2 per game,
    1 per player-market (ticker parts 0..2), exactly 16 or empty."""
    cand = [r for r in rows if r.get("book_submit") == "CLEAN" and r.get("p_leg") is not None
            and lo - 0.0001 < r["p_leg"] < hi]
    cand.sort(key=lambda r: r["p_leg"], reverse=True)
    out, units, games = [], set(), {}
    for r in cand:
        if len(out) == 16:
            break
        unit = "-".join(r["leg"].split(":")[0].split("-")[0:3])
        if unit in units or games.get(r["game"], 0) >= 2:
            continue
        out.append(r)
        units.add(unit)
        games[r["game"]] = games.get(r["game"], 0) + 1
    return out if len(out) == 16 else []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--panel", choices=["e645", "live"], default="e645")
    ap.add_argument("--floor", type=float, default=0.90)
    a = ap.parse_args(argv)
    n = 0
    with open(a.inp) as f, open(a.out, "w") as g:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            row = shadow_row_e645(r, a.floor) if a.panel == "e645" else shadow_row_live(r, a.floor)
            g.write(json.dumps(row, separators=(",", ":")) + "\n")
            n += 1
    print("rows", n, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
