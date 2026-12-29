#!/usr/bin/env python3
"""GH-031 input derivation (lightweight, streaming, read-only sources).

Builds compact derived inputs for the Agent37 walk-forward run:
  injury_timeline.csv  - one row per (snapshot file, team, athlete) from
                         data/raw/nba_v2/injuries/*.json (Tabularium-analog
                         local injury/news archive with UTC timestamps).
  results_compact.csv  - ticker,result,status from forward_tracker results.jsonl.
  lineup_times.csv     - day,started_at,finished_at from data/raw/lineups/runs/*.json.
Sources are opened read-only; outputs only under gh031_work/input_clean/.
"""
import csv
import glob
import json
import os

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs/gh031_work/input_clean")
os.makedirs(OUT, exist_ok=True)

# 1) injury timeline -------------------------------------------------------
inj_path = os.path.join(OUT, "injury_timeline.csv")
n_files = n_rows = 0
with open(inj_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file_ts_utc", "team_name", "athlete_id", "display_name",
                "last_name_upper", "status", "injury_date_utc"])
    for p in sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/injuries/*.json"))):
        try:
            with open(p) as fh:
                d = json.load(fh)
        except Exception as e:
            print("skip", p, e)
            continue
        ts = str(d.get("timestamp", ""))
        if not ts:
            continue
        n_files += 1
        for team in d.get("injuries", []) or []:
            tname = team.get("displayName", "")
            for a in team.get("injuries", []) or []:
                ath = a.get("athlete", {}) or {}
                last = str(ath.get("lastName", "")).upper().replace("-", "").replace("'", "").replace(".", "").replace(" ", "")
                w.writerow([ts, tname, str(a.get("id", ath.get("id", ""))),
                            ath.get("displayName", ""), last,
                            a.get("status", ""), a.get("date", "")])
                n_rows += 1
print(f"injury files={n_files} rows={n_rows}")

# 2) results compact -------------------------------------------------------
res_path = os.path.join(OUT, "results_compact.csv")
n = 0
seen = {}
with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("ticker")
        if t and t not in seen:
            seen[t] = (r.get("result", ""), r.get("status", ""))
        n += 1
with open(res_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ticker", "result", "status"])
    for t, (res, st) in sorted(seen.items()):
        w.writerow([t, res, st])
print(f"results lines={n} unique_tickers={len(seen)}")

# 3) lineup times ----------------------------------------------------------
lin_path = os.path.join(OUT, "lineup_times.csv")
n = 0
with open(lin_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["day", "started_at_utc", "finished_at_utc"])
    for p in sorted(glob.glob(os.path.join(ROOT, "data/raw/lineups/runs/*.json"))):
        try:
            with open(p) as fh:
                d = json.load(fh)
        except Exception:
            continue
        w.writerow([d.get("day", ""), d.get("started_at", ""), d.get("finished_at", "")])
        n += 1
print(f"lineup files={n}")
print("done", OUT)
