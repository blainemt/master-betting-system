#!/usr/bin/env python3
"""Lane 61 standalone synthetic right-tail breakout stability check (research only)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
BANNED = ("SOCCER", "TENNIS", "UFC")
SPLIT_FIRST_END = date(2026, 10, 31)
TRAIN_END = date(2026, 11, 30)
HIST_START = date(2026, 12, 1)
LAST_SYNTH_DATE = date(2026, 12, 26)
HOLD_START = date(2026, 12, 27)
HOLD_END = date(2027, 2, 25)
FEE_RATE = 0.07
MIN_FULL_N = 200
MIN_HALF_N = 80
NOMINATE = "NOMINATE_FOR_FORWARD_PAPER_TEST"
KILL = "KILL"
SYNTHETIC = "SYNTHETIC"
OUT_DIR = Path(__file__).resolve().parent
LEDGER_PATH = OUT_DIR / "variant_ledger.csv"
THRESHOLDS = (0.90, 0.93, 0.95)
SPREAD_CAPS = (None, 0.02)
EARLIER_PATTERN = {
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
    "train_gross_profit",
    "train_fee_total",
    "train_net_profit",
    "train_ece",
    "train_brier",
    "first_half_n",
    "first_half_net_profit",
    "second_half_n",
    "second_half_net_profit",
    "full_n_ok",
    "halves_n_ok",
    "halves_net_ok",
    "variant_verdict",
    "sport_train_n",
    "sport_train_ece",
    "sport_train_brier",
    "sport_stability_verdict",
    "earlier_pattern_verdict",
    "sport_verdict_changed",
    "hist_n",
    "hist_hits",
    "hist_net_profit",
    "hist_ece",
    "hist_brier",
    "synthetic_label",
)


@dataclass(frozen=True)
class LegRow:
    sport: str
    date: str
    row_id: str
    ticker: str
    side: str
    leg_type: str
    p: float
    bid: float
    ask: float
    spread_width: float
    outcome_hit: int


def validate_sport(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Sport must be text, got {value!r}")
    sport = value.strip().upper()
    if sport in SPORTS:
        return sport
    if sport in BANNED:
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
    if HOLD_START <= day <= HOLD_END:
        raise ValueError(f"Holdout date rejected: {day.isoformat()}")
    if day > LAST_SYNTH_DATE:
        raise ValueError(f"After synthetic cutoff: {day.isoformat()}")
    return day


def window_of(value: object) -> str:
    day = validate_date(value)
    if day <= SPLIT_FIRST_END:
        return "first_half"
    if day <= TRAIN_END:
        return "second_half"
    if HIST_START <= day <= LAST_SYNTH_DATE:
        return "historical"
    raise ValueError(f"Date outside windows: {day.isoformat()}")


def validate_price(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Price must be numeric dollars, got {value!r}")
    price = float(value)
    if not math.isfinite(price) or not 0.0 < price < 1.0:
        raise ValueError(f"Price must be finite in (0, 1), got {value!r}")
    return price


def validate_hit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"outcome_hit must be 0/1, got {value!r}")
    num = float(value)
    if not math.isfinite(num) or num not in (0.0, 1.0):
        raise ValueError(f"outcome_hit must be 0/1, got {value!r}")
    return int(num)


def taker_fee(price: object) -> float:
    p = validate_price(price)
    return FEE_RATE * p * (1.0 - p)


def yes_profit(outcome: object, price: object) -> float:
    hit = validate_hit(outcome)
    p = validate_price(price)
    return hit - p - taker_fee(p)


def validate_row(row: LegRow) -> LegRow:
    validate_sport(row.sport)
    validate_date(row.date)
    if row.side != "YES":
        raise ValueError("Only YES rows supported")
    if row.leg_type != "player_prop":
        raise ValueError("Only player props supported")
    if not row.ticker.endswith("*PROT"):
        raise ValueError("YES player prop ticker must end *PROT")
    p = validate_price(row.p)
    ask = validate_price(row.ask)
    if p != ask:
        raise ValueError("ask must equal p")
    if isinstance(row.bid, bool) or not isinstance(row.bid, (int, float)):
        raise ValueError("bid must be numeric")
    bid = float(row.bid)
    if not math.isfinite(bid) or bid < 0.0 or bid >= p:
        raise ValueError(f"Invalid bid: {row.bid!r}")
    if isinstance(row.spread_width, bool) or not isinstance(row.spread_width, (int, float)):
        raise ValueError("spread_width must be numeric")
    width = float(row.spread_width)
    if not math.isfinite(width) or width < 0.0:
        raise ValueError(f"Invalid spread_width: {row.spread_width!r}")
    if abs((p - bid) - width) > 1e-9:
        raise ValueError("spread_width must equal ask - bid")
    validate_hit(row.outcome_hit)
    return row


SYNTH_PLANS = {
    "NBA": {
        "first": (360, 349), "second": (360, 349), "hist": (220, 210),
        "p_vals": (0.92, 0.93, 0.94, 0.95, 0.96),
        "spreads": (0.01, 0.02, 0.03, 0.04), "seed": 7,
    },
    "NFL": {
        "first": (340, 329), "second": (340, 329), "hist": (210, 202),
        "p_vals": (0.91, 0.93, 0.94, 0.95, 0.96),
        "spreads": (0.01, 0.02, 0.03, 0.05), "seed": 19,
    },
    "NHL": {
        "first": (400, 365), "second": (400, 365), "hist": (260, 237),
        "p_vals": (0.90, 0.91, 0.92),
        "spreads": (0.01, 0.02, 0.03, 0.04), "seed": 37,
    },
    "NCAAB": {
        "first": (360, 349), "second": (360, 349), "hist": (230, 222),
        "p_vals": (0.90, 0.93, 0.95, 0.96),
        "spreads": (0.01, 0.03, 0.02, 0.05), "seed": 53,
    },
    "NCAAF": {
        "first": (400, 392), "second": (300, 270), "hist": (200, 192),
        "p_vals": (0.90, 0.92, 0.94, 0.95, 0.96),
        "spreads": (0.01, 0.02, 0.03, 0.04), "seed": 67,
    },
    "MLB": {
        "first": (340, 329), "second": (340, 329), "hist": (200, 192),
        "p_vals": (0.91, 0.93, 0.95, 0.96),
        "spreads": (0.02, 0.01, 0.03, 0.05), "seed": 79,
    },
}


def _make_window_rows(sport: str, plan: dict, window: str) -> list[LegRow]:
    key = {"first_half": "first", "second_half": "second", "historical": "hist"}[window]
    total, wins = plan[key]
    tag = {"first_half": "F", "second_half": "S", "historical": "H"}[window]
    if window == "first_half":
        base = date(2026, 9, 1)
        span = 61
    elif window == "second_half":
        base = date(2026, 11, 1)
        span = 30
    else:
        base = HIST_START
        span = 26
    rows = []
    for idx in range(total):
        p = round(float(plan["p_vals"][idx % len(plan["p_vals"])]), 4)
        spread = float(plan["spreads"][idx % len(plan["spreads"])])
        bid = round(max(0.0, p - spread), 4)
        hit = 1 if ((idx * 53 + plan["seed"]) % total) < wins else 0
        day = (base + timedelta(days=(idx * 13 + plan["seed"]) % span)).isoformat()
        rows.append(
            LegRow(
                sport=sport,
                date=day,
                row_id=f"{tag}{idx:04d}",
                ticker=f"KX{sport}-{tag}{idx:04d}*PROT",
                side="YES",
                leg_type="player_prop",
                p=p,
                bid=bid,
                ask=p,
                spread_width=round(p - bid, 4),
                outcome_hit=hit,
            )
        )
    return rows


def generate_rows() -> list[LegRow]:
    rows = []
    for sport in SPORTS:
        plan = SYNTH_PLANS[sport]
        for window in ("first_half", "second_half", "historical"):
            rows.extend(_make_window_rows(sport, plan, window))
    for row in rows:
        validate_row(row)
    return rows


def calibration(rows: list[LegRow]) -> dict:
    n = len(rows)
    if n == 0:
        return {"ece": None, "brier": None}
    brier = sum((row.p - row.outcome_hit) ** 2 for row in rows) / n
    buckets: dict[int, list[LegRow]] = {}
    for row in rows:
        idx = min(9, max(0, int(row.p * 10)))
        buckets.setdefault(idx, []).append(row)
    ece = 0.0
    for group in buckets.values():
        share = len(group) / n
        mean_p = sum(row.p for row in group) / len(group)
        mean_y = sum(row.outcome_hit for row in group) / len(group)
        ece += share * abs(mean_p - mean_y)
    return {"ece": ece, "brier": brier}


def variant_defs() -> list[dict]:
    defs = []
    for threshold in THRESHOLDS:
        for cap in SPREAD_CAPS:
            p_code = int(round(threshold * 100))
            cap_code = "ANY" if cap is None else f"LE_{int(round(cap * 100)):02d}"
            defs.append(
                {
                    "variant_id": f"P_GE_{p_code}_SPREAD_{cap_code}",
                    "min_p": threshold,
                    "spread_max": cap,
                }
            )
    return defs


def in_variant(row: LegRow, min_p: float, spread_max: float | None) -> bool:
    if row.p + 1e-12 < min_p:
        return False
    if spread_max is not None and row.spread_width > spread_max + 1e-12:
        return False
    return True


def select_variant(rows: list[LegRow], *, min_p: float, spread_max: float | None, window: str) -> list[LegRow]:
    if window == "train":
        allowed = ("first_half", "second_half")
    else:
        allowed = (window,)
    return [
        row
        for row in rows
        if window_of(row.date) in allowed and in_variant(row, min_p, spread_max)
    ]


def summarize(rows: list[LegRow]) -> dict:
    n = len(rows)
    if n == 0:
        return {
            "n": 0, "hits": 0, "hit_rate": None, "avg_p": None,
            "gross": 0.0, "fee_total": 0.0, "net": 0.0,
            "ece": None, "brier": None,
        }
    hits = sum(row.outcome_hit for row in rows)
    gross = sum(row.outcome_hit - row.p for row in rows)
    fee_total = sum(taker_fee(row.p) for row in rows)
    net = sum(yes_profit(row.outcome_hit, row.p) for row in rows)
    cal = calibration(rows)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hits / n,
        "avg_p": sum(row.p for row in rows) / n,
        "gross": gross,
        "fee_total": fee_total,
        "net": net,
        "ece": cal["ece"],
        "brier": cal["brier"],
    }


def stability_verdict(full: dict, first: dict, second: dict) -> tuple[str, bool, bool, bool]:
    full_ok = full["n"] >= MIN_FULL_N and full["net"] > 0.0
    halves_n_ok = first["n"] >= MIN_HALF_N and second["n"] >= MIN_HALF_N
    halves_net_ok = first["net"] > 0.0 and second["net"] > 0.0
    if full_ok and halves_n_ok and halves_net_ok:
        return NOMINATE, full_ok, halves_n_ok, halves_net_ok
    return KILL, full_ok, halves_n_ok, halves_net_ok


def compare_pattern(current: dict) -> dict:
    changed = [sport for sport in SPORTS if current[sport] != EARLIER_PATTERN[sport]]
    if not changed:
        verdict = "REPRODUCED"
    elif len(changed) == len(SPORTS) and all(
        current[sport] != EARLIER_PATTERN[sport] for sport in SPORTS
    ):
        verdict = "DISPUTED"
    else:
        verdict = "PARTIAL"
    return {
        "verdict": verdict,
        "changed_sports": changed,
        "current": current,
        "earlier": dict(EARLIER_PATTERN),
    }


def build_ledger(rows: list[LegRow]) -> tuple[list[dict], dict]:
    definitions = variant_defs()
    sport_cal = {}
    sport_n = {}
    for sport in SPORTS:
        train_rows = [
            r for r in rows if r.sport == sport and window_of(r.date) != "historical"
        ]
        sport_n[sport] = len(train_rows)
        sport_cal[sport] = calibration(train_rows)
    ledger = []
    for sport in SPORTS:
        sport_rows = [r for r in rows if r.sport == sport]
        sport_variant_verdicts = []
        records = []
        for variant in definitions:
            full_rows = select_variant(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                window="train",
            )
            first_rows = select_variant(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                window="first_half",
            )
            second_rows = select_variant(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                window="second_half",
            )
            hist_rows = select_variant(
                sport_rows,
                min_p=variant["min_p"],
                spread_max=variant["spread_max"],
                window="historical",
            )
            full = summarize(full_rows)
            first = summarize(first_rows)
            second = summarize(second_rows)
            hist = summarize(hist_rows)
            verdict, full_ok, halves_n_ok, halves_net_ok = stability_verdict(
                full, first, second
            )
            sport_variant_verdicts.append(verdict)
            records.append(
                {
                    "sport": sport,
                    "variant_id": variant["variant_id"],
                    "min_p": variant["min_p"],
                    "spread_max": variant["spread_max"],
                    "train_n": full["n"],
                    "train_hits": full["hits"],
                    "train_hit_rate": full["hit_rate"],
                    "train_avg_p": full["avg_p"],
                    "train_gross_profit": full["gross"],
                    "train_fee_total": full["fee_total"],
                    "train_net_profit": full["net"],
                    "train_ece": full["ece"],
                    "train_brier": full["brier"],
                    "first_half_n": first["n"],
                    "first_half_net_profit": first["net"],
                    "second_half_n": second["n"],
                    "second_half_net_profit": second["net"],
                    "full_n_ok": full_ok,
                    "halves_n_ok": halves_n_ok,
                    "halves_net_ok": halves_net_ok,
                    "variant_verdict": verdict,
                    "sport_train_n": sport_n[sport],
                    "sport_train_ece": sport_cal[sport]["ece"],
                    "sport_train_brier": sport_cal[sport]["brier"],
                    "hist_n": hist["n"],
                    "hist_hits": hist["hits"],
                    "hist_net_profit": hist["net"],
                    "hist_ece": hist["ece"],
                    "hist_brier": hist["brier"],
                    "synthetic_label": SYNTHETIC,
                }
            )
        sport_verdict = (
            NOMINATE if NOMINATE in sport_variant_verdicts else KILL
        )
        for rec in records:
            rec["sport_stability_verdict"] = sport_verdict
            rec["earlier_pattern_verdict"] = EARLIER_PATTERN[sport]
            rec["sport_verdict_changed"] = sport_verdict != EARLIER_PATTERN[sport]
            ledger.append(rec)
    current = {
        sport: next(r for r in ledger if r["sport"] == sport)[
            "sport_stability_verdict"
        ]
        for sport in SPORTS
    }
    assessment = compare_pattern(current)
    return ledger, assessment


def write_ledger(path: Path, ledger: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ledger)


def main() -> None:
    rows = generate_rows()
    ledger, assessment = build_ledger(rows)
    write_ledger(LEDGER_PATH, ledger)
    print("SYNTHETIC Lane 61 right-tail breakout stability (research only)")
    print(f"Generated {len(rows)} synthetic rows; wrote {len(ledger)} ledger rows")
    for sport in SPORTS:
        rec = next(r for r in ledger if r["sport"] == sport)
        print(
            f"{sport}: n={rec['sport_train_n']} ece={rec['sport_train_ece']:.6f} "
            f"brier={rec['sport_train_brier']:.6f} "
            f"stability={rec['sport_stability_verdict']} "
            f"changed={rec['sport_verdict_changed']}"
        )
    print(f"Changed sports: {assessment['changed_sports']}")
    print(f"Verdict: {assessment['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
