#!/usr/bin/env python3
"""Lane 49 synthetic calibration and right-tail breakout diagnostic.

Research only. Every generated leg and every metric is SYNTHETIC. This module
uses only the Python standard library, never touches a live database, and
never places a bet. The core six sports are always analyzed separately.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LAST_ALLOWED_DATE = dt.date(2026, 12, 26)
TRAIN_END = dt.date(2026, 11, 30)
CHECK_START = dt.date(2026, 12, 1)
CHECK_END = LAST_ALLOWED_DATE
HOLDOUT_START = dt.date(2026, 12, 28)
FEE_RATE = 0.07
SPREAD_WIDTH_CAP = 0.02  # dollars; preregistered narrow-spread filter
THRESHOLDS = (0.90, 0.93, 0.95)
FILTERS = ("none", "narrow")
MIN_TRAIN_N = 200
SYNTHETIC_LABEL = "SYNTHETIC"

# Calibration bins deliberately put 0.02-wide bins across the 0.85-0.95 band.
CALIBRATION_BINS: tuple[tuple[str, float, float], ...] = (
    ("<0.80", 0.00, 0.80),
    ("0.80-0.85", 0.80, 0.85),
    ("0.85-0.87", 0.85, 0.87),
    ("0.87-0.89", 0.87, 0.89),
    ("0.89-0.91", 0.89, 0.91),
    ("0.91-0.93", 0.91, 0.93),
    ("0.93-0.95", 0.93, 0.95),
    ("0.95-0.97", 0.95, 0.97),
    ("0.97-1.00", 0.97, 1.0000001),
)

SPREAD_CHOICES = (0.01, 0.02, 0.03, 0.04, 0.06, 0.08)
SPREAD_WEIGHTS = (0.22, 0.30, 0.20, 0.15, 0.08, 0.05)

# Sport-specific, deterministic synthetic data-generating processes.
# q = clip(p + bias + tail_slope * max(0, p - 0.90)
#          + narrow_bonus * I(spread_width <= 0.02), 0.001, 0.999)
SPORT_DGP: dict[str, dict] = {
    "NBA": {
        "seed": 4901,
        "n_rows": 7200,
        "date_ranges": (
            ("2025-11-03", "2026-04-15"),
            ("2026-10-20", "2026-12-26"),
        ),
        "bias": -0.006,
        "tail_slope": 0.050,
        "narrow_bonus": 0.010,
    },
    "NFL": {
        "seed": 4902,
        "n_rows": 4200,
        "date_ranges": (
            ("2025-11-03", "2026-02-08"),
            ("2026-09-10", "2026-12-26"),
        ),
        "bias": 0.011,
        "tail_slope": 0.020,
        "narrow_bonus": 0.001,
    },
    "NHL": {
        "seed": 4903,
        "n_rows": 3600,
        "date_ranges": (
            ("2025-11-03", "2026-04-15"),
            ("2026-10-06", "2026-12-26"),
        ),
        "bias": -0.014,
        "tail_slope": -0.080,
        "narrow_bonus": 0.002,
    },
    "NCAAB": {
        "seed": 4904,
        "n_rows": 8400,
        "date_ranges": (
            ("2025-11-03", "2026-04-06"),
            ("2026-11-02", "2026-12-26"),
        ),
        "bias": -0.002,
        "tail_slope": -0.010,
        "narrow_bonus": 0.003,
    },
    "NCAAF": {
        "seed": 4905,
        "n_rows": 4800,
        "date_ranges": (
            ("2025-11-03", "2025-12-20"),
            ("2026-08-27", "2026-11-28"),
        ),
        "bias": -0.005,
        "tail_slope": 0.000,
        "narrow_bonus": 0.012,
    },
    "MLB": {
        "seed": 4906,
        "n_rows": 5400,
        "date_ranges": (
            ("2026-04-01", "2026-10-05"),
        ),
        "bias": 0.000,
        "tail_slope": 0.020,
        "narrow_bonus": 0.000,
    },
}


@dataclass(frozen=True)
class Leg:
    row_id: str
    synthetic: str
    sport: str
    date: dt.date
    game_id: str
    player_id: str
    market_family: str
    predicted_prob: float
    spread_width: float
    outcome_hit: int


def validate_sport(sport: str) -> str:
    normalized = str(sport).strip().upper()
    if normalized not in CORE_SPORTS:
        raise ValueError(f"unsupported sport {sport!r}; core six only")
    return normalized


def validate_date(date: dt.date) -> dt.date:
    if not isinstance(date, dt.date):
        raise ValueError("date must be a datetime.date")
    if date > LAST_ALLOWED_DATE:
        raise ValueError(
            f"date {date.isoformat()} is after the synthetic ceiling "
            f"{LAST_ALLOWED_DATE.isoformat()}"
        )
    return date


def validate_leg(leg: Leg) -> Leg:
    sport = validate_sport(leg.sport)
    validate_date(leg.date)
    if sport != leg.sport:
        raise ValueError("leg sport must be canonical uppercase")
    if leg.synthetic != SYNTHETIC_LABEL:
        raise ValueError("every leg must carry the SYNTHETIC label")
    if not 0.0 < leg.predicted_prob < 1.0 or not math.isfinite(leg.predicted_prob):
        raise ValueError("predicted_prob must be a finite probability strictly in (0, 1)")
    if leg.spread_width < 0.0 or not math.isfinite(leg.spread_width):
        raise ValueError("spread_width must be finite and non-negative")
    if leg.outcome_hit not in (0, 1):
        raise ValueError("outcome_hit must be 0 or 1")
    return leg


def _date_pool(ranges: Sequence[tuple[str, str]]) -> tuple[dt.date, ...]:
    dates: list[dt.date] = []
    for start_text, end_text in ranges:
        start = validate_date(dt.date.fromisoformat(start_text))
        end = validate_date(dt.date.fromisoformat(end_text))
        if end < start:
            raise ValueError("date range end precedes start")
        cursor = start
        while cursor <= end:
            dates.append(cursor)
            cursor += dt.timedelta(days=1)
    if not dates:
        raise ValueError("date pool is empty")
    return tuple(dates)


def _weighted_choice(rng: random.Random, values: Sequence[float], weights: Sequence[float]) -> float:
    point = rng.random()
    cumulative = 0.0
    for value, weight in zip(values, weights):
        cumulative += weight
        if point < cumulative:
            return value
    return values[-1]


def _draw_probability(rng: random.Random) -> float:
    bucket = rng.random()
    if bucket < 0.15:
        return round(rng.uniform(0.78, 0.85), 4)
    if bucket < 0.85:
        return round(rng.uniform(0.85, 0.95), 4)
    return round(rng.uniform(0.95, 0.985), 4)


def _generate_sport_legs_impl(
    sport: str,
    *,
    seed: int,
    n_rows: int,
    date_ranges: Sequence[tuple[str, str]],
    bias: float,
    tail_slope: float,
    narrow_bonus: float,
) -> tuple[Leg, ...]:
    canonical = validate_sport(sport)
    if n_rows <= 0:
        raise ValueError("n_rows must be positive")
    dates = _date_pool(date_ranges)
    rng = random.Random(seed)
    legs: list[Leg] = []
    families = ("player_yes", "game_total", "game_team")
    for index in range(n_rows):
        date = validate_date(rng.choice(dates))
        p = _draw_probability(rng)
        spread = _weighted_choice(rng, SPREAD_CHOICES, SPREAD_WEIGHTS)
        narrow = 1.0 if spread <= SPREAD_WIDTH_CAP + 1e-12 else 0.0
        q = p + bias + tail_slope * max(0.0, p - 0.90) + narrow_bonus * narrow
        q = min(max(q, 0.001), 0.999)
        hit = 1 if rng.random() < q else 0
        legs.append(
            Leg(
                row_id=f"SYN-{canonical}-{index + 1:05d}",
                synthetic=SYNTHETIC_LABEL,
                sport=canonical,
                date=date,
                game_id=f"SYN-GAME-{canonical}-{index + 1:05d}",
                player_id=f"SYN-PLAYER-{canonical}-{(index % 257) + 1:03d}",
                market_family=families[index % len(families)],
                predicted_prob=p,
                spread_width=spread,
                outcome_hit=hit,
            )
        )
    for leg in legs:
        validate_leg(leg)
    return tuple(legs)


@lru_cache(maxsize=None)
def _default_sport_legs(sport: str) -> tuple[Leg, ...]:
    config = SPORT_DGP[validate_sport(sport)]
    return _generate_sport_legs_impl(
        sport,
        seed=int(config["seed"]),
        n_rows=int(config["n_rows"]),
        date_ranges=config["date_ranges"],
        bias=float(config["bias"]),
        tail_slope=float(config["tail_slope"]),
        narrow_bonus=float(config["narrow_bonus"]),
    )


def generate_sport_legs(
    sport: str,
    *,
    seed: int | None = None,
    n_rows: int | None = None,
    date_ranges: Sequence[tuple[str, str]] | None = None,
    bias: float | None = None,
    tail_slope: float | None = None,
    narrow_bonus: float | None = None,
) -> tuple[Leg, ...]:
    """Generate deterministic SYNTHETIC pregame legs for one sport only."""
    canonical = validate_sport(sport)
    if all(value is None for value in (seed, n_rows, date_ranges, bias, tail_slope, narrow_bonus)):
        return _default_sport_legs(canonical)
    config = SPORT_DGP[canonical]
    return _generate_sport_legs_impl(
        canonical,
        seed=int(config["seed"] if seed is None else seed),
        n_rows=int(config["n_rows"] if n_rows is None else n_rows),
        date_ranges=config["date_ranges"] if date_ranges is None else date_ranges,
        bias=float(config["bias"] if bias is None else bias),
        tail_slope=float(config["tail_slope"] if tail_slope is None else tail_slope),
        narrow_bonus=float(config["narrow_bonus"] if narrow_bonus is None else narrow_bonus),
    )


def generate_all_legs() -> dict[str, tuple[Leg, ...]]:
    return {sport: generate_sport_legs(sport) for sport in CORE_SPORTS}


def taker_fee(predicted_prob: float) -> float:
    """Taker fee in dollars: 0.07 * P * (1 - P), with P in dollars."""
    return FEE_RATE * predicted_prob * (1.0 - predicted_prob)


def leg_profit(leg: Leg) -> float:
    """Fee-adjusted YES profit in dollars for one $1-notional contract."""
    p = leg.predicted_prob
    fee = taker_fee(p)
    payout = 1.0 if leg.outcome_hit else 0.0
    return payout - p - fee


def calibration_bin_for_prob(p: float) -> str:
    if not 0.0 <= p <= 1.0:
        raise ValueError("probability must be in [0, 1]")
    for label, low, high in CALIBRATION_BINS:
        if low <= p < high:
            return label
    return CALIBRATION_BINS[-1][0]


def split_legs(legs: Iterable[Leg]) -> tuple[list[Leg], list[Leg]]:
    train: list[Leg] = []
    check: list[Leg] = []
    for leg in legs:
        validate_leg(leg)
        if leg.date <= TRAIN_END:
            train.append(leg)
        elif CHECK_START <= leg.date <= CHECK_END:
            check.append(leg)
        else:
            raise ValueError(f"leg date {leg.date.isoformat()} falls outside allowed splits")
    return train, check


def calibration_table(
    legs: Sequence[Leg],
    bins: Sequence[tuple[str, float, float]] = CALIBRATION_BINS,
) -> list[dict]:
    rows: list[dict] = []
    for label, low, high in bins:
        members = [leg for leg in legs if low <= leg.predicted_prob < high]
        n = len(members)
        if n == 0:
            rows.append(
                {
                    "bin": label,
                    "low": low,
                    "high": high,
                    "n": 0,
                    "mean_pred": None,
                    "hit_rate": None,
                    "gap": None,
                    "mean_fee": None,
                    "profit_per_contract": None,
                    "roi": None,
                }
            )
            continue
        mean_pred = sum(leg.predicted_prob for leg in members) / n
        hit_rate = sum(leg.outcome_hit for leg in members) / n
        mean_fee = sum(taker_fee(leg.predicted_prob) for leg in members) / n
        profit = sum(leg_profit(leg) for leg in members)
        cost = sum(leg.predicted_prob + taker_fee(leg.predicted_prob) for leg in members)
        rows.append(
            {
                "bin": label,
                "low": low,
                "high": high,
                "n": n,
                "mean_pred": mean_pred,
                "hit_rate": hit_rate,
                "gap": hit_rate - mean_pred,
                "mean_fee": mean_fee,
                "profit_per_contract": profit / n,
                "roi": profit / cost if cost > 0 else None,
            }
        )
    return rows


def calibration_summary(legs: Sequence[Leg]) -> dict:
    n = len(legs)
    if n == 0:
        return {
            "n": 0,
            "ece": None,
            "brier": None,
            "max_abs_gap_85_95": None,
            "hit_rate": None,
            "mean_pred": None,
            "net_profit": 0.0,
            "roi": None,
        }
    table = calibration_table(legs)
    ece = sum(
        row["n"] * abs(row["gap"])
        for row in table
        if row["n"] > 0
    ) / n
    brier = sum((leg.predicted_prob - leg.outcome_hit) ** 2 for leg in legs) / n
    emphasized = [
        row for row in table
        if row["n"] > 0 and row["low"] >= 0.85 and row["high"] <= 0.9500001
    ]
    max_abs_gap = max((abs(row["gap"]) for row in emphasized), default=None)
    mean_pred = sum(leg.predicted_prob for leg in legs) / n
    hit_rate = sum(leg.outcome_hit for leg in legs) / n
    net_profit = sum(leg_profit(leg) for leg in legs)
    cost = sum(leg.predicted_prob + taker_fee(leg.predicted_prob) for leg in legs)
    return {
        "n": n,
        "ece": ece,
        "brier": brier,
        "max_abs_gap_85_95": max_abs_gap,
        "hit_rate": hit_rate,
        "mean_pred": mean_pred,
        "net_profit": net_profit,
        "roi": net_profit / cost if cost > 0 else None,
    }


def matches_variant(leg: Leg, threshold: float, spread_filter: str) -> bool:
    if spread_filter not in FILTERS:
        raise ValueError(f"unknown spread filter {spread_filter!r}")
    if leg.predicted_prob + 1e-12 < threshold:
        return False
    if spread_filter == "narrow" and leg.spread_width > SPREAD_WIDTH_CAP + 1e-12:
        return False
    return True


def subset_metrics(legs: Sequence[Leg]) -> dict:
    n = len(legs)
    if n == 0:
        return {
            "n": 0,
            "hits": 0,
            "hit_rate": None,
            "mean_pred": None,
            "mean_spread": None,
            "mean_fee": None,
            "calibration_gap": None,
            "edge_after_fee": None,
            "total_cost": 0.0,
            "net_profit": 0.0,
            "roi": None,
            "brier": None,
        }
    hits = sum(leg.outcome_hit for leg in legs)
    hit_rate = hits / n
    mean_pred = sum(leg.predicted_prob for leg in legs) / n
    mean_spread = sum(leg.spread_width for leg in legs) / n
    mean_fee = sum(taker_fee(leg.predicted_prob) for leg in legs) / n
    net_profit = sum(leg_profit(leg) for leg in legs)
    total_cost = sum(leg.predicted_prob + taker_fee(leg.predicted_prob) for leg in legs)
    brier = sum((leg.predicted_prob - leg.outcome_hit) ** 2 for leg in legs) / n
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hit_rate,
        "mean_pred": mean_pred,
        "mean_spread": mean_spread,
        "mean_fee": mean_fee,
        "calibration_gap": hit_rate - mean_pred,
        "edge_after_fee": hit_rate - mean_pred - mean_fee,
        "total_cost": total_cost,
        "net_profit": net_profit,
        "roi": net_profit / total_cost if total_cost > 0 else None,
        "brier": brier,
    }


def train_verdict(metrics: dict) -> tuple[str, str]:
    if metrics["n"] < MIN_TRAIN_N:
        return "KILL", "LOW_SAMPLE"
    if metrics["net_profit"] > 0.0:
        return "NOMINATE_FOR_FORWARD_PAPER_TEST", "POSITIVE_AFTER_FEE"
    return "KILL", "NON_POSITIVE_AFTER_FEE"


def check_status(metrics: dict) -> str:
    if metrics["n"] == 0:
        return "NO_CHECK_ROWS"
    if metrics["n"] < MIN_TRAIN_N:
        return "CHECK_INSUFFICIENT_SAMPLE"
    if metrics["net_profit"] > 0.0:
        return "CHECK_POSITIVE"
    return "CHECK_NEGATIVE"


def variant_specs(sports: Sequence[str] = CORE_SPORTS) -> list[dict]:
    specs: list[dict] = []
    for sport in sports:
        canonical = validate_sport(sport)
        for threshold in THRESHOLDS:
            for spread_filter in FILTERS:
                filter_id = "narrow_le_0.02" if spread_filter == "narrow" else "all_spreads"
                specs.append(
                    {
                        "variant_id": f"{canonical}|p>={threshold:.2f}|{filter_id}",
                        "sport": canonical,
                        "threshold": threshold,
                        "spread_filter": spread_filter,
                        "spread_cap": SPREAD_WIDTH_CAP if spread_filter == "narrow" else None,
                    }
                )
    return specs


def evaluate_variant(
    legs: Sequence[Leg],
    sport: str,
    threshold: float,
    spread_filter: str,
) -> dict:
    canonical = validate_sport(sport)
    train, check = split_legs([leg for leg in legs if leg.sport == canonical])
    train_members = [leg for leg in train if matches_variant(leg, threshold, spread_filter)]
    check_members = [leg for leg in check if matches_variant(leg, threshold, spread_filter)]
    train_metrics = subset_metrics(train_members)
    check_metrics = subset_metrics(check_members)
    verdict, reason = train_verdict(train_metrics)
    filter_id = "narrow_le_0.02" if spread_filter == "narrow" else "all_spreads"
    return {
        "variant_id": f"{canonical}|p>={threshold:.2f}|{filter_id}",
        "sport": canonical,
        "threshold": threshold,
        "spread_filter": spread_filter,
        "spread_cap": SPREAD_WIDTH_CAP if spread_filter == "narrow" else None,
        "synthetic": SYNTHETIC_LABEL,
        "train": train_metrics,
        "check": check_metrics,
        "train_verdict": verdict,
        "train_reason": reason,
        "check_status": check_status(check_metrics),
    }


def analyze_sport(sport: str, legs: Sequence[Leg]) -> dict:
    canonical = validate_sport(sport)
    sport_legs = [validate_leg(leg) for leg in legs if leg.sport == canonical]
    train, check = split_legs(sport_legs)
    variants = [
        evaluate_variant(sport_legs, canonical, threshold, spread_filter)
        for threshold in THRESHOLDS
        for spread_filter in FILTERS
    ]
    nominated = [
        variant["variant_id"]
        for variant in variants
        if variant["train_verdict"] == "NOMINATE_FOR_FORWARD_PAPER_TEST"
    ]
    sport_verdict = "NOMINATE_FOR_FORWARD_PAPER_TEST" if nominated else "KILL"
    return {
        "sport": canonical,
        "synthetic": SYNTHETIC_LABEL,
        "n_total": len(sport_legs),
        "n_train": len(train),
        "n_check": len(check),
        "bin_table_train": calibration_table(train),
        "summary_train": calibration_summary(train),
        "summary_check": calibration_summary(check),
        "variants": variants,
        "nominated_variants": nominated,
        "sport_verdict": sport_verdict,
    }


def analyze_all(legs_by_sport: dict[str, Sequence[Leg]]) -> dict[str, dict]:
    return {
        sport: analyze_sport(sport, legs_by_sport.get(sport, ()))
        for sport in CORE_SPORTS
    }


def ledger_fields() -> list[str]:
    return [
        "variant_id",
        "sport",
        "synthetic",
        "threshold",
        "spread_filter",
        "spread_cap",
        "train_window",
        "check_window",
        "selection_uses_dates_after_2026_11_30",
        "train_n",
        "train_hits",
        "train_hit_rate",
        "train_mean_pred",
        "train_mean_fee",
        "train_calibration_gap",
        "train_edge_after_fee",
        "train_total_cost",
        "train_net_profit",
        "train_roi",
        "train_brier",
        "train_verdict",
        "train_reason",
        "check_n",
        "check_hits",
        "check_hit_rate",
        "check_mean_pred",
        "check_mean_fee",
        "check_calibration_gap",
        "check_edge_after_fee",
        "check_total_cost",
        "check_net_profit",
        "check_roi",
        "check_brier",
        "check_status",
        "sport_verdict",
        "historical_use",
    ]


def _fmt(value: object, digits: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def ledger_rows(results: dict[str, dict]) -> list[dict]:
    rows: list[dict] = []
    for sport in CORE_SPORTS:
        result = results[sport]
        for variant in result["variants"]:
            train = variant["train"]
            check = variant["check"]
            row = {
                "variant_id": variant["variant_id"],
                "sport": sport,
                "synthetic": SYNTHETIC_LABEL,
                "threshold": f"{variant['threshold']:.2f}",
                "spread_filter": variant["spread_filter"],
                "spread_cap": "" if variant["spread_cap"] is None else f"{variant['spread_cap']:.2f}",
                "train_window": f"through {TRAIN_END.isoformat()}",
                "check_window": f"{CHECK_START.isoformat()}..{CHECK_END.isoformat()}",
                "selection_uses_dates_after_2026_11_30": "no",
                "train_n": train["n"],
                "train_hits": train["hits"],
                "train_hit_rate": _fmt(train["hit_rate"]),
                "train_mean_pred": _fmt(train["mean_pred"]),
                "train_mean_fee": _fmt(train["mean_fee"], 5),
                "train_calibration_gap": _fmt(train["calibration_gap"]),
                "train_edge_after_fee": _fmt(train["edge_after_fee"], 5),
                "train_total_cost": _fmt(train["total_cost"], 2),
                "train_net_profit": _fmt(train["net_profit"], 2),
                "train_roi": _fmt(train["roi"]),
                "train_brier": _fmt(train["brier"]),
                "train_verdict": variant["train_verdict"],
                "train_reason": variant["train_reason"],
                "check_n": check["n"],
                "check_hits": check["hits"],
                "check_hit_rate": _fmt(check["hit_rate"]),
                "check_mean_pred": _fmt(check["mean_pred"]),
                "check_mean_fee": _fmt(check["mean_fee"], 5),
                "check_calibration_gap": _fmt(check["calibration_gap"]),
                "check_edge_after_fee": _fmt(check["edge_after_fee"], 5),
                "check_total_cost": _fmt(check["total_cost"], 2),
                "check_net_profit": _fmt(check["net_profit"], 2),
                "check_roi": _fmt(check["roi"]),
                "check_brier": _fmt(check["brier"]),
                "check_status": variant["check_status"],
                "sport_verdict": result["sport_verdict"],
                "historical_use": "kill_or_nominate_forward_paper_test_only",
            }
            rows.append(row)
    return rows


def write_ledger(path: Path, results: dict[str, dict]) -> None:
    rows = ledger_rows(results)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ledger_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{100.0 * value:+.3f}%"


def _ratio(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{100.0 * value:+.2f}%"


def build_report(results: dict[str, dict]) -> str:
    lines: list[str] = []
    lines.append("# Lane 49 — Synthetic calibration and right-tail breakout check")
    lines.append("")
    lines.append(
        "**All data and every metric in this report are SYNTHETIC.** Research only. "
        "No bets, no live database access, no real out-of-sample edge is claimed. "
        "Nothing goes live without Blaine's approval."
    )
    lines.append("")
    lines.append("## Scope and preregistered rules")
    lines.append("")
    lines.append(
        "- Core six sports only, analyzed separately with no pooling: NBA, NFL, NHL, "
        "NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected."
    )
    lines.append(
        "- Synthetic dates run only through 2026-12-26. The Dec 28 2026 through "
        "Feb 25 2027 holdout window is untouched."
    )
    lines.append(
        "- Decisions use only rows dated on/before 2026-11-30. Rows dated "
        "2026-12-01 through 2026-12-26 are a historical check only and are never "
        "used to select a sport, threshold, or spread filter."
    )
    lines.append(
        "- Predicted probability P is in dollars. Taker fee is `0.07 * P * (1 - P)` "
        "per $1-notional contract. YES profit is `outcome_hit - P - fee` "
        "(`1 - P - fee` on a hit, `-P - fee` on a miss). Net profit sums that across "
        "rows; ROI is net profit divided by `sum(P + fee)`."
    )
    lines.append(
        "- Calibration uses bins below; the 0.85-0.95 band is split into five "
        "0.02-wide bins (0.85-0.87, 0.87-0.89, 0.89-0.91, 0.91-0.93, 0.93-0.95). "
        "ECE is sample-weighted mean absolute calibration gap; Brier is mean squared "
        "error of predicted probability against 0/1 outcomes."
    )
    lines.append(
        "- Preregistered right-tail breakout rules: predicted probability >= 0.90, "
        ">= 0.93, and >= 0.95, each tested without a spread filter and with a "
        "narrow-spread filter of `spread_width <= $0.02`. That is 6 variants per "
        "sport and 36 total; every variant is in `variant_ledger.csv`."
    )
    lines.append(
        "- Train-only nomination rule: NOMINATE_FOR_FORWARD_PAPER_TEST only when "
        f"train n >= {MIN_TRAIN_N} and train fee-adjusted net profit > 0; otherwise KILL. "
        "The check-period result is descriptive and does not re-select anything."
    )
    lines.append(
        "- Historical results can only KILL an idea or NOMINATE it for a forward "
        "paper test. They cannot prove a real edge, and any surviving idea requires "
        "a strictly future preregistered paper test."
    )
    lines.append(
        "- This is a single-leg synthetic diagnostic only: no Kalshi combo tickets or "
        "Dabble slips are constructed. Any future ticket engine must still keep "
        "Protected Picks enabled, mark *PROT on every YES player prop, use exactly "
        "16 legs on Dabble slips, use dollar-only stakes, and switch to a different "
        "player rather than dropping to a tighter rung when a safer ceiling rung is "
        "at its exposure cap."
    )
    lines.append("")
    lines.append("## Per-sport summary (synthetic)")
    lines.append("")
    lines.append(
        "| Sport | Rows | Train n | Check n | Train ECE | Train Brier | "
        "0.85-0.95 max abs gap | Train verdict | Check statuses |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for sport in CORE_SPORTS:
        result = results[sport]
        train_summary = result["summary_train"]
        statuses = sorted({variant["check_status"] for variant in result["variants"]})
        check_n = result["n_check"]
        lines.append(
            "| "
            + " | ".join(
                [
                    sport,
                    str(result["n_total"]),
                    str(result["n_train"]),
                    str(check_n),
                    _fmt(train_summary["ece"]),
                    _fmt(train_summary["brier"]),
                    _fmt(train_summary["max_abs_gap_85_95"]),
                    result["sport_verdict"],
                    ", ".join(statuses),
                ]
            )
            + " |"
        )
    lines.append("")
    lines.append(
        "Train-only sport verdict is NOMINATE_FOR_FORWARD_PAPER_TEST if any of its six "
        "variants is nominated on rows through 2026-11-30, otherwise KILL. All rows "
        "and metrics are synthetic."
    )
    lines.append("")
    lines.append("## Calibration bins — training rows through 2026-11-30 (synthetic)")
    lines.append("")
    for sport in CORE_SPORTS:
        result = results[sport]
        lines.append(f"### {sport}")
        lines.append("")
        lines.append(
            "| Bin | n | Mean P | Hit rate | Gap (hit - P) | Mean fee | "
            "Net profit/contract | ROI after fee |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for row in result["bin_table_train"]:
            if row["n"] == 0:
                continue
            lines.append(
                "| "
                + " | ".join(
                    [
                        row["bin"],
                        str(row["n"]),
                        _fmt(row["mean_pred"]),
                        _fmt(row["hit_rate"]),
                        _fmt(row["gap"]),
                        _fmt(row["mean_fee"], 5),
                        _fmt(row["profit_per_contract"], 5),
                        _fmt(row["roi"]),
                    ]
                )
                + " |"
            )
        lines.append("")
    lines.append("## Preregistered right-tail variants (synthetic)")
    lines.append("")
    lines.append(
        "Decision uses only the train columns. Check columns are historical-check "
        "context only and never alter selection."
    )
    lines.append("")
    lines.append(
        "| Sport | Rule | Train n | Train hit | Train mean P | Train net $ | "
        "Train ROI | Train verdict | Check n | Check net $ | Check status |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|")
    for sport in CORE_SPORTS:
        for variant in results[sport]["variants"]:
            train = variant["train"]
            check = variant["check"]
            rule_text = f"P>={variant['threshold']:.2f}, {variant['spread_filter']}"
            lines.append(
                "| "
                + " | ".join(
                    [
                        sport,
                        rule_text,
                        str(train["n"]),
                        _fmt(train["hit_rate"]),
                        _fmt(train["mean_pred"]),
                        _fmt(train["net_profit"], 2),
                        _fmt(train["roi"]),
                        variant["train_verdict"],
                        str(check["n"]),
                        _fmt(check["net_profit"], 2),
                        variant["check_status"],
                    ]
                )
                + " |"
            )
    lines.append("")
    lines.append("## Per-sport verdicts")
    lines.append("")
    for sport in CORE_SPORTS:
        result = results[sport]
        nominated = result["nominated_variants"]
        if nominated:
            nomination_text = "NOMINATE_FOR_FORWARD_PAPER_TEST via " + "; ".join(nominated)
        else:
            nomination_text = "KILL (no preregistered variant had positive train net profit with sufficient sample)"
        check_summaries = []
        for variant in result["variants"]:
            check_summaries.append(
                f"{variant['variant_id'].split('|', 1)[1]}={variant['check_status']}"
            )
        lines.append(
            f"- **{sport} — {nomination_text}.** Synthetic train rows: "
            f"{result['n_train']}; synthetic check rows: {result['n_check']}. "
            f"Historical check only (not used to select): "
            + ", ".join(check_summaries)
            + "."
        )
    lines.append("")
    lines.append("## Interpretation")
    lines.append("")
    lines.append(
        "Every number above is a synthetic calibration check, not a market result. "
        "A KILL verdict means the synthetic train rows did not clear the preregistered "
        "fee-adjusted bar. A NOMINATE verdict only earns a forward paper test on "
        "strictly future, untouched dates; it is not evidence of a real edge. The "
        "synthetic historical check can only kill an idea or support nomination for "
        "that forward paper test. Nothing here should be traded or promoted without "
        "Blaine's approval."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(path: Path, results: dict[str, dict]) -> None:
    path.write_text(build_report(results), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict[str, dict]:
    legs_by_sport = generate_all_legs()
    results = analyze_all(legs_by_sport)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_report(output_dir / "REPORT.md", results)
    write_ledger(output_dir / "variant_ledger.csv", results)
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 49 synthetic calibration and right-tail diagnostic"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and variant_ledger.csv",
    )
    args = parser.parse_args(argv)
    results = run(args.output_dir)
    for sport in CORE_SPORTS:
        result = results[sport]
        print(
            f"{sport}: {result['sport_verdict']} "
            f"(train n={result['n_train']}, check n={result['n_check']}, synthetic)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
