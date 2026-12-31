#!/usr/bin/env python3
"""Lightweight input preparation for FBQ-FS-20261229-1942-0157 longshot right tail.

Copies the read-only derived inputs produced by the prior canonical panel build
(hist_legs/f3_legs/player_games/box scores; no databases are opened) into this
study's work dir, and writes a compact non-synthetic feature subset from
research/freebuff_runs/fs_parlay_legs.parquet (translated_main_fair rows are
excluded completely).
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = Path(__file__).resolve().parent
IN = HERE / "inputs"
IN.mkdir(parents=True, exist_ok=True)

PRIOR = ROOT / "research/freebuff_runs/fbq_fs_20261229_1702_0109_longshot_work/inputs"
FILES = [
    "hist_legs.parquet",
    "f3_legs.parquet",
    "player_games_hist.parquet",
    "box_nba_player_games.parquet",
    "box_nhl_player_games.parquet",
    "coverage_audit.json",
    "inputs_meta.json",
]
for f in FILES:
    src = PRIOR / f
    dst = IN / f
    if not dst.exists():
        shutil.copy2(src, dst)


def main():
    fb = ROOT / "research/freebuff_runs/fs_parlay_legs.parquet"
    cols = [
        "price_source", "sport", "season", "date", "gid", "player_key", "market", "side",
        "line", "alt_dist",
        "f_pace", "f_dvp", "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_blowout",
        "f_prior_over", "f_min_mean", "f_pct_min24", "f_ewm5_stat", "f_line_vs_modal",
        "f_target_share", "f_wopr", "f_route", "f_snap", "f_spread", "f_total", "f_rest",
        "f_toi", "f_pp_share", "f_rate_prior", "f_p_model", "f_p_market", "f_early",
        "f_tempo", "f_min_games", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
    ]
    import pyarrow.parquet as pq
    names = set(pq.ParquetFile(fb).schema_arrow.names)
    cols = [c for c in cols if c in names]
    d = pd.read_parquet(fb, columns=cols)
    n_all = len(d)
    # Hard ban: never keep translated_main_fair rows.
    d = d[d["price_source"] != "translated_main_fair"].copy()
    n_ns = len(d)
    # One row per leg key: use the YES-side row (features are keyed to the leg).
    d = d[d["side"] == "YES"].copy()
    d = d.drop(columns=["side"])
    # Compact dtype for upload size.
    for c in d.columns:
        if d[c].dtype == object:
            d[c] = d[c].astype("string")
    out = IN / "fs_features_hist.parquet"
    d.to_parquet(out, index=False, compression="zstd")
    meta = {
        "fs_parlay_legs_rows_total": int(n_all),
        "non_synthetic_rows": int(n_ns),
        "yes_side_feature_rows": int(len(d)),
        "by_source": d["price_source"].value_counts().to_dict(),
        "feature_rows_parquet": str(out.name),
        "feature_rows_bytes": int(os.path.getsize(out)),
        "banned_translated_main_fair_read": False,
        "feature_columns": [c for c in d.columns if c.startswith("f_") or c == "alt_dist"],
    }
    (IN / "fs_features_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
