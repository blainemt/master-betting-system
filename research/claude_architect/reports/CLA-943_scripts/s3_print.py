#!/usr/bin/env python3
"""CLA-943 stage 3: print the stage-2 result tables compactly."""
import json, os
D = os.path.dirname(os.path.abspath(__file__))
o = json.load(open(os.path.join(D, "s2_results.json")))
print("panel", o["n_panel"], "train", o["n_train"], "fwd", o["n_fwd"])
for r in o["forward_by_day_phase"]:
    print(r["phase"], r["day"], "n", r["n"], "postX", r["med_posted_x"], "legs", r["med_legs"], "lpg", r["med_lpg"], "eff", r["med_eff_gross"],
          "| e0", r["e0"].get("bias"), r["e0"].get("rmse"), "| e4", r["e4"].get("bias"), r["e4"].get("rmse"),
          "| e7", r["e7"].get("bias"), r["e7"].get("rmse"), "| e4r", r["e4r"].get("bias"), r["e4r"].get("rmse"),
          "| e7r", r["e7r"].get("bias"), r["e7r"].get("rmse"))
print("ZONES")
for r in o["by_zone"]:
    print(r["phase"], r["zone"], r["win"], "n", r["n"], "days", r["days"], "mean_y", r["mean_y"], "curve", r["curve_mean"],
          "e0rmse", r["e0"]["rmse"], "e4", r["e4"]["bias"], r["e4"]["rmse"], "e7", r["e7"]["bias"], r["e7"]["rmse"])
for k in ("pre_day_rmse", "refit_train_pre", "refit_fwd_pre", "stack_on_frozen_resid_fwd_pre", "fwd_pre_within_zone_slope", "tick_fwd",
          "compliance_fwd_by_day", "protected_picks_flag_fwd", "trim_to_rung_fwd", "maker_fwd_top", "maker_train_top", "maker_fwd_pre_resid",
          "requote_fwd", "structure", "fx_seal_check", "fx_classes"):
    print(k, json.dumps(o[k]))
print("PRE-HOLDOUT")
for r in o["pre_holdout_fill_legs"]:
    print(json.dumps(r))
print("SEALED")
for r in o["sealed_segments_dec27_29"]:
    print(json.dumps(r))
