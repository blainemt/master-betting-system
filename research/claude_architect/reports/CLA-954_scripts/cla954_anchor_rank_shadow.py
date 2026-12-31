"""CLA-954 shadow layer: anchor-vs-mid flag and ordering comparison.

Schema: cla954.anchor_rank_shadow.v1

UNEXECUTED. Written on 2026-12-30 in a runner that refuses python3. The jq
programs in README.md produced every number in the report; this file is the
port of report section 9 and must be checked against those outputs before use.

Research only. Reads one pool JSON (a dict with "generated_pt" and "legs").
Writes nothing unless the caller asks. Places no orders, opens no database,
makes no network call, and imports nothing from the live path.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime
from typing import Any, Iterable, Mapping, Optional

SCHEMA = "cla954.anchor_rank_shadow.v1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
MAX_WIDTH_C = 8          # placer --max-spread 0.08
MAX_ASK = 0.99
FLOOR = 0.90
START_LAG_S = 3 * 3600   # stored start can run up to 3 h late (CLA-303)

# Frozen stack weights (report 4.5). Logged for sealed test T3 only.
STACK_NAMES = ["intercept", "xdev", "xw10", "xst10", "xage", "xmod", "xside", "xdr10"]
STACK_COEF = [-0.00849, -0.02403, -0.02795, -0.50489, 0.08201, -0.01623, -0.00205, -0.08279]


def logodds(p: float) -> float:
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def power_devig(ask: float, bid: float) -> float:
    """ask^k with k solving ask^k + (1-bid)^k = 1; ask when the book has no overround."""
    q2 = 1.0 - bid
    if ask + q2 <= 1.0000001:
        return ask
    lo, hi = 1.0, 8.0
    for _ in range(40):
        k = (lo + hi) / 2.0
        if ask ** k + q2 ** k > 1.0:
            lo = k
        else:
            hi = k
    return ask ** ((lo + hi) / 2.0)


def entity(ticker: str) -> str:
    parts = ticker.split("-")
    third = re.sub(r"[0-9]", "", parts[2]) if len(parts) > 2 else ""
    return "|".join([parts[0], parts[1] if len(parts) > 1 else "", third])


def _epoch(ts: Optional[str]) -> Optional[float]:
    if not ts:
        return None
    return datetime.fromisoformat(ts).timestamp()


def stack_p(p_mid: float, ask: float, bid: float, mid_60m_ago: Optional[float],
            quote_age_min: float, cal_p: Optional[float], side: str, class_drift: float) -> float:
    """Frozen covered stack. Rejected as a probability source; sealed test T3 only."""
    xdev = logodds(power_devig(ask, bid)) - logodds(p_mid)
    xw10 = (ask - bid) * 10.0
    xst = 0.0 if mid_60m_ago is None else max(-0.1, min(0.1, p_mid - mid_60m_ago))
    xage = math.log(1.0 + max(0.0, quote_age_min)) / 5.0
    if cal_p is None:
        xmod = 0.0
    else:
        xmod = max(-2.0, min(2.0, logodds(max(0.02, min(0.98, cal_p))) - logodds(p_mid)))
    x = [1.0, xdev, xw10, xst * 10.0, xage, xmod, 1.0 if side == "no" else 0.0, class_drift * 10.0]
    return sigmoid(logodds(p_mid) + sum(b * v for b, v in zip(STACK_COEF, x)))


def leg_row(leg: Mapping[str, Any], build_pt: str) -> Optional[dict]:
    sport = (leg.get("sport") or "").upper()
    if sport not in CORE_SPORTS:
        return None
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    p_mid = (ask + bid) / 2.0 if (ask is not None and bid is not None and bid > 0) else None
    width_c = round(100 * (ask - bid)) if p_mid is not None else None
    sharp = leg.get("sharp_p")
    gap = (sharp - p_mid) if (sharp is not None and p_mid is not None) else None
    flag = "OK"
    if gap is not None:
        if sharp >= FLOOR and p_mid < FLOOR and width_c <= MAX_WIDTH_C:
            flag = "OVER"
        elif p_mid >= FLOOR and sharp < FLOOR:
            flag = "UNDER"
    drag = None
    if p_mid is not None and ask is not None and 0 < ask < 1:
        drag = math.log(p_mid) / math.log(ask)
    b_ep, s_ep = _epoch(build_pt), _epoch(leg.get("start_utc"))
    strict = bool(leg.get("phase") == "pregame" and b_ep is not None and s_ep is not None
                  and b_ep + START_LAG_S < s_ep)
    return {
        "schema": SCHEMA, "build_pt": build_pt, "ticker": leg.get("ticker"), "side": leg.get("side"),
        "sport": sport, "kind": leg.get("kind"), "is_prot": bool(leg.get("protected")),
        "entity": entity(leg.get("ticker") or ""), "ask": ask, "bid": bid, "width_c": width_c,
        "p_mid": p_mid, "sharp_p": sharp, "sharp_source": leg.get("sharp_source"),
        "sharp_books": leg.get("sharp_books"), "model_p": leg.get("model_p"),
        "best_p": leg.get("best_p"), "rank_p": leg.get("rank_p"), "anchor_gap": gap,
        "anchor_flag": flag, "drag": drag, "p_stack_v1": None, "strict_pregame": strict,
        "result": None, "graded_at_utc": None,
    }


def eligible(rows: Iterable[dict]) -> list:
    return [r for r in rows if r["strict_pregame"] and r["p_mid"] is not None and r["p_mid"] >= FLOOR
            and r["width_c"] <= MAX_WIDTH_C and r["ask"] <= MAX_ASK and r["rank_p"] is not None]


ORDERINGS = {
    "rank_p": lambda r: -r["rank_p"],
    "ask": lambda r: -r["ask"],
    "mid": lambda r: -r["p_mid"],
    "drag": lambda r: r["drag"],
}


def fill_ticket(rows: list, ordering: str, target: float) -> dict:
    """One leg per entity, in the given order, until product(ask) <= 1/target."""
    goal = -math.log(target)
    la = lm = 0.0
    seen, legs = set(), []
    for r in sorted(rows, key=ORDERINGS[ordering]):
        if la <= goal:
            break
        if r["entity"] in seen:
            continue
        seen.add(r["entity"])
        legs.append(r["ticker"] + ":" + r["side"])
        la += math.log(r["ask"])
        lm += math.log(r["p_mid"])
    n = len(legs)
    return {
        "schema": SCHEMA, "ordering": ordering, "target": target, "reached": la <= goal, "n_legs": n,
        "prod_ask": math.exp(la), "prod_mid": math.exp(lm),
        "mean_drag": (lm / la) if la < 0 else None,
        "mean_mid": math.exp(lm / n) if n else None, "legs": legs, "all_hit": None,
    }


def shadow_build(pool: Mapping[str, Any], targets: Iterable[float] = (4.0, 10.0)) -> dict:
    build_pt = pool.get("generated_pt")
    rows = [r for r in (leg_row(l, build_pt) for l in pool.get("legs", [])) if r is not None]
    el = eligible(rows)
    tickets = []
    for t in targets:
        for name in ORDERINGS:
            row = fill_ticket(el, name, t)
            row["build_pt"] = build_pt
            tickets.append(row)
    return {"legs": rows, "tickets": tickets}


def selftest() -> None:
    assert abs(power_devig(0.95, 0.93) - 0.94544) < 0.0001  # jq value 0.9454435, k = 1.09373
    assert entity("KXNBASPREAD-26DEC27WASCLE-CLE39") == "KXNBASPREAD|26DEC27WASCLE|CLE"
    leg = {"sport": "NHL", "ticker": "KXNHLSPREAD-26DEC28AAABBB-AAA2", "side": "no", "kind": "spread",
           "side_ask": 0.89, "side_bid": 0.87, "sharp_p": 0.92, "rank_p": 0.905, "phase": "pregame",
           "start_utc": "2026-12-29T03:00:00+00:00"}
    r = leg_row(leg, "2026-12-28T08:00:00-08:00")
    assert r["anchor_flag"] == "OVER" and r["strict_pregame"] and abs(r["p_mid"] - 0.88) < 1e-9
    assert abs(r["drag"] - math.log(0.88) / math.log(0.89)) < 1e-12


if __name__ == "__main__":
    selftest()
    print(json.dumps({"schema": SCHEMA, "selftest": "ok"}))
