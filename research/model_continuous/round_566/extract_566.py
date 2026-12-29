#!/usr/bin/env python3
"""Round 566: light, read-only metadata/outcome-free count check of the NBA
alt-line ladder columns in `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet`.

Does NOT build or write a panel CSV locally (local RAM is below the CoS-108
floor); the long alt table is built off-box on Agent37 from the uploaded
parquet. Writes only `extract_meta.json` with outcome-free counts, folds,
probability-band counts, missingness and structural checks. No outcome
aggregate (no realized hit/Brier/log-loss) is computed here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"
EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    fb = pq.ParquetFile(SRC)
    n_main = fb.metadata.num_rows
    base = fb.read(columns=["gid", "pid", "season", "market", "line", "actual"]).to_pandas()
    gid = base["gid"].astype(str).to_numpy()
    season = base["season"].astype(str).to_numpy()
    market = base["market"].astype(str).to_numpy()
    pid = base["pid"].astype(str).to_numpy()
    lines = base["line"].astype(float).to_numpy()
    actual = base["actual"].astype(float).to_numpy()

    parts = []
    structure_bad = 0
    hit_bad = 0
    raw_cells = {"yes": 0, "no": 0}
    p_null = {"yes": 0, "no": 0}
    for side, kmax in (("yes", 6), ("no", 8)):
        for k in range(1, kmax + 1):
            t = fb.read(columns=[f"alt_line_{side}_{k}", f"p_implied_{side}_{k}", f"hit_{side}_{k}"]).to_pandas()
            al = pd.to_numeric(t.iloc[:, 0], errors="coerce").to_numpy(float)
            pv = pd.to_numeric(t.iloc[:, 1], errors="coerce").to_numpy(float)
            hv = pd.to_numeric(t.iloc[:, 2], errors="coerce").to_numpy(float)
            m_alt = ~pd.isna(al)
            raw_cells[side] += int(m_alt.sum())
            p_null[side] += int((m_alt & pd.isna(pv)).sum())
            m = (~pd.isna(al)) & (~pd.isna(hv)) & (~pd.isna(pv)) & (pv > 0) & (pv < 1)
            structure_bad += int(((al[m] - (lines[m] - k if side == "yes" else lines[m] + k)).__abs__() > 1e-9).sum())
            if side == "yes":
                hit_bad += int((((actual[m] > al[m]).astype(float)) != hv[m]).sum())
            else:
                hit_bad += int((((actual[m] < al[m]).astype(float)) != hv[m]).sum())
            parts.append(pd.DataFrame({
                "gid": gid[m], "pid": pid[m], "season": season[m], "market": market[m],
                "side": side, "k": k, "alt_line": al[m], "p": pv[m],
            }))

    a = pd.concat(parts, ignore_index=True)
    key_dupes = int(a.duplicated(["gid", "pid", "market", "side", "k"]).sum())
    alt_dupes = int(a.duplicated(["gid", "pid", "market", "side", "alt_line"]).sum())
    n = len(a)
    test_mask = a["season"].isin(["2024-25", "2025-26"])
    bands = {}
    for lo, hi in [(0.0, 0.5), (0.5, 0.70), (0.70, 0.80), (0.80, 0.85),
                   (0.85, 0.90), (0.90, 0.95), (0.95, 1.0)]:
        m = (a["p"] >= lo) & (a["p"] < hi if hi < 1.0 else a["p"] <= 1.0)
        sub = a[m]
        tst = sub[sub["season"].isin(["2024-25", "2025-26"])]
        bands[f"{lo:.2f}_{hi:.2f}"] = {
            "n": int(len(sub)), "games": int(sub["gid"].nunique()),
            "seasons": sub["season"].value_counts().sort_index().to_dict(),
            "side": sub["side"].value_counts().to_dict(),
            "test_n": int(len(tst)), "test_games": int(tst["gid"].nunique()),
            "fold1_2425": int((tst["season"] == "2024-25").sum()),
            "fold2_2526": int((tst["season"] == "2025-26").sum()),
        }

    meta = {
        "src": str(SRC),
        "sha256_src_parquet": sha256(SRC),
        "sha_expected": EXPECTED_SHA,
        "sha_match": sha256(SRC) == EXPECTED_SHA,
        "main_rows": int(n_main),
        "main_games": int(base["gid"].nunique()),
        "raw_alt_cells": raw_cells,
        "p_implied_null_cells": p_null,
        "complete_rungs": int(n),
        "complete_games": int(a["gid"].nunique()),
        "complete_by_side": a["side"].value_counts().to_dict(),
        "complete_by_side_season": {f"{s}|{se}": int(v) for (s, se), v in a.groupby(["side", "season"]).size().items()},
        "complete_by_season": a["season"].value_counts().sort_index().to_dict(),
        "complete_by_market": a["market"].value_counts().to_dict(),
        "test_n": int(test_mask.sum()),
        "test_games": int(a.loc[test_mask, "gid"].nunique()),
        "test_by_season": a.loc[test_mask, "season"].value_counts().sort_index().to_dict(),
        "test_by_market": a.loc[test_mask, "market"].value_counts().to_dict(),
        "folds": [
            {"fold": 1, "train": ["2023-24"], "test": "2024-25"},
            {"fold": 2, "train": ["2023-24", "2024-25"], "test": "2025-26"},
        ],
        "structure_bad_cells": int(structure_bad),
        "hit_mismatch_cells": int(hit_bad),
        "duplicate_keys_gid_pid_market_side_k": key_dupes,
        "duplicate_alt_line_keys": alt_dupes,
        "p_range_yes": [float(a.loc[a["side"] == "yes", "p"].min()), float(a.loc[a["side"] == "yes", "p"].max())],
        "p_range_no": [float(a.loc[a["side"] == "no", "p"].min()), float(a.loc[a["side"] == "no", "p"].max())],
        "bands": bands,
        "outcome_metrics_computed_locally": False,
        "written_at_note": "outcome-free metadata only; written 2026-12-27 ~16:35 PT",
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in (
        "sha_match", "main_rows", "complete_rungs", "complete_games",
        "complete_by_side", "complete_by_season", "test_n", "test_games",
        "structure_bad_cells", "hit_mismatch_cells",
        "duplicate_keys_gid_pid_market_side_k", "p_range_yes", "p_range_no")}, indent=2))


if __name__ == "__main__":
    main()
