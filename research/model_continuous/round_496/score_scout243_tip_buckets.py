#!/usr/bin/env python3
"""Score the preregistered round 496 Scout #243 post-Dec. 9 tip-time increment."""
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
TRACKER = ROOT / "research/forward_tracker"
RESULTS = TRACKER / "results.jsonl"
LOG = TRACKER / "log.jsonl"
PRIOR_494 = ROOT / "research/model_continuous/round_494/scout233_result.json"
OUTPUT = ROUND / "scout243_tip_buckets_result.json"
PT = ZoneInfo("America/Los_Angeles")
ET_FIXED = timezone(timedelta(hours=-5))  # matches Scout #243's fixed UTC-5
SAMPLE_ID = "scout243_tip_buckets_post_2026_12_09_excl_r494"
N_BOOT = 2000
SEED = 496243
CUTOFF_PT = "2026-12-09"
BUCKETS = [
    ("before_7pm_ET", 0.0, 19.0),
    ("7pm_9pm_ET", 19.0, 21.0),
    ("9pm_1030pm_ET", 21.0, 22.5),
    ("1030pm_ET_plus", 22.5, 30.0),
]
PRIMARY_BUCKET = "9pm_1030pm_ET"


def parse_ts(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def bucket_name(hour_et):
    for name, lo, hi in BUCKETS:
        if lo <= hour_et < hi:
            return name
    return None


# Preflight look capacity before opening outcome rows.
sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402
preflight = look_ledger.check_planned_looks({SAMPLE_ID: 2})

# Settled tickers after Dec 9 PT.
settled = {}
for line in RESULTS.open():
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    if row.get("status") not in ("finalized", "settled") or row.get("result") not in ("yes", "no"):
        continue
    settled_ts = parse_ts(row.get("settled"))
    if settled_ts is None:
        continue
    if settled_ts.astimezone(PT).date().isoformat() <= CUTOFF_PT:
        continue
    settled[row["ticker"]] = {"result": row["result"], "settled_pt": settled_ts.astimezone(PT).date().isoformat()}

prior = json.loads(PRIOR_494.read_text())
excluded = {(row["ticker"], row["side"]) for row in prior.get("rows", [])}

best = {}
for line_index, line in enumerate(LOG.open()):
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    ticker = row.get("ticker")
    side = row.get("side")
    if ticker not in settled or side not in ("yes", "no"):
        continue
    if (ticker, side) in excluded:
        continue
    try:
        ask = float(row["ask"])
        bid = float(row["bid"])
        cal_p = float(row["cal_p"])
    except (KeyError, TypeError, ValueError):
        continue
    if not (0.0 < ask < 1.0 and 0.0 < bid < 1.0 and ask > bid):
        continue
    if not (0.0 <= cal_p <= 1.0):
        continue
    tip = parse_ts(row.get("tip"))
    logged = parse_ts(row.get("logged_at"))
    if tip is None or logged is None:
        continue
    lead = (tip - logged).total_seconds() / 3600.0
    if not (0.0 < lead <= 3.0):
        continue
    mid = (ask + bid) / 2.0
    key = (ticker, side)
    candidate = {
        "ticker": ticker,
        "side": side,
        "cluster": str(row.get("game_id") or row.get("event") or ""),
        "sport": row.get("sport"),
        "market": row.get("market"),
        "tip": row.get("tip"),
        "logged_at": row.get("logged_at"),
        "lead_hours": lead,
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "width": ask - bid,
        "cal_p": cal_p,
        "model_p": row.get("model_p"),
        "tip_hour_et": tip.astimezone(ET_FIXED).hour + tip.astimezone(ET_FIXED).minute / 60.0,
        "settled_pt": settled[ticker]["settled_pt"],
        "outcome": 1 if settled[ticker]["result"] == side else 0,
        "_line_index": line_index,
    }
    candidate["bucket"] = bucket_name(candidate["tip_hour_et"])
    if candidate["bucket"] is None:
        continue
    if not candidate["cluster"] or candidate["cluster"] == "None":
        continue
    prior_row = best.get(key)
    if prior_row is None:
        best[key] = candidate
    else:
        # smallest positive lead (closest to tip); exact ties keep earliest log appearance.
        if lead < prior_row["lead_hours"] - 1e-12 or (
            abs(lead - prior_row["lead_hours"]) <= 1e-12 and line_index < prior_row["_line_index"]
        ):
            best[key] = candidate

rows = [row for row in best.values() if row["mid"] >= 0.75]
for row in rows:
    row.pop("_line_index", None)


def loss(row, probability, kind):
    y = row["outcome"]
    p = probability
    if kind == "brier":
        return (p - y) ** 2
    p = min(max(p, 0.001), 0.999)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def summarize(group):
    if not group:
        return None
    return {
        "n": len(group),
        "n_games": len({row["cluster"] for row in group}),
        "hit_rate": float(np.mean([row["outcome"] for row in group])),
        "mean_cal_p": float(np.mean([row["cal_p"] for row in group])),
        "mean_ask": float(np.mean([row["ask"] for row in group])),
        "mean_mid": float(np.mean([row["mid"] for row in group])),
        "mean_width": float(np.mean([row["width"] for row in group])),
        "hit_minus_ask": float(np.mean([row["outcome"] for row in group]) - np.mean([row["ask"] for row in group])),
        "brier_cal_p": float(np.mean([loss(row, row["cal_p"], "brier") for row in group])),
        "brier_ask": float(np.mean([loss(row, row["ask"], "brier") for row in group])),
        "brier_delta_cal_p_minus_ask": float(np.mean([
            loss(row, row["cal_p"], "brier") - loss(row, row["ask"], "brier") for row in group
        ])),
        "log_loss_cal_p": float(np.mean([loss(row, row["cal_p"], "ll") for row in group])),
        "log_loss_ask": float(np.mean([loss(row, row["ask"], "ll") for row in group])),
        "log_loss_delta_cal_p_minus_ask": float(np.mean([
            loss(row, row["cal_p"], "ll") - loss(row, row["ask"], "ll") for row in group
        ])),
    }


def game_cluster_bootstrap(group, kind):
    grouped = defaultdict(list)
    for row in group:
        grouped[row["cluster"]].append(row)
    clusters = [grouped[key] for key in sorted(grouped)]
    if len(clusters) < 10:
        return None
    sums = np.asarray([
        sum(loss(row, row["cal_p"], kind) - loss(row, row["ask"], kind) for row in cluster)
        for cluster in clusters
    ], dtype=float)
    counts = np.asarray([len(cluster) for cluster in clusters], dtype=float)
    rng = np.random.default_rng(SEED)
    draws = np.empty(N_BOOT)
    for i in range(N_BOOT):
        pick = rng.integers(0, len(clusters), size=len(clusters))
        draws[i] = sums[pick].sum() / counts[pick].sum()
    return np.quantile(draws, [0.025, 0.975]).tolist()


bucket_metrics = {}
for name, _, _ in BUCKETS:
    group = [row for row in rows if row["bucket"] == name]
    bucket_metrics[name] = summarize(group)

by_sport = {}
for sport in sorted({row["sport"] for row in rows}):
    by_sport[sport] = {}
    for name, _, _ in BUCKETS:
        group = [row for row in rows if row["sport"] == sport and row["bucket"] == name]
        by_sport[sport][name] = summarize(group)

primary_rows = [row for row in rows if row["bucket"] == PRIMARY_BUCKET]
primary = bucket_metrics[PRIMARY_BUCKET]
brier_ci = game_cluster_bootstrap(primary_rows, "brier")
ll_ci = game_cluster_bootstrap(primary_rows, "ll")
if primary is not None:
    primary["brier_delta_ci95_game_bootstrap"] = brier_ci
    primary["log_loss_delta_ci95_game_bootstrap"] = ll_ci

# Register both planned looks.
looks = []
if primary is not None:
    looks.append(look_ledger.register_look(
        SAMPLE_ID, "496", "late_brier_cal_p_minus_ask",
        primary["brier_delta_cal_p_minus_ask"],
        primary.get("brier_delta_ci95_game_bootstrap"), primary["n"],
    ) if primary.get("brier_delta_ci95_game_bootstrap") is not None else None)
    looks.append(look_ledger.register_look(
        SAMPLE_ID, "496", "late_logloss_cal_p_minus_ask",
        primary["log_loss_delta_cal_p_minus_ask"],
        primary.get("log_loss_delta_ci95_game_bootstrap"), primary["n"],
    ) if primary.get("log_loss_delta_ci95_game_bootstrap") is not None else None)
looks = [look for look in looks if look is not None]

def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

late_et_rows = [row for row in rows if row["tip_hour_et"] >= 21.0]
payload = {
    "status": "scored_exposed_diagnostic" if rows else "no_eligible_rows",
    "sample_id": SAMPLE_ID,
    "hypothesis": "Scout #243 tip-time buckets, post-Dec. 9 settled increment",
    "cohort": {
        "settlement_cutoff_pt": "strictly after 2026-12-09",
        "excluded_round494_sides": len(excluded),
        "post_cutoff_settled_tickers": len(settled),
        "eligible_unique_ticker_sides": len(rows),
        "eligible_games": len({row["cluster"] for row in rows}),
        "eligible_sports": sorted({row["sport"] for row in rows}),
        "tip_dates_pt": sorted({row["tip"][:10] for row in rows}),
        "settlement_dates_pt": sorted({row["settled_pt"] for row in rows}),
        "late_ge_9pm_et_n": len(late_et_rows),
        "late_ge_9pm_et_games": len({row["cluster"] for row in late_et_rows}),
    },
    "selection": "last pre-tip snapshot with 0 < lead <= 3h; ask > bid > 0; mid >= 0.75; one row per (ticker, side)",
    "primary_bucket": PRIMARY_BUCKET,
    "primary": primary,
    "buckets": bucket_metrics,
    "by_sport": by_sport,
    "bootstrap": {"unit": "game", "draws": N_BOOT, "seed": SEED, "ci_available": brier_ci is not None},
    "look_ledger": {"sample_id": SAMPLE_ID, "preflight": preflight, "registered": looks},
    "exposed_n": len(rows),
    "held_out_oos_n": 0,
    "timed_live_ask_comparisons_n": 0,
    "promoted": False,
    "source_sha256": {
        str(RESULTS.relative_to(ROOT)): sha256_file(RESULTS),
        str(LOG.relative_to(ROOT)): sha256_file(LOG),
        str(PRIOR_494.relative_to(ROOT)): sha256_file(PRIOR_494),
    },
    "rows": [row for row in sorted(rows, key=lambda item: (item["cluster"], item["ticker"], item["side"]))],
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({key: value for key, value in payload.items() if key != "rows"}, indent=2, sort_keys=True))
