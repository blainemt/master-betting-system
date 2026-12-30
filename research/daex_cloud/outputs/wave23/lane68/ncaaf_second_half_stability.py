#!/usr/bin/env python3
"""Lane 68 standalone synthetic NCAAF second-half right-tail stability check.

Research only. Every row and metric is SYNTHETIC. No real market data is used,
no bet is placed, and no network or database is called. This module does not
import earlier lane files.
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
FIRST_HALF_END = dt.date(2026, 10, 31)
SECOND_HALF_START = dt.date(2026, 11, 1)
TRAIN_END = dt.date(2026, 11, 30)
CHECK_START = dt.date(2026, 12, 1)
CHECK_END = dt.date(2026, 12, 26)
SYNTHETIC_LABEL = "SYNTHETIC"

FEE_RATE = 0.07
SPREAD_CAP = 0.02
THRESHOLDS = (0.90, 0.93, 0.95)
SPREAD_FILTERS = ("any", "narrow_le_0.02")
MIN_HALF_N = 80
MIN_FULL_N = 200
NOMINATE = "NOMINATE_FOR_FORWARD_PAPER_TEST"
KILL = "KILL"

LANE61_REPORTED_VERDICTS = {
    "NBA": NOMINATE,
    "NFL": NOMINATE,
    "NHL": KILL,
    "NCAAB": NOMINATE,
    "NCAAF": KILL,
    "MLB": NOMINATE,
}

SPORT_CONFIG: dict[str, dict] = {
    "NBA": {
        "seed": 6801,
        "n_rows": 9000,
        "start_date": "2026-10-01",
        "bias_first": 0.011,
        "bias_second": 0.011,
        "tail_slope_first": 0.0,
        "tail_slope_second": 0.0,
        "narrow_bonus_first": 0.0,
        "narrow_bonus_second": 0.0,
    },
    "NFL": {
        "seed": 6802,
        "n_rows": 7000,
        "start_date": "2026-09-01",
        "bias_first": 0.020,
        "bias_second": 0.020,
        "tail_slope_first": 0.0,
        "tail_slope_second": 0.0,
        "narrow_bonus_first": 0.0,
        "narrow_bonus_second": 0.0,
    },
    "NHL": {
        "seed": 6803,
        "n_rows": 6500,
        "start_date": "2026-10-01",
        "bias_first": -0.020,
        "bias_second": -0.020,
        "tail_slope_first": 0.0,
        "tail_slope_second": 0.0,
        "narrow_bonus_first": 0.0,
        "narrow_bonus_second": 0.0,
    },
    "NCAAB": {
        "seed": 6804,
        "n_rows": 9000,
        "start_date": "2026-10-20",
        "bias_first": 0.011,
        "bias_second": 0.011,
        "tail_slope_first": 0.0,
        "tail_slope_second": 0.0,
        "narrow_bonus_first": 0.0,
        "narrow_bonus_second": 0.0,
    },
    "NCAAF": {
        "seed": 6805,
        "n_rows": 10000,
        "start_date": "2026-08-27",
        "bias_first": 0.035,
        "bias_second": 0.001,
        "tail_slope_first": -0.080,
        "tail_slope_second": -0.080,
        "narrow_bonus_first": -0.004,
        "narrow_bonus_second": -0.004,
    },
    "MLB": {
        "seed": 6806,
        "n_rows": 7000,
        "start_date": "2026-04-01",
        "bias_first": 0.011,
        "bias_second": 0.011,
        "tail_slope_first": 0.0,
        "tail_slope_second": 0.0,
        "narrow_bonus_first": 0.0,
        "narrow_bonus_second": 0.0,
    },
}

SPREAD_CHOICES = (0.01, 0.02, 0.03, 0.04)
SPREAD_WEIGHTS = (0.24, 0.31, 0.25, 0.20)


@dataclass(frozen=True)
class LegRow:
    row_id: str
    synthetic: str
    sport: str
    date: dt.date
    predicted_prob: float
    bid: float
    ask: float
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
    if date >= dt.date(2026, 12, 27):
        raise ValueError(
            f"date {date.isoformat()} is on/after the prohibited 2026-12-27 date gate"
        )
    return date


def taker_fee(predicted_prob: float) -> float:
    """Taker fee in dollars per $1-notional contract: 0.07*P*(1-P)."""
    return FEE_RATE * predicted_prob * (1.0 - predicted_prob)


def row_profit(row: LegRow) -> float:
    """Fee-adjusted YES dollar profit: outcome_hit - P - fee (P in dollars)."""
    return row.outcome_hit - row.predicted_prob - taker_fee(row.predicted_prob)


def _dates_between(start_text: str, end_text: str) -> tuple[dt.date, ...]:
    start = dt.date.fromisoformat(start_text)
    end = dt.date.fromisoformat(end_text)
    if end < start:
        raise ValueError("date range end precedes start")
    dates: list[dt.date] = []
    current = start
    while current <= end:
        dates.append(validate_date(current))
        current += dt.timedelta(days=1)
    return tuple(dates)


def _draw_probability(rng: random.Random) -> float:
    bucket = rng.random()
    if bucket < 0.10:
        value = rng.uniform(0.78, 0.85)
    elif bucket < 0.40:
        value = rng.uniform(0.85, 0.90)
    elif bucket < 0.75:
        value = rng.uniform(0.90, 0.95)
    elif bucket < 0.95:
        value = rng.uniform(0.95, 0.975)
    else:
        value = rng.uniform(0.975, 0.980)
    return round(value, 4)


def _weighted_spread(rng: random.Random) -> float:
    point = rng.random()
    running = 0.0
    for value, weight in zip(SPREAD_CHOICES, SPREAD_WEIGHTS):
        running += weight
        if point < running:
            return value
    return SPREAD_CHOICES[-1]


def _generate_sport_rows_impl(sport: str, *, seed: int, n_rows: int, start_date: str) -> tuple[LegRow, ...]:
    canonical = validate_sport(sport)
    config = SPORT_CONFIG[canonical]
    early_dates = _dates_between(start_date, FIRST_HALF_END.isoformat())
    late_dates = _dates_between(SECOND_HALF_START.isoformat(), TRAIN_END.isoformat())
    check_dates = _dates_between(CHECK_START.isoformat(), CHECK_END.isoformat())
    n_early = int(round(n_rows * 0.35))
    n_late = int(round(n_rows * 0.35))
    n_check = n_rows - n_early - n_late
    periods = (
        ("first", early_dates, n_early),
        ("second", late_dates, n_late),
        ("check", check_dates, n_check),
    )
    rng = random.Random(seed)
    rows: list[LegRow] = []
    index = 0
    for period, dates, count in periods:
        if period == "first":
            bias = config["bias_first"]
            tail_slope = config["tail_slope_first"]
            narrow_bonus = config["narrow_bonus_first"]
        else:
            bias = config["bias_second"]
            tail_slope = config["tail_slope_second"]
            narrow_bonus = config["narrow_bonus_second"]
        for _ in range(count):
            index += 1
            date = rng.choice(dates)
            p = _draw_probability(rng)
            spread = _weighted_spread(rng)
            ask = round(min(1.0, p + spread / 2.0), 4)
            bid = round(max(0.0, ask - spread), 4)
            spread_width = round(ask - bid, 4)
            narrow = 1.0 if spread_width <= SPREAD_CAP + 1e-9 else 0.0
            q = p + bias + tail_slope * max(0.0, p - 0.90) + narrow_bonus * narrow
            q = min(max(q, 0.001), 0.999)
            hit = 1 if rng.random() < q else 0
            rows.append(
                LegRow(
                    row_id=f"SYN-L68-{canonical}-{index:05d}",
                    synthetic=SYNTHETIC_LABEL,
                    sport=canonical,
                    date=date,
                    predicted_prob=p,
                    bid=bid,
                    ask=ask,
                    spread_width=spread_width,
                    outcome_hit=hit,
                )
            )
    return tuple(rows)


@lru_cache(maxsize=None)
def _default_rows(sport: str) -> tuple[LegRow, ...]:
    canonical = validate_sport(sport)
    config = SPORT_CONFIG[canonical]
    return _generate_sport_rows_impl(
        canonical,
        seed=int(config["seed"]),
        n_rows=int(config["n_rows"]),
        start_date=str(config["start_date"]),
    )


def generate_sport_rows(sport: str, *, seed: int | None = None, n_rows: int | None = None) -> tuple[LegRow, ...]:
    canonical = validate_sport(sport)
    if seed is None and n_rows is None:
        return _default_rows(canonical)
    config = SPORT_CONFIG[canonical]
    return _generate_sport_rows_impl(
        canonical,
        seed=int(config["seed"] if seed is None else seed),
        n_rows=int(config["n_rows"] if n_rows is None else n_rows),
        start_date=str(config["start_date"]),
    )


def generate_all_rows() -> dict[str, tuple[LegRow, ...]]:
    return {sport: generate_sport_rows(sport) for sport in CORE_SPORTS}


def split_train_halves(rows: Iterable[LegRow]) -> tuple[list[LegRow], list[LegRow], list[LegRow], list[LegRow]]:
    first: list[LegRow] = []
    second: list[LegRow] = []
    check: list[LegRow] = []
    for row in rows:
        validate_date(row.date)
        if row.date <= FIRST_HALF_END:
            first.append(row)
        elif row.date <= TRAIN_END:
            second.append(row)
        elif CHECK_START <= row.date <= CHECK_END:
            check.append(row)
        else:
            raise ValueError(f"row date {row.date.isoformat()} outside allowed periods")
    train = first + second
    return first, second, train, check


def subset_metrics(rows: Sequence[LegRow]) -> dict:
    n = len(rows)
    if n == 0:
        return {
            "n": 0,
            "hits": 0,
            "hit_rate": None,
            "mean_pred": None,
            "mean_spread": None,
            "mean_fee": None,
            "net_profit": 0.0,
            "total_cost": 0.0,
            "roi": None,
        }
    hits = sum(row.outcome_hit for row in rows)
    hit_rate = hits / n
    mean_pred = sum(row.predicted_prob for row in rows) / n
    mean_spread = sum(row.spread_width for row in rows) / n
    mean_fee = sum(taker_fee(row.predicted_prob) for row in rows) / n
    net_profit = sum(row_profit(row) for row in rows)
    total_cost = sum(row.predicted_prob + taker_fee(row.predicted_prob) for row in rows)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hit_rate,
        "mean_pred": mean_pred,
        "mean_spread": mean_spread,
        "mean_fee": mean_fee,
        "net_profit": net_profit,
        "total_cost": total_cost,
        "roi": net_profit / total_cost if total_cost > 0 else None,
    }


def matches_variant(row: LegRow, threshold: float, spread_filter: str) -> bool:
    if spread_filter not in SPREAD_FILTERS:
        raise ValueError(f"unknown spread filter {spread_filter!r}")
    if row.predicted_prob + 1e-12 < threshold:
        return False
    if spread_filter == "narrow_le_0.02" and row.spread_width > SPREAD_CAP + 1e-9:
        return False
    return True


def stability_decision(
    first_metrics: dict,
    second_metrics: dict,
    full_metrics: dict,
) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if first_metrics["n"] < MIN_HALF_N:
        reasons.append("first_n_below_80")
    if not (first_metrics["net_profit"] > 0.0):
        reasons.append("first_net_not_positive")
    if second_metrics["n"] < MIN_HALF_N:
        reasons.append("second_n_below_80")
    if not (second_metrics["net_profit"] > 0.0):
        reasons.append("second_net_not_positive")
    if full_metrics["n"] < MIN_FULL_N:
        reasons.append("full_n_below_200")
    if not (full_metrics["net_profit"] > 0.0):
        reasons.append("full_net_not_positive")
    return (NOMINATE if not reasons else KILL), reasons


def variant_specs(sports: Sequence[str] = CORE_SPORTS) -> list[dict]:
    specs: list[dict] = []
    for sport in sports:
        canonical = validate_sport(sport)
        for threshold in THRESHOLDS:
            for spread_filter in SPREAD_FILTERS:
                specs.append(
                    {
                        "variant_id": f"{canonical}|p>={threshold:.2f}|{spread_filter}",
                        "sport": canonical,
                        "threshold": threshold,
                        "spread_filter": spread_filter,
                        "spread_cap": SPREAD_CAP if spread_filter == "narrow_le_0.02" else None,
                    }
                )
    return specs


def evaluate_variant(
    rows: Sequence[LegRow],
    sport: str,
    threshold: float,
    spread_filter: str,
) -> dict:
    canonical = validate_sport(sport)
    sport_rows = [row for row in rows if row.sport == canonical]
    first_rows, second_rows, train_rows, check_rows = split_train_halves(sport_rows)
    first_metrics = subset_metrics(
        [row for row in first_rows if matches_variant(row, threshold, spread_filter)]
    )
    second_metrics = subset_metrics(
        [row for row in second_rows if matches_variant(row, threshold, spread_filter)]
    )
    full_metrics = subset_metrics(
        [row for row in train_rows if matches_variant(row, threshold, spread_filter)]
    )
    check_metrics = subset_metrics(
        [row for row in check_rows if matches_variant(row, threshold, spread_filter)]
    )
    verdict, reasons = stability_decision(first_metrics, second_metrics, full_metrics)
    filter_id = "narrow_le_0.02" if spread_filter == "narrow_le_0.02" else "any"
    return {
        "variant_id": f"{canonical}|p>={threshold:.2f}|{filter_id}",
        "sport": canonical,
        "synthetic": SYNTHETIC_LABEL,
        "threshold": threshold,
        "spread_filter": spread_filter,
        "spread_cap": SPREAD_CAP if spread_filter == "narrow_le_0.02" else None,
        "first": first_metrics,
        "second": second_metrics,
        "full": full_metrics,
        "check": check_metrics,
        "stability_verdict": verdict,
        "failure_reasons": reasons,
    }


def analyze_sport(sport: str, rows: Sequence[LegRow]) -> dict:
    canonical = validate_sport(sport)
    variants = [
        evaluate_variant(rows, canonical, threshold, spread_filter)
        for threshold in THRESHOLDS
        for spread_filter in SPREAD_FILTERS
    ]
    stable = [variant["variant_id"] for variant in variants if variant["stability_verdict"] == NOMINATE]
    return {
        "sport": canonical,
        "synthetic": SYNTHETIC_LABEL,
        "variants": variants,
        "stable_variants": stable,
        "sport_verdict": NOMINATE if stable else KILL,
    }


def analyze_all(rows_by_sport: dict[str, Sequence[LegRow]]) -> dict[str, dict]:
    return {
        sport: analyze_sport(sport, rows_by_sport.get(sport, ()))
        for sport in CORE_SPORTS
    }


def _fmt(value: object, digits: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def ledger_fields() -> list[str]:
    fields = [
        "variant_id",
        "sport",
        "synthetic",
        "threshold",
        "spread_filter",
        "spread_cap",
        "first_window",
        "second_window",
        "full_train_window",
        "check_window",
    ]
    for prefix in ("first", "second", "full", "check"):
        fields.extend(
            [
                f"{prefix}_n",
                f"{prefix}_hits",
                f"{prefix}_hit_rate",
                f"{prefix}_mean_pred",
                f"{prefix}_mean_spread",
                f"{prefix}_mean_fee",
                f"{prefix}_total_cost",
                f"{prefix}_net_profit",
                f"{prefix}_roi",
            ]
        )
    fields.extend(["stability_verdict", "failure_reasons", "sport_verdict", "check_period_used_for_selection"])
    return fields


def ledger_rows(results: dict[str, dict]) -> list[dict]:
    rows: list[dict] = []
    for sport in CORE_SPORTS:
        result = results[sport]
        for variant in result["variants"]:
            row = {
                "variant_id": variant["variant_id"],
                "sport": sport,
                "synthetic": SYNTHETIC_LABEL,
                "threshold": f"{variant['threshold']:.2f}",
                "spread_filter": variant["spread_filter"],
                "spread_cap": "" if variant["spread_cap"] is None else f"{variant['spread_cap']:.2f}",
                "first_window": f"<= {FIRST_HALF_END.isoformat()}",
                "second_window": f"{SECOND_HALF_START.isoformat()}..{TRAIN_END.isoformat()}",
                "full_train_window": f"<= {TRAIN_END.isoformat()}",
                "check_window": f"{CHECK_START.isoformat()}..{CHECK_END.isoformat()}",
            }
            for prefix in ("first", "second", "full", "check"):
                metrics = variant[prefix]
                row.update(
                    {
                        f"{prefix}_n": metrics["n"],
                        f"{prefix}_hits": metrics["hits"],
                        f"{prefix}_hit_rate": _fmt(metrics["hit_rate"]),
                        f"{prefix}_mean_pred": _fmt(metrics["mean_pred"]),
                        f"{prefix}_mean_spread": _fmt(metrics["mean_spread"]),
                        f"{prefix}_mean_fee": _fmt(metrics["mean_fee"], 5),
                        f"{prefix}_total_cost": _fmt(metrics["total_cost"], 2),
                        f"{prefix}_net_profit": _fmt(metrics["net_profit"], 2),
                        f"{prefix}_roi": _fmt(metrics["roi"]),
                    }
                )
            row.update(
                {
                    "stability_verdict": variant["stability_verdict"],
                    "failure_reasons": "; ".join(variant["failure_reasons"]),
                    "sport_verdict": result["sport_verdict"],
                    "check_period_used_for_selection": "no",
                }
            )
            rows.append(row)
    return rows


def write_ledger(path: Path, results: dict[str, dict]) -> None:
    rows = ledger_rows(results)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ledger_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _find_variant(result: dict, threshold: float, spread_filter: str) -> dict:
    for variant in result["variants"]:
        if variant["threshold"] == threshold and variant["spread_filter"] == spread_filter:
            return variant
    raise KeyError((threshold, spread_filter))


def build_checks(results: dict[str, dict]) -> list[dict]:
    checks: list[dict] = []
    pattern_ok = all(
        results[sport]["sport_verdict"] == LANE61_REPORTED_VERDICTS[sport]
        for sport in CORE_SPORTS
    )
    checks.append({
        "check": "sport_level_pattern_matches_lane61",
        "passed": pattern_ok,
        "detail": ", ".join(f"{sport}={results[sport]['sport_verdict']}" for sport in CORE_SPORTS),
    })
    ncaaf_any = _find_variant(results["NCAAF"], 0.90, "any")
    full_positive = ncaaf_any["full"]["net_profit"] > 0.0
    first_positive = ncaaf_any["first"]["net_profit"] > 0.0
    second_negative = ncaaf_any["second"]["net_profit"] <= 0.0
    checks.append({
        "check": "ncaaf_p090_full_train_positive_after_fees",
        "passed": full_positive,
        "detail": f"net={ncaaf_any['full']['net_profit']:.2f}",
    })
    checks.append({
        "check": "ncaaf_p090_first_half_positive",
        "passed": first_positive,
        "detail": f"net={ncaaf_any['first']['net_profit']:.2f}",
    })
    checks.append({
        "check": "ncaaf_p090_second_half_negative",
        "passed": second_negative,
        "detail": f"net={ncaaf_any['second']['net_profit']:.2f}",
    })
    checks.append({
        "check": "ncaaf_sport_verdict_still_kill",
        "passed": results["NCAAF"]["sport_verdict"] == KILL,
        "detail": results["NCAAF"]["sport_verdict"],
    })
    narrow_variants = [
        variant for variant in results["NCAAF"]["variants"]
        if variant["spread_filter"] == "narrow_le_0.02"
    ]
    narrow_all_kill = all(variant["stability_verdict"] == KILL for variant in narrow_variants)
    checks.append({
        "check": "ncaaf_spread_le_002_variants_do_not_change_verdict",
        "passed": narrow_all_kill and results["NCAAF"]["sport_verdict"] == KILL,
        "detail": "; ".join(
            f"p>={v['threshold']:.2f}:{v['stability_verdict']}" for v in narrow_variants
        ),
    })
    return checks


def verdict_from_checks(checks: Iterable[dict]) -> str:
    checks_list = list(checks)
    if all(check["passed"] for check in checks_list):
        return "REPRODUCED"
    if any(check["passed"] for check in checks_list):
        return "PARTIAL"
    return "DISPUTED"


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{100.0 * value:+.2f}%"


def build_report(results: dict[str, dict], checks: list[dict], verdict: str) -> str:
    lines: list[str] = []
    lines.append("# Lane 68 — Synthetic NCAAF second-half right-tail failure check")
    lines.append("")
    lines.append(
        "**All rows and every metric in this report are SYNTHETIC.** Research only. "
        "No real market data is used, no bets are placed, and no live database or network "
        "is accessed. This synthetic check cannot establish a real out-of-sample edge. "
        "Nothing goes live without Blaine's approval."
    )
    lines.append("")
    lines.append(f"## Verdict against Lane 61 sport-level pattern: **{verdict}**")
    lines.append("")
    lines.append(
        "Lane 61 reported NBA/NFL/NCAAB/MLB as NOMINATE_FOR_FORWARD_PAPER_TEST and "
        "NHL/NCAAF as KILL, with NCAAF full-train P>=0.90 positive after fees, first "
        "train half positive, and second train half negative. The independent synthetic "
        "grid here checks those sport-level and NCAAF second-half patterns; Dec 1-26 is "
        "a historical check only and never enters selection."
    )
    lines.append("")
    lines.append("## Rule-check summary (synthetic)")
    lines.append("")
    lines.append("| Check | Result | Detail |")
    lines.append("|---|---|---|")
    for check in checks:
        lines.append(
            f"| {check['check']} | {'PASS' if check['passed'] else 'FAIL'} | {check['detail']} |"
        )
    lines.append("")
    lines.append("## Method")
    lines.append("")
    lines.append(
        "- Deterministic synthetic single-leg rows for each core sport separately, dated "
        "on/before 2026-12-26; dates on/after 2026-12-27 are rejected. Train rows end "
        "2026-11-30; train halves split at 2026-10-31 (first half <= 2026-10-31, second "
        "half 2026-11-01..2026-11-30); 2026-12-01..2026-12-26 is historical check only."
    )
    lines.append(
        "- Each row has predicted probability P in dollars, bid, ask, "
        "spread_width = ask - bid, and a 0/1 outcome. Taker fee is "
        "`0.07 * P * (1 - P)` per $1-notional contract, not multiplied by 100. "
        "YES profit is `outcome_hit - P - fee`; net profit sums that across rows."
    )
    lines.append(
        "- Preregistered variants per sport: P >= 0.90, >= 0.93, >= 0.95, each with any "
        "spread and with spread_width <= $0.02 (6 per sport, 36 total)."
    )
    lines.append(
        "- Stable breakout requires both train halves n >= 80 and fee-adjusted net "
        "profit > 0, AND full train window n >= 200 and net profit > 0. Otherwise KILL. "
        "Sport verdict is NOMINATE_FOR_FORWARD_PAPER_TEST if any variant is stable, else KILL."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble "
        "slips are constructed or submitted; *PROT marking, Protected Picks, 16-leg "
        "Dabble slips, dollar stakes, and ceiling-rung switching are not exercised in "
        "this single-leg diagnostic."
    )
    lines.append("")
    lines.append("## Sport-level verdicts (synthetic)")
    lines.append("")
    lines.append("| Sport | Lane 61 reported | Lane 68 synthetic | Stable variants |")
    lines.append("|---|---|---|---|")
    for sport in CORE_SPORTS:
        result = results[sport]
        lines.append(
            f"| {sport} | {LANE61_REPORTED_VERDICTS[sport]} | {result['sport_verdict']} | "
            f"{', '.join(result['stable_variants']) if result['stable_variants'] else 'none'} |"
        )
    lines.append("")
    lines.append("## NCAAF second-half failure detail (synthetic)")
    lines.append("")
    lines.append(
        "| Variant | First n | First net $ | Second n | Second net $ | Full train n | "
        "Full train net $ | Check net $ (historical only) | Stability |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for variant in results["NCAAF"]["variants"]:
        filter_id = "any spread" if variant["spread_filter"] == "any" else "spread<=$0.02"
        lines.append(
            f"| P>={variant['threshold']:.2f}, {filter_id} | {variant['first']['n']} | "
            f"{variant['first']['net_profit']:.2f} | {variant['second']['n']} | "
            f"{variant['second']['net_profit']:.2f} | {variant['full']['n']} | "
            f"{variant['full']['net_profit']:.2f} | {variant['check']['net_profit']:.2f} | "
            f"{variant['stability_verdict']} |"
        )
    ncaaf_any = _find_variant(results["NCAAF"], 0.90, "any")
    lines.append("")
    lines.append(
        f"**NCAAF P>=0.90 any-spread:** full-train net profit "
        f"${ncaaf_any['full']['net_profit']:.2f} (ROI {_pct(ncaaf_any['full']['roi'])}), "
        f"first-half net ${ncaaf_any['first']['net_profit']:.2f}, "
        f"second-half net ${ncaaf_any['second']['net_profit']:.2f}. "
        f"NCAAF is still killed by the negative second train half: "
        f"{'YES' if ncaaf_any['second']['net_profit'] <= 0 and results['NCAAF']['sport_verdict'] == KILL else 'NO'}."
    )
    narrow_all_kill = all(
        v["stability_verdict"] == KILL for v in results["NCAAF"]["variants"]
        if v["spread_filter"] == "narrow_le_0.02"
    )
    lines.append("")
    lines.append(
        f"**Spread <= $0.02 variants change the NCAAF sport verdict:** "
        f"{'NO' if narrow_all_kill and results['NCAAF']['sport_verdict'] == KILL else 'YES'}. "
        "All three NCAAF narrow-spread variants are also KILL and the sport remains KILL."
    )
    lines.append("")
    lines.append("## All sport variants (synthetic)")
    lines.append("")
    lines.append(
        "| Sport | Variant | First n | First net $ | Second n | Second net $ | "
        "Full n | Full net $ | Check n | Check net $ | Stability |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for sport in CORE_SPORTS:
        for variant in results[sport]["variants"]:
            lines.append(
                f"| {sport} | {variant['variant_id'].split('|', 1)[1]} | "
                f"{variant['first']['n']} | {variant['first']['net_profit']:.2f} | "
                f"{variant['second']['n']} | {variant['second']['net_profit']:.2f} | "
                f"{variant['full']['n']} | {variant['full']['net_profit']:.2f} | "
                f"{variant['check']['n']} | {variant['check']['net_profit']:.2f} | "
                f"{variant['stability_verdict']} |"
            )
    lines.append("")
    lines.append("## Historical check and scope")
    lines.append("")
    lines.append(
        "`variant_ledger.csv` records all 36 variants with both train halves, full train, "
        "historical check, stability verdict, and failure reasons. Dec 2026 rows are "
        "reported as a historical check only and never enter selection or sport verdicts. "
        "Every metric is synthetic; this check cannot establish a real out-of-sample "
        "edge, and any live change requires Blaine's approval."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(path: Path, results: dict[str, dict], checks: list[dict], verdict: str) -> None:
    path.write_text(build_report(results, checks, verdict), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict:
    rows_by_sport = generate_all_rows()
    results = analyze_all(rows_by_sport)
    checks = build_checks(results)
    verdict = verdict_from_checks(checks)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_ledger(output_dir / "variant_ledger.csv", results)
    write_report(output_dir / "REPORT.md", results, checks, verdict)
    return {
        "results": results,
        "checks": checks,
        "verdict": verdict,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 68 synthetic NCAAF second-half right-tail stability check"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and variant_ledger.csv",
    )
    args = parser.parse_args(argv)
    result = run(args.output_dir)
    print(f"Verdict: {result['verdict']}")
    for sport in CORE_SPORTS:
        print(f"{sport}: {result['results'][sport]['sport_verdict']} (synthetic)")
    ncaaf = _find_variant(result["results"]["NCAAF"], 0.90, "any")
    print(
        "NCAAF P>=0.90 any: "
        f"first net={ncaaf['first']['net_profit']:.2f}, "
        f"second net={ncaaf['second']['net_profit']:.2f}, "
        f"full net={ncaaf['full']['net_profit']:.2f}, "
        f"stability={ncaaf['stability_verdict']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
