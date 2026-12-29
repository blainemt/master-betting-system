"""CLA-392 reference port: leg-selection rules from the "Linked blogs / Substack /
papers / datasets" heading, for Kalshi protected combos (100x-1000x) and Dabble 16.

STATUS: NOT EXECUTED. Python was refused in the runner that wrote it. The inline jq
programs in README.md are the reference. This file has no I/O side effects beyond
reading JSONL and printing shadow rows to stdout. It never places orders, sends RFQs,
opens a database or reads credentials. Every stake in its output is $0 (shadow).

Usage (when Python is allowed):
    python3 -I cla392_leg_rules.py audit  candidates.jsonl  > shadow_legs.jsonl
    python3 -I cla392_leg_rules.py rung   candidates.jsonl 100 > ticket.json
    python3 -I cla392_leg_rules.py dabble candidates.jsonl > slip16.json
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_SPORTS = CORE6 - {"ncaab"}  # NCAAB stays research-only on live Kalshi tickets
LINE_SUFFIXES = ("TOTAL", "TEAMTOTAL", "SPREAD", "GAME")

# Thresholds (all fixed by earlier briefs; none tuned here)
WIDTH_TIER1_C = 3
WIDTH_MAX_C = 5
P_MIN_PROP = 0.85
P_MIN_LINE = 0.80
P_MAX = 0.98
PROT_MIN = 0.96
W_MAX_DEFAULT = 0.20
W_MAX_SPECIAL = 0.35          # *PROT YES at 96c+ and tail-total NO boosters
TOO_GOOD_GAP = 0.10           # model or book fair minus ask (buildwithallen gate)
QUOTE_MAX_AGE_S = 600         # Kalshi edge half-life about 10 min (buildwithallen; CLA-114)
CAPS = {"per_player": 1, "per_game": 3, "lines_per_game": 2, "tail_no": 4}
WBAR_MAX = {100: 0.15, 250: 0.13, 500: 0.12, 1000: 0.10}


def r4(x: float) -> float:
    """Round half away from zero to 4 dp before any threshold comparison."""
    s = 1 if x >= 0 else -1
    return s * math.floor(abs(x) * 10000 + 0.5) / 10000


def series(ticker: str) -> str:
    return ticker.split("-", 1)[0] if ticker else ""


def is_line(leg: dict) -> bool:
    return series(leg.get("ticker", "")).endswith(LINE_SUFFIXES)


def leg_class(leg: dict) -> str:
    ser = series(leg.get("ticker", ""))
    side = leg.get("side", "yes")
    if is_line(leg):
        return "LINE_YES" if side == "yes" else "LINE_NO"
    if side == "no":
        return "NO_CEIL"
    # suffix test, never substring: a player code can contain the letters PROT
    return "PROT_YES" if ser.endswith("PROT") else "STD_YES"


def is_tail_no(leg: dict) -> bool:
    ser = series(leg.get("ticker", ""))
    return (leg.get("side") == "no" and ser.endswith(("TOTAL", "TEAMTOTAL"))
            and leg.get("sport") in {"nba", "nhl", "nfl", "ncaaf"})


def p_card(leg: dict):
    """Leg probability: the tight Kalshi mid. Returns (p, tier) or (None, None)."""
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is None or ask is None:
        return None, None
    width = round(100 * (ask - bid))
    if width > WIDTH_MAX_C:
        return None, None
    return r4((bid + ask) / 2), (1 if width <= WIDTH_TIER1_C else 2)


def waste(ask: float, p: float) -> float:
    """w = ln(ask/p) / ln(1/ask). P(clean) at fair = M^-(1 + w_bar)."""
    if ask >= 1 or p <= 0:
        return float("inf")
    return math.log(ask / p) / math.log(1 / ask)


def evaluate(leg: dict, live: bool = True, now_ts: float | None = None) -> dict:
    """Apply vetoes V0-V12 in order; return a shadow row."""
    out = dict(leg)
    v, flags = [], []
    sport, cls = leg.get("sport"), leg_class(leg)
    out["cls"] = cls
    if sport not in CORE6:
        v.append("V0_SPORT")
    if cls == "NO_CEIL":
        v.append("V1_NO_CEIL")
    if live and sport == "ncaab":
        v.append("V2_NCAAB_LIVE")
    if cls == "STD_YES":
        v.append("V3_PROT_REQUIRED")  # caller must re-route to the *PROT twin and re-evaluate
    p, tier = p_card(leg)
    out["p_card"], out["quote_tier"] = p, tier
    if p is None:
        v.append("V5_WIDE_OR_ONE_SIDED")
    else:
        if cls == "PROT_YES" and p < PROT_MIN:
            v.append("V4_PROT_UNDER_96")
        floor = P_MIN_LINE if is_line(leg) else P_MIN_PROP
        if p < floor or p >= P_MAX:
            v.append("V6_BAND")
        w = waste(leg["ask"], p)
        out["w"] = r4(w) if math.isfinite(w) else None
        special = (cls == "PROT_YES" and p >= PROT_MIN) or is_tail_no(leg)
        out["w_max"] = W_MAX_SPECIAL if special else W_MAX_DEFAULT
        if not math.isfinite(w) or r4(w) > out["w_max"]:
            v.append("V7_PRICE_WASTE")
        # V10 too-good-to-be-true: a model or book fair 10+ pp above the ask earns no
        # credit and forces a fresh re-quote (NCAAB: such legs hit 79.5% vs mid 83.5%)
        for src in ("model_p", "book_fair_p"):
            fair = leg.get(src)
            if fair is not None and r4(fair - leg["ask"]) >= TOO_GOOD_GAP:
                flags.append("TOO_GOOD_" + src.upper())
                if not leg.get("requoted_after_flag"):
                    v.append("V10_TOO_GOOD_REQUOTE")
    if leg.get("started"):
        v.append("V8_STARTED")
    if sport == "nhl" and not leg.get("goalies_confirmed"):
        v.append("V9_NHL_GOALIE")
    qts = leg.get("quote_ts_epoch")
    if now_ts is not None and qts is not None and now_ts - qts > QUOTE_MAX_AGE_S:
        v.append("V11_QUOTE_STALE")  # re-quote; use min(selection mid, placement mid)
    if leg.get("dup_exact_id"):
        v.append("V12_DUPLICATE")
    # display-only fields from this heading: never vetoes, never credit
    if leg.get("ats_bucket") in {"hot", "cold"}:
        flags.append("ATS_TREND_DISPLAY_ONLY")
    if is_tail_no(leg):
        flags.append("TAIL_NO_BOOST_SHADOW")
    out.update({"vetoes": v, "flags": flags, "admit": not v,
                "schema": "cla392.leg.v1", "shadow_only": True, "stake_usd": 0})
    return out


def caps_ok(chosen: list, c: dict, per_game: int = CAPS["per_game"]) -> bool:
    games = Counter(x["game"] for x in chosen)
    if games[c["game"]] >= per_game:
        return False
    ent = c.get("player")
    if ent and any(x.get("player") == ent for x in chosen):
        return False  # safer rung capped -> switch player, never a tighter rung
    if is_line(c):
        if sum(1 for x in chosen if x["game"] == c["game"] and is_line(x)) >= CAPS["lines_per_game"]:
            return False
        if any(series(x["ticker"]) == series(c["ticker"]) and x["game"] == c["game"] for x in chosen):
            return False  # never two rungs of the same line
    if is_tail_no(c) and sum(1 for x in chosen if is_tail_no(x)) >= CAPS["tail_no"]:
        return False
    return True


def build_rung(rows: list, M: int) -> dict:
    """Greedy by waste ascending (the exact greedy for max P(clean) at a target multiple)."""
    pool = sorted((r for r in rows if r["admit"]),
                  key=lambda r: (r["w"], -r["p_card"], r.get("leg_id", "")))
    chosen, lnm = [], 0.0
    for c in pool:
        if lnm >= math.log(M):
            break
        if caps_ok(chosen, c):
            chosen.append(c)
            lnm += math.log(1 / c["ask"])
    status = "OK"
    if lnm < math.log(M):
        status = "CAPACITY_FAIL"
    wbar = sum(c["w"] for c in chosen) / len(chosen) if chosen else None
    if status == "OK" and wbar is not None and wbar > WBAR_MAX.get(M, 0.10):
        status = "WASTE_FAIL"
    lpc = sum(math.log(c["p_card"]) for c in chosen)
    return {"schema": "cla392.ticket.v1", "shadow_only": True, "rung": M, "status": status,
            "n_legs": len(chosen), "fair_multiple": round(math.exp(lnm), 2),
            "w_bar": round(wbar, 4) if wbar is not None else None,
            "p_clean_mid": round(math.exp(lpc), 6),
            "exp_misses_mid": round(sum(1 - c["p_card"] for c in chosen), 3),
            "value_per_usd_mid": round(math.exp(lnm + lpc), 4),
            "protected_picks": True, "stake_usd": 0,
            "legs": [c.get("leg_id") for c in chosen]}


def dabble16(rows: list) -> dict:
    """Exactly 16 legs or SHORT_SLATE. Rank by calibrated probability (fixed count)."""
    pool = sorted((r for r in rows if r.get("sport") in CORE6 and r.get("p_dabble") is not None),
                  key=lambda r: (-r["p_dabble"], r.get("leg_id", "")))
    for cap in (1, 2, 3):
        slip = []
        for c in pool:
            if len(slip) == 16:
                break
            if caps_ok(slip, c, per_game=cap):
                slip.append(c)
        if len(slip) == 16:
            p_all = math.prod(c["p_dabble"] for c in slip)
            return {"schema": "cla392.dabble16.v1", "status": "OK", "n": 16, "cap_used": cap,
                    "p_all16": round(p_all, 4), "stake_usd": 0,
                    "legs": [c.get("leg_id") for c in slip]}
    return {"schema": "cla392.dabble16.v1", "status": "SHORT_SLATE", "n": 0}


def main(argv: list) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, path = argv[1], argv[2]
    with open(path) as fh:
        legs = [json.loads(line) for line in fh if line.strip()]
    rows = [evaluate(x) for x in legs]
    if cmd == "audit":
        for r in rows:
            print(json.dumps(r, sort_keys=True))
    elif cmd == "rung":
        print(json.dumps(build_rung(rows, int(argv[3])), sort_keys=True))
    elif cmd == "dabble":
        print(json.dumps(dabble16(legs), sort_keys=True))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
