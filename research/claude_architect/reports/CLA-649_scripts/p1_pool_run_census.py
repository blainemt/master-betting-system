"""CLA-649 P1: source-status census of every prewarm pool run on disk.

Read-only. Reads data/prewarm_pool/pool_*.json (JSON files written by prewarm_pool.py).
No results are opened here, so the Dec 27+ holdout is untouched.
Writes one JSONL row per pool run plus a per-leg slim extract.
"""
import glob, json, os, statistics, sys
from datetime import datetime, timezone

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-649_scripts")


def iso(s):
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


runs, legs_out = [], []
for path in sorted(glob.glob(os.path.join(ROOT, "data/prewarm_pool/pool_2026*.json"))):
    try:
        d = json.load(open(path))
    except Exception as exc:  # corrupt file
        runs.append({"file": os.path.basename(path), "error": str(exc)})
        continue
    g = iso(d.get("generated_pt"))
    mf_age = {}
    for sport, per in (d.get("model_files") or {}).items():
        if not isinstance(per, dict):
            mf_age["%s:?" % sport] = None
            continue
        for date, rec in per.items():
            if not isinstance(rec, dict):
                mf_age["%s:%s" % (sport, date)] = None
                continue
            gen = iso(rec.get("generated"))
            if gen and g:
                mf_age["%s:%s" % (sport, date)] = round((g - gen).total_seconds() / 60.0, 1)
    sh = d.get("sharp_info") or {}
    legs = d.get("legs") or []
    sharp_age = {}
    inj = {}
    live_n = 0
    live_started_min = []
    disagree = []
    startsrc = {}
    for l in legs:
        sp = (l.get("sport") or "").lower()
        if l.get("sharp_age_min") is not None:
            sharp_age.setdefault(sp, []).append(l["sharp_age_min"])
        st = str(l.get("injury_status") or "")
        if st:
            inj[st] = inj.get(st, 0) + 1
        startsrc[l.get("start_source") or "none"] = startsrc.get(l.get("start_source") or "none", 0) + 1
        su = iso(l.get("start_utc"))
        if l.get("phase") == "live":
            live_n += 1
            if su and g:
                live_started_min.append((g - su).total_seconds() / 60.0)
        if l.get("sharp_p") is not None and l.get("side_ask") is not None:
            disagree.append(l["sharp_p"] - l["side_ask"])
        legs_out.append({
            "run": os.path.basename(path)[5:18], "gen": d.get("generated_pt"), "t": l.get("ticker"),
            "sd": l.get("side"), "sport": l.get("sport"), "kind": l.get("kind"), "lt": l.get("leg_type"),
            "ask": l.get("side_ask"), "bid": l.get("side_bid"), "w": l.get("spread"), "ph": l.get("phase"),
            "su": l.get("start_utc"), "ssrc": l.get("start_source"),
            "mp": l.get("model_p"), "shp": l.get("sharp_p"), "sht": l.get("sharp_tier"),
            "shb": l.get("sharp_books"), "sha": l.get("sharp_age_min"), "shs": l.get("sharp_source"),
            "bp": l.get("best_p"), "ps": l.get("prob_source"), "inj": l.get("injury_status"),
            "prot": l.get("protected"), "player": l.get("player"),
            "min_to_start": (round((iso(l.get("start_utc")) - g).total_seconds() / 60.0, 1)
                             if iso(l.get("start_utc")) and g else None),
        })
    runs.append({
        "file": os.path.basename(path), "gen": d.get("generated_pt"), "slates": d.get("slate_dates"),
        "mode": d.get("mode"), "n_legs": len(legs), "placer_compat": d.get("placer_compatible_legs"),
        "phase": d.get("pool_by_phase"), "prob_src": d.get("prob_source_counts"),
        "sharp_fetched": sh.get("fetched"), "sharp_errors": len(sh.get("errors") or []),
        "prop_caches": sh.get("prop_caches"),
        "sharp_age_by_sport": {k: [min(v), max(v)] for k, v in sharp_age.items()},
        "model_file_age_min": mf_age, "series_errors": len(d.get("series_errors") or []),
        "injury_labels": inj, "live_legs": live_n,
        "live_started_min_max": (round(max(live_started_min), 1) if live_started_min else None),
        "start_source": startsrc,
        "sharp_minus_ask_median": (round(statistics.median(disagree), 4) if disagree else None),
        "sharp_below_ask_5c": sum(1 for x in disagree if x < -0.05), "n_sharp": len(disagree),
    })

with open(os.path.join(OUT, "p1_runs.jsonl"), "w") as f:
    for r in runs:
        f.write(json.dumps(r) + "\n")
with open(os.path.join(OUT, "p1_pool_legs.jsonl"), "w") as f:
    for r in legs_out:
        f.write(json.dumps(r) + "\n")
print(len(runs), "runs", len(legs_out), "pool-leg rows")
