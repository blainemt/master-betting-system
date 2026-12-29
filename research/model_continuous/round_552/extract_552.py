#!/usr/bin/env python3
"""Round 552: light, read-only extraction of the three closing-line prop panels
into compact CSVs for off-box (Agent37) walk-forward scoring.

Reads only the needed columns from the read-only parquet panels; writes only
research/model_continuous/round_552/{nba,nfl,nhl}_panel.csv and extract_meta.json.
No model fit, no bootstrap, no outcome metrics computed locally.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/freebuff_runs"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    meta = {}

    # NBA: all main half-integer line rows
    p = SRC / "fs_nba_base.parquet"
    d = pd.read_parquet(p, columns=["gid", "pid", "season", "market", "line",
                                    "nv_over", "actual", "over"])
    d = d.dropna(subset=["line", "nv_over", "actual"])
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    out = pd.DataFrame({
        "sport": "nba",
        "market": d["market"].astype(str),
        "gid": d["gid"].astype(str),
        "pid": d["pid"].astype(str),
        "season": d["season"].astype(str),
        "p_raw": d["nv_over"].astype(float),
        "y": (d["actual"] > d["line"]).astype(int),
    })
    out.to_csv(ROUND / "nba_panel.csv", index=False)
    meta["nba"] = {"src": str(p), "sha256": sha256(p), "rows": int(len(out)),
                   "games": int(out["gid"].nunique()),
                   "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
                   "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()}}

    # NFL: modal (main-line) rows only
    p = SRC / "fs_nfl_contracts_features.parquet"
    d = pd.read_parquet(p, columns=["gid", "pid", "nfl_season", "market", "line",
                                    "modal", "modal_line", "market_p", "actual", "y"])
    d = d[d["modal"] == True].copy()
    d = d.dropna(subset=["line", "modal_line", "market_p", "actual"])
    d = d[(d["market_p"] > 0) & (d["market_p"] < 1)].copy()
    assert int((d["line"] != d["modal_line"]).sum()) == 0
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["y"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    out = pd.DataFrame({
        "sport": "nfl",
        "market": d["market"].astype(str),
        "gid": d["gid"].astype(str),
        "pid": d["pid"].astype(str),
        "season": d["nfl_season"].astype(int).astype(str),
        "p_raw": d["market_p"].astype(float),
        "y": d["y"].astype(int),
    })
    out.to_csv(ROUND / "nfl_panel.csv", index=False)
    meta["nfl"] = {"src": str(p), "sha256": sha256(p), "rows": int(len(out)),
                   "games": int(out["gid"].nunique()),
                   "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
                   "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()}}

    # NHL: modal (main-line) rows only
    p = SRC / "fs_nhl_contracts_features.parquet"
    d = pd.read_parquet(p, columns=["gid", "pid", "season", "market", "line",
                                    "modal", "market_p", "actual", "y"])
    d = d[d["modal"] == True].copy()
    d = d.dropna(subset=["line", "market_p", "actual"])
    d = d[(d["market_p"] > 0) & (d["market_p"] < 1)].copy()
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["y"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    out = pd.DataFrame({
        "sport": "nhl",
        "market": d["market"].astype(str),
        "gid": d["gid"].astype(str),
        "pid": d["pid"].astype(str),
        "season": d["season"].astype(str),
        "p_raw": d["market_p"].astype(float),
        "y": d["y"].astype(int),
    })
    out.to_csv(ROUND / "nhl_panel.csv", index=False)
    meta["nhl"] = {"src": str(p), "sha256": sha256(p), "rows": int(len(out)),
                   "games": int(out["gid"].nunique()),
                   "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
                   "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()}}

    # fold table (counts only)
    folds = {
        "nba": [{"fold": 1, "test": "2024-25", "train": ["2023-24"]},
                {"fold": 2, "test": "2025-26", "train": ["2023-24", "2024-25"]}],
        "nfl": [{"fold": 1, "test": "2024", "train": ["2023"]},
                {"fold": 2, "test": "2025", "train": ["2023", "2024"]}],
        "nhl": [{"fold": 1, "test": "2024-25", "train": ["2023-24"]},
                {"fold": 2, "test": "2025-26", "train": ["2023-24", "2024-25"]},
                {"fold": 3, "test": "2026-27", "train": ["2023-24", "2024-25", "2025-26"]}],
    }
    meta["folds"] = folds
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
