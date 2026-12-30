#!/usr/bin/env python3
"""Stage compact read-only inputs for FBQ-FS-20261229-1455-0083 positive-correlation stacks IV.

Lightweight control-plane step: reads existing derived/export files only (no SQLite),
writes only under research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/inputs/.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq_fs_20261229_1455_0083_poscorr_work"
INPUTS = WORK / "inputs"
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:5.1f}s]", *a, flush=True)


def main():
    INPUTS.mkdir(parents=True, exist_ok=True)
    # Period panel from read-only snapshots + mk_*.json via shared loader
    sys.path.insert(0, str(HERE / "master_audit_work"))
    from period_loader import load_period_panel
    p = load_period_panel()
    p.to_parquet(INPUTS / "period_panel.parquet", index=False)
    log("period_panel", p.shape, "dates", p.et_date.nunique(), p.et_date.min(), p.et_date.max())

    copies = [
        (HERE / "fbq_fs_20261228_0809_0006_work/_panel_2026.pkl", "panel_2026.pkl"),
        (HERE / "fbq795_work/hist_panel.parquet", "hist_panel.parquet"),
        (HERE / "_fbq711_work/f3_panel.parquet", "f3_panel.parquet"),
        (HERE / "fbq795_work/f3_panel.parquet", "f3_detail.parquet"),
        (ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet",
         "nba_box_player_games.parquet"),
    ]
    for src, dst in copies:
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copyfile(src, INPUTS / dst)
        log("copied", dst, src.stat().st_size)

    # Coverage counts for Dec-2026 F3 panel provenance (streaming; no DB)
    snap_dir = ROOT / "research/model_continuous/quote_time_log/log"
    snaps = len(list(snap_dir.glob("snap_*.parquet"))) if snap_dir.exists() else 0
    bin_rows = 0
    res_jl = ROOT / "research/forward_tracker/results.jsonl"
    with open(res_jl) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if str(o.get("result", "")).lower() in ("yes", "no"):
                bin_rows += 1
    cov = {"quote_time_log_snap_files": int(snaps),
           "results_jsonl_binary_rows": int(bin_rows)}
    with open(INPUTS / "local_coverage.json", "w") as fh:
        json.dump(cov, fh, indent=1)
    log("coverage", cov)
    total = sum(f.stat().st_size for f in INPUTS.iterdir() if f.is_file())
    log("inputs total bytes", total)


if __name__ == "__main__":
    main()
