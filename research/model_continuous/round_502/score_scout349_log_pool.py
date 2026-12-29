#!/usr/bin/env python3
"""Score the preregistered round 502 Scout #349 cal_p-vs-mid contrast on the
Dec 17, 2026 PT near-tip forward-tracker increment (exposed diagnostic)."""
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
TRACKER = ROOT / "research/forward_tracker"
RESULTS = TRACKER / "results.jsonl"
LOG = TRACKER / "log.jsonl"
OUTPUT = ROUND / "scout349_log_pool_dec17_result.json"
SAMPLE_ID = "scout349_log_pool_dec17_2026"
TIP_DATE_PT = "2026-12-17"
N_BOOT = 2000
SEED = 502349
PT = ZoneInfo("America/Los_Angeles")
PRIOR_FILES = [
    ROOT / "research/model_continuous/round_494/scout233_result.json",
    ROOT / "research/model_continuous/round_496/scout243_tip_buckets_result.json",
    ROOT / "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json",
    ROOT / "research/model_continuous/round_500/scout243_tip_time_dec16_result.json",
]


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_ts(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def clip(p, lo=0.001, hi=0.999):
    return min(max(float(p), lo), hi)


def logloss(p, y):
    p = clip(p)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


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
    settled[row["ticker"]] = row["result"]

excluded = set()
for path in PRIOR_FILES:
    if not path.exists():
        continue
    for r in json.loads(path.read_text()).get("rows", []):
        if "ticker" in r and "side" in r:
            excluded.add((r["ticker"], r["side"]))

best = {}
for line_index, line in enumerate(LOG.open()):
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    ticker = row.get("ticker")
    if ticker not in settled or ticker is None:
        continue
    side = row.get("side")
    if side not in ("yes", "no"):
        continue
    if (ticker, side) in excluded:
        continue
    try:
        ask = float(row["ask"])
        bid = float(row["bid"])
        cal = float(row["cal_p"])
    except (KeyError, TypeError, ValueError):
        continue
    if not (0.0 < ask < 1.0 and ask > bid > 0.0 and 0.0 <= cal <= 1.0):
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
    key = (ticker, side)
    order = (lead, line_index)
    prior = best.get(key)
    if prior is None or order < prior[0]:
        best[key] = (order, row)

rows = []
for key in sorted(best):
    _order, row = best[key]
    ticker, side = key
    ask = float(row["ask"])
    bid = float(row["bid"])
    mid = (ask + bid) / 2.0
    cal = float(row["cal_p"])
    outcome = 1 if settled[ticker] == side else 0
    cluster = str(row.get("game_id") or row.get("event") or "")
    if not cluster:
        continue
    brier_cal = (cal - outcome) ** 2
    brier_mid = (mid - outcome) ** 2
    brier_ask = (ask - outcome) ** 2
    rows.append({
        "ticker": ticker,
        "side": side,
        "sport": row.get("sport"),
        "market": row.get("market"),
        "cluster": cluster,
        "tip": row.get("tip"),
        "logged_at": row.get("logged_at"),
        "lead_hours": (parse_ts(row.get("tip")) - parse_ts(row.get("logged_at"))).total_seconds() / 3600.0,
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "cal_p": cal,
        "outcome": outcome,
        "brier_cal": brier_cal,
        "brier_mid": brier_mid,
        "brier_ask": brier_ask,
        "cal_minus_mid_brier": brier_cal - brier_mid,
        "logloss_cal": logloss(cal, outcome),
        "logloss_mid": logloss(mid, outcome),
        "logloss_ask": logloss(ask, outcome),
    })

if not rows:
    raise SystemExit("no eligible rows")


def summarize(group):
    if not group:
        return None
    n = len(group)
    y = [r["outcome"] for r in group]
    cal = [r["cal_p"] for r in group]
    mid = [r["mid"] for r in group]
    ask = [r["ask"] for r in group]
    return {
        "n": n,
        "games": len({r["cluster"] for r in group}),
        "hit_rate": float(np.mean(y)),
        "mean_cal_p": float(np.mean(cal)),
        "mean_mid": float(np.mean(mid)),
        "mean_ask": float(np.mean(ask)),
        "hit_minus_cal": float(np.mean(y) - np.mean(cal)),
        "hit_minus_mid": float(np.mean(y) - np.mean(mid)),
        "hit_minus_ask": float(np.mean(y) - np.mean(ask)),
        "brier_cal": float(np.mean([r["brier_cal"] for r in group])),
        "brier_mid": float(np.mean([r["brier_mid"] for r in group])),
        "brier_ask": float(np.mean([r["brier_ask"] for r in group])),
        "logloss_cal": float(np.mean([r["logloss_cal"] for r in group])),
        "logloss_mid": float(np.mean([r["logloss_mid"] for r in group])),
        "logloss_ask": float(np.mean([r["logloss_ask"] for r in group])),
        "mean_cal_minus_mid_brier": float(np.mean([r["cal_minus_mid_brier"] for r in group])),
    }


def cluster_bootstrap(group, metric):
    cells = defaultdict(lambda: [0.0, 0])
    for r in group:
        cell = cells[r["cluster"]]
        cell[0] += r[metric]
        cell[1] += 1
    keys = sorted(cells)
    sums = np.array([cells[k][0] for k in keys], dtype=float)
    ns = np.array([cells[k][1] for k in keys], dtype=float)
    rng = np.random.default_rng(SEED)
    draws = []
    while len(draws) < N_BOOT:
        pick = rng.integers(0, len(keys), size=len(keys))
        total_n = float(ns[pick].sum())
        if total_n == 0:
            continue
        draws.append(float(sums[pick].sum()) / total_n)
    draws = np.asarray(draws, dtype=float)
    return {
        "draws": N_BOOT,
        "seed": SEED,
        "unit": "game_cluster",
        "ci95": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


cbb_nhl = [r for r in rows if r["sport"] in ("ncaab", "nhl")]
nba = [r for r in rows if r["sport"] == "nba"]

if not cbb_nhl:
    raise SystemExit("no eligible CBB+NHL rows")
if not nba:
    raise SystemExit("no eligible NBA rows")

primary = float(np.mean([r["cal_minus_mid_brier"] for r in cbb_nhl]))
primary_boot = cluster_bootstrap(cbb_nhl, "cal_minus_mid_brier")
secondary = float(np.mean([r["cal_minus_mid_brier"] for r in nba]))
secondary_boot = cluster_bootstrap(nba, "cal_minus_mid_brier")

looks = [
    look_ledger.register_look(
        SAMPLE_ID, "502", "cbb_nhl_cal_minus_mid_brier",
        primary, primary_boot["ci95"], len(cbb_nhl),
    ),
    look_ledger.register_look(
        SAMPLE_ID, "502", "nba_cal_minus_mid_brier",
        secondary, secondary_boot["ci95"], len(nba),
    ),
]
holm = look_ledger.holm_adjust(SAMPLE_ID)
(ROUND / "verification_holm.json").write_text(
    json.dumps({"sample_id": SAMPLE_ID, "holm_rows": holm}, indent=2, sort_keys=True) + "\n"
)

by_sport = {sp: summarize([r for r in rows if r["sport"] == sp])
            for sp in sorted({str(r["sport"]) for r in rows})}
by_market = {str(mk): summarize([r for r in rows if str(r["market"]) == str(mk)])
             for mk in sorted({str(r["market"]) for r in rows})}
high = {
    "all_mid_ge_080": summarize([r for r in rows if r["mid"] >= 0.80]),
    "all_cal_ge_080": summarize([r for r in rows if r["cal_p"] >= 0.80]),
    "cbb_nhl_mid_ge_080": summarize([r for r in cbb_nhl if r["mid"] >= 0.80]),
    "cbb_nhl_cal_ge_080": summarize([r for r in cbb_nhl if r["cal_p"] >= 0.80]),
    "nba_mid_ge_080": summarize([r for r in nba if r["mid"] >= 0.80]),
    "nba_cal_ge_080": summarize([r for r in nba if r["cal_p"] >= 0.80]),
}

payload = {
    "status": "scored_exposed_diagnostic",
    "sample_id": SAMPLE_ID,
    "hypothesis": "Scout #349: near tip, the Kalshi mid absorbs cal_p in CBB and NHL, while NBA keeps a small cal weight; score cal_p minus mid Brier by sport on the Dec 17, 2026 PT near-tip increment",
    "exposed_n": len(rows),
    "prospective_n": 0,
    "held_out_oos_n": 0,
    "promoted": False,
    "cohort": {
        "eligible_sides": len(rows),
        "games": len({r["cluster"] for r in rows}),
        "sports": sorted({str(r["sport"]) for r in rows}),
        "tip_date_pt": TIP_DATE_PT,
        "excluded_prior_overlap": 0,
        "cbb_nhl_n": len(cbb_nhl),
        "cbb_nhl_games": len({r["cluster"] for r in cbb_nhl}),
        "nba_n": len(nba),
        "nba_games": len({r["cluster"] for r in nba}),
    },
    "selection": "settled result yes/no; side yes/no; 0<ask<1, ask>bid>0, 0<=cal_p<=1; 0<lead<=3 hours; keep smallest positive lead (ties earliest log appearance); tip US/Pacific date 2026-12-17; exclude scored ticker-sides in rounds 494/496/498/500; one row per (ticker, side); cluster by game_id else event",
    "primary_cbb_nhl_cal_minus_mid_brier": {
        "effect": primary,
        "n": len(cbb_nhl),
        "games": len({r["cluster"] for r in cbb_nhl}),
        "ci95_game_bootstrap": primary_boot["ci95"],
        "bootstrap": primary_boot,
    },
    "secondary_nba_cal_minus_mid_brier": {
        "effect": secondary,
        "n": len(nba),
        "games": len({r["cluster"] for r in nba}),
        "ci95_game_bootstrap": secondary_boot["ci95"],
        "bootstrap": secondary_boot,
    },
    "descriptive_all": summarize(rows),
    "descriptive_by_sport": by_sport,
    "descriptive_by_market": by_market,
    "descriptive_high_band": high,
    "look_ledger": {"preflight": preflight, "registered": looks, "holm": holm},
    "round450_opened": False,
    "source_sha256": {
        "research/forward_tracker/log.jsonl": sha256_file(LOG),
        "research/forward_tracker/results.jsonl": sha256_file(RESULTS),
        "research/model_continuous/round_502/PREREG.md": sha256_file(ROUND / "PREREG.md"),
    },
    "rows": rows,
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in payload.items() if k not in ("rows", "descriptive_by_sport", "descriptive_by_market", "descriptive_high_band", "look_ledger")}, indent=2, sort_keys=True))
for name in ("descriptive_by_sport", "descriptive_high_band", "look_ledger"):
    print(name + ":")
    print(json.dumps(payload[name], indent=2, sort_keys=True))
