"""Single additive placer gate for Bet Placer combo tickets.

Any placement script should import this module and call `check_placeable`
(or `assert_placeable`) before sending or accepting an RFQ. It is not
wired into the live scanner, the auto-placer, the 90/90 standing bar, or
its registry, and it does not edit existing placer scripts.

Refuse the ticket if any of the following holds:

1. A leg has no calibrated model p of the selected side. Market prices
   are never used as a stand-in for p. `raw_p` is never read as p.
2. A leg has calibrated p < fill ask + exact taker fee + 0.01 (a 1 cent
   margin on top of the fee). The fee is the July 7, 2026 general taker
   formula already implemented in
   `research.live_snipe.preplacement_check`:

       fee = ceil_to_centicent(C * P + 0.07 * C * P * (1 - P)) - C * P

   The per-leg gate defaults to C=1 so ask, fee, and the 1 cent margin
   share units (dollars per contract).
3. The ticket is labeled safe and more than two legs come from the same
   game (ticker event code, else event_id / event / game).

Every rejected leg is appended as one JSON line to the refusal ledger
(default: research/bankroll_scaling/placer_refusals.jsonl) with ticket
id/name, placer name, leg ticker, p, ask, fee, and margin.

How to wire this into a placer (do not rewrite the 39 existing scripts
in this change; import it from new or future placement code):

    from scripts.placer_gate import assert_placeable

    assert_placeable(
        legs,
        ticket_id="T2",
        ticket_name="nov22 NFL T2",
        placer="nov22_nfl/pick22.py",
        safe=False,  # True for anything labeled a safe stack
    )

`assert_placeable` raises `PlacerGateRefusal` on a failed ticket after
the refusal lines have been written.

Kalshi helper: new code should import the committed copy
`research.live_snipe.kq` (or call `load_kq()` below), not `/tmp/kq.py`.
Do not import `kq` at module load in this file — the helper reads
KALSHI_PRIVATE_KEY and KALSHI_API_KEY_ID from the environment on import.
The 39 existing live_snipe scripts still do `sys.path.insert(0, '/tmp');
import kq`. After a box replacement, either copy the committed file to
`/tmp/kq.py` or change a script's import to the package path; see
`research/live_snipe/PREPLACEMENT_CHECK.md`.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Union
from zoneinfo import ZoneInfo

from research.live_snipe.preplacement_check import (
    ASK_FIELDS,
    P_FIELDS,
    _first_field,
    kalshi_taker_fee_per_contract,
)

PT = ZoneInfo("America/Los_Angeles")
MARGIN = 0.01  # one cent, in the same units as ask and p

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = REPO_ROOT / "research" / "bankroll_scaling" / "placer_refusals.jsonl"

# Game identity: ticker segment 2 is the Kalshi event code (e.g. 26NOV22MINSF).
GAME_FIELDS = ("event_id", "event", "game")


class PlacerGateRefusal(ValueError):
    """Raised by assert_placeable when the ticket must be refused."""

    def __init__(self, result: "PlacerGateResult"):
        self.result = result
        n = len(result.failing_legs)
        super().__init__(
            f"placer-gate refusal: {n} leg(s) failed the beats-ask-plus-fee-plus-margin "
            "or same-game-safe or missing-p rule"
            if n
            else "placer-gate refusal"
        )


@dataclass
class GateLegVerdict:
    index: int
    ticker: Optional[str]
    side: Optional[str]
    game: Optional[str]
    p: Optional[float]
    ask: Optional[float]
    fee: Optional[float]
    margin: float
    threshold: Optional[float]
    failed: bool
    reason: Optional[str]
    p_field: Optional[str]
    ask_field: Optional[str]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PlacerGateResult:
    decision: str
    allowed: bool
    failing_legs: list[GateLegVerdict]
    legs: list[GateLegVerdict]
    ticket_id: Optional[str]
    ticket_name: Optional[str]
    placer: Optional[str]
    safe: bool
    n_legs: int
    margin: float = MARGIN
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "allowed": self.allowed,
            "failing_legs": [leg.to_dict() for leg in self.failing_legs],
            "legs": [leg.to_dict() for leg in self.legs],
            "ticket_id": self.ticket_id,
            "ticket_name": self.ticket_name,
            "placer": self.placer,
            "safe": self.safe,
            "n_legs": self.n_legs,
            "margin": self.margin,
            "notes": list(self.notes),
        }


def _game_key(row: Mapping[str, Any]) -> Optional[str]:
    ticker = row.get("ticker") or row.get("market_ticker") or row.get("kalshi_ticker")
    if isinstance(ticker, str):
        parts = ticker.split("-")
        if len(parts) >= 2 and parts[1]:
            return parts[1]
    for name in GAME_FIELDS:
        value = row.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def _is_safe_ticket(safe: bool, ticket: Optional[Mapping[str, Any]]) -> bool:
    if safe:
        return True
    if not ticket:
        return False
    if ticket.get("safe") in (True, "true", "True", 1, "1"):
        return True
    labeled = " ".join(
        str(ticket.get(key) or "")
        for key in ("label", "tag", "ticket_name", "name", "kind")
    ).lower()
    # Token match so "safe47" / "safe-stack" count, but "unsafe" does not.
    for token in labeled.replace("_", " ").replace("-", " ").split():
        if token == "safe" or token.startswith("safe"):
            if not token.startswith("unsafe"):
                return True
    return False


def check_placeable(
    legs: Iterable[Mapping[str, Any]],
    *,
    ticket_id: Optional[str] = None,
    ticket_name: Optional[str] = None,
    placer: Optional[str] = None,
    safe: bool = False,
    ticket: Optional[Mapping[str, Any]] = None,
    contracts: float = 1,
    ledger_path: Optional[Union[str, Path]] = None,
    log_refusals: bool = True,
) -> PlacerGateResult:
    """Allow or refuse a ticket under the placer gate.

    `ledger_path` defaults to research/bankroll_scaling/placer_refusals.jsonl.
    Tests should pass a temp path. Set `log_refusals=False` to skip writing.
    """
    rows = list(legs)
    if ticket:
        ticket_id = ticket_id or ticket.get("ticket_id") or ticket.get("id") or ticket.get("ticket")
        ticket_name = ticket_name or ticket.get("ticket_name") or ticket.get("name") or ticket.get("label")
        placer = placer or ticket.get("placer") or ticket.get("source")
    labeled_safe = _is_safe_ticket(safe, ticket)
    notes: list[str] = []
    verdicts: list[GateLegVerdict] = []

    if not rows:
        result = PlacerGateResult(
            decision="refuse",
            allowed=False,
            failing_legs=[],
            legs=[],
            ticket_id=None if ticket_id is None else str(ticket_id),
            ticket_name=None if ticket_name is None else str(ticket_name),
            placer=None if placer is None else str(placer),
            safe=labeled_safe,
            n_legs=0,
            notes=["no legs"],
        )
        if log_refusals:
            _append_ledger(
                [
                    _ledger_row(
                        result,
                        GateLegVerdict(
                            index=-1,
                            ticker=None,
                            side=None,
                            game=None,
                            p=None,
                            ask=None,
                            fee=None,
                            margin=MARGIN,
                            threshold=None,
                            failed=True,
                            reason="no_legs",
                            p_field=None,
                            ask_field=None,
                        ),
                    )
                ],
                ledger_path,
            )
        return result

    by_game: dict[str, list[int]] = defaultdict(list)

    for index, row in enumerate(rows):
        ticker = row.get("ticker") or row.get("market_ticker") or row.get("kalshi_ticker")
        side = row.get("side")
        game = _game_key(row)
        p, p_field = _first_field(row, P_FIELDS)
        ask, ask_field = _first_field(row, ASK_FIELDS)
        reason: Optional[str] = None
        fee: Optional[float] = None
        threshold: Optional[float] = None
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
                    threshold = ask + fee + MARGIN
                    if p < threshold:
                        failed, reason = True, "p_lt_ask_plus_fee_plus_margin"

        if game is not None:
            by_game[game].append(index)

        verdicts.append(
            GateLegVerdict(
                index=index,
                ticker=None if ticker is None else str(ticker),
                side=None if side is None else str(side),
                game=game,
                p=p,
                ask=ask,
                fee=fee,
                margin=MARGIN,
                threshold=threshold,
                failed=failed,
                reason=reason,
                p_field=p_field,
                ask_field=ask_field,
            )
        )

    if labeled_safe:
        over = {game: idxs for game, idxs in by_game.items() if len(idxs) > 2}
        if over:
            notes.append(
                "safe ticket has more than 2 legs in the same game: "
                + ", ".join(f"{game}={len(idxs)}" for game, idxs in sorted(over.items()))
            )
            for idxs in over.values():
                for index in idxs:
                    leg = verdicts[index]
                    if not leg.failed:
                        leg.failed = True
                        leg.reason = "too_many_same_game_legs"

    failing = [leg for leg in verdicts if leg.failed]
    allowed = not failing
    result = PlacerGateResult(
        decision="allow" if allowed else "refuse",
        allowed=allowed,
        failing_legs=failing,
        legs=verdicts,
        ticket_id=None if ticket_id is None else str(ticket_id),
        ticket_name=None if ticket_name is None else str(ticket_name),
        placer=None if placer is None else str(placer),
        safe=labeled_safe,
        n_legs=len(verdicts),
        notes=notes,
    )
    if log_refusals and failing:
        _append_ledger([_ledger_row(result, leg) for leg in failing], ledger_path)
    return result


def assert_placeable(
    legs: Iterable[Mapping[str, Any]],
    **kwargs: Any,
) -> PlacerGateResult:
    """Run the gate and raise PlacerGateRefusal unless the ticket is allowed."""
    result = check_placeable(legs, **kwargs)
    if not result.allowed:
        raise PlacerGateRefusal(result)
    return result


def load_kq():
    """Import the committed Kalshi helper (research.live_snipe.kq), not /tmp/kq.py.

    The helper reads API credentials from the environment on import, so this
    is lazy on purpose. This module never calls a Kalshi write endpoint.
    """
    from research.live_snipe import kq as committed_kq

    return committed_kq


def _ledger_row(result: PlacerGateResult, leg: GateLegVerdict) -> dict:
    return {
        "ts_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ticket_id": result.ticket_id,
        "ticket_name": result.ticket_name,
        "placer": result.placer,
        "leg_ticker": leg.ticker,
        "side": leg.side,
        "game": leg.game,
        "p": leg.p,
        "ask": leg.ask,
        "fee": leg.fee,
        "margin": leg.margin,
        "threshold": leg.threshold,
        "reason": leg.reason,
        "safe": result.safe,
        "leg_index": leg.index,
    }


def _append_ledger(rows: Sequence[Mapping[str, Any]], ledger_path: Optional[Union[str, Path]]) -> None:
    path = Path(ledger_path) if ledger_path is not None else DEFAULT_LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, default=str) + "\n")


# Alias for callers that want the shorter name used in the brief.
check_ticket_gate = check_placeable
