#!/usr/bin/env python3
"""Append canonical frozen-evaluator variant rows for study 0022 to experiment_log.jsonl.
Retried per variant with verification."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "fbq667_work"))
import frozen_evaluator as fe  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STUDY = "FBQ-FS-20261228-1733-0022"
FAMILY = "microstructure_rfq_timing"

shadow = pd.read_parquet(ROOT / "fbq404_work/shadow_sim.parquet")
dec = pd.read_parquet(ROOT / "fbq030_rows_dec2026.parquet")
for c in ["ask"]:
    shadow[c] = pd.to_numeric(shadow[c], errors="coerce")
    dec[c] = pd.to_numeric(dec[c], errors="coerce")
shadow = shadow[shadow["slate_date"] <= "2026-12-26"].copy()
dec = dec[dec["date"] <= "2026-12-26"].copy()

import maker_fill_simulator as mfs  # noqa: E402
std = mfs.standardize_shadow_cache(ROOT / "fbq404_work/shadow_sim.parquet")

JOBS = []

# F1: maker fills at bid, shadow test window (last panel dates)
f1_df = std[(std["fill_bid"] == 1) & (std["slate_date"] >= "2026-12-18")].copy()
f1_df = f1_df.rename(columns={"hit": "outcome", "L_bid": "price", "slate_date": "date"})
f1_df["split"] = "test"; f1_df["p_model"] = pd.to_numeric(f1_df.get("model_p"), errors="coerce")
f1_df["fee_type"] = "maker"; f1_df["fee_series"] = "maker_fee"
JOBS.append(("F1_maker_fill_bid_OOS_test", f1_df[["outcome","price","date","gid","p_model","fee_type","fee_series"]].dropna(subset=["outcome","price","date"]),
             "F1 maker fills at bid, shadow test window 2026-12-18..21, maker fee 0.0175"))

# F4: bet-all at real Kalshi ask, walk-forward OOS folds
test_dates = ["2026-12-06","2026-12-07","2026-12-08","2026-12-09","2026-12-10","2026-12-11","2026-12-12","2026-12-13","2026-12-16"]
te = dec[dec["date"].isin(test_dates)].copy()
te = te.rename(columns={"y": "outcome", "ask": "price"})
te["split"] = "test"; te["gid"] = te["date"]; te["date"] = te["date"]
te["p_model"] = np.nan; te["fee_type"] = "taker"; te["fee_series"] = "standard"
JOBS.append(("F4_real_ask_bet_all_OOS", te[["outcome","price","date","gid","p_model","fee_type","fee_series"]].dropna(subset=["outcome","price","date"]),
             "F4 bet-all at real Kalshi ask, NBA props, walk-forward OOS folds, taker fee"))

# F5 near-miss yes / inverse no
dec2 = dec.copy()
modal = dec2.groupby(["date","market"])["line"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else s.median())
dec2 = dec2.merge(modal.rename("main_line"), on=["date","market"], how="left")
def step(s):
    u = np.sort(s.unique()); d = np.diff(u); d = d[d > 0]
    return float(d.min()) if len(d) else 1.0
dec2 = dec2.merge(dec2.groupby(["date","market"])["line"].apply(step).rename("step"), on=["date","market"], how="left")
dec2["near_miss"] = (np.abs(dec2["line"] - dec2["main_line"]) == dec2["step"])
te2 = dec2[dec2["date"].isin(test_dates)].copy()
for nm, side, vid, note in [(True, "yes", "F5_near_miss_yes_OOS", "F5 near-miss YES at real Kalshi ask, OOS folds"),
                            (True, "no", "F5_near_miss_no_inverse_OOS", "F5 near-miss NO/inverse side at real Kalshi ask, OOS folds")]:
    sub = te2[(te2["near_miss"] == nm) & (te2["side"] == side)].copy()
    sub = sub.rename(columns={"y": "outcome", "ask": "price"})
    sub["split"] = "test"; sub["gid"] = sub["date"]; sub["date"] = sub["date"]
    sub["p_model"] = np.nan; sub["fee_type"] = "taker"; sub["fee_series"] = "standard"
    JOBS.append((vid, sub[["outcome","price","date","gid","p_model","fee_type","fee_series"]].dropna(subset=["outcome","price","date"]), note))

count_before = sum(1 for l in open(ROOT / "experiment_log.jsonl") if "FBQ-FS-20261228-1733-0022" in l)
logged = []
for vid, dfj, note in JOBS:
    p = Path(__file__).resolve().parent / "final" / ("tmp_preds_%s.csv" % vid)
    p.parent.mkdir(parents=True, exist_ok=True)
    dfj.to_csv(p, index=False)
    tries = 0
    while tries < 5:
        tries += 1
        try:
            m, r = fe.log_evaluation(str(p), STUDY, vid, "discard", family=FAMILY, B=1000, note=note)
            logged.append({"variant_id": vid, "n": m.get("n"), "roi_post_fee": m.get("roi_post_fee"), "brier": m.get("brier"), "tries": tries})
            break
        except Exception as e:
            if tries == 5:
                logged.append({"variant_id": vid, "error": "%s: %s" % (type(e).__name__, e)})
    try:
        p.unlink()
    except Exception:
        pass

count_after = sum(1 for l in open(ROOT / "experiment_log.jsonl") if "FBQ-FS-20261228-1733-0022" in l)
print("rows before:", count_before, "rows after:", count_after, "added:", count_after - count_before)
print(json.dumps(logged, indent=2))
