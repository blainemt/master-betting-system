#!/usr/bin/env python3
"""GB-218 cash-out decision (SHADOW). Default H9 frozen in PREREG_ADDENDUM_2.md.

Our live ticket probability x full payout (hold EV) vs the Kalshi sell value net of fees.
Kalshi's price is only the comparison, never the reason: our probability comes from in-game state.
"""
from __future__ import annotations

import math
from decimal import Decimal, ROUND_FLOOR

VALUE_MARGIN = 1.10
DEAD_LEG_P = 0.35
BIG_UPSIDE_X = 20.0
LOCK_P = 0.85
# PREREG_ADDENDUM_2: H9 shadow default.
NEAR_MAX_HARD = 0.90     # cash-out >= 90% of max payout -> cash out unless thesis veto
NEAR_MAX_SOFT = 0.90     # no separate lower band
THESIS_DEAD_P = 0.25     # single leg <= 25% plus a specific thesis reason
RULE_VERSION = "H9"
VETO_MARGIN = 0.05       # thesis veto: hold only when our live ticket p >= ratio + 5pp ("clearly higher")
NEAR_MAX_GRID = ((0.80, 0.85), (0.80, 0.875), (0.825, 0.85), (0.825, 0.875), (0.85, 0.90))


def legacy_dead(l: dict) -> bool:
    """Previous H6 dead-leg definition, kept only for comparison candidates."""
    return l.get("p") is not None and l["p"] <= DEAD_LEG_P and "thesis_dead" in (l.get("flags") or ["thesis_dead"])


def dead_thesis_reasons(l: dict) -> list[str]:
    """Concrete reasons from our in-game read that hurt this side of one player-prop leg."""
    if l.get("state") in ("won", "lost") or l.get("p") is None or float(l["p"]) > THESIS_DEAD_P:
        return []
    side = str(l.get("side") or "").lower()
    if side not in ("yes", "no"):
        return []
    if l.get("protected_dnp"):
        return ["player out"] if side == "yes" else []
    if l.get("fallback") or l.get("pregame"):
        return []
    th = str(l.get("thesis") or "")
    parts = th.split("; ")
    if len(parts) < 3 or not (parts[0].startswith("bench ") or parts[0].startswith("starter ")):
        return []
    notes = ", ".join(parts[2:-1]).lower()
    out = []
    if side == "yes":
        checks = [
            ("ejected/out", "player out"),
            ("fouled out", "player fouled out"),
            (" fouls", "foul trouble"),
            ("blowout, starters may sit", "blowout benching"),
            ("rotation tightening", "close-game rotation"),
            ("has not entered yet", "player has not entered"),
        ]
        for key, label in checks:
            if key in notes and label not in out:
                out.append(label)
    elif "blowout, bench may get run" in notes:
        out.append("blowout bench minutes hurt the under")
    return out


def net_proceeds(contracts: float, yes_bid: float) -> tuple[float, float, float]:
    """Same formula as scripts/cashout_combo.net_cashout_proceeds (CoS-093A, verified on Dec 25 fills)."""
    if not contracts or not yes_bid or contracts <= 0 or yes_bid <= 0:
        return 0.0, 0.0, 0.0
    c = Decimal(str(contracts))
    p = Decimal(str(yes_bid))
    gross = c * p
    fee = Decimal("0.07") * c * p * (Decimal("1") - p)
    net = (gross - fee).quantize(Decimal("0.0001"), rounding=ROUND_FLOOR)
    return float(gross), float(gross - net), float(net)


def decide(ticket: dict, legs: list[dict], sell: dict | None, near_band: tuple | None = None) -> dict:
    """ticket: name, ticker, stake, payout (contracts held x $1). legs: eval_leg outputs for ALL legs.
    sell: {bid, net, source} or None."""
    stake = float(ticket.get("stake") or 0)
    payout = float(ticket.get("payout") or ticket.get("contracts") or 0)
    lost = [l for l in legs if l.get("state") == "lost"]
    unsettled = [l for l in legs if l.get("state") not in ("won", "lost")]
    unknown = [l for l in unsettled if l.get("p") is None]
    if lost:
        tp = 0.0
    elif unknown:
        tp = None
    else:
        tp = 1.0
        for l in unsettled:
            tp *= float(l["p"])
    hold_ev = None if tp is None else tp * payout
    weakest = min(unsettled, key=lambda l: l["p"]) if unsettled and not unknown else None
    dead = [l for l in unsettled if l.get("p") is not None and l["p"] <= DEAD_LEG_P and "thesis_dead" in (l.get("flags") or ["thesis_dead"])]
    sell_net = None
    if sell and sell.get("net") is not None and sell.get("net") > 0:
        sell_net = float(sell["net"])
    reasons = []
    thesis_dead = [(l, dead_thesis_reasons(l)) for l in unsettled]
    thesis_dead = [(l, rs) for l, rs in thesis_dead if rs]
    decision = "HOLD"
    if lost:
        decision = "DEAD"
        reasons.append("a leg already lost")
    elif tp is None:
        decision = "NO_MODEL"
        reasons.append("some unsettled leg has no probability")
    elif sell_net is None:
        decision = "NO_SELL_VALUE"   # = hold; logged
        reasons.append("no cash-out bid available (combo book empty; a quote needs an RFQ) -> hold")
    else:
        soft, hard = near_band or (NEAR_MAX_SOFT, NEAR_MAX_HARD)
        ratio = sell_net / payout if payout > 0 else 0.0
        upside = payout - sell_net
        downside = (1.0 - tp) * sell_net
        veto = tp >= ratio + VETO_MARGIN
        near = {"ratio": round(ratio, 4), "soft": soft, "hard": hard, "remaining_upside": round(upside, 4),
                "downside_risk": round(downside, 4), "risk_check_agrees": downside > upside, "thesis_veto": veto}
        if ratio >= hard:
            if veto:
                reasons.append(f"near max payout zone ({ratio:.0%} of max) but thesis veto: our live ticket p {tp:.2f} is clearly above the cash-out ratio")
            else:
                decision = "CASH_OUT"
                reasons.append(f"near max payout: cash-out ${sell_net:.2f} is {ratio:.0%} of max ${payout:.2f} (>= {hard:.0%}); "
                               f"our live ticket p {tp:.2f}; remaining upside ${upside:.2f}, downside ${downside:.2f}")
        elif ratio >= soft:
            if veto:
                reasons.append(f"near max payout zone ({ratio:.0%} of max) but thesis veto: our live ticket p {tp:.2f} is clearly above the cash-out ratio")
            elif downside > upside:
                decision = "CASH_OUT"
                reasons.append(f"near max payout: cash-out ${sell_net:.2f} is {ratio:.0%} of max ${payout:.2f} ({soft:.0%}-{hard:.0%}) and our risk check agrees: "
                               f"downside ${downside:.2f} = our {(1-tp):.0%} chance of losing x cash-out > remaining upside ${upside:.2f}")
            else:
                reasons.append(f"near max payout zone ({ratio:.0%}) but our risk check says hold: downside ${downside:.2f} <= remaining upside ${upside:.2f}")
        r2 = bool(thesis_dead) and sell_net > stake
        if decision != "CASH_OUT" and r2 and not (near["ratio"] >= soft and veto):
            decision = "CASH_OUT"
            reasons.append("thesis says a single leg is likely dead (" + "; ".join(
                f"{l['thesis']} [{', '.join(rs)}]" for l, rs in thesis_dead[:2])
                + f") and cash-out USD {sell_net:.2f} locks a profit over stake USD {stake:.2f}")
        elif decision != "CASH_OUT" and not (near["ratio"] >= soft and veto):
            if thesis_dead and sell_net <= stake:
                reasons.append("a single leg is thesis-dead but the cash-out does not lock a profit -> hold")
            elif not reasons:
                reasons.append(f"hold: cash-out is {ratio:.0%} of max (< {hard:.0%}) and no single leg is thesis-dead at <= {THESIS_DEAD_P:.0%}; "
                               f"hold EV USD {hold_ev:.2f} vs sell USD {sell_net:.2f}")
    if lost:
        thesis = "leg lost: " + (lost[0].get("thesis") or lost[0].get("ticker") or "")
    else:
        thesis = weakest["thesis"] if weakest else "all legs decided"
    return {
        "decision": decision,
        "our_ticket_p": None if tp is None else round(tp, 4),
        "hold_ev": None if hold_ev is None else round(hold_ev, 4),
        "sell_net": sell_net,
        "sell_bid": (sell or {}).get("bid"),
        "sell_source": (sell or {}).get("source"),
        "stake": stake,
        "payout": payout,
        "reasons": reasons,
        "weakest_leg": weakest["ticker"] if weakest else None,
        "thesis": thesis,
        "rule_version": RULE_VERSION,
        "dead_legs": [l["ticker"] for l, _ in thesis_dead],
        "dead_leg_reasons": {l["ticker"]: rs for l, rs in thesis_dead},
        "legacy_dead_legs": [l["ticker"] for l in dead],
        "n_unsettled": len(unsettled),
        "near_max": locals().get("near"),
        "reason_code": ("near max payout" if any(r.startswith("near max payout:") for r in reasons) else
                        ("thesis" if decision == "CASH_OUT" else None)),
    }
