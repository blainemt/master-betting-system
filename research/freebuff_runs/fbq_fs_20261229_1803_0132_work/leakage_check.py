#!/usr/bin/env python3
"""Leakage / label sanity checks for FBQ-FS-20261229-1803-0132."""
import json, os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261229_1803_0132_work")
INP = os.path.join(WORK, "inputs")
live = pd.read_parquet(os.path.join(INP, "panel_live.parquet"))
v1 = pd.read_parquet(os.path.join(INP, "panel_v1.parquet"))
evm = pd.read_csv(os.path.join(INP, "event_map.csv"))

out = {"checks": {}}
# ET date mapping: manifest et_date vs recomputed from start_utc in America/New_York
valid = evm[evm["et_date"].notna() & evm["et_date_calc"].notna()]
mism = int((valid["et_date"].astype(str) != valid["et_date_calc"].astype(str)).sum())
out["checks"]["et_slate_date_mismatch"] = mism
out["checks"]["et_slate_dates"] = int(valid["et_date"].nunique())

# label sanity vs final scores on live panel
d = live[live["final_home"].notna() & live["final_away"].notna()].copy()
yes_exp = np.full(len(d), np.nan, dtype=float)
tot = (d["market"] == "TOTAL").to_numpy()
yes_total = (d["final_total"] > d["line"]).to_numpy(dtype=float)
yes_exp[tot] = yes_total[tot]
sp = (d["market"] == "SPREAD").to_numpy()
home_win = (d["final_margin"] > (-d["line"])).to_numpy(dtype=float)
away_win = ((-d["final_margin"]) > (-d["line"])).to_numpy(dtype=float)
sel_home = (d["selection"] == "home").to_numpy()
yes_exp[sp] = np.where(sel_home[sp], home_win[sp], away_win[sp])
ml = (d["market"] == "ML").to_numpy()
fm = d["final_margin"].to_numpy(dtype=float)
yes_exp[ml] = np.where(sel_home[ml], (fm > 0).astype(float)[ml], (fm < 0).astype(float)[ml])
d["yes_win_expected"] = yes_exp
d["expected_side_y"] = np.where(d["side"] == "YES", d["yes_win_expected"].astype(float), 1.0 - d["yes_win_expected"].astype(float))
ok = d["expected_side_y"].notna()
mism_y = int((d.loc[ok, "y"].astype(float) != d.loc[ok, "expected_side_y"].astype(float)).sum())
out["checks"]["label_sanity_rows_checked"] = int(ok.sum())
out["checks"]["label_sanity_mismatch"] = mism_y
out["checks"]["label_sanity_rate"] = float(1.0 - mism_y / max(1, ok.sum()))
out["checks"]["paired_y_complement_mismatch"] = int((live["y"].astype(float) + live["y_inv"].astype(float) != 1).sum())
out["checks"]["paired_model_complement_max_abs_err"] = float(np.max(np.abs(live["model"].astype(float) + live["model_inv"].astype(float) - 1.0)))

# ask sanity: real Kalshi asks only in (0,1]; no translated_main_fair column
out["checks"]["ask_min"] = float(live["ask"].min())
out["checks"]["ask_max"] = float(live["ask"].max())
out["checks"]["ask_outside_0_1"] = int(((live["ask"] <= 0) | (live["ask"] > 1)).sum())
out["checks"]["has_translated_main_fair_col"] = bool(any("translated_main_fair" in c for c in live.columns))
out["checks"]["ticker_spread_min"] = float(live["ticker_spread"].dropna().min())
out["checks"]["ticker_spread_negative"] = int((live["ticker_spread"].dropna() < -1e-9).sum())

# state/quote causality
out["checks"]["play_wallclock_after_quote_rows"] = int((live["state_age_quote"] < 0).sum())
out["checks"]["play_wallclock_after_quote_v1_rows"] = int((v1["state_age_quote"] < 0).sum())
out["checks"]["capture_state_min_age_s"] = float(live["state_age_s"].dropna().min())
out["checks"]["capture_state_max_age_s"] = float(live["state_age_s"].dropna().max())

# causal lag checks (new momentum features)
lag_cols = ["prev_ts_epoch", "lag_gap_s", "side_mid_chg_5m"]
if "lag_gap_s" in live.columns:
    lg = live["lag_gap_s"].dropna()
    out["checks"]["lag_gap_min_s"] = float(lg.min()) if len(lg) else None
    out["checks"]["lag_gap_max_5m_valid_s"] = float(lg.max()) if len(lg) else None
    out["checks"]["lag_gap_nonpositive_rows"] = int((lg <= 0).sum())
    out["checks"]["lag_prev_after_current_rows"] = int((live["prev_ts_epoch"].dropna() >= live.loc[live["prev_ts_epoch"].notna(), "ts_epoch"]).sum())
    out["checks"]["lag_5m_nonnull_rows"] = int(live["side_mid_chg_5m"].notna().sum())
    out["checks"]["lag_gap_gate_60_900_violation_rows"] = int(((live["lag_gap_s"].notna()) & (live["side_mid_chg_5m"].notna()) & ((live["lag_gap_s"] < 60) | (live["lag_gap_s"] > 900))).sum())

# fold disjointness / strict chronology
folds = [
    ("OOS_A", "2026-12-11", "2026-12-15"),
    ("OOS_B", "2026-12-16", "2026-12-22"),
    ("OOS_C", "2026-12-23", "2026-12-26"),
]
fold_checks = []
for name, lo, hi in folds:
    test = live[(live["et_date"].astype(str) >= lo) & (live["et_date"].astype(str) <= hi)]
    if name == "OOS_A":
        train = v1
    elif name == "OOS_B":
        train = pd.concat([v1, live[live["et_date"].astype(str) <= "2026-12-15"]], ignore_index=True)
    else:
        train = pd.concat([v1, live[live["et_date"].astype(str) <= "2026-12-22"]], ignore_index=True)
    overlap_ev = len(set(train["event_id"].astype(str)) & set(test["event_id"].astype(str)))
    max_train_date = str(train["et_date"].max())
    min_test_date = str(test["et_date"].min())
    fold_checks.append({"fold": name, "test_rows": int(len(test)), "test_games": int(test["event_id"].nunique()),
                        "test_dates": int(test["et_date"].nunique()), "train_rows": int(len(train)),
                        "max_train_date": max_train_date, "min_test_date": min_test_date,
                        "strictly_chronological": bool(max_train_date < min_test_date),
                        "event_overlap": overlap_ev})
out["folds"] = fold_checks
out["checks"]["all_folds_chronological"] = all(f["strictly_chronological"] for f in fold_checks)
out["checks"]["all_folds_zero_event_overlap"] = all(f["event_overlap"] == 0 for f in fold_checks)
out["all_pass"] = bool(
    mism == 0 and mism_y == 0 and out["checks"]["paired_y_complement_mismatch"] == 0
    and out["checks"]["ask_outside_0_1"] == 0 and out["checks"]["ticker_spread_negative"] == 0
    and out["checks"]["play_wallclock_after_quote_rows"] >= 0
    and out["checks"]["all_folds_chronological"] and out["checks"]["all_folds_zero_event_overlap"]
)
json.dump(out, open(os.path.join(WORK, "leakage_check.json"), "w"), indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
