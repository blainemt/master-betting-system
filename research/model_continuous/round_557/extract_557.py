#!/usr/bin/env python3
"""Round 557: light, read-only extraction of the NBA closing-bookmaker-close
prop panel joined to strictly-prior player workload / return-from-absence
factors from data/nba_factors/player_features.pkl.

Writes only research/model_continuous/round_557/nba_workload_panel.csv and
extract_meta.json. No model fit or outcome metric is computed locally (CoS-108).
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

    pf = pd.read_pickle(PF)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    fcols = ["first_back", "min_last7", "min_ewm10", "player_days_since", "missed_before"]
    pfs = pf[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    assert len(pfs) == pf[["gid", "pid"]].drop_duplicates().shape[0]
    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    assert len(m) == len(d)

    cov = {c: float(m[c].notna().mean()) for c in fcols}
    assert cov["first_back"] == 1.0 and cov["min_last7"] == 1.0
    assert m[["first_back", "min_last7"]].notna().all().all()

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "first_back": m["first_back"].astype(int),
        "min_last7": m["min_last7"].astype(float),
        "min_ewm10": m["min_ewm10"].astype(float),
        "player_days_since": m["player_days_since"].astype(float),
        "missed_before": m["missed_before"].astype(float),
    })
    out.to_csv(ROUND / "nba_workload_panel.csv", index=False)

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
        "first_back": {
            "positive_rows": int(out["first_back"].sum()),
            "rate": float(out["first_back"].mean()),
            "by_season": {str(k): int(v) for k, v in out.groupby("season")["first_back"].sum().items()},
        },
        "min_last7": {k: float(out["min_last7"].agg(k)) for k in ("min", "median", "max", "std", "mean")},
        "min_ewm10_nonnull": int(out["min_ewm10"].notna().sum()),
        "player_days_since_nonnull": int(out["player_days_since"].notna().sum()),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
