"""CoS-093C plug-in wrapping Model Researcher's CoS-093B trigger (cashout_trigger_rule.py).

Auto-discovered by interfaces.load_trigger_rule() at plugins/cos093b_trigger_rule.py.

Mapping onto evaluate_cashout(bankroll_usd, stake_usd, max_payout_usd, live_bid_usd, remaining_legs,
                             config=load_config(), p_rem_override=None, bid_is_net=False):
- bankroll_usd   : monitor --bankroll (liquid cash). Missing/<=0 -> HOLD (fail-closed).
- stake_usd      : ticket.stake_usd (all-in cost).
- max_payout_usd : contracts held (== $ payout for Kalshi combos, $1 per contract).
- live_bid_usd   : GROSS bid dollars = quote.gross_proceeds_usd, else bid_price * contracts.
                   bid_is_net=False so CoS-093B applies the CoS-093A fee formula exactly once.
                   If the quote's own net differs from CoS-093B's computed net by > $0.01 -> HOLD.
- remaining_legs : ticket.open_legs (compute.py export: ticker/series/game/side/state/live_p/title),
                   else raw remaining_legs / open_legs / legs; otherwise [] . Supplying these legs
                   activates CoS-093B's volatility and same-game correlation penalties.
- p_rem_override : ticket.hit_prob (latest.json hit_pct / 100), per CoS-093B REPORT.md section 5.

On CASH_OUT the decision carries min_proceeds_usd = ce_hold_usd (unrounded), which the monitor
passes to execute_cashout as min_proceeds_usd (handoff requirement).
"""
from __future__ import annotations

import importlib.util
import math
import os
import sys
from typing import Any, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
MONITOR_DIR = os.path.dirname(HERE)
if MONITOR_DIR not in sys.path:
    sys.path.insert(0, MONITOR_DIR)
ROOT = os.path.abspath(os.path.join(MONITOR_DIR, "..", "..", ".."))
RULE_DIR = os.path.join(ROOT, "research", "model_researcher", "cos093b_optimal_cashout_2026-12-25")
RULE_PATH = os.path.join(RULE_DIR, "cashout_trigger_rule.py")

from interfaces import CashoutQuote, TicketSnapshot, TriggerDecision  # noqa: E402

NET_MISMATCH_TOL_USD = 0.01


def _load_rule_module():
    spec = importlib.util.spec_from_file_location("cos093b_cashout_trigger_rule", RULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _pos_finite(x: Any) -> bool:
    try:
        return x is not None and not isinstance(x, bool) and math.isfinite(float(x)) and float(x) > 0
    except (TypeError, ValueError):
        return False


def _sanitize_leg_for_093b(leg: dict) -> dict:
    # Avoid false-positive substring matches in CoS-093B volatility check (e.g. "HR" in "Christian",
    # "STL" in St. Louis ticker) by preferring series over ticker/title when series is present.
    out = dict(leg)
    if out.get("series"):
        out.pop("title", None)
        out.pop("ticker", None)
    elif out.get("ticker"):
        out.pop("title", None)
    return out


def _remaining_legs(ticket: TicketSnapshot) -> list:
    # Preferred: compute.py's open_legs export, parsed onto TicketSnapshot.open_legs (may be empty).
    ol = getattr(ticket, "open_legs", None)
    if isinstance(ol, list):
        return [_sanitize_leg_for_093b(l) for l in ol if isinstance(l, dict) and str(l.get("state", "open")).lower() == "open"]
    raw = ticket.raw if isinstance(ticket.raw, dict) else {}
    for key in ("remaining_legs", "open_legs", "legs"):
        legs = raw.get(key)
        if isinstance(legs, list) and legs and all(isinstance(l, dict) for l in legs):
            if key == "legs":
                legs = [l for l in legs if str(l.get("state", "open")).lower() in ("open", "unknown", "")]
            return [_sanitize_leg_for_093b(l) for l in legs]
    return []


class CoS093BTriggerRule:
    is_stub = False
    name = "CoS-093B"

    def __init__(self, rule_module: Any = None, config: Optional[dict] = None):
        self.mod = rule_module or _load_rule_module()
        self.config = config if config is not None else self.mod.load_config()
        self.rule_name = str(self.config.get("rule_name", "CoS-093B"))

    def _hold(self, reason: str, **metrics: Any) -> TriggerDecision:
        return TriggerDecision(False, reason, rule_name=self.rule_name, metrics=metrics)

    def evaluate(self, ticket: TicketSnapshot, quote: CashoutQuote,
                 bankroll_usd: Optional[float]) -> TriggerDecision:
        try:
            return self._evaluate(ticket, quote, bankroll_usd)
        except Exception as e:  # fail closed
            return self._hold(f"CoS-093B error {type(e).__name__}: fail-closed HOLD")

    def _evaluate(self, ticket: TicketSnapshot, quote: CashoutQuote,
                  bankroll_usd: Optional[float]) -> TriggerDecision:
        if not _pos_finite(bankroll_usd):
            return self._hold("bankroll missing or non-positive (pass --bankroll): HOLD")
        if not _pos_finite(ticket.stake_usd):
            return self._hold("stake missing or non-positive: HOLD")
        contracts = ticket.contracts
        if not _pos_finite(contracts):
            return self._hold("contracts held missing or non-positive: HOLD")
        p = ticket.hit_prob
        if p is None or not math.isfinite(float(p)) or not (0.0 < float(p) < 1.0):
            return self._hold(f"hit_prob {p} not in (0, 1): HOLD")

        contracts = float(contracts)
        gross = quote.gross_proceeds_usd
        if not _pos_finite(gross):
            if _pos_finite(quote.bid_price):
                gross = float(quote.bid_price) * contracts
            else:
                return self._hold("quote has no gross proceeds or bid: HOLD")
        gross = float(gross)

        legs = _remaining_legs(ticket)
        dec = self.mod.evaluate_cashout(
            bankroll_usd=float(bankroll_usd),
            stake_usd=float(ticket.stake_usd),
            max_payout_usd=contracts,
            live_bid_usd=gross,
            remaining_legs=legs,
            config=self.config,
            p_rem_override=float(p),
            bid_is_net=False,
        )
        metrics = dec.to_dict() if hasattr(dec, "to_dict") else {}
        metrics["remaining_legs_supplied"] = len(legs)
        metrics["live_bid_gross_usd"] = gross

        # Fee consistency: CoS-093B recomputes net from the gross bid. If the adapter's own net
        # disagrees materially, the quote is suspect -> HOLD.
        q_net = quote.net_proceeds_usd
        if q_net is not None and math.isfinite(float(q_net)):
            if abs(float(q_net) - float(dec.net_cashout_usd)) > NET_MISMATCH_TOL_USD:
                return self._hold(
                    f"quote net {float(q_net):.4f} disagrees with CoS-093B net {dec.net_cashout_usd:.4f}: HOLD",
                    **metrics)

        if dec.action != "CASH_OUT":
            return self._hold("HOLD: " + "; ".join(dec.reasons), **metrics)

        ce = float(dec.ce_hold_usd)
        if not math.isfinite(ce) or ce <= 0.0:
            return self._hold(f"CASH_OUT with invalid ce_hold_usd {dec.ce_hold_usd}: HOLD", **metrics)
        if q_net is not None and float(q_net) < ce:
            return self._hold(f"quote net {float(q_net):.4f} below ce_hold_usd {ce:.4f}: HOLD", **metrics)
        return TriggerDecision(True, "CASH_OUT: " + "; ".join(dec.reasons), rule_name=self.rule_name,
                               metrics=metrics, min_proceeds_usd=ce)


def build_trigger_rule():
    return CoS093BTriggerRule()
