#!/usr/bin/env python3
"""Score the preregistered round 500 Scout #243 tip-time contrast (Dec 16, 2026 PT)."""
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
PRIOR_498 = ROOT / "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json"
PRIOR_494 = ROOT / "research/model_continuous/round_494/scout233_result.json"
OUTPUT = ROUND / "scout243_tip_time_dec16_result.json"
PT = ZoneInfo("America/Los_Angeles")
ET_FIXED = timezone(timedelta(hours=-5))
SAMPLE_ID = "scout243_tip_time_dec16_2026_excl_r498"
N_BOOT = 2000
SEED = 500243
TIP_DATE_PT = "2026-12-16"
BUCKETS = [
    ("before_7pm_ET", 0.0, 19.0),
    ("7pm_9pm_ET", 19.0, 21.0),
    ("9pm_1030pm_ET", 21.0, 22.5),
    ("1030pm_ET_plus", 22.5, 30.0),
]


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


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

# Recheck look capacity before opening outcome directions for this cohort.
preflight = look_ledger.check_planned_looks({SAMPLE_ID: 2})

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
    settled[row["ticker"]] = {
        "result": row["result"],
        "settled_pt": settled_ts.astimezone(PT).date().isoformat(),
    }

excluded_498 = {(r["ticker"], r["side"]) for r in json.loads(PRIOR_498.read_text()).get("rows", [])}
excluded_494 = {(r["ticker"], r["side"]) for r in json.loads(PRIOR_494.read_text()).get("rows", [])}
excluded = excluded_498 | excluded_494

best = {}
for line_index, line in enumerate(LOG.open()):
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    ticker = row.get("ticker")
    side = row.get("side")
    if ticker not in settled or side not in ("yes", "no") or (ticker, side) in excluded:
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
    if tip.astimezone(PT).date().isoformat() != TIP_DATE_PT:
        continue
    lead = (tip - logged).total_seconds() / 3600.0
    if not (0.0 < lead <= 3.0):
        continue
    cluster = str(row.get("game_id") or row.get("event") or "")
    if not cluster or cluster == "None":
        continue
    tip_et = tip.astimezone(ET_FIXED)
    hour_et = tip_et.hour + tip_et.minute / 60.0 + tip_et.second / 3600.0
    bucket = bucket_name(hour_et)
    if bucket is None:
        continue
    mid = (ask + bid) / 2.0
    key = (ticker, side)
    candidate = {
        "ticker": ticker,
        "side": side,
        "cluster": cluster,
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
        "tip_hour_et": hour_et,
        "bucket": bucket,
        "late": hour_et >= 21.0,
        "settled_pt": settled[ticker]["settled_pt"],
        "outcome": 1 if settled[ticker]["result"] == side else 0,
        "_line_index": line_index,
    }
    prior_row = best.get(key)
    if prior_row is None:
        best[key] = candidate
    else:
        if lead < prior_row["lead_hours"] - 1e-12 or (
            abs(lead - prior_row["lead_hours"]) <= 1e-12 and line_index < prior_row["_line_index"]
        ):
            best[key] = candidate

rows = sorted((r for r in best.values() if r["mid"] >= 0.75), key=lambda r: (r["ticker"], r["side"]))
for row in rows:
    row.pop("_line_index", None)


def loss_value(outcome, probability, kind):
    if kind == "brier":
        return (probability - outcome) ** 2
    p = min(max(probability, 0.001), 0.999)
    return -(outcome * np.log(p) + (1 - outcome) * np.log(1 - p))


for row in rows:
    row["brier_delta"] = loss_value(row["outcome"], row["cal_p"], "brier") - loss_value(row["outcome"], row["ask"], "brier")
    row["logloss_delta"] = loss_value(row["outcome"], row["cal_p"], "ll") - loss_value(row["outcome"], row["ask"], "ll")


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
        "hit_minus_mid": float(np.mean([row["outcome"] for row in group]) - np.mean([row["mid"] for row in group])),
        "hit_minus_ask": float(np.mean([row["outcome"] for row in group]) - np.mean([row["ask"] for row in group])),
        "brier_cal_p": float(np.mean([loss_value(row["outcome"], row["cal_p"], "brier") for row in group])),
        "brier_ask": float(np.mean([loss_value(row["outcome"], row["ask"], "brier") for row in group])),
        "brier_delta_cal_p_minus_ask": float(np.mean([row["brier_delta"] for row in group])),
        "log_loss_cal_p": float(np.mean([loss_value(row["outcome"], row["cal_p"], "ll") for row in group])),
        "log_loss_ask": float(np.mean([loss_value(row["outcome"], row["ask"], "ll") for row in group])),
        "log_loss_delta_cal_p_minus_ask": float(np.mean([row["logloss_delta"] for row in group])),
    }


def contrast_bootstrap(group, metric):
    grouped = defaultdict(lambda: {"late_sum": 0.0, "late_n": 0, "early_sum": 0.0, "early_n": 0})
    for row in group:
        cell = grouped[row["cluster"]]
        if row["late"]:
            cell["late_sum"] += row[metric]
            cell["late_n"] += 1
        else:
            cell["early_sum"] += row[metric]
            cell["early_n"] += 1
    cells = [grouped[key] for key in sorted(grouped)]
    rng = np.random.default_rng(SEED)
    draws = []
    while len(draws) < N_BOOT:
        pick = rng.integers(0, len(cells), size=len(cells))
        late_sum = sum(cells[i]["late_sum"] for i in pick)
        late_n = sum(cells[i]["late_n"] for i in pick)
        early_sum = sum(cells[i]["early_sum"] for i in pick)
        early_n = sum(cells[i]["early_n"] for i in pick)
        if late_n == 0 or early_n == 0:
            continue
        draws.append(late_sum / late_n - early_sum / early_n)
    draws = np.asarray(draws, dtype=float)
    return {
        "draws": N_BOOT,
        "seed": SEED,
        "unit": "game_cluster",
        "ci95": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


early_rows = [row for row in rows if not row["late"]]
late_rows = [row for row in rows if row["late"]]

bucket_metrics = {}
for name, _, _ in BUCKETS:
    bucket_metrics[name] = summarize([row for row in rows if row["bucket"] == name])

by_sport = {}
for sport in sorted({row["sport"] for row in rows}):
    by_sport[sport] = {
        "all": summarize([row for row in rows if row["sport"] == sport]),
        "early_lt_9pm_ET": summarize([row for row in rows if row["sport"] == sport and not row["late"]]),
        "late_ge_9pm_ET": summarize([row for row in rows if row["sport"] == sport and row["late"]]),
    }

early_summary = summarize(early_rows)
late_summary = summarize(late_rows)
brier_contrast = late_summary["brier_delta_cal_p_minus_ask"] - early_summary["brier_delta_cal_p_minus_ask"]
ll_contrast = late_summary["log_loss_delta_cal_p_minus_ask"] - early_summary["log_loss_delta_cal_p_minus_ask"]
brier_boot = contrast_bootstrap(rows, "brier_delta")
ll_boot = contrast_bootstrap(rows, "logloss_delta")

looks = []
looks.append(look_ledger.register_look(
    SAMPLE_ID, "500", "late_minus_early_brier_cal_p_minus_ask",
    brier_contrast, brier_boot["ci95"], len(rows),
))
looks.append(look_ledger.register_look(
    SAMPLE_ID, "500", "late_minus_early_logloss_cal_p_minus_ask",
    ll_contrast, ll_boot["ci95"], len(rows),
))
holm = look_ledger.holm_adjust(SAMPLE_ID)
(ROUND / "verification_holm.json").write_text(json.dumps({
    "sample_id": SAMPLE_ID,
    "holm_rows": holm,
}, indent=2, sort_keys=True) + "\n")

payload = {
    "status": "scored_exposed_diagnostic" if rows else "no_eligible_rows",
    "sample_id": SAMPLE_ID,
    "hypothesis": "Scout #243 tip-time contrast (late >=9pm ET minus early <9pm ET), Dec 16 2026 PT tracker increment excluding round 498 and round 494 scored ticker-sides",
    "exposed_n": len(rows),
    "held_out_oos_n": 0,
    "promoted": False,
    "cohort": {
        "tip_date_pt": TIP_DATE_PT,
        "excluded_round498_sides": len(excluded_498),
        "excluded_round494_sides": len(excluded_494),
        "excluded_union_sides": len(excluded),
        "eligible_unique_ticker_sides": len(rows),
        "eligible_games": len({row["cluster"] for row in rows}),
        "eligible_sports": sorted({row["sport"] for row in rows}),
        "sports": {sport: by_sport[sport]["all"]["n"] for sport in by_sport},
        "sport_games": {sport: by_sport[sport]["all"]["n_games"] for sport in by_sport},
        "settlement_dates_pt": sorted({row["settled_pt"] for row in rows}),
    },
    "selection": "tip PT date 2026-12-16; finalized/settled yes/no; exclude round 498 (773) and round 494 (605) ticker-sides; last snapshot 0 < lead <= 3h; ask > bid > 0; mid >= 0.75; one row per (ticker, side); cluster game_id else event",
    "buckets_ET_fixed_utc_minus_5": BUCKETS,
    "bucket_metrics": bucket_metrics,
    "early_lt_9pm_ET": early_summary,
    "late_ge_9pm_ET": late_summary,
    "primary_brier_late_minus_early": {
        "effect": brier_contrast,
        "n": len(rows),
        "n_late": len(late_rows),
        "n_early": len(early_rows),
        "games_late": len({row["cluster"] for row in late_rows}),
        "games_early": len({row["cluster"] for row in early_rows}),
        "ci95_game_bootstrap": brier_boot["ci95"],
        "bootstrap": brier_boot,
    },
    "secondary_logloss_late_minus_early": {
        "effect": ll_contrast,
        "n": len(rows),
        "n_late": len(late_rows),
        "n_early": len(early_rows),
        "ci95_game_bootstrap": ll_boot["ci95"],
        "bootstrap": ll_boot,
    },
    "by_sport": by_sport,
    "look_ledger": {"preflight": preflight, "registered": looks, "holm": holm},
    "round450_opened": False,
    "source_sha256": {
        "research/forward_tracker/log.jsonl": sha256_file(LOG),
        "research/forward_tracker/results.jsonl": sha256_file(RESULTS),
        "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json": sha256_file(PRIOR_498),
        "research/model_continuous/round_494/scout233_result.json": sha256_file(PRIOR_494),
        "research/model_continuous/round_500/PREREG.md": sha256_file(ROUND / "PREREG.md"),
    },
    "rows": rows,
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in payload.items() if k not in ("rows", "by_sport", "bucket_metrics", "look_ledger")}, indent=2, sort_keys=True))
print("bucket_metrics:")
print(json.dumps(bucket_metrics, indent=2, sort_keys=True))
print("look_ledger:")
print(json.dumps(payload["look_ledger"], indent=2, sort_keys=True))
