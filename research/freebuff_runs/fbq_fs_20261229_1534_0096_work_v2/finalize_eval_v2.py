#!/usr/bin/env python3
"""Local lightweight finalize step for FBQ-FS-20261229-1534-0096 calibration_probability_models.

- locate Agent37 compact outputs (a37_out7/000/output)
- run frozen_evaluator.py eval on each new candidate variant x protocol x subset (n>=50)
- run blind_recompute.py on one canonical F3 OOS prediction file
- delete temporary prediction/eval files after evaluation
Writes only inside research/freebuff_runs/fbq_fs_20261229_1534_0096_work/.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2")
RUNS = Path("/workspace/master-betting/research/freebuff_runs")
STUDY = "FBQ-FS-20261229-1534-0096"
FAMILY = "calibration_probability_models"
FE = RUNS / "frozen_evaluator.py"
BLIND = RUNS / "blind_recompute.py"
A37 = WORK / "a37_out_v2" / "000" / "output"

NEW_VARIANTS = {
    "hist_oos": ["RECENCY_WEIGHTED_PLATT", "BIN20_EB_RATE_SHRINK", "SPORT_MARKET_EB_PLATT",
                 "SIDE_PAIR_SYMMETRIC_PLATT", "LADDER_MONOTONE_CALIBRATED",
                 "QUADRATIC_LOGIT_CALIBRATION"],
    "f3_oos": ["RECENCY_WEIGHTED_PLATT", "BIN20_EB_RATE_SHRINK", "SPORT_MARKET_EB_PLATT",
               "SIDE_PAIR_SYMMETRIC_PLATT", "LADDER_MONOTONE_CALIBRATED",
               "QUADRATIC_LOGIT_CALIBRATION"],
    "f3_priorfit": ["RECENCY_WEIGHTED_PLATT", "BIN20_EB_RATE_SHRINK", "SPORT_MARKET_EB_PLATT",
                    "SIDE_PAIR_SYMMETRIC_PLATT", "LADDER_MONOTONE_CALIBRATED",
                    "QUADRATIC_LOGIT_CALIBRATION"],
}
PROTO_PREDS = {
    "hist_oos": "preds_hist_oos.parquet",
    "f3_oos": "preds_f3_oos.parquet",
    "f3_priorfit": "preds_f3_priorfit.parquet",
}
NOTES = {
    "hist_oos": "hist_oos real-vig consensus-main ask (NOT real Kalshi ask; no executable edge claim); walk-forward seasons 2024-25/2025-26; synthetic translated_main_fair excluded; all rows <=2026-04-16, excludes 2026-11-28/29",
    "f3_oos": "F3 real Kalshi ask (spread<=0.05, bid>0, ask in (0,1)); exact taker fee; Design-B rolling-origin folds; ET slate_date <=2026-12-26; 17 test dates, 719 games",
    "f3_priorfit": "F3 real Kalshi ask; calibration maps fit on historical real-vig seasons <=2026-04-16 and applied zero-refit (FBQ-188 prior-fit protocol); ET slate_date <=2026-12-26; 21 dates, 953 games",
}
SUBSETS = ["all", "main_yes", "main_no", "near_miss_yes", "near_miss_no"]
PRIMARY = ("LADDER_MONOTONE_CALIBRATED", "f3_oos", "all")


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def run_cmd(cmd, cwd=RUNS, timeout=300):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def mask_for(df, subset):
    if subset == "all":
        return pd.Series(True, index=df.index)
    role, side = subset.rsplit("_", 1)
    return (df["line_role"].astype(str) == role) & (df["side"].astype(str).str.lower() == side)


def frozen_eval_round():
    rows = []
    tmpdir = WORK / "_tmp_preds"
    tmpdir.mkdir(exist_ok=True)
    for proto, fname in PROTO_PREDS.items():
        df = pd.read_parquet(A37 / fname)
        for v in NEW_VARIANTS[proto]:
            col = f"p_{v}"
            if col not in df.columns:
                continue
            for subset in SUBSETS:
                sub = df[mask_for(df, subset)].copy()
                p = sub[col].to_numpy(dtype=float)
                m = (
                    np.isfinite(p)
                    & np.isfinite(sub["p_market"].to_numpy(dtype=float))
                    & np.isfinite(sub["outcome"].to_numpy(dtype=float))
                )
                n = int(m.sum())
                if n < 50:
                    continue
                pred = pd.DataFrame({
                    "outcome": sub["outcome"].to_numpy(dtype=float)[m],
                    "date": sub["date"].astype(str).to_numpy()[m],
                    "p_market": sub["p_market"].to_numpy(dtype=float)[m],
                    "p_model": p[m],
                    "group": sub["group"].astype(str).to_numpy()[m],
                })
                vid = f"{v}_{proto}_{subset}"
                csv_path = tmpdir / f"tmp_preds_{vid}.csv"
                out_path = tmpdir / f"tmp_eval_{vid}.json"
                pred.to_csv(csv_path, index=False, float_format="%.6f")
                cmd = [
                    sys.executable, str(FE), "eval", "--preds", str(csv_path),
                    "--study-id", STUDY, "--variant-id", vid, "--family", FAMILY,
                    "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "dollar", "--bootstrap", "200",
                    "--note", NOTES[proto] + f"; subset={subset}; n_eligible={n}", "--out", str(out_path),
                ]
                rc, out, err = run_cmd(cmd, timeout=300)
                if rc in (0, 1) and out_path.exists():
                    res = json.load(open(out_path))
                    met = res.get("metrics", {})
                    lr = res.get("log_row", {})
                    rows.append({
                        "variant_id": vid, "protocol": proto, "variant": v, "subset": subset,
                        "status": lr.get("status"), "n": met.get("n"), "hit_rate": met.get("hit_rate"),
                        "brier": met.get("brier"), "log_loss": met.get("log_loss"),
                        "ece_10bin": met.get("ece_10bin"),
                        "roi_pre_fee": met.get("roi_pre_fee"), "roi_post_fee": met.get("roi_post_fee"),
                        "brier_skill_vs_market": met.get("brier_skill_vs_market"),
                        "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
                        "label_sanity": met.get("label_sanity"), "promotion": met.get("promotion"),
                    })
                else:
                    run_cmd([
                        sys.executable, str(FE), "log", "--study-id", STUDY, "--variant-id", vid,
                        "--status", "crash", "--family", FAMILY,
                        "--note", f"eval failed rc={rc}: {(out + err)[-200:]}",
                    ], timeout=60)
                    rows.append({"variant_id": vid, "protocol": proto, "variant": v, "subset": subset,
                                 "status": "crash", "error": (out + err)[-300:]})
                for f in (csv_path, out_path):
                    if f.exists():
                        f.unlink()
    try:
        tmpdir.rmdir()
    except OSError:
        pass
    return rows


def blind_round():
    v, proto, subset = PRIMARY
    df = pd.read_parquet(A37 / PROTO_PREDS[proto])
    sub = df[mask_for(df, subset)].copy()
    p = sub[f"p_{v}"].to_numpy(dtype=float)
    m = (
        np.isfinite(p)
        & np.isfinite(sub["p_market"].to_numpy(dtype=float))
        & np.isfinite(sub["outcome"].to_numpy(dtype=float))
    )
    pred = pd.DataFrame({
        "outcome": sub["outcome"].to_numpy(dtype=float)[m],
        "date": sub["date"].astype(str).to_numpy()[m],
        "p_market": sub["p_market"].to_numpy(dtype=float)[m],
        "p_model": p[m],
        "group": sub["group"].astype(str).to_numpy()[m],
    })
    tmpdir = WORK / "_tmp_blind"
    tmpdir.mkdir(exist_ok=True)
    pred_path = tmpdir / "tmp_blind_preds.csv"
    eval_out = tmpdir / "tmp_blind_eval.json"
    claims_path = tmpdir / "tmp_blind_claims.json"
    pred.to_csv(pred_path, index=False, float_format="%.6f")
    rc, out, err = run_cmd([
        sys.executable, str(FE), "eval", "--preds", str(pred_path), "--study-id", STUDY,
        "--variant-id", f"{v}_{proto}_{subset}_blindcheck", "--family", FAMILY,
        "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
        "--stake", "dollar", "--bootstrap", "200", "--no-log",
        "--note", "blind recompute reference eval (no log)", "--out", str(eval_out),
    ], timeout=300)
    if rc not in (0, 1) or not eval_out.exists():
        return {"status": "eval_failed", "rc": rc, "error": (out + err)[-500:]}
    met = json.load(open(eval_out)).get("metrics", {})
    claims = {
        "n": met.get("n"), "brier": met.get("brier"), "log_loss": met.get("log_loss"),
        "roi_post_fee": met.get("roi_post_fee"), "ece_10bin": met.get("ece_10bin"),
        "brier_skill_vs_market": met.get("brier_skill_vs_market"),
    }
    json.dump(claims, open(claims_path, "w"), indent=2)
    rc, out, err = run_cmd([
        sys.executable, str(BLIND), "--preds", str(pred_path), "--claimed", str(claims_path),
        "--min-n", "50", "--bootstrap", "200", "--json",
    ], timeout=300)
    result = {"primary_variant": v, "primary_protocol": proto, "primary_subset": subset,
              "claims": claims, "rc": rc, "raw_stdout": out[-4000:], "raw_stderr": err[-1000:]}
    try:
        js = json.loads(out[out.index("{"):])
        js["preds"] = "(temporary file deleted)"
        js["claimed"] = "(temporary file deleted)"
        result["blind"] = clean(js)
    except Exception as e:
        result["parse_error"] = str(e)
    for f in (pred_path, eval_out, claims_path):
        if f.exists():
            f.unlink()
    try:
        tmpdir.rmdir()
    except OSError:
        pass
    return result


def main():
    rows = frozen_eval_round()
    json.dump(clean({"study_id": STUDY, "family": FAMILY,
                     "calls": len(rows), "rows": rows}),
              open(WORK / "frozen_eval_summary_v2.json", "w"), indent=2)
    ok = sum(1 for r in rows if r.get("status") != "crash")
    print(f"frozen_eval calls={len(rows)} ok={ok}")
    blind = blind_round()
    json.dump(clean(blind), open(WORK / "blind_recompute_summary_v2.json", "w"), indent=2)
    print("blind result:", (blind.get("blind") or {}).get("result", blind.get("status") or blind.get("parse_error")))


if __name__ == "__main__":
    main()
