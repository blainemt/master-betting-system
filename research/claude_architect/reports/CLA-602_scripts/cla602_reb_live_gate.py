#!/usr/bin/env python3
"""CLA-602 shadow gate: rebound-chance conversion x live news / steam / in-game state.

RESEARCH PROTOTYPE. NOT EXECUTED (python3 is refused in the Claude Architect
parallel runner). Shadow output only: it never places, cancels or sizes a bet,
never sends an RFQ and never edits a live pool. It reads JSON files the caller
passes in and writes one JSONL shadow row per leg.

Inputs (all plain JSON / JSONL; no SQLite of any kind):
  --legs      candidate legs: [{ticker, side, k, player_id, team, game_id, tip_utc,
              ask, bid, quotes:[{t, ask, bid}], xreb, conv20, pmin20, pos}]
  --status    injury/status events: [{player_id, team, game_id, status, stamp_utc,
              prior10_min, prior20_reb}]
  --lines     game lines: [{game_id, total_open, total_close, home_spread_close,
              home_team, captured_utc}]
  --live      optional in-game state: [{game_id, player_id, period, clock_s,
              reb, pf, captured_utc}]
  --now       ISO time the gate is evaluated at
  --out       shadow JSONL path (under research/ only)

Rules are frozen from research/claude_architect/reports/
cla-602_live_and_sharp_market_integration_rebound_chance_conversion.md section 6.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone

SCHEMA = "cla602.reb.live.v1"

# ---- frozen thresholds (report section 6) ----
NEWS_HOLD_MIN = 20          # Kalshi props reprice 10-20 min after an ESPN stamp (CLA-114)
QUOTE_MAX_AGE_MIN = 15
QUOTE_MAX_WIDTH = 0.05      # CLA-125 width trap
BOX_MAX_AGE_DAYS = 2        # CLA-417 F3 stale-feature failure
MODEL_MAX_AGE_MIN = 90
VAC_MIN_PRIOR10 = 20.0      # teammate counts as a rotation absence
VAC6_REB = 6.0              # vacated rebounds per game that sets VAC6
KMOVE = 0.02                # 2c move of the side mid inside T-6h
FAV10 = -10.0               # player's team closing spread <= -10
PROT_MIN_ASK = 0.96         # *PROT YES floor gate (CLA-276/296/323)
ANCHOR_CUSHION = 3.0        # CLA-323 R1
LIVE_FOUL_HAIRCUT = 0.8     # lambda multiplier when 3+ fouls at the half


def ts(x: str) -> float:
    return datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()


def mid(q: dict) -> float:
    return (q["ask"] + q["bid"]) / 2.0


def pois_ge(n: int, lam: float) -> float:
    """P(X >= n) for X ~ Poisson(lam)."""
    if n <= 0:
        return 1.0
    term, cdf = math.exp(-lam), 0.0
    for i in range(n):
        if i > 0:
            term *= lam / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def vacated(leg: dict, status: list[dict], now: float) -> dict:
    outs = [
        s for s in status
        if s["game_id"] == leg["game_id"] and s["team"] == leg["team"]
        and s["player_id"] != leg["player_id"]
        and s["status"].upper().startswith("OUT")
        and ts(s["stamp_utc"]) <= now
        and (s.get("prior10_min") or 0) >= VAC_MIN_PRIOR10
    ]
    last_change = max(
        (ts(s["stamp_utc"]) for s in status
         if s["game_id"] == leg["game_id"] and s["team"] == leg["team"]
         and (s.get("prior10_min") or 0) >= VAC_MIN_PRIOR10
         and ts(s["stamp_utc"]) <= now),
        default=None,
    )
    vac = sum(s.get("prior20_reb") or 0.0 for s in outs)
    return {
        "vac_n": len(outs),
        "vac_reb": round(vac, 2),
        "vac6": vac >= VAC6_REB,
        "news_age_min": None if last_change is None else round((now - last_change) / 60, 1),
    }


def kmove(leg: dict, tip: float, now: float) -> dict:
    qs = sorted((q for q in leg.get("quotes", []) if ts(q["t"]) <= now), key=lambda q: ts(q["t"]))
    if not qs:
        return {"q_age_min": None, "q_width": None, "mid_now": None, "mid_t6h": None, "kmove": None}
    last = qs[-1]
    early = next((q for q in qs if ts(q["t"]) >= tip - 6 * 3600), None)
    m_now = mid(last)
    m_e = mid(early) if early else None
    return {
        "q_age_min": round((now - ts(last["t"])) / 60, 1),
        "q_width": round(last["ask"] - last["bid"], 3),
        "mid_now": round(m_now, 4),
        "mid_t6h": None if m_e is None else round(m_e, 4),
        "kmove": None if m_e is None else round(m_now - m_e, 4),
    }


def team_spread(leg: dict, line: dict | None) -> float | None:
    if not line or line.get("home_spread_close") is None:
        return None
    s = line["home_spread_close"]
    return s if leg["team"] == line["home_team"] else -s


def live_state(leg: dict, live: list[dict]) -> dict:
    rows = [r for r in live if r["game_id"] == leg["game_id"] and r["player_id"] == leg["player_id"]]
    if not rows:
        return {"live": False}
    r = max(rows, key=lambda x: ts(x["captured_utc"]))
    elapsed = (min(r["period"], 4) - 1) * 720 + (720 - r["clock_s"])
    rem_frac = max(0.0, (2880 - elapsed) / 2880)
    lam = leg["xreb"] * rem_frac
    if r["period"] >= 3 and r["pf"] >= 3:
        lam *= LIVE_FOUL_HAIRCUT
    need = leg["k"] - r["reb"]
    p_yes = pois_ge(need, lam)
    return {
        "live": True, "reb_now": r["reb"], "pf_now": r["pf"], "need": need,
        "lam_rem": round(lam, 3),
        "p_live": round(p_yes if leg["side"] == "yes" else 1 - p_yes, 4),
        "live_age_s": None,
    }


def evaluate(leg, status, lines, live, now, box_age_days, model_age_min) -> dict:
    tip = ts(leg["tip_utc"])
    v = vacated(leg, status, now)
    m = kmove(leg, tip, now)
    sp = team_spread(leg, lines.get(leg["game_id"]))
    cushion = leg["xreb"] / leg["k"] if leg["side"] == "yes" else leg["k"] / max(leg["xreb"], 0.1)
    is_prot = "PROT" in leg["ticker"].split("-")[0]
    flags, action = [], "PASS"

    # G0 identity and staleness: HOLD means re-verify and re-quote, never shift p.
    if v["news_age_min"] is not None and v["news_age_min"] < NEWS_HOLD_MIN:
        flags.append("HOLD_NEWS_FRESH")
    if m["q_age_min"] is None or m["q_age_min"] > QUOTE_MAX_AGE_MIN:
        flags.append("HOLD_QUOTE_STALE")
    if m["q_width"] is not None and m["q_width"] > QUOTE_MAX_WIDTH:
        flags.append("HOLD_QUOTE_WIDE")
    if box_age_days is not None and box_age_days > BOX_MAX_AGE_DAYS:
        flags.append("HOLD_FEATURES_STALE")
    if model_age_min is not None and model_age_min > MODEL_MAX_AGE_MIN and tip - now < 2 * 3600:
        flags.append("MODEL_STALE_USE_MID")
    if any(f.startswith("HOLD") for f in flags):
        action = "HOLD"

    # G1 standing gates (carried, not new)
    if leg["side"] == "yes" and is_prot and leg["ask"] < PROT_MIN_ASK:
        flags.append("VETO_PROT_UNDER_96C")
        action = "VETO"
    if leg["side"] == "no":
        flags.append("KALSHI_NO_CEILING_BANNED")  # standing order; Dabble Less only
    anchor = leg["side"] == "yes" and cushion >= ANCHOR_CUSHION

    # G2-G4 shadow tags (no probability change on YES legs; all leads are shadow)
    if v["vac6"]:
        flags.append("VAC6")
        if leg["side"] == "yes" and leg["k"] >= 1.5 * leg["xreb"]:
            flags.append("SHADOW_VETO_BREAKOUT_VAC6")
        if leg["side"] == "no":
            flags.append("SHADOW_LESS_LEAD_VAC6")
    if m["kmove"] is not None and abs(m["kmove"]) >= KMOVE:
        flags.append("KMOVE2")
        if leg["side"] == "no":
            flags.append("SHADOW_LESS_LEAD_KMOVE")
    if sp is not None and sp <= FAV10 and leg["side"] == "no":
        flags.append("SHADOW_LESS_LEAD_FAV10")

    lv = live_state(leg, live)
    if lv.get("live"):
        flags.append("LIVE_MONITOR_ONLY")  # no live adds; cash-out stays locked OFF

    return {
        "schema": SCHEMA, "eval_utc": datetime.fromtimestamp(now, timezone.utc).isoformat(),
        "ticker": leg["ticker"], "side": leg["side"], "k": leg["k"],
        "player_id": leg["player_id"], "game_id": leg["game_id"],
        "ask": leg["ask"], "p_book": m["mid_now"],  # book at the mid (CLA-274/323 R4)
        "xreb": leg["xreb"], "conv20": leg.get("conv20"), "cushion": round(cushion, 3),
        "anchor": anchor, "team_spread_close": sp,
        "box_age_days": box_age_days, "model_age_min": model_age_min,
        **v, **m, **lv, "flags": flags, "action": action,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--legs", "--status", "--lines", "--now", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--live", default=None)
    ap.add_argument("--box-age-days", type=float, default=None)
    ap.add_argument("--model-age-min", type=float, default=None)
    args = ap.parse_args()
    if not args.out.startswith("research/"):
        raise SystemExit("shadow output must stay under research/")
    legs = json.load(open(args.legs))
    status = json.load(open(args.status))
    lines = {x["game_id"]: x for x in json.load(open(args.lines))}
    live = json.load(open(args.live)) if args.live else []
    now = ts(args.now)
    with open(args.out, "a") as fh:
        for leg in legs:
            fh.write(json.dumps(evaluate(leg, status, lines, live, now,
                                         args.box_age_days, args.model_age_min)) + "\n")


if __name__ == "__main__":
    main()
