#!/usr/bin/env python3
"""Round 567: light, read-only extraction of the NBA closing-bookmaker-close
prop panel joined to strictly-prior schedule/fatigue/team-tendency factors
(`home_after_trip_len`, `player_days_since` -> pre-registered `layoff_log`,
`t_blown_lead`) from data/nba_factors/player_features.pkl.

The prop panel is read from the byte-identical Agent37 build copy
research/runpod_gpu/batch14_build/data/fs_nba_base.parquet because the
canonical research/freebuff_runs/fs_nba_base.parquet path is missing locally.

Writes only research/model_continuous/round_567/nba_homecoming_layoff_blownlead_panel.csv
and extract_meta.json. No model fit or outcome metric is computed locally (CoS-108).
"""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"
PF = ROOT / "data/nba_factors/player_features.pkl"
EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"

RAW_FACTORS = ["home_after_trip_len", "player_days_since", "t_blown_lead"]
FACTORS = ["home_after_trip_len", "layoff_log", "t_blown_lead"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    fb_sha = sha256(SRC)
    assert fb_sha == EXPECTED_SHA, f"unexpected fs_nba_base sha256 {fb_sha}"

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
    pfs = pf[["gid", "pid"] + RAW_FACTORS].drop_duplicates(["gid", "pid"])
    assert len(pfs) == pf[["gid", "pid"]].drop_duplicates().shape[0]
    del pf
    gc.collect()
    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    del pfs, d
    gc.collect()
    assert len(m) == 73943

    raw_days = pd.to_numeric(m["player_days_since"], errors="coerce")
    layoff_log = np.log1p(raw_days.clip(lower=1.0, upper=60.0))
    m["layoff_log"] = layoff_log

    cov = {c: float(m[c].notna().mean()) for c in FACTORS}

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "home_after_trip_len": m["home_after_trip_len"].astype(float),
        "layoff_log": m["layoff_log"].astype(float),
        "t_blown_lead": m["t_blown_lead"].astype(float),
    })
    out.to_csv(ROUND / "nba_homecoming_layoff_blownlead_panel.csv", index=False)

    meta = {
        "src": str(SRC),
        "sha256_src": fb_sha,
        "pf_src": str(PF),
        "sha256_pf": sha256(PF),
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "join_coverage": cov,
        "factor_corr_with_y_pooled": {c: float(out[c].corr(out["y"])) for c in FACTORS},
        "panels": {},
        "factors": {
            c: {k: float(out[c].agg(k)) for k in ("min", "median", "max", "std", "mean")}
            for c in FACTORS
        },
        "raw_factor_stats": {
            "player_days_since": {
                k: float(pd.to_numeric(m["player_days_since"], errors="coerce").agg(k))
                for k in ("min", "median", "max", "std", "mean")
            },
            "player_days_since_missing_pct": float(raw_days.isna().mean() * 100),
        },
    }
    for c in FACTORS:
        te = out[out["season"].isin(["2024-25", "2025-26"])]
        s = out[c].dropna()
        meta["panels"][f"pooled:{c}"] = {
            "factor": c,
            "rows": int(len(out)),
            "games": int(out["gid"].nunique()),
            "test_rows": int(len(te)),
            "test_games": int(te["gid"].nunique()),
            "by_season": {
                ss: {
                    "rows": int((out["season"] == ss).sum()),
                    "games": int(out.loc[out["season"] == ss, "gid"].nunique()),
                    "missing_pct": float(out.loc[out["season"] == ss, c].isna().mean() * 100),
                    "mean": float(out.loc[out["season"] == ss, c].mean()),
                } for ss in ("2023-24", "2024-25", "2025-26")
            },
            "stats": {k: float(s.agg(k)) for k in ("min", "median", "max", "std", "mean")},
            "corr_with_y": float(out[c].corr(out["y"])),
        }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
