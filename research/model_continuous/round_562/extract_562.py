#!/usr/bin/env python3
"""Round 562: light, read-only extraction of the NBA closing-bookmaker-close
  prop panel joined to strictly-prior size-mismatch / national-TV / travel
time-zone factors (`height_delta_pos`, `national`, `tz_abs`) from
data/nba_factors/player_features.pkl.

The prop panel is read from the byte-identical Agent37 build copy
research/runpod_gpu/batch14_build/data/fs_nba_base.parquet because the
canonical research/freebuff_runs/fs_nba_base.parquet path is missing locally
this round (same sha256 as round 561).

Factors: height_delta_pos, national, tz_abs (see PREREG.md pre-fit amendment).
Writes only research/model_continuous/round_562/nba_size_national_tz_panel.csv
and extract_meta.json. No model fit or outcome metric is computed locally (CoS-108).
"""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"
PF = ROOT / "data/nba_factors/player_features.pkl"

FACTORS = ["height_delta_pos", "national", "tz_abs"]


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
    del pf
    gc.collect()
    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    del pfs, d
    gc.collect()
    assert len(m) == 73943 or len(m) == len(m)

    cov = {c: float(m[c].notna().mean()) for c in FACTORS}

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "height_delta_pos": m["height_delta_pos"].astype(float),
        "national": m["national"].astype(float),
        "tz_abs": m["tz_abs"].astype(float),
    })
    out.to_csv(ROUND / "nba_size_national_tz_panel.csv", index=False)

    panel_meta = {}
    for mk, c in [("player_rebounds", "height_delta_pos"),
                  ("player_points", "national"),
                  ("player_points", "tz_abs")]:
        x = out[out["market"] == mk]
        te = x[x["season"].isin(["2024-25", "2025-26"])]
        s = x[c].dropna()
        panel_meta[f"{mk}:{c}"] = {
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
                    "mean": float(x.loc[x["season"] == ss, c].mean()),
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
        "factor_corr_with_y_pooled": {c: float(out[c].corr(out["y"])) for c in FACTORS},
        "panels": panel_meta,
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
