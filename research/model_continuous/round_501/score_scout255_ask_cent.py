#!/usr/bin/env python3
"""Score the preregistered round 501 Scout #255 ask-cent test on chalk_capture settled legs."""
import gzip
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
DATA = ROOT / "research/strategy_lab/chalk_capture/data"
OUTPUT = ROUND / "scout255_ask_cent_result.json"
SAMPLE_ID = "scout255_ask_cent_chalk_dec2_17_2026"
N_BOOT = 2000
SEED = 501255
HORIZON = 5.0
MAX_SPREAD = 0.05 + 1e-9
ASK_LO, ASK_HI = 0.88, 0.995


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

preflight = look_ledger.check_planned_looks({SAMPLE_ID: 2})

# --- settlement rows (first appearance kept; conflicts fail) ---
settled = {}
for line in (DATA / "settled.jsonl").open():
    if not line.strip():
        continue
    row = json.loads(line)
    ticker = row.get("ticker")
    result = row.get("result")
    if not ticker:
        continue
    if ticker in settled:
        if settled[ticker] != result:
            raise SystemExit(f"conflicting settlement rows for {ticker}")
        continue
    settled[ticker] = result

# --- snapshots: nearest to 5h before occurrence, spread <= 5c, ask in capture range ---
best = {}
snap_files = sorted(DATA.glob("snap_*.jsonl.gz"))
for path in snap_files:
    with gzip.open(path, "rt") as stream:
        for line_no, line in enumerate(stream):
            if not line.strip():
                continue
            row = json.loads(line)
            ticker = row.get("ticker")
            side = row.get("side")
            if ticker not in settled or settled[ticker] not in ("yes", "no"):
                continue
            if side not in ("yes", "no"):
                continue
            try:
                ask = float(row["ask"])
                bid = float(row["bid"])
                spread = float(row.get("spread", ask - bid))
                hours = float(row["hours_to_occ"])
            except (KeyError, TypeError, ValueError):
                continue
            if not (0.0 < bid < ask < 1.0):
                continue
            if not (ASK_LO - 1e-9 <= ask <= ASK_HI + 1e-9):
                continue
            if spread > MAX_SPREAD:
                continue
            if not (0.0 < hours <= 16.0):
                continue
            event = row.get("event") or ""
            if not event:
                continue
            key = (ticker, side)
            dist = abs(hours - HORIZON)
            fetch_ts = str(row.get("fetch_ts") or "")
            order = (str(path), line_no)
            candidate = (dist, fetch_ts, order, row)
            prior = best.get(key)
            if prior is None:
                best[key] = candidate
            else:
                if (candidate[0], candidate[1], candidate[2]) < (prior[0], prior[1], prior[2]):
                    best[key] = candidate

rows = []
for key in sorted(best):
    _dist, _fetch, _order, row = best[key]
    ask = float(row["ask"])
    ask_cents = int(round(ask * 100))
    mod5 = ask_cents % 5
    outcome = 1 if settled[row["ticker"]] == row["side"] else 0
    p = min(max(ask, 0.001), 0.999)
    rows.append({
        "ticker": row["ticker"],
        "side": row["side"],
        "event": row["event"],
        "sport": row.get("sport"),
        "mtype": row.get("mtype"),
        "pt_date": row.get("pt_date"),
        "occ": row.get("occ"),
        "hours_to_occ": float(row["hours_to_occ"]),
        "ask": ask,
        "bid": float(row["bid"]),
        "spread": float(row.get("spread", ask - float(row["bid"]))),
        "ask_cents": ask_cents,
        "cent_mod5": mod5,
        "tagged": mod5 == 1,
        "outcome": outcome,
        "residual_y_minus_ask": outcome - ask,
        "brier_ask": (ask - outcome) ** 2,
        "logloss_ask": -(outcome * math.log(p) + (1 - outcome) * math.log(1 - p)),
    })

if not rows:
    raise SystemExit("no eligible rows")


def summarize(group):
    if not group:
        return None
    ask = [r["ask"] for r in group]
    hit = [r["outcome"] for r in group]
    return {
        "n": len(group),
        "events": len({r["event"] for r in group}),
        "hit_rate": float(np.mean(hit)),
        "mean_ask": float(np.mean(ask)),
        "hit_minus_ask": float(np.mean(hit) - np.mean(ask)),
        "mean_residual_y_minus_ask": float(np.mean([r["residual_y_minus_ask"] for r in group])),
        "brier_ask": float(np.mean([r["brier_ask"] for r in group])),
        "logloss_ask": float(np.mean([r["logloss_ask"] for r in group])),
        "mean_spread": float(np.mean([r["spread"] for r in group])),
    }


def contrast_bootstrap(group, metric):
    cells = defaultdict(lambda: {"t_sum": 0.0, "t_n": 0, "r_sum": 0.0, "r_n": 0})
    for r in group:
        cell = cells[r["event"]]
        if r["tagged"]:
            cell["t_sum"] += r[metric]
            cell["t_n"] += 1
        else:
            cell["r_sum"] += r[metric]
            cell["r_n"] += 1
    keys = sorted(cells)
    t_sums = np.array([cells[k]["t_sum"] for k in keys], dtype=float)
    t_ns = np.array([cells[k]["t_n"] for k in keys], dtype=float)
    r_sums = np.array([cells[k]["r_sum"] for k in keys], dtype=float)
    r_ns = np.array([cells[k]["r_n"] for k in keys], dtype=float)
    rng = np.random.default_rng(SEED)
    draws = []
    while len(draws) < N_BOOT:
        pick = rng.integers(0, len(keys), size=len(keys))
        t_sum = float(t_sums[pick].sum())
        t_n = float(t_ns[pick].sum())
        r_sum = float(r_sums[pick].sum())
        r_n = float(r_ns[pick].sum())
        if t_n == 0 or r_n == 0:
            continue
        draws.append(t_sum / t_n - r_sum / r_n)
    draws = np.asarray(draws, dtype=float)
    return {
        "draws": N_BOOT,
        "seed": SEED,
        "unit": "event_cluster",
        "ci95": np.quantile(draws, [0.025, 0.975]).tolist(),
    }


tagged = [r for r in rows if r["tagged"]]
rest = [r for r in rows if not r["tagged"]]
tagged_summary = summarize(tagged)
rest_summary = summarize(rest)

primary = float(np.mean([r["residual_y_minus_ask"] for r in tagged]) - np.mean([r["residual_y_minus_ask"] for r in rest]))
primary_boot = contrast_bootstrap(rows, "residual_y_minus_ask")
secondary = float(np.mean([r["brier_ask"] for r in tagged]) - np.mean([r["brier_ask"] for r in rest]))
secondary_boot = contrast_bootstrap(rows, "brier_ask")

looks = [
    look_ledger.register_look(
        SAMPLE_ID, "501", "tagged_minus_rest_hit_minus_ask",
        primary, primary_boot["ci95"], len(rows),
    ),
    look_ledger.register_look(
        SAMPLE_ID, "501", "tagged_minus_rest_brier_ask",
        secondary, secondary_boot["ci95"], len(rows),
    ),
]
holm = look_ledger.holm_adjust(SAMPLE_ID)
(ROUND / "verification_holm.json").write_text(json.dumps({"sample_id": SAMPLE_ID, "holm_rows": holm}, indent=2, sort_keys=True) + "\n")

class_names = {0: "round", 4: "one_below_round", 1: "one_above_round", 2: "other_2_7", 3: "other_3_8"}
class_summaries = {class_names[m]: summarize([r for r in rows if r["cent_mod5"] == m]) for m in (0, 4, 1, 2, 3)}
by_cents = {}
for cents in sorted({r["ask_cents"] for r in rows}):
    by_cents[str(cents)] = summarize([r for r in rows if r["ask_cents"] == cents])
by_sport = {}
for sport in sorted({str(r["sport"]) for r in rows}):
    grp = [r for r in rows if str(r["sport"]) == sport]
    by_sport[sport] = {
        "all": summarize(grp),
        "tagged": summarize([r for r in grp if r["tagged"]]),
        "rest": summarize([r for r in grp if not r["tagged"]]),
    }
by_mtype = {}
for mtype in sorted({str(r["mtype"]) for r in rows}):
    grp = [r for r in rows if str(r["mtype"]) == mtype]
    by_mtype[mtype] = {
        "all": summarize(grp),
        "tagged": summarize([r for r in grp if r["tagged"]]),
        "rest": summarize([r for r in grp if not r["tagged"]]),
    }

payload = {
    "status": "scored_exposed_diagnostic",
    "sample_id": SAMPLE_ID,
    "hypothesis": "Scout #255 ask-cent clustering: asks one cent above a round five-cent level (cents ending 1 or 6) versus all other cents, hit-minus-ask and ask Brier on settled chalk_capture legs",
    "exposed_n": len(rows),
    "prospective_n": 0,
    "held_out_oos_n": 0,
    "promoted": False,
    "cohort": {
        "eligible_legs": len(rows),
        "eligible_events": len({r["event"] for r in rows}),
        "sports": sorted({str(r["sport"]) for r in rows}),
        "date_pt_min": min(r["pt_date"] for r in rows if r.get("pt_date")),
        "date_pt_max": max(r["pt_date"] for r in rows if r.get("pt_date")),
        "settlement_fetch_note": "all outcomes present in settled.jsonl before this preregistration; exposed diagnostic",
        "snap_files": len(snap_files),
        "tagged_n": len(tagged),
        "rest_n": len(rest),
    },
    "selection": "settled result yes/no; snap ask in [0.88,0.995], 0<bid<ask<1, spread<=0.05, 0<hours_to_occ<=16; nearest snapshot to 5.0h before occurrence (tie earliest fetch_ts then sorted file/line); one row per (ticker, side); cluster event",
    "tagged_definition": "ask_cents % 5 == 1 (cents ending 1 or 6, one cent above a round five-cent level)",
    "tagged_summary": tagged_summary,
    "rest_summary": rest_summary,
    "primary_tagged_minus_rest_hit_minus_ask": {
        "effect": primary,
        "n": len(rows),
        "n_tagged": len(tagged),
        "n_rest": len(rest),
        "events_tagged": len({r["event"] for r in tagged}),
        "events_rest": len({r["event"] for r in rest}),
        "ci95_event_bootstrap": primary_boot["ci95"],
        "bootstrap": primary_boot,
    },
    "secondary_tagged_minus_rest_brier_ask": {
        "effect": secondary,
        "n": len(rows),
        "n_tagged": len(tagged),
        "n_rest": len(rest),
        "ci95_event_bootstrap": secondary_boot["ci95"],
        "bootstrap": secondary_boot,
    },
    "four_class_summary": class_summaries,
    "by_ask_cents": by_cents,
    "by_sport": by_sport,
    "by_mtype": by_mtype,
    "look_ledger": {"preflight": preflight, "registered": looks, "holm": holm},
    "round450_opened": False,
    "source_sha256": {
        "research/strategy_lab/chalk_capture/data/settled.jsonl": sha256(DATA / "settled.jsonl"),
        "snap_files_count": len(snap_files),
        "research/model_continuous/round_501/PREREG.md": sha256(ROUND / "PREREG.md"),
    },
    "rows": rows,
}
OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in payload.items() if k not in ("rows", "by_sport", "by_mtype", "by_ask_cents", "four_class_summary", "look_ledger")}, indent=2, sort_keys=True))
print("four_class_summary:")
print(json.dumps(class_summaries, indent=2, sort_keys=True))
print("by_sport:")
print(json.dumps(by_sport, indent=2, sort_keys=True))
print("look_ledger:")
print(json.dumps(payload["look_ledger"], indent=2, sort_keys=True))
