#!/usr/bin/env python3
"""CLA-470 shadow: book-state anchor, RFQ accept gate, class net-value lint.

RESEARCH / SHADOW ONLY. NOT EXECUTED (python3 was refused in the runner that wrote it).
It reads a pool file (list of legs, or {"legs": [...]}) and an optional quotes file,
and writes shadow rows. It never sends an RFQ, accepts a quote, places an order,
opens a database, or touches the network.

Port of the jq logic in CLA-470_scripts/README.md (stages T2, p8, p9, p12, p13).

Usage (paper only):
  python3 cla470_pricing_exec_shadow.py --pool POOL.json [--quotes QUOTES.json] --out shadow_cla470.jsonl
QUOTES.json: [{"tag": str, "legs": [{"ticker":..,"side":..}], "quote_multiple": float}, ...]
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any, Iterable, Mapping, Optional

TICK = 0.0001
EMPTY_BID = 0.30
WIDE = 0.045
MIN_FAIR_TICKS = 5.0
MIN_EFF = 0.35

# Maker markup model, fit on 179 December tickets with fair ticks >= 5 (report section 3.1).
MAKER_CONST = 0.4011
MAKER_BETA = {
    "prot_lt96": 0.0265, "prot_ge96": 0.0132, "std_yes": 0.0040, "ceiling_no": 0.0106,
    "tail_total_no": 0.0349, "alt_spread_no": 0.0149, "total_floor_yes": 0.0196,
    "game_line": -0.0624,
}
# Realized ln(hit / anchor), December 3-26, NCAAB excluded (report section 7.1).
# Refit from trailing data before any use; these are the in-sample values.
CLASS_LN_HIT_OVER_ANCHOR = {
    "tail_total_no": 0.0816, "prot_ge96": 0.0495, "game_line": 0.0202, "ceiling_no": 0.0176,
    "total_floor_yes": -0.0063, "std_yes": -0.0129, "alt_spread_no": -0.0508, "prot_lt96": -0.0470,
}

GAME_TOTAL_PREFIXES = ("KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL")


def _f(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def side_quotes(leg: Mapping[str, Any]) -> tuple[Optional[float], Optional[float]]:
    """Side ask and side bid under the field names the ledgers and pools use."""
    side = str(leg.get("side") or "yes").lower()
    a = _f(leg.get("side_ask"))
    if a is None:
        a = _f(leg.get("ask"))
    if a is None:
        a = _f(leg.get("yes_ask") if side == "yes" else leg.get("no_ask"))
    b = _f(leg.get("side_bid"))
    if b is None:
        b = _f(leg.get("bid"))
    if b is None:
        b = _f(leg.get("yes_bid") if side == "yes" else leg.get("no_bid"))
    return a, b


def book_state(a: Optional[float], b: Optional[float]) -> Optional[str]:
    if a is None:
        return None
    if b is None or b < EMPTY_BID:
        return "empty"
    return "wide" if (a - b) >= WIDE - 1e-9 else "tight"


def p_anchor(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """Mid if bid >= 30c, else the ask. None if unpriced."""
    if a is None:
        return None
    if b is None or b < EMPTY_BID:
        return a
    return (a + b) / 2.0


def p_mid_naive(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b <= 0:
        return None
    return (a + b) / 2.0


def p_prop(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b <= 0:
        return None
    return a / (a + 1.0 - b)


def p_power(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b <= 0 or not (0 < a < 1) or not (0 < 1 - b < 1):
        return None
    q = 1.0 - b
    lo, hi = 0.01, 6.0
    for _ in range(40):
        k = (lo + hi) / 2.0
        if a ** k + q ** k > 1.0:
            lo = k
        else:
            hi = k
    return a ** ((lo + hi) / 2.0)


def p_anchor_wideprop(a: Optional[float], b: Optional[float]) -> Optional[float]:
    st = book_state(a, b)
    if st == "wide":
        return p_prop(a, b)
    return p_anchor(a, b)


def class_group(leg: Mapping[str, Any], a: Optional[float]) -> str:
    """Map a leg to the report's class groups. Uses `cls` when present; otherwise infers."""
    cls = str(leg.get("cls") or "")
    t = str(leg.get("ticker") or "").upper()
    series = t.split("-")[0]
    side = str(leg.get("side") or "yes").lower()
    if not cls:
        if side == "yes" and series.endswith("PROT"):
            cls = "PROT_FLOOR_YES"
        elif side == "no" and series.startswith(GAME_TOTAL_PREFIXES):
            cls = "TAIL_TOTAL_NO"
        elif side == "no" and "SPREAD" in series:
            cls = "ALT_SPREAD_NO"
        elif side == "yes" and series.startswith(GAME_TOTAL_PREFIXES):
            cls = "TOTAL_FLOOR_YES"
        elif "GAME" in series or "SPREAD" in series:
            cls = "GAME_LINE"
        elif side == "no":
            cls = "PROP_CEILING_NO"
        else:
            cls = "STD_PROP_YES"
    if cls == "TAIL_TOTAL_NO":
        return "tail_total_no"
    if cls == "ALT_SPREAD_NO":
        return "alt_spread_no"
    if cls == "TOTAL_FLOOR_YES":
        return "total_floor_yes"
    if cls == "PROT_FLOOR_YES":
        return "prot_lt96" if (a is not None and a < 0.96 - 1e-9) else "prot_ge96"
    if cls == "STD_PROP_YES":
        return "std_yes"
    if cls == "PROP_CEILING_NO":
        return "ceiling_no"
    return "game_line"


def net_class(group: str, ln_hit_over_anchor: Mapping[str, float] = CLASS_LN_HIT_OVER_ANCHOR,
              beta: Mapping[str, float] = MAKER_BETA) -> Optional[float]:
    if group not in ln_hit_over_anchor:
        return None
    return ln_hit_over_anchor[group] - beta.get(group, 0.0)


def leg_row(leg: Mapping[str, Any], slate: str, tag: str) -> dict:
    a, b = side_quotes(leg)
    st = book_state(a, b)
    grp = class_group(leg, a)
    t = str(leg.get("ticker") or "")
    side = str(leg.get("side") or "yes").lower()
    flags = []
    naive = p_mid_naive(a, b)
    if st == "empty" and naive is not None:
        flags.append("EMPTY_BOOK_MID_TRAP")
    if grp == "std_yes" and st == "wide":
        flags.append("WIDE_STD_YES")
    if grp == "prot_lt96":
        flags.append("PROT_LT96")
    nc = net_class(grp)
    if nc is not None and nc <= 0:
        flags.append("NEG_NET_CLASS")
    if grp == "tail_total_no" and a is not None and a >= 0.85 and st == "empty":
        flags.append("SPREAD_RULE_DROP_TAIL_NO")
    return {
        "row": "leg", "slate": slate, "tag": tag, "ticker": t, "side": side,
        "sport": leg.get("sport"), "cls": grp, "ask": a, "bid": b,
        "width_c": (round((a - b) * 100) if (a is not None and b is not None) else None),
        "book_state": st, "p_mid_naive": naive, "p_anchor": p_anchor(a, b),
        "p_anchor_wideprop": p_anchor_wideprop(a, b), "p_prop": p_prop(a, b),
        "p_power": p_power(a, b), "p_engine": _f(leg.get("p_engine")),
        "net_class": nc, "flags": flags, "result": None,
    }


def ticket_row(legs: Iterable[Mapping[str, Any]], slate: str, tag: str,
               quote_multiple: Optional[float] = None, decision_live: str = "") -> dict:
    rows = [leg_row(l, slate, tag) for l in legs]
    anchors = [r["p_anchor"] for r in rows]
    if not rows or any(p is None or p <= 0 for p in anchors):
        fair = None
    else:
        fair = math.exp(sum(math.log(p) for p in anchors))
    fair_ticks = fair / TICK if fair is not None else None
    pred_markup = MAKER_CONST + sum(MAKER_BETA.get(r["cls"], 0.0) for r in rows)
    nets = [r["net_class"] for r in rows]
    value_net = (math.exp(-MAKER_CONST + sum(n for n in nets if n is not None))
                 if rows and all(n is not None for n in nets) else None)
    eff = None
    markup = None
    if fair is not None and quote_multiple and quote_multiple > 0:
        qp = 1.0 / quote_multiple
        eff = fair / qp
        markup = math.log(qp) - math.log(fair)
    g1 = fair_ticks is not None and fair_ticks >= MIN_FAIR_TICKS
    g2 = eff is None or eff >= MIN_EFF          # no quote yet: E2 cannot fail
    if fair is None:
        shadow = "SKIP_UNPRICED"
    elif not g1:
        shadow = "SKIP_TICK_FLOOR"
    elif not g2:
        shadow = "SKIP_LOW_EFF"
    else:
        shadow = "ACCEPT"
    return {
        "row": "ticket", "slate": slate, "tag": tag, "n_legs": len(rows),
        "fair_anchor": fair, "fair_ticks": fair_ticks, "quote_multiple": quote_multiple,
        "eff_anchor": eff, "maker_markup_log": markup, "pred_markup_log": pred_markup,
        "ticket_value_net": value_net, "gate_E1": g1, "gate_E2": g2,
        "decision_live": decision_live, "decision_shadow": shadow, "clean": None,
        "legs": rows,
    }


def _load_legs(path: str) -> list:
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("legs", [])
    out = []
    for x in data:
        if isinstance(x, str):
            out.append({"ticker": x, "side": "yes"})
        elif isinstance(x, Mapping):
            out.append(dict(x))
    return out


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pool", required=True)
    ap.add_argument("--quotes")
    ap.add_argument("--slate", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    legs = _load_legs(args.pool)
    with open(args.out, "w") as fh:
        for l in legs:
            fh.write(json.dumps(leg_row(l, args.slate, "pool")) + "\n")
        if args.quotes:
            with open(args.quotes) as qf:
                quotes = json.load(qf)
            by_key = {(str(l.get("ticker")).upper(), str(l.get("side") or "yes").lower()): l for l in legs}
            for q in quotes:
                tl = [by_key.get((str(x.get("ticker")).upper(), str(x.get("side") or "yes").lower()), x)
                      for x in q.get("legs", [])]
                tr = ticket_row(tl, args.slate, str(q.get("tag") or ""), _f(q.get("quote_multiple")))
                fh.write(json.dumps(tr) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
