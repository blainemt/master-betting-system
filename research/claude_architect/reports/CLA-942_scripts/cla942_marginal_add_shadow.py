"""CLA-942 shadow prototype: marginal effect of adding one leg (best quote), pass 4.

NOT EXECUTED. The runner refused python3, so this file was written by hand from
the jq programs in README.md. Run `python3 -I cla942_marginal_add_shadow.py`
on a machine where Python is allowed before trusting any value it prints.

Shadow only. It never blocks a leg, never raises a probability, never sends an
RFQ and never places an order. It reads plain dicts; it opens no file or database.
"""
from __future__ import annotations

import math
from typing import Iterable, Optional

SCHEMA_ADD = "cla942.marginal_add.v4"
SCHEMA_PAIR = "cla942.nested_pair.v1"
LN20 = math.log(20.0)
CREDIT_LOW = 1.00      # posted multiple below 20x (GB-145 rule holds)
CREDIT_HIGH = 0.60     # above 20x; nested pairs 0.52-0.60 by day, IQR 0.56-0.69
ADD_CUT, REVIEW_CUT = 0.02, 0.05


def u_ticket(asks: Iterable[float]) -> float:
    """-sum ln(ask): log of the posted multiple."""
    return -sum(math.log(a) for a in asks)


def credit_hat(u_t: float) -> float:
    return CREDIT_LOW if u_t < LN20 else CREDIT_HIGH


def p_hat(ask: float, bid: Optional[float]) -> float:
    """Lower of the mid and ask - 1c; ask - 1c when no bid is stored."""
    cap = ask - 0.01
    if bid is None or bid <= 0:
        return cap
    return min((ask + bid) / 2.0, cap)


def leg_class(ticker: str, side: str) -> str:
    series = ticker.split("-")[0]
    is_prot = series.endswith("PROT")          # series suffix, not a substring test
    is_game = any(k in series for k in ("TOTAL", "SPREAD", "GAME", "TEAMTOTAL"))
    if is_prot and side == "yes":
        return "PROT_YES"
    if is_game:
        return "TAIL_NO" if side == "no" else "GAME_YES"
    return "NO_CEIL" if side == "no" else "STD_YES"


def marginal_add_row(ticket_tag: str, ticket_asks: list, ticker: str, side: str,
                     ask: float, bid: Optional[float], stake: float,
                     fill_forecast: float, ts_utc: str,
                     dominated_by: Optional[str] = None) -> dict:
    u_t = u_ticket(ticket_asks)
    c = credit_hat(u_t)
    need = ask ** c
    p = p_hat(ask, bid)
    cost = 1.0 - p / need
    gain = ask ** (-c) - 1.0
    cls = leg_class(ticker, side)
    label = "ADD" if cost < ADD_CUT else ("REVIEW" if cost < REVIEW_CUT else "SKIP")
    return {
        "schema": SCHEMA_ADD, "ts_utc": ts_utc, "ticket_tag": ticket_tag,
        "u_ticket": u_t, "ticker": ticker, "side": side,
        "ask": ask, "bid": bid,
        "mid": None if bid is None or bid <= 0 else (ask + bid) / 2.0,
        "p_hat": p, "credit_hat": c, "need": need, "add_cost": cost,
        "gain_pct": gain, "gain_dollars": stake * fill_forecast * gain,
        "label": label, "class": cls,
        "prot_sub96": cls == "PROT_YES" and ask < 0.96,
        "dominated_by": dominated_by, "mode": "SHADOW",
    }


def nested_pairs(fills: list) -> list:
    """fills: dicts with tag, sd, tse (epoch s), stake, fill_multiple, live (count of
    in-play legs), legs = {"TICKER|side": ask}. Returns one row per strict-subset pair."""
    out = []
    ok = [f for f in fills if f["stake"] >= 0.2 and f.get("live", 0) == 0]
    for a in ok:
        for b in ok:
            if a is b or a["sd"] != b["sd"] or len(a["legs"]) >= len(b["legs"]):
                continue
            if abs(b["tse"] - a["tse"]) > 900:
                continue
            if not all(k in b["legs"] for k in a["legs"]):
                continue
            du = u_ticket(b["legs"].values()) - u_ticket(a["legs"].values())
            dlq = math.log(b["fill_multiple"] / a["fill_multiple"])
            out.append({
                "schema": SCHEMA_PAIR, "sd": a["sd"], "tag_a": a["tag"], "tag_b": b["tag"],
                "n_a": len(a["legs"]), "n_b": len(b["legs"]), "dt_s": b["tse"] - a["tse"],
                "fill_a": a["fill_multiple"], "fill_b": b["fill_multiple"],
                "du": du, "dlq": dlq,
                "credit_obs": dlq / du if du > 0 else None,
                "n_added": len(b["legs"]) - len(a["legs"]),
                "dominated": b["fill_multiple"] <= a["fill_multiple"],
            })
    return out


def _self_test() -> None:
    # Golden values checked with jq (README.md, section "Need table").
    assert abs(0.90 ** 0.60 - 0.93874) < 1e-4
    assert abs(0.95 ** 0.60 - 0.96969) < 1e-4
    row = marginal_add_row("T", [0.9] * 40, "KXNBAPTSPROT-26DEC28AAABBB-X1-10", "yes",
                           0.92, 0.90, 5.0, 266.0, "2026-12-30T14:00:00Z")
    assert row["credit_hat"] == CREDIT_HIGH and row["class"] == "PROT_YES"
    assert row["prot_sub96"] is True and row["label"] == "REVIEW"
    assert abs(row["need"] - 0.95120) < 1e-4
    short = marginal_add_row("S", [0.9] * 10, "KXNHLTOTAL-26DEC28AAABBB-9", "no",
                             0.95, 0.93, 5.0, 2.8, "2026-12-30T14:00:00Z")
    assert short["credit_hat"] == CREDIT_LOW and short["class"] == "TAIL_NO"
    a = {"tag": "A", "sd": "d", "tse": 0, "stake": 2.5, "fill_multiple": 94.5,
         "live": 0, "legs": {"x|yes": 0.9, "y|no": 0.92}}
    b = {"tag": "B", "sd": "d", "tse": 4, "stake": 2.5, "fill_multiple": 120.0,
         "live": 0, "legs": {"x|yes": 0.9, "y|no": 0.92, "z|no": 0.93}}
    pairs = nested_pairs([a, b])
    assert len(pairs) == 1 and pairs[0]["n_added"] == 1 and not pairs[0]["dominated"]
    print("cla942 self-test passed")


if __name__ == "__main__":
    _self_test()
