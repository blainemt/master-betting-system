#!/usr/bin/env python3
"""Stage compact read-only inputs for the RFC-DREAM-20261227-01 benchmark.

Creates research/freebuff_runs/dream_rfc_work/input/ with copies/extracts of
shared derived files only (never opens SQLite, never touches data/ DBs).
Run from /workspace/master-betting:
    python3 research/freebuff_runs/dream_rfc_work/stage_inputs.py
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs/dream_rfc_work"
OUT = HERE / "input"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # period real-ask panel: close_time UTC -> America/New_York ET slate_date
    sys.path.insert(0, str(ROOT / "research/freebuff_runs/master_audit_work"))
    from period_loader import load_period_panel
    pp = load_period_panel()
    pp.to_parquet(OUT / "period_panel.parquet", index=False)
    copies = [
        ("research/freebuff_runs/_fbq711_work/f3_panel.parquet", "f3_panel.parquet"),
        ("research/freebuff_runs/fbq404_work/shadow_sim.parquet", "shadow_sim.parquet"),
        ("research/freebuff_runs/fbqx870_work/v5_out_1/000/output/fbqx870_v5_per_date.csv",
         "fbqx870_per_date.csv"),
        ("research/freebuff_runs/fbq667_work/maker_fill_simulator.py",
         "maker_fill_simulator.py"),
    ]
    for src, dst in copies:
        shutil.copyfile(ROOT / src, OUT / dst)
    print("staged", len(list(OUT.iterdir())), "files in", OUT)


if __name__ == "__main__":
    main()
