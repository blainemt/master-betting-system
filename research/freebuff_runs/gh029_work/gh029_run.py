#!/usr/bin/env python3
"""Run GH-029 historical + Kalshi holdout analysis and save raw results."""
import os
import sys
import json
import math
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from gh029_lib import WORK, SPORTS, THRESHOLDS, add_multiplicity
from gh029_hist import process_sport, reversion_block, eval_gate_metrics, gate_lift_tests, hist_gate_level_tests
from gh029_holdout import prep_kalshi, build_kalshi_section


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    return o


def reversion_tests(rev, prefix):
    recs = []
    for cl_name in ["slope_event", "slope_date"]:
        sl = rev.get(cl_name)
        if not sl:
            continue
        recs.append({
            "family": "reversion_h0_slope1", "test": f"{prefix}|{cl_name}|slope_vs_1",
            "group": prefix, "cluster": cl_name.replace("slope_", ""),
            "metric": "slope", "estimate": sl["slope"],
            "ci_lo": sl["slope_ci_lo"], "ci_hi": sl["slope_ci_hi"],
            "p_event": sl["p_reversion0"], "n": sl["n"],
        })
    for cell in rev.get("outlier_cells", []):
        recs.append({
            "family": "reversion_outlier_abs_reduction",
            "test": f"{prefix}|thr{cell['threshold']}|{cell['sign']}|abs_reduction_vs_0",
            "group": prefix, "cluster": "event", "metric": "mean_abs_reduction",
            "estimate": cell["mean_abs_reduction"], "ci_lo": cell["abs_reduction_ci_lo"],
            "ci_hi": cell["abs_reduction_ci_hi"], "p_event": cell["p_abs_reduction_event"],
            "n": cell["n"],
        })
    uvc = rev.get("unchanged_vs_changed", {})
    for cl in ["event", "date"]:
        d = uvc.get(f"diff_abs_cur_unchanged_minus_changed_{cl}")
        if d:
            recs.append({
                "family": "reversion_stale_quote_keep", "test": f"{prefix}|absdev_unchanged_minus_changed|{cl}",
                "group": prefix, "cluster": cl, "metric": "mean_abs_diff",
                "estimate": d["diff"], "ci_lo": d["ci_lo"], "ci_hi": d["ci_hi"],
                "p_event": d["p"], "n": d["n_a"] + d["n_b"],
            })
    return recs


def summarize_conflict_candidates(cand):
    out = {}
    for thr in [0.0, 0.02]:
        z = cand[cand["edge"] >= thr]
        out[str(thr)] = {c: int(z[c].sum()) for c in
                         ["conflict_any", "conflict_dup", "conflict_hold", "conflict_asym",
                          "conflict_linechg_samep", "outlier8", "outlier10", "stale1"]} | {"n": int(len(z))}
    return out


def main():
    results = {
        "title": "GH-029 Quote-age decay, conflicting-pair rejection and stale-consensus haircut across multi-book snapshots",
        "historical": {},
        "kalshi_holdout": {},
        "multiplicity": {},
        "verdict": {},
    }
    all_tests = []
    trans_parts = []
    cand_parts = []
    per_sport_summary = {}
    for tag in SPORTS:
        print(f"[hist] processing {tag}", flush=True)
        summary, t, cand, cal_tests, pooled = process_sport(tag)
        summary["conflict_flags_on_candidates"] = summarize_conflict_candidates(cand)
        summary["historical_gates"] = {str(thr): eval_gate_metrics(cand, thr) for thr in THRESHOLDS}
        gl = []
        for thr in THRESHOLDS:
            gl.extend(gate_lift_tests(cand, tag, thr))
        summary["historical_gate_lift"] = gl
        lvl = hist_gate_level_tests(cand, tag)
        summary["historical_gate_level_tests"] = lvl
        all_tests.extend(cal_tests)
        all_tests.extend(gl)
        all_tests.extend(lvl)
        all_tests.extend(reversion_tests(summary["reversion_by_sport"], tag))
        per_sport_summary[tag] = summary
        trans_parts.append(t)
        cand_parts.append(cand)
        print(f"[hist] {tag} done: transitions={len(t)} candidates={len(cand)} tests={len(cal_tests)+len(gl)}", flush=True)
    results["historical"]["by_sport"] = per_sport_summary

    t_all = pd.concat(trans_parts, ignore_index=True)
    cand_all = pd.concat(cand_parts, ignore_index=True)
    pooled_rev = reversion_block(t_all, "pooled")
    all_tests.extend(reversion_tests(pooled_rev, "pooled"))
    results["historical"]["pooled_reversion"] = pooled_rev
    results["historical"]["pooled_conflict_flags_on_candidates"] = summarize_conflict_candidates(cand_all)
    results["historical"]["pooled_gates"] = {str(thr): eval_gate_metrics(cand_all, thr) for thr in THRESHOLDS}
    pgl = []
    for thr in THRESHOLDS:
        pgl.extend(gate_lift_tests(cand_all, "pooled", thr))
    results["historical"]["pooled_gate_lift"] = pgl
    plvl = hist_gate_level_tests(cand_all, "pooled")
    results["historical"]["pooled_gate_level_tests"] = plvl
    all_tests.extend(pgl)
    all_tests.extend(plvl)

    # Kalshi holdout with fixed historical transfer weights
    w_transfer = {tag: float(per_sport_summary[tag]["final_weights"]["const"]["w"]) for tag in SPORTS}
    print("[holdout] w_transfer_by_sport =", w_transfer, flush=True)
    K = pd.read_parquet(os.path.join(WORK, "kalshi_settled_snaps.parquet"))
    K = prep_kalshi(K)
    ksection, scoring, early = build_kalshi_section(K, w_transfer)
    results["kalshi_holdout"] = ksection
    all_tests.extend(ksection["calibration_tests"])
    all_tests.extend(ksection["gate_lift_tests"])
    all_tests.extend(ksection["gate_level_tests"])
    results["multiplicity"] = add_multiplicity(sanitize(all_tests))
    results["historical"]["all_tests_n"] = int(len(all_tests))
    K.to_parquet(os.path.join(WORK, "kalshi_settled_with_quotes.parquet"), index=False)

    raw_path = os.path.join(WORK, "gh029_results_raw.json")
    with open(raw_path, "w") as f:
        json.dump(sanitize(results), f, indent=2, allow_nan=False)
    print("saved", raw_path, flush=True)
    # key sanity prints
    for tag in SPORTS:
        s = per_sport_summary[tag]
        print(tag, "panel", s["panel"]["rows_pretip_after_price_filters"],
              "matched", s["panel"]["rows_matched_outcome"],
              "reversion", s["reversion_by_sport"]["slope_event"]["reversion"],
              "w_const", s["final_weights"]["const"]["w"],
              "folds", len(s["decay_folds"]))
    print("pooled rev", pooled_rev["slope_event"])
    print("K scoring cal", ksection["scoring_calibration"][:4])
    print("K early cal", ksection["scoring_calibration"][4:8])
    return results


if __name__ == "__main__":
    main()
