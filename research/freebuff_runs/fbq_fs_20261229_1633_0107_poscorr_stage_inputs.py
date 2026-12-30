#!/usr/bin/env python3
"""Stage compact read-only inputs for FBQ-FS-20261229-1633-0107 positive-correlation stacks V.

Lightweight control-plane step: reads existing derived/export files only (no SQLite),
writes only under research/freebuff_runs/fbq_fs_20261229_1633_0107_poscorr_work/inputs/.
Guardrails: no translated_main_fair rows are staged (only real-vig book_contract/
book_game_contract rows and real Kalshi period/F3 derived panels); no database opened.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261229_1633_0107_poscorr"
WORK = HERE / f"{STEM}_work"
INPUTS = WORK / "inputs"
T0 = time.time()
MAX_DATE = "2026-12-26"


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

    # Compact real-vig book contract rows for NFL/NHL props and NCAAB game lines
    src = HERE / "fs_parlay_legs.parquet"
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market",
            "side", "line", "ask", "fair", "hit", "actual", "price_source"]
    df = pd.read_parquet(src, columns=cols)
    df = df[df["price_source"].isin(["book_contract", "book_game_contract"])].copy()
    df = df[df["sport"].isin(["NFL", "NHL", "NCAAB"])].copy()
    df = df[df["date"].astype(str) <= MAX_DATE].copy()
    df.to_parquet(INPUTS / "book_legs.parquet", index=False)
    log("book_legs", df.shape, df.groupby(["sport", "price_source"]).size().to_dict())

    # F3 real-ask panel (NBA/NCAAB/NHL; only NHL + coverage audit used here)
    shutil.copyfile(HERE / "_fbq711_work/f3_panel.parquet", INPUTS / "f3_panel.parquet")
    log("copied f3_panel.parquet")

    # Period actual map
    shutil.copyfile(HERE / "fbq_fs_20261228_0809_0006_work/_panel_2026.pkl",
                    INPUTS / "panel_2026.pkl")
    log("copied panel_2026.pkl")

    # Minimal F3 NHL ticker -> pid/team map and NHL box actual points
    m = pd.read_parquet(HERE / "fbq_ac1229_1_work/inputs/nhl_f3_legs.parquet",
                        columns=["ticker", "player", "team", "game_key", "date", "pid", "gid"])
    m = m.drop_duplicates("ticker")
    m.to_parquet(INPUTS / "nhl_f3_map.parquet", index=False)
    log("nhl_f3_map", m.shape, "dates", str(m.date.min()), str(m.date.max()))

    b = pd.read_parquet(HERE / "fbq_ac1229_1_work/inputs/nhl_box.parquet",
                        columns=["gid", "pid", "date_et", "team", "y_points"])
    b = b[b["date_et"].astype(str) <= MAX_DATE].copy()
    b.to_parquet(INPUTS / "nhl_box.parquet", index=False)
    log("nhl_box", b.shape, "dates", str(b.date_et.min()), str(b.date_et.max()))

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
    log("inputs total MB", round(total / 1e6, 2))


if __name__ == "__main__":
    main()
