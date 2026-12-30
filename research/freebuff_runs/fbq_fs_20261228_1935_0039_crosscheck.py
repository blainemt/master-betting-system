#!/usr/bin/env python3
"""F3 Kalshi settlement vs box-score cross-check for FBQ-FS-20261228-1935-0039.

Reads the compact f3_alt_panel.parquet + box parquet inputs (no DBs).
Updates coverage_audit.json / meta.json with cross-check numbers.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
OUTDIR = ROOT / "research/freebuff_runs"
WORK = OUTDIR / "fbq_fs_20261228_1935_0039_work"
IN_DIR = WORK / "inputs"
BOX_NBA = OUTDIR / "fbq_fs_20261228_0809_0009_work/inputs/batch19_box.parquet"
BOX_NHL = ROOT / "research/runpod_gpu/batch18_build/data/nhl_box_player_games.parquet"

f3 = pd.read_parquet(IN_DIR / "f3_alt_panel.parquet")
checks = {}


def run_box(path, sport, stat_cols, date_col="date", use_game_id=True):
    b = pd.read_parquet(path)
    if "dnp" in b.columns:
        b = b[b["dnp"].fillna(False) != True].copy()
    keys = ["game_id", date_col, "player"] if use_game_id else [date_col, "player"]
    cols = keys + list(stat_cols.keys())
    cols = [c for c in cols if c in b.columns]
    b = b[cols].copy()
    if use_game_id:
        b["game_id"] = b["game_id"].astype(str)
    b["date"] = b[date_col].astype(str).str[:10]
    b["player"] = b["player"].astype(str).str.strip().str.lower()
    ids = (["game_id", "date", "player"] if use_game_id else ["date", "player"])
    long = b.melt(id_vars=ids, value_vars=list(stat_cols.keys()),
                  var_name="stat", value_name="actual")
    q = f3[f3["sport"] == sport].copy()
    if use_game_id:
        q["game_id"] = q["game_id"].astype(str)
    q["player"] = q["player"].astype(str).str.strip().str.lower()
    q["stat"] = q["market"].map(stat_cols)
    on = (["game_id", "date", "player", "stat"] if use_game_id else ["date", "player", "stat"])
    m = q.merge(long, on=on, how="left")
    matched = m["actual"].notna()
    ag = (m.loc[matched, "y_yes"].astype(float) == (m.loc[matched, "actual"] > m.loc[matched, "line"]).astype(float))
    agree_n = int(ag.sum())
    matched_n = int(matched.sum())
    out = {
        "matched": matched_n,
        "mismatch": matched_n - agree_n,
        "agree_rate": (agree_n / matched_n) if matched_n else None,
        "unmatched_quote_rows": int((~matched).sum()),
    }
    if matched_n - agree_n > 0:
        mm = m.loc[matched & ~ag, ["ticker", "date", "player", "line", "y_yes", "actual"]]
        out["mismatch_examples"] = mm.head(10).to_dict("records")
    return out


try:
    checks["nba_box"] = run_box(BOX_NBA, "NBA", {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"})
except Exception as e:
    checks["nba_box_error"] = repr(e)
try:
    checks["nhl_box"] = run_box(BOX_NHL, "NHL", {"pts": "pts", "sog": "sog"}, use_game_id=False)
except Exception as e:
    checks["nhl_box_error"] = repr(e)

for fn in ["coverage_audit.json", "meta.json"]:
    p = IN_DIR / fn
    d = json.load(open(p))
    if fn == "coverage_audit.json":
        d["box_crosscheck"] = checks
    else:
        d["f3_box_crosscheck"] = checks
    json.dump(d, open(p, "w"), indent=2)

print(json.dumps(checks, indent=2, default=str))
