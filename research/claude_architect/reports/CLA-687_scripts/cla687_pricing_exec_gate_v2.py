#!/usr/bin/env python3
"""CLA-687 shadow gate v2: pricing, devig and execution x live/sharp (supersedes CLA-655 v1).

RESEARCH / SHADOW ONLY. GET-only inputs, writes JSONL rows. Never places orders, never creates or
accepts RFQs, never boosts a probability. NOT EXECUTED in the CLA-687 runner (python3 needed approval).
Fixes the 24 desk-check defects in CLA-655_scripts/cla655_pricing_exec_live_gate.py (see report §5).

Schema: cla687.pricing_exec_live.v2 (one row per leg per decision, then one summary row).

Input pool: list of legs, or {"legs": [...]}. Expected leg keys (missing -> NOT_EVALUATED, never PASS):
  ticker, side ("yes"/"no"), sport, yes_bid, yes_ask (or side_bid/side_ask for our side),
  quote_ts (epoch s or ISO with tz; our own orderbook GET stamp), event_start_verified (epoch/ISO from a
  verified start source; NOT Kalshi occurrence_datetime, which runs ~3 h late, CLA-649),
  phase / is_live / live, last_pregame_mid, mid_screen, injury_found (bool), injury_status,
  news_last_change_ts, player, game_key, is_prot (bool), klass.
Side info (optional JSON, keyed "ticker:side"): book_last_update_ts, book_poll_ts, book_move_pts_15m,
  kalshi_mid_15m_ago.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone

SCHEMA = "cla687.pricing_exec_live.v2"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
ALIASES = {
    "basketball_nba": "nba", "americanfootball_nfl": "nfl", "icehockey_nhl": "nhl",
    "basketball_ncaab": "ncaab", "cbb": "ncaab", "ncaam": "ncaab", "ncaamb": "ncaab",
    "americanfootball_ncaaf": "ncaaf", "cfb": "ncaaf", "baseball_mlb": "mlb",
}
NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAB", "KXMARMAD")
NOT_EVAL, PASS, FAIL, FLAG, NA = "NOT_EVALUATED", "PASS", "FAIL", "FLAG", "NOT_APPLICABLE"

# Thresholds in integer half-cents (1 unit = 0.005), avoiding float-difference traps (defect 4).
HC_WIDTH_MAX = 10        # 5c
HC_BID_EMPTY = 60        # 30c
HC_PROT_MIN = 192        # 96c
HC_CUSHION = 6           # 3c
HC_RESCREEN_DROP = 4     # 2c
HC_SCREEN_90 = 180       # 90c
HC_KALSHI_UNMOVED = 2    # < 1c
KALSHI_AGE_MAX_MIN = 15.0
INPLAY_AGE_MAX_MIN = 2.0
BOOK_FRESH_MAX_MIN = 10.0
NEWS_HOLD_MIN = 30.0


def hc(p: float) -> int:
    """Price -> integer half-cents, rounding to the nearest half-cent."""
    return int(round(p * 200.0))


def parse_ts(v):
    """Epoch s / epoch ms / tz-aware ISO -> epoch s. Naive ISO, bool, garbage -> None (defects 12, 19)."""
    if v is None or isinstance(v, bool):
        return None
    try:
        if isinstance(v, (int, float)):
            x = float(v)
            return x / 1000.0 if x > 1e11 else x
        s = str(v).strip().replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            return None
        return d.timestamp()
    except (ValueError, TypeError, OverflowError):
        return None


def truthy(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v).strip().lower() in {"1", "true", "yes", "y", "live"}


def norm_sport(leg) -> str | None:
    s = str(leg.get("sport") or "").strip().lower()
    s = ALIASES.get(s, s)
    if str(leg.get("ticker", "")).upper().startswith(NCAAB_PREFIXES):
        s = "ncaab"                                      # series prefix wins over label (defect 8)
    return s or None


def side_book(leg):
    """Our-side (bid, ask). NO: ask = 1 - yes_bid, bid = 1 - yes_ask (defect 7)."""
    side = str(leg.get("side", "yes")).lower()
    sb, sa = leg.get("side_bid"), leg.get("side_ask")
    if sb is not None and sa is not None:
        return float(sb), float(sa)
    yb, ya = leg.get("yes_bid"), leg.get("yes_ask")
    if yb is None or ya is None:
        return None, None
    yb, ya = float(yb), float(ya)
    return (yb, ya) if side == "yes" else (1.0 - ya, 1.0 - yb)


def player_key(leg):
    """One-per-player key across series (PTS, PTSPROT, REB...) (defect 15)."""
    pl = (leg.get("player") or "").strip().lower()
    if not pl:
        return None
    return (norm_sport(leg), leg.get("game_key"), " ".join(pl.replace(".", "").split()))


def evaluate_leg(leg, side_info, now, floor_hc):
    g = {k: NOT_EVAL for k in ("G0_scope", "G1_anchor", "G1_prot", "G1_floor", "G2_age", "G3_phase",
                                "G4_rescreen", "G5_book", "G6_news", "G7_tail_model")}
    reasons, action = [], None

    def decide(a, why):
        nonlocal action
        reasons.append(why)
        if action is None:
            action = a                      # first failing gate decides; later gates still recorded

    key = f"{leg.get('ticker')}:{str(leg.get('side', 'yes')).lower()}"
    sport = norm_sport(leg)
    klass = leg.get("klass") or "unknown"
    row = {"schema": SCHEMA, "ticker": leg.get("ticker"), "side": str(leg.get("side", "yes")).lower(),
           "sport": sport, "klass": klass, "decided_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
           "boost": 0.0}

    # G0 scope
    if sport not in CORE6:
        g["G0_scope"] = FAIL; decide("BLOCK_SCOPE", f"G0:sport={sport}")
    elif sport == "ncaab":
        g["G0_scope"] = FLAG; decide("EXCLUDED_LIVE", "G0:ncaab_research_only")
    else:
        g["G0_scope"] = PASS

    # G1 anchor
    bid, ask = side_book(leg)
    p_leg, anchor, tax = None, "none", None
    if bid is None or ask is None or ask <= 0.0 or ask >= 1.0 or bid < 0.0:
        g["G1_anchor"] = FAIL; decide("BLOCK_NO_QUOTE", "G1:no_or_invalid_quote")        # defect 5
    else:
        hb, ha = hc(bid), hc(ask)
        w = ha - hb
        if w < 0:
            g["G1_anchor"] = FAIL; decide("NOT_PRICEABLE", "G1:crossed_book")             # defect 18
        elif hb < HC_BID_EMPTY:
            p_leg, anchor, tax = ask, "ask_empty_book", 0.0
            g["G1_anchor"] = FLAG; reasons.append("G1:bid<0.30_anchor_ask")
        elif w > HC_WIDTH_MAX:
            g["G1_anchor"] = FAIL; decide("NOT_PRICEABLE", f"G1:width_hc={w}")
        else:
            p_leg, anchor = (bid + ask) / 2.0, "tight_mid"
            tax = math.log(ask / p_leg) if p_leg > 0 else None
            g["G1_anchor"] = PASS
        row.update(bid=bid, ask=ask, width=round(ask - bid, 4))
    row.update(p_leg=p_leg, anchor=anchor, taker_tax_log=tax)

    # G1 *PROT: YES player props must be *PROT and protected ask >= 96c (defect 6)
    is_prop_yes = klass.startswith("prop") and row["side"] == "yes"
    if is_prop_yes:
        if not truthy(leg.get("is_prot")) and "PROT" not in str(leg.get("ticker", "")).upper():
            g["G1_prot"] = FAIL; decide("BLOCK_YES_PROP_NOT_PROT", "G1:yes_prop_not_prot")
        elif ask is None or hc(ask) < HC_PROT_MIN:
            g["G1_prot"] = FAIL; decide("BLOCK_PROT_UNDER_96", "G1:prot_ask<0.96")
        else:
            g["G1_prot"] = PASS
    else:
        g["G1_prot"] = NA                                                              # defect 16

    # G1 floor on p_leg, never on the ask (defect 3)
    if p_leg is None:
        g["G1_floor"] = NOT_EVAL
    elif hc(p_leg) < floor_hc:
        g["G1_floor"] = FAIL; decide("BLOCK_BELOW_FLOOR", f"G1:p_leg_hc={hc(p_leg)}<{floor_hc}")
    else:
        g["G1_floor"] = PASS

    # G2 Kalshi quote age (our own GET stamp)
    qts = parse_ts(leg.get("quote_ts"))
    age = None if qts is None else (now - qts) / 60.0
    if age is None or age < -1.0:
        g["G2_age"] = NOT_EVAL; decide("HOLD_REQUOTE", "G2:no_or_future_quote_stamp")
    elif age > KALSHI_AGE_MAX_MIN:
        g["G2_age"] = FAIL; decide("HOLD_REQUOTE", f"G2:age_min={age:.1f}")
    else:
        g["G2_age"] = PASS
    row["kalshi_age_min"] = None if age is None else round(age, 2)

    # G3 phase: recompute at decision time from a verified start; flags also count (defect 2)
    start = parse_ts(leg.get("event_start_verified"))
    flag_live = (str(leg.get("phase", "")).lower() == "live" or truthy(leg.get("is_live", False))
                 or truthy(leg.get("live", False)))
    if start is None and not flag_live:
        g["G3_phase"] = NOT_EVAL; decide("HOLD_REQUOTE", "G3:no_verified_start")
        phase = "unknown"
    else:
        phase = "inplay" if (flag_live or (start is not None and now >= start)) else "pregame"
        if phase == "pregame":
            g["G3_phase"] = PASS
        else:
            lpm = leg.get("last_pregame_mid")
            if age is None or age > INPLAY_AGE_MAX_MIN:
                g["G3_phase"] = FAIL; decide("BLOCK_INPLAY_STALE", "G3:live_quote_age>2m")
            elif lpm is None or ask is None:
                g["G3_phase"] = FAIL; decide("BLOCK_INPLAY_NO_ANCHOR", "G3:no_last_pregame_mid")  # defect 11
            elif hc(ask) - hc(float(lpm)) >= HC_CUSHION:
                g["G3_phase"] = FAIL; decide("BLOCK_CUSHION_CHASE", "G3:ask-last_pregame_mid>=3c")
            else:
                g["G3_phase"] = FLAG; decide("SHADOW_INPLAY", "G3:inplay_shadow_only")
    row["phase"] = phase

    # G4 re-screen 90c+ screens that fell >= 2c (CLA-645; CLA-655 P2 w = 1; CLA-687 T1 path WF null)
    ms = leg.get("mid_screen")
    if ms is None or p_leg is None:
        g["G4_rescreen"] = NOT_EVAL
    else:
        mv = hc(p_leg) - hc(float(ms))
        row["mid_move_since_screen_hc"] = mv
        if hc(float(ms)) >= HC_SCREEN_90 and mv <= -HC_RESCREEN_DROP:
            g["G4_rescreen"] = FLAG; reasons.append("G4:rescreened_at_current_mid")  # floor already re-applied
        else:
            g["G4_rescreen"] = PASS

    # G5 book steam: hold-only, needs a fresh per-book stamp distinct from the poll stamp (defect 9)
    si = side_info.get(key, {})
    blu, bpoll = parse_ts(si.get("book_last_update_ts")), parse_ts(si.get("book_poll_ts"))
    bmv, k15 = si.get("book_move_pts_15m"), si.get("kalshi_mid_15m_ago")
    if blu is None or (bpoll is not None and abs(blu - bpoll) < 1.0) or bmv is None or k15 is None or p_leg is None:
        g["G5_book"] = NOT_EVAL; reasons.append("G5:not_evaluated")
    elif (now - blu) / 60.0 > BOOK_FRESH_MAX_MIN:
        g["G5_book"] = NOT_EVAL; reasons.append("G5:book_stamp_stale")
    else:
        row["book_last_update_age_min"] = round((now - blu) / 60.0, 2)
        row["book_move_pts"] = bmv
        if float(bmv) <= -3.0 and abs(hc(p_leg) - hc(float(k15))) < HC_KALSHI_UNMOVED:
            g["G5_book"] = FAIL; decide("HOLD_REQUOTE", "G5:book_against_kalshi_unmoved")
        else:
            g["G5_book"] = PASS

    # G6 news: explicit not-found marker, never injury_status None (defect 1, 10)
    if klass.startswith("prop"):
        if leg.get("injury_found") is False:
            g["G6_news"] = FAIL; decide("BLOCK_NOT_FOUND", "G6:player_not_found")
        elif "injury_found" not in leg:
            g["G6_news"] = NOT_EVAL; decide("HOLD_REQUOTE", "G6:no_found_marker")
        else:
            nts = parse_ts(leg.get("news_last_change_ts"))
            if leg.get("news_last_change_ts") is not None and nts is None:
                g["G6_news"] = NOT_EVAL; decide("HOLD_REQUOTE", "G6:bad_news_stamp")
            elif nts is not None and (now - nts) / 60.0 <= NEWS_HOLD_MIN:
                g["G6_news"] = FAIL; decide("HOLD_REQUOTE", "G6:status_change<=30m")
            else:
                g["G6_news"] = PASS
    else:
        g["G6_news"] = NA

    # G7 flags: in-play tail re-price must be two-piece (CLA-687 T4) and is still shadow; MLB normal_tail_under
    if klass.startswith("tail_total") and phase == "inplay":
        g["G7_tail_model"] = FLAG; reasons.append("G7:inplay_tail_use_live_mid_only")
    elif klass.startswith("tail_total") and sport == "mlb" and leg.get("model") == "normal_tail_under":
        g["G7_tail_model"] = FLAG; reasons.append("G7:mlb_normal_tail_under_-2.3pp")
    else:
        g["G7_tail_model"] = NA

    row.update(gates=g, reasons=reasons, action=action or PASS,
               not_evaluated=[k for k, v in g.items() if v == NOT_EVAL], player_key=player_key(leg))
    return row


def ticket_accept(ticket_rows, rfq_multiple=None):
    """Accept rule on the ACTUAL ticket legs (defect 14): fair ticks >= 5 and prod(anchor)/quote >= 0.35."""
    ps = [r["p_leg"] for r in ticket_rows if r.get("p_leg")]
    if len(ps) != len(ticket_rows) or not ps:
        return {"accept": None, "reason": "missing_p_leg"}
    fair = 1.0 / math.prod(ps)
    out = {"fair_multiple": round(fair, 3), "fair_ticks": int(fair // 1),
           "sum_taker_tax_log": round(sum(r.get("taker_tax_log") or 0.0 for r in ticket_rows), 4)}
    if rfq_multiple:
        out["quote_over_fair"] = round(rfq_multiple / fair, 4)
        # prod(anchor) / quote-implied prob = rfq_multiple / fair
        out["accept"] = out["fair_ticks"] >= 5 and (rfq_multiple / fair) >= 0.35
    return out


def dabble16(rows):
    """Exactly 16 PASS legs, one per player, ranked by p_leg; never pads (complete=False if short)."""
    seen, out = set(), []
    for r in sorted((r for r in rows if r["action"] == PASS and r.get("p_leg") and r["player_key"]),
                    key=lambda r: -r["p_leg"]):
        if r["player_key"] in seen:
            continue
        seen.add(r["player_key"]); out.append(r)
        if len(out) == 16:
            break
    return {"n": len(out), "complete": len(out) == 16,
            "expected_hits": round(sum(r["p_leg"] for r in out), 3), "legs": [r["ticker"] for r in out]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--side-info")
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--now", help="epoch s or tz-aware ISO; default = current UTC")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    now = parse_ts(a.now) if a.now else datetime.now(timezone.utc).timestamp()
    if now is None:
        raise SystemExit("--now must be epoch seconds or a tz-aware ISO time")
    with open(a.pool) as f:
        pool = json.load(f)
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    legs = [({"ticker": x} if isinstance(x, str) else x) for x in legs]
    side_info = {}
    if a.side_info:
        with open(a.side_info) as f:
            side_info = json.load(f)
    rows = [evaluate_leg(l, side_info, now, hc(a.floor)) for l in list(legs)]
    counts = {}
    for r in rows:
        counts[r["action"]] = counts.get(r["action"], 0) + 1
    ne = {}
    for r in rows:
        for k in r["not_evaluated"]:
            ne[k] = ne.get(k, 0) + 1
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
        f.write(json.dumps({"schema": SCHEMA, "summary": True, "n": len(rows), "actions": counts,
                            "not_evaluated_by_gate": ne, "dabble16": dabble16(rows)}) + "\n")


if __name__ == "__main__":
    main()
