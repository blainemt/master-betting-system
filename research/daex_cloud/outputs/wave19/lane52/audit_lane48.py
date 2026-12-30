#!/usr/bin/env python3
"""Lane 52 independent synthetic audit of Lane 48 combo-multiplier claims.

Research only. All prices, outcomes, tickets, and metrics are synthetic.
Python standard library only. No external data or live systems are used.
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
MAX_SYNTHETIC_DATE = date(2026, 12, 26)
HOLDOUT_FIRST = date(2026, 12, 27)
HOLDOUT_LAST = date(2027, 2, 25)
FEE_RATE = 0.07
DABBLE_LEGS = 16
PROT_TAG = "*PROT"
SYNTHETIC = "SYNTHETIC"
BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "audit_cases.csv"
TIERS = (1, 2, 3, 4)

CSV_FIELDS = (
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
    "profit_per_contract",
    "stake_dollars",
    "sized_pnl_dollars",
    "rank_raw_multiplier",
    "rank_corr_multiplier",
    "rank_after_fee_ticket",
    "rank_after_fee_legsum",
    "rank_changed_ticket_fee",
    "rank_changed_legsum_fee",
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


def validate_sport(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Sport must be text, got {value!r}")
    sport = value.strip().upper()
    if sport in CORE_SPORTS:
        return sport
    if sport in REJECTED_SPORTS:
        raise ValueError(f"Non-core sport rejected: {sport}")
    raise ValueError(f"Unknown sport rejected: {sport!r}")


def validate_date(value: object) -> date:
    if isinstance(value, date):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Invalid ISO date: {value!r}") from exc
        if parsed.isoformat() != value:
            raise ValueError(f"Non-canonical ISO date: {value!r}")
    else:
        raise ValueError(f"Date must be date or ISO string, got {value!r}")
    if HOLDOUT_FIRST <= parsed <= HOLDOUT_LAST:
        raise ValueError(f"Holdout date rejected: {parsed.isoformat()}")
    if parsed > MAX_SYNTHETIC_DATE:
        raise ValueError(f"Synthetic cutoff exceeded: {parsed.isoformat()}")
    return parsed


def validate_price(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Price must be numeric dollars, got {value!r}")
    price = float(value)
    if not math.isfinite(price):
        raise ValueError(f"Price must be finite, got {value!r}")
    if not 0.0 < price < 1.0:
        raise ValueError(f"Price must be in (0, 1), got {value!r}")
    return price


def validate_hit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"outcome_hit must be 0 or 1, got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric not in (0.0, 1.0):
        raise ValueError(f"outcome_hit must be 0 or 1, got {value!r}")
    return int(numeric)


def validate_dollar_stake(value: object) -> float:
    """Reject invalid dollar stakes before any multiplier math is evaluated."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Stake must be numeric dollars, got {value!r}")
    stake = float(value)
    if not math.isfinite(stake):
        raise ValueError(f"Stake must be finite, got {value!r}")
    if stake <= 0.0:
        raise ValueError(f"Stake must be positive dollars, got {value!r}")
    return stake


def validate_rho(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"rho must be numeric, got {value!r}")
    rho = float(value)
    if not math.isfinite(rho) or not 0.0 <= rho < 1.0:
        raise ValueError(f"rho must be finite in [0, 1), got {value!r}")
    return rho


def fee_per_contract(price: object) -> float:
    """Taker fee in dollars per contract: 0.07 * P * (1 - P), P in dollars."""
    p = validate_price(price)
    return FEE_RATE * p * (1.0 - p)


def profit_per_contract(outcome_hit: object, ask: object) -> float:
    """Net profit per contract in dollars: outcome_hit - ask - fee (no x100)."""
    hit = validate_hit(outcome_hit)
    price = validate_price(ask)
    return hit - price - fee_per_contract(price)


def validate_leg(leg: Leg) -> Leg:
    sport = validate_sport(leg.sport)
    validate_date(leg.date)
    validate_price(leg.ask)
    validate_hit(leg.outcome_hit)
    if leg.ladder_tier not in TIERS or isinstance(leg.ladder_tier, bool):
        raise ValueError(f"Invalid ladder tier: {leg.ladder_tier!r}")
    if leg.side not in ("YES", "NO"):
        raise ValueError(f"Invalid side: {leg.side!r}")
    if leg.leg_type not in ("player_prop", "game_line"):
        raise ValueError(f"Invalid leg type: {leg.leg_type!r}")
    if not isinstance(leg.ticker, str) or not leg.ticker.strip():
        raise ValueError("Ticker must be non-empty")
    if leg.leg_type == "player_prop" and not str(leg.player).strip():
        raise ValueError("Player prop needs a player")
    if leg.leg_type == "player_prop" and leg.side == "YES":
        if not leg.ticker.endswith(PROT_TAG):
            raise ValueError(f"YES player prop needs {PROT_TAG}: {leg.ticker!r}")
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
        raise ValueError("Ticket requires legs")
    for leg in ticket.legs:
        validate_leg(leg)
        if validate_sport(leg.sport) != sport:
            raise ValueError("Ticket cannot mix sports")
    if ticket.style == "kalshi_combo":
        if not ticket.protected_picks:
            raise ValueError("Kalshi combos must keep Protected Picks enabled")
        if len(ticket.legs) < 2:
            raise ValueError("Kalshi combo requires at least 2 legs")
    elif ticket.style == "dabble_slip":
        if len(ticket.legs) != DABBLE_LEGS:
            raise ValueError(
                f"Dabble slip requires exactly {DABBLE_LEGS} legs, got {len(ticket.legs)}"
            )
    else:
        raise ValueError(f"Unknown ticket style: {ticket.style!r}")
    return ticket


def _standard_normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def copula_joint_probability(
    prices: list[float] | tuple[float, ...],
    rho: float,
    *,
    step: float = 0.04,
    bound: float = 8.0,
) -> float:
    """Deterministic Gaussian equicorrelation copula joint probability."""
    checked = [validate_price(price) for price in prices]
    if not checked:
        raise ValueError("At least one price is required")
    correlation = validate_rho(rho)
    if correlation == 0.0:
        return math.prod(checked)
    inv_cdf = NormalDist().inv_cdf
    thresholds = [inv_cdf(price) for price in checked]
    root = math.sqrt(correlation)
    scale = math.sqrt(1.0 - correlation)
    norm = math.sqrt(2.0 * math.pi)
    steps = int(round(2.0 * bound / step))
    numerator = 0.0
    denominator = 0.0
    for index in range(steps + 1):
        z_value = -bound + index * step
        weight = 0.5 if index in (0, steps) else 1.0
        density = math.exp(-0.5 * z_value * z_value) / norm
        base = weight * density * step
        if base == 0.0:
            continue
        joint = 1.0
        for threshold in thresholds:
            joint *= _standard_normal_cdf((threshold - root * z_value) / scale)
        numerator += base * joint
        denominator += base
    probability = numerator / denominator if denominator else 0.0
    return min(1.0, max(0.0, probability))


def decimal_product(prices: list[float] | tuple[float, ...]) -> float:
    checked = [validate_price(price) for price in prices]
    if not checked:
        raise ValueError("At least one price is required")
    return math.prod(checked)


def evaluate_ticket(ticket: Ticket, stake_dollars: object) -> dict:
    """Validate dollar stake first, then compute synthetic ticket metrics."""
    stake = validate_dollar_stake(stake_dollars)
    validate_ticket(ticket)
    prices = tuple(leg.ask for leg in ticket.legs)
    raw_prod = decimal_product(prices)
    raw_mult = 1.0 / raw_prod
    corr_prob = copula_joint_probability(prices, ticket.rho)
    ask = corr_prob
    ticket_fee = fee_per_contract(ask)
    leg_fee_sum = sum(fee_per_contract(price) for price in prices)
    corr_mult = 1.0 / ask
    after_ticket = 1.0 / (ask + ticket_fee)
    after_legsum = 1.0 / (ask + leg_fee_sum)
    hit = 1 if all(validate_hit(leg.outcome_hit) == 1 for leg in ticket.legs) else 0
    profit_contract = hit - ask - ticket_fee
    contracts_from_stake = stake / (ask + ticket_fee)
    sized_pnl = contracts_from_stake * profit_contract
    return {
        "raw_product": raw_prod,
        "raw_multiplier": raw_mult,
        "corr_joint_prob": corr_prob,
        "ticket_ask": ask,
        "corr_adjusted_multiplier": corr_mult,
        "ticket_fee": ticket_fee,
        "after_fee_multiplier_ticket": after_ticket,
        "leg_fee_sum": leg_fee_sum,
        "after_fee_multiplier_legsum": after_legsum,
        "outcome_hit": hit,
        "profit_per_contract": profit_contract,
        "stake_dollars": stake,
        "contracts_from_ticket_stake": contracts_from_stake,
        "sized_pnl_dollars": sized_pnl,
    }


def replace_capped_ceiling(
    candidates: list[Leg] | tuple[Leg, ...],
    *,
    sport: str,
    tier: int,
    capped_player: str,
    capped_players: set[str] | None = None,
) -> Leg:
    """Replace with a different player at the same ladder tier, never tighter."""
    wanted_sport = validate_sport(sport)
    if tier not in TIERS:
        raise ValueError(f"Invalid ladder tier: {tier!r}")
    blocked = set(capped_players or ())
    blocked.add(capped_player)
    eligible = []
    for leg in candidates:
        validate_leg(leg)
        if validate_sport(leg.sport) != wanted_sport:
            continue
        if leg.ladder_tier != tier:
            continue
        if leg.player == capped_player or leg.player in blocked:
            continue
        eligible.append(leg)
    if not eligible:
        raise ValueError(
            f"No different player at ladder tier {tier} for {wanted_sport}; "
            "refusing tighter rung"
        )
    eligible.sort(key=lambda leg: (-leg.ask, leg.player, leg.ticker))
    chosen = eligible[0]
    if chosen.sport != wanted_sport or chosen.ladder_tier != tier:
        raise AssertionError("Replacement violated sport/tier")
    if chosen.player == capped_player or chosen.player in blocked:
        raise AssertionError("Replacement reused capped player")
    return chosen


def tier_from_price(price: float) -> int:
    p = validate_price(price)
    if p >= 0.90:
        return 1
    if p >= 0.87:
        return 2
    if p >= 0.84:
        return 3
    return 4


KALSHI_SHAPES = (
    ("C1", [0.905, 0.900, 0.895], None),
    ("C2", [0.925, 0.922, 0.920, 0.919], 1),
    ("C3", [0.865, 0.860, 0.858, 0.855], None),
    ("C4", [0.889, 0.886, 0.884, 0.883, 0.882], 4),
)
DABBLE_PRICES = [
    0.93, 0.92, 0.91, 0.90, 0.94, 0.89, 0.88, 0.93,
    0.92, 0.90, 0.89, 0.91, 0.94, 0.88, 0.87, 0.90,
]
SPORT_CONFIG = {
    "NBA": {"rho": 0.24, "shift": 0.000, "start": "2026-12-18", "dabble_miss": None},
    "NFL": {"rho": 0.22, "shift": 0.004, "start": "2026-12-19", "dabble_miss": None},
    "NHL": {"rho": 0.20, "shift": -0.004, "start": "2026-12-19", "dabble_miss": 7},
    "NCAAB": {"rho": 0.28, "shift": -0.008, "start": "2026-12-20", "dabble_miss": 3},
    "NCAAF": {"rho": 0.26, "shift": -0.012, "start": "2026-12-21", "dabble_miss": 11},
    "MLB": {"rho": 0.18, "shift": 0.008, "start": "2026-12-22", "dabble_miss": None},
}


def _shifted(prices: list[float], shift: float) -> list[float]:
    return [round(min(0.95, max(0.74, price + shift)), 4) for price in prices]


def _build_ticket(
    sport: str,
    suffix: str,
    style: str,
    prices: list[float],
    *,
    ticket_date: date,
    rho: float,
    miss_at: int | None,
    stake: float,
    prefix: str = "",
) -> Ticket:
    legs = []
    for index, price in enumerate(prices):
        ask = validate_price(price)
        leg = Leg(
            sport=sport,
            date=ticket_date.isoformat(),
            game=f"{sport}-{suffix}-G{(index // 2) + 1}",
            player=f"{sport} {suffix} {prefix}Player {index + 1}",
            stat_family=f"STAT{(index % 3) + 1}",
            leg_type="player_prop",
            side="YES",
            ticker=f"KX{sport}-{suffix}-{prefix}{index + 1:02d}{PROT_TAG}",
            ask=ask,
            outcome_hit=0 if miss_at == index else 1,
            ladder_tier=tier_from_price(ask),
        )
        legs.append(leg)
    return Ticket(
        ticket_id=f"{sport}-{suffix}",
        sport=sport,
        date=ticket_date.isoformat(),
        style=style,
        legs=tuple(legs),
        protected_picks=True,
        rho=rho,
        stake_dollars=float(stake),
    )


def make_tickets() -> list[Ticket]:
    tickets = []
    for sport in CORE_SPORTS:
        config = SPORT_CONFIG[sport]
        start = validate_date(config["start"])
        rho = validate_rho(config["rho"])
        shift = float(config["shift"])
        for index, (suffix, shape, miss_at) in enumerate(KALSHI_SHAPES):
            day = start + timedelta(days=index % 2)
            validate_date(day)
            stake = (25.0, 15.0, 20.0, 10.0)[index]
            tickets.append(
                _build_ticket(
                    sport,
                    suffix,
                    "kalshi_combo",
                    _shifted(shape, shift),
                    ticket_date=day,
                    rho=rho,
                    miss_at=miss_at,
                    stake=stake,
                )
            )
        dabble_day = start + timedelta(days=3)
        validate_date(dabble_day)
        tickets.append(
            _build_ticket(
                sport,
                "S16",
                "dabble_slip",
                _shifted(DABBLE_PRICES, shift),
                ticket_date=dabble_day,
                rho=rho,
                miss_at=config["dabble_miss"],
                stake=10.0,
                prefix="S",
            )
        )
    return tickets


def rank_by(rows: list[dict], metric: str) -> dict[str, int]:
    ordered = sorted(rows, key=lambda row: (-row[metric], row["ticket_id"]))
    return {row["ticket_id"]: index for index, row in enumerate(ordered, start=1)}


def simulate_exposure(sport_tickets: list[Ticket]) -> dict:
    kalshi = [ticket for ticket in sport_tickets if ticket.style == "kalshi_combo"]
    if not kalshi:
        raise ValueError("Exposure check needs Kalshi combos")
    ceiling = [
        ticket
        for ticket in kalshi
        if any(leg.ladder_tier == 1 for leg in ticket.legs)
    ]
    if not ceiling:
        ceiling = kalshi
    metrics = {
        ticket.ticket_id: evaluate_ticket(ticket, ticket.stake_dollars)
        for ticket in kalshi
    }
    ordered = sorted(
        ceiling,
        key=lambda ticket: (
            -metrics[ticket.ticket_id]["after_fee_multiplier_ticket"],
            ticket.ticket_id,
        ),
    )
    before = ordered[0]
    target_leg = min(before.legs, key=lambda leg: (leg.ladder_tier, leg.ticker))
    target_tier = target_leg.ladder_tier
    capped = target_leg.player
    sport = before.sport
    same_tier_a = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G1",
        player=f"{sport} Alternate Player A",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-A{PROT_TAG}",
        ask=validate_price(max(0.751, round(target_leg.ask - 0.005, 4))),
        outcome_hit=1,
        ladder_tier=target_tier,
    )
    same_tier_b = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G1",
        player=f"{sport} Alternate Player B",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-B{PROT_TAG}",
        ask=validate_price(max(0.751, round(target_leg.ask - 0.010, 4))),
        outcome_hit=1,
        ladder_tier=target_tier,
    )
    tighter_tier = min(4, target_tier + 1)
    tighter = Leg(
        sport=sport,
        date=target_leg.date,
        game=f"{sport}-BENCH-G2",
        player=f"{sport} Tighter Rung Player C",
        stat_family="STAT1",
        leg_type="player_prop",
        side="YES",
        ticker=f"KX{sport}-BENCH-C{PROT_TAG}",
        ask=validate_price(max(0.74, round(target_leg.ask - 0.030, 4))),
        outcome_hit=1,
        ladder_tier=tighter_tier,
    )
    candidates = [target_leg, same_tier_a, same_tier_b, tighter]
    replacement = replace_capped_ceiling(
        candidates,
        sport=sport,
        tier=target_tier,
        capped_player=capped,
    )
    revised_leg = replace(
        replacement,
        date=target_leg.date,
        game=target_leg.game,
        stat_family=target_leg.stat_family,
        side="YES",
    )
    revised = replace(
        before,
        ticket_id=f"{before.ticket_id}__CEILING_REPLACED",
        legs=tuple(
            revised_leg if leg is target_leg else leg for leg in before.legs
        ),
    )
    revised_metrics = evaluate_ticket(revised, revised.stake_dollars)
    pool = [
        revised if ticket.ticket_id == before.ticket_id else ticket
        for ticket in ceiling
    ]
    after_metrics = {
        ticket.ticket_id: (
            revised_metrics
            if ticket.ticket_id == revised.ticket_id
            else metrics[ticket.ticket_id]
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
    after = ordered_after[0]
    changed = (
        before.ticket_id != after.ticket_id
        or tuple(leg.player for leg in before.legs)
        != tuple(leg.player for leg in after.legs)
    )
    tighter_available = any(
        leg.ladder_tier > target_tier and leg.player != capped
        for leg in candidates
    )
    return {
        "sport": sport,
        "capped_player": capped,
        "target_tier": target_tier,
        "replacement_player": revised_leg.player,
        "replacement_tier": revised_leg.ladder_tier,
        "replacement_ask": revised_leg.ask,
        "selected_before": before.ticket_id,
        "selected_after": after.ticket_id,
        "selected_changed": changed,
        "tighter_rung_available": tighter_available,
        "tighter_rung_tier": tighter_tier if tighter_available else None,
    }


def build_audit() -> tuple[list[dict], list[dict], dict]:
    tickets = make_tickets()
    rows: list[dict] = []
    for ticket in tickets:
        metrics = evaluate_ticket(ticket, ticket.stake_dollars)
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
                "profit_per_contract": metrics["profit_per_contract"],
                "stake_dollars": metrics["stake_dollars"],
                "sized_pnl_dollars": metrics["sized_pnl_dollars"],
                "synthetic_label": SYNTHETIC,
            }
        )
    by_sport = {sport: [t for t in tickets if t.sport == sport] for sport in CORE_SPORTS}
    exposure_by_sport = {sport: simulate_exposure(by_sport[sport]) for sport in CORE_SPORTS}
    summaries: list[dict] = []
    for sport in CORE_SPORTS:
        sport_rows = [row for row in rows if row["sport"] == sport]
        raw_rank = rank_by(sport_rows, "raw_multiplier")
        corr_rank = rank_by(sport_rows, "corr_adjusted_multiplier")
        ticket_rank = rank_by(sport_rows, "after_fee_multiplier_ticket")
        legsum_rank = rank_by(sport_rows, "after_fee_multiplier_legsum")
        exposure = exposure_by_sport[sport]
        for row in sport_rows:
            ticket_id = row["ticket_id"]
            row["rank_raw_multiplier"] = raw_rank[ticket_id]
            row["rank_corr_multiplier"] = corr_rank[ticket_id]
            row["rank_after_fee_ticket"] = ticket_rank[ticket_id]
            row["rank_after_fee_legsum"] = legsum_rank[ticket_id]
            row["rank_changed_ticket_fee"] = corr_rank[ticket_id] != ticket_rank[ticket_id]
            row["rank_changed_legsum_fee"] = corr_rank[ticket_id] != legsum_rank[ticket_id]
            row["exposure_capped_player"] = exposure["capped_player"]
            row["exposure_replacement_player"] = exposure["replacement_player"]
            row["exposure_replacement_tier"] = exposure["replacement_tier"]
            row["exposure_selected_before"] = exposure["selected_before"]
            row["exposure_selected_after"] = exposure["selected_after"]
            row["exposure_selected_changed"] = exposure["selected_changed"]
        summaries.append(
            {
                "sport": sport,
                "rho": SPORT_CONFIG[sport]["rho"],
                "tickets": len(sport_rows),
                "raw_vs_corr_rank_changed": any(
                    raw_rank[tid] != corr_rank[tid] for tid in raw_rank
                ),
                "ticket_fee_rank_changed": any(
                    corr_rank[tid] != ticket_rank[tid] for tid in corr_rank
                ),
                "legsum_fee_rank_changed": any(
                    corr_rank[tid] != legsum_rank[tid] for tid in corr_rank
                ),
                "raw_ranking": sorted(raw_rank, key=lambda tid: raw_rank[tid]),
                "corr_ranking": sorted(corr_rank, key=lambda tid: corr_rank[tid]),
                "ticket_fee_ranking": sorted(ticket_rank, key=lambda tid: ticket_rank[tid]),
                "legsum_fee_ranking": sorted(legsum_rank, key=lambda tid: legsum_rank[tid]),
                "exposure": exposure,
            }
        )
    claims = assess_claims(summaries)
    verdict = verdict_from_claims(claims)
    return rows, summaries, {"claims": claims, "verdict": verdict}


def assess_claims(summaries: list[dict]) -> dict:
    by_sport = {summary["sport"]: summary for summary in summaries}
    claim_order = all(
        by_sport[sport]["raw_vs_corr_rank_changed"] for sport in CORE_SPORTS
    )
    claim_single_fee = all(
        not by_sport[sport]["ticket_fee_rank_changed"] for sport in CORE_SPORTS
    )
    changed_legsum = sorted(
        sport for sport in CORE_SPORTS if by_sport[sport]["legsum_fee_rank_changed"]
    )
    claim_legsum_nba_only = changed_legsum == ["NBA"]
    claim_exposure = all(
        by_sport[sport]["exposure"]["selected_changed"]
        and by_sport[sport]["exposure"]["replacement_tier"]
        == by_sport[sport]["exposure"]["target_tier"]
        and by_sport[sport]["exposure"]["replacement_player"]
        != by_sport[sport]["exposure"]["capped_player"]
        for sport in CORE_SPORTS
    )
    return {
        "correlation_reorders_all_six": claim_order,
        "single_contract_fee_preserves_ranking": claim_single_fee,
        "per_leg_summed_fee_changes_nba_only": claim_legsum_nba_only,
        "exposure_replacement_changes_all_six_same_tier": claim_exposure,
        "legsum_changed_sports": changed_legsum,
    }


def verdict_from_claims(claims: dict) -> str:
    flags = [
        claims["correlation_reorders_all_six"],
        claims["single_contract_fee_preserves_ranking"],
        claims["per_leg_summed_fee_changes_nba_only"],
        claims["exposure_replacement_changes_all_six_same_tier"],
    ]
    passed = sum(1 for flag in flags if flag)
    if passed == len(flags):
        return "REPRODUCED"
    if passed == 0:
        return "DISPUTED"
    return "PARTIAL"


def write_cases(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows, summaries, verdict = build_audit()
    write_cases(CSV_PATH, rows)
    print("SYNTHETIC Lane 52 independent audit (research only; no real edge)")
    print(f"Wrote {len(rows)} synthetic ticket rows to {CSV_PATH.name}")
    for summary in summaries:
        exposure = summary["exposure"]
        print(
            f"{summary['sport']}: raw_vs_corr_rank_changed="
            f"{summary['raw_vs_corr_rank_changed']}, "
            f"ticket_fee_rank_changed={summary['ticket_fee_rank_changed']}, "
            f"legsum_fee_rank_changed={summary['legsum_fee_rank_changed']}, "
            f"exposure_same_tier="
            f"{exposure['replacement_tier'] == exposure['target_tier']}, "
            f"selected_changed={exposure['selected_changed']}"
        )
    print(f"Claims: {verdict['claims']}")
    print(f"Verdict: {verdict['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
