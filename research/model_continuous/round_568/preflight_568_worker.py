"""Round 568 Agent37 preflight worker (outcome-free counts only).

Reads the closing-line main-line NBA prop panel from AGENT37_INPUT_DIR
(`fs_nba_base.parquet`) and writes outcome-free counts to
AGENT37_OUTPUT_DIR/preflight.json. No model fit, no outcome aggregate.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    cands = list(IN.rglob("fs_nba_base.parquet"))
    assert cands, f"fs_nba_base.parquet not found in {IN}"
    p = cands[0]
    file_sha = sha256(p)
    assert file_sha == EXPECTED_SHA, f"unexpected sha256 {file_sha}"

    d = pd.read_parquet(p, columns=["gid", "pid", "season", "market", "line",
                                    "nv_over", "actual", "over"])
    raw_rows = int(len(d))
    d = d.dropna(subset=["line", "nv_over", "actual"])
    dropped_missing = raw_rows - int(len(d))
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    ties = int((d["actual"] == d["line"]).sum())
    d = d[d["actual"] != d["line"]].copy()
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["market"] = d["market"].astype(str)
    # every gid maps to exactly one season
    assert (d.groupby("gid")["season"].nunique() == 1).all()
    assert set(d["market"].unique()) == {"player_points", "player_rebounds",
                                         "player_assists", "player_threes"}

    d["pm"] = d["pid"] + "|" + d["market"]
    gsz = d.groupby("pm").size()
    gsz_p = d.groupby("pid").size()

    meta = {
        "src_file": str(p),
        "sha256_src": file_sha,
        "raw_rows": raw_rows,
        "dropped_missing": int(dropped_missing),
        "dropped_integer_line_ties": int(ties),
        "rows": int(len(d)),
        "games": int(d["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in d.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in d["market"].value_counts().sort_index().items()},
        "n_players": int(d["pid"].nunique()),
        "n_player_market_groups": int(d["pm"].nunique()),
        "player_market_group_size": {
            "min": int(gsz.min()), "median": float(gsz.median()),
            "max": int(gsz.max()), "mean": float(gsz.mean()),
        },
        "player_group_size": {
            "n_groups": int(len(gsz_p)),
            "min": int(gsz_p.min()), "median": float(gsz_p.median()),
            "max": int(gsz_p.max()), "mean": float(gsz_p.mean()),
        },
        "p_raw_min": float(d["nv_over"].min()),
        "p_raw_max": float(d["nv_over"].max()),
        "folds": [],
    }

    for fid, test_season, train_seasons in FOLDS:
        tr = d[d["season"].isin(train_seasons)]
        te = d[d["season"] == test_season]
        assert len(tr) > 0 and len(te) > 0
        tr_g = set(tr["pm"].unique())
        unseen_rows = int((~te["pm"].isin(tr_g)).sum())
        tr_gp = set(tr["pid"].unique())
        unseen_rows_p = int((~te["pid"].isin(tr_gp)).sum())
        meta["folds"].append({
            "fold": fid, "test_season": test_season, "train_seasons": train_seasons,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "games_train": int(tr["gid"].nunique()),
            "games_test": int(te["gid"].nunique()),
            "train_player_market_groups": int(len(tr_g)),
            "test_player_market_groups": int(te["pm"].nunique()),
            "test_player_market_groups_seen_in_train": int(te["pm"].nunique() - te.loc[~te["pm"].isin(tr_g), "pm"].nunique()),
            "test_rows_unseen_player_market_group": unseen_rows,
            "test_rows_unseen_player_market_group_pct": round(100.0 * unseen_rows / len(te), 4),
            "train_players": int(len(tr_gp)),
            "test_players": int(te["pid"].nunique()),
            "test_rows_unseen_player": unseen_rows_p,
            "test_markets": {str(k): int(v) for k, v in te["market"].value_counts().sort_index().items()},
        })

    (OUT / "preflight.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("rows", "games", "n_players",
                                           "n_player_market_groups", "markets")}))


if __name__ == "__main__":
    main()
