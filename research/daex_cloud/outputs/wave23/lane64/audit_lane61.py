#!/usr/bin/env python3
"""Lane 64 independent synthetic audit of Lane 61 stability claims (research only)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
BANNED = ("SOCCER", "TENNIS", "UFC")
FIRST_HALF_END = date(2026, 10, 31)
TRAIN_LAST = date(2026, 11, 30)
HIST_FIRST = date(2026, 12, 1)
CUTOFF = date(2026, 12, 26)
HOLD_START = date(2026, 12, 27)
HOLD_END = date(2027, 2, 25)
FEE_RATE = 0.07
FULL_MIN_N = 200
HALF_MIN_N = 80
NOMINATE = "NOMINATE_FOR_FORWARD_PAPER_TEST"
KILL = "KILL"
SYN = "SYNTHETIC"
BASE = Path(__file__).resolve().parent
LEDGER = BASE / "variant_ledger.csv"
THRESHOLDS = (0.90, 0.93, 0.95)
SPREAD_CAPS = (None, 0.02)
LANE61_VERDICTS = {
    "NBA": NOMINATE,
    "NFL": NOMINATE,
    "NHL": KILL,
    "NCAAB": NOMINATE,
    "NCAAF": KILL,
    "MLB": NOMINATE,
}

COLUMNS = (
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
    "lane61_verdict",
    "verdict_matches_lane61",
    "hist_n",
    "hist_hits",
    "hist_net_profit",
    "hist_ece",
    "hist_brier",
    "synthetic_label",
)


@dataclass(frozen=True)
class Row:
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


def check_sport(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Sport must be text, got {value!r}")
    sport = value.strip().upper()
    if sport in CORE:
        return sport
    if sport in BANNED:
        raise ValueError(f"Banned sport: {sport}")
    raise ValueError(f"Unknown sport: {sport!r}")


def check_date(value: object) -> date:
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
        raise ValueError(f"Date must be date or ISO text: {value!r}")
    if HOLD_START <= day <= HOLD_END:
        raise ValueError(f"Holdout blocked: {day.isoformat()}")
    if day > CUTOFF:
        raise ValueError(f"After synthetic cutoff: {day.isoformat()}")
    return day


def phase_of(value: object) -> str:
    day = check_date(value)
    if day <= FIRST_HALF_END:
        return "first_half"
    if day <= TRAIN_LAST:
        return "second_half"
    if HIST_FIRST <= day <= CUTOFF:
        return "historical"
    raise ValueError(f"Date outside phases: {day.isoformat()}")


def check_price(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Price must be numeric dollars, got {value!r}")
    price = float(value)
    if not math.isfinite(price) or not 0.0 < price < 1.0:
        raise ValueError(f"Price out of range: {value!r}")
    return price


def check_hit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Outcome must be 0/1, got {value!r}")
    num = float(value)
    if not math.isfinite(num) or num not in (0.0, 1.0):
        raise ValueError(f"Outcome must be 0/1: {value!r}")
    return int(num)


def taker_fee(price: object) -> float:
    p = check_price(price)
    return FEE_RATE * p * (1.0 - p)


def yes_net_profit(outcome: object, price: object) -> float:
    hit = check_hit(outcome)
    p = check_price(price)
    return hit - p - taker_fee(p)


def check_row(row: Row) -> Row:
    check_sport(row.sport)
    check_date(row.date)
    if row.side != "YES":
        raise ValueError("Only YES supported")
    if row.leg_type != "player_prop":
        raise ValueError("Only player props supported")
    if not row.ticker.endswith("*PROT"):
        raise ValueError("YES player prop needs *PROT")
    p = check_price(row.p)
    if check_price(row.ask) != p:
        raise ValueError("ask must equal p")
    if isinstance(row.bid, bool) or not isinstance(row.bid, (int, float)):
        raise ValueError("bid must be numeric")
    bid = float(row.bid)
    if not math.isfinite(bid) or bid < 0.0 or bid >= p:
        raise ValueError("Invalid bid")
    if isinstance(row.spread_width, bool) or not isinstance(row.spread_width, (int, float)):
        raise ValueError("spread_width must be numeric")
    width = float(row.spread_width)
    if not math.isfinite(width) or width < 0.0:
        raise ValueError("Invalid spread_width")
    if abs((p - bid) - width) > 1e-9:
        raise ValueError("spread_width must equal ask-bid")
    check_hit(row.outcome_hit)
    return row


PLANS = {
    "NBA": {
        "first": (300, 291), "second": (300, 291), "hist": (180, 171),
        "p": (0.92, 0.94, 0.95, 0.96), "spread": (0.01, 0.02, 0.03, 0.04), "seed": 3,
    },
    "NFL": {
        "first": (300, 291), "second": (300, 291), "hist": (190, 181),
        "p": (0.91, 0.93, 0.95, 0.96), "spread": (0.01, 0.02, 0.04, 0.05), "seed": 13,
    },
    "NHL": {
        "first": (350, 319), "second": (350, 319), "hist": (200, 182),
        "p": (0.90, 0.91, 0.92), "spread": (0.01, 0.02, 0.03, 0.04), "seed": 23,
    },
    "NCAAB": {
        "first": (310, 301), "second": (310, 301), "hist": (190, 182),
        "p": (0.90, 0.93, 0.95, 0.96), "spread": (0.01, 0.03, 0.02, 0.05), "seed": 41,
    },
    "NCAAF": {
        "first": (320, 314), "second": (240, 216), "hist": (160, 154),
        "p": (0.90, 0.92, 0.94, 0.95, 0.96), "spread": (0.01, 0.02, 0.03, 0.04), "seed": 59,
    },
    "MLB": {
        "first": (300, 291), "second": (300, 291), "hist": (180, 172),
        "p": (0.91, 0.93, 0.95, 0.96), "spread": (0.02, 0.01, 0.03, 0.05), "seed": 73,
    },
}


def _make_rows(sport: str, plan: dict, phase: str) -> list[Row]:
    key = {"first_half": "first", "second_half": "second", "historical": "hist"}[phase]
    total, wins = plan[key]
    tag = {"first_half": "A", "second_half": "B", "historical": "H"}[phase]
    if phase == "first_half":
        start = date(2026, 8, 15)
        span = 78
    elif phase == "second_half":
        start = date(2026, 11, 1)
        span = 30
    else:
        start = HIST_FIRST
        span = 26
    out = []
    for i in range(total):
        p = round(float(plan["p"][i % len(plan["p"])]), 4)
        spread = float(plan["spread"][i % len(plan["spread"])])
        bid = round(max(0.0, p - spread), 4)
        hit = 1 if ((i * 53 + plan["seed"]) % total) < wins else 0
        day = (start + timedelta(days=(i * 11 + plan["seed"]) % span)).isoformat()
        out.append(
            Row(
                sport=sport,
                date=day,
                row_id=f"{tag}{i:04d}",
                ticker=f"KX{sport}-{tag}{i:04d}*PROT",
                side="YES",
                leg_type="player_prop",
                p=p,
                bid=bid,
                ask=p,
                spread_width=round(p - bid, 4),
                outcome_hit=hit,
            )
        )
    return out


def generate_rows() -> list[Row]:
    rows = []
    for sport in CORE:
        for phase in ("first_half", "second_half", "historical"):
            rows.extend(_make_rows(sport, PLANS[sport], phase))
    for row in rows:
        check_row(row)
    return rows


def ece_brier(rows: list[Row]) -> dict:
    n = len(rows)
    if n == 0:
        return {"ece": None, "brier": None}
    brier = sum((row.p - row.outcome_hit) ** 2 for row in rows) / n
    bins: dict[int, list[Row]] = {}
    for row in rows:
        k = min(9, max(0, int(row.p * 10)))
        bins.setdefault(k, []).append(row)
    ece = 0.0
    for group in bins.values():
        weight = len(group) / n
        mp = sum(r.p for r in group) / len(group)
        my = sum(r.outcome_hit for r in group) / len(group)
        ece += weight * abs(mp - my)
    return {"ece": ece, "brier": brier}


def variant_specs() -> list[dict]:
    specs = []
    for threshold in THRESHOLDS:
        for cap in SPREAD_CAPS:
            p_code = int(round(threshold * 100))
            cap_code = "ANY" if cap is None else f"LE_{int(round(cap * 100)):02d}"
            specs.append(
                {
                    "variant_id": f"P_GE_{p_code}_SPREAD_{cap_code}",
                    "min_p": threshold,
                    "spread_max": cap,
                }
            )
    return specs


def matches_variant(row: Row, min_p: float, spread_max: float | None) -> bool:
    if row.p + 1e-12 < min_p:
        return False
    if spread_max is not None and row.spread_width > spread_max + 1e-12:
        return False
    return True


def pick_rows(rows: list[Row], *, min_p: float, spread_max: float | None, phase: str) -> list[Row]:
    if phase == "train":
        keep = ("first_half", "second_half")
    else:
        keep = (phase,)
    return [
        row
        for row in rows
        if phase_of(row.date) in keep and matches_variant(row, min_p, spread_max)
    ]


def summarize(rows: list[Row]) -> dict:
    n = len(rows)
    if n == 0:
        return {
            "n": 0, "hits": 0, "hit_rate": None, "avg_p": None,
            "gross": 0.0, "fee_total": 0.0, "net": 0.0,
            "ece": None, "brier": None,
        }
    hits = sum(r.outcome_hit for r in rows)
    gross = sum(r.outcome_hit - r.p for r in rows)
    fee_total = sum(taker_fee(r.p) for r in rows)
    net = sum(yes_net_profit(r.outcome_hit, r.p) for r in rows)
    cal = ece_brier(rows)
    return {
        "n": n,
        "hits": hits,
        "hit_rate": hits / n,
        "avg_p": sum(r.p for r in rows) / n,
        "gross": gross,
        "fee_total": fee_total,
        "net": net,
        "ece": cal["ece"],
        "brier": cal["brier"],
    }


def judge_stability(full: dict, first: dict, second: dict) -> tuple[str, bool, bool, bool]:
    full_ok = full["n"] >= FULL_MIN_N and full["net"] > 0.0
    halves_n_ok = first["n"] >= HALF_MIN_N and second["n"] >= HALF_MIN_N
    halves_net_ok = first["net"] > 0.0 and second["net"] > 0.0
    if full_ok and halves_n_ok and halves_net_ok:
        return NOMINATE, full_ok, halves_n_ok, halves_net_ok
    return KILL, full_ok, halves_n_ok, halves_net_ok


def build_ledger(rows: list[Row]) -> tuple[list[dict], dict]:
    specs = variant_specs()
    overall = {}
    for sport in CORE:
        train = [r for r in rows if r.sport == sport and phase_of(r.date) != "historical"]
        cal = ece_brier(train)
        overall[sport] = {"n": len(train), "ece": cal["ece"], "brier": cal["brier"]}
    ledger = []
    sport_results = {}
    for sport in CORE:
        sport_rows = [r for r in rows if r.sport == sport]
        records = []
        verdicts = []
        for spec in specs:
            full = summarize(
                pick_rows(
                    sport_rows,
                    min_p=spec["min_p"],
                    spread_max=spec["spread_max"],
                    phase="train",
                )
            )
            first = summarize(
                pick_rows(
                    sport_rows,
                    min_p=spec["min_p"],
                    spread_max=spec["spread_max"],
                    phase="first_half",
                )
            )
            second = summarize(
                pick_rows(
                    sport_rows,
                    min_p=spec["min_p"],
                    spread_max=spec["spread_max"],
                    phase="second_half",
                )
            )
            hist = summarize(
                pick_rows(
                    sport_rows,
                    min_p=spec["min_p"],
                    spread_max=spec["spread_max"],
                    phase="historical",
                )
            )
            verdict, full_ok, halves_n_ok, halves_net_ok = judge_stability(
                full, first, second
            )
            verdicts.append(verdict)
            records.append(
                {
                    "sport": sport,
                    "variant_id": spec["variant_id"],
                    "min_p": spec["min_p"],
                    "spread_max": spec["spread_max"],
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
                    "sport_train_n": overall[sport]["n"],
                    "sport_train_ece": overall[sport]["ece"],
                    "sport_train_brier": overall[sport]["brier"],
                    "hist_n": hist["n"],
                    "hist_hits": hist["hits"],
                    "hist_net_profit": hist["net"],
                    "hist_ece": hist["ece"],
                    "hist_brier": hist["brier"],
                    "synthetic_label": SYN,
                }
            )
        sport_verdict = NOMINATE if NOMINATE in verdicts else KILL
        sport_results[sport] = sport_verdict
        for rec in records:
            rec["sport_stability_verdict"] = sport_verdict
            rec["lane61_verdict"] = LANE61_VERDICTS[sport]
            rec["verdict_matches_lane61"] = sport_verdict == LANE61_VERDICTS[sport]
            ledger.append(rec)
    disputed = [s for s in CORE if sport_results[s] != LANE61_VERDICTS[s]]
    if not disputed:
        overall_verdict = "REPRODUCED"
    elif len(disputed) == len(CORE) and all(
        sport_results[s] != LANE61_VERDICTS[s] for s in CORE
    ):
        overall_verdict = "DISPUTED"
    else:
        overall_verdict = "PARTIAL"
    assessment = {
        "verdict": overall_verdict,
        "sport_results": sport_results,
        "disputed": disputed,
        "ledger_rows": len(ledger),
    }
    return ledger, assessment


def write_ledger(path: Path, ledger: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ledger)


def main() -> None:
    rows = generate_rows()
    ledger, assessment = build_ledger(rows)
    write_ledger(LEDGER, ledger)
    print("SYNTHETIC Lane 64 audit of Lane 61 (research only)")
    print(f"Rows={len(rows)} ledger_rows={len(ledger)}")
    for sport in CORE:
        rec = next(r for r in ledger if r["sport"] == sport)
        print(
            f"{sport}: n={rec['sport_train_n']} ece={rec['sport_train_ece']:.6f} "
            f"brier={rec['sport_train_brier']:.6f} "
            f"stability={rec['sport_stability_verdict']} "
            f"lane61={rec['lane61_verdict']} match={rec['verdict_matches_lane61']}"
        )
    print(f"Disputed sports: {assessment['disputed']}")
    print(f"Verdict: {assessment['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
