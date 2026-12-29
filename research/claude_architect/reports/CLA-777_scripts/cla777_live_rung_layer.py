#!/usr/bin/env python3
"""CLA-777 live/sharp layer for the CLA-728 rung builder. SHADOW ONLY. UNEXECUTED.

Written 2026-12-28 by Claude Architect (worker 6). Research prototype: it never places orders,
never sends RFQs, never opens SQLite, and reads no credentials. It wraps the CLA-728 rules
(cla728_leg_rules.py, also unexecuted) with the timing, staleness, injury and in-play checks
specified in ../cla-777_live_and_sharp_market_integration_follow_through_on_report_c.md (§5).

Inputs (all JSON, passed in by the caller):
  legs      : list of pool legs {ticker, side, sport, kind, game, player, ask, bid,
              book_read_utc, commence_utc, commence_source, espn_tier, espn_snapshot_age_min,
              steam_60 (mid now - mid 60 min ago, or None)}
  now_utc   : epoch seconds at decision time
Outputs: rows of schema cla777.live_leg.v1 and cla777.live_ticket.v1 (see report §6).
"""
import json
import math
import sys

# CLA-728 markup model (date-clustered fit, Nov 1-Dec 26, 10x-1000x fair).
B0, BN, BL = -0.1088, 0.0039, 0.0757
# CLA-777 in-play tax: excess log markup per unit of in-play leg share (t 2.28, 12 dates). Shadow.
B_LIVE = 0.818
# CLA-777 width term: excess log markup per cent of mean leg width (t 1.55). Telemetry only.
B_WIDTH_PER_CENT = 0.046

REREAD_MAX_S = 60          # CLA-705 Q2: book re-read no older than 60 s at RFQ time
ESPN_FRESH_MIN = 180       # CLA-300/370: tier usable only from a snapshot <= 180 min old
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_TICKET_SPORTS = CORE6 - {"NCAAB"}


def leg_checks(leg, now):
    """Return (decision, reasons). First failing hard rule decides; flags never change p."""
    r = []
    if leg["sport"] not in LIVE_TICKET_SPORTS:
        return "BLOCK", ["L-G0_SPORT"]
    if leg["kind"] == "yes_prop" and not leg["ticker"].split("-")[0].endswith("PROT"):
        return "BLOCK", ["L-G0_UNPROT_YES"]
    if leg["kind"] == "no_ceiling":
        return "BLOCK", ["L-G0_NO_CEILING"]
    # L1 phase: Odds API commence first; Kalshi start only as flagged fallback (+3 h trap).
    if leg.get("commence_source") != "odds_api":
        r.append("L1_COMMENCE_FALLBACK")
    if leg["commence_utc"] is None or leg["commence_utc"] <= now:
        return "BLOCK", ["L1_IN_PLAY_OR_UNKNOWN_START"] + r
    # L0 re-read freshness.
    if leg.get("book_read_utc") is None or now - leg["book_read_utc"] > REREAD_MAX_S:
        return "REREAD", ["L0_BOOK_STALE"] + r
    bid, ask = leg.get("bid"), leg.get("ask")
    if ask is None:
        return "BLOCK", ["K-G2_NO_ASK"] + r
    if bid is None or bid < 0.30:
        return "BLOCK", ["K-G3_ONE_SIDED"] + r
    if ask - bid > 0.08:
        return "BLOCK", ["K-G4_WIDE"] + r
    if leg["kind"] == "yes_prop" and ask < 0.955:
        return "BLOCK", ["K-G5_PROT_UNDER_96"] + r
    if not (0.80 <= ask <= 0.99):
        return "BLOCK", ["K-G6_PRICE_BAND"] + r
    # L2 injury.
    tier, age = leg.get("espn_tier"), leg.get("espn_snapshot_age_min")
    if tier in ("OUT", "DOUBTFUL") and age is not None and age <= ESPN_FRESH_MIN:
        return "SWAP_PLAYER", ["L2_OUT_DOUBTFUL"] + r
    if tier == "QUESTIONABLE" and age is not None and age <= 24 * 60:
        r.append("L2_Q_FRESH_CONFIRM")
    # L3 steam: telemetry only (steam passes through to the mid; CLA-713/770).
    if leg.get("steam_60") is not None and leg["steam_60"] <= -0.02:
        r.append("L3_STEAM_AGAINST_TELEMETRY")
    if ask - bid > 0.03:
        r.append("L4_WIDE_GT3C_TELEMETRY")
    return "PASS", r


def family(leg):
    if leg["kind"] in ("yes_prop", "no_ceiling"):
        return "P:%s:%s" % (leg["game"], leg["player"])
    if leg["kind"] in ("spread", "moneyline"):
        return "L:%s" % leg["game"]
    return "T:%s" % leg["game"]


def predicted_realized(fair, n, live_share=0.0):
    lf = math.log(fair)
    return fair * math.exp(-(B0 + BN * n + BL * lf + B_LIVE * live_share))


def build_rung(passing, rung, usage, shared_cap=2):
    """Safest member per family, families safest-first, stop at the realized target (K-R1/K-R2)."""
    best = {}
    for leg in passing:
        if usage.get(leg["ticker"], 0) >= shared_cap:
            continue  # capped: the family falls to another player, never a tighter rung (K-F1)
        f = family(leg)
        mid = (leg["ask"] + leg["bid"]) / 2
        if f not in best or mid > best[f][0] or (
                abs(mid - best[f][0]) < 0.005 and leg["ask"] - leg["bid"] < best[f][1]["ask"] - best[f][1]["bid"]):
            best[f] = (mid, leg)
    order = sorted(best.values(), key=lambda t: -t[0])
    chosen, lf = [], 0.0
    for mid, leg in order:
        chosen.append(leg)
        lf += -math.log(leg["ask"])
        if predicted_realized(math.exp(lf), len(chosen)) >= rung:
            return "BUILD", chosen, lf
    return "SKIP_RUNG_NO_SUPPLY", [], lf


def run(legs, now, ladder=(100, 250), stake=None):
    leg_rows, passing = [], []
    for leg in legs:
        dec, reasons = leg_checks(leg, now)
        mid = None if leg.get("bid") is None or leg.get("ask") is None else (leg["ask"] + leg["bid"]) / 2
        leg_rows.append({"schema": "cla777.live_leg.v1", "as_of_utc": now, "ticker": leg["ticker"],
                         "side": leg.get("side", "yes"), "sport": leg["sport"], "family": family(leg),
                         "decision": dec, "reasons": reasons, "p_leg": mid,
                         "book_age_s": None if leg.get("book_read_utc") is None else now - leg["book_read_utc"],
                         "espn_tier": leg.get("espn_tier"), "steam_60": leg.get("steam_60"), "outcome": None})
        if dec == "PASS":
            passing.append(leg)
    usage, tickets = {}, []
    for rung in sorted(ladder):
        dec, chosen, lf = build_rung(passing, rung, usage)
        widths = [l["ask"] - l["bid"] for l in chosen]
        mean_w = sum(widths) / len(widths) if widths else None
        row = {"schema": "cla777.live_ticket.v1", "as_of_utc": now, "rung": rung, "stake_dollars": stake,
               "decision": dec, "n_legs": len(chosen), "fair_x": round(math.exp(lf), 2) if chosen else None,
               "pred_realized_x": round(predicted_realized(math.exp(lf), len(chosen)), 2) if chosen else None,
               "live_share": 0.0, "mean_width_c": None if mean_w is None else round(100 * mean_w, 2),
               "flag_markup_wide": bool(mean_w is not None and mean_w > 0.03),
               "max_book_age_s": max([now - l["book_read_utc"] for l in chosen], default=None),
               "legs": [l["ticker"] for l in chosen], "realized_x": None, "won": None}
        if dec == "BUILD":
            for l in chosen:
                usage[l["ticker"]] = usage.get(l["ticker"], 0) + 1
        tickets.append(row)
    return leg_rows, tickets


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    lr, tr = run(data["legs"], data["now_utc"], tuple(data.get("ladder", (100, 250))), data.get("stake"))
    for row in lr + tr:
        print(json.dumps(row))
