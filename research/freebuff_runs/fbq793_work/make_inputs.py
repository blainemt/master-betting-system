#!/usr/bin/env python3
"""Build compact FBQ-793 Agent37 inputs locally (streaming, low memory)."""
import json, re, glob, os
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pyarrow.compute as pc

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
INP = RUNS / "fbq793_work" / "inputs"

# 1) base tpm subset
cols = ["stat", "event_id", "gid", "pid", "date_et", "season", "player", "team", "opp",
        "line", "nv_over", "po", "actual", "min", "min_actual", "over", "home"]
t = pq.read_table(RUNS / "fs_nba_base.parquet", columns=cols)
t = t.filter(pc.equal(t["stat"], "tpm"))
df = t.to_pandas()
df.to_parquet(INP / "base_tpm.parquet", index=False)
print("base_tpm rows", len(df))

# 2) f3 player map
t = pq.read_table(RUNS / "_fbq760_work" / "f3_raw_cache.parquet",
                  columns=["ticker", "player", "sport", "series"],
                  filters=[("sport", "=", "NBA"), ("series", "=", "KXNBA3PT")])
rc = t.to_pandas()[["ticker", "player"]].drop_duplicates("ticker")
rc.to_parquet(INP / "f3_player_map.parquet", index=False)
print("f3_player_map rows", len(rc))

# 3) compact PBP 3PT player-game aggregates
re_dist = re.compile(r"(\d+)[- ]foot")
pull_words = ("pullup", "pull up", "step back", "stepback", "running", "turnaround",
              "fade away", "driving", "floating")


def norm_team(s):
    return str(s).strip().upper() if s is not None else ""


def accum(d, gid, pid, team, made, dist, assisted, pullup, corner, good):
    k = (str(gid), str(pid), str(team))
    x = d.get(k)
    if x is None:
        x = dict(gid=str(gid), pid=str(pid), team=str(team), pbp_3pa=0, pbp_3pm=0,
                 dist_sum=0.0, dist_n=0, assisted=0, pullup=0, corner=0,
                 good_pa=0, good_pm=0, hard_pa=0, hard_pm=0)
        d[k] = x
    x["pbp_3pa"] += 1
    if made:
        x["pbp_3pm"] += 1
    if dist is not None and np.isfinite(dist):
        x["dist_sum"] += float(dist); x["dist_n"] += 1
    x["assisted"] += int(assisted)
    x["pullup"] += int(pullup)
    x["corner"] += int(corner)
    if good:
        x["good_pa"] += 1; x["good_pm"] += int(made)
    else:
        x["hard_pa"] += 1; x["hard_pm"] += int(made)


acc = {}
n_slim = 0; n_raw = 0
for p in sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json"))):
    try:
        d = json.load(open(p))
    except Exception:
        continue
    gid = str(d.get("id", ""))
    tmap = {}
    for c in d.get("competitors") or []:
        tid = c.get("id"); ab = c.get("abbr") or c.get("abbreviation")
        if tid is not None and ab:
            tmap[str(tid)] = norm_team(ab)
    plays = d.get("plays") or []
    if not gid or not tmap or not plays:
        continue
    n_slim += 1
    for pl in plays:
        txt = (str(pl.get("t", "")) + " " + str(pl.get("x", ""))).lower()
        if "three point" not in txt:
            continue
        ath = pl.get("ath") or []
        if not ath or ath[0] is None:
            continue
        tid = str(pl.get("tm", ""))
        team = tmap.get(tid, "")
        if not team:
            continue
        made = ("makes" in txt) and ("misses" not in txt)
        m = re_dist.search(txt)
        dist = float(m.group(1)) if m else np.nan
        assisted = len(ath) > 1 and ath[1] is not None and "assist" in txt
        typ = str(pl.get("t", "")).lower()
        pullup = any(w in typ for w in pull_words)
        corner = bool(np.isfinite(dist) and dist <= 23.0)
        good = bool(corner or assisted)
        accum(acc, gid, ath[0], team, made, dist, assisted, pullup, corner, good)

for p in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/summary/*.json"))):
    try:
        d = json.load(open(p))
    except Exception:
        continue
    hdr = d.get("header") or {}
    gid = str(hdr.get("id", ""))
    comps = hdr.get("competitions") or [{}]
    tmap = {}
    for c in (comps[0].get("competitors") or []):
        tm = c.get("team") or {}
        if tm.get("id") is not None and tm.get("abbreviation"):
            tmap[str(tm["id"])] = norm_team(tm["abbreviation"])
    plays = d.get("plays") or []
    if not gid or not tmap or not plays:
        continue
    n_raw += 1
    for pl in plays:
        txt = str(pl.get("text", "")).lower()
        pa = pl.get("pointsAttempted")
        if not (pa == 3 or "three point" in txt):
            continue
        parts = pl.get("participants") or []
        if not parts:
            continue
        a0 = parts[0]
        shooter = str((a0.get("athlete") or {}).get("id", "") or "") if isinstance(a0, dict) else str(a0)
        if not shooter:
            continue
        tid = str((pl.get("team") or {}).get("id", ""))
        team = tmap.get(tid, "")
        if not team:
            continue
        made = ("makes" in txt) and ("misses" not in txt)
        m = re_dist.search(txt)
        dist = float(m.group(1)) if m else np.nan
        assisted = len(parts) > 1 and "assist" in txt
        typ = str((pl.get("type") or {}).get("text", "") or "").lower()
        pullup = any(w in typ for w in pull_words)
        corner = bool(np.isfinite(dist) and dist <= 23.0)
        good = bool(corner or assisted)
        accum(acc, gid, shooter, team, made, dist, assisted, pullup, corner, good)

pg = pd.DataFrame(list(acc.values()))
pg.to_parquet(INP / "pbp_player_games.parquet", index=False)
print("pbp slim games", n_slim, "raw games", n_raw, "player-game rows", len(pg),
      "3pa", int(pg["pbp_3pa"].sum()), "corner3pa", int(pg["corner"].sum()))
