"""CLA-668 shadow gate and CLV audit (research prototype, NOT executed in the parallel runner).

Port of the inline jq stage T8 in README.md, plus the leg-level and ticket-level CLV
audit described in the report. Pure functions, standard library only. It never places
orders, never sends RFQs, never opens SQLite, and never reads credentials.

Usage (research only, on the saved panel):
    python3 cla668_linked_live_gate.py \
        --legs ../CLA-645_scripts/e645.jsonl \
        --news ../CLA-653_scripts/n653.jsonl \
        --out shadow_cla668_py.jsonl

Expected parity with the jq stage on the Dec 3-26 panel: 5,620 rows; actions
PASS 3,843, DROP_FLOOR_ON_MID 1,031, PASS_REPRICED 301, PASS_REQUOTED_NEWS 221,
PASS_ALERT_HOLD 174, DROP_BOOK 44, BLOCK_INPLAY 6.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla668.linked_live_gate.v1"

# Thresholds. None is fitted on outcomes; all come from sibling briefs (see report section 6).
MAX_WIDTH = 0.0501          # clean book: ask - bid at most 5c
MIN_BID = 0.30              # one-sided book trap (CLA-637)
SCREEN_ASK_MIN = 0.90       # screen universe
SCREEN_ASK_MAX = 0.99
FLOOR = 0.90                # Blaine's probability floor, applied to the last MID (CLA-652)
ALERT_GAP = 0.10            # raw model vs mid, "too good to be true" (buildwithallen, picks-chat)
NEWS_FRESH_MIN = 60         # same-team Out event within 60 min before the last quote
CLV_REPRICE = -0.0299       # last mid at least 3c under the screen ask
SUBMIT_MAX_QUOTE_AGE_MIN = 10   # live use only: Kalshi edge life about 10 min (buildwithallen)
SHARP_MAX_AGE_MIN = 30          # live use only: book anchor older than this = NOT_EVALUATED


def clean(ask: Optional[float], bid: Optional[float]) -> bool:
    return ask is not None and bid is not None and (ask - bid) <= MAX_WIDTH and bid >= MIN_BID


def news_state(nz: Optional[dict]) -> str:
    if nz is None:
        return "NA"
    age = nz.get("age")
    if age is not None and age <= NEWS_FRESH_MIN:
        return "FRESH60"
    if (nz.get("nws") or 0) > 0:
        return "BETWEEN_SAME"
    if (nz.get("nw") or 0) > 0:
        return "BETWEEN_OPP"
    return "QUIET"


def gate_leg(r: dict, nz: Optional[dict]) -> Optional[dict]:
    """One tracker leg -> one shadow row, or None if it is outside the screen universe."""
    a0, b0, a1, b1 = r.get("a0"), r.get("b0"), r.get("a1"), r.get("b1")
    if r.get("y") is None or None in (a0, b0, a1, b1):
        return None
    if not (SCREEN_ASK_MIN <= a0 <= SCREEN_ASK_MAX and (a0 - b0) <= MAX_WIDTH and b0 >= MIN_BID):
        return None
    m0 = (a0 + b0) / 2
    m1 = (a1 + b1) / 2
    ok1 = clean(a1, b1)
    ns = news_state(nz)
    mp1 = r.get("mp1")
    gap = None if mp1 is None else mp1 - m1
    clv = m1 - a0
    live = r["t1"] >= r["tip"]
    alert = gap is not None and abs(gap) >= ALERT_GAP
    # Same precedence as the jq if/elif chain.
    if live:
        act = "BLOCK_INPLAY"
    elif not ok1:
        act = "DROP_BOOK"
    elif m1 < FLOOR:
        act = "DROP_FLOOR_ON_MID"
    elif alert:
        act = "PASS_ALERT_HOLD"
    elif ns == "FRESH60":
        act = "PASS_REQUOTED_NEWS"
    elif clv <= CLV_REPRICE:
        act = "PASS_REPRICED"
    else:
        act = "PASS"
    return {
        "schema": SCHEMA, "leg": r["l"], "sport": r.get("s"), "market": r.get("mk"),
        "side": r["l"].split(":")[-1], "game": r.get("g"), "date": r.get("d"),
        "tip_ts": r["tip"], "t_screen": r["t0"], "t_last": r["t1"],
        "lead_last_min": round((r["tip"] - r["t1"]) / 60),
        "screen_to_last_min": round((r["t1"] - r["t0"]) / 60), "n_quotes": r.get("n"),
        "ask_screen": a0, "bid_screen": b0, "ask_last": a1, "bid_last": b1,
        "clean_last": ok1, "mid_screen": m0, "mid_last": m1,
        "clv_c": round(clv * 1000) / 10, "drift_c": round((m1 - m0) * 1000) / 10,
        "model_p_last": mp1, "model_gap": None if gap is None else round(gap * 1000) / 1000,
        "model_alert": alert, "news_state": ns, "in_play": live, "floor": FLOOR,
        "p_leg": m1, "action": act, "y": r["y"],
    }


def submit_time_checks(quote_age_min: float, sharp_age_min: Optional[float],
                       mid_moves_last_10min: int, in_play: bool) -> List[str]:
    """Live-use flags the replay cannot test (tracker cadence 91-137 min). Shadow only."""
    flags = []
    if in_play:
        flags.append("BLOCK_INPLAY")
    if quote_age_min > SUBMIT_MAX_QUOTE_AGE_MIN:
        flags.append("REQUOTE_STALE_QUOTE")
    if sharp_age_min is None or sharp_age_min > SHARP_MAX_AGE_MIN:
        flags.append("SHARP_NOT_EVALUATED")     # never PASS on a missing or stale anchor
    if mid_moves_last_10min >= 2:
        flags.append("HOLD_TWO_MOVES_10MIN")
    return flags


def leg_clv_c(fill_ask: float, last_mid: float) -> float:
    """Post-mortem leg CLV in cents: last pre-tip mid minus the fill ask."""
    return round((last_mid - fill_ask) * 1000) / 10


def ticket_log_clv(legs: Iterable[dict]) -> float:
    """Sum over legs of ln(last_mid / fill_ask); exp() is the ticket's price ratio."""
    return sum(math.log(l["mid_last"] / l["a"]) for l in legs)


def summarize(rows: List[dict]) -> Dict[str, dict]:
    by = defaultdict(list)
    for r in rows:
        by[r["action"]].append(r)
    out = {}
    for k, v in sorted(by.items()):
        n = len(v)
        out[k] = {"n": n, "hit": sum(x["y"] for x in v) / n,
                  "ask_screen": sum(x["ask_screen"] for x in v) / n,
                  "p_leg": sum(x["p_leg"] for x in v) / n}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--news", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    news = {}
    with open(a.news) as f:
        for line in f:
            r = json.loads(line)
            news[r["l"]] = {"nws": r.get("nws"), "nw": r.get("nw"), "age": r.get("age_news_s")}
    rows = []
    with open(a.legs) as f:
        for line in f:
            row = gate_leg(json.loads(line), None)
            if row is None:
                continue
            row = gate_leg(json.loads(line), news.get(row["leg"]))
            rows.append(row)
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(len(rows), dict(Counter(r["action"] for r in rows)))
    print(json.dumps(summarize(rows), indent=1))


if __name__ == "__main__":
    main()
