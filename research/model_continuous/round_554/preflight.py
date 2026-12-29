#!/usr/bin/env python3
"""Round 554 outcome-free preflight.

Inventories the fresh never-scored residual quote-time-log slice for
game_date_pt in {2026-12-18, 2026-12-21, 2026-12-22}, NBA player props only,
after excluding every ticker in forward_tracker log/results, chalk settlements,
and all prior round leg/event files. Checks completion flag and existence of the
NBA box-score finals (data/raw/nba_v2/box/<gid>.json) — metadata only, never
reads stat values. Writes only research/model_continuous/round_554/preflight.json.
"""
from __future__ import annotations

import glob, json, os, re, collections
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QTL_CSV = ROOT / "research/model_continuous/round_553/qtl_valid_dec18plus.csv"
DATES = ["2026-12-18", "2026-12-21", "2026-12-22"]
NBA_BOX = ROOT / "data/raw/nba_v2/box"

# scored union
scored = {}
for name, path in [("ft_log", "research/forward_tracker/log.jsonl"),
                   ("ft_results", "research/forward_tracker/results.jsonl")]:
    s = set()
    with open(ROOT / path) as fh:
        for line in fh:
            if '"ticker"' in line:
                try: s.add(str(json.loads(line)["ticker"]))
                except Exception: pass
    scored[name] = s
chalk = set()
with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as fh:
    for line in fh:
        try: chalk.add(str(json.loads(line)["ticker"]))
        except Exception: pass
scored["chalk"] = chalk

leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
for p in leg_files:
    try: d = pd.read_csv(p)
    except Exception: continue
    s = set()
    for c in ("ticker", "ticker_ml", "ticker_sp"):
        if c in d.columns:
            s |= set(d[c].dropna().astype(str))
    if s: scored[os.path.relpath(p, ROOT)] = s
union = set().union(*scored.values())

d = pd.read_csv(QTL_CSV)
d["ticker"] = d["ticker"].astype(str)
yes = d[(d["side"].astype(str).str.lower() == "yes")
        & (d["game_date_pt"].astype(str).isin(DATES))
        & (d["sport"].astype(str).str.upper() == "NBA")
        & (d["market_type"].astype(str).isin(["prop_assists","prop_points","prop_rebounds","prop_threes"]))].copy()
yes["scored"] = yes["ticker"].isin(union)
un = yes[~yes["scored"]].copy()

gids = sorted(set(un["game_id"].dropna().astype(str)))
box_ok = {}
for gid in gids:
    f = NBA_BOX / f"{gid}.json"
    if not f.exists():
        box_ok[gid] = "missing_file"; continue
    try:
        x = json.load(open(f))
        comp = x["header"]["competitions"][0]
        box_ok[gid] = "completed" if comp.get("status", {}).get("type", {}).get("completed") else "not_completed"
    except Exception:
        box_ok[gid] = "unreadable"

out = {
    "candidate_unscored_yes_nba_props": int(len(un)),
    "candidate_tickers": int(un["ticker"].nunique()),
    "overlap_with_scored_union": int(un["ticker"].isin(union).sum()),
    "games": int(un["game_id"].nunique()),
    "dates": sorted(un["game_date_pt"].astype(str).unique().tolist()),
    "by_date": {k: int(v) for k, v in un.groupby(un["game_date_pt"].astype(str)).size().items()},
    "by_date_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                       un.assign(dt=un["game_date_pt"].astype(str)).groupby(["dt","market_type"]).size().items()},
    "model_sources": {str(k): int(v) for k, v in un["model_source"].fillna("NULL").astype(str).value_counts().items()},
    "ask_min": float(un["ask"].min()), "ask_max": float(un["ask"].max()),
    "model_p_min": float(un["model_p"].min()), "model_p_max": float(un["model_p"].max()),
    "minutes_to_tip_min": float(un["minutes_to_tip"].min()),
    "minutes_to_tip_median": float(un["minutes_to_tip"].median()),
    "minutes_to_tip_max": float(un["minutes_to_tip"].max()),
    "band_p080_099": int(((un["model_p"] >= 0.80) & (un["model_p"] <= 0.99)).sum()),
    "band_p_gt090": int((un["model_p"] > 0.90).sum()),
    "box_status": {k: int(v) for k, v in collections.Counter(box_ok.values()).items()},
    "games_box_status": box_ok,
    "leg_files_examined": len(leg_files),
    "union_size": len(union),
}
(ROUND / "preflight.json").write_text(json.dumps(out, indent=2))
print(json.dumps({k: v for k, v in out.items() if k != "games_box_status"}, indent=2))
print("bad games:", {k: v for k, v in box_ok.items() if v != "completed"})
