"""Standalone pre-placement gate for Bet Placer combo tickets.

Refuse any ticket that contains a leg whose calibrated model p is strictly
less than that leg's fill ask plus the Kalshi taker fee. Also report the
model joint (p-product), the fill price when the caller supplies one, and
expected misses (sum of 1-p).

This module is importable by Bet Placer placement scripts and should be
called as a required step before an RFQ or accept. It is not wired into the
live scanner, the auto-placer, the 90/90 standing bar, or its registry.

Fee (July 7, 2026 general taker schedule):

    fee = ceil_to_centicent(C * P + 0.07 * C * P * (1 - P)) - C * P

where P is the contract price, C is the contract count, and ceil_to_centicent
rounds the total debit up to 0.0001. The per-leg gate defaults to C=1 so
that ask and fee are in the same units (dollars per contract). This is not
the combo-level fee on the RFQ fill price; do not use the repo's older
one-contract cent-ceiling helper for combo RFQs.

raw_p versus p (Nov 22 T2 and the nov22_nfl scoring path)
-------------------------------------------------------
On data/real_bets/kalshi_nov22_T2_22leg_legs.json, mean raw_p is ~0.017
and mean p is ~0.778. raw_p is not an edge and is not a corrupted copy of
p. In research/live_snipe/nov22_nfl/score.py, for a player-prop market,
raw_p is the uncalibrated P(YES / player exceeds the line) from the
production PMF: 1 - sum(pmf[:floor(line)+1]). Those T2 rungs are high
NFL yardage lines, so that probability is a small tail. The scored YES
p is a cal_blend_v1 Platt map of that raw over, calibrate(raw,
platt['over|{sport}']).

research/live_snipe/nov22_nfl/pool13.py then builds the NO side (every
T2 leg is side=no) as p = min(1 - raw_p, 1 - scored_yes_p) and leaves
raw_p on the YES/OVER scale. The over-side Platt slope is much less than
1, so a tiny raw over is lifted (on T2, ~0.019 -> ~0.23) and
1 - calibrated_over (~0.77) is far below 1 - raw_p (~0.98). The min()
therefore stores 1 - calibrated_over as p. That is why the two columns
disagree by a wide margin on this ticket.

Uncertainty: data/iteration/cal_blend_v1.json has been refit since
Nov 22, so today's over|nfl coefficients do not reproduce the stored T2
p exactly. The pool13 formula plus the leftover YES-side edge field
(edge = scored_yes_p - yes_ask) on the T2 leg file are enough to
identify stored p as 1 - scored_yes_p. Other scorers may write raw_p
differently (in the same score.py, game-line rows store raw['win'] as
uncalibrated P(YES) for that game-line selection). Never treat raw_p as
the calibrated probability of the bet side, and never feed raw_p to this
gate as p.

See also research/live_snipe/PREPLACEMENT_CHECK.md.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal, ROUND_CEILING
from math import prod
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

TAKER_FEE_RATE = Decimal("0.07")
CENTICENT = Decimal("0.0001")

# Calibrated p of the selected side, in this order. raw_p is intentionally
# absent: it is not the calibrated probability of the bet side.
P_FIELDS = ("calibrated_p", "cal_p", "model_p", "p")

# Fill ask of the selected side, in this order.
ASK_FIELDS = ("fill_ask", "market_ask", "ask", "ask_now", "live_ask", "price")

# Fields a future Bet Placer fill receipt should record per leg. Historical
# receipts are not rewritten by this module.
RECEIPT_LEG_P_FIELD = "p"
RECEIPT_LEG_ASK_FIELD = "ask"
RECEIPT_LEG_FIELDS = (
    "ticker",
    "side",
    "leg",
    "game",
    "p",
    "ask",
    "fee",
    "ask_plus_fee",
    "p_beats_ask_plus_fee",
    "p_field",
    "ask_field",
    "contracts",
    # Compatibility aliases already present on many historical receipts.
    "model_p",
    "market_ask",
)


class PreplacementRefusal(ValueError):
    """Raised by assert_allowed when the ticket must be refused."""

    def __init__(self, result: "PreplacementResult"):
        self.result = result
        n = len(result.failing_legs)
        super().__init__(
            f"pre-placement refusal: {n} leg(s) with calibrated p < fill ask + fee"
            if n
            else "pre-placement refusal"
        )


def ceil_to_centicent(value: Union[Decimal, float, int, str]) -> Decimal:
    """Round up to a Kalshi centicent (0.0001)."""
    amount = value if isinstance(value, Decimal) else Decimal(str(value))
    return amount.quantize(CENTICENT, rounding=ROUND_CEILING)


def kalshi_taker_fee(price: float, contracts: float = 1) -> float:
    """Exact general taker fee in dollars for a position of `contracts` at `price`.

    fee = ceil_to_centicent(C * P + 0.07 * C * P * (1 - P)) - C * P

    At price 0 or 1 the raw fee term is 0. `contracts` may be fractional
    (Kalshi count_fp on combo fills). The per-leg beats-ask gate uses the
    per-contract fee, defaulting to C=1.
    """
    p = Decimal(str(price))
    c = Decimal(str(contracts))
    if p < 0 or p > 1:
        raise ValueError(f"price must be in [0, 1], got {price!r}")
    if c <= 0:
        raise ValueError(f"contracts must be positive, got {contracts!r}")
    cost = c * p
    raw_fee = TAKER_FEE_RATE * c * p * (1 - p)
    return float(ceil_to_centicent(cost + raw_fee) - cost)


def kalshi_taker_fee_per_contract(price: float, contracts: float = 1) -> float:
    """Taker fee in dollars per contract (same units as ask and p)."""
    return kalshi_taker_fee(price, contracts) / float(contracts)


def _first_field(
    row: Mapping[str, Any], names: Sequence[str]
) -> tuple[Optional[float], Optional[str]]:
    for name in names:
        if name in row and row[name] is not None:
            try:
                return float(row[name]), name
            except (TypeError, ValueError):
                return None, name
    return None, None


@dataclass
class LegVerdict:
    index: int
    ticker: Optional[str]
    side: Optional[str]
    p: Optional[float]
    ask: Optional[float]
    fee: Optional[float]
    ask_plus_fee: Optional[float]
    failed: bool
    reason: Optional[str]
    p_field: Optional[str]
    ask_field: Optional[str]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PreplacementResult:
    decision: str
    allowed: bool
    failing_legs: list[LegVerdict]
    legs: list[LegVerdict]
    model_joint: Optional[float]
    fill_price: Optional[float]
    expected_misses: Optional[float]
    n_legs: int
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "allowed": self.allowed,
            "failing_legs": [leg.to_dict() for leg in self.failing_legs],
            "legs": [leg.to_dict() for leg in self.legs],
            "model_joint": self.model_joint,
            "fill_price": self.fill_price,
            "expected_misses": self.expected_misses,
            "n_legs": self.n_legs,
            "notes": list(self.notes),
        }


def check_ticket(
    legs: Iterable[Mapping[str, Any]],
    *,
    fill_price: Optional[float] = None,
    contracts: float = 1,
) -> PreplacementResult:
    """Allow or refuse a ticket from its legs.

    Each leg should carry a calibrated p (calibrated_p, cal_p, model_p, or p)
    and a fill ask (fill_ask, market_ask, ask, ask_now, live_ask, or price),
    and may carry side. If a leg already has a numeric `fee`, that value is
    treated as the per-contract taker fee in ask units; otherwise the exact
    taker-fee formula is applied to the ask with `contracts` (default 1).

    A ticket is refused if any leg has calibrated p < fill ask + fee, or if
    any leg is missing a usable p or ask. raw_p is never used as p.
    """
    rows = list(legs)
    verdicts: list[LegVerdict] = []
    ps: list[float] = []
    notes: list[str] = []

    if not rows:
        return PreplacementResult(
            decision="refuse",
            allowed=False,
            failing_legs=[],
            legs=[],
            model_joint=None,
            fill_price=None if fill_price is None else float(fill_price),
            expected_misses=None,
            n_legs=0,
            notes=["no legs"],
        )

    for index, row in enumerate(rows):
        ticker = row.get("ticker") or row.get("market_ticker")
        side = row.get("side")
        p, p_field = _first_field(row, P_FIELDS)
        ask, ask_field = _first_field(row, ASK_FIELDS)
        reason: Optional[str] = None
        fee: Optional[float] = None
        ask_plus_fee: Optional[float] = None
        failed = False

        if p is None or p_field is None:
            failed, reason = True, "missing_p"
        elif not 0 <= p <= 1:
            failed, reason = True, "invalid_p"
        elif ask is None or ask_field is None:
            failed, reason = True, "missing_ask"
        elif not 0 <= ask <= 1:
            failed, reason = True, "invalid_ask"
        else:
            if row.get("fee") is not None:
                try:
                    fee = float(row["fee"])
                except (TypeError, ValueError):
                    fee = None
                    failed, reason = True, "invalid_fee"
            if not failed:
                if fee is None:
                    try:
                        fee = kalshi_taker_fee_per_contract(ask, contracts)
                    except ValueError:
                        failed, reason = True, "invalid_fee"
                if not failed and fee is not None:
                    ask_plus_fee = ask + fee
                    if p < ask_plus_fee:
                        failed, reason = True, "p_lt_ask_plus_fee"
                    ps.append(p)

        verdicts.append(
            LegVerdict(
                index=index,
                ticker=None if ticker is None else str(ticker),
                side=None if side is None else str(side),
                p=p,
                ask=ask,
                fee=fee,
                ask_plus_fee=ask_plus_fee,
                failed=failed,
                reason=reason,
                p_field=p_field,
                ask_field=ask_field,
            )
        )

    failing = [leg for leg in verdicts if leg.failed]
    usable_ps = [leg.p for leg in verdicts if leg.p is not None and 0 <= leg.p <= 1]
    model_joint = float(prod(usable_ps)) if len(usable_ps) == len(verdicts) and usable_ps else None
    expected_misses = (
        float(sum(1 - value for value in usable_ps))
        if len(usable_ps) == len(verdicts) and usable_ps
        else None
    )
    allowed = not failing
    if model_joint is not None and fill_price is not None:
        notes.append(
            f"model joint p-product={model_joint:.6g} vs fill price={float(fill_price):.6g}"
        )
    if expected_misses is not None:
        notes.append(f"expected misses={expected_misses:.6g}")

    return PreplacementResult(
        decision="allow" if allowed else "refuse",
        allowed=allowed,
        failing_legs=failing,
        legs=verdicts,
        model_joint=model_joint,
        fill_price=None if fill_price is None else float(fill_price),
        expected_misses=expected_misses,
        n_legs=len(verdicts),
        notes=notes,
    )


def assert_allowed(result: PreplacementResult) -> PreplacementResult:
    """Raise PreplacementRefusal unless the ticket is allowed."""
    if not result.allowed:
        raise PreplacementRefusal(result)
    return result


def placement_receipt_leg(
    leg: Mapping[str, Any],
    verdict: Optional[LegVerdict] = None,
    *,
    contracts: float = 1,
    extra: Optional[Mapping[str, Any]] = None,
) -> dict:
    """Per-leg record for a *future* Bet Placer fill receipt.

    Logs the exact calibrated p and fill ask the gate used at placement,
    plus fee, ask+fee, and whether that leg beat the rule. Also writes
    model_p and market_ask aliases so newer receipts stay comparable to
    existing ones. Does not modify historical receipts.
    """
    if verdict is None:
        result = check_ticket([leg], contracts=contracts)
        verdict = result.legs[0]
    record = {
        "ticker": verdict.ticker or leg.get("ticker") or leg.get("market_ticker"),
        "side": verdict.side or leg.get("side"),
        "leg": leg.get("leg") or leg.get("label") or leg.get("title"),
        "game": leg.get("game"),
        RECEIPT_LEG_P_FIELD: verdict.p,
        RECEIPT_LEG_ASK_FIELD: verdict.ask,
        "fee": verdict.fee,
        "ask_plus_fee": verdict.ask_plus_fee,
        "p_beats_ask_plus_fee": (not verdict.failed) and verdict.reason is None,
        "p_field": verdict.p_field,
        "ask_field": verdict.ask_field,
        "contracts": contracts,
        "model_p": verdict.p,
        "market_ask": verdict.ask,
    }
    if extra:
        for key, value in extra.items():
            if key not in record:
                record[key] = value
    return record


def placement_receipt_legs(
    legs: Sequence[Mapping[str, Any]],
    result: Optional[PreplacementResult] = None,
    *,
    contracts: float = 1,
) -> list[dict]:
    """Map a ticket's legs to future-receipt records after (or with) a check."""
    if result is None:
        result = check_ticket(legs, contracts=contracts)
    if len(result.legs) != len(list(legs)):
        raise ValueError("result.legs length does not match the supplied legs")
    return [
        placement_receipt_leg(leg, verdict, contracts=contracts)
        for leg, verdict in zip(legs, result.legs)
    ]


# Alias used in docs and by callers that want the longer name.
preplacement_check = check_ticket
