#!/usr/bin/env python3
"""Round 508: metadata-only preflight for Scout #386 NFL primetime TOTAL chalk legs."""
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
SAMPLE_ID = "scout386_nfl_kalshi_primetime_total_dec3_17_2026"


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def is_primetime(occ):
    # occ strings look like '2026-12-07T04:20:00Z' (Sunday-night slot, Monday 04:20Z)
    # or '2026-12-08T04:15:00Z' (Monday-night slot, Tuesday 04:15Z).
    if not isinstance(occ, str) or "T" not in occ:
        return False
    date_part, time_part = occ.split("T", 1)
    y, m, d = (int(x) for x in date_part.split("-"))
    import datetime
    wd = datetime.date(y, m, d).weekday()  # 0=Mon, 1=Tue
    hhmm = time_part[:5]
    return (wd == 0 and hhmm == "04:20") or (wd == 1 and hhmm == "04:15")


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
pt = [d for d in rows if is_primetime(d.get("occ"))]
other = [d for d in rows if not is_primetime(d.get("occ"))]
events = {d["ticker"].split("-")[1] for d in rows}
pt_events = sorted({d["ticker"].split("-")[1] for d in pt})
other_events = sorted({d["ticker"].split("-")[1] for d in other})

payload = {
    "round": "508",
    "sample_id": SAMPLE_ID,
    "plans": plans,
    "preflight": preflight,
    "snap_files": [Path(f).name for f in files],
    "cohort_metadata": {
        "eligible_legs": len(rows),
        "events": len(events),
        "primetime_legs": len(pt),
        "primetime_events": pt_events,
        "primetime_by_side": dict(Counter(d["side"] for d in pt)),
        "primetime_by_legs_event": dict(Counter(d["ticker"].split("-")[1] for d in pt)),
        "nonprimetime_legs": len(other),
        "nonprimetime_events": len(other_events),
        "nonprimetime_by_side": dict(Counter(d["side"] for d in other)),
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
