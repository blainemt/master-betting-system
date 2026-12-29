#!/usr/bin/env python3
"""Round 507: metadata-only preflight for Scout #381 NFL chalk spread fav-yes legs."""
import glob
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
D = ROOT / "research/strategy_lab/chalk_capture/data"
SAMPLE_ID = "scout381_nfl_kalshi_spread_dec2_17_2026"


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
            if d.get("sport") != "NFL" or d.get("mtype") != "SPREAD":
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
yes = [d for d in rows if d["side"] == "yes"]
by_side = Counter(d["side"] for d in rows)
by_strike = Counter(d["strike"] for d in yes)
slices = {}
for lab, lo, hi in [("1.5-2.5", 1.5, 2.5), ("3.5-6.5", 3.5, 6.5), (">=7", 7.0, 99.0),
                    (">=3.5", 3.5, 99.0)]:
    s = [d for d in yes if lo <= d["strike"] <= hi]
    slices[lab] = {"legs": len(s), "events": len({d["event"] for d in s}),
                   "dates": len({d["pt_date"] for d in s})}
events = {d["ticker"].split("-")[1] for d in rows}

payload = {
    "round": "507",
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "snap_files": [Path(f).name for f in files],
    "cohort_metadata": {
        "eligible_legs": len(rows),
        "events": len(events),
        "by_side": dict(by_side),
        "yes_legs": len(yes),
        "yes_by_strike": {str(k): v for k, v in sorted(by_strike.items())},
        "slices": slices,
        "all_events_settled": all(d["ticker"] in settled for d in rows),
    },
    "source_sha256": {
        "research/strategy_lab/chalk_capture/data/settled.jsonl": sha256(D / "settled.jsonl"),
        **{f"research/strategy_lab/chalk_capture/data/{Path(f).name}": sha256(Path(f))
           for f in files},
    },
}
(ROUND / "look_preflight.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
print(json.dumps({"preflight": preflight, "cohort": payload["cohort_metadata"]}, indent=2))
