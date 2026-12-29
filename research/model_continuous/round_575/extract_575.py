#!/usr/bin/env python3
"""Round 575: light, read-only extraction of the NBA closing no-vig main-line
prop panel joined to three player skill-profile / split factors
(`p_tpa_share`, `p_ft_long`, `split_b2b_reb`) from
data/nba_factors/player_features.pkl.

Reads the byte-identical Agent37 build copy
research/runpod_gpu/batch14_build/data/fs_nba_base.parquet
(sha256 c19cd1c2...).

Writes only research/model_continuous/round_575/nba_player_skill_splits_panel.csv
and extract_meta.json (outcome-free counts/distributions only; no model fit,
no outcome-conditioned statistic; CoS-108).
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
EXPECTED_PF_SHA = "d9ee10f73a9ca5bad466bce5736a772fb3855dcb8844ed084068811dcb8f9c53"

FACTORS = ["p_tpa_share", "p_ft_long", "split_b2b_reb"]
MARKET_FACTOR = {
    "player_threes": "p_tpa_share",
    "player_points": "p_ft_long",
    "player_rebounds": "split_b2b_reb",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    fb_sha = sha256(SRC)
    pf_sha = sha256(PF)
    assert fb_sha == EXPECTED_SHA, f"unexpected fs_nba_base sha256 {fb_sha}"
    assert pf_sha == EXPECTED_PF_SHA, f"unexpected player_features sha256 {pf_sha}"

    cols = ["gid", "pid", "season", "market", "line", "nv_over", "actual", "over"]
    d = pd.read_parquet(SRC, columns=cols)
    raw_rows = int(len(d))
    d = d.dropna(subset=["line", "nv_over", "actual"])
    dropped_missing = raw_rows - int(len(d))
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    ties = int((d["actual"] == d["line"]).sum())
    assert ties == 0
    d = d[d["actual"] != d["line"]].copy()
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["market"] = d["market"].astype(str)
    assert (d.groupby("gid")["season"].nunique() == 1).all()
    assert set(d["market"].unique()) == {
        "player_points", "player_rebounds", "player_assists", "player_threes"
    }

    pf = pd.read_pickle(PF)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pfs = pf[["gid", "pid"] + FACTORS].drop_duplicates(["gid", "pid"])
    assert len(pfs) == pf[["gid", "pid"]].drop_duplicates().shape[0]
    del pf
    gc.collect()

    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    del pfs, d
    gc.collect()
    assert len(m) == 73943

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"],
        "market": m["market"],
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "p_tpa_share": m["p_tpa_share"].astype(float),
        "p_ft_long": m["p_ft_long"].astype(float),
        "split_b2b_reb": m["split_b2b_reb"].astype(float),
    })
    out.to_csv(ROUND / "nba_player_skill_splits_panel.csv", index=False)

    meta = {
        "src": str(SRC),
        "sha256_src": fb_sha,
        "sha256_player_features": pf_sha,
        "raw_rows": raw_rows,
        "dropped_missing": dropped_missing,
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {
            str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().sort_index().items()
        },
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "factors": {},
        "corr_with_p_raw": {},
        "corr_with_line": {},
        "season_stats": {},
        "market_preflight": {},
    }
    for c in FACTORS:
        s = pd.to_numeric(out[c], errors="coerce")
        meta["factors"][c] = {
            "missing_pct": float(100.0 * s.isna().mean()),
            "min": float(s.min()),
            "median": float(s.median()),
            "max": float(s.max()),
            "mean": float(s.mean()),
            "std": float(s.std()),
        }
        meta["corr_with_p_raw"][c] = float(s.corr(out["p_raw"]))
        meta["corr_with_line"][c] = float(s.corr(out["line"]))
    for season, g in out.groupby("season"):
        st = {"rows": int(len(g)), "games": int(g["gid"].nunique()), "factors": {}}
        for c in FACTORS:
            s = pd.to_numeric(g[c], errors="coerce")
            st["factors"][c] = {
                "missing_pct": float(100.0 * s.isna().mean()),
                "min": float(s.min()),
                "median": float(s.median()),
                "max": float(s.max()),
                "mean": float(s.mean()),
                "std": float(s.std()),
            }
        meta["season_stats"][season] = st
    # Outcome-free per-market counts and factor distributions (no y used).
    for mk in sorted(out["market"].unique()):
        g = out[out["market"] == mk]
        f = MARKET_FACTOR.get(mk)
        test = g[g["season"].isin(["2024-25", "2025-26"])]
        f1 = g[g["season"] == "2024-25"]
        f2 = g[g["season"] == "2025-26"]
        info = {
            "rows": int(len(g)),
            "games": int(g["gid"].nunique()),
            "test_rows": int(len(test)),
            "test_games": int(test["gid"].nunique()),
            "fold1_test_rows": int(len(f1)),
            "fold1_test_games": int(f1["gid"].nunique()),
            "fold2_test_rows": int(len(f2)),
            "fold2_test_games": int(f2["gid"].nunique()),
            "train_fold1_rows": int((g["season"] == "2023-24").sum()),
            "train_fold1_games": int(g.loc[g["season"] == "2023-24", "gid"].nunique()),
            "train_fold2_rows": int(g["season"].isin(["2023-24", "2024-25"]).sum()),
            "train_fold2_games": int(g.loc[g["season"].isin(["2023-24", "2024-25"]), "gid"].nunique()),
            "factor": f,
            "factor_stats": {},
            "missing_by_season": {},
            "corr_factor_p_raw": None,
            "corr_factor_line": None,
        }
        if f:
            s = pd.to_numeric(g[f], errors="coerce")
            info["factor_stats"] = {
                "missing_pct": float(100.0 * s.isna().mean()),
                "min": float(s.min()),
                "median": float(s.median()),
                "max": float(s.max()),
                "mean": float(s.mean()),
                "std": float(s.std()),
            }
            for season in ["2023-24", "2024-25", "2025-26"]:
                sg = g[g["season"] == season]
                ss = pd.to_numeric(sg[f], errors="coerce")
                info["missing_by_season"][season] = {
                    "missing_pct": float(100.0 * ss.isna().mean()),
                    "mean": float(ss.mean()) if ss.notna().any() else None,
                    "std": float(ss.std()) if ss.notna().any() else None,
                }
            info["corr_factor_p_raw"] = float(s.corr(g["p_raw"]))
            info["corr_factor_line"] = float(s.corr(g["line"]))
        meta["market_preflight"][mk] = info

    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("rows", "games", "seasons", "markets", "factors")}, indent=2))
    print(json.dumps(meta["market_preflight"], indent=2))


if __name__ == "__main__":
    main()
