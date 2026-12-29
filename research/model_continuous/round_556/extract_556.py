#!/usr/bin/env python3
"""Round 556: light, read-only extraction of the NBA closing-bookmaker-close
prop panel columns needed for the off-box (Agent37) walk-forward test of
prior blowout-script context.

Writes only research/model_continuous/round_556/nba_blowout_panel.csv and
extract_meta.json. No model fit or outcome metric is computed locally.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/freebuff_runs/fs_nba_base.parquet"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    cols = ["gid", "pid", "season", "market", "line", "nv_over", "actual", "over",
            "blowout_proxy", "blowout_rate_prior"]
    d = pd.read_parquet(SRC, columns=cols)
    d = d.dropna(subset=["line", "nv_over", "actual", "blowout_proxy", "blowout_rate_prior"])
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    out = pd.DataFrame({
        "gid": d["gid"].astype(str),
        "pid": d["pid"].astype(str),
        "season": d["season"].astype(str),
        "market": d["market"].astype(str),
        "line": d["line"].astype(float),
        "p_raw": d["nv_over"].astype(float),
        "y": d["over"].astype(int),
        "blowout_proxy": d["blowout_proxy"].astype(float),
        "blowout_rate_prior": d["blowout_rate_prior"].astype(float),
    })
    out.to_csv(ROUND / "nba_blowout_panel.csv", index=False)
    meta = {
        "src": str(SRC),
        "sha256": sha256(SRC),
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "blowout_proxy": {k: float(out["blowout_proxy"].agg(k)) for k in ("min", "median", "max", "std")},
        "blowout_rate_prior": {k: float(out["blowout_rate_prior"].agg(k)) for k in ("min", "median", "max", "std")},
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
