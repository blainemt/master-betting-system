#!/usr/bin/env python3
"""Round 561: light, read-only extraction of the NBA closing-bookmaker-close
prop panel joined to strictly-prior officiating-crew / arena-scorekeeper /
rebound-channel factors (`crew_x_fta`, `arena_ast_index`, `reb_channel_ratio`)
from data/nba_factors/player_features.pkl.

Writes only research/model_continuous/round_561/nba_officiating_panel.csv
and extract_meta.json. No model fit or outcome metric is computed locally (CoS-108).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
PF = ROOT / "data/nba_factors/player_features.pkl"

FACTORS = ["crew_x_fta", "arena_ast_index", "reb_channel_ratio"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    cols = ["gid", "pid", "season", "market", "line", "nv_over", "actual", "over"]
    d = pd.read_parquet(SRC, columns=cols)
    d = d.dropna(subset=["line", "nv_over", "actual"])
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    assert set(d["market"].unique()) == {
        "player_points", "player_rebounds", "player_assists", "player_threes"
    }

    pf = pd.read_pickle(PF)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pfs = pf[["gid", "pid"] + FACTORS].drop_duplicates(["gid", "pid"])
    assert len(pfs) == pf[["gid", "pid"]].drop_duplicates().shape[0]
    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    assert len(m) == len(d)

    cov = {c: float(m[c].notna().mean()) for c in FACTORS}
    matched = m[FACTORS].notna().any(axis=1).sum()

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "crew_x_fta": m["crew_x_fta"].astype(float),
        "arena_ast_index": m["arena_ast_index"].astype(float),
        "reb_channel_ratio": m["reb_channel_ratio"].astype(float),
    })
    out.to_csv(ROUND / "nba_officiating_panel.csv", index=False)

    panel_meta = {}
    for mk, c in [("player_rebounds", "reb_channel_ratio"),
                  ("player_assists", "arena_ast_index"),
                  ("player_points", "crew_x_fta")]:
        x = out[out["market"] == mk]
        te = x[x["season"].isin(["2024-25", "2025-26"])]
        s = x[c].dropna()
        panel_meta[mk] = {
            "factor": c,
            "rows": int(len(x)),
            "games": int(x["gid"].nunique()),
            "test_rows": int(len(te)),
            "test_games": int(te["gid"].nunique()),
            "by_season": {
                ss: {
                    "rows": int((x["season"] == ss).sum()),
                    "games": int(x.loc[x["season"] == ss, "gid"].nunique()),
                    "missing_pct": float(x.loc[x["season"] == ss, c].isna().mean() * 100),
                } for ss in ("2023-24", "2024-25", "2025-26")
            },
            "stats": {k: float(s.agg(k)) for k in ("min", "median", "max", "std", "mean")},
            "corr_with_y": float(x[c].corr(x["y"])),
        }

    meta = {
        "src": str(SRC),
        "sha256_src": sha256(SRC),
        "pf_src": str(PF),
        "sha256_pf": sha256(PF),
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "join_coverage": cov,
        "join_matched_rows": int(matched),
        "factor_corr_with_y": {c: float(out[c].corr(out["y"])) for c in FACTORS},
        "panels": panel_meta,
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
