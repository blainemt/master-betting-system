#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0022: read-only panel build for microstructure_rfq_timing (study 0022).

Sources (derived files only, read-only):
  research/freebuff_runs/fbq404_work/shadow_sim.parquet   (shadow quotes w/ fills, 10 ET dates)
  research/freebuff_runs/fbq030_rows_dec2026.parquet      (Dec-2026 real Kalshi NBA prop asks)
No SQLite. No live APIs. All data <= 2026-12-26. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # research/freebuff_runs
OUT = HERE / "panel"
OUT.mkdir(parents=True, exist_ok=True)
CUTOFF = "2026-12-26"

SHADOW = ROOT / "fbq404_work/shadow_sim.parquet"
DEC2026 = ROOT / "fbq030_rows_dec2026.parquet"

ASK_BANDS = [
    ("ALL35-95", 0.35, 0.95),
    ("35-65", 0.35, 0.65),
    ("65-80", 0.65, 0.80),
    ("80-95", 0.80, 0.95),
]
MTT_BUCKETS = [(0.0, 30.0, "<30m"), (30.0, 60.0, "30-60m"), (60.0, 180.0, "60-180m"), (180.0, np.inf, ">180m")]


def load_shadow() -> pd.DataFrame:
    df = pd.read_parquet(SHADOW)
    for c in ["ask", "bid", "spread", "L", "model_p", "min_side_ask_pretip", "minutes_to_tip"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").fillna(0).astype(int)
    df["fill_at_L"] = pd.to_numeric(df["fill_at_L"], errors="coerce").fillna(0).astype(int)
    df["fill_at_L_plus_1c"] = pd.to_numeric(df["fill_at_L_plus_1c"], errors="coerce").fillna(0).astype(int)
    df["slate_date"] = df["slate_date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["side"] = df["side"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["entry_ts"] = pd.to_numeric(df["entry_ts"], errors="coerce")
    df = df[df["slate_date"] <= CUTOFF].copy()
    df = df.dropna(subset=["ask", "bid", "slate_date", "gid", "side"]).copy()
    # future min ask strictly after entry, per ticker-side (shadow snapshots sorted by entry_ts)
    df = df.sort_values(["ticker", "side", "entry_ts"]).reset_index(drop=True)
    g = df.groupby(["ticker", "side"], sort=False)
    df["revmin"] = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
    df["future_min_ask"] = g["revmin"].shift(-1)
    df["ask_crosses_bid_pretip"] = (df["future_min_ask"] <= df["bid"] + 1e-9).astype(int)
    df["mtt_bucket"] = pd.cut(
        df["minutes_to_tip"],
        bins=[b[0] for b in MTT_BUCKETS] + [MTT_BUCKETS[-1][1]],
        labels=[b[2] for b in MTT_BUCKETS],
        right=False,
        include_lowest=True,
    )
    df["ask_band"] = "ALL35-95"
    for label, lo, hi in ASK_BANDS[1:]:
        df.loc[(df["ask"] > lo) & (df["ask"] <= hi), "ask_band"] = label
    return df


def load_dec2026() -> pd.DataFrame:
    df = pd.read_parquet(DEC2026)
    for c in ["ask", "fee", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce").astype(int)
    df["date"] = df["date"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["market"] = df["market"].astype(str)
    df["side"] = df["side"].astype(str)
    df = df[df["date"] <= CUTOFF].copy()
    df = df.dropna(subset=["ask", "date", "sport", "market", "side", "line", "y"]).copy()
    df["implied_hit"] = 1.0 - df["ask"]  # market-implied win prob of the side bought (decimal ask)
    return df


def main() -> dict:
    shadow = load_shadow()
    dec = load_dec2026()

    shadow.to_parquet(OUT / "shadow_panel.parquet", index=False)
    dec.to_parquet(OUT / "dec_panel.parquet", index=False)

    summary = {
        "study_id": "FBQ-FS-20261228-1733-0022",
        "family": "microstructure_rfq_timing",
        "cutoff": CUTOFF,
        "shadow_rows": int(len(shadow)),
        "shadow_dates": sorted(shadow["slate_date"].unique().tolist()),
        "shadow_n_dates": int(shadow["slate_date"].nunique()),
        "shadow_sports": {k: int(v) for k, v in shadow["sport"].value_counts().items()},
        "shadow_sides": {k: int(v) for k, v in shadow["side"].value_counts().items()},
        "shadow_fill_rate": float(shadow["fill_at_L"].mean()),
        "shadow_fill_rate_1c": float(shadow["fill_at_L_plus_1c"].mean()),
        "shadow_hit_rate": float(shadow["hit"].mean()),
        "shadow_hit_among_fills": float(shadow.loc[shadow["fill_at_L"] == 1, "hit"].mean()) if shadow["fill_at_L"].sum() else None,
        "shadow_cross_pretip_rate": float(shadow["ask_crosses_bid_pretip"].mean()),
        "dec_rows": int(len(dec)),
        "dec_dates": sorted(dec["date"].unique().tolist()),
        "dec_n_dates": int(dec["date"].nunique()),
        "dec_sports": {k: int(v) for k, v in dec["sport"].value_counts().items()},
        "dec_markets": {k: int(v) for k, v in dec["market"].value_counts().items()},
        "dec_hit_rate": float(dec["y"].mean()),
        "dec_ask_mean": float(dec["ask"].mean()),
    }
    with open(OUT / "panel_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    main()
