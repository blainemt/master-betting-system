#!/usr/bin/env python3
"""Synthetic combo-multiplier, fee, stake, and exposure-cap audit (Lane 48).

Research only. Every price, outcome, ticket, and metric here is synthetic.
No live/real data is loaded. Python standard library only.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist


CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
SYNTHETIC_MAX_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 27)
HOLDOUT_END = date(2027, 2, 25)
TAKER_FEE_RATE = 0.07
DABBLE_LEG_COUNT = 16
PROTECTED_SUFFIX = "*PROT"
SYNTHETIC_LABEL = "SYNTHETIC"
OUTPUT_DIR = Path(__file__).resolve().parent
CASES_PATH = OUTPUT_DIR / "multiplier_cases.csv"

# Tier 1 is the safest (highest-price) ceiling rung; larger tier numbers are
# tighter rungs. The exposure rule may never move to a larger tier number.
LADDER_TIERS = (1, 2, 3, 4)

CASES_FIELDS = (
    "sport",
    "ticket_id",
    "ticket_style",
    "date",
    "leg_count",
    "protected_picks",
    "rho",
    "raw_product",
    "raw_multiplier",
    "corr_joint_prob",
    "ticket_ask",
    "corr_adjusted_multiplier",
    "ticket_fee",
    "after_fee_multiplier_ticket",
    "leg_fee_sum",
    "after_fee_multiplier_legsum",
    "outcome_hit",
    "profit_per_contract_ticket",
    "profit_per_contract_legsum",
    "stake_dollars",
    "contracts_from_dollar_stake",
    "sized_pnl_dollars",
    "rank_raw_multiplier",
    "rank_corr_multiplier",
    "rank_after_fee_ticket",
    "rank_after_fee_legsum",
    "rank_changed_after_ticket_fee",
    "rank_changed_after_legsum_fee",
    "exposure_capped_player",
    "exposure_replacement_player",
    "exposure_replacement_tier",
    "exposure_selected_before",
    "exposure_selected_after",
    "exposure_selected_changed",
    "synthetic_label",
)


@dataclass(frozen=True)
class Leg:
    sport: str
    date: str
    game: str
    player: str
    stat_family: str
    leg_type: str
    side: str
    ticker: str
    ask: float
    outcome_hit: int
    ladder_tier: int


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    sport: str
    date: str
    style: str
    legs: tuple[Leg, ...]
    protected_picks: bool
    rho: float
    stake_dollars: float


def validate_sport(sport: object) -> str:
    if not isinstance(sport, str):
        raise ValueError(f"Sport must be a string, got {sport!r}")
    value = sport.strip().upper()
    if value in CORE_SPORTS:
        return value
    if value in REJECTED_SPORTS:
        raise ValueError(f"Rejected non-core sport: {value}")
    raise ValueError(f"Unsupported sport: {value!r}")


def validate_date(day: object) -> date:
    if isinstance(day, date):
        parsed = day
    elif isinstance(day, str):
        try:
            parsed = date.fromisoformat(day)
        except ValueError as exc:
            raise ValueError(f"Invalid ISO date: {day!r}") from exc
        if parsed.isoformat() != day:
            raise ValueError(f"Date must be canonical YYYY-MM-DD: {day!r}")
    else:
        raise ValueError(f"Date must be date or ISO string, got {day!r}")
    if HOLDOUT_START <= parsed <= HOLDOUT_END:
        raise ValueError(f"Holdout-window date rejected: {parsed.isoformat()}")
    if parsed > SYNTHETIC_MAX_DATE:
        raise ValueError(f"Date after synthetic cutoff rejected: {parsed.isoformat()}")
    return parsed


def validate_price(price: object) -> float:
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        raise ValueError(f"Price must be numeric dollars, got {price!r}")
    value = float(price)
    if not math.isfinite(value):
        raise ValueError(f"Price must be finite, got {price!r}")
    if not 0.0 < value < 1.0:
        raise ValueError(f"Price must be strictly between 0 and 1, got {price!r}")
    return value


def validate_outcome_hit(outcome_hit: object) -> int:
    if isinstance(outcome_hit, bool) or not isinstance(outcome_hit, (int, float)):
        raise ValueError(f"outcome_hit must be 0 or 1, got {outcome_hit!r}")
    value = float(outcome_hit)
    if not math.isfinite(value) or value not in (0.0, 1.0):
        raise ValueError(f"outcome_hit must be 0 or 1, got {outcome_hit!r}")
    return int(value)


def validate_stake(stake_dollars: object) -> float:
    """Validate a dollar stake before any multiplier math is attempted."""
    if isinstance(stake_dollars, bool) or not isinstance(stake_dollars, (int, float)):
        raise ValueError(f"Stake must be a positive numeric dollar amount, got {stake_dollars!r}")
    value = float(stake_dollars)
    if not math.isfinite(value):
        raise ValueError(f"Stake must be finite, got {stake_dollars!r}")
    if value <= 0.0:
        raise ValueError(f"Stake must be positive dollars, got {stake_dollars!r}")
    return value


def validate_rho(rho: object) -> float:
    if isinstance(rho, bool) or not isinstance(rho, (int, float)):
        raise ValueError(f"rho must be numeric, got {rho!r}")
    value = float(rho)
    if not math.isfinite(value) or not 0.0 <= value < 1.0:
        raise ValueError(f"rho must be finite in [0, 1), got {rho!r}")
    return value


def taker_fee(price: object) -> float:
    """Per-contract taker fee in dollars: 0.07 * P * (1 - P), P in dollars."""
    p = validate_price(price)
    return TAKER_FEE_RATE * p * (1.0 - p)


def contract_profit(outcome_hit: object, ask: object) -> float:
    """Per-contract net profit in dollars, with fee applied once (never * 100)."""
    hit = validate_outcome_hit(outcome_hit)
    price = validate_price(ask)
    return hit - price - taker_fee(price)


def validate_leg(leg: Leg) -> Leg:
    sport = validate_sport(leg.sport)
    validate_date(leg.date)
    validate_price(leg.ask)
    validate_outcome_hit(leg.outcome_hit)
    if leg.ladder_tier not in LADDER_TIERS or isinstance(leg.ladder_tier, bool):
        raise ValueError(f"Invalid ladder tier: {leg.ladder_tier!r}")
    if leg.side not in ("YES", "NO"):
        raise ValueError(f"Invalid side: {leg.side!r}")
    if leg.leg_type not in ("player_prop", "game_line"):
        raise ValueError(f"Invalid leg_type: {leg.leg_type!r}")
    if not isinstance(leg.ticker, str) or not leg.ticker.strip():
        raise ValueError("Ticker must be non-empty")
    if not isinstance(leg.player, str) and leg.leg_type == "player_prop":
        raise ValueError("Player prop requires a player")
    if leg.leg_type == "player_prop" and not leg.player.strip():
        raise ValueError("Player prop requires a player")
    if leg.leg_type == "player_prop" and leg.side == "YES":
        if not leg.ticker.endswith(PROTECTED_SUFFIX):
            raise ValueError(
                f"YES player prop ticker must end with {PROTECTED_SUFFIX}: {leg.ticker!r}"
            )
    return leg


def validate_ticket(ticket: Ticket) -> Ticket:
    sport = validate_sport(ticket.sport)
    validate_date(ticket.date)
    validate_rho(ticket.rho)
    if not isinstance(ticket.ticket_id, str) or not ticket.ticket_id.strip():
        raise ValueError("ticket_id must be non-empty")
    if not isinstance(ticket.protected_picks, bool):
        raise ValueError("protected_picks must be bool")
    if not ticket.legs:
        raise ValueError("Ticket must contain at least one leg")
    for leg in ticket.legs:
        validate_leg(leg)
        if validate_sport(leg.sport) != sport:
            raise ValueError("Ticket cannot mix sports")
    if ticket.style == "kalshi_combo":
        if not ticket.protected_picks:
            raise ValueError("Kalshi combos must keep Protected Picks enabled")
        if len(ticket.legs) < 2:
            raise ValueError("Synthetic Kalshi combo must have at least 2 legs")
    elif ticket.style == "dabble_slip":
        if len(ticket.legs) != DABBLE_LEG_COUNT:
            raise ValueError(
                f"Dabble slips must have exactly {DABBLE_LEG_COUNT} legs, got {len(ticket.legs)}"
            )
    else:
        raise ValueError(f"Unknown ticket style: {ticket.style!r}")
    return ticket


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def correlation_adjusted_joint_probability(
    prices: list[float] | tuple[float, ...],
    rho: float,
    *,
    step: float = 0.04,
    bound: float = 8.0,
) -> float:
    """Gaussian equicorrelation copula joint probability via deterministic quadrature.

    Each marginal price is treated as a synthetic probability and mapped through
    the standard normal inverse CDF. Positive rho is a shared normal factor.
    """
    validated = [validate_price(price) for price in prices]
    if not validated:
        raise ValueError("At least one price is required")
    correlation = validate_rho(rho)
    if correlation == 0.0:
        return math.prod(validated)
    inv_cdf = NormalDist().inv_cdf
    thresholds = [inv_cdf(price) for price in validated]
    root_rho = math.sqrt(correlation)
    scale = math.sqrt(1.0 - correlation)
    normalizer = math.sqrt(2.0 * math.pi)
    steps = int(round(2.0 * bound / step))
    numerator = 0.0
    denominator = 0.0
    for index in range(steps + 1):
        z_value = -bound + index * step
        trapezoid_weight = 0.5 if index in (0, steps) else 1.0
        density = math.exp(-0.5 * z_value * z_value) / normalizer
        base_weight = trapezoid_weight * density * step
        if base_weight == 0.0:
            continue
        joint = 1.0
        for threshold in thresholds:
            joint *= _normal_cdf((threshold - root_rho * z_value) / scale)
        numerator += base_weight * joint
        denominator += base_weight
    probability = numerator / denominator if denominator else 0.0
    return min(1.0, max(0.0, probability))


def raw_product(prices: list[float] | tuple[float, ...]) -> float:
    validated = [validate_price(price) for price in prices]
    if not validated:
        raise ValueError("At least one price is required")
    return math.prod(validated)


def compute_ticket_metrics(ticket: Ticket, stake_dollars: object) -> dict:
    """Compute synthetic ticket math; stake validation happens before multipliers."""
    stake = validate_stake(stake_dollars)
    validate_ticket(ticket)
    prices = tuple(leg.ask for leg in ticket.legs)
    product = raw_product(prices)
    raw_multiplier = 1.0 / product
    corr_prob = correlation_adjusted_joint_probability(prices, ticket.rho)
    ticket_ask = corr_prob
    ticket_fee = taker_fee(ticket_ask)
    leg_fee_sum = sum(taker_fee(price) for price in prices)
    corr_multiplier = 1.0 / ticket_ask
    after_fee_ticket = 1.0 / (ticket_ask + ticket_fee)
    after_fee_legsum = 1.0 / (ticket_ask + leg_fee_sum)
    outcome_hit = 1 if all(validate_outcome_hit(leg.outcome_hit) == 1 for leg in ticket.legs) else 0
    profit_ticket = outcome_hit - ticket_ask - ticket_fee
    profit_legsum = outcome_hit - ticket_ask - leg_fee_sum
    cost_per_contract = ticket_ask + ticket_fee
    contracts_from_stake = stake / cost_per_contract
    sized_pnl = contracts_from_stake * profit_ticket
    return {
        "raw_product": product,
        "raw_multiplier": raw_multiplier,
        "corr_joint_prob": corr_prob,
        "ticket_ask": ticket_ask,
        "corr_adjusted_multiplier": corr_multiplier,
        "ticket_fee": ticket_fee,
        "after_fee_multiplier_ticket": after_fee_ticket,
        "leg_fee_sum": leg_fee_sum,
        "after_fee_multiplier_legsum": after_fee_legsum,
        "outcome_hit": outcome_hit,
        "profit_per_contract_ticket": profit_ticket,
        "profit_per_contract_legsum": profit_legsum,
        "stake_dollars": stake,
        "contracts_from_dollar_stake": contracts_from_stake,
        "sized_pnl_dollars": sized_pnl,
    }


def choose_ceiling_replacement(
    candidates: list[Leg] | tuple[Leg, ...],
    *,
    sport: str,
    target_tier: int,
    capped_player: str,
    capped_players: set[str] | None = None,
) -> Leg:
    """Choose a different player at the same ladder tier; never a tighter rung."""
    validated_sport = validate_sport(sport)
    if target_tier not in LADDER_TIERS:
        raise ValueError(f"Invalid target tier: {target_tier!r}")
    capped = set(capped_players or ())
    capped.add(capped_player)
    options = []
    for candidate in candidates:
        validate_leg(candidate)
        if validate_sport(candidate.sport) != validated_sport:
            continue
        if candidate.ladder_tier != target_tier:
            continue
        if candidate.player == capped_player or candidate.player in capped:
            continue
        options.append(candidate)
    if not options:
        raise ValueError(
            f"No available different player at ladder tier {target_tier} for {validated_sport}; "
            "refusing to drop to a tighter rung"
        )
    options.sort(key=lambda leg: (-leg.ask, leg.player, leg.ticker))
    selected = options[0]
    if selected.sport != validated_sport or selected.ladder_tier != target_tier:
        raise AssertionError("Replacement escaped sport or ladder tier")
    if selected.player in capped or selected.player == capped_player:
        raise AssertionError("Replacement reused a capped player")
    return selected


def tier_for_price(price: float) -> int:
    value = validate_price(price)
    if value >= 0.90:
        return 1
    if value >= 0.87:
        return 2
    if value >= 0.84:
        return 3
    return 4


BASE_KALSHI_PROFILES = (
    # Near-tied raw products with different leg counts let the audit observe
    # whether correlation and fee adjustments can reorder synthetic tickets.
    ("K1", [0.905, 0.900, 0.895], None),
    ("K2", [0.925, 0.922, 0.920, 0.919], 1),
    ("K3", [0.865, 0.860, 0.858, 0.855], None),
    ("K4", [0.889, 0.886, 0.884, 0.883, 0.882], 4),
)
BASE_DABBLE_PRICES = [
    0.93, 0.92, 0.91, 0.90, 0.94, 0.89, 0.88, 0.93,
    0.92, 0.90, 0.89, 0.91, 0.94, 0.88, 0.87, 0.90,
]
SPORT_PLANS = {
    "NBA": {"rho": 0.24, "shift": 0.000, "start": "2026-12-19", "dabble_miss": None},
    "NFL": {"rho": 0.22, "shift": 0.005, "start": "2026-12-20", "dabble_miss": None},
    "NHL": {"rho": 0.20, "shift": -0.005, "start": "2026-12-20", "dabble_miss": 7},
    "NCAAB": {"rho": 0.28, "shift": -0.010, "start": "2026-12-21", "dabble_miss": 3},
    "NCAAF": {"rho": 0.26, "shift": -0.015, "start": "2026-12-22", "dabble_miss": 11},
    "MLB": {"rho": 0.18, "shift": 0.010, "start": "2026-12-23", "dabble_miss": None},
}


def _shift_prices(prices: list[float], shift: float) -> list[float]:
    return [round(min(0.95, max(0.74, price + shift)), 4) for price in prices]


def _make_ticket(
    sport: str,
    ticket_suffix: str,
    style: str,
    prices: list[float],
    *,
    ticket_date: date,
    rho: float,
    miss_index: int | None,
    stake_dollars: float,
    protected_picks: bool = True,
    leg_prefix: str = "",
) -> Ticket:
    legs = []
    for index, price in enumerate(prices):
        ask = validate_price(price)
        outcome = 0 if miss_index == index else 1
        leg_type = "player_prop"
        side = "YES"
        ticker = f"KX{sport}-{ticket_suffix}-{leg_prefix}{index + 1:02d}{PROTECTED_SUFFIX}"
        legs.append(
            Leg(
                sport=sport,
                date=ticket_date.isoformat(),
                game=f"{sport}-{ticket_suffix}-G{(index // 2) + 1}",
                player=f"{sport} {ticket_suffix} {leg_prefix}Player {index + 1}",
                stat_family=f"STAT{(index % 3) + 1}",
                leg_type=leg_type,
                side=side,
                ticker=ticker,
                ask=ask,
                outcome_hit=outcome,
                ladder_tier=tier_for_price(ask),
            )
        )
    return Ticket(
        ticket_id=f"{sport}-{ticket_suffix}",
        sport=sport,
        date=ticket_date.isoformat(),
        style=style,
        legs=tuple(legs),
        protected_picks=protected_picks,
        rho=rho,
        stake_dollars=float(stake_dollars),
    )


def generate_tickets() -> list[Ticket]:
    tickets: list[Ticket] = []
    for sport in CORE_SPORTS:
        plan = SPORT_PLANS[sport]
        start = validate_date(plan["start"])
        rho = validate_rho(plan["rho"])
        shift = float(plan["shift"])
        for ticket_index, (suffix, base_prices, miss_index) in enumerate(BASE_KALSHI_PROFILES):
            day = start + timedelta(days=ticket_index % 2)
            validate_date(day)
            prices = _shift_prices(base_prices, shift)
            stake = (25.0, 15.0, 20.0, 10.0)[ticket_index]
            tickets.append(
                _make_ticket(
                    sport,
                    suffix,
                    "kalshi_combo",
                    prices,
                    ticket_date=day,
                    rho=rho,
                    miss_index=miss_index,
                    stake_dollars=stake,
                )
            )
        dabble_day = start + timedelta(days=3)
        validate_date(dabble_day)
        dabble_prices = _shift_prices(BASE_DABBLE_PRICES, shift)
        tickets.append(
            _make_ticket(
                sport,
                "D16",
                "dabble_slip",
                dabble_prices,
                ticket_date=dabble_day,
                rho=rho,
                miss_index=plan["dabble_miss"],
                stake_dollars=10.0,
                leg_prefix="D",
            )
        )
    return tickets


def _rank_map(rows: list[dict], metric: str) -> dict[str, int]:
    ordered = sorted(rows, key=lambda row: (-row[metric], row["ticket_id"]))
    return {row["ticket_id"]: index for index, row in enumerate(ordered, start=1)}


def _exposure_scenario(sport_tickets: list[Ticket]) -> dict:
    kalshi = [ticket for ticket in sport_tickets if ticket.style == "kalshi_combo"]
    if not kalshi:
        raise ValueError("Exposure scenario requires at least one Kalshi combo")
    ceiling_tickets = [
        ticket
        for ticket in kalshi
        if any(leg.ladder_tier == 1 for leg in ticket.legs)
    ]
    if not ceiling_tickets:
        ceiling_tickets = kalshi
    metrics_by_id = {
        ticket.ticket_id: compute_ticket_metrics(ticket, ticket.stake_dollars)
        for ticket in kalshi
    }
    ordered = sorted(
        ceiling_tickets,
        key=lambda ticket: (
            -metrics_by_id[ticket.ticket_id]["after_fee_multiplier_ticket"],
            ticket.ticket_id,
        ),
    )
    selected_before = ordered[0]
    target_leg = min(
        selected_before.legs,
        key=lambda leg: (leg.ladder_tier, leg.ticker),
    )
    target_tier = target_leg.ladder_tier
    capped_player = target_leg.player
    sport = selected_before.sport
    replacement_price = max(0.751, round(target_leg.ask - 0.005, 4))
    replacement_b_price = max(0.751, round(target_leg.ask - 0.010, 4))
    tighter_price = max(0.74, round(target_leg.ask - 0.030, 4))
    tighter_tier = min(4, target_tier + 1)
    bench_same_a = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G1",
        player=f"{sport} Replacement Player A",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-RA{PROTECTED_SUFFIX}",
        ask=validate_price(replacement_price),
        outcome_hit=1,
        ladder_tier=target_tier,
    )
    bench_same_b = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G1",
        player=f"{sport} Replacement Player B",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-RB{PROTECTED_SUFFIX}",
        ask=validate_price(replacement_b_price),
        outcome_hit=1,
        ladder_tier=target_tier,
    )
    bench_tighter = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G2",
        player=f"{sport} Tighter Rung Player C",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-RC{PROTECTED_SUFFIX}",
        ask=validate_price(tighter_price),
        outcome_hit=1,
        ladder_tier=tighter_tier,
    )
    if bench_tighter.ladder_tier <= target_tier:
        bench_tighter = replace(bench_tighter, ladder_tier=target_tier + 1)
    all_candidates = [target_leg, bench_same_a, bench_same_b, bench_tighter]
    replacement = choose_ceiling_replacement(
        all_candidates,
        sport=sport,
        target_tier=target_tier,
        capped_player=capped_player,
    )
    # Make the replacement leg carry the same ticket date so the synthetic
    # revised ticket stays on the same dated event slot.
    revised_leg = replace(
        replacement,
        date=target_leg.date,
        game=target_leg.game,
        stat_family=target_leg.stat_family,
        side="YES",
        ticker=(
            replacement.ticker
            if replacement.ticker.endswith(PROTECTED_SUFFIX)
            else replacement.ticker + PROTECTED_SUFFIX
        ),
    )
    revised_ticket = replace(
        selected_before,
        ticket_id=f"{selected_before.ticket_id}__CAPR",
        legs=tuple(
            revised_leg if leg is target_leg else leg for leg in selected_before.legs
        ),
    )
    revised_metrics = compute_ticket_metrics(revised_ticket, revised_ticket.stake_dollars)
    pool = [
        revised_ticket if ticket.ticket_id == selected_before.ticket_id else ticket
        for ticket in ceiling_tickets
    ]
    after_metrics = {
        ticket.ticket_id: (
            revised_metrics
            if ticket.ticket_id == revised_ticket.ticket_id
            else metrics_by_id[ticket.ticket_id]
        )
        for ticket in pool
    }
    ordered_after = sorted(
        pool,
        key=lambda ticket: (
            -after_metrics[ticket.ticket_id]["after_fee_multiplier_ticket"],
            ticket.ticket_id,
        ),
    )
    selected_after = ordered_after[0]
    tighter_candidates = [
        leg
        for leg in all_candidates
        if leg.sport == sport
        and leg.ladder_tier > target_tier
        and leg.player != capped_player
    ]
    tighter_available = bool(tighter_candidates)
    tighter_example_tier = (
        sorted(tighter_candidates, key=lambda leg: (leg.ask, leg.player))[0].ladder_tier
        if tighter_available
        else None
    )
    selected_changed = (
        selected_before.ticket_id != selected_after.ticket_id
        or tuple(leg.player for leg in selected_before.legs)
        != tuple(leg.player for leg in selected_after.legs)
    )
    return {
        "sport": sport,
        "capped_player": capped_player,
        "target_tier": target_tier,
        "replacement_player": revised_leg.player,
        "replacement_tier": revised_leg.ladder_tier,
        "replacement_ask": revised_leg.ask,
        "selected_before": selected_before.ticket_id,
        "selected_after": selected_after.ticket_id,
        "selected_changed": selected_changed,
        "tighter_rung_available": tighter_available,
        "tighter_rung_tier": tighter_example_tier,
    }


def build_case_rows() -> tuple[list[dict], list[dict]]:
    tickets = generate_tickets()
    rows: list[dict] = []
    for ticket in tickets:
        metrics = compute_ticket_metrics(ticket, ticket.stake_dollars)
        rows.append(
            {
                "sport": ticket.sport,
                "ticket_id": ticket.ticket_id,
                "ticket_style": ticket.style,
                "date": ticket.date,
                "leg_count": len(ticket.legs),
                "protected_picks": ticket.protected_picks,
                "rho": ticket.rho,
                "raw_product": metrics["raw_product"],
                "raw_multiplier": metrics["raw_multiplier"],
                "corr_joint_prob": metrics["corr_joint_prob"],
                "ticket_ask": metrics["ticket_ask"],
                "corr_adjusted_multiplier": metrics["corr_adjusted_multiplier"],
                "ticket_fee": metrics["ticket_fee"],
                "after_fee_multiplier_ticket": metrics["after_fee_multiplier_ticket"],
                "leg_fee_sum": metrics["leg_fee_sum"],
                "after_fee_multiplier_legsum": metrics["after_fee_multiplier_legsum"],
                "outcome_hit": metrics["outcome_hit"],
                "profit_per_contract_ticket": metrics["profit_per_contract_ticket"],
                "profit_per_contract_legsum": metrics["profit_per_contract_legsum"],
                "stake_dollars": metrics["stake_dollars"],
                "contracts_from_dollar_stake": metrics["contracts_from_dollar_stake"],
                "sized_pnl_dollars": metrics["sized_pnl_dollars"],
                "synthetic_label": SYNTHETIC_LABEL,
            }
        )
    tickets_by_sport = {sport: [t for t in tickets if t.sport == sport] for sport in CORE_SPORTS}
    exposure_by_sport = {
        sport: _exposure_scenario(tickets_by_sport[sport]) for sport in CORE_SPORTS
    }
    summaries: list[dict] = []
    for sport in CORE_SPORTS:
        sport_rows = [row for row in rows if row["sport"] == sport]
        rank_raw = _rank_map(sport_rows, "raw_multiplier")
        rank_corr = _rank_map(sport_rows, "corr_adjusted_multiplier")
        rank_ticket_fee = _rank_map(sport_rows, "after_fee_multiplier_ticket")
        rank_legsum_fee = _rank_map(sport_rows, "after_fee_multiplier_legsum")
        for row in sport_rows:
            ticket_id = row["ticket_id"]
            row["rank_raw_multiplier"] = rank_raw[ticket_id]
            row["rank_corr_multiplier"] = rank_corr[ticket_id]
            row["rank_after_fee_ticket"] = rank_ticket_fee[ticket_id]
            row["rank_after_fee_legsum"] = rank_legsum_fee[ticket_id]
            row["rank_changed_after_ticket_fee"] = (
                rank_corr[ticket_id] != rank_ticket_fee[ticket_id]
            )
            row["rank_changed_after_legsum_fee"] = (
                rank_corr[ticket_id] != rank_legsum_fee[ticket_id]
            )
            exposure = exposure_by_sport[sport]
            row["exposure_capped_player"] = exposure["capped_player"]
            row["exposure_replacement_player"] = exposure["replacement_player"]
            row["exposure_replacement_tier"] = exposure["replacement_tier"]
            row["exposure_selected_before"] = exposure["selected_before"]
            row["exposure_selected_after"] = exposure["selected_after"]
            row["exposure_selected_changed"] = exposure["selected_changed"]
        summaries.append(
            {
                "sport": sport,
                "rho": SPORT_PLANS[sport]["rho"],
                "tickets": len(sport_rows),
                "raw_vs_corr_rank_changed": any(
                    rank_raw[tid] != rank_corr[tid] for tid in rank_raw
                ),
                "ticket_fee_rank_changed": any(
                    rank_corr[tid] != rank_ticket_fee[tid] for tid in rank_corr
                ),
                "legsum_fee_rank_changed": any(
                    rank_corr[tid] != rank_legsum_fee[tid] for tid in rank_corr
                ),
                "raw_ranking": [tid for tid, _ in sorted(rank_raw.items(), key=lambda item: item[1])],
                "corr_ranking": [tid for tid, _ in sorted(rank_corr.items(), key=lambda item: item[1])],
                "ticket_fee_ranking": [
                    tid for tid, _ in sorted(rank_ticket_fee.items(), key=lambda item: item[1])
                ],
                "legsum_fee_ranking": [
                    tid for tid, _ in sorted(rank_legsum_fee.items(), key=lambda item: item[1])
                ],
                "exposure": exposure_by_sport[sport],
            }
        )
    return rows, summaries


def write_cases(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CASES_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows, summaries = build_case_rows()
    write_cases(CASES_PATH, rows)
    print("SYNTHETIC combo-multiplier audit (research only; no real edge claimed)")
    print(f"Wrote {len(rows)} synthetic ticket rows to {CASES_PATH.name}")
    for summary in summaries:
        exposure = summary["exposure"]
        print(
            f"{summary['sport']}: tickets={summary['tickets']}, "
            f"raw_vs_corr_rank_changed={summary['raw_vs_corr_rank_changed']}, "
            f"ticket_fee_rank_changed={summary['ticket_fee_rank_changed']}, "
            f"legsum_fee_rank_changed={summary['legsum_fee_rank_changed']}, "
            f"exposure_replacement={exposure['replacement_player']} "
            f"tier={exposure['replacement_tier']}, "
            f"selected_changed={exposure['selected_changed']}"
        )
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
