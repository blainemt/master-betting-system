#!/usr/bin/env python3
"""Lane 58 independent synthetic audit of Lane 55 calibration claims (research only)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
BANNED_SPORTS = ("SOCCER", "TENNIS", "UFC")
TRAIN_LAST = date(2026, 11, 30)
HIST_FIRST = date(2026, 12, 1)
SYNTH_LAST = date(2026, 12, 26)
HOLD_FIRST = date(2026, 12, 27)
HOLD_LAST = date(2027, 2, 25)
TAKER_RATE = 0.07
MIN_N = 200
NOMINATE = "NOMINATE_FOR_FORWARD_PAPER_TEST"
KILL = "KILL"
SYNTH = "SYNTHETIC"
ROOT = Path(__file__).resolve().parent
LEDGER = ROOT / "variant_ledger.csv"
THRESHOLDS = (0.90, 0.93, 0.95)
SPREAD_LIMITS = (None, 0.02)
LANE55_TARGET = {
    "NBA": NOMINATE,
    "NFL": NOMINATE,
    "NHL": KILL,
    "NCAAB": NOMINATE,
    "NCAAF": NOMINATE,
    "MLB": NOMINATE,
}

OUTPUT_COLUMNS = (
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
    "train_verdict",
    "train_gross_verdict",
    "sport_train_n",
    "sport_train_ece",
    "sport_train_brier",
    "sport_net_verdict",
    "sport_gross_verdict",
    "fee_changes_sport_verdict",
    "hist_n",
    "hist_hits",
    "hist_hit_rate",
    "hist_gross_profit",
    "hist_net_profit",
    "hist_ece",
    "hist_brier",
    "synthetic_label",
)


@dataclass(frozen=True)
class SyntheticLeg:
    sport: str
    date: str
    partition: str
    row_id: str
    ticker: str
    side: str
    leg_type: str
    p: float
    bid: float
    ask: float
    spread: float
    hit: int


def check_sport(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Sport must be text, got {value!r}")
    sport = value.strip().upper()
    if sport in SPORTS:
        return sport
    if sport in BANNED_SPORTS:
        raise ValueError(f"Banned sport: {sport}")
    raise ValueError(f"Unknown sport: {sport!r}")


def check_date(value: object) -> date:
    if isinstance(value, date):
        day = value
    elif isinstance(value, str):
        try:
            day = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"Bad ISO date: {value!r}") from exc
        if day.isoformat() != value:
            raise ValueError(f"Non-canonical date: {value!r}")
    else:
        raise ValueError(f"Bad date type: {value!r}")
    if HOLD_FIRST <= day <= HOLD_LAST:
        raise ValueError(f"Holdout blocked: {day.isoformat()}")
    if day > SYNTH_LAST:
        raise ValueError(f"After synthetic cutoff: {day.isoformat()}")
    return day


def partition_of(value: object) -> str:
    day = check_date(value)
    if day <= TRAIN_LAST:
        return "train"
    if HIST_FIRST <= day <= SYNTH_LAST:
        return "historical"
    raise ValueError(f"Date outside windows: {day.isoformat()}")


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
    val = float(value)
    if not math.isfinite(val) or val not in (0.0, 1.0):
        raise ValueError(f"Outcome must be 0/1, got {value!r}")
    return int(val)


def fee_dollars(price: object) -> float:
    p = check_price(price)
    return TAKER_RATE * p * (1.0 - p)


def net_yes_dollars(outcome: object, price: object) -> float:
    hit = check_hit(outcome)
    p = check_price(price)
    return hit - p - fee_dollars(p)


def check_row(row: SyntheticLeg) -> SyntheticLeg:
    check_sport(row.sport)
    if row.partition != partition_of(row.date):
        raise ValueError("Partition mismatch")
    if row.side != "YES":
        raise ValueError("Only YES rows supported")
    if row.leg_type != "player_prop":
        raise ValueError("Only player props supported")
    if not row.ticker.endswith("*PROT"):
        raise ValueError("YES player prop requires *PROT")
    p = check_price(row.p)
    q = check_price(row.ask)
    if p != q:
        raise ValueError("ask must equal p")
    if isinstance(row.bid, bool) or not isinstance(row.bid, (int, float)):
        raise ValueError("bid must be numeric")
    bid = float(row.bid)
    if not math.isfinite(bid) or bid < 0.0 or bid >= p:
        raise ValueError("Invalid bid")
    if isinstance(row.spread, bool) or not isinstance(row.spread, (int, float)):
        raise ValueError("spread must be numeric")
    spread = float(row.spread)
    if not math.isfinite(spread) or spread < 0.0:
        raise ValueError("Invalid spread")
    if abs((p - bid) - spread) > 1e-9:
        raise ValueError("spread must equal ask - bid")
    check_hit(row.hit)
    return row


GEN_CONFIG = {
    "NBA": {
        "n_train": 640, "hits_train": 614, "n_hist": 240, "hits_hist": 228,
        "p_vals": (0.92, 0.94, 0.95, 0.96), "spreads": (0.01, 0.02, 0.03, 0.04),
        "seed": 5,
    },
    "NFL": {
        "n_train": 600, "hits_train": 576, "n_hist": 220, "hits_hist": 210,
        "p_vals": (0.91, 0.93, 0.95, 0.96), "spreads": (0.01, 0.02, 0.04, 0.05),
        "seed": 17,
    },
    "NHL": {
        "n_train": 801, "hits_train": 731, "n_hist": 300, "hits_hist": 274,
        "p_vals": (0.90, 0.91, 0.92), "spreads": (0.01, 0.02, 0.03, 0.04),
        "seed": 31,
    },
    "NCAAB": {
        "n_train": 620, "hits_train": 600, "n_hist": 230, "hits_hist": 221,
        "p_vals": (0.90, 0.93, 0.95, 0.96), "spreads": (0.01, 0.03, 0.02, 0.05),
        "seed": 43,
    },
    "NCAAF": {
        "n_train": 580, "hits_train": 562, "n_hist": 210, "hits_hist": 201,
        "p_vals": (0.90, 0.92, 0.94, 0.95, 0.96), "spreads": (0.02, 0.01, 0.03, 0.04),
        "seed": 59,
    },
    "MLB": {
        "n_train": 560, "hits_train": 543, "n_hist": 200, "hits_hist": 192,
        "p_vals": (0.91, 0.93, 0.95, 0.96), "spreads": (0.01, 0.02, 0.03, 0.05),
        "seed": 71,
    },
}


def _date_text(index: int, seed: int, historical: bool) -> str:
    if historical:
        start = HIST_FIRST
        span = 26
    else:
        start = date(2026, 9, 15)
        span = 76
    return (start + timedelta(days=(index * 13 + seed) % span)).isoformat()


def _build_sport(sport: str) -> list[SyntheticLeg]:
    cfg = GEN_CONFIG[sport]
    rows = []
    for historical in (False, True):
        total = cfg["n_hist"] if historical else cfg["n_train"]
        wins = cfg["hits_hist"] if historical else cfg["hits_train"]
        tag = "H" if historical else "T"
        for idx in range(total):
            p = round(float(cfg["p_vals"][idx % len(cfg["p_vals"])]), 4)
            spread = float(cfg["spreads"][idx % len(cfg["spreads"])])
            bid = round(max(0.0, p - spread), 4)
            hit = 1 if ((idx * 53 + cfg["seed"]) % total) < wins else 0
            rows.append(
                SyntheticLeg(
                    sport=sport,
                    date=_date_text(idx, cfg["seed"], historical),
                    partition="historical" if historical else "train",
                    row_id=f"{tag}{idx:04d}",
                    ticker=f"KX{sport}-{tag}{idx:04d}*PROT",
                    side="YES",
                    leg_type="player_prop",
                    p=p,
                    bid=bid,
                    ask=p,
                    spread=round(p - bid, 4),
                    hit=hit,
                )
            )
    return rows


def generate_rows() -> list[SyntheticLeg]:
    rows = []
    for sport in SPORTS:
        rows.extend(_build_sport(sport))
    for row in rows:
        check_row(row)
    return rows


def calibration(rows: list[SyntheticLeg]) -> dict:
    n = len(rows)
    if n == 0:
        return {"ece": None, "brier": None}
    brier = sum((row.p - row.hit) ** 2 for row in rows) / n
    buckets: dict[int, list[SyntheticLeg]] = {}
    for row in rows:
        key = min(9, max(0, int(row.p * 10)))
        buckets.setdefault(key, []).append(row)
    ece = 0.0
    for bucket in buckets.values():
        share = len(bucket) / n
        mean_p = sum(row.p for row in bucket) / len(bucket)
        mean_hit = sum(row.hit for row in bucket) / len(bucket)
        ece += share * abs(mean_p - mean_hit)
    return {"ece": ece, "brier": brier}


def variants() -> list[dict]:
    out = []
    for min_p in THRESHOLDS:
        for max_spread in SPREAD_LIMITS:
            p_code = int(round(min_p * 100))
            s_code = "ANY" if max_spread is None else f"LE_{int(round(max_spread * 100)):02d}"
            out.append(
                {
                    "id": f"P_GE_{p_code}_SPREAD_{s_code}",
                    "min_p": min_p,
                    "max_spread": max_spread,
                }
            )
    return out


def select(rows: list[SyntheticLeg], *, min_p: float, max_spread: float | None, partition: str) -> list[SyntheticLeg]:
    chosen = []
    for row in rows:
        if row.partition != partition:
            continue
        if row.p + 1e-12 < min_p:
            continue
        if max_spread is not None and row.spread > max_spread + 1e-12:
            continue
        chosen.append(row)
    return chosen


def summarize(rows: list[SyntheticLeg]) -> dict:
    n = len(rows)
    if n == 0:
        return {
            "n": 0, "hits": 0, "hit_rate": None, "avg_p": None,
            "gross": 0.0, "fee_total": 0.0, "net": 0.0,
            "ece": None, "brier": None,
        }
    hits = sum(row.hit for row in rows)
    gross = sum(row.hit - row.p for row in rows)
    fee_total = sum(fee_dollars(row.p) for row in rows)
    net = sum(net_yes_dollars(row.hit, row.p) for row in rows)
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


def verdict_of(summary: dict, *, fee_adjusted: bool = True) -> str:
    metric = summary["net"] if fee_adjusted else summary["gross"]
    return NOMINATE if summary["n"] >= MIN_N and metric > 0.0 else KILL


def build_ledger(rows: list[SyntheticLeg]) -> tuple[list[dict], dict]:
    definitions = variants()
    sport_overall = {}
    for sport in SPORTS:
        train_rows = [r for r in rows if r.sport == sport and r.partition == "train"]
        sport_overall[sport] = {
            "n": len(train_rows),
            "ece": calibration(train_rows)["ece"],
            "brier": calibration(train_rows)["brier"],
        }
    ledger = []
    for sport in SPORTS:
        sport_rows = [r for r in rows if r.sport == sport]
        records = []
        net_verdicts = []
        gross_verdicts = []
        for variant in definitions:
            tr = select(
                sport_rows,
                min_p=variant["min_p"],
                max_spread=variant["max_spread"],
                partition="train",
            )
            hi = select(
                sport_rows,
                min_p=variant["min_p"],
                max_spread=variant["max_spread"],
                partition="historical",
            )
            ts = summarize(tr)
            hs = summarize(hi)
            nv = verdict_of(ts, fee_adjusted=True)
            gv = verdict_of(ts, fee_adjusted=False)
            net_verdicts.append(nv)
            gross_verdicts.append(gv)
            records.append(
                {
                    "sport": sport,
                    "variant_id": variant["id"],
                    "min_p": variant["min_p"],
                    "spread_max": variant["max_spread"],
                    "train_n": ts["n"],
                    "train_hits": ts["hits"],
                    "train_hit_rate": ts["hit_rate"],
                    "train_avg_p": ts["avg_p"],
                    "train_gross_profit": ts["gross"],
                    "train_fee_total": ts["fee_total"],
                    "train_net_profit": ts["net"],
                    "train_ece": ts["ece"],
                    "train_brier": ts["brier"],
                    "train_verdict": nv,
                    "train_gross_verdict": gv,
                    "sport_train_n": sport_overall[sport]["n"],
                    "sport_train_ece": sport_overall[sport]["ece"],
                    "sport_train_brier": sport_overall[sport]["brier"],
                    "hist_n": hs["n"],
                    "hist_hits": hs["hits"],
                    "hist_hit_rate": hs["hit_rate"],
                    "hist_gross_profit": hs["gross"],
                    "hist_net_profit": hs["net"],
                    "hist_ece": hs["ece"],
                    "hist_brier": hs["brier"],
                    "synthetic_label": SYNTH,
                }
            )
        sport_net = NOMINATE if NOMINATE in net_verdicts else KILL
        sport_gross = NOMINATE if NOMINATE in gross_verdicts else KILL
        for record in records:
            record["sport_net_verdict"] = sport_net
            record["sport_gross_verdict"] = sport_gross
            record["fee_changes_sport_verdict"] = sport_net != sport_gross
            ledger.append(record)
    assessment = evaluate_claims(ledger)
    return ledger, assessment


def evaluate_claims(ledger: list[dict]) -> dict:
    grouped = {sport: [r for r in ledger if r["sport"] == sport] for sport in SPORTS}
    net_by_sport = {}
    gross_by_sport = {}
    matches = {}
    fee_changes = {}
    for sport in SPORTS:
        net_vals = {r["sport_net_verdict"] for r in grouped[sport]}
        gross_vals = {r["sport_gross_verdict"] for r in grouped[sport]}
        if len(net_vals) != 1 or len(gross_vals) != 1:
            raise AssertionError("Sport verdict inconsistency")
        net_by_sport[sport] = next(iter(net_vals))
        gross_by_sport[sport] = next(iter(gross_vals))
        matches[sport] = net_by_sport[sport] == LANE55_TARGET[sport]
        fee_changes[sport] = net_by_sport[sport] != gross_by_sport[sport]
    matched = sum(1 for value in matches.values() if value)
    if matched == len(SPORTS):
        verdict = "REPRODUCED"
    elif matched == 0:
        verdict = "DISPUTED"
    else:
        verdict = "PARTIAL"
    return {
        "verdict": verdict,
        "net_by_sport": net_by_sport,
        "gross_by_sport": gross_by_sport,
        "matches": matches,
        "disputed": [s for s in SPORTS if not matches[s]],
        "fee_changes": fee_changes,
        "fee_changed_sports": [s for s in SPORTS if fee_changes[s]],
        "ledger_rows": len(ledger),
        "rows_per_sport": {s: len(grouped[s]) for s in SPORTS},
    }


def write_ledger(path: Path, ledger: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ledger)


def main() -> None:
    rows = generate_rows()
    ledger, assessment = build_ledger(rows)
    write_ledger(LEDGER, ledger)
    print("SYNTHETIC Lane 58 audit of Lane 55 (research only)")
    print(f"Rows={len(rows)} ledger_rows={len(ledger)}")
    for sport in SPORTS:
        rec = next(r for r in ledger if r["sport"] == sport)
        print(
            f"{sport}: n={rec['sport_train_n']} ece={rec['sport_train_ece']:.6f} "
            f"brier={rec['sport_train_brier']:.6f} net={rec['sport_net_verdict']} "
            f"gross={rec['sport_gross_verdict']} fee_change={rec['fee_changes_sport_verdict']}"
        )
    print(f"Fee changed sports: {assessment['fee_changed_sports']}")
    print(f"Disputed sports: {assessment['disputed']}")
    print(f"Verdict: {assessment['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
