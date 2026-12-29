#!/usr/bin/env python3
"""CLA-648 prototype: "Current gaps" x live/sharp leg gate (research only).

NOT EXECUTED in the authoring runner (python3 needed approval). Run first:
    python3 -I cla648_gap_live_gate.py --selftest          -> expect PASS
    python3 -I cla648_gap_live_gate.py --pool <latest_pool.json> --out shadow.jsonl

Pure functions only. No network, no orders, no RFQs, no database access.
Implements report sections 4.1-4.4 and the shadow schema cla648.gap_live.v1.
The probability of a leg is the tight current Kalshi mid; nothing here shifts a
probability for steam, news, quote horizon or zero-reach (all failed walk-forward).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla648.gap_live.v1"
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
MAX_WIDTH_C = 4            # width_c > 4 -> re-quote (CLA-125/643)
MIN_BID = 0.30             # one-sided book trap (CLA-637)
MAX_QUOTE_AGE_S = 120      # re-quote at submit
NEWS_HOLD_MIN = 20         # CLA-114: Kalshi lags ESPN 10-20 min
MOVE_HOLD_C = 3            # abs 20-min Kalshi move >= 3c -> hold and re-quote
STEAM_BLOCK_C = 4          # unabsorbed book move >= 4c against -> block (CLA-640)
BOOK_STAMP_MAX_S = 600
PROT_ANCHOR_MIN_ASK = 0.96 # *PROT YES under 96c fails (CLA-276/296/635, this brief 2.6)
CORE_MIN_MID = 0.90
BOOSTER_MIN_MID = 0.85
NHL_NO_POINTS_TEAM_CAP = 2 # CLA-642
DABBLE_LEGS = 16
DABBLE_TEAM_SIDE_CAP = 2   # CLA-642


def _utc(ts: str) -> datetime:
    """Parse ISO stamps with Z, +00:00 or -08:00 offsets to aware UTC."""
    s = ts.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _r4(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x, 4)


def leg_features(leg: Dict[str, Any], now: datetime, ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Section 4.1 features. ctx may carry quote_age_s, move_20m_c, news_20m,
    book_stamp_age_s, book_move_c, zero_reach_flat (all optional)."""
    ctx = ctx or {}
    ask = leg.get("side_ask")
    bid = leg.get("side_bid") or 0
    bid = bid if bid and bid > 0 else None
    width_c = round((ask - bid) * 100) if (ask is not None and bid is not None) else None
    mid = (ask + bid) / 2 if (ask is not None and bid is not None and bid >= MIN_BID) else None
    start = leg.get("start_utc")
    mts = round((_utc(start) - now).total_seconds() / 60) if start else None
    phase = "pregame" if (mts is not None and mts >= 1) else "inplay"
    qage = ctx.get("quote_age_s", 0)
    p_leg = mid if (mid is not None and width_c is not None and width_c <= MAX_WIDTH_C and qage <= MAX_QUOTE_AGE_S) else None
    mp = leg.get("model_p")
    p_floor = min(mp, mid) if (mp is not None and mid is not None) else None
    move = ctx.get("move_20m_c")
    bmove = ctx.get("book_move_c")
    absorbed = None
    if move is not None and bmove is not None and bmove != 0:
        absorbed = (move > 0) == (bmove > 0) and abs(move) >= 0.5 * abs(bmove)
    series = str(leg.get("series") or leg.get("ticker", "").split("-")[0])
    is_prot_yes = leg.get("side") == "yes" and series.endswith("PROT")
    is_yes_prop = leg.get("side") == "yes" and "prop" in str(leg.get("kind", ""))
    return {
        "ask": ask, "bid": bid, "width_c": width_c, "mid": mid, "quote_age_s": qage,
        "minutes_to_start": mts, "phase": phase, "p_leg": p_leg, "p_floor_check": p_floor,
        "move_20m_c": move, "news_20m": bool(ctx.get("news_20m", False)),
        "book_stamp_age_s": ctx.get("book_stamp_age_s"), "book_move_c": bmove,
        "kalshi_absorbed": absorbed, "zero_reach_flat": ctx.get("zero_reach_flat"),
        "is_prot_yes": is_prot_yes, "is_yes_prop": is_yes_prop,
    }


def leg_gate(leg: Dict[str, Any], now: datetime, ctx: Optional[Dict[str, Any]] = None,
             floor: float = 0.85, ticket_pregame: bool = True, live_ticket: bool = True) -> Dict[str, Any]:
    """Rules L0-L5 (section 4.2). Returns one cla648.gap_live.v1 row."""
    f = leg_features(leg, now, ctx)
    flags: List[str] = []
    sport = str(leg.get("sport", "")).upper()
    # L0 standing rules
    if sport not in CORE6:
        flags.append("BLOCK_SPORT")
    if sport == "NCAAB" and live_ticket:
        flags.append("BLOCK_NCAAB")
    if f["is_yes_prop"] and not f["is_prot_yes"]:
        flags.append("BLOCK_UNPROTECTED_YES_PROP")
    # L1 phase
    if ticket_pregame and f["phase"] == "inplay":
        flags.append("BLOCK_INPLAY")
    # L2 quote
    if f["mid"] is None:
        flags.append("BLOCK_NO_TWO_SIDED_QUOTE")
    if f["width_c"] is not None and f["width_c"] > MAX_WIDTH_C:
        flags.append("REQUOTE_WIDE")
    if f["quote_age_s"] > MAX_QUOTE_AGE_S:
        flags.append("REQUOTE_STALE")
    # L3 floor (min(model, mid) for qualification only)
    if f["p_floor_check"] is not None and f["p_floor_check"] < floor:
        flags.append("FLOOR_FAIL_MIN_MODEL_MID")
    # L4 news and steam: hold or veto, never shift
    if f["news_20m"]:
        flags.append("HOLD_NEWS")
    if f["move_20m_c"] is not None and abs(f["move_20m_c"]) >= MOVE_HOLD_C:
        flags.append("HOLD_MOVING")
    if f["book_stamp_age_s"] is None:
        flags.append("SHARP_UNSTAMPED")
    elif (f["book_stamp_age_s"] <= BOOK_STAMP_MAX_S and f["book_move_c"] is not None
          and f["book_move_c"] <= -STEAM_BLOCK_C and f["kalshi_absorbed"] is False):
        flags.append("BLOCK_UNABSORBED_STEAM")
    # L5 class
    if f["is_prot_yes"] and f["ask"] is not None and f["ask"] < PROT_ANCHOR_MIN_ASK:
        flags.append("BLOCK_PROT_UNDER_96")

    blocking = [x for x in flags if x.startswith("BLOCK")]
    holding = [x for x in flags if x.startswith(("REQUOTE", "HOLD")) or x == "FLOOR_FAIL_MIN_MODEL_MID"]
    if blocking:
        action = "BLOCK"
    elif holding:
        action = "HOLD_REQUOTE"
    elif f["is_prot_yes"] and f["ask"] is not None and f["ask"] >= PROT_ANCHOR_MIN_ASK:
        action = "ANCHOR_OK"
    elif f["mid"] is not None and f["mid"] >= CORE_MIN_MID:
        action = "CORE_OK"
    else:
        action = "BOOSTER_ONLY"
    return {
        "schema": SCHEMA,
        "as_of_pt": now.astimezone().isoformat(timespec="seconds"),
        "leg": f"{leg.get('ticker')}:{leg.get('side')}",
        "sport": leg.get("sport"), "leg_type": leg.get("leg_type"), "game": leg.get("game_key"),
        "player": leg.get("player"), "protected": leg.get("protected"), "side": leg.get("side"),
        "ask": f["ask"], "bid": f["bid"], "width_c": f["width_c"], "mid": _r4(f["mid"]),
        "model_p": leg.get("model_p"), "p_leg": _r4(f["p_leg"]), "p_floor_check": _r4(f["p_floor_check"]),
        "minutes_to_start": f["minutes_to_start"], "phase": f["phase"],
        "injury_status": leg.get("injury_status"), "sharp_book_stamp": (ctx or {}).get("book_last_update"),
        "zero_reach_tag": f["zero_reach_flat"], "requote_required": True,
        "requote_max_age_s": MAX_QUOTE_AGE_S, "news_hold_min": NEWS_HOLD_MIN,
        "flags": flags, "action": action,
    }


def ticket_check(rows: List[Dict[str, Any]], posted_multiple: Optional[float],
                 protected_picks: bool, stake_usd: float) -> Dict[str, Any]:
    """Section 4.3. rows are leg_gate outputs for one ticket."""
    problems: List[str] = []
    if not protected_picks:
        problems.append("TICKET_PP_OFF")
    if any(r["action"] not in ("ANCHOR_OK", "CORE_OK", "BOOSTER_OK", "BOOSTER_ONLY") for r in rows):
        problems.append("LEG_NOT_PLACEABLE")
    if not any(r["action"] == "ANCHOR_OK" for r in rows):
        problems.append("NO_PROTECTED_ANCHOR")
    legs = [r["leg"] for r in rows]
    if len(set(legs)) != len(legs):
        problems.append("DUPLICATE_LEG")
    by_team: Dict[str, int] = {}
    for r in rows:
        if r.get("sport") == "NHL" and r.get("side") == "no" and "POINTS" in str(r.get("leg", "")).upper():
            team = str(r.get("player") or "")[:3]  # placeholder: real team key comes from the roster join
            by_team[team] = by_team.get(team, 0) + 1
    if any(v > NHL_NO_POINTS_TEAM_CAP for v in by_team.values()):
        problems.append("NHL_NO_POINTS_TEAM_CAP")
    if any(r["phase"] == "inplay" for r in rows):
        problems.append("INPLAY_SHARE_NONZERO")
    ps = [r["p_leg"] for r in rows]
    p_ticket = None
    exp_miss = None
    if ps and all(p is not None for p in ps):
        p_ticket = 1.0
        for p in ps:
            p_ticket *= p
        exp_miss = sum(1 - p for p in ps)
    asks = [r["ask"] for r in rows if r["ask"] is not None]
    prod_ask = None
    if len(asks) == len(rows) and asks:
        prod_ask = 1.0
        for a in asks:
            prod_ask *= a
    rpu = (prod_ask * posted_multiple) if (prod_ask is not None and posted_multiple) else None
    bucket = None
    if posted_multiple:
        bucket = ("u25x" if posted_multiple < 25 else "25-100x" if posted_multiple < 100 else
                  "100-300x" if posted_multiple < 300 else "300-1000x" if posted_multiple < 1000 else "1000x+")
    return {
        "schema": SCHEMA + ".ticket", "n_legs": len(rows), "stake_usd": round(float(stake_usd), 2),
        "p_ticket": _r4(p_ticket), "exp_miss": _r4(exp_miss), "return_per_usd_at_asks": _r4(rpu),
        "posted_bucket": bucket, "inplay_share": (sum(r["phase"] == "inplay" for r in rows) / len(rows)) if rows else None,
        "problems": problems, "verdict": "PASS" if not problems else "BLOCK",
    }


def dabble16(cands: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Section 4.4. cands: dicts with leg, team, side, p_novig (or mid), ok (bool).
    Ranks by market probability, never by model edge; cap 2 per team-side; exactly 16 or NO_SLIP."""
    ranked = sorted((c for c in cands if c.get("ok", True) and c.get("p_novig") is not None),
                    key=lambda c: -c["p_novig"])
    picked: List[Dict[str, Any]] = []
    caps: Dict[str, int] = {}
    seen = set()
    for c in ranked:
        key = f"{c.get('team')}|{c.get('side')}"
        if c["leg"] in seen or caps.get(key, 0) >= DABBLE_TEAM_SIDE_CAP:
            continue
        picked.append(c)
        seen.add(c["leg"])
        caps[key] = caps.get(key, 0) + 1
        if len(picked) == DABBLE_LEGS:
            break
    if len(picked) != DABBLE_LEGS:
        return {"schema": SCHEMA + ".dabble16", "verdict": "NO_SLIP", "n": len(picked)}
    exp_hits = sum(c["p_novig"] for c in picked)
    return {"schema": SCHEMA + ".dabble16", "verdict": "SLIP", "n": DABBLE_LEGS,
            "legs": [c["leg"] for c in picked], "exp_hits": round(exp_hits, 3)}


def run_pool(pool: Dict[str, Any]) -> List[Dict[str, Any]]:
    now = _utc(pool["generated_pt"])
    return [leg_gate(leg, now) for leg in pool.get("legs", [])]


def _selftest() -> int:
    now = _utc("2026-12-28T04:31:01-08:00")
    base = {"ticker": "KXNBAREBPROT-26DEC28MINDEN-MINX3-2", "series": "KXNBAREBPROT", "side": "yes",
            "kind": "prot_prop", "sport": "NBA", "leg_type": "prot_yes_floor", "game_key": "26DEC28MINDEN",
            "protected": True, "start_utc": "2026-12-29T03:40:00+00:00", "model_p": 0.98}
    ok = True
    # 1. 99/97 protected anchor, 2c wide -> ANCHOR_OK (no stamp only logs SHARP_UNSTAMPED)
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.97), now)
    ok &= r["action"] == "ANCHOR_OK" and abs(r["p_leg"] - 0.98) < 1e-9
    # 2. 99/93 -> wider than 4c -> HOLD_REQUOTE (pool case)
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.93), now)
    ok &= r["action"] == "HOLD_REQUOTE" and "REQUOTE_WIDE" in r["flags"] and r["p_leg"] is None
    # 3. *PROT YES at 94c -> BLOCK_PROT_UNDER_96
    r = leg_gate(dict(base, side_ask=0.94, side_bid=0.93), now)
    ok &= r["action"] == "BLOCK" and "BLOCK_PROT_UNDER_96" in r["flags"]
    # 4. in play -> BLOCK_INPLAY
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.98, start_utc="2026-12-28T12:00:00Z"), now)
    ok &= "BLOCK_INPLAY" in r["flags"] and r["phase"] == "inplay"
    # 5. unprotected YES prop -> BLOCK
    r = leg_gate(dict(base, series="KXNBAREB", ticker="KXNBAREB-26DEC28MINDEN-MINX3-2", kind="prop",
                      protected=False, side_ask=0.99, side_bid=0.98), now)
    ok &= "BLOCK_UNPROTECTED_YES_PROP" in r["flags"]
    # 6. NCAAB on a live ticket -> BLOCK
    r = leg_gate(dict(base, sport="NCAAB", side_ask=0.99, side_bid=0.98), now)
    ok &= "BLOCK_NCAAB" in r["flags"]
    # 7. one-sided book (bid 0.20) -> BLOCK_NO_TWO_SIDED_QUOTE
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.20), now)
    ok &= "BLOCK_NO_TWO_SIDED_QUOTE" in r["flags"]
    # 8. news within 20 min -> HOLD, not a probability change
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.97), now, {"news_20m": True})
    ok &= r["action"] == "HOLD_REQUOTE" and abs(r["p_leg"] - 0.98) < 1e-9
    # 9. stamped unabsorbed book steam -5c -> BLOCK
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.97), now,
                 {"book_stamp_age_s": 120, "book_move_c": -5, "move_20m_c": 0})
    ok &= "BLOCK_UNABSORBED_STEAM" in r["flags"]
    # 10. absorbed steam (Kalshi moved -3 with book -5) -> HOLD_MOVING, no block
    r = leg_gate(dict(base, side_ask=0.99, side_bid=0.97), now,
                 {"book_stamp_age_s": 120, "book_move_c": -5, "move_20m_c": -3})
    ok &= "BLOCK_UNABSORBED_STEAM" not in r["flags"] and "HOLD_MOVING" in r["flags"]
    # 11. team spread NO 97/96 -> CORE_OK
    r = leg_gate({"ticker": "KXNBASPREAD-26DEC28MINDEN-DEN9", "series": "KXNBASPREAD", "side": "no",
                  "kind": "spread", "sport": "NBA", "leg_type": "spread_no", "game_key": "26DEC28MINDEN",
                  "start_utc": "2026-12-29T03:40:00+00:00", "side_ask": 0.97, "side_bid": 0.96}, now)
    ok &= r["action"] == "CORE_OK"
    # 12. ticket without anchor -> BLOCK
    t = ticket_check([r], posted_multiple=1.05, protected_picks=True, stake_usd=2.5)
    ok &= t["verdict"] == "BLOCK" and "NO_PROTECTED_ANCHOR" in t["problems"]
    # 13. Dabble: 15 candidates -> NO_SLIP; 20 across 10 teams -> 16 legs, cap 2 per team-side
    c15 = [{"leg": f"L{i}", "team": f"T{i}", "side": "o", "p_novig": 0.9} for i in range(15)]
    ok &= dabble16(c15)["verdict"] == "NO_SLIP"
    c20 = [{"leg": f"L{i}", "team": f"T{i % 10}", "side": "o", "p_novig": 0.95 - i / 1000} for i in range(30)]
    d = dabble16(c20)
    ok &= d["verdict"] == "SLIP" and d["n"] == 16
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pool")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    if not a.pool:
        ap.error("--pool required")
    with open(a.pool) as fh:
        rows = run_pool(json.load(fh))
    out = open(a.out, "w") if a.out else sys.stdout
    for r in rows:
        out.write(json.dumps(r) + "\n")
    if a.out:
        out.close()
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["action"]] = counts.get(r["action"], 0) + 1
    print(json.dumps(counts), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
