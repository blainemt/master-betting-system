#!/usr/bin/env python3
"""Lane 55 independent synthetic calibration and right-tail recheck (research only)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
TRAIN_END = date(2026, 11, 30)
HIST_START = date(2026, 12, 1)
MAX_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 27)
HOLDOUT_END = date(2027, 2, 25)
FEE_RATE = 0.07
MIN_TRAIN_N = 200
NOMINATE = "NOMINATE_FOR_FORWARD_PAPER_TEST"
KILL = "KILL"
SYNTHETIC = "SYNTHETIC"
OUT_DIR = Path(__file__).resolve().parent
LEDGER_PATH = OUT_DIR / "variant_ledger.csv"
THRESHOLDS = (0.90, 0.93, 0.95)
SPREAD_CAPS = (None, 0.02)
EXPECTED_LANE49 = {
    "NBA": NOMINATE,
    "NFL": NOMINATE,
    "NHL": KILL,
    "NCAAB": NOMINATE,
    "NCAAF": NOMINATE,
    "MLB": NOMINATE,
}

LEDGER_FIELDS = (
    "sport",
    "variant_id",
    "min_p",
    "spread_max",
    "train_n",
    "train_hits",
    "train_hit_rate",
    "train_avg_p",
    "train_fee_drag",
    "train_gross_profit",
    "train_fee_adjusted_net_profit",
    "train_ece",
    "train_brier",
    "train_variant_verdict",
    "train_gross_variant_verdict",
    "sport_train_n",
    "sport_train_ece",
    "sport_train_brier",
    "sport_train_net_verdict",
    "sport_train_gross_verdict",
    "fee_changes_sport_verdict",
    "hist_n",
    "hist_hits",
    "hist_hit_rate",
    "hist_avg_p",
    "hist_gross_profit",
    "hist_fee_adjusted_net_profit",
    "hist_ece",
    "hist_brier",
    "synthetic_label",
)


@dataclass(frozen=True)
class Row:
    sport: str
    date: str
    split: str
    row_id: str
    ticker: str
    side: str
    leg_type: str
    predicted_probability: float
    bid: float
    ask: float
    spread_width: float
    outcome_hit: int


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
        day = value
    elif isinstance(value, str):
        try:
            day = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Invalid date: {value!r}") from exc
        if day.isoformat() != value:
            raise ValueError(f"Non-canonical date: {value!r}")
    else:
        raise ValueError(f"Date must be date or ISO string, got {value!r}")
    if HOLDOUT_START <= day <= HOLDOUT_END:
        raise ValueError(f"Holdout date rejected: {day.isoformat()}")
    if day > MAX_DATE:
        raise ValueError(f"Date after synthetic cutoff rejected: {day.isoformat()}")
    return day


def split_for_date(value: object) -> str:
    day = validate_date(value)
    if day <= TRAIN_END:
        return "train"
    if HIST_START <= day <= MAX_DATE:
        return "historical"
    raise ValueError(f"Date outside allowed windows: {day.isoformat()}")


def validate_price(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Price must be numeric dollars, got {value!r}")
    price = float(value)
    if not math.isfinite(price) or not 0.0 < price < 1.0:
        raise ValueError(f"Price must be finite in (0, 1), got {value!r}")
    return price


def validate_hit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"outcome_hit must be 0 or 1, got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric not in (0.0, 1.0):
        raise ValueError(f"outcome_hit must be 0 or 1, got {value!r}")
    return int(numeric)


def taker_fee(price: object) -> float:
    """Fee in dollars per $1-notional contract: 0.07 * P * (1 - P)."""
    p = validate_price(price)
    return FEE_RATE * p * (1.0 - p)


def yes_net_profit(outcome_hit: object, price: object) -> float:
    """YES profit per $1 notional in dollars: outcome_hit - P - fee (no x100)."""
    hit = validate_hit(outcome_hit)
    p = validate_price(price)
    return hit - p - taker_fee(p)


def validate_row(row: Row) -> Row:
    validate_sport(row.sport)
    expected_split = split_for_date(row.date)
    if row.split != expected_split:
        raise ValueError(f"Split mismatch: {row.split!r} vs {expected_split!r}")
    if row.side != "YES":
        raise ValueError(f"Only YES rows are supported, got {row.side!r}")
    if row.leg_type != "player_prop":
        raise ValueError(f"Unexpected leg type: {row.leg_type!r}")
    if not row.ticker.endswith("*PROT"):
        raise ValueError(f"YES player prop ticker must end *PROT: {row.ticker!r}")
    p = validate_price(row.predicted_probability)
    validate_price(row.ask)
    if row.ask != p:
        raise ValueError("Synthetic ask must equal synthetic predicted probability")
    if isinstance(row.bid, bool) or not isinstance(row.bid, (int, float)):
        raise ValueError("bid must be numeric")
    if not math.isfinite(float(row.bid)) or float(row.bid) < 0.0 or float(row.bid) >= float(row.ask):
        raise ValueError(f"Invalid bid: {row.bid!r}")
    if isinstance(row.spread_width, bool) or not isinstance(row.spread_width, (int, float)):
        raise ValueError("spread_width must be numeric")
    width = float(row.spread_width)
    if not math.isfinite(width) or width < 0.0:
        raise ValueError(f"Invalid spread_width: {row.spread_width!r}")
    if abs((float(row.ask) - float(row.bid)) - width) > 1e-9:
        raise ValueError("spread_width must equal ask - bid")
    validate_hit(row.outcome_hit)
    return row


SPORT_SETTINGS = {
    "NBA": {
        "n_train": 800, "hits_train": 768, "n_hist": 260, "hits_hist": 247,
        "p_cycle": (0.92, 0.93, 0.94, 0.95, 0.96),
        "spread_cycle": (0.01, 0.02, 0.03, 0.04), "offset": 11,
    },
    "NFL": {
        "n_train": 720, "hits_train": 691, "n_hist": 240, "hits_hist": 230,
        "p_cycle": (0.91, 0.93, 0.94, 0.95, 0.96),
        "spread_cycle": (0.01, 0.02, 0.03, 0.05), "offset": 29,
    },
    "NHL": {
        "n_train": 900, "hits_train": 821, "n_hist": 300, "hits_hist": 273,
        "p_cycle": (0.90, 0.91, 0.92),
        "spread_cycle": (0.01, 0.02, 0.03, 0.04), "offset": 47,
    },
    "NCAAB": {
        "n_train": 760, "hits_train": 737, "n_hist": 250, "hits_hist": 240,
        "p_cycle": (0.90, 0.93, 0.95, 0.96),
        "spread_cycle": (0.01, 0.02, 0.04, 0.06), "offset": 61,
    },
    "NCAAF": {
        "n_train": 700, "hits_train": 679, "n_hist": 230, "hits_hist": 220,
        "p_cycle": (0.90, 0.92, 0.94, 0.95, 0.96),
        "spread_cycle": (0.01, 0.03, 0.02, 0.04), "offset": 83,
    },
    "MLB": {
        "n_train": 680, "hits_train": 660, "n_hist": 220, "hits_hist": 212,
        "p_cycle": (0.91, 0.93, 0.95, 0.96),
        "spread_cycle": (0.02, 0.01, 0.03, 0.05), "offset": 97,
    },
}


def _iso_date(index: int, offset: int, historical: bool) -> str:
    if historical:
        base = HIST_START
        span = 26
    else:
        base = date(2026, 10, 1)
        span = 61
    return (base + timedelta(days=(index * 11 + offset) % span)).isoformat()


def _make_rows(sport: str, settings: dict) -> list[Row]:
    rows: list[Row] = []
    for historical in (False, True):
        total = settings["n_hist"] if historical else settings["n_train"]
        hits = settings["hits_hist"] if historical else settings["hits_train"]
        prefix = "H" if historical else "T"
        for index in range(total):
            p_value = settings["p_cycle"][index % len(settings["p_cycle"])]
            spread = settings["spread_cycle"][index % len(settings["spread_cycle"])]
            ask = round(float(p_value), 4)
            bid = round(max(0.0, ask - float(spread)), 4)
            outcome = 1 if ((index * 37 + settings["offset"]) % total) < hits else 0
            rows.append(
                Row(
                    sport=sport,
                    date=_iso_date(index, settings["offset"], historical),
                    split="historical" if historical else "train",
                    row_id=f"{prefix}{index:04d}",
                    ticker=f"KX{sport}-{prefix}{index:04d}*PROT",
                    side="YES",
                    leg_type="player_prop",
                    predicted_probability=ask,
                    bid=bid,
                    ask=ask,
                    spread_width=round(ask - bid, 4),
                    outcome_hit=outcome,
                )
            )
    return rows


def generate_rows() -> list[Row]:
    rows: list[Row] = []
    for sport in CORE_SPORTS:
        rows.extend(_make_rows(sport, SPORT_SETTINGS[sport]))
    for row in rows:
        validate_row(row)
    return rows


def calibration_metrics(rows: list[Row]) -> dict:
    n = len(rows)
    if n == 0:
        return {"ece": None, "brier": None}
    brier = sum(
        (row.predicted_probability - row.outcome_hit) ** 2 for row in rows
    ) / n
    bins: dict[int, list[Row]] = {}
    for row in rows:
        index = min(9, max(0, int(row.predicted_probability * 10)))
        bins.setdefault(index, []).append(row)
    ece = 0.0
    for group in bins.values():
        weight = len(group) / n
        mean_p = sum(row.predicted_probability for row in group) / len(group)
        mean_y = sum(row.outcome_hit for row in group) / len(group)
        ece += weight * abs(mean_p - mean_y)
    return {"ece": ece, "brier": brier}


def variant_definitions() -> list[dict]:
    variants = []
    for threshold in THRESHOLDS:
        for cap in SPREAD_CAPS:
            threshold_code = f"{int(round(threshold * 100)):03d}"
            spread_code = "ANY" if cap is None else f"LE_{int(round(cap * 100)):03d}"
            variants.append(
                {
                    "variant_id": f"P_GE_{threshold_code}_SPREAD_{spread_code}",
                    "min_p": threshold,
                    "spread_max": cap,
                }
            )
    return variants


def select_rows(
    rows: list[Row], *, min_p: float, spread_max: float | None, split: str
) -> list[Row]:
    selected = []
    for row in rows:
        if row.split != split:
            continue
        if row.predicted_probability + 1e-12 < min_p:
            continue
        if spread_max is not None and row.spread_width > spread_max + 1e-12:
            continue
        selected.append(row)
    return selected


def summarize_selection(rows: list[Row]) -> dict:
    n = len(rows)
    if n == 0:
        return {
            "n": 0, "hits": 0, "hit_rate": None, "avg_p": None,
            "fee_drag": 0.0, "gross_profit": 0.0, "net_profit": 0.0,
            "ece": None, "brier": None,
        }
    hits = sum(row.outcome_hit for row in rows)
    gross = sum(row.outcome_hit - row.predicted_probability for row in rows)
    fee_drag = sum(taker_fee(row.predicted_probability) for row in rows)
    net = sum(
        yes_net_profit(row.outcome_hit, row.predicted_probability) for row in rows
    )
    calibration = calibration_metrics(rows)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hits / n,
        "avg_p": sum(row.predicted_probability for row in rows) / n,
        "fee_drag": fee_drag,
        "gross_profit": gross,
        "net_profit": net,
        "ece": calibration["ece"],
        "brier": calibration["brier"],
    }


def verdict_for_summary(summary: dict, *, use_net: bool = True) -> str:
    profit = summary["net_profit"] if use_net else summary["gross_profit"]
    if summary["n"] >= MIN_TRAIN_N and profit > 0.0:
        return NOMINATE
    return KILL


def build_ledger(rows: list[Row]) -> tuple[list[dict], dict]:
    variants = variant_definitions()
    sport_train_cal = {}
    sport_train_n = {}
    for sport in CORE_SPORTS:
        train_rows = [row for row in rows if row.sport == sport and row.split == "train"]
        sport_train_n[sport] = len(train_rows)
        sport_train_cal[sport] = calibration_metrics(train_rows)
    ledger: list[dict] = []
    variant_verdicts: dict[str, list[str]] = {sport: [] for sport in CORE_SPORTS}
    gross_verdicts: dict[str, list[str]] = {sport: [] for sport in CORE_SPORTS}
    for sport in CORE_SPORTS:
        sport_rows = [row for row in rows if row.sport == sport]
        sport_ledger_rows = []
        for variant in variants:
            train_selected = select_rows(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                split="train",
            )
            hist_selected = select_rows(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                split="historical",
            )
            train_summary = summarize_selection(train_selected)
            hist_summary = summarize_selection(hist_selected)
            train_verdict = verdict_for_summary(train_summary, use_net=True)
            gross_verdict = verdict_for_summary(train_summary, use_net=False)
            variant_verdicts[sport].append(train_verdict)
            gross_verdicts[sport].append(gross_verdict)
            sport_ledger_rows.append(
                {
                    "sport": sport,
                    "variant_id": variant["variant_id"],
                    "min_p": variant["min_p"],
                    "spread_max": variant["spread_max"],
                    "train_n": train_summary["n"],
                    "train_hits": train_summary["hits"],
                    "train_hit_rate": train_summary["hit_rate"],
                    "train_avg_p": train_summary["avg_p"],
                    "train_fee_drag": train_summary["fee_drag"],
                    "train_gross_profit": train_summary["gross_profit"],
                    "train_fee_adjusted_net_profit": train_summary["net_profit"],
                    "train_ece": train_summary["ece"],
                    "train_brier": train_summary["brier"],
                    "train_variant_verdict": train_verdict,
                    "train_gross_variant_verdict": gross_verdict,
                    "sport_train_n": sport_train_n[sport],
                    "sport_train_ece": sport_train_cal[sport]["ece"],
                    "sport_train_brier": sport_train_cal[sport]["brier"],
                    "hist_n": hist_summary["n"],
                    "hist_hits": hist_summary["hits"],
                    "hist_hit_rate": hist_summary["hit_rate"],
                    "hist_avg_p": hist_summary["avg_p"],
                    "hist_gross_profit": hist_summary["gross_profit"],
                    "hist_fee_adjusted_net_profit": hist_summary["net_profit"],
                    "hist_ece": hist_summary["ece"],
                    "hist_brier": hist_summary["brier"],
                    "synthetic_label": SYNTHETIC,
                }
            )
        net_sport_verdict = NOMINATE if NOMINATE in variant_verdicts[sport] else KILL
        gross_sport_verdict = NOMINATE if NOMINATE in gross_verdicts[sport] else KILL
        for row in sport_ledger_rows:
            row["sport_train_net_verdict"] = net_sport_verdict
            row["sport_train_gross_verdict"] = gross_sport_verdict
            row["fee_changes_sport_verdict"] = net_sport_verdict != gross_sport_verdict
            ledger.append(row)
    assessment = assess_ledger(ledger)
    return ledger, assessment


def assess_ledger(ledger: list[dict]) -> dict:
    by_sport = {sport: [] for sport in CORE_SPORTS}
    for row in ledger:
        by_sport[row["sport"]].append(row)
    sport_verdicts = {}
    gross_verdicts = {}
    matches = {}
    fee_changes = {}
    for sport in CORE_SPORTS:
        rows = by_sport[sport]
        verds = {row["sport_train_net_verdict"] for row in rows}
        gross = {row["sport_train_gross_verdict"] for row in rows}
        if len(verds) != 1 or len(gross) != 1:
            raise AssertionError("Inconsistent sport verdict across variants")
        net_verdict = next(iter(verds))
        gross_verdict = next(iter(gross))
        sport_verdicts[sport] = net_verdict
        gross_verdicts[sport] = gross_verdict
        matches[sport] = net_verdict == EXPECTED_LANE49[sport]
        fee_changes[sport] = net_verdict != gross_verdict
    match_count = sum(1 for value in matches.values() if value)
    if match_count == len(CORE_SPORTS):
        verdict = "REPRODUCED"
    elif match_count == 0:
        verdict = "DISPUTED"
    else:
        verdict = "PARTIAL"
    return {
        "verdict": verdict,
        "sport_verdicts": sport_verdicts,
        "gross_verdicts": gross_verdicts,
        "matches": matches,
        "disputed_sports": [s for s in CORE_SPORTS if not matches[s]],
        "fee_changes": fee_changes,
        "fee_changed_sports": [s for s in CORE_SPORTS if fee_changes[s]],
        "ledger_rows": len(ledger),
        "variants_per_sport": {
            sport: len(by_sport[sport]) for sport in CORE_SPORTS
        },
    }


def write_ledger(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = generate_rows()
    ledger, assessment = build_ledger(rows)
    write_ledger(LEDGER_PATH, ledger)
    print("SYNTHETIC Lane 55 calibration/right-tail recheck (research only)")
    print(f"Generated {len(rows)} synthetic rows; wrote {len(ledger)} ledger rows")
    for sport in CORE_SPORTS:
        sample = next(row for row in ledger if row["sport"] == sport)
        print(
            f"{sport}: train_n={sample['sport_train_n']} "
            f"train_ece={sample['sport_train_ece']:.6f} "
            f"train_brier={sample['sport_train_brier']:.6f} "
            f"net_verdict={sample['sport_train_net_verdict']} "
            f"gross_verdict={sample['sport_train_gross_verdict']} "
            f"fee_changes={sample['fee_changes_sport_verdict']}"
        )
    print(f"Fee changed sports: {assessment['fee_changed_sports']}")
    print(f"Disputed sports: {assessment['disputed_sports']}")
    print(f"Verdict: {assessment['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
