#!/usr/bin/env python3
"""Round 570: light, read-only extraction of the NBA closing no-vig main-line
prop panel plus the pregame bookmaker vig-structure columns (overround,
vig_skew, nbooks_all) and descriptive market-structure columns.

Reads the byte-identical Agent37 build copy
research/runpod_gpu/batch14_build/data/fs_nba_base.parquet (canonical
research/freebuff_runs/fs_nba_base.parquet path is missing locally).

Writes only research/model_continuous/round_570/nba_vig_structure_panel.csv
and extract_meta.json (outcome-free counts/distributions only; no model fit,
no outcome-conditioned statistic; CoS-108).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet"
EXPECTED_SHA = "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07"

FACTORS = ["overround", "vig_skew", "nbooks_all"]
EXTRA = ["best_po", "best_pu", "lead_min", "open_med", "has_move", "vig_raw_gap"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    fb_sha = sha256(SRC)
    assert fb_sha == EXPECTED_SHA, f"unexpected fs_nba_base sha256 {fb_sha}"

    cols = ["gid", "pid", "season", "market", "line", "nv_over", "po", "pu",
            "nbooks_all", "actual", "over", "best_po", "best_pu", "lead_min",
            "open_med", "has_move"]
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

    po = pd.to_numeric(d["po"], errors="coerce")
    pu = pd.to_numeric(d["pu"], errors="coerce")
    nv = pd.to_numeric(d["nv_over"], errors="coerce")
    assert po.notna().all() and pu.notna().all() and nv.notna().all()
    dv = np.abs(po / (po + pu) - nv)
    # po/pu are marginal consensus medians and nv_over is the per-book no-vig
    # median, so they differ slightly (outcome-free structural check); guard
    # only against gross inconsistency and report the exact max diff.
    assert float(dv.max()) < 0.01, f"nv_over vs po/(po+pu) max diff {dv.max()}"

    overround = po + pu
    # Amended (PREREG_CORRECTION.md, outcome-free): over-side vig share
    # deviation from proportional vig allocation:
    #   share = (po - nv_over) / (overround - 1); vig_skew = share - nv_over.
    # The original raw gap (po - nv_over) correlated 0.930 with p_raw.
    vig_skew = (po - nv) / (overround - 1.0) - nv
    vig_raw_gap = po - nv
    nbooks = pd.to_numeric(d["nbooks_all"], errors="coerce")
    assert nbooks.notna().all()
    assert np.isfinite(vig_skew.to_numpy(float)).all()

    out = pd.DataFrame({
        "gid": d["gid"],
        "pid": d["pid"],
        "season": d["season"],
        "market": d["market"],
        "line": d["line"].astype(float),
        "p_raw": nv.astype(float),
        "y": d["over"].astype(int),
        "po": po.astype(float),
        "pu": pu.astype(float),
        "overround": overround.astype(float),
        "vig_skew": vig_skew.astype(float),
        "nbooks_all": nbooks.astype(float),
        "best_po": pd.to_numeric(d["best_po"], errors="coerce").astype(float),
        "best_pu": pd.to_numeric(d["best_pu"], errors="coerce").astype(float),
        "lead_min": pd.to_numeric(d["lead_min"], errors="coerce").astype(float),
        "open_med": pd.to_numeric(d["open_med"], errors="coerce").astype(float),
        "has_move": pd.to_numeric(d["has_move"], errors="coerce").astype(float),
        "vig_raw_gap": vig_raw_gap.astype(float),
    })
    assert len(out) == 73943
    assert out[["line", "p_raw", "y"] + FACTORS].notna().all().all()

    out.to_csv(ROUND / "nba_vig_structure_panel.csv", index=False)

    def describe(s):
        return {k: float(s.agg(k)) for k in ("min", "median", "max", "std", "mean")}

    season_stats = {}
    for ss in sorted(out["season"].unique()):
        sub = out[out["season"] == ss]
        season_stats[ss] = {
            "rows": int(len(sub)),
            "games": int(sub["gid"].nunique()),
            "factors": {c: describe(sub[c]) for c in FACTORS},
        }
    # outcome-free correlations with p_raw and line (no y involved)
    corr_p = {c: float(out[c].corr(out["p_raw"])) for c in FACTORS}
    corr_line = {c: float(out[c].corr(out["line"])) for c in FACTORS}
    # outcome-free tercile cuts pooled (over all rows) for reference only
    terc_cuts = {}
    for c in FACTORS:
        q1, q2 = np.quantile(out[c].to_numpy(float), [1 / 3, 2 / 3])
        terc_cuts[c] = [float(q1), float(q2)]

    meta = {
        "src": str(SRC),
        "sha256_src": fb_sha,
        "raw_rows": raw_rows,
        "dropped_missing": int(dropped_missing),
        "dropped_integer_line_ties": ties,
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "test_rows": int(out["season"].isin(["2024-25", "2025-26"]).sum()),
        "test_games": int(out.loc[out["season"].isin(["2024-25", "2025-26"]), "gid"].nunique()),
        "nv_over_vs_po_over_po_plus_pu_max_abs_diff": float(dv.max()),
        "nv_over_vs_po_over_po_plus_pu_p99_abs_diff": float(np.quantile(dv, 0.99)),
        "nv_over_vs_po_over_po_plus_pu_mean_abs_diff": float(dv.mean()),
        "factors": {c: describe(out[c]) for c in FACTORS},
        "extra": {c: {"missing_pct": float(out[c].isna().mean() * 100),
                      **describe(out[c].dropna())} for c in EXTRA},
        "season_stats": season_stats,
        "corr_with_p_raw": corr_p,
        "corr_with_line": corr_line,
        "tercile_cuts_pooled": terc_cuts,
        "nbooks_all_value_counts": {str(int(k)): int(v) for k, v in
                                    out["nbooks_all"].value_counts().sort_index().items()},
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
