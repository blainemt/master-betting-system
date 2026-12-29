#!/usr/bin/env python3
"""Round 503: score Scout #357 early-vs-late Kalshi mid timing check on the
Dec 14+, 2026 PT forward-tracker holdout (exposed diagnostic).

Read-only on-disk inputs; writes only under round_503/ and the shared look ledger.
"""
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
LOG = ROOT / "research/forward_tracker/log.jsonl"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
OUTPUT = ROUND / "scout357_early_vs_late_result.json"
SAMPLE_ID = "scout357_early_vs_late_dec14_2026"
N_BOOT = 2000
SEED = 503357
PT = ZoneInfo("America/Los_Angeles")
HOLDOUT_START_PT = "2026-12-14"
PRIOR_FILES = [
    ROOT / "research/model_continuous/round_494/scout233_result.json",
    ROOT / "research/model_continuous/round_496/scout243_tip_buckets_result.json",
    ROOT / "research/model_continuous/round_498/cbb_shadow_mid_cal_result.json",
    ROOT / "research/model_continuous/round_500/scout243_tip_time_dec16_result.json",
    ROOT / "research/model_continuous/round_502/scout349_log_pool_dec17_result.json",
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
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=PT)


sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

preflight = look_ledger.check_planned_looks({SAMPLE_ID: 2})
(ROUND / "look_preflight.json").write_text(json.dumps({
    "sample_id": SAMPLE_ID,
    "plans": {SAMPLE_ID: 2},
    "preflight": preflight,
    "round": "503",
}, indent=2, sort_keys=True) + "\n")

# --- settlements (one result per ticker; conflicts fail) ---
settled = {}
for line in RESULTS.open():
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    if row.get("status") not in ("finalized", "settled") or row.get("result") not in ("yes", "no"):
        continue
    ticker = row.get("ticker")
    if not ticker:
        continue
    if ticker in settled and settled[ticker] != row["result"]:
        raise SystemExit(f"conflicting settlement rows for {ticker}")
    settled[ticker] = row["result"]

excluded = set()
for path in PRIOR_FILES:
    if not path.exists():
        continue
    for r in json.loads(path.read_text()).get("rows", []):
        if "ticker" in r and "side" in r:
            excluded.add((r["ticker"], r["side"]))

# --- pair early and late quotes by leg ---
by_leg = defaultdict(list)
for line_no, line in enumerate(LOG.open()):
    try:
        row = json.loads(line)
    except json.JSONDecodeError:
        continue
    if row.get("src") != "live":
        continue
    ticker = row.get("ticker")
    if ticker not in settled or ticker is None:
        continue
    side = row.get("side")
    if side not in ("yes", "no"):
        continue
    if row.get("ask") is None or row.get("bid") is None:
        continue
    try:
        ask = float(row["ask"])
        bid = float(row["bid"])
    except (TypeError, ValueError):
        continue
    if not (math.isfinite(ask) and math.isfinite(bid) and 0.0 < bid < ask < 1.0):
        continue
    if ask - bid > 0.06:
        continue
    tip = parse_ts(row.get("tip"))
    logged = parse_ts(row.get("logged_at"))
    if tip is None or logged is None:
        continue
    lead = (tip - logged).total_seconds() / 3600.0
    if lead < 0.0 or lead > 8.0:
        continue
    leg = row.get("leg") or f"{ticker}:{side}"
    by_leg[leg].append((lead, (ask + bid) / 2.0, ask, bid, row["side"], ticker,
                        str(row.get("game_id") or row.get("event") or ""),
                        tip, row.get("sport"), row.get("market")))

raw_pairs = []
for leg_key, rows in by_leg.items():
    early = [q for q in rows if 4.0 <= q[0] <= 8.0]
    late = [q for q in rows if q[0] <= 1.0]
    if not early or not late:
        continue
    er = max(early, key=lambda q: q[0])
    lr = min(late, key=lambda q: q[0])
    if not er[6]:
        continue
    date_pt = er[7].astimezone(PT).date().isoformat()
    raw_pairs.append((er, lr, leg_key, date_pt))

hold = [p for p in raw_pairs if p[3] >= HOLDOUT_START_PT]
rows = []
for er, lr, leg_key, date_pt in sorted(hold, key=lambda x: (x[2],)):
    side, ticker = er[4], er[5]
    y = 1 if settled[ticker] == side else 0
    e, l = er[1], lr[1]
    rows.append({
        "leg": leg_key,
        "ticker": ticker,
        "side": side,
        "sport": er[8],
        "market": er[9],
        "cluster": er[6],
        "date_pt": date_pt,
        "early_lead_hours": round(er[0], 4),
        "late_lead_hours": round(lr[0], 4),
        "early_ask": er[2],
        "early_bid": er[3],
        "late_ask": lr[2],
        "late_bid": lr[3],
        "early_mid": e,
        "late_mid": l,
        "drift": l - e,
        "outcome": y,
        "brier_early": (e - y) ** 2,
        "brier_late": (l - y) ** 2,
        "brier_diff_early_minus_late": (e - y) ** 2 - (l - y) ** 2,
        "prior_round_overlap": bool((ticker, side) in excluded),
    })

clean = [r for r in rows if not r["prior_round_overlap"]]
floor = [r for r in rows if r["early_mid"] >= 0.80]


def cluster_se(group, fn):
    cells = defaultdict(list)
    for r in group:
        cells[r["cluster"]].append(fn(r))
    if not group:
        return None
    gv = np.array([sum(v) for v in cells.values()], dtype=float)
    return float(math.sqrt(len(gv) * np.var(gv)) / len(group))


def cluster_bootstrap(group, fn):
    cells = defaultdict(lambda: [0.0, 0])
    for r in group:
        cell = cells[r["cluster"]]
        cell[0] += fn(r)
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


def slope_boot(group):
    cells = defaultdict(list)
    for r in group:
        cells[r["cluster"]].append((r["late_mid"] - r["early_mid"], r["outcome"] - r["early_mid"]))
    keys = sorted(cells)
    rng = np.random.default_rng(SEED)
    draws = []
    while len(draws) < N_BOOT:
        pick = rng.integers(0, len(keys), size=len(keys))
        xs, ys = [], []
        for k in pick:
            for x, y in cells[keys[int(k)]]:
                xs.append(x)
                ys.append(y)
        X = np.c_[np.ones(len(xs)), xs]
        try:
            beta = np.linalg.lstsq(X, ys, rcond=None)[0]
        except np.linalg.LinAlgError:
            continue
        draws.append(float(beta[1]))
    draws = np.asarray(draws, dtype=float)
    return {"draws": N_BOOT, "seed": SEED, "unit": "game_cluster",
            "ci95": np.quantile(draws, [0.025, 0.975]).tolist()}


def summarize(group):
    if not group:
        return None
    n = len(group)
    y = np.array([r["outcome"] for r in group], dtype=float)
    e = np.array([r["early_mid"] for r in group], dtype=float)
    l = np.array([r["late_mid"] for r in group], dtype=float)
    ea = np.array([r["early_ask"] for r in group], dtype=float)
    la = np.array([r["late_ask"] for r in group], dtype=float)
    out = {
        "n": n,
        "games": len({r["cluster"] for r in group}),
        "dates": sorted({r["date_pt"] for r in group}),
        "hit_rate": float(y.mean()),
        "mean_early_mid": float(e.mean()),
        "mean_late_mid": float(l.mean()),
        "mean_abs_drift": float(np.mean(np.abs(l - e))),
        "brier_early": float(np.mean((e - y) ** 2)),
        "brier_late": float(np.mean((l - y) ** 2)),
        "brier_diff_early_minus_late": float(np.mean((e - y) ** 2 - (l - y) ** 2)),
        "hit_minus_early_ask": float(np.mean(y - ea)),
        "hit_minus_late_ask": float(np.mean(y - la)),
        "hit_minus_early_ask_se_game": cluster_se(group, lambda r: r["outcome"] - r["early_ask"]),
        "hit_minus_late_ask_se_game": cluster_se(group, lambda r: r["outcome"] - r["late_ask"]),
    }
    d = np.array([r["drift"] for r in group], dtype=float)
    resid = np.array([r["outcome"] - r["early_mid"] for r in group], dtype=float)
    X = np.c_[np.ones(n), d]
    beta = np.linalg.lstsq(X, resid, rcond=None)[0]
    out["drift_slope"] = float(beta[1])
    return out


primary = float(np.mean([r["brier_diff_early_minus_late"] for r in rows]))
primary_boot = cluster_bootstrap(rows, lambda r: r["brier_diff_early_minus_late"])
nba = [r for r in rows if r["sport"] == "nba"]
nba_d = np.array([r["drift"] for r in nba], dtype=float)
nba_resid = np.array([r["outcome"] - r["early_mid"] for r in nba], dtype=float)
secondary = float(np.linalg.lstsq(np.c_[np.ones(len(nba)), nba_d], nba_resid, rcond=None)[0][1])
secondary_boot = slope_boot(nba)

looks = [
    look_ledger.register_look(SAMPLE_ID, "503", "early_minus_late_brier_all",
                              primary, primary_boot["ci95"], len(rows)),
    look_ledger.register_look(SAMPLE_ID, "503", "nba_drift_slope",
                              secondary, secondary_boot["ci95"], len(nba)),
]
holm = look_ledger.holm_adjust(SAMPLE_ID)
(ROUND / "verification_holm.json").write_text(
    json.dumps({"sample_id": SAMPLE_ID, "holm_rows": holm}, indent=2, sort_keys=True) + "\n"
)

by_sport = {sp: summarize([r for r in rows if r["sport"] == sp])
            for sp in sorted({str(r["sport"]) for r in rows})}
floor_buckets = {}
for label, fn in (("drift_le_-3c", lambda r: r["drift"] <= -0.03),
                  ("flat_abs_lt_3c", lambda r: abs(r["drift"]) < 0.03),
                  ("drift_ge_+3c", lambda r: r["drift"] >= 0.03)):
    g = [r for r in floor if fn(r)]
    floor_buckets[label] = {
        "n": len(g),
        "share": (len(g) / len(floor)) if floor else None,
        "hit_rate": float(np.mean([r["outcome"] for r in g])) if g else None,
        "mean_early_mid": float(np.mean([r["early_mid"] for r in g])) if g else None,
        "mean_late_mid": float(np.mean([r["late_mid"] for r in g])) if g else None,
    }

clean_primary = float(np.mean([r["brier_diff_early_minus_late"] for r in clean])) if clean else None
clean_boot = cluster_bootstrap(clean, lambda r: r["brier_diff_early_minus_late"]) if clean else None

payload = {
    "status": "scored_exposed_diagnostic",
    "sample_id": SAMPLE_ID,
    "hypothesis": "Scout #357: early (4-8h) vs late (<=1h) Kalshi mids carry the same probability information; the late mid does not beat the early mid on Brier",
    "exposed_n": len(rows),
    "prospective_n": 0,
    "held_out_oos_n": 0,
    "promoted": False,
    "cohort": {
        "holdout_start_pt": HOLDOUT_START_PT,
        "paired_legs_all_dates": len(raw_pairs),
        "eligible_legs": len(rows),
        "games": len({r["cluster"] for r in rows}),
        "dates_present": sorted({r["date_pt"] for r in rows}),
        "by_sport": {sp: len([r for r in rows if r["sport"] == sp]) for sp in sorted({str(r["sport"]) for r in rows})},
        "prior_round_overlap_legs": len(rows) - len(clean),
        "non_overlap_legs": len(clean),
        "non_overlap_games": len({r["cluster"] for r in clean}),
        "floor_early_mid_ge_080_n": len(floor),
    },
    "selection": "src live; settled yes/no ticker; side yes/no; 0<bid<ask<1; ask-bid<=0.06; 0<=lead<=8h; early = max lead in [4,8], late = min lead in [0,1]; same leg=ticker:side; early tip US/Pacific date >= 2026-12-14; cluster by game_id else event",
    "primary_early_minus_late_brier_all": {
        "effect": primary,
        "n": len(rows),
        "games": len({r["cluster"] for r in rows}),
        "ci95_game_bootstrap": primary_boot["ci95"],
        "bootstrap": primary_boot,
    },
    "secondary_nba_drift_slope": {
        "effect": secondary,
        "n": len(nba),
        "games": len({r["cluster"] for r in nba}),
        "ci95_game_bootstrap": secondary_boot["ci95"],
        "bootstrap": secondary_boot,
    },
    "descriptive_all": summarize(rows),
    "descriptive_by_sport": by_sport,
    "descriptive_floor_early_mid_ge_080": summarize(floor),
    "descriptive_floor_drift_buckets": floor_buckets,
    "descriptive_non_overlap_subcheck": {
        "n": len(clean),
        "games": len({r["cluster"] for r in clean}),
        "dates": sorted({r["date_pt"] for r in clean}),
        "by_sport": {sp: len([r for r in clean if r["sport"] == sp]) for sp in sorted({str(r["sport"]) for r in clean})},
        "early_minus_late_brier": clean_primary,
        "ci95_game_bootstrap": clean_boot["ci95"] if clean_boot else None,
        "summary": summarize(clean),
    },
    "look_ledger": {"preflight": preflight, "registered": looks, "holm": holm},
    "source_sha256": {
        "research/forward_tracker/log.jsonl": sha256_file(LOG),
        "research/forward_tracker/results.jsonl": sha256_file(RESULTS),
        "research/model_continuous/round_503/PREREG.md": sha256_file(ROUND / "PREREG.md"),
    },
    "rows": rows,
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in payload.items() if k not in ("rows", "descriptive_by_sport", "look_ledger")}, indent=2, sort_keys=True))
print("descriptive_by_sport:")
print(json.dumps(by_sport, indent=2, sort_keys=True))
print("look_ledger:")
print(json.dumps(payload["look_ledger"], indent=2, sort_keys=True))
