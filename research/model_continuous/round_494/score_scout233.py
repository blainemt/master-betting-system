#!/usr/bin/env python3
"""Score the preregistered Dec 10-settled, early-wide Scout #233 cohort."""
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

RESULTS = Path("research/forward_tracker/results.jsonl")
LOG = Path("research/forward_tracker/log.jsonl")
OUTPUT = Path("research/model_continuous/round_494/scout233_result.json")
TARGET_SETTLEMENT_DATE = "2026-12-10"
MIN_LEAD_HOURS = 18.0
WIDE_CUTOFF = 0.035
N_BOOT = 2000
SEED = 49412010


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


settled = {}
for line in RESULTS.open():
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    if row.get("status") not in ("finalized", "settled"):
        continue
    if str(row.get("settled", ""))[:10] != TARGET_SETTLEMENT_DATE:
        continue
    if row.get("result") not in ("yes", "no"):
        continue
    settled[row["ticker"]] = row["result"]

earliest = {}
for line in LOG.open():
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    ticker = row.get("ticker")
    side = row.get("side")
    if ticker not in settled or side not in ("yes", "no"):
        continue
    if not all(row.get(field) is not None for field in ("cal_p", "ask", "bid", "tip", "logged_at")):
        continue
    cluster = row.get("game_id") or row.get("event")
    if not cluster:
        continue
    try:
        tip = parse_time(row["tip"])
        logged_at = parse_time(row["logged_at"])
    except (TypeError, ValueError):
        continue
    lead_hours = (tip - logged_at).total_seconds() / 3600.0
    if lead_hours < MIN_LEAD_HOURS:
        continue
    cal_p = float(row["cal_p"])
    ask = float(row["ask"])
    bid = float(row["bid"])
    if not (0.0 <= cal_p <= 1.0 and 0.0 <= ask <= 1.0 and 0.0 <= bid <= 1.0):
        continue
    key = (ticker, side)
    prior = earliest.get(key)
    if prior is None or logged_at < prior["_logged_at"]:
        earliest[key] = {
            "ticker": ticker,
            "side": side,
            "cluster": str(cluster),
            "tip": row["tip"],
            "logged_at": row["logged_at"],
            "lead_hours": lead_hours,
            "sport": row.get("sport"),
            "market": row.get("market"),
            "cal_p": cal_p,
            "ask": ask,
            "bid": bid,
            "width": ask - bid,
            "outcome": int(settled[ticker] == side),
            "_logged_at": logged_at,
        }

rows = list(earliest.values())
wide = [row for row in rows if row["width"] >= WIDE_CUTOFF]
if len({row["cluster"] for row in wide}) < 10:
    ci_available = False
else:
    ci_available = True


def loss(row, probability, kind):
    y = row["outcome"]
    p = probability
    if kind == "brier":
        return (p - y) ** 2
    p = min(max(p, 0.001), 0.999)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def paired_metrics(group):
    if not group:
        return None
    brier_delta = [loss(row, row["cal_p"], "brier") - loss(row, row["ask"], "brier") for row in group]
    ll_delta = [loss(row, row["cal_p"], "ll") - loss(row, row["ask"], "ll") for row in group]
    return {
        "n": len(group),
        "n_games": len({row["cluster"] for row in group}),
        "hit_rate": float(np.mean([row["outcome"] for row in group])),
        "mean_cal_p": float(np.mean([row["cal_p"] for row in group])),
        "mean_ask": float(np.mean([row["ask"] for row in group])),
        "mean_width": float(np.mean([row["width"] for row in group])),
        "brier_cal_p": float(np.mean([loss(row, row["cal_p"], "brier") for row in group])),
        "brier_ask": float(np.mean([loss(row, row["ask"], "brier") for row in group])),
        "brier_delta_cal_p_minus_ask": float(np.mean(brier_delta)),
        "log_loss_cal_p": float(np.mean([loss(row, row["cal_p"], "ll") for row in group])),
        "log_loss_ask": float(np.mean([loss(row, row["ask"], "ll") for row in group])),
        "log_loss_delta_cal_p_minus_ask": float(np.mean(ll_delta)),
    }


metrics = paired_metrics(wide)
if ci_available:
    grouped = defaultdict(list)
    for row in wide:
        grouped[row["cluster"]].append(row)
    clusters = [grouped[key] for key in sorted(grouped)]
    game_sums = []
    game_counts = []
    for group in clusters:
        game_sums.append([
            sum(loss(row, row["cal_p"], "brier") - loss(row, row["ask"], "brier") for row in group),
            sum(loss(row, row["cal_p"], "ll") - loss(row, row["ask"], "ll") for row in group),
        ])
        game_counts.append(len(group))
    game_sums = np.asarray(game_sums, dtype=float)
    game_counts = np.asarray(game_counts, dtype=float)
    rng = np.random.default_rng(SEED)
    brier_draws = np.empty(N_BOOT)
    ll_draws = np.empty(N_BOOT)
    for i in range(N_BOOT):
        draw = rng.integers(0, len(clusters), size=len(clusters))
        den = game_counts[draw].sum()
        brier_draws[i] = game_sums[draw, 0].sum() / den
        ll_draws[i] = game_sums[draw, 1].sum() / den
    brier_ci = np.quantile(brier_draws, [0.025, 0.975]).tolist()
    ll_ci = np.quantile(ll_draws, [0.025, 0.975]).tolist()
else:
    brier_ci = None
    ll_ci = None

for name, interval in (("brier", brier_ci), ("log_loss", ll_ci)):
    if interval is not None:
        metrics[f"{name}_delta_ci95_game_bootstrap"] = interval

all_by_width = {
    "wide_ge_0.035": sum(row["width"] >= WIDE_CUTOFF for row in rows),
    "middle_0.015_to_0.035": sum(0.015 < row["width"] < WIDE_CUTOFF for row in rows),
    "tight_le_0.015": sum(row["width"] <= 0.015 for row in rows),
}
payload = {
    "status": "scored_exposed_diagnostic" if wide else "no_eligible_rows",
    "cohort_settlement_date": TARGET_SETTLEMENT_DATE,
    "tip_date": "2026-12-09",
    "hypothesis": "Scout #233 early wide-book exact-side ask comparison",
    "input_screen": {
        "settled_tickers": len(settled),
        "eligible_unique_ticker_sides": len(rows),
        "all_eligible_games": len({row["cluster"] for row in rows}),
        "all_eligible_sports": sorted({row["sport"] for row in rows}),
        "eligible_width_counts": all_by_width,
    },
    "primary_group": "earliest pre-tip quote at least 18 hours before tip; ask - bid >= 0.035",
    "primary": metrics,
    "bootstrap": {
        "unit": "game",
        "draws": N_BOOT if ci_available else 0,
        "seed": SEED,
        "ci_available": ci_available,
    },
    "exposed_n": metrics["n"] if metrics else 0,
    "held_out_oos_n": 0,
    "n_timed_asks": metrics["n"] if metrics else 0,
    "promoted": False,
    "source_sha256": {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (RESULTS, LOG)
    },
    "rows": [
        {key: value for key, value in row.items() if key != "_logged_at"}
        for row in sorted(wide, key=lambda item: (item["cluster"], item["ticker"], item["side"]))
    ],
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({key: value for key, value in payload.items() if key != "rows"}, indent=2, sort_keys=True))
