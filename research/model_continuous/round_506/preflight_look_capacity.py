#!/usr/bin/env python3
"""Round 506: metadata-only preflight for Scout #380 NFL chalk total legs."""
import glob
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
SAMPLE_ID = "scout380_nfl_kalshi_total_dec2_17_2026"


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

plans = {SAMPLE_ID: 2}
preflight = look_ledger.check_planned_looks(plans)
files = sorted(glob.glob(str(D / "snap_*.jsonl.gz")))

settled = {}
for line in (D / "settled.jsonl").open():
    if not line.strip():
        continue
    try:
        r = json.loads(line)
    except Exception:
        continue
    tk, res = r.get("ticker"), r.get("result")
    if not tk:
        continue
    if tk in settled:
        if settled[tk] != res:
            raise SystemExit(f"conflicting settlement for {tk}")
        continue
    settled[tk] = res

best = {}
for fi, f in enumerate(files):
    with gzip.open(f, "rt") as fh:
        for li, line in enumerate(fh):
            d = json.loads(line)
            if d.get("sport") != "NFL" or d.get("mtype") != "TOTAL":
                continue
            tk, side = d.get("ticker"), d.get("side")
            if tk not in settled or settled[tk] not in ("yes", "no"):
                continue
            if side not in ("yes", "no"):
                continue
            ask, bid = d.get("ask"), d.get("bid")
            if not (isinstance(ask, (int, float)) and isinstance(bid, (int, float))):
                continue
            if not (0 < bid < ask < 1):
                continue
            if not (0.88 - 1e-9 <= ask <= 0.995 + 1e-9):
                continue
            if not (isinstance(d.get("spread"), (int, float)) and d["spread"] <= 0.05 + 1e-12):
                continue
            if not (0 < d.get("hours_to_occ", 0) <= 16):
                continue
            k = (tk, side)
            cand = (abs(d["hours_to_occ"] - 5.0), d.get("fetch_ts", ""), fi, li, d)
            if k not in best or cand[:4] < best[k][:4]:
                best[k] = cand

rows = [c[4] for c in best.values()]
events = defaultdict(list)
for d in rows:
    events[d["ticker"].split("-")[1]].append(d)


def median_of(rs):
    pts = []
    for d in rs:
        mid = (d["ask"] + d["bid"]) / 2
        p = mid if d["side"] == "yes" else 1 - mid
        pts.append((d["strike"], p))
    above = [q for q in pts if q[1] >= 0.5]
    below = [q for q in pts if q[1] <= 0.5]
    if not above or not below:
        return None
    a = min(above, key=lambda q: q[0])
    b = max(below, key=lambda q: q[0])
    if a[1] == b[1]:
        return a[0]
    return a[0] + (a[1] - 0.5) / (a[1] - b[1]) * (b[0] - a[0])


medians = {e: median_of(rs) for e, rs in events.items()}
cells = Counter()
for e, rs in events.items():
    M = medians[e]
    if M is None:
        cells["no_median"] += len(rs)
        continue
    for d in rs:
        side = "under" if d["side"] == "no" else "over"
        cells[(M <= 41, side, abs(d["strike"] - M) >= 7)] += 1

payload = {
    "round": "506",
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "snap_files": [Path(f).name for f in files],
    "cohort_metadata": {
        "eligible_legs": len(rows),
        "events": len(events),
        "events_with_median": sum(1 for m in medians.values() if m is not None),
        "medians": {e: round(m, 4) if m is not None else None for e, m in sorted(medians.items())},
        "cells": {str(k): v for k, v in sorted(cells.items(), key=lambda kv: str(kv[0]))},
    },
    "source_sha256": {
        "research/strategy_lab/chalk_capture/data/settled.jsonl": sha256(D / "settled.jsonl"),
        **{f"research/strategy_lab/chalk_capture/data/{Path(f).name}": sha256(Path(f)) for f in files},
    },
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({"preflight": preflight, "cohort": payload["cohort_metadata"]}, indent=2))
