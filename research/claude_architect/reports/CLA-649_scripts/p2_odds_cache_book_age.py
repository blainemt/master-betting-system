"""CLA-649 P2: true book freshness inside the cached Odds API game payloads.

Read-only. For each data/prewarm_pool/odds_cache/game_<sport>.json, compare the file mtime
(what prewarm_pool.py reports as sharp_age_min) with each bookmaker's own last_update and with
each event's commence_time. Prices only; no results are read.
"""
import json, os, statistics, glob
from datetime import datetime, timezone

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-649_scripts/p2_book_age.json")
SHARP = {"pinnacle", "circa", "circasports", "bookmaker", "betonlineag", "lowvig"}


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def q(v, p):
    if not v:
        return None
    v = sorted(v)
    return round(v[min(len(v) - 1, int(p * len(v)))], 1)


res = {}
for path in sorted(glob.glob(os.path.join(ROOT, "data/prewarm_pool/odds_cache/game_*.json"))):
    sport = os.path.basename(path)[5:-5]
    mtime = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
    data = json.load(open(path))
    lag_all, lag_sharp, lag_sharp_pre = [], [], []
    n_ev = n_live = n_pre = 0
    books_per_ev, sharp_per_ev = [], []
    pinn = 0
    hours_to_start = []
    for ev in data:
        n_ev += 1
        c = iso(ev.get("commence_time"))
        live = c is not None and c <= mtime
        n_live += live
        n_pre += (not live)
        if c is not None and not live:
            hours_to_start.append((c - mtime).total_seconds() / 3600.0)
        bks = ev.get("bookmakers") or []
        books_per_ev.append(len(bks))
        sharp_per_ev.append(sum(1 for b in bks if b.get("key") in SHARP))
        pinn += any(b.get("key") == "pinnacle" for b in bks)
        for b in bks:
            lu = iso(b.get("last_update"))
            if lu is None:
                continue
            lag = (mtime - lu).total_seconds() / 60.0
            lag_all.append(lag)
            if b.get("key") in SHARP:
                lag_sharp.append(lag)
                if not live:
                    lag_sharp_pre.append(lag)
    res[sport] = {
        "file_mtime_utc": mtime.isoformat(), "events": n_ev, "events_started_at_fetch": n_live,
        "events_pregame": n_pre, "events_with_pinnacle": pinn,
        "books_per_event_median": statistics.median(books_per_ev) if books_per_ev else None,
        "sharp_books_per_event_median": statistics.median(sharp_per_ev) if sharp_per_ev else None,
        "events_with_zero_sharp_books": sum(1 for x in sharp_per_ev if x == 0),
        "book_lag_min_all_p50_p90_max": [q(lag_all, 0.5), q(lag_all, 0.9), (round(max(lag_all), 1) if lag_all else None)],
        "book_lag_min_sharp_pregame_p50_p90_max": [q(lag_sharp_pre, 0.5), q(lag_sharp_pre, 0.9),
                                                    (round(max(lag_sharp_pre), 1) if lag_sharp_pre else None)],
        "hours_to_start_p10_p50_p90": [q(hours_to_start, 0.1), q(hours_to_start, 0.5), q(hours_to_start, 0.9)],
    }
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps(res, indent=1))
