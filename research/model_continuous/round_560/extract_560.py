#!/usr/bin/env python3
"""Round 560: light, read-only extraction of the NBA closing-bookmaker-close
prop panel joined to strictly-prior coaching-rest / rotation factors
(`t_pull_when_leading`, `t_bench_share`) from data/nba_factors/player_features.pkl.

Writes only research/model_continuous/round_560/nba_coach_rest_panel.csv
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

FACTORS = ["t_pull_when_leading", "t_bench_share"]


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
    assert min(cov.values()) == 1.0
    assert m[FACTORS].notna().all().all()

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "t_pull_when_leading": m["t_pull_when_leading"].astype(float),
        "t_bench_share": m["t_bench_share"].astype(float),
    })
    out.to_csv(ROUND / "nba_coach_rest_panel.csv", index=False)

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
        "factors": {
            c: {k: float(out[c].agg(k)) for k in ("min", "median", "max", "std", "mean")}
            for c in FACTORS
        },
        "factor_corr_with_y": {c: float(out[c].corr(out["y"])) for c in FACTORS},
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
