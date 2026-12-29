"""CLA-709 linked-live gate v2: research prototype (shadow only).

Python port of lib709.jq. The jq version was executed in the parallel runner: 18/18 unit
fixtures pass and the Dec 3-26 replay reproduces the analysis counts. This Python file
was NOT executed there, because python3 needs approval in that runner. Run
test_cla709_gate.py before trusting it.

Standard library only. It never places orders, never sends or accepts RFQs, never opens
SQLite, and never reads credentials or environment variables.

Consumers (all read-only):
  * parlay builder   -> use legs with parlay_eligible true; probability = p_leg (the clean last mid)
  * Dabble 16 builder -> dabble16() below; exactly 16 legs or no slip
  * pre-bet audit     -> audit_verdict per leg, ticket_audit() per ticket, written before the order
  * post-mortem       -> ticket_audit() again with settled y, plus the CLV alarm

Replay (research only):
    python3 cla709_gate.py --panel panel709.jsonl --floor 0.90 --out shadow_py.jsonl
Expected on the Dec 3-26 panel (screen ask >= 0.90): 5,620 rows; PASS 2,665,
BLOCK_RULE 1,874 (NCAAB 1,196, UNPROT_YES_PROP 678), DROP_FLOOR_ON_MID 1,031,
DROP_BOOK 44, BLOCK_INPLAY 6; audit HOLD 47; PASS hit 93.4 vs p_leg 93.4.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla709.linked_live_gate.v2"
SCOPE = ("nba", "nfl", "nhl", "ncaaf", "mlb")        # NCAAB is research only on live tickets
BLOCK_CLASSES = ("NCAAB_RESEARCH_ONLY", "UNPROT_YES_PROP", "PROT_YES_SUB96",
                 "PROT_RULE_TEXT_MISSING", "OUT_OF_SCOPE")

MAX_WIDTH = 0.05          # clean book: ask - bid <= 5c after rounding to 4 dp (float trap)
MIN_BID = 0.30            # one-sided book trap (CLA-637)
PROT_YES_MIN_MID = 0.96   # *PROT YES legs need a 96c+ mid (CLA-276/296/696)
DEFAULT_FLOOR = 0.90      # Blaine's probability floor; always pass his number
ALERT_GAP = 0.10          # raw model vs mid; HOLD only, never a boost or discount
REPRICE_CLV = -0.03       # last mid at least 3c under the screen ask
MAX_QUOTE_AGE_MIN = 10    # re-fetch the orderbook if older
SHARP_MAX_AGE_MIN = 30    # book last_update older than this -> SHARP_NOT_EVALUATED
DABBLE_LEGS = 16
DABBLE_MAX_PER_GAME = 2


def r4(x: float) -> float:
    return round(x * 10000) / 10000


def clean(ask: Optional[float], bid: Optional[float]) -> bool:
    return ask is not None and bid is not None and r4(ask - bid) <= MAX_WIDTH and bid >= MIN_BID


def series_of(ticker: str) -> str:
    return ticker.split("-")[0]


def rule_class(leg: dict, mid: Optional[float]) -> str:
    """Standing-rule class. *PROT is read from the SERIES suffix only: a substring test on the
    full ticker misreads NHL players named Protas (KXNHLPTS-...-WSHAPROTAS21-2) as protected."""
    sport = leg.get("sport")
    prop = str(leg.get("market") or "").startswith("player_")
    yes = leg.get("side") == "yes"
    if sport == "ncaab":
        return "NCAAB_RESEARCH_ONLY"
    if sport not in SCOPE:
        return "OUT_OF_SCOPE"
    if prop and yes and not series_of(leg["ticker"]).endswith("PROT"):
        return "UNPROT_YES_PROP"
    if prop and yes and leg.get("rules_secondary_protected") is False:
        return "PROT_RULE_TEXT_MISSING"
    if prop and yes and (mid is None or mid < PROT_YES_MIN_MID):
        return "PROT_YES_SUB96"
    if prop and yes:
        return "PROT_YES_96"
    if prop:
        return "PLAYER_NO_CEILING"
    return "GAME_LINE"


def gate709(leg: dict) -> dict:
    """One gate_input.v1 record -> one shadow row. Same precedence as lib709.jq."""
    floor = leg.get("floor") if leg.get("floor") is not None else DEFAULT_FLOOR
    ok = clean(leg.get("ask_last"), leg.get("bid_last"))
    mid = r4((leg["ask_last"] + leg["bid_last"]) / 2) if ok else None
    cls = rule_class(leg, mid)
    now, tip = leg.get("now_ts"), leg.get("tip_ts")
    live = tip is None or now is None or now >= tip            # unknown clock fails closed
    clv = None if mid is None or leg.get("ask_screen") is None else r4(mid - leg["ask_screen"])
    mp = leg.get("model_p_raw")
    gap = None if mp is None or mid is None else r4(mp - mid)
    ns = leg.get("news_state") or "NOT_EVALUATED"
    qa = leg.get("quote_age_min")
    stale = (999 if qa is None else qa) > MAX_QUOTE_AGE_MIN
    flags: List[str] = []
    if stale:
        flags.append("REQUOTE_STALE_QUOTE")
    if clv is not None and clv <= REPRICE_CLV:
        flags.append("REPRICED")
    if gap is not None and abs(gap) >= ALERT_GAP:
        flags.append("ALERT_HOLD")
    if ns == "FRESH60":
        flags.append("NEWS_FRESH60_REQUOTED")
    elif ns == "BETWEEN_SAME":
        flags.append("NEWS_SAME_TEAM_SHADOW")
    elif ns == "NOT_EVALUATED":
        flags.append("NEWS_NOT_EVALUATED")
    sa = leg.get("sharp_age_min")
    if sa is None or sa > SHARP_MAX_AGE_MIN:
        flags.append("SHARP_NOT_EVALUATED")
    if (leg.get("mid_moves_10m") or 0) >= 2:
        flags.append("HOLD_TWO_MOVES_10MIN")
    if cls == "PLAYER_NO_CEILING":
        flags.append("CEILING_SAFEST_RUNG_CHECK")
    elif cls == "GAME_LINE":
        flags.append("BOOSTER_INDEPENDENCE_CHECK")
    if live:
        act = "BLOCK_INPLAY"
    elif stale:
        act = "REQUOTE"
    elif not ok:
        act = "DROP_BOOK"
    elif mid < floor:
        act = "DROP_FLOOR_ON_MID"
    elif cls in BLOCK_CLASSES:
        act = "BLOCK_RULE"
    else:
        act = "PASS"
    hold = act == "PASS" and ("ALERT_HOLD" in flags or "HOLD_TWO_MOVES_10MIN" in flags)
    if act == "PASS":
        verdict = "HOLD" if hold else "PASS"
    elif act == "REQUOTE":
        verdict = "REQUOTE"
    else:
        verdict = "BLOCK"
    return {
        "schema": SCHEMA, "id": leg.get("id"), "ticker": leg["ticker"], "side": leg.get("side"),
        "sport": leg.get("sport"), "market": leg.get("market"), "rule_class": cls, "floor": floor,
        "ask_screen": leg.get("ask_screen"), "ask_last": leg.get("ask_last"),
        "bid_last": leg.get("bid_last"), "mid_last": mid,
        "p_leg": mid if act == "PASS" else None,
        "clv_c": None if clv is None else r4(clv * 100), "model_gap": gap, "news_state": ns,
        "in_play": live, "flags": flags, "action": act, "parlay_eligible": act == "PASS",
        "dabble_eligible": (not live and not stale and ok and mid is not None and mid >= floor
                            and leg.get("sport") in SCOPE),
        "audit_verdict": verdict,
    }


def player_key(ticker: str) -> str:
    """Game + player segment, so different rungs or stats of one player count once."""
    parts = ticker.split("-")
    return "-".join(parts[1:3])


def dabble16(rows: Iterable[dict], game_of=lambda r: r.get("game")) -> Optional[List[dict]]:
    """Top 16 dabble_eligible legs by p_leg (mid), one per player, at most 2 per game.
    Returns None unless exactly 16 legs are found: a Dabble slip is always exactly 16 legs."""
    cand = sorted((r for r in rows if r.get("dabble_eligible")), key=lambda r: -r["mid_last"])
    picked, players, games = [], set(), Counter()
    for r in cand:
        pk, g = player_key(r["ticker"]), game_of(r)
        if pk in players or games[g] >= DABBLE_MAX_PER_GAME:
            continue
        picked.append(r)
        players.add(pk)
        games[g] += 1
        if len(picked) == DABBLE_LEGS:
            return picked
    return None


def ticket_audit(legs: List[dict], fill_asks: Optional[List[float]] = None) -> dict:
    """Ticket-level pre-bet / post-mortem row. p_ticket_mid = product of leg mids, which
    tracked realised ticket survival on Dec 3-26 placed tickets (z 0.01 on alarm tickets,
    while the product of fill asks overstated it, z -1.73). Assumes independent legs."""
    asks = fill_asks if fill_asks is not None else [l["ask_last"] for l in legs]
    mids = [l["mid_last"] for l in legs]
    p_ask = math.prod(asks)
    p_mid = math.prod(mids)
    clv = sum(m - a for m, a in zip(mids, asks)) / len(legs)
    inplay = sum(1 for l in legs if l.get("in_play"))
    return {
        "schema": "cla709.ticket_audit.v1", "n_legs": len(legs),
        "p_ticket_ask": p_ask, "p_ticket_mid": p_mid,
        "survival_leak_pct": None if p_ask == 0 else r4(100 * (1 - p_mid / p_ask)),
        "mean_clv_c": r4(100 * clv), "n_inplay": inplay,
        "clv_alarm": inplay > 0 or clv <= REPRICE_CLV,
        "n_blocked": sum(1 for l in legs if l.get("action") != "PASS"),
        "n_hold": sum(1 for l in legs if l.get("audit_verdict") == "HOLD"),
        "verdict": ("BLOCK" if any(l.get("action") != "PASS" for l in legs)
                    else "HOLD" if any(l.get("audit_verdict") == "HOLD" for l in legs) else "PASS"),
    }


def panel_to_input(r: dict, floor: float) -> dict:
    """panel709.jsonl row -> gate_input.v1 (replay: the last tracker quote is the submit quote)."""
    return {"id": r["leg"], "ticker": r["leg"].split(":")[0], "side": r["side"],
            "sport": r["sport"], "market": r["market"], "ask_screen": r["ask_screen"],
            "bid_screen": r["bid_screen"], "ask_last": r["ask_last"], "bid_last": r["bid_last"],
            "quote_age_min": 0, "now_ts": r["t_last"], "tip_ts": r["tip_ts"],
            "model_p_raw": r.get("model_p_last"), "news_state": r.get("news_state"),
            "sharp_age_min": None, "mid_moves_10m": None, "floor": floor,
            "rules_secondary_protected": None}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--floor", type=float, default=DEFAULT_FLOOR)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    with open(a.panel) as f:
        for line in f:
            r = json.loads(line)
            if r["ask_screen"] < a.floor:
                continue
            o = gate709(panel_to_input(r, a.floor))
            o.update({"game": r["game"], "date": r["date"], "y": r["y"]})
            rows.append(o)
    with open(a.out, "w") as f:
        for o in rows:
            f.write(json.dumps(o) + "\n")
    passed = [o for o in rows if o["action"] == "PASS"]
    print(len(rows), dict(Counter(o["action"] for o in rows)))
    if passed:
        print("PASS hit %.3f p_leg %.3f" % (sum(o["y"] for o in passed) / len(passed),
                                             sum(o["p_leg"] for o in passed) / len(passed)))


if __name__ == "__main__":
    main()
